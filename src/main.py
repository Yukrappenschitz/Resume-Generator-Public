"""Inspect local profiles and archive Markdown and DOCX resumes or cover letters."""

import argparse
import sys
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if __name__ == "__main__":
    # Keep inspection commands read-only, even on first run from another cwd.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))

from src.archive import archive_cover_letter, archive_resume, archive_word, filename_base
from src.config import InputError, discover_profiles, filename_owner, filename_settings_present
from src.word import render_word
from src.cover_letter import assemble_cover_letter, letter_paths, validate_letter
from src.generator import assemble_markdown
from src.validation import (
    Profile, collect_markdown, draft_paths, read_profile, recheck_sources, resume_paths,
)


class _Once(argparse.Action):
    """Reject repeated options instead of silently taking the last value."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not self.default:
            parser.error(f"{option_string} may be supplied only once")
        setattr(namespace, self.dest, True if self.nargs == 0 else values)


def _save(
    root: Path, profile: Profile, markdown: str, day: date, required: set[Path],
    word: bytes | None, base: str, *, letter: bool,
) -> None:
    save = archive_cover_letter if letter else archive_resume
    filename_settings_present(root)
    recheck_sources(root, profile.name, required)
    path, created = save(root, profile.name, markdown, day=day, base=base)
    print("Created" if created else "Reused", path.as_posix())
    if word is not None:
        filename_settings_present(root)
        recheck_sources(root, profile.name, required)
        path, created = archive_word(root, path, word)
        print("Created" if created else "Reused", path.as_posix())


def _generate(
    root: Path, profiles: list[Profile], content: dict[Path, str], markdown_only: bool,
    owner: str | None,
) -> None:
    day = date.today()
    # Finish every conversion before publishing the first file in a batch.
    prepared = []
    for profile in profiles:
        markdown = assemble_markdown(profile, content)
        word = None if markdown_only else render_word(
            root, markdown, letter=False,
        )
        prepared.append((profile, markdown, word, filename_base(owner, profile.name)))
    for profile, markdown, word, base in prepared:
        _save(root, profile, markdown, day, resume_paths([profile]), word, base, letter=False)


def _prompt(label: str) -> str:
    if sys.stdin.isatty():
        print(f"{label}: ", end="", file=sys.stderr, flush=True)
    try:
        return input()
    except UnicodeDecodeError:
        raise InputError(f"{label} could not be decoded, use UTF-8 text") from None
    except (EOFError, KeyboardInterrupt):
        raise InputError("cover letter cancelled, supply --company and --role or answer both prompts") from None


def _generate_letter(
    root: Path, profile: Profile, content: dict[Path, str], company: str | None, role: str | None,
    markdown_only: bool, owner: str | None,
) -> None:
    if profile.cover_letter is None:
        raise InputError(f"profiles/{profile.name}.toml needs a cover_letter selector")
    if company is None:
        company = "" if role is not None else _prompt("Company (Enter for a general letter)")
    if role is None:
        role = _prompt("Job title") if company.strip() else ""
    markdown = assemble_cover_letter(
        profile.cover_letter, content,
        company=company, role=role, name_path=profile.name_path(),
    )
    day = date.today()
    word = None if markdown_only else render_word(
        root, markdown, letter=True,
    )
    base = filename_base(owner, profile.name, company=company)
    required = letter_paths(profile.cover_letter, profile.name_path())
    _save(root, profile, markdown, day, required, word, base, letter=True)


def _inputs(
    root: Path, profiles: list[Profile], *, resumes: bool, letters: bool,
) -> tuple[dict[Path, str], list[str]]:
    """Read the union of required files, including shared contact details once."""
    required = resume_paths(profiles) if resumes else set()
    selections = [(p.cover_letter, p.name_path()) for p in profiles if letters and p.cover_letter]
    for body, name_path in selections:
        required.update(letter_paths(body, name_path))
    content, errors = collect_markdown(root, required)
    for body, name_path in selections:
        if not letter_paths(body, name_path) <= content.keys():
            continue  # Missing files already have a diagnostic.
        try:
            validate_letter(body, content, name_path)
        except InputError as error:
            if str(error) not in errors:
                errors.append(str(error))
    return content, errors


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description="Check local profiles or save Markdown and DOCX resumes and cover letters.",
        allow_abbrev=False,
    )
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument(
        "--list-profiles", action=_Once, nargs=0, default=False,
        help="list profile names alphabetically without parsing TOML",
    )
    actions.add_argument(
        "--validate", action=_Once, nargs=0, default=False,
        help="check all profiles and referenced Markdown without changing documents",
    )
    actions.add_argument(
        "--profile", action=_Once, metavar="NAME",
        help="create or reuse today's snapshot for one profile",
    )
    actions.add_argument(
        "--all", action=_Once, nargs=0, default=False,
        help="validate all profiles before saving today's resumes",
    )
    actions.add_argument(
        "--cover-letter", action=_Once, metavar="NAME",
        help="save one cover letter for profile NAME, prompting for missing details",
    )
    parser.add_argument(
        "--company", action=_Once, help="employer for the opening and filename, empty for no employer",
    )
    parser.add_argument("--role", action=_Once, help="job title for the opening paragraph")
    parser.add_argument(
        "--markdown-only", action=_Once, nargs=0, default=False,
        help="save Markdown without running Pandoc",
    )
    args = parser.parse_args(argv)
    if args.markdown_only and (args.validate or args.list_profiles):
        parser.error("--markdown-only requires a generation action")
    letter = args.cover_letter is not None
    if not letter and (args.company is not None or args.role is not None):
        parser.error("--company and --role require --cover-letter NAME")

    try:
        names, errors = discover_profiles(root, only=args.cover_letter if letter else args.profile)
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.list_profiles:
        for name in names:
            print(name)
    else:
        try:
            owner = filename_owner(root)
        except InputError as error:
            errors.append(str(error))
            owner = None
        profiles = []
        for name in names:
            try:
                profile = read_profile(root, name)
                filename_base(owner, name)
                if profile.cover_letter:
                    filename_base(owner, name, company="")
                profiles.append(profile)
            except InputError as error:
                errors.append(str(error))

        # Check the whole selection before writing. All profiles use the same
        # validated copy of each shared file, even if it changes during output.
        content, content_errors = _inputs(
            root, profiles, resumes=not letter, letters=letter or args.validate,
        )
        errors.extend(content_errors)
        drafts = draft_paths(content)
        for path in drafts:
            print(f"warning: {path} contains TODO", file=sys.stderr)
        if not errors and args.validate:
            noun = "profile" if len(profiles) == 1 else "profiles"
            print(f"Validated {len(profiles)} {noun}. Draft files: {len(drafts)}.")
        elif not errors:
            try:
                if letter:
                    _generate_letter(root, profiles[0], content, args.company, args.role,
                                     args.markdown_only, owner)
                else:
                    _generate(root, profiles, content, args.markdown_only, owner)
            except InputError as error:
                errors.append(str(error))

    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
