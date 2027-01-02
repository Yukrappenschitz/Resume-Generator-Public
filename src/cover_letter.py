"""Build a cover letter with two substitutions confined to the opening."""

import re
from pathlib import Path

from src.config import InputError, identifier


LETTERS = Path("content/cover-letters")
CONTACT = Path("content/shared/contact.md")
GREETING = LETTERS / "greeting.md"
OPENING = LETTERS / "opening.md"
ROLE_OPENING = LETTERS / "opening-role.md"
GENERAL_OPENING = LETTERS / "opening-general.md"
CLOSING = LETTERS / "closing.md"
FIELD = re.compile(r"(?<!\{)\{\{(role|company)\}\}(?!\})")


def body_path(body: str) -> Path:
    return LETTERS / "bodies" / f"{identifier(body, 'cover_letter')}.md"


def letter_paths(body: str, name_path: Path | None = None) -> set[Path]:
    paths = {CONTACT, GREETING, OPENING, ROLE_OPENING, GENERAL_OPENING, body_path(body), CLOSING}
    if name_path:
        paths.add(name_path)
    return paths


def _signature(contact: str) -> str:
    # The existing contact convention is a single '# Full Name' heading.
    heading = contact.lstrip("\n").partition("\n")[0]
    if not heading.startswith("# ") or not heading[2:].strip():
        raise InputError(f"{CONTACT} must begin with '# Full Name' for the signature")
    return heading[2:].strip()


def validate_letter(body: str, content: dict[Path, str], name_path: Path | None = None) -> None:
    if name_path is None:
        _signature(content[CONTACT])
    opening = content[OPENING].strip("\n")
    if sorted(FIELD.findall(opening)) != ["company", "role"]:
        raise InputError(f"{OPENING} must contain " + "{{company}} and {{role}} exactly once each")
    if FIELD.findall(content[ROLE_OPENING]) != ["role"]:
        raise InputError(f"{ROLE_OPENING} must contain " + "{{role}} exactly once")
    for path in sorted(letter_paths(body, name_path)):
        text = FIELD.sub("", content[path]) if path in (OPENING, ROLE_OPENING) else content[path]
        if "{{" in text or "}}" in text:
            raise InputError(f"{path} contains an unsupported or misplaced field")
    for path in (GREETING, OPENING, ROLE_OPENING, GENERAL_OPENING):
        if any(not line.strip() for line in content[path].strip("\n").splitlines()):
            raise InputError(f"{path} must contain one paragraph")


def _answer(value: str, label: str) -> str:
    # Some systems preserve undecodable command-line or stdin bytes as surrogates.
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise InputError(f"{label} must be valid UTF-8 text") from None
    if value.splitlines() not in ([], [value]) or any(
        marker in value for marker in ("\x00", "{{", "}}")
    ):
        raise InputError(f"{label} must be a single line without template fields")
    return value.strip()


def assemble_cover_letter(
    body: str, content: dict[Path, str], *, company: str = "", role: str = "",
    name_path: Path | None = None,
) -> str:
    """Fill the opening once and leave all later paragraphs unchanged."""
    validate_letter(body, content, name_path)
    answers = {"company": _answer(company, "company"), "role": _answer(role, "role")}

    if answers["company"] and not answers["role"]:
        raise InputError("role must be nonempty when a company is supplied")
    template = OPENING if answers["company"] else ROLE_OPENING if answers["role"] else GENERAL_OPENING

    def insert(match: re.Match[str]) -> str:
        value = answers[match[1]]
        # Keep a single period when a name like "Example Inc." ends a sentence.
        if value.endswith(".") and match.string.startswith(".", match.end()):
            return value[:-1]
        return value

    opening = FIELD.sub(insert, content[template])
    contact = content[CONTACT].strip("\n")
    if name_path:
        signature = content[name_path].strip()
        contact = f"# {signature}\n\n{contact}"
    else:
        signature = _signature(contact)
    closing = content[CLOSING].strip("\n") + "  \n" + signature
    parts = (contact, content[GREETING], opening, content[body_path(body)], closing)
    return "\n\n".join(part.strip("\n") for part in parts) + "\n"
