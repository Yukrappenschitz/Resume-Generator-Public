"""Check profile fields and the Markdown files they reference."""

from dataclasses import dataclass
from pathlib import Path

from src.config import (
    InputError, directory_entries, discover_profiles, identifier, load_profile, read_input,
)


FIELDS = ("name", "summary", "skills", "sections", "projects", "experience")
SECTIONS = ("summary", "future-goal", "projects", "experience", "skills", "education", "languages")


@dataclass(frozen=True)
class Profile:
    name: str
    summary: str
    skills: str
    sections: tuple[str, ...]
    projects: tuple[str, ...]
    experience: tuple[str, ...]
    cover_letter: str | None = None
    display_name: str | None = None
    resume_title: str | None = None
    resume_contact: str | None = None

    def name_path(self) -> Path | None:
        return Path("content/names") / f"{self.display_name}.md" if self.display_name else None

    def title_path(self) -> Path | None:
        return Path("content/titles") / f"{self.resume_title}.md" if self.resume_title else None

    def contact_path(self) -> Path:
        if self.resume_contact:
            return Path("content/contacts") / f"{self.resume_contact}.md"
        return Path("content/shared/contact.md")

    def selector_paths(self) -> dict[str, Path]:
        return {
            "summary": Path("content/summaries") / f"{self.summary}.md",
            "skills": Path("content/skills") / f"{self.skills}.md",
        }

    def content_paths(self) -> tuple[Path, ...]:
        """Resolve the selection in display order, without reading or joining text."""
        header = (self.name_path(), self.title_path(), self.contact_path())
        return tuple(path for path in header if path) + self.section_paths()

    def section_paths(self) -> tuple[Path, ...]:
        shared = Path("content/shared")
        selectors = self.selector_paths()
        paths = []
        for section in self.sections:
            if section in selectors:
                paths.append(selectors[section])
            elif section in ("projects", "experience"):
                paths.append(shared / f"{section}-heading.md")
                entries = self.projects if section == "projects" else self.experience
                paths.extend(Path("content") / section / f"{entry}.md" for entry in entries)
            else:
                paths.append(shared / f"{section}.md")
        return tuple(paths)


def _identifiers(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise InputError(f"{field} must be an array of identifiers")
    items = []
    seen = set()
    for index, item in enumerate(value):
        label = f"{field}[{index}]"
        entry = identifier(item, label)
        if entry in seen:
            raise InputError(f"{label} is a duplicate, remove the repeated identifier")
        if field == "sections" and entry not in SECTIONS:
            raise InputError(f"{label} must be one of {', '.join(SECTIONS)} (contact is automatic)")
        items.append(entry)
        seen.add(entry)
    return tuple(items)


def validate_profile(name: str, data: dict[str, object]) -> Profile:
    """Validate identifiers before using any values to construct file paths."""
    for field in FIELDS:
        if field not in data:
            raise InputError(f"missing required field '{field}'")
    optional = ("cover_letter", "display_name", "resume_title", "resume_contact")
    if data.keys() - set(FIELDS) - set(optional):
        raise InputError(f"unexpected fields, allowed keys are {', '.join(FIELDS + optional)}")
    if "resume_title" in data and "display_name" not in data:
        raise InputError("resume_title requires display_name")
    if identifier(data["name"], "name") != name:
        raise InputError(f"name must match the filename stem '{name}'")
    profile = Profile(
        name=name,
        summary=identifier(data["summary"], "summary"),
        skills=identifier(data["skills"], "skills"),
        sections=_identifiers(data["sections"], "sections"),
        projects=_identifiers(data["projects"], "projects"),
        experience=_identifiers(data["experience"], "experience"),
        **{key: identifier(data[key], key) for key in optional if key in data},
    )
    if not profile.sections:
        raise InputError("sections must contain at least one section")
    for group in ("projects", "experience"):
        if (group in profile.sections) != bool(data[group]):
            raise InputError(f"include '{group}' in sections exactly when its array has entries")
    return profile


def read_profile(root: Path, name: str) -> Profile:
    """Parse and validate one profile, identifying its file in diagnostics."""
    data = load_profile(root, name)
    try:
        return validate_profile(name, data)
    except InputError as error:
        raise InputError(f"profiles/{name}.toml: {error}") from None


def resume_paths(profiles: list[Profile]) -> set[Path]:
    required = set()
    for profile in profiles:
        required.update(profile.content_paths())
        # Both selectors are required even when their sections are hidden.
        required.update(profile.selector_paths().values())
    return required


def collect_content(root: Path, profiles: list[Profile]) -> tuple[dict[Path, str], list[str]]:
    return collect_markdown(root, resume_paths(profiles))


def _markdown_directories(root: Path, required: set[Path]) -> tuple[set[Path], list[str]]:
    """Return readable directories and report any conflict copies by name."""
    errors = []
    checked_directories = set()
    for directory in sorted({path.parent for path in required}):
        try:
            entries = directory_entries(root, directory)
        except InputError as error:
            if str(error) not in errors:
                errors.append(str(error))
            continue
        checked_directories.add(directory)
        for entry in entries:
            if ".sync-conflict-" in entry.name and entry.suffix == ".md":
                errors.append(f"resolve Syncthing conflict at {entry.relative_to(root)}")
    return checked_directories, errors


def recheck_sources(root: Path, name: str, required: set[Path]) -> None:
    """Catch late conflicts without rereading the validated document text."""
    _, profile_errors = discover_profiles(root, only=name)
    _, content_errors = _markdown_directories(root, required)
    if profile_errors or content_errors:
        raise InputError("\n".join(profile_errors + content_errors))


def collect_markdown(root: Path, required: set[Path]) -> tuple[dict[Path, str], list[str]]:
    """Read each required file once. Callers must check errors before assembly."""
    checked_directories, errors = _markdown_directories(root, required)
    content = {}
    for path in sorted(required):
        if path.parent not in checked_directories:
            continue
        try:
            text = read_input(root, path).removeprefix("\ufeff")
        except InputError as error:
            errors.append(str(error))
            continue
        if "\x00" in text:
            errors.append(f"{path} contains a null character, check the file encoding")
        elif not text.strip():
            errors.append(f"{path} is blank, add Markdown content")
        else:
            if path.parent in (Path("content/names"), Path("content/titles")):
                value = text.strip()
                if (len(value.splitlines()) != 1 or value.startswith("#")
                        or "{{" in value or "}}" in value):
                    errors.append(f"{path} needs one line without a heading or template fields")
                    continue
            content[path] = text
    return content, errors


def validate_content(root: Path, profiles: list[Profile]) -> tuple[list[str], list[Path]]:
    """Return only diagnostics to the CLI, never the Markdown itself."""
    content, errors = collect_content(root, profiles)
    return errors, draft_paths(content)


def draft_paths(content: dict[Path, str]) -> list[Path]:
    return [path for path, text in content.items() if "TODO" in text]
