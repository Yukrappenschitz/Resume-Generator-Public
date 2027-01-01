"""Check the installed console script and builds of a fictional checkout."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import unittest
import zipfile

from tests.fixtures import ProjectTestCase


@unittest.skipUnless(shutil.which("uv"), "requires uv for offline installation and builds")
class EntryPointTests(ProjectTestCase):
    def setUp(self):
        super().setUp()
        project = Path(__file__).resolve().parents[1]
        for name in ("pyproject.toml", "uv.lock", "README.md"):
            shutil.copyfile(project / name, self.root / name)
        (self.root / "src").mkdir()
        for module in (project / "src").glob("*.py"):
            shutil.copyfile(module, self.root / "src" / module.name)

    def uv(self, command, *args, bytecode=False):
        # Keep the nested uv run independent of the developer's active environment.
        env = {k: v for k, v in os.environ.items() if not k.startswith("UV_")}
        env.pop("VIRTUAL_ENV", None)
        env.pop("PYTHONPATH", None)
        if bytecode:
            env.pop("PYTHONDONTWRITEBYTECODE", None)
        else:
            env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [
                "uv", command, "--offline", "--no-cache", "--no-python-downloads",
                "--python", sys.executable, *args,
            ],
            cwd=self.root.parent, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_locked_offline_entry_point_finds_the_editable_project(self):
        self.add_profile("fictional-profile")
        before = self.snapshot()
        output = self.uv("run", "--locked", "--isolated", "--project", self.root,
                         "resume-generator", "--list-profiles")
        self.assertEqual(output, "fictional-profile\n")
        self.assertEqual(self.snapshot(), before)

    def test_normal_installed_validation_only_allows_bytecode_cache_changes(self):
        self.add_profile()
        self.add_content()
        self.write("generated-resumes/2001-01-02/field-work/resume.md", "history")
        before = self.snapshot()
        output = self.uv("run", "--locked", "--isolated", "--project", self.root,
                         "resume-generator", "--validate", bytecode=True)
        self.assertEqual(output, "Validated 1 profile. Draft files: 0.\n")
        after = self.snapshot()
        for path, state in before.items():
            if path != Path("src"):  # Creating __pycache__ can change the directory mtime.
                self.assertEqual(after.get(path), state, path)
        for path in after.keys() - before.keys():
            self.assertTrue(path.is_relative_to("src/__pycache__"), path)

    def test_builds_exclude_private_project_data(self):
        marker = "fictional-private-document-marker"
        for path in (
            "filenames.toml", "profiles/arts.toml", "content/shared/contact.md", "import/example.pdf",
            "generated-resumes/2001-01-02/arts/resume.md",
            "generated-resumes/2001-01-02/arts/resume.docx",
            "generated-cover-letters/2001-01-02/arts/cover-letter.docx",
            "templates/resume.docx",
            "generated-cover-letters/2001-01-02/arts/cover-letter.md",
        ):
            self.write(path, marker)
        output = self.root.parent / "dist"
        self.uv("build", "--out-dir", output, self.root)
        wheel, = output.glob("*.whl")
        source, = output.glob("*.tar.gz")
        with zipfile.ZipFile(wheel) as package:
            self.assertIn("src/main.py", package.namelist())
            for name in package.namelist():
                self.assertNotIn(marker.encode(), package.read(name), name)
        with tarfile.open(source) as package:
            self.assertTrue(any(name.endswith("/src/main.py") for name in package.getnames()))
            for member in package:
                if member.isfile():
                    self.assertNotIn(marker.encode(), package.extractfile(member).read(), member.name)
