"""Exact Markdown and read-only behavior in isolated fictional projects."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from src.config import InputError
from src.generator import assemble_resume
from tests.fixtures import ProjectTestCase


class AssemblyTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.add_profile()
        self.write("profiles/brief.toml", """\
name = "brief"
summary = "other"
skills = "tools"
sections = ["summary", "experience", "projects"]
projects = ["apple"]
experience = ["orchard"]
""")
        fragments = {
            "shared/contact": "# Alex Example",
            "shared/education": "## Education\n\nExample Academy",
            "shared/projects-heading": "## Selected Projects",
            "shared/experience-heading": "## Work",
            "skills/tools": "## Skills\n\n- **Sketching**",
            "summaries/short": "## Summary\n\nField notes.",
            "summaries/other": "## Summary\n\nOther notes.",
            "projects/zinnia": "### Zinnia",
            "projects/apple": "### Apple\n\n- *Café* — [notes](https://example.org)",
            "experience/garden": "### Garden",
            "experience/orchard": "### Orchard",
        }
        for path, text in fragments.items():
            self.write(f"content/{path}.md", text)

    def test_exact_output_in_profile_order(self):
        self.assertEqual(assemble_resume(self.root, "field-work"), """\
# Alex Example

## Skills

- **Sketching**

## Selected Projects

### Zinnia

### Apple

- *Café* — [notes](https://example.org)

## Summary

Field notes.

## Work

### Garden

### Orchard

## Education

Example Academy
""")

    def test_alternate_selector_reordering_and_omissions(self):
        self.assertEqual(assemble_resume(self.root, "brief"), """\
# Alex Example

## Summary

Other notes.

## Work

### Orchard

## Selected Projects

### Apple

- *Café* — [notes](https://example.org)
""")

    def test_reversed_experience_alternate_skills_and_shared_sections(self):
        self.write("profiles/reordered.toml", """\
name = "reordered"
summary = "short"
skills = "alternate"
sections = ["languages", "experience", "future-goal", "skills"]
projects = []
experience = ["orchard", "garden"]
""")
        self.write("content/shared/languages.md", "## Languages")
        self.write("content/shared/future-goal.md", "## Goal")
        self.write("content/skills/alternate.md", "## Other skills")
        self.assertEqual(
            assemble_resume(self.root, "reordered"),
            "# Alex Example\n\n## Languages\n\n## Work\n\n### Orchard\n\n"
            "### Garden\n\n## Goal\n\n## Other skills\n",
        )

    def test_mixed_line_endings_and_empty_boundaries(self):
        contact = self.root / "content/shared/contact.md"
        contact.write_bytes(b"\r\n\r# Example  \r\nSecond line\rThird line\n\r\n")
        summary = self.root / "content/summaries/other.md"
        summary.write_bytes(b"\n\n    Indented\n\n\n- Item\r\n\r\n")
        self.write("content/projects/apple.md", "\n\nLast line  \n\n")
        self.assertEqual(
            assemble_resume(self.root, "brief"),
            "# Example  \nSecond line\nThird line\n\n"
            "    Indented\n\n\n- Item\n\n## Work\n\n### Orchard\n\n"
            "## Selected Projects\n\nLast line  \n",
        )

    def test_draft_markers_and_template_like_text_remain_literal(self):
        text = "TODO {{name}} $HOME\n\n\t- literal text"
        self.write("content/projects/apple.md", text)
        self.assertTrue(assemble_resume(self.root, "brief").endswith(f"\n\n{text}\n"))

    def test_only_the_initial_utf8_bom_is_removed_from_each_fragment(self):
        self.write("content/projects/apple.md", "\ufeff  Café\ufeff  \n")
        before = self.snapshot()
        self.assertTrue(assemble_resume(self.root, "brief").endswith("\n\n  Café\ufeff  \n"))
        self.assertEqual(before, self.snapshot())

    def test_matching_text_in_distinct_files_is_never_deduplicated(self):
        for project in ("zinnia", "apple"):
            self.write(f"content/projects/{project}.md", "Identical line.")
        result = assemble_resume(self.root, "field-work")
        self.assertIn("Identical line.\n\nIdentical line.", result)

    def test_shared_edits_update_both_profiles_on_the_next_call(self):
        names = ("field-work", "brief")
        before = {name: assemble_resume(self.root, name) for name in names}
        updated = "### Orchard\n\n- Updated **shared** wording."
        self.write("content/experience/orchard.md", updated)
        for name in names:
            self.assertEqual(before[name].count("### Orchard"), 1)
            self.assertEqual(
                assemble_resume(self.root, name),
                before[name].replace("### Orchard", updated),
            )

    def test_repeated_calls_are_silent_and_leave_all_files_untouched(self):
        self.write("generated-resumes/2000-01-01/brief/resume.md", "earlier copy")
        before = self.snapshot()
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            first = assemble_resume(self.root, "brief")
            second = assemble_resume(self.root, "brief")
        self.assertEqual(first.encode("utf-8"), second.encode("utf-8"))
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(before, self.snapshot())

    def test_validated_content_is_read_only_once(self):
        read = Path.read_text
        with patch.object(Path, "read_text", autospec=True, side_effect=read) as reader:
            assemble_resume(self.root, "field-work")
        paths = [call.args[0] for call in reader.call_args_list]
        self.assertIn(self.root / "content/shared/contact.md", paths)
        self.assertEqual(len(paths), len(set(paths)))
        self.assertFalse((self.root / "generated-resumes").exists())

    def test_unselected_files_and_other_profile_errors_do_not_block_assembly(self):
        expected = assemble_resume(self.root, "brief")
        self.write("profiles/field-work.toml", "invalid")
        self.write("profiles/field-work.sync-conflict-123.toml", "conflict")
        self.write("content/projects/zinnia.md", "")
        self.assertEqual(assemble_resume(self.root, "brief"), expected)

    def test_invalid_profile_or_reference_raises_before_returning_markdown(self):
        for name in ("../brief", "missing"):
            with self.subTest(name=name), self.assertRaises(InputError):
                assemble_resume(self.root, name)
        self.write("profiles/brief.toml", 'name = "brief"')
        with self.assertRaisesRegex(InputError, "summary"):
            assemble_resume(self.root, "brief")

    def test_missing_blank_and_invalid_content_is_never_silently_skipped(self):
        (self.root / "content/projects/apple.md").unlink()
        self.write("content/shared/contact.md", " \n\t")
        (self.root / "content/skills/tools.md").write_bytes(b"\xff")
        before = self.snapshot()
        with self.assertRaises(InputError) as caught:
            assemble_resume(self.root, "brief")
        for part in ("apple.md", "contact.md", "tools.md"):
            self.assertIn(part, str(caught.exception))
        self.assertNotIn("Other notes", str(caught.exception))
        self.assertEqual(before, self.snapshot())

    def test_syncthing_conflicts_block_assembly_and_are_preserved(self):
        for conflict in ("profiles/brief.sync-conflict-123.toml",
                         "content/projects/apple.sync-conflict-123.md"):
            with self.subTest(conflict=conflict):
                copy = self.write(conflict, "conflicting draft")
                before = self.snapshot()
                with self.assertRaisesRegex(InputError, "Syncthing"):
                    assemble_resume(self.root, "brief")
                self.assertEqual(before, self.snapshot())
                copy.unlink()
