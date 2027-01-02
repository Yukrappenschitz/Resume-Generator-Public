"""Exercise the real script in a temporary project, including first-run behavior."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

from src.archive import archive_resume
from src.generator import assemble_resume
from src.main import main
from tests.fixtures import ProjectTestCase


class CliTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        source = Path(__file__).resolve().parents[1] / "src"
        (self.root / "src").mkdir()
        for module in source.glob("*.py"):
            shutil.copyfile(module, self.root / "src" / module.name)

    def cli(self, *args, status=0, writes=False, stdin=""):
        if writes:
            args = (*args, "--markdown-only")
        before = self.snapshot()
        result = subprocess.run(
            [sys.executable, "-E", self.root / "src/main.py", *args],
            cwd=self.root.parent, capture_output=True, text=True, input=stdin, timeout=10,
        )
        after = self.snapshot()
        if writes:
            archive = "generated-cover-letters" if "--cover-letter" in args else "generated-resumes"
            for path, state in before.items():
                if path.parts[0] != archive or state[1] is not None:
                    self.assertEqual(after.get(path), state, path)
            for path in after.keys() - before.keys():
                self.assertEqual(path.parts[0], archive)
        else:
            self.assertEqual(before, after, "CLI modified the project")
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn(str(self.root), result.stderr)
        return result

    def test_separate_name_title_and_contacts(self):
        self.add_content()
        self.add_letter()
        self.write("content/names/reader.md", "Avery Example\n")
        self.write("content/titles/books.md", "Catalog Editor\n")
        self.write("content/shared/contact.md", "Sample City")
        self.write("content/contacts/desk.md", "Library desk")
        profile = self.root / "profiles/arts.toml"
        base = profile.read_text() + 'display_name = "reader"\nresume_contact = "desk"\n'
        profile.write_text(base + 'resume_title = "books"\n')
        self.cli("--validate")
        self.cli("--profile", "arts", writes=True)
        self.cli("--cover-letter", "arts", "--company", "", writes=True)
        resume = next(self.root.glob("generated-resumes/**/*.md")).read_text()
        self.assertTrue(resume.startswith("# Avery Example - Catalog Editor\n\nLibrary desk\n\n"))
        self.assertNotIn("Sample City", resume)
        letter = next(self.root.glob("generated-cover-letters/**/*.md")).read_text()
        self.assertTrue(letter.startswith("# Avery Example\n\nSample City\n\n"))
        self.assertTrue(letter.endswith("Sincerely,  \nAvery Example\n"))
        self.assertNotIn("Catalog Editor", letter)
        self.assertNotIn("Library desk", letter)
        profile.write_text(base)
        self.assertEqual(assemble_resume(self.root, "arts"), resume.replace(" - Catalog Editor", ""))

    def test_incomplete_header_blocks_the_batch(self):
        self.add_content()
        profile = self.add_profile()
        self.add_profile("arts")
        with profile.open("a") as out:
            out.write('display_name = "reader"\nresume_title = "books"\n')
        name = self.write("content/names/reader.md", "# Avery Example")
        self.write("content/titles/books.md", "Editor\nCopywriter")
        result = self.cli("--all", status=1)
        self.assertIn("reader.md", result.stderr)
        self.assertIn("books.md", result.stderr)
        name.unlink()
        self.assertIn("reader.md", self.cli("--validate", status=1).stderr)

    def test_help_without_profiles(self):
        help_text = self.cli("--help").stdout
        self.assertIn("--list-profiles", help_text)
        self.assertIn("--validate", help_text)
        self.assertIn("--all", help_text)
        self.assertIn("--profile NAME", help_text)
        self.assertIn("--cover-letter NAME", help_text)

    def test_invalid_and_conflicting_actions(self):
        for args in ((), ("--list-profiles", "--validate"), ("--val",),
                     ("--profile",), ("--all", "--profile", "arts"),
                     ("--validate", "--all"), ("--list-profiles", "--profile", "arts"),
                     ("--cover-letter", "arts", "--all"), ("--validate", "--company", "C"),
                     ("--profile", "arts", "--role", "R")):
            with self.subTest(args=args):
                self.cli(*args, status=2)

    def test_listing_does_not_require_valid_toml_or_content(self):
        self.add_profile()
        self.write("profiles/arts.toml", "bad TOML")
        result = self.cli("--list-profiles")
        self.assertEqual(result.stdout, "arts\nfield-work\n")
        self.assertEqual(result.stderr, "")

    def test_repeated_options_are_usage_errors_without_writes(self):
        self.add_content()
        self.add_letter()
        self.add_profile()
        for args in (
            ("--all", "--all"), ("--list-profiles", "--list-profiles"),
            ("--validate", "--validate"), ("--profile", "arts", "--profile=field-work"),
            ("--cover-letter", "arts", "--cover-letter", "arts"),
            ("--cover-letter", "arts", "--company=", "--company", "Private"),
            ("--cover-letter", "arts", "--role", "Private", "--role=Designer"),
        ):
            with self.subTest(args=args):
                result = self.cli(*args, status=2)
                self.assertIn("only once", result.stderr)
                self.assertNotIn("Private", result.stderr)

    def test_undecodable_answers_never_reach_the_archive(self):
        self.add_letter()
        before = self.snapshot()
        for mode in ("strict", "surrogateescape"):
            with self.subTest(mode=mode):
                result = subprocess.run(
                    [sys.executable, "-B", self.root / "src/main.py", "--cover-letter", "arts"],
                    cwd=self.root.parent, capture_output=True, input=b"Private\xff\nDesigner\n",
                    env={**os.environ, "PYTHONIOENCODING": f"utf-8:{mode}"}, timeout=10,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"UTF-8", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertNotIn(b"Private", result.stderr)
                self.assertEqual(self.snapshot(), before)

    def test_letter_accepts_two_answers_or_flags_without_printing_them(self):
        self.add_letter()
        args = ("--cover-letter", "arts")
        result = self.cli(*args, stdin="Example Studio\nDesigner\n", writes=True)
        self.assertRegex(result.stdout, r"^Created generated-cover-letters/\d{4}-\d\d-\d\d/arts/cover-letter\.md\n$")
        self.assertEqual(result.stderr, "")
        path = self.root / result.stdout.removeprefix("Created ").strip()
        expected = path.read_text(encoding="utf-8")
        self.assertIn("Designer at Example Studio", expected)
        self.assertFalse((self.root / "generated-resumes").exists())
        self.assertNotIn("Example Studio", result.stdout)
        self.assertNotIn("Designer", result.stdout)

    def test_letter_only_prompts_for_missing_answers_and_can_cancel(self):
        self.add_letter()
        args = ("--cover-letter", "arts", "--company", "Example Studio")
        self.cli(*args, status=1)
        self.cli(*args, "--role", " ", status=1)
        result = self.cli(*args, stdin="Designer\n", writes=True)
        path = self.root / result.stdout.removeprefix("Created ").strip()
        self.assertIn("Designer at Example Studio", path.read_text(encoding="utf-8"))

    def test_letter_uses_a_separate_version_history(self):
        self.add_letter()
        self.add_content()
        self.run_on_day("--all")
        args = ("--cover-letter", "arts", "--role", "Designer", "--company")
        folder = "generated-cover-letters/2001-01-02/arts"
        self.assertEqual(self.run_on_day(*args, "One")[0], f"Created {folder}/cover-letter.md\n")
        self.assertEqual(self.run_on_day(*args, "Two")[0], f"Created {folder}/cover-letter-v2.md\n")
        before = self.snapshot()
        self.assertEqual(self.run_on_day(*args, "One")[0], f"Reused {folder}/cover-letter.md\n")
        self.assertIn("Reused generated-resumes/", self.run_on_day("--all")[0])
        self.assertEqual(before, self.snapshot())

    def test_conflict_during_prompt_blocks_letter_and_preserves_both_copies(self):
        self.add_letter()
        for source in ("profiles/arts.toml", "content/shared/contact.md",
                       "content/cover-letters/opening.md", "content/cover-letters/bodies/studio.md"):
            with self.subTest(source=source):
                path = self.root / source
                original = path.read_bytes()
                conflict = path.with_stem(path.stem + ".sync-conflict-123")

                def answer():
                    conflict.write_bytes(b"private conflict")
                    return "Designer"

                out, err = StringIO(), StringIO()
                with patch("builtins.input", answer), redirect_stdout(out), redirect_stderr(err):
                    status = main(["--markdown-only", "--cover-letter", "arts", "--company", "Studio"], root=self.root)
                self.assertEqual(status, 1)
                self.assertEqual(out.getvalue(), "")
                self.assertIn(conflict.name, err.getvalue())
                self.assertNotIn("private", err.getvalue())
                self.assertFalse((self.root / "generated-cover-letters").exists())
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(conflict.read_bytes(), b"private conflict")
                conflict.unlink()

    def test_late_resume_conflict_stops_batch_and_preserves_first_snapshot(self):
        self.add_profile("arts")
        self.add_profile("field-work")
        self.add_content()
        expected = assemble_resume(self.root, "arts").encode()

        def save_then_conflict(*args, **kwargs):
            result = archive_resume(*args, **kwargs)
            self.write("content/shared/contact.sync-conflict-123.md", "private")
            return result

        with patch("src.main.archive_resume", side_effect=save_then_conflict):
            out, err = self.run_on_day("--all", status=1)
        first = "generated-resumes/2001-01-02/arts/resume.md"
        self.assertEqual(out, f"Created {first}\n")
        self.assertIn("contact.sync-conflict-123.md", err)
        self.assertEqual((self.root / first).read_bytes(), expected)
        self.assertFalse((self.root / "generated-resumes/2001-01-02/field-work").exists())

    def test_letter_template_errors_are_caught_before_generation(self):
        self.add_letter()
        self.add_content()
        self.cli("--validate")
        self.write("content/cover-letters/closing.md", "Thanks, {{company}}")
        for args in (("--validate",), ("--cover-letter", "arts")):
            result = self.cli(*args, status=1)
            self.assertIn("closing.md", result.stderr)
        self.cli("--all", writes=True)
        self.assertFalse((self.root / "generated-cover-letters").exists())

    def test_letters_are_optional_for_existing_profiles(self):
        self.add_profile()
        result = self.cli("--cover-letter", "field-work", status=1)
        self.assertIn("cover_letter selector", result.stderr)

    def test_conflict_does_not_hide_other_profiles(self):
        self.add_profile()
        self.write("profiles/other.sync-conflict-123.toml", "private draft")
        result = self.cli("--list-profiles", status=1)
        self.assertEqual(result.stdout, "field-work\n")
        self.assertIn("Syncthing", result.stderr)
        self.assertNotIn("private draft", result.stderr)

    def test_missing_directory_is_an_input_error(self):
        result = self.cli("--validate", status=1)
        self.assertIn("profiles", result.stderr)

    def test_clean_validation_creates_no_archive(self):
        self.add_profile()
        self.add_content()
        result = self.cli("--validate")
        self.assertIn("Validated 1", result.stdout)
        self.assertEqual(result.stderr, "")
        self.assertFalse((self.root / "generated-resumes").exists())

    def test_shared_warning_preserves_history_and_hides_content(self):
        self.add_profile()
        self.add_profile("arts")
        self.add_content()
        self.write("content/shared/contact.md", "TODO fictional-person@example.com")
        self.write("generated-resumes/2000-01-01/arts/resume.md", "history")
        result = self.cli("--validate")
        self.assertIn("Validated 2", result.stdout)
        self.assertEqual(result.stderr.count("contact.md"), 1)
        self.assertNotIn("fictional-person", result.stdout + result.stderr)

    def test_errors_across_profiles_never_echo_source_values(self):
        valid = self.add_profile()
        self.add_content()
        self.write("content/skills/tools.md", " ")
        self.write("profiles/broken.toml", 'name = "fictional-private')
        self.write("profiles/mismatch.toml", valid.read_text(encoding="utf-8"))
        result = self.cli("--validate", status=1)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("fictional-private", result.stderr)
        for path in ("broken.toml", "mismatch.toml", "tools.md"):
            self.assertIn(path, result.stderr)

    def test_generate_only_selected_profile_from_another_working_directory(self):
        self.add_profile()
        self.add_content()
        self.write("profiles/other.toml", "malformed")
        expected = assemble_resume(self.root, "field-work").encode("utf-8")
        start = date.today()
        result = self.cli("--profile", "field-work", writes=True)
        snapshots = list(self.root.glob("generated-resumes/*/*/*.md"))
        self.assertEqual(len(snapshots), 1)
        snapshot = snapshots[0]
        self.assertIn(snapshot.parent.parent.name, {start.isoformat(), date.today().isoformat()})
        self.assertEqual(snapshot.parent.name, "field-work")
        self.assertEqual(snapshot.name, "resume.md")
        self.assertEqual(snapshot.read_bytes(), expected)
        self.assertEqual(result.stdout, f"Created {snapshot.relative_to(self.root).as_posix()}\n")
        self.assertEqual(result.stderr, "")

    def test_unknown_or_unsafe_profile_does_not_write(self):
        self.add_profile()
        self.add_content()
        for name in ("missing", "../outside", "field-work.toml", ""):
            with self.subTest(name=name):
                result = self.cli("--profile", name, status=1)
                self.assertIn("error:", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_all_validates_later_profiles_and_their_content_before_writing(self):
        self.add_profile("arts")
        self.add_content()
        self.write("profiles/last.toml", "invalid")
        self.assertIn("last.toml", self.cli("--all", status=1).stderr)
        last = self.add_profile("last")
        last.write_text(last.read_text(encoding="utf-8").replace('"short"', '"missing"'),
                        encoding="utf-8")
        self.assertIn("missing.md", self.cli("--all", status=1).stderr)
        self.assertFalse((self.root / "generated-resumes").exists())

    def test_all_reports_created_paths_and_warns_once_without_echoing_content(self):
        self.add_profile()
        self.add_profile("arts")
        self.add_content()
        self.write("content/shared/contact.md", "TODO fictional-person@example.com")
        result = self.cli("--all", writes=True)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(result.stderr.count("contact.md"), 1)
        self.assertNotIn("fictional-person", result.stdout + result.stderr)
        for name, line in zip(("arts", "field-work"), lines):
            self.assertTrue(line.startswith("Created generated-resumes/"))
            self.assertTrue(line.endswith(f"/{name}/resume.md"))
            snapshot = self.root / line.removeprefix("Created ")
            self.assertEqual(snapshot.read_bytes(), assemble_resume(self.root, name).encode())

    def run_on_day(self, *args, day=date(2001, 1, 2), status=0):
        out, err = StringIO(), StringIO()
        with patch("src.main.date") as clock, redirect_stdout(out), redirect_stderr(err):
            clock.today.return_value = day
            self.assertEqual(main([*args, "--markdown-only"], root=self.root), status)
            clock.today.assert_called_once_with()
        return out.getvalue(), err.getvalue()

    def test_create_reuse_edit_revert_and_roll_over_through_cli(self):
        self.add_profile("arts")
        self.add_content()
        contact = self.root / "content/shared/contact.md"
        original = contact.read_bytes()
        args = ("--profile", "arts")
        folder = "generated-resumes/2001-01-02/arts"
        self.assertEqual(self.run_on_day(*args)[0], f"Created {folder}/resume.md\n")
        before = self.snapshot()
        self.assertEqual(self.run_on_day(*args)[0], f"Reused {folder}/resume.md\n")
        self.assertEqual(before, self.snapshot())
        contact.write_bytes(b"# Revised")
        self.assertEqual(self.run_on_day(*args)[0], f"Created {folder}/resume-v2.md\n")
        contact.write_bytes(original)
        self.assertEqual(self.run_on_day(*args)[0], f"Reused {folder}/resume.md\n")
        self.assertEqual(self.run_on_day(*args, day=date(2001, 1, 3))[0],
                         "Created generated-resumes/2001-01-03/arts/resume.md\n")

    def test_all_uses_one_day_and_one_copy_of_shared_content(self):
        self.add_profile()
        self.add_profile("arts")
        self.add_content()
        expected = assemble_resume(self.root, "arts").encode()

        def save_then_edit(*args, **kwargs):
            result = archive_resume(*args, **kwargs)
            self.write("content/shared/contact.md", "# Changed during generation")
            return result

        with patch("src.main.archive_resume", side_effect=save_then_edit):
            self.run_on_day("--all")
        for name in ("arts", "field-work"):
            path = self.root / "generated-resumes/2001-01-02" / name / "resume.md"
            self.assertEqual(path.read_bytes(), expected)

    def test_all_versions_only_the_profile_with_a_changed_summary(self):
        self.add_profile("arts")
        field = self.add_profile()
        field.write_text(field.read_text(encoding="utf-8").replace('"short"', '"field"'),
                         encoding="utf-8")
        self.add_content()
        self.write("content/summaries/field.md", "Earlier summary")
        self.run_on_day("--all")
        self.write("content/summaries/field.md", "Revised summary")
        out, err = self.run_on_day("--all")
        self.assertEqual(err, "")
        self.assertEqual(out, "Reused generated-resumes/2001-01-02/arts/resume.md\n"
                              "Created generated-resumes/2001-01-02/field-work/resume-v2.md\n")

    def test_later_archive_failure_preserves_earlier_success_and_retry_reuses_it(self):
        self.add_profile()
        self.add_profile("arts")
        self.add_content()
        folder = "generated-resumes/2001-01-02"
        conflict = self.write(f"{folder}/field-work/resume.sync-conflict-123.md", "history")
        out, err = self.run_on_day("--all", status=1)
        self.assertEqual(out, f"Created {folder}/arts/resume.md\n")
        self.assertIn("Syncthing", err)
        self.assertEqual(conflict.read_bytes(), b"history")
        conflict.rename(conflict.with_name("resume.md"))
        out, err = self.run_on_day("--all")
        self.assertEqual(out, f"Reused {folder}/arts/resume.md\n"
                              f"Created {folder}/field-work/resume-v2.md\n")
        self.assertEqual(err, "")
