"""Shared fixtures. Every test gets its own project and neighboring scratch space."""

from pathlib import Path
import tempfile
import unittest


class ProjectTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "fictional project"
        self.root.mkdir()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def snapshot(self):
        """Capture the temporary project's paths, modification times and bytes."""
        return {
            path.relative_to(self.root): (
                path.stat().st_mtime_ns,
                path.read_bytes() if path.is_file() else None,
            )
            for path in self.root.rglob("*")
        }

    def add_profile(self, name="field-work"):
        return self.write(f"profiles/{name}.toml", f"""\
name = "{name}"
summary = "short"
skills = "tools"
sections = ["skills", "projects", "summary", "experience", "education"]
projects = ["zinnia", "apple"]
experience = ["garden", "orchard"]
""")

    def add_content(self):
        for path in (
            "shared/contact", "shared/education", "shared/projects-heading",
            "shared/experience-heading", "skills/tools", "summaries/short",
            "projects/zinnia", "projects/apple", "experience/garden", "experience/orchard",
        ):
            self.write(f"content/{path}.md", "# Fictional example — café\n")

    def add_letter(self):
        path = self.add_profile("arts")
        with path.open("a", encoding="utf-8") as profile:
            profile.write('cover_letter = "studio"\n')
        self.write("content/shared/contact.md", "# Avery Example\n\nSample City\n")
        self.write("content/cover-letters/greeting.md", "Dear Hiring Manager,")
        self.write("content/cover-letters/opening.md", "Applying for {{role}} at {{company}}.")
        self.write("content/cover-letters/opening-role.md", "Applying for {{role}}.")
        self.write("content/cover-letters/opening-general.md", "I welcome a conversation.")
        self.write("content/cover-letters/bodies/studio.md", "One **example**.\n\nAnother paragraph.")
        self.write("content/cover-letters/closing.md", "Thank you.\n\nSincerely,")

    def link(self, relative, target):
        link = self.root / relative
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            link.symlink_to(target, target_is_directory=target.is_dir())
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"symlinks unavailable: {error}")
