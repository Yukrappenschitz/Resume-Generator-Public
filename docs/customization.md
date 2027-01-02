# Customization

Links point to public examples. Edit only the local copies created by
`setup_examples.py`, then run `uv run resume-generator --validate`.
To save a dated copy, use `uv run resume-generator --profile general` or
replace `general` with another profile name. You can also
[assemble in memory](../README.md#assemble-markdown-in-memory).

## Content files

All paths in this table are relative to `content/`. Selectors are the
values from the active TOML file.

| Section | Markdown source |
| --- | --- |
| Display name | `names/<display_name>.md` |
| Optional resume title | `titles/<resume_title>.md` |
| Contact details | `shared/contact.md` or `contacts/<resume_contact>.md` for a resume |
| `summary` | `summaries/<summary>.md` |
| `future-goal` | `shared/future-goal.md` |
| `experience` | `shared/experience-heading.md` then `experience/<id>.md` in list order |
| `projects` | `shared/projects-heading.md` then `projects/<id>.md` in list order |
| `skills` | `skills/<skills>.md` |
| `education` | `shared/education.md` |
| `languages` | `shared/languages.md` |

Save Markdown as UTF-8 without null characters. A single initial byte
order mark (BOM) is removed in memory from each file. A BOM followed by
whitespace alone counts as blank.

Use `##` for sections and `###` for each
project or employment entry. Keep headings in the files. Use short
paragraphs, bullets, **bold**, *italics* and ordinary Markdown links.
Avoid HTML, embedded styles and renderer-specific extensions.

Replace the entire fictional [contact block](../examples/content/shared/contact.md)
with approved wording. Replace each selected `TODO` before using the resume.
Draft markers are literal text and appear in the assembled document.
Resume text is included literally.

## Document headers

Edit the local files under `content/` and `profiles/`. In a fresh setup,
General uses only `display_name`. Software includes these three settings.

```toml
display_name = "primary"
resume_title = "software"
resume_contact = "portfolio"
```

- [primary.md](../examples/content/names/primary.md) supplies the name in both
  documents and the letter signature. Keep the name and title in separate
  single-line files without heading marks or template fields.
- [software.md](../examples/content/titles/software.md) adds a title after
  the name on the resume. Omit `resume_title` to remove it and the separator.
  A title requires `display_name`.
- [portfolio.md](../examples/content/contacts/portfolio.md) replaces the
  shared contact details on this resume only. Letters always use
  [shared/contact.md](../examples/content/shared/contact.md).

**Existing profiles** can keep their combined `# Full Name` contact heading
without these settings. To migrate, put the name alone in
`content/names/primary.md`, remove the name heading from contact files and
add `display_name = "primary"` to every profile sharing those files.
Add optional title and contact files before selecting them. Run
`uv run --locked resume-generator --validate` and check that the heading
appears once. Do not rerun setup over existing inputs.

## Filenames

Edit `first_name` and `last_name` in the local `filenames.toml`. Leave
[the tracked example](../examples/filenames.toml) fictional. Both fields
must be nonempty strings without commas or unsafe filename characters.
The filename uses uppercase surname and given name, separated by a comma.
Profile names become title case with spaces. For instance, `field-work`
becomes `Field Work`. Filename settings never change signatures.

The filename preserves company spelling except for unsafe characters
(replaced by hyphens), trailing periods and spaces (removed), and final
version-like suffixes such as `-v2` (changed to ` v2`). The letter retains
the company wording. Conflict markers and bases over 235 UTF-8 bytes
are rejected. Without local filename settings the CLI uses `resume`
and `cover-letter` as before.

## Cover letters

Each profile can optionally select one reusable body with
`cover_letter = "general"` or another file stem. Omit the field for a
resume-only profile. Multiple profiles can share a body. All letter files
below are relative to [content/cover-letters/](../examples/content/cover-letters/).

| Part | Edit once | Per application |
| --- | --- | --- |
| Contact | [Shared contact block](../examples/content/shared/contact.md) | Automatic |
| Greeting | [greeting.md](../examples/content/cover-letters/greeting.md) | Automatic |
| Targeted opening | [opening.md](../examples/content/cover-letters/opening.md) | Company and job title |
| Role only | [opening-role.md](../examples/content/cover-letters/opening-role.md) | Job title |
| General | [opening-general.md](../examples/content/cover-letters/opening-general.md) | Neither |
| Body | [general.md](../examples/content/cover-letters/bodies/general.md) or [software.md](../examples/content/cover-letters/bodies/software.md) | Automatic |
| Closing | [closing.md](../examples/content/cover-letters/closing.md) | Automatic |
| Signature | Display name or legacy contact heading | Automatic |

Keep the greeting and each opening to a single paragraph. Use one
`{{company}}` and one `{{role}}` in `opening.md`, one `{{role}}` in
`opening-role.md` and no fields elsewhere. Validation checks all three
openings. End the closing with your sign-off. The generator adds the name.

Press Enter at the company prompt or supply `--company ""` for a general
letter. Pass only `--role` for a role-specific letter. A named employer
requires a job title. Use single-line UTF-8 answers without null characters
or double braces. Replace all sample text before sharing.

## Word formatting

Pandoc uses its default Word formatting unless you supply a local
reference. Create a `templates/` directory beside `profiles/`. Put a
`resume.docx` or `cover-letter.docx` there, or both. These files are
ignored by Git. A missing reference uses the default for that document.
Start with a fresh reference in an empty directory, for example

```sh
pandoc --print-default-data-file=reference.docx > templates/resume.docx
```

Edit the Word styles, margins and page setup, then save. Never run that
command over an existing template. Use Heading 1 for the name, Heading 2
for sections, Heading 3 for entries and Body Text for paragraphs.
Reference text does not supply the generated body. See
[DOCX privacy](privacy.md#docx-privacy) before using a reference.

Use ordinary Markdown headings, lists, links and emphasis. Avoid images
and external resources. Conversion warnings fail the run. Use
`--markdown-only` to archive the source without conversion.

## Spacing between files

Keep section headings and wording in the source files. The assembler puts
one empty line between fragments and one newline at the very end. For
example, a heading file and the first selected project combine like this.

```text
shared/projects-heading.md      projects/example.md
┌──────────────────────┐        ┌──────────────────────┐
│ ## Projects          │        │ ### Example          │
└──────────┬───────────┘        └──────────┬───────────┘
           └──────────────┬────────────────┘
                          ▼
                 ## Projects

                 ### Example
```

Empty lines at the beginning and end of a file are removed. Spaces and
tabs are preserved, including lines containing only spaces. Leave empty
lines truly empty for predictable spacing. Internal blank lines, indentation,
links and the two trailing spaces used for a Markdown hard break survive.
CRLF and CR line endings become LF in memory. The source files stay intact.

## Profile rules

Use six required fields. Optional selectors are `cover_letter`, `display_name`,
`resume_title` and `resume_contact`. Start with [general](../examples/profiles/general.toml)
or [software](../examples/profiles/software.toml) for a complete example.

- `name` is a string matching the filename without `.toml`.
- `summary` and `skills` are independent string identifiers. They may
  point to existing shared choices or new files.
- `sections` is a nonempty ordered array of section names from the table.
  Omit the automatic contact block. Include each section at most once.
- `projects` and `experience` are ordered arrays of unique identifiers
  within each list. To omit either group, remove its section and set
  its array to `[]`. A listed group needs at least one entry.

Use lowercase ASCII letters and digits separated by single hyphens,
for example `it-support`. The pattern is `[a-z0-9]+(-[a-z0-9]+)*`
matched against the entire identifier. Never include folders, extensions
or absolute paths. All selectors and entry IDs must reference existing
files. This includes both selectors even if you omit their sections.
Only sections in `sections` determine display order.
When syncing to Windows, avoid reserved device names such as `con`, `aux`,
`nul` and `com1` even when they match the identifier pattern.

## Migration checklist

Work in the ignored local folders. Keep originals in `import/` out of commits.

- [ ] Replace the fictional name, title and all selected contact details.
      Check the name used for letter signatures.
- [ ] Check qualifications, dates and wording against the approved sources.
      Keep each project and employment description in one shared file.
- [ ] Review each profile's summary, skills, selection and display order.
      Check unselected entries separately before enabling them.
- [ ] Review every letter fragment, including both sample bodies. Fictional
      text can pass validation without a single `TODO` warning.
- [ ] Run `uv run --isolated --locked --offline resume-generator --validate`
      and search all content for remaining markers. Resolve any conflicts
      manually. Back up working files privately.
- [ ] When generation is requested, review each reported document for
      wording, spacing, opening substitutions and signature before sharing.

## Common edits

**Change the order.** Move a string in `sections` to move a whole section.
Move an ID within `projects` or `experience` to move just that entry.
Alphabetical order on disk has no effect.

**Include Event Calendar.** Review your local copy of [calendar.md](../examples/content/projects/calendar.md).
Insert `"calendar",` in the desired position in the chosen profile's
`projects` array. Neither starting profile selects it.

**Add an entry.** Create one Markdown file under `content/projects/` or
`content/experience/`. Use its stem in every profile that should include
it. Keep the wording in that one file, even when its position differs.

**Add a profile.** Copy `profiles/general.toml` to `profiles/it-support.toml`.
Set `name = "it-support"`. Keep the existing summary and skills selectors
to reuse their files, or create matching Markdown files and change the
selectors independently. Keep, change or omit `cover_letter`. Adjust the
three lists. No Python changes are
needed for another combination of existing section types.

Run `uv run resume-generator --list-profiles` to confirm discovery. Then run
`uv run resume-generator --validate` to check the new profile along with
the others. A name can appear in the listing even if its TOML is broken.
When ready, run `uv run resume-generator --profile it-support`. The CLI
reports the created or reused snapshot path.

## Regenerate after an edit

Run `uv run resume-generator --all` after editing a shared file. Each profile
gets a new version only if its assembled text differs from every snapshot
for that profile today. For example, editing an entry used only by software
can create a new software version and reuse the general version.

Import the reported file into Google Docs. To fix a typo, edit the source
Markdown and rerun the command. Keep historical snapshots unchanged.

## Troubleshooting

Array indexes in diagnostics start at zero. For instance, this configuration
would repeat a project.

```toml
projects = ["timer", "catalog", "timer"]
```

The error points to `projects[2]`. Remove the third item or replace it with
another project ID. Rerun validation after each fix. The validator reports
the first structural problem per profile and continues checking other profiles.

| Diagnostic | What to check |
| --- | --- |
| Invalid TOML | Quotes, commas, matching brackets and duplicate keys. Python 3.14+ also supplies line and column numbers. |
| Name mismatch | Use the exact filename stem as `name`. |
| Bad identifier | Remove folders, extensions, uppercase letters or extra hyphens. |
| Invalid section | Use the names in the table. Leave `contact` out. |
| Group and array disagree | Add a selected entry or remove the group and empty its array. |
| Missing or unreadable input | Check spelling, directory, file permissions and UTF-8 encoding. Use regular files and real directories. |
| Blank Markdown | Add approved wording. Whitespace alone is invalid. |
| Syncthing conflict | Preserve both copies and [review them manually](privacy.md#before-committing-or-switching-devices). |
| TODO warning | Review the file and replace the draft text when ready. |
| Cannot create archive directory | Check that every directory component is writable and is a real directory. |
| Cannot compare a snapshot | Check read permissions and preserve the existing file. |
| Cannot save a snapshot | Check disk space, directory permissions and hard link support. See [archive safety](privacy.md#archive-safety). |
| Temporary file cleanup failed | Check whether the message reports creation or collision. Preserve the completed file and follow [cleanup guidance](privacy.md#archive-safety). |
