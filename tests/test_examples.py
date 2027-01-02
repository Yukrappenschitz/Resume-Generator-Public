"""Exercise the public starter files in isolation."""

from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from setup_examples import install
from src.config import filename_owner
from src.generator import assemble_resume


class ExampleTests(unittest.TestCase):
    def test_all_starter_fragments_have_fictional_wording(self):
        content = Path(__file__).resolve().parents[1] / "examples" / "content"
        fragments = list(content.rglob("*.md"))
        self.assertTrue(fragments)
        for path in fragments:
            with self.subTest(fragment=path.relative_to(content)):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.strip())
                self.assertNotIn("TODO", text)

    def test_setup_and_assembly(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            copytree(Path(__file__).resolve().parents[1] / "examples", root / "examples")
            install(root)
            self.assertEqual(filename_owner(root), "EXAMPLE,ALEX")
            general = assemble_resume(root, "general")
            software = assemble_resume(root, "software")
            self.assertTrue(general.startswith("# Alex Example\n\nalex@example.com\n"))
            self.assertTrue(software.startswith("# Alex Example - Library Developer\n\n"))
            self.assertIn("[Portfolio]", software)
            self.assertNotIn("[Portfolio]", general)
            contact = root / "content/shared/contact.md"
            contact.write_text("# Edited", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                install(root)
            self.assertEqual(contact.read_text(encoding="utf-8"), "# Edited")

    def test_existing_filename_settings_remain_private_and_unchanged(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "filenames.toml"
            settings.write_bytes(b"existing settings")
            with self.assertRaises(FileExistsError):
                install(root)
            self.assertEqual(settings.read_bytes(), b"existing settings")
            self.assertFalse((root / "content").exists())

    def test_existing_profiles_prevent_partial_setup(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "profiles").mkdir()
            with self.assertRaises(FileExistsError):
                install(root)
            self.assertFalse((root / "content").exists())
