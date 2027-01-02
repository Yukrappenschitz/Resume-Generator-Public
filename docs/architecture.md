# Architecture and implementation plan

The CLI generates resumes and cover letters offline. Listing and validation
leave all document inputs and archives untouched. Python callers can also
assemble a resume entirely in memory.

## Project and entry point

[pyproject.toml](../pyproject.toml) registers `resume-generator` as
`src.main:main`. uv installs the existing `src` package in editable mode,
so its module location points to the checkout. This keeps the CLI and
`python3 src/main.py` on the same argument parser, exit codes and data paths.
The direct script still works without uv.

The [Python pin](../.python-version) selects 3.13 for development. The
[lockfile](../uv.lock) contains just this editable project. `uv_build`
provides the build backend and the application uses the standard library.
Only the code and package metadata are distributed in a wheel. Run from
the checkout with uv so the private inputs stay separate from packaging.

## Command flow

```mermaid
flowchart TD
    U["uv run resume-generator"] --> A["src.main:main · argparse"]
    A --> B{"Action"}
    B -->|help| H["Print help and exit"]
    B -->|list, validate or generate| C["Discover selected profiles"]
    C -->|list| D["Print sorted names"]
    C -->|validate or generate| E["Parse and validate each selected profile"]
    E --> F["Read shared files once and warn about drafts"]
    F --> G{"Any input errors?"}
    G -->|yes| H1["Report errors without writing"]
    G -->|no| I{"Requested action"}
    I -->|validate| J["Report counts and exit"]
    I -->|cover letter| N["Collect optional company and title, then archive one letter"]
    I -->|profile or all| K["Capture one local date"]
    K --> L["Assemble and archive each profile in name order"]
    L --> M["Report each created or reused path"]
```

1. [main.py](../src/main.py) locates the project from the module location.
   The root is passed explicitly, so behavior is independent of the shell's
   working directory once uv has selected the project. The direct script
   disables local bytecode writes before importing the other modules.
   The installed entry point imports the package during startup. Set
   `PYTHONDONTWRITEBYTECODE=1` before launching it to suppress bytecode caches.
2. [config.py](../src/config.py) inspects direct `profiles/*.toml` entries.
   Discovery sorts valid filename stems, reports unsafe names or conflicts
   and continues with unaffected files. Listing stops here. Validation
   opens each usable profile as UTF-8 and calls `tomllib.loads`.
