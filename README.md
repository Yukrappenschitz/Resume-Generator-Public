# Resume-Generator

Maintain resume and cover letter wording in Markdown and select content
with TOML profiles. Save dated Markdown and DOCX snapshots locally.
Google Docs import and PDF export remain manual.

## Start here

Install [uv](https://docs.astral.sh/uv/) and run these commands from a fresh checkout.

```sh
uv run --locked python setup_examples.py
uv run --locked resume-generator --validate
```

Setup copies the fictional [examples](examples/) into local `content/` and
`profiles/` folders. It stops if either destination exists. Edit only those
local copies. Git ignores both working folders, originals under `import/`
and both generated archives. Keep personal work backed up privately.
Everything in `examples/` is public.

Optionally place original documents in [import/](import/) for reference.
Manually transfer the wording you want into your local `content/` files.
The generator never reads or converts originals. Only the empty `.gitkeep`
placeholder in `import/` is tracked.

Compare [general](examples/profiles/general.toml) and
[software](examples/profiles/software.toml). They share a catalog project
and put experience and projects in different orders. See
[Customization](docs/customization.md) and [Privacy](docs/privacy.md).
Replace every sample before sharing a document, including the contact block.

## Set up with uv

Use [uv](https://docs.astral.sh/uv/) from the repository root. The project
pins Python 3.13 in [`.python-version`](.python-version) and supports
Python 3.13 or newer. Python uses only the standard library.
Saving snapshots requires a filesystem that supports hard links.

For a persistent local environment, run the following once per checkout.
uv can install the pinned Python version during setup if it is missing.

```sh
uv sync --locked
uv run resume-generator --help
```

**Syncthing users** can skip `uv sync` and use `uv run --isolated` in place
of `uv run` throughout this guide. This keeps the virtual environment
outside the synchronized project. The default `.venv/` is ignored by Git.
Syncthing has separate ignore settings.

For an offline run with the pinned interpreter already installed, use
`uv run --offline --locked resume-generator --validate`. Offline setup
was tested with uv 0.13.12 and its bundled build backend. If uv is
unavailable, `python3 src/main.py --validate` still works with Python 3.13+.

## Word documents

Install [Pandoc](https://pandoc.org/installing.html) on your PATH for default
generation. Check `pandoc --version` (tested with 3.15). Each generation
action saves Markdown and a matching Word file, such as `resume-v2.md` and
`resume-v2.docx`. The CLI reports each path separately. Keep editing the
Markdown sources. See [Word formatting](docs/customization.md#word-formatting).

To skip Pandoc, add `--markdown-only` to any generation command.

```sh
uv run resume-generator --all --markdown-only
uv run resume-generator --cover-letter software --markdown-only
```

Help, listing, validation and in-memory assembly never require Pandoc.

## Run the CLI

Choose one action and supply each option at most once. Repeated options
are usage errors, including repeated `--profile` values. Use `--all` for
the full set of resumes.

### Inspect profiles and content

```sh
uv run resume-generator --help
uv run resume-generator --list-profiles
uv run resume-generator --validate
```

Listing and validation leave profiles, content and archives untouched.
uv may prepare its environment and Python may cache bytecode under
`src/__pycache__/`. To keep both out of the checkout in a POSIX shell, use

```sh
PYTHONDONTWRITEBYTECODE=1 uv run --isolated --locked --offline resume-generator --validate
```

Listing reads profile filenames only. The starting profiles appear in this order.

```text
general
software
```

Validation checks each profile, then checks the files referenced by valid
profiles. A literal `TODO` produces a warning per referenced
draft file and remains in the output. Validation checks structure only.
Review unselected entries and all sample wording separately.

| Exit code | Meaning | Next step |
| --- | --- | --- |
| 0 | Success, possibly with warnings | Review any drafts |
| 1 | Input or filesystem problem | Fix the reported paths or fields and rerun |
| 2 | Invalid command | Check `--help` and use one action at a time |

Profile names, validation counts and snapshot paths go to standard output.
Warnings and errors go to standard error. See [Troubleshooting](docs/customization.md#troubleshooting)
and the [CLI diagram](docs/architecture.md#command-flow).

### Write a cover letter

Choose a profile and answer two prompts, **Company** and **Job title**.
Use a single line of valid UTF-8 text for each answer.
Both answers appear only in the first paragraph after the greeting.
The body, closing and signature need no per-application edits.

```sh
uv run resume-generator --cover-letter software
```

You can also supply either or both answers on the command line.

```sh
uv run resume-generator --cover-letter general --company "Example Studio" --role "Office Assistant"
```

The CLI prints each saved path, for example
`generated-cover-letters/2026-12-30/general/cover-letter.md`.
Different letters for the same date and profile use `cover-letter-v2.md`
and higher. Repeating identical text reuses the matching path.
See [Customizing cover letters](docs/customization.md#cover-letters).

### Generate and archive resumes

Choose one of these commands. The first two select a single profile.
The third checks all profiles before saving any resumes. These commands
never prompt for a company or generate letters.

```sh
uv run resume-generator --profile general
uv run resume-generator --profile software
uv run resume-generator --all
```

The CLI creates any missing archive directories. For example, running
`--all` after changing only the software summary could print the following.

```text
Reused generated-resumes/2026-12-30/general/resume.md
Reused generated-resumes/2026-12-30/general/resume.docx
Created generated-resumes/2026-12-30/software/resume-v2.md
Created generated-resumes/2026-12-30/software/resume-v2.docx
```

Use the path printed by the CLI. It may point to an earlier version if
you revert an edit. Each local date and profile has independent numbering.

| Same-day input | Result | File in that profile's directory |
| --- | --- | --- |
| First draft A | Created | `resume.md` |
| Edit to B | Created | `resume-v2.md` |
| Repeat B | Reused | `resume-v2.md` |
| Return to A | Reused | `resume.md` |
| New draft C | Created | `resume-v3.md` |

Edit the sources under `content/` and `profiles/`. Keep the dated copies
unchanged. Git checks out archive Markdown with LF endings so same-day
byte comparisons work across devices. The generator never runs Git or
uploads files. Keep snapshots private.

The CLI rechecks for source conflicts before each save, including after
letter prompts. If a conflict or save failure stops `--all`, earlier
successes remain. Preserve conflict copies for manual review. Correct
the error and rerun the command. See [Archive rules](docs/architecture.md#historical-archive)
for conflict handling and duplicate checks.

## Assemble Markdown in memory

From a Python session started with `uv run --locked python -B` in the project root,
assign the result to a variable to keep private text out of the terminal.

```python
from pathlib import Path
from src.generator import assemble_resume

markdown = assemble_resume(Path.cwd(), "general")
```

Use the filename stem, such as `"software"`, to choose another profile.
The function checks the selected profile and its inputs, then returns one
Markdown string. Invalid inputs raise `src.config.InputError`. Run
`--validate` to see draft warnings across profiles. Draft markers remain
literal text in the result.

See the [assembly diagram](docs/architecture.md#in-memory-assembly) and
[spacing rules](docs/customization.md#spacing-between-files).

## Run tests

```sh
uv run --locked python -B -m unittest discover -s tests -v
uv run --locked python -B -m unittest tests.test_cover_letter tests.test_archive tests.test_cli -v
```

The first command runs the full suite. It includes offline uv installation
and build privacy checks, Git rules in a disposable repository and concurrent
archive writes from separate processes. The second covers letters, archives
and the CLI. Tests use temporary projects with fictional data. The `-B`
option skips bytecode caches for the test runner.

## Final formatting

Open the DOCX in Word or Google Docs. Check wrapping, links, bullets and
page count before exporting a PDF manually. Available fonts and the editor
can affect pagination. The generator never shortens your text to fit.

See [Architecture](docs/architecture.md) for design decisions.
