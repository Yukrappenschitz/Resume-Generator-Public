"""Render Markdown locally through Pandoc without exposing text on the CLI."""

from io import BytesIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from src.config import InputError, directory_entries


def render_word(root: Path, markdown: str, *, letter: bool) -> bytes:
    command = [
        "pandoc", "--sandbox", "--fail-if-warnings",
        "--from=commonmark-raw_html", "--to=docx",
    ]
    # Only use explicitly designated local templates. Never search imports.
    folder = Path("templates")
    reference = folder / ("cover-letter.docx" if letter else "resume.docx")
    if (root / folder).exists() or (root / folder).is_symlink():
        for path in directory_entries(root, folder):
            if ".sync-conflict-" in path.name:
                raise InputError("resolve the Syncthing conflict under templates/")
            if path == root / reference:
                if not path.is_file(follow_symlinks=False):
                    raise InputError(f"{reference} must be a regular file")
                command.append(f"--reference-doc={path.absolute()}")
    # Fixed timestamps keep repeated conversions comparable across processes.
    try:
        # Ignore any personal reference.docx in the user's Pandoc data directory.
        with TemporaryDirectory() as data_dir:
            result = subprocess.run(
                [*command, f"--data-dir={data_dir}"], input=markdown.encode("utf-8"),
                capture_output=True, check=True, timeout=60,
                env={**os.environ, "SOURCE_DATE_EPOCH": "946684800"},
            )
        with ZipFile(BytesIO(result.stdout)) as document:
            document.read("word/document.xml")
        return result.stdout
    except FileNotFoundError:
        raise InputError("install Pandoc or use --markdown-only") from None
    except (OSError, subprocess.SubprocessError, BadZipFile, KeyError):
        raise InputError(
            "DOCX conversion failed. Check Pandoc and Markdown resources or use --markdown-only"
        ) from None