3. [validation.py](../src/validation.py) checks the [profile fields](customization.md#profile-rules)
   before using their values in paths. It returns a frozen `Profile` with
   ordered tuples. Matching `name` to the filename keeps selection unambiguous.
4. `collect_markdown` checks the files required by the action. It removes
   one initial UTF-8 BOM per Markdown file and rejects null characters. Resumes
   require summary and skills selectors even if hidden. Each file is read
   once. A literal, case-sensitive `TODO` triggers one warning for that file.
5. Resume generation calls `assemble_markdown` on each profile and the same
   validated dictionary. Shared text stays identical within a batch even
   if a source file changes after collection.

Discovery can return valid names alongside errors. Validation continues
after a malformed profile, skipping that profile's content checks. Errors
produce exit code 1. Warnings alone allow success (0). Invalid command
usage exits with 2. See the [CLI guide](../README.md#run-the-cli).

## Selection order and shared content

The two profiles reference the same physical files whenever their selected
IDs match. This example shows a subset of those references.

```mermaid
flowchart LR
    G["general.toml"] --> GS["summaries/general.md"]
    G --> C["shared/contact.md"]
    G --> F["shared/future-goal.md"]
    G --> P["projects/catalog.md"]
    S["software.toml"] --> T["titles/software.md"]
    S --> R["contacts/portfolio.md"]
    G --> N["names/primary.md"]
    S --> N
    S --> F
    S --> P
    S --> SS["summaries/software.md"]
    S --> A["projects/timer.md"]
```

`Profile.content_paths()` lists the header inputs first. `section_paths()` walks `sections` and adds
each group heading before the listed entries. See the
[file mapping](customization.md#content-files). Only validation deduplicates
and sorts paths for reading. Assembly uses each profile's ordered tuple.

## Filesystem boundaries

Identifiers cannot contain separators, extensions or traversal components.
The file helpers check each directory below the trusted root before listing
or reading. Use real directories and regular files. Symlinks are rejected
even within the project. Missing, unreadable, invalid UTF-8 and whitespace-only
inputs fail validation. No Markdown parser or factual checks are involved.

Syncthing conflict copies containing `.sync-conflict-` in TOML filenames
under `profiles/` or Markdown filenames in checked content directories
cause an error. The CLI never parses or deletes these copies. Even an
unselected entry's conflict in a checked directory needs manual review.

Immediately before each archive call, the CLI checks the selected profile
name and its Markdown directories again. This includes the time after
interactive letter prompts. The second scan checks for conflicts and
directory errors without reading the wording again. Ordinary edits after
collection take effect on the next run.

Use a trusted checkout with stable directory entries. Path inspection and
opening are separate operations. A directory can change after inspection
and a conflict can appear after the final scan. These checks cannot lock
out another process or synchronize disconnected devices.

## In-memory assembly

[`assemble_resume(root, name)`](../src/generator.py) accepts a project
root (`pathlib.Path`) and a profile stem (`str`). It returns a Markdown
string or raises `InputError` before returning any text.

```mermaid
flowchart TD
    A["Root and profile name"] --> B["Discover the selected TOML and check conflicts"]
    B --> C["read_profile · parse and validate"]
    C --> D["Profile.content_paths · display order"]
    C --> E["collect_content · check each required file once"]
    E --> F["Map relative paths to validated text"]
    D --> G["Look up fragments in display order"]
    F --> G
    G --> H["Normalize boundaries and join"]
    H --> I["Return one Markdown string"]
```

1. **Select one profile.** Discovery checks the requested filename and any
   matching TOML conflict copies. An unrelated broken profile does not block
   this call. The CLI still checks every profile with `--validate`.
2. **Read each file once.** Both interfaces use `read_profile` and
   `collect_content`. The latter returns a dictionary of relative paths
   and UTF-8 text plus any errors. Assembly stops on errors. Otherwise,
   the exact text checked is used for the result. A fresh call reads the
   files again, so edits to shared content take effect without a cache.
3. **Apply display order.** Look up each path from `Profile.content_paths()`
   in the dictionary. A required selector for an omitted section is checked
   but stays out of the output. Two entries with identical text both appear.
4. **Join fragments.** Python's text reader converts CRLF and CR to LF.
   `strip("\n")` removes only boundary newlines. The join inserts `\n\n`
   between fragments and adds one final `\n`. A selected name and optional title form one heading.
   Dates and version numbers stay out of the text.

The same profile and file contents produce the same string. The function
has no clock, archive or console dependency. Reading each file once avoids
a second read after validation. Files can still change between reads of
different paths, so let synchronization finish before assembling.

## Cover letters

[`cover_letter.py`](../src/cover_letter.py) validates the shared fragments
and the body selected by the optional TOML field `cover_letter`.
`--validate` checks both kinds of document. `--cover-letter NAME` checks
only letter inputs for that profile before asking for any missing answers.
Resume commands never require letter Markdown.

```mermaid
flowchart TD
    A["Display name and shared contact"] --> B["Contact and greeting"]
    B --> C["First paragraph"]
    D["Company and job title"] --> C
    C --> E["Reusable body selected in TOML"]
    E --> F["Shared closing and signature"]
    A -->|name| F
    F --> G["Dated cover letter snapshot"]
```

Only the opening paragraph permits `{{company}}` and `{{role}}`. A single
substitution pass inserts the answers as text. If a company name already
ends in a period, the sentence uses just one. The signature comes from
the display name or legacy contact heading. Personalized letter paths include the company when supplied.

## Word conversion

After validation, the CLI passes assembled Markdown to [word.py](../src/word.py).
Pandoc receives CommonMark on stdin with raw HTML disabled, sandboxed resource
access and warnings treated as failures. It returns DOCX on stdout. A fixed
build epoch avoids changing document timestamps on every run. Conversion
errors and timeouts never echo the external process output. For `--all`,
all conversions finish before the first archive write. `--markdown-only`
bypasses conversion. The Python assembly API still returns Markdown.

## Historical archive

Each Markdown version reserves the matching DOCX name. An orphaned DOCX
also reserves its number. The writer publishes Markdown first, then the
DOCX, checking for source conflicts before each. Each file is atomic.
An interrupted pair can be completed by rerunning on the same day.
Identical bytes are reused. A different DOCX at the same path stops
generation without overwriting history, even after changing formatting
or upgrading Pandoc. Keep that version and generate on another day
or use `--markdown-only` if only the Markdown is needed.


[`archive_resume(root, name, markdown, day=...)`](../src/archive.py)
returns a project-relative path and a boolean indicating creation.
The CLI captures `date.today()` once per batch and passes it explicitly,
so crossing midnight cannot split a run across dates.

```mermaid
flowchart TD
    A["Assembled UTF-8 Markdown"] --> B["Check or create date and profile directories"]
    B --> C["Scan versions and check for conflicts"]
    C --> D{"Exact bytes already present?"}
    D -->|yes| E["Reuse earliest matching path"]
    D -->|no| F["Choose next numeric version"]
    F --> G["Write and close a temporary file"]
    G --> H{"Create final name exclusively"}
    H -->|success| I["Return new snapshot path"]
    H -->|name taken| C
    H -->|other failure| J["Report error and stop"]
```

**Scope and numbering.** Resumes use `generated-resumes/YYYY-MM-DD/<name>/`
and letters use `generated-cover-letters/YYYY-MM-DD/<name>/`. The optional
[filename settings](customization.md#filenames) determine the base name.
Each distinct base in a directory starts without a suffix. Changed drafts
use `-v2` and higher, counting both file types and skipping gaps. A new
company normally starts at version one. Exact Markdown matches across the
directory reuse their original path, including legacy `resume.md` and
`cover-letter.md` versions. Changing filename settings never renames history.

**Safe creation.** The writer checks each directory level before descending.
It rejects linked directories, non-regular snapshot files and Syncthing
conflict copies in the destination. The writer closes a temporary file in
the same directory, then creates the final name with `Path.hardlink_to`.
This lets concurrent readers see only complete snapshots. The temporary
name is removed on normal exit, including a handled name collision.
The final file is independent of the source Markdown and all other versions.
If temporary file cleanup fails, the writer distinguishes a successful
publication from a collision. It never rolls back a published document.

If another process wins the filename, the writer checks for duplicates
again before choosing another name. A repeated collision with no visible
progress stops the run. A filesystem without hard links cannot create new
snapshots. See [recovery guidance](privacy.md#archive-safety).

**Batch failures.** Errors during initial input validation prevent all writes.
Late conflicts and archive errors stop the batch at the affected profile
and preserve any completed snapshots.
Retrying the same day reuses unchanged output. Disconnected devices can
still choose the same version. Let synchronization finish and generate on
one device at a time.

## Implementation order

1. **Complete — read-only CLI.** The [tests](../tests/) use fictional
   temporary projects. CLI tests run a copy of the script from a different
   working directory and check that inspection commands preserve project
   paths, bytes and modification times, including on failure.
2. **Complete — assembly.** [Assembly tests](../tests/test_generator.py)
   check exact output, ordering, shared edits, line endings, Markdown spacing,
   errors, silence and the absence of filesystem changes.
3. **Complete — archive and generation commands.** [Archive tests](../tests/test_archive.py)
   cover versioning, collision handling, unsafe paths and preservation.
   [CLI tests](../tests/test_cli.py) cover date rollover, batch validation,
   shared reads and partial failure recovery.
4. **Complete — cover letter support.** [Letter tests](../tests/test_cover_letter.py)
   check signature reuse and first-paragraph-only substitutions.
