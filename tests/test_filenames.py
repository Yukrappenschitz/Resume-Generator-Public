"""Application filenames and company-free letters in temporary projects."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
import shutil
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from src.archive import archive_resume
from src.generator import assemble_resume
from src.main import main
from tests.fixtures import ProjectTestCase


class FilenameTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.add_content()
        self.add_letter()
        self.settings = self.write("filenames.toml", 'first_name="Avery"\nlast_name="Example"')
        self.day = date(2001, 1, 2)

    def run_cli(self, *args, status=0, word=False):
        out, err = StringIO(), StringIO()
        flags = [] if word or "--validate" in args else ["--markdown-only"]
        with patch("src.main.date") as clock, redirect_stdout(out), redirect_stderr(err):
            clock.today.return_value = self.day
            self.assertEqual(main([*args, *flags], root=self.root), status, err.getvalue())
        return [self.root / line.split(" ", 1)[1] for line in out.getvalue().splitlines()]

    def test_resume_naming_and_versions(self):
        self.add_profile("field-work")
        first, second = self.run_cli("--all")
        self.assertEqual(first.name, "EXAMPLE,AVERY RESUME Arts.md")
        self.assertEqual(second.name, "EXAMPLE,AVERY RESUME Field Work.md")
        original = first.read_bytes()
        self.write("content/shared/contact.md", "# New Display Name")
        new, = self.run_cli("--profile", "arts")
        self.assertEqual(new.name, "EXAMPLE,AVERY RESUME Arts-v2.md")
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(self.run_cli("--profile", "arts"), [new])

    def test_legacy_snapshot_is_reused_unchanged(self):
        old, _ = archive_resume(self.root, "arts", assemble_resume(self.root, "arts"), day=self.day)
        before = self.snapshot()
        self.assertEqual(self.run_cli("--profile", "arts"), [self.root / old])
        self.assertEqual(self.snapshot(), before)

    def test_company_and_role_are_optional(self):
        args = ("--cover-letter", "arts")
        with patch("builtins.input", return_value="") as prompt:
            general, = self.run_cli(*args)
            prompt.assert_called_once()
        self.assertEqual(general.name, "EXAMPLE,AVERY COVER LETTER Arts.md")
        self.assertIn("I welcome a conversation.", general.read_text(encoding="utf-8"))
        with patch("builtins.input", side_effect=AssertionError):
            self.assertEqual(self.run_cli(*args, "--company", " "), [general])
            role, = self.run_cli(*args, "--role", "Designer")
        self.assertEqual(role.name, "EXAMPLE,AVERY COVER LETTER Arts-v2.md")
        self.assertIn("Applying for Designer.", role.read_text(encoding="utf-8"))

    def test_company_versions_and_path_safety(self):
        args = ("--cover-letter", "arts", "--company")
        one, = self.run_cli(*args, "A/B: Studio", "--role", "Editor")
        self.assertEqual(one.name, "EXAMPLE,AVERY COVER LETTER Arts A-B- Studio.md")
        self.assertIn("Editor at A/B: Studio.", one.read_text(encoding="utf-8"))
        two, = self.run_cli(*args, "A/B: Studio", "--role", "Writer")
        self.assertEqual(two.stem, one.stem + "-v2")
        other, = self.run_cli(*args, "Studio-v2", "--role", "Editor")
        self.assertEqual(other.name, "EXAMPLE,AVERY COVER LETTER Arts Studio v2.md")
        self.assertEqual(self.run_cli(*args, "A/B: Studio", "--role", "Editor"), [one])
        for company in ("a.sync-conflict-b", "x" * 250):
            self.run_cli(*args, company, "--role", "Editor", status=1)

    def test_unsafe_or_conflicted_settings_block_writes(self):
        for text in ('first_name="Alex"', 'first_name="../test"\nlast_name="Example"', "bad ="):
            self.settings.write_text(text, encoding="utf-8")
            self.run_cli("--validate", status=1)
            self.run_cli("--all", status=1)
        self.settings.unlink()
        self.write("filenames.sync-conflict-123.toml", "conflict")
        self.run_cli("--all", status=1)
        self.assertFalse((self.root / "generated-resumes").exists())

    def test_bad_alternate_openings_fail_validation(self):
        self.write("content/cover-letters/opening-role.md", "No field")
        self.run_cli("--validate", status=1)
        self.write("content/cover-letters/opening-role.md", "Applying for {{role}}.")
        self.write("content/cover-letters/opening-general.md", "Hello {{company}}")
        self.run_cli("--validate", status=1)

    @unittest.skipUnless(shutil.which("pandoc"), "requires Pandoc")
    def test_paired_word_output_and_reuse(self):
        for args, stem in [
            (("--profile", "arts"), "EXAMPLE,AVERY RESUME Arts"),
            (("--cover-letter", "arts", "--company", ""), "EXAMPLE,AVERY COVER LETTER Arts"),
            (("--cover-letter", "arts", "--company", "Café Inc.", "--role", "Editor"),
             "EXAMPLE,AVERY COVER LETTER Arts Café Inc"),
        ]:
            md, word = self.run_cli(*args, word=True)
            self.assertEqual(md.name, stem + ".md")
            self.assertEqual(word.name, stem + ".docx")
            with ZipFile(word) as doc:
                self.assertIn(b"Avery Example", doc.read("word/document.xml"))
            before = self.snapshot()
            self.assertEqual(self.run_cli(*args, word=True), [md, word])
            self.assertEqual(self.snapshot(), before)
