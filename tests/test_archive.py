"""Exercise the archive only inside disposable fictional projects."""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
import multiprocessing
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch

from src.archive import archive_cover_letter, archive_resume
from src.config import InputError
from tests.fixtures import ProjectTestCase


DAY = date(2000, 2, 29)
DIRECTORY = Path("generated-resumes/2000-02-29/arts")


@contextmanager
def failed_cleanup(**kwargs):
    """Leave the temporary name in the fixture as a failed unlink would."""
    with NamedTemporaryFile(delete=False, **kwargs) as temporary:
        yield temporary
    raise PermissionError("private cleanup details")


class ArchiveTests(ProjectTestCase):
    def save(self, text, name="arts", day=DAY):
        return archive_resume(self.root, name, text, day=day)

    def test_create_directories_and_write_exact_utf8(self):
        text = "# Example — café  \nSecond line\n"
        path, created = self.save(text)
        self.assertTrue(created)
        self.assertEqual(path, DIRECTORY / "resume.md")
        self.assertEqual((self.root / path).read_bytes(), text.encode("utf-8"))
        self.assertEqual(list((self.root / DIRECTORY).iterdir()), [self.root / path])

    def test_identical_rerun_does_not_touch_files(self):
        first, _ = self.save("A\n")
        before = self.snapshot()
        self.assertEqual(self.save("A\n"), (first, False))
        self.assertEqual(before, self.snapshot())

    def test_reverting_to_any_version_reuses_its_path_and_preserves_every_byte(self):
        texts = ["A\n", "B\n", "C\n"]
        files = ["resume.md", "resume-v2.md", "resume-v3.md"]
        for text, filename in zip(texts, files):
            self.assertEqual(self.save(text), (DIRECTORY / filename, True))
        before = self.snapshot()
        for text, filename in zip(texts, files):
            self.assertEqual(self.save(text), (DIRECTORY / filename, False))
            self.assertEqual((self.root / DIRECTORY / filename).read_bytes(), text.encode())
        self.assertEqual(before, self.snapshot())

    def test_byte_comparison_does_not_normalize_historical_files(self):
        first = self.root / self.save("A\r\n")[0]
        self.assertEqual(self.save("A\n"), (DIRECTORY / "resume-v2.md", True))
        self.assertEqual(first.read_bytes(), b"A\r\n")

    def test_dates_and_profiles_are_independent(self):
        self.save("A")
        self.assertEqual(self.save("A", name="field-work"),
                         (DIRECTORY.parent / "field-work/resume.md", True))
        next_day = Path("generated-resumes/2000-03-01/arts/resume.md")
        self.assertEqual(self.save("A", day=date(2000, 3, 1)), (next_day, True))
        self.assertEqual(self.save("B"), (DIRECTORY / "resume-v2.md", True))

    def test_gaps_and_double_digits_use_numeric_maximum(self):
        for version in (9, 10, 3):
            self.write(DIRECTORY / f"resume-v{version}.md", str(version))
        self.assertEqual(self.save("new"), (DIRECTORY / "resume-v11.md", True))
        self.assertEqual(self.save("3"), (DIRECTORY / "resume-v3.md", False))
        self.assertFalse((self.root / DIRECTORY / "resume.md").exists())

    def test_unrelated_files_do_not_affect_versioning(self):
        extras = ["notes.md", "resume-v1.md", "resume-v099.md", "resume-v88.md.bak"]
        for name in extras:
            self.write(DIRECTORY / name, "A")
        self.assertEqual(self.save("A"), (DIRECTORY / "resume.md", True))
        self.assertEqual(len(list((self.root / DIRECTORY).iterdir())), len(extras) + 1)

    def test_conflict_copy_blocks_even_duplicate_reuse(self):
        self.save("A")
        self.write(DIRECTORY / "resume.sync-conflict-123.md", "B")
        before = self.snapshot()
        with self.assertRaisesRegex(InputError, "Syncthing"):
            self.save("A")
        self.assertEqual(self.snapshot(), before)

    def test_invalid_names_cannot_create_directories(self):
        for name in ("", "../arts", "/arts", r"..\arts", "other/arts"):
            with self.subTest(name=name), self.assertRaises(InputError):
                self.save("A", name=name)
        self.assertFalse((self.root / "generated-resumes").exists())

    def test_existing_file_in_place_of_directory_is_preserved(self):
        obstacle = self.write(DIRECTORY.parent, "existing file")
        with self.assertRaisesRegex(InputError, "cannot create archive directory"):
            self.save("new")
        self.assertEqual(obstacle.read_bytes(), b"existing file")

    def test_links_at_each_directory_level_are_rejected_before_creating_children(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        for directory in (DIRECTORY.parent.parent, DIRECTORY.parent, DIRECTORY):
            with self.subTest(directory=directory):
                self.link(directory, outside)
                with self.assertRaisesRegex(InputError, "real directory"):
                    self.save("A")
                self.assertEqual(list(outside.iterdir()), [])
                (self.root / directory).unlink()

    def test_linked_or_non_regular_snapshot_blocks_saving(self):
        outside = self.root.parent / "outside.md"
        outside.write_bytes(b"private")
        path = DIRECTORY / "resume.md"
        self.link(path, outside)
        with self.assertRaisesRegex(InputError, "regular snapshot"):
            self.save("private")
        self.assertEqual(outside.read_bytes(), b"private")
        (self.root / path).unlink()
        (self.root / path).mkdir()
        with self.assertRaisesRegex(InputError, "regular snapshot"):
            self.save("new")

    def test_unreadable_history_blocks_new_versions(self):
        self.save("A")
        before = self.snapshot()
        with patch.object(Path, "read_bytes", side_effect=PermissionError("private")):
            with self.assertRaisesRegex(InputError, "cannot compare") as caught:
                self.save("B")
        self.assertNotIn("private", str(caught.exception))
        self.assertEqual(before, self.snapshot())

    def test_failed_publication_cleans_up_only_the_temporary_file(self):
        self.save("A")
        with patch.object(Path, "hardlink_to", side_effect=PermissionError("private")):
            with self.assertRaisesRegex(InputError, "resume-v2.md") as caught:
                self.save("B")
        self.assertNotIn("private", str(caught.exception))
        directory = self.root / DIRECTORY
        self.assertEqual(list(directory.iterdir()), [directory / "resume.md"])
        self.assertEqual((directory / "resume.md").read_bytes(), b"A")

    def test_collision_with_different_content_rescans_and_appends(self):
        link = Path.hardlink_to

        def concurrent_save(target, source):
            if target.name == "resume.md":
                with target.open("xb") as writer:
                    writer.write(b"other writer")
            link(target, source)

        with patch.object(Path, "hardlink_to", concurrent_save):
            self.assertEqual(self.save("A"), (DIRECTORY / "resume-v2.md", True))
        self.assertEqual((self.root / DIRECTORY / "resume.md").read_bytes(), b"other writer")

    def test_cleanup_failure_reports_published_snapshot_and_retry_reuses_it(self):
        with patch("src.archive.NamedTemporaryFile", failed_cleanup):
            with self.assertRaisesRegex(InputError, "created .*resume.md.*cleanup") as caught:
                self.save("A")
        self.assertNotIn("private", str(caught.exception))
        self.assertNotIn(str(self.root), str(caught.exception))
        first = DIRECTORY / "resume.md"
        temporary, = (self.root / DIRECTORY).glob(".resume-*.tmp")
        self.assertTrue(temporary.samefile(self.root / first))
        self.assertEqual((self.root / first).read_bytes(), b"A")
        before = self.snapshot()
        self.assertEqual(self.save("A"), (first, False))
        self.assertEqual(self.snapshot(), before)

    def test_failed_cleanup_after_collision_does_not_claim_creation(self):
        with (
            patch("src.archive.NamedTemporaryFile", failed_cleanup),
            patch.object(Path, "hardlink_to", side_effect=FileExistsError),
        ):
            with self.assertRaisesRegex(InputError, "collision.*cleanup") as caught:
                self.save("A")
        self.assertNotIn("created", str(caught.exception))
        self.assertFalse((self.root / DIRECTORY / "resume.md").exists())

    def test_unresolvable_filename_collision_stops_after_rescan(self):
        with patch.object(Path, "hardlink_to", side_effect=FileExistsError) as publish:
            with self.assertRaisesRegex(InputError, "filename conflict"):
                self.save("new")
        self.assertEqual(publish.call_count, 1)
        self.assertEqual(list((self.root / DIRECTORY).iterdir()), [])

    def test_simultaneous_identical_writers_publish_only_one_complete_snapshot(self):
        payload = "# Fictional example\n" * 1000
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self.save, [payload] * 16))
        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual({path for path, _ in results}, {DIRECTORY / "resume.md"})
        self.assertEqual((self.root / DIRECTORY / "resume.md").read_bytes(), payload.encode())

    def test_processes_reuse_identical_payloads_in_both_archives(self):
        payloads = ["A\n" * 4096, "B\n" * 4096]
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=4, mp_context=context) as pool:
            jobs = [
                (text, pool.submit(save, self.root, "arts", text, day=DAY))
                for save in (archive_resume, archive_cover_letter)
                for text in payloads * 4
            ]
            results = [(text, job.result(timeout=30)) for text, job in jobs]
        self.assertEqual(sum(created for _, (_, created) in results), 4)
        for text, (path, _) in results:
            self.assertEqual((self.root / path).read_bytes(), text.encode())
        for archive in ("generated-resumes", "generated-cover-letters"):
            files = list((self.root / archive).rglob("*.md"))
            self.assertEqual(len(files), 2)
            self.assertCountEqual([path.read_bytes() for path in files], [t.encode() for t in payloads])
        self.assertEqual(list(self.root.rglob("*.tmp")), [])
