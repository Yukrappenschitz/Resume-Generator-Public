from pathlib import Path
from unittest.mock import patch

from src.config import InputError, load_profile
from src.validation import validate_content, validate_profile
from tests.fixtures import ProjectTestCase


class ValidationTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.add_profile()
        self.data = load_profile(self.root, "field-work")

    def profile(self, **changes):
        return validate_profile("field-work", self.data | changes)

    def test_required_fields_and_unexpected_fields(self):
        for field in self.data:
            incomplete = self.data.copy()
            del incomplete[field]
            with self.subTest(field=field), self.assertRaisesRegex(InputError, field):
                validate_profile("field-work", incomplete)
        with self.assertRaisesRegex(InputError, "unexpected"):
            self.profile(extra=True)

    def test_name_must_match_stem(self):
        with self.assertRaisesRegex(InputError, "filename"):
            self.profile(name="other")

    def test_identifiers_cannot_supply_paths_or_non_strings(self):
        for field in ("name", "summary", "skills", "projects", "experience"):
            for item in ("", "..", "../x", r"..\x", "/x", "a.md", "a--b", "A", "a\n", 2, {}):
                value = [item] if field in ("projects", "experience") else item
                with self.subTest(field=field, item=item), self.assertRaisesRegex(InputError, field):
                    self.profile(**{field: value})

    def test_header_selectors(self):
        with self.assertRaisesRegex(InputError, "requires display_name"):
            self.profile(resume_title="books")
        for key in ("display_name", "resume_title", "resume_contact"):
            with self.subTest(key=key), self.assertRaisesRegex(InputError, key):
                self.profile(**{"display_name": "reader", key: "../outside"})

    def test_array_types_and_duplicates(self):
        for field in ("sections", "projects", "experience"):
            for value in ("word", 1, [False], [["nested"]], {}):
                with self.subTest(field=field, value=value), self.assertRaisesRegex(InputError, field):
                    self.profile(**{field: value})
            with self.subTest(field=field), self.assertRaisesRegex(InputError, "duplicate"):
                self.profile(**{field: self.data[field] * 2})

    def test_empty_unknown_and_automatic_sections(self):
        for sections in ([], ["hobbies"], ["contact"]):
            with self.subTest(sections=sections), self.assertRaisesRegex(InputError, "sections"):
                self.profile(sections=sections)

    def test_groups_and_arrays_must_agree(self):
        for group in ("experience", "projects"):
            without_group = [s for s in self.data["sections"] if s != group]
            with self.assertRaisesRegex(InputError, group):
                self.profile(sections=without_group)
            with self.assertRaisesRegex(InputError, group):
                self.profile(**{group: []})

    def test_contact_then_ordered_sections_and_entries(self):
        profile = self.profile(sections=self.data["sections"] + ["languages", "future-goal"])
        self.assertEqual([p.as_posix() for p in profile.content_paths()], [
            "content/shared/contact.md",
            "content/skills/tools.md",
            "content/shared/projects-heading.md",
            "content/projects/zinnia.md",
            "content/projects/apple.md",
            "content/summaries/short.md",
            "content/shared/experience-heading.md",
            "content/experience/garden.md",
            "content/experience/orchard.md",
            "content/shared/education.md",
            "content/shared/languages.md",
            "content/shared/future-goal.md",
        ])

    def test_omitted_sections_still_require_both_selectors(self):
        self.add_content()
        profile = self.profile(sections=["education"], projects=[], experience=[], skills="missing")
        self.assertEqual(len(profile.content_paths()), 2)
        errors, _ = validate_content(self.root, [profile])
        self.assertEqual(len(errors), 1)
        self.assertIn("missing.md", errors[0])

    def test_missing_files_blank_and_invalid_utf8(self):
        self.add_content()
        (self.root / "content/shared/contact.md").unlink()
        self.write("content/shared/education.md", " \n\t")
        (self.root / "content/experience/garden.md").write_bytes(b"\xff")
        profile = self.profile(projects=["missing-project"], experience=["missing-job", "garden"])
        errors, _ = validate_content(self.root, [profile])
        self.assertEqual(len(errors), 5)
        for problem in ("contact.md", "blank", "UTF-8", "missing-project.md", "missing-job.md"):
            self.assertIn(problem, " ".join(errors))

    def test_drafts_reported_once_and_unreferenced_files_skipped(self):
        self.add_content()
        self.write("content/shared/contact.md", "TODO fictional draft")
        self.write("content/projects/unused.md", "TODO")
        self.write("content/experience/unselected.md", "")
        errors, drafts = validate_content(self.root, [self.profile(), self.profile()])
        self.assertEqual(errors, [])
        self.assertEqual(drafts, [Path("content/shared/contact.md")])

    def test_bom_only_and_null_containing_markdown_are_invalid(self):
        self.add_content()
        self.write("content/shared/education.md", "\ufeff \n")
        self.write("content/skills/tools.md", "private\x00text")
        before = self.snapshot()
        errors, _ = validate_content(self.root, [self.profile()])
        self.assertEqual(len(errors), 2)
        self.assertIn("education.md is blank", errors[0])
        self.assertIn("tools.md contains a null character", errors[1])
        self.assertNotIn("private", str(errors))
        self.assertEqual(before, self.snapshot())

    def test_markdown_conflict_reported_without_reading_copy(self):
        self.add_content()
        self.write("content/projects/apple.sync-conflict-123.md", "TODO")
        errors, drafts = validate_content(self.root, [self.profile()])
        self.assertEqual(len(errors), 1)
        self.assertIn("Syncthing", errors[0])
        self.assertFalse(drafts)

    def test_linked_content_files_rejected(self):
        self.add_content()
        self.link("content/projects/alias.md", self.root / "content/shared/contact.md")
        self.link("content/skills/alias.md", self.root.parent / "outside.md")
        errors, _ = validate_content(self.root, [self.profile(projects=["alias"], skills="alias")])
        self.assertEqual(len(errors), 2)
        self.assertTrue(all("symlink" in error for error in errors))

    def test_linked_content_subdirectory_rejected(self):
        self.add_content()
        projects = self.root / "content/projects"
        outside = self.root.parent / "outside"
        projects.rename(outside)
        self.link("content/projects", outside)
        errors, _ = validate_content(self.root, [self.profile()])
        self.assertEqual(len(errors), 1)
        self.assertIn("projects", errors[0])

    def test_linked_content_root_rejected(self):
        self.link("content", self.root.parent)
        errors, _ = validate_content(self.root, [self.profile()])
        self.assertTrue(errors)
        self.assertTrue(all("content must be a real directory" in e for e in errors))

    def test_unreadable_file_diagnostics(self):
        self.add_content()
        with patch.object(Path, "read_text", side_effect=PermissionError("private message")):
            errors, _ = validate_content(self.root, [self.profile()])
        self.assertIn("permissions", errors[0])
        self.assertNotIn("private message", " ".join(errors))
