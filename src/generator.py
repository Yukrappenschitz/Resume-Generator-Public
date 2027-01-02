"""Assemble local resumes in memory without printing or saving them."""

from pathlib import Path

from src.config import InputError, discover_profiles
from src.validation import Profile, collect_content, read_profile


def assemble_resume(root: Path, name: str) -> str:
    """Return Markdown for one profile, or raise InputError without partial output."""
    _, errors = discover_profiles(root, only=name)
    if errors:
        raise InputError("\n".join(errors))

    profile = read_profile(root, name)
    content, errors = collect_content(root, [profile])
    if errors:
        raise InputError("\n".join(errors))
    return assemble_markdown(profile, content)


def assemble_markdown(profile: Profile, content: dict[Path, str]) -> str:
    """Join one profile's fragments from an already validated set of inputs."""
    # The reader normalizes CRLF and CR to LF. Strip only newlines so that
    # indentation and the two trailing spaces of a Markdown hard break survive.
    fragments = []
    if name_path := profile.name_path():
        heading = "# " + content[name_path].strip()
        if title_path := profile.title_path():
            heading += " - " + content[title_path].strip()
        fragments.append(heading)
    fragments.append(content[profile.contact_path()].strip("\n"))
    fragments.extend(content[path].strip("\n") for path in profile.section_paths())
    return "\n\n".join(fragments) + "\n"
