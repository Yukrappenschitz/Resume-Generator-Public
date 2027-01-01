"""Check project Git rules in a fresh, disposable repository."""

import os
from pathlib import Path
import shutil
import subprocess
import unittest

from tests.fixtures import ProjectTestCase


@unittest.skipUnless(shutil.which("git"), "requires Git to check repository rules")
class GitRulesTests(ProjectTestCase):
    def git(self, *args):
        # Never inherit a caller's repository, index or personal ignore rules.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   XDG_CONFIG_HOME=str(self.root.parent))
        return subprocess.check_output(
            ["git", *args], cwd=self.root, env=env, text=True, timeout=10,
        ).splitlines()

    def setUp(self):
        super().setUp()
        self.git("init", "--quiet")
        for name in (".gitignore", ".gitattributes"):
            shutil.copyfile(Path(__file__).resolve().parents[1] / name, self.root / name)

    def test_only_examples_are_visible(self):
        private = [
            "filenames.toml", "filenames.sync-conflict-123.toml",
            "generated-cover-letters/2001-01-02/arts/EXAMPLE,ALEX COVER LETTER Arts Studio.docx",
            "import/original.md", "import/nested/original.pdf",
            "import/nested/.gitkeep", "import/original.sync-conflict-123.md",
            "content/shared/contact.md", "profiles/custom.toml",
            "templates/resume.docx", "templates/cover-letter.docx",
            "generated-resumes/2001-01-02/general/resume.docx",
            "generated-resumes/2001-01-02/general/resume.md",
            "generated-cover-letters/2001-01-02/software/cover-letter-v2.md",
        ]
        visible = [
            "examples/filenames.toml",
            "import/.gitkeep", "examples/content/shared/contact.md",
            "examples/profiles/general.toml",
        ]
        self.assertEqual(self.git("check-ignore", "--", *private, *visible), private)
