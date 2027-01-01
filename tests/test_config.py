from pathlib import Path
from unittest.mock import patch

from src.config import InputError, discover_profiles, load_profile
from tests.fixtures import ProjectTestCase


class ConfigTests(ProjectTestCase):
    def test_discovery_sorts_stems_and_ignores_nested_files(self):
        for name in ("field-work", "field", "arts-2"):
            self.add_profile(name)
        self.write("profiles/notes.txt", "notes")
        self.write("profiles/archive/old.toml", "invalid")
        self.assertEqual(discover_profiles(self.root), (["arts-2", "field", "field-work"], []))

    def test_missing_and_empty_directory(self):
        with self.assertRaisesRegex(InputError, "profiles"):
            discover_profiles(self.root)
        (self.root / "profiles").mkdir()
        names, errors = discover_profiles(self.root)
        self.assertFalse(names)
        self.assertIn("no profiles", errors[0])

    def test_invalid_names_non_files_and_conflicts_are_reported(self):
        self.add_profile()
        self.write("profiles/bad.name.toml", "invalid")
        self.write("profiles/field-work.sync-conflict-123.toml", "invalid")
        (self.root / "profiles/folder.toml").mkdir()
        names, errors = discover_profiles(self.root)
        self.assertEqual(names, ["field-work"])
        self.assertEqual(len(errors), 3)
        self.assertIn("Syncthing", " ".join(errors))

    def test_parse_preserves_array_order(self):
        self.add_profile()
        data = load_profile(self.root, "field-work")
        self.assertEqual(data["summary"], "short")
        self.assertEqual(data["projects"], ["zinnia", "apple"])

    def test_missing_profile(self):
        self.add_profile()
        with self.assertRaisesRegex(InputError, "missing.toml"):
            load_profile(self.root, "missing")

    def test_malformed_toml_and_duplicate_keys(self):
        for text in ('name = [', 'name = "x"\nname = "y"', 'name = "unterminated'):
            with self.subTest(text=text):
                self.write("profiles/bad.toml", text)
                with self.assertRaisesRegex(InputError, "bad.toml.*invalid TOML"):
                    load_profile(self.root, "bad")

    def test_invalid_encoding(self):
        self.add_profile().write_bytes(b"\xff")
        with self.assertRaisesRegex(InputError, "UTF-8"):
            load_profile(self.root, "field-work")

    def test_traversal_rejected_before_lookup(self):
        for name in ("../other", "/other", r"..\other", "other.toml"):
            with self.subTest(name=name), self.assertRaisesRegex(InputError, "profile name"):
                load_profile(self.root, name)

    def test_linked_profile_is_never_loaded(self):
        target = self.root.parent / "outside.toml"
        target.write_text('name = "outside"', encoding="utf-8")
        self.link("profiles/outside.toml", target)
        names, errors = discover_profiles(self.root)
        self.assertFalse(names)
        self.assertTrue(errors)
        with self.assertRaisesRegex(InputError, "symlink"):
            load_profile(self.root, "outside")

    def test_linked_profiles_directory_is_rejected(self):
        self.link("profiles", self.root.parent)
        with self.assertRaisesRegex(InputError, "profiles"):
            discover_profiles(self.root)

    def test_unreadable_profiles_directory(self):
        self.add_profile()
        with patch.object(Path, "iterdir", side_effect=PermissionError):
            with self.assertRaisesRegex(InputError, "permissions"):
                discover_profiles(self.root)
