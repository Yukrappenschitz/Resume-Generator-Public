"""Discover local profiles and read UTF-8 inputs without following links."""

import re
import tomllib
from pathlib import Path


class InputError(ValueError):
    """An expected input problem with a message safe to show on the CLI."""


def identifier(value: object, field: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", value):
        raise InputError(f"{field} must use lowercase letters, digits and single hyphens")
    return value


def _directory(root: Path, relative: Path) -> Path:
    if relative.anchor or ".." in relative.parts:
        raise InputError("expected a path inside the project")
    # Check each parent before looking inside it, including content/ itself.
    current = root
    for part in relative.parts:
        current /= part
        if not current.is_dir(follow_symlinks=False) or current.is_junction():
            raise InputError(f"{current.relative_to(root)} must be a real directory")
    return current


def directory_entries(root: Path, relative: Path) -> list[Path]:
    try:
        return sorted(_directory(root, relative).iterdir())
    except OSError:
        raise InputError(f"cannot list {relative}, check directory permissions") from None


def read_input(root: Path, relative: Path) -> str:
    try:
        path = _directory(root, relative.parent) / relative.name
        if not path.is_file(follow_symlinks=False):
            raise InputError(f"{relative} must exist as a regular file, not a symlink")
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise InputError(f"save {relative} as UTF-8") from None
    except OSError:
        raise InputError(f"cannot read {relative}, check file permissions") from None


def discover_profiles(root: Path, *, only: str | None = None) -> tuple[list[str], list[str]]:
    """Discover all profiles or just one stem and its Syncthing conflicts."""
    if only is not None:
        identifier(only, "profile name")
    names = []
    errors = []
    for path in directory_entries(root, Path("profiles")):
        if not path.name.endswith(".toml"):
            continue
        stem = path.name.removesuffix(".toml")
        original, conflict, _ = stem.partition(".sync-conflict-")
        if only is not None and original != only:
            continue
        relative = path.relative_to(root)
        if conflict:
            errors.append(f"resolve Syncthing conflict at {relative}")
            continue
        try:
            name = identifier(stem, str(relative))
            if not path.is_file(follow_symlinks=False):
                raise InputError(f"{relative} must be a regular file, not a symlink")
            names.append(name)
        except InputError as error:
            errors.append(str(error))
        except OSError:
            errors.append(f"cannot inspect {relative}, check file permissions")
    if not names and not errors:
        if only is None:
            errors.append("no profiles found, add a .toml file under profiles/")
        else:
            errors.append(f"profiles/{only}.toml is missing")
    return sorted(names), errors


def load_profile(root: Path, name: str) -> dict[str, object]:
    """Parse one profile. Leave field and reference checks to validation."""
    identifier(name, "profile name")
    relative = Path("profiles") / f"{name}.toml"
    text = read_input(root, relative)
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        # Parser messages can echo personal information. Only expose coordinates.
        location = ""
        if hasattr(error, "lineno"):  # Python 3.14+
            location = f" at line {error.lineno}, column {error.colno}"
        raise InputError(f"{relative} contains invalid TOML{location}") from None
    except (ValueError, RecursionError):
        raise InputError(f"{relative} contains an unsupported TOML value or nesting") from None


def filename_settings_present(root: Path) -> bool:
    entries = directory_entries(root, Path("."))
    if any(p.name.startswith("filenames.sync-conflict-") and p.suffix == ".toml" for p in entries):
        raise InputError("resolve the Syncthing conflict for filenames.toml")
    return root / "filenames.toml" in entries


def filename_owner(root: Path) -> str | None:
    """Older projects without filename settings keep their original naming scheme."""
    if not filename_settings_present(root):
        return None
    text = read_input(root, Path("filenames.toml"))
    try:
        data = tomllib.loads(text)
    except (ValueError, RecursionError):
        raise InputError("filenames.toml contains invalid TOML") from None
    if data.keys() != {"first_name", "last_name"} or any(
        not isinstance(value, str) or not value.strip() or
        re.search(r'[<>:"/\\|?*,\x00-\x1f\x7f]', value)
        for value in data.values()
    ):
        raise InputError("filenames.toml needs valid first_name and last_name strings")
    return f"{data['last_name'].strip()},{data['first_name'].strip()}".upper()
