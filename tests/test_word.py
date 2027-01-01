"""Exercise paired output with fictional data in an isolated project."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import shutil
import subprocess
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from src.archive import archive_word
from src.config import InputError
from src.main import main
from tests.fixtures import ProjectTestCase


class WordTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.add_content()
        self.add_letter()
        self.write("content/projects/zinnia.md", "### Example\n\n- **First**\n- Second")
        self.write("import/unused.docx", "NEVER_INCLUDE")

    def run_cli(self, *args, status=0):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            if status == 2:
                with self.assertRaises(SystemExit) as usage:
                    main(list(args), root=self.root)
                self.assertEqual(usage.exception.code, 2)
            else:
                self.assertEqual(main(list(args), root=self.root), status, err.getvalue())
        return out.getvalue(), err.getvalue()

    def test_no_converter_for_inspection_or_markdown_only(self):
        with patch("src.word.subprocess.run") as run:
            self.run_cli("--validate")
            self.run_cli("--list-profiles")
            self.run_cli("--validate", "--markdown-only", status=2)
            self.run_cli("--all", "--markdown-only", "--markdown-only", status=2)
            self.run_cli("--all", "--markdown-only")
            run.assert_not_called()
        self.assertFalse(list(self.root.glob("generated-*/*/*/*.docx")))

    def test_missing_pandoc_and_private_diagnostics(self):
        before = self.snapshot()
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("pandoc", 60),
                      subprocess.CalledProcessError(1, "pandoc", stderr=b"NEVER_INCLUDE")):
            with patch("src.word.subprocess.run", side_effect=error):
                out, err = self.run_cli("--all", status=1)
            self.assertEqual(out, "")
            self.assertIn("--markdown-only", err)
            self.assertNotIn("NEVER_INCLUDE", err)
            self.assertEqual(self.snapshot(), before)

    def test_late_conversion_failure_prevents_entire_batch(self):
        self.add_profile("craft")
        before = self.snapshot()
        with patch("src.main.render_word", side_effect=[b"first", InputError("failed")]):
            self.run_cli("--all", status=1)
        self.assertEqual(self.snapshot(), before)

    def test_partial_save_and_retry(self):
        with patch("src.main.render_word", return_value=b"word"):
            with patch("src.main.archive_word", side_effect=InputError("failed")):
                first, _ = self.run_cli("--all", status=1)
            self.assertTrue(first.endswith("/resume.md\n"))
            retry, _ = self.run_cli("--all")
            self.assertEqual(retry, first.replace("Created", "Reused") +
                             first.replace(".md", ".docx"))
            path = next(self.root.glob("generated-*/*/*/*.docx"))
            path.write_bytes(b"other")
            _, err = self.run_cli("--all", status=1)
            self.assertIn("preserving", err)
            self.assertEqual(path.read_bytes(), b"other")

    def test_concurrent_companion_writes(self):
        self.run_cli("--all", "--markdown-only")
        md = next(self.root.glob("generated-*/*/*/*.md")).relative_to(self.root)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: archive_word(self.root, md, b"safe"), range(8)))
        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual((self.root / md.with_suffix(".docx")).read_bytes(), b"safe")

    def test_orphan_and_symlink_are_preserved(self):
        self.run_cli("--all", "--markdown-only")
        md = next(self.root.glob("generated-*/*/*/*.md"))
        orphan = md.with_name("resume-v2.docx")
        orphan.write_bytes(b"orphan")
        self.write("content/shared/contact.md", "# Changed")
        with patch("src.main.render_word", return_value=b"word"):
            self.assertIn("resume-v3.docx", self.run_cli("--all")[0])
            self.assertEqual(orphan.read_bytes(), b"orphan")
            self.link(md.with_suffix(".docx").relative_to(self.root), orphan)
            self.run_cli("--all", status=1)
            self.assertEqual(orphan.read_bytes(), b"orphan")

    @unittest.skipUnless(shutil.which("pandoc"), "requires Pandoc")
    def test_real_conversion_versions_and_reuse(self):
        self.add_profile("craft")
        self.assertEqual(len(self.run_cli("--all")[0].splitlines()), 4)
        for args, stem, expected in [
            (("--profile", "arts"), "resume", "First"),
            (("--cover-letter", "arts", "--company", "Sample", "--role", "Editor"),
             "cover-letter", "Editor at Sample"),
        ]:
            out, _ = self.run_cli(*args)
            paths = [self.root / line.split(" ", 1)[1] for line in out.splitlines()]
            self.assertEqual([p.name for p in paths], [stem + ".md", stem + ".docx"])
            with ZipFile(paths[1]) as doc:
                text = "".join(ET.fromstring(doc.read("word/document.xml")).itertext())
                self.assertIn(expected, text)
                self.assertIn("Avery Example", text)
                for member in doc.namelist():
                    self.assertNotIn(b"NEVER_INCLUDE", doc.read(member))
            before = self.snapshot()
            self.assertEqual(self.run_cli(*args)[0].count("Reused"), 2)
            self.assertEqual(self.snapshot(), before)
        self.write("content/projects/zinnia.md", "### Changed")
        self.assertIn("resume-v2.docx", self.run_cli("--profile", "arts")[0])
        self.assertIn("cover-letter-v2.docx", self.run_cli(*args[:-1], "Designer")[0])

    @unittest.skipUnless(shutil.which("pandoc"), "requires Pandoc")
    def test_user_references_are_local_and_separate(self):
        folder = self.root / "templates"
        folder.mkdir()
        default = subprocess.check_output(["pandoc", "--print-default-data-file=reference.docx"])
        with ZipFile(BytesIO(default)) as source:
            for kind, size in (("resume", 33), ("cover-letter", 37)):
                with ZipFile(folder / f"{kind}.docx", "w") as reference:
                    for name in source.namelist():
                        data = source.read(name)
                        if name == "word/styles.xml":
                            data = data.replace(b'<w:sz w:val="24"', f'<w:sz w:val="{size}"'.encode(), 1)
                        reference.writestr(name, data)
        self.run_cli("--profile", "arts")
        self.run_cli("--cover-letter", "arts", "--company", "Studio", "--role", "Editor")
        for path in self.root.glob("generated-*/*/*/*.docx"):
            with ZipFile(path) as doc:
                tree = ET.fromstring(doc.read("word/styles.xml"))
                elem = tree.find(".//{*}docDefaults//{*}sz")
                self.assertEqual(next(iter(elem.attrib.values())),
                                 "33" if path.stem == "resume" else "37")

    def test_reference_conflicts_and_links_block_conversion(self):
        conflict = self.write("templates/resume.sync-conflict-123.docx", "sample")
        self.assertIn("conflict", self.run_cli("--all", status=1)[1])
        conflict.unlink()
        self.link("templates/resume.docx", self.root / "import/unused.docx")
        self.assertIn("regular file", self.run_cli("--all", status=1)[1])
        self.assertFalse((self.root / "generated-resumes").exists())
