"""Cover letters use fictional data, with all application fields in one paragraph."""

from src.config import InputError
from src.cover_letter import (
    CLOSING, CONTACT, GREETING, OPENING, assemble_cover_letter, body_path, letter_paths,
)
from src.validation import collect_markdown, read_profile
from tests.fixtures import ProjectTestCase


class CoverLetterTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.add_letter()
        self.content, errors = collect_markdown(self.root, letter_paths("studio"))
        self.assertEqual(errors, [])

    def render(self, company="Example Studio", role="Designer"):
        return assemble_cover_letter("studio", self.content, company=company, role=role)

    def test_exact_text_and_automatic_signature(self):
        before = self.snapshot()
        self.assertEqual(self.render(), (
            "# Avery Example\n\nSample City\n\nDear Hiring Manager,\n\n"
            "Applying for Designer at Example Studio.\n\n"
            "One **example**.\n\nAnother paragraph.\n\n"
            "Thank you.\n\nSincerely,  \nAvery Example\n"
        ))
        self.assertEqual(before, self.snapshot())

    def test_only_the_first_paragraph_changes_between_applications(self):
        first = self.render().split("\n\n")
        second = self.render("Café & Co.", "Writer").split("\n\n")
        self.assertEqual(second[3], "Applying for Writer at Café & Co.")
        self.assertEqual(first[:3], second[:3])
        self.assertEqual(first[4:], second[4:])

    def test_only_the_contact_heading_controls_the_signature(self):
        self.content[CONTACT] = "# Taylor Sample\n\nCity"
        self.assertTrue(self.render().endswith("Sincerely,  \nTaylor Sample\n"))
        self.content[CONTACT] = "Missing heading"
        with self.assertRaisesRegex(InputError, "contact.md"):
            self.render()

    def test_fields_in_other_fragments_are_rejected(self):
        for path in (CLOSING, GREETING, CONTACT, body_path("studio")):
            original = self.content[path]
            with self.subTest(path=path), self.assertRaisesRegex(InputError, "misplaced"):
                self.content[path] += "\n\n{{company}}"
                self.render()
            self.content[path] = original

    def test_opening_requires_one_paragraph_and_exactly_two_known_fields(self):
        for text in (
            "{{role}}", "{{role}} and {{role}} at {{company}}",
            "{{role}} at {{company}} for {{manager}}", "{{role}}\n \n{{company}}",
            "{{role}} at {{{company}}}",
        ):
            with self.subTest(text=text), self.assertRaisesRegex(InputError, "opening.md"):
                self.content[OPENING] = text
                self.render()

    def test_greeting_cannot_include_a_separate_introductory_paragraph(self):
        self.content[GREETING] = "Hello,\n \nA second paragraph."
        with self.assertRaisesRegex(InputError, "greeting.md"):
            self.render()

    def test_blank_multiline_and_recursive_fields_are_rejected(self):
        for value in ("", "  ", "First\n\nLater", "A\rB", "A\u2028B", "{{company}}", "A\x00"):
            with self.subTest(value=value):
                if value.strip():
                    with self.assertRaises(InputError):
                        self.render(company=value)
                with self.assertRaises(InputError):
                    self.render(role=value)

    def test_selector_cannot_supply_a_path(self):
        path = self.root / "profiles/arts.toml"
        path.write_text(path.read_text(encoding="utf-8").replace('"studio"', '"../other"'),
                        encoding="utf-8")
        with self.assertRaisesRegex(InputError, "cover_letter"):
            read_profile(self.root, "arts")

    def test_unencodable_flag_values_are_input_errors(self):
        for field in ("company", "role"):
            with self.subTest(field=field), self.assertRaisesRegex(InputError, "UTF-8"):
                self.render(**{field: "Private\udcff"})

    def test_utf8_signature_on_contact_file_is_not_part_of_the_name(self):
        self.write("content/shared/contact.md", "\ufeff# Avery Example\n\nCafé")
        self.content, errors = collect_markdown(self.root, letter_paths("studio"))
        self.assertEqual(errors, [])
        self.assertTrue(self.render().endswith("  \nAvery Example\n"))

    def test_missing_body_and_conflict_are_reported(self):
        conflict = self.write("content/cover-letters/opening.sync-conflict-123.md", "preserve me")
        _, errors = collect_markdown(self.root, letter_paths("absent"))
        self.assertTrue(any("absent.md" in error for error in errors))
        self.assertTrue(any("Syncthing" in error for error in errors))
        self.assertEqual(conflict.read_text(encoding="utf-8"), "preserve me")
