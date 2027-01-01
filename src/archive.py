"""Store immutable, dated Markdown and DOCX snapshots in the local project."""

import re
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

from src.config import InputError, directory_entries, identifier


# Version 1 has no suffix. Ignore unrelated files, v1 and zero-padded numbers.
VERSION = r"(?:-v([2-9]|[1-9][0-9]+))?"
SNAPSHOT = re.compile(
    r"(resume|cover-letter|.+?,.+? (?:RESUME|COVER LETTER) .+?)" + VERSION + r"\.(?:md|docx)"
)


def filename_base(owner: str | None, profile: str, *, company: str | None = None) -> str:
    """None denotes a resume. An empty company denotes an untargeted letter."""
    if owner is None:
        return "resume" if company is None else "cover-letter"
    kind = "RESUME" if company is None else "COVER LETTER"
    base = f"{owner} {kind} {profile.replace('-', ' ').title()}"
    if company and company.strip():
        label = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "-", company.strip()).rstrip(" .")
        # Reserve the suffix for archive numbering, even in company names.
        label = re.sub(r"-v(?=[0-9]+$)", " v", label, flags=re.I)
        if not label:
            raise InputError("company needs a usable filename label")
        base += " " + label
    if ".sync-conflict-" in base.lower() or len(base.encode("utf-8")) > 235:
        raise InputError("filename is too long or contains a reserved conflict marker")
    return base


def _ensure_directory(root: Path, relative: Path) -> None:
    # Check each level before creating a child. mkdir(parents=True) could
    # otherwise follow a link and create directories outside the archive.
    current = root
    for part in relative.parts:
        current /= part
        try:
            current.mkdir(exist_ok=True)
            if not current.is_dir(follow_symlinks=False) or current.is_junction():
                raise InputError(f"{current.relative_to(root)} must be a real directory")
        except OSError:
            raise InputError(f"cannot create archive directory {current.relative_to(root)}") from None


def _versions(root: Path, directory: Path, stem: str) -> list[tuple[int, Path, str]]:
    versions = []
    for path in directory_entries(root, directory):
        relative = path.relative_to(root)
        if ".sync-conflict-" in path.name:
            raise InputError(f"resolve Syncthing conflict at {relative}")
        match = SNAPSHOT.fullmatch(path.name)
        if not match:
            continue
        kind = "RESUME" if stem == "resume" else "COVER LETTER"
        if match[1] != stem and f" {kind} " not in match[1]:
            continue
        try:
            regular = path.is_file(follow_symlinks=False)
        except OSError:
            raise InputError(f"cannot inspect {relative}") from None
        if not regular:
            raise InputError(f"{relative} must be a regular snapshot file")
        versions.append((int(match[2] or 1), relative, match[1]))
    return sorted(versions)


def _publish(root: Path, relative: Path, payload: bytes) -> bool:
    """Expose only complete snapshots. Return False if another writer won."""
    # Opening the final name with xb would expose an empty or partial file
    # to a second generator. A hard link creates the name atomically and
    # exclusively. Removing the temporary name leaves the snapshot intact.
    target = root / relative
    created = None
    try:
        with NamedTemporaryFile(
            dir=target.parent, prefix=".resume-", suffix=".tmp", delete_on_close=False
        ) as temporary:
            temporary.write(payload)
            temporary.close()
            try:
                target.hardlink_to(temporary.name)
            except FileExistsError:
                created = False
            else:
                created = True
    except OSError:
        # Once linking has finished, only temporary-name cleanup remains.
        if created is not None:
            outcome = "created" if created else "filename collision at"
            raise InputError(
                f"{outcome} {relative}, but temporary file cleanup failed. "
                "Do not edit leftover temporary files. Check permissions and retry."
            ) from None
        raise InputError(
            f"cannot save {relative}, check space, permissions and hard link support"
        ) from None
    return created


def archive_resume(root: Path, name: str, markdown: str, *, day: date,
                   base: str = "resume") -> tuple[Path, bool]:
    """Return the project-relative snapshot path and whether it was created."""
    return _archive(root, name, markdown, day, "resume", base)


def archive_cover_letter(root: Path, name: str, markdown: str, *, day: date,
                         base: str = "cover-letter") -> tuple[Path, bool]:
    return _archive(root, name, markdown, day, "cover-letter", base)


def _archive(root: Path, name: str, markdown: str, day: date, stem: str,
             base: str) -> tuple[Path, bool]:
    identifier(name, "profile name")
    if not base or re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', base):
        raise InputError("invalid snapshot filename")
    directory = Path(f"generated-{stem}s") / date.isoformat(day) / name
    payload = markdown.encode("utf-8")
    _ensure_directory(root, directory)

    last_collision = None
    while True:
        versions = _versions(root, directory, stem)
        for _, relative, _ in versions:
            if relative.suffix != ".md":
                continue
            try:
                if (root / relative).read_bytes() == payload:
                    return relative, False
            except OSError:
                raise InputError(f"cannot compare {relative}, check file permissions") from None

        # Never fill gaps. Even if v2 is missing, v10 must be followed by v11.
        matching = [number for number, _, label in versions if label.casefold() == base.casefold()]
        version = max(matching, default=0) + 1
        filename = f"{base}.md" if version == 1 else f"{base}-v{version}.md"
        relative = directory / filename
        if relative == last_collision:
            raise InputError(f"unresolved filename conflict at {relative}, inspect the archive")
        if _publish(root, relative, payload):
            return relative, True
        # A concurrent writer may have saved our exact bytes. Rescan before
        # choosing the next version, even if the conflicting name was v1.
        last_collision = relative


def archive_word(root: Path, markdown_path: Path, payload: bytes) -> tuple[Path, bool]:
    """Publish beside a path returned by the Markdown writer, including on retry."""
    target = markdown_path.with_suffix(".docx")
    stem = "resume" if target.parts[0] == "generated-resumes" else "cover-letter"
    for attempt in range(2):
        versions = _versions(root, target.parent, stem)
        if any(path == target for _, path, _ in versions):
            try:
                if (root / target).read_bytes() == payload:
                    return target, False
            except OSError:
                raise InputError(f"cannot compare {target}") from None
            raise InputError(f"{target} differs from this conversion, preserving the existing file")
        if attempt == 0 and _publish(root, target, payload):
            return target, True
    raise InputError(f"unresolved filename conflict at {target}, inspect the archive")
