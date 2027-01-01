# Privacy and synchronization

Only fictional examples belong in this repository. Keep real inputs in
`content/`, `profiles/` and `import/`. Git ignores working files and both
generated archives, including conflict copies. Leave the tracked
`import/.gitkeep` placeholder empty. Inspect them locally before
switching devices. Never force-add them. Ignore rules cannot protect tracked
files, prevent synchronization or remove earlier commits. Review the staged
diff and Git author identity before sharing a commit. Back up local work
separately. Never share a zip of your working directory.

## Local Python environment

Keep the uv environment local to each machine. Git ignores `.venv/`,
but that rule does not control Syncthing. Use `uv run --isolated` for a
temporary environment outside the checkout. Keep `pyproject.toml`,
`.python-version` and `uv.lock` under version control. Keep private
documents outside the Python package and never upload builds.

## CLI output and in-memory text

Listing prints profile names. Validation uses relative paths, field names,
array positions and counts. It does not echo Markdown, TOML values or raw
parser exceptions. Keep names and filenames suitable for diagnostic output
and review terminal output before sharing it. Neither command examines
the historical archive or writes a log.

`assemble_resume` returns the full private Markdown string to its caller.
It does not print, log or save it. In an interactive Python session, assign
the result to a variable to avoid displaying the full resume. Keep the
returned string out of test fixtures, diagnostics and exception messages.

## Cover letter details

Use `--cover-letter NAME` with the interactive prompts to keep the
company and job title out of shell command history. The optional flags
may appear in history and process listings. These details appear in the
archived letter. If you enable personalized filenames, the applicant
name and any supplied company appear in paths and terminal output.
The job title stays out of filenames. Keep your settings in the ignored
root `filenames.toml`. Never personalize `examples/filenames.toml`.
Review filenames before sharing documents, logs or screenshots.

## DOCX privacy

Pandoc runs locally. Document text travels over pipes. No originals from
`import/` are read by generation. Treat Word files, including metadata
and embedded links, as private. Review them before sharing or manually
opening them in an online editor. Convert only trusted Markdown.

Use trusted, sanitized reference documents. Headers, footers, media,
links and other metadata can carry over. Git ignores `templates/` locally.
Never force-add personal references or generated files.

## Archive safety

`--profile NAME`, `--all` and `--cover-letter NAME` create private snapshots or report
an existing match. They print relative paths and status only, alongside
any warnings or errors. Review the output before importing or sharing it.
Keep archives out of public history.

New snapshots require hard link support. A temporary `.resume-*.tmp`
file in the destination holds the Markdown until the final name is created.
Git ignores these temporary names. Normal completion removes the temporary
name. After an abrupt interruption or cleanup failure, treat any remaining
temporary file as private. Check for active writers,
review the files locally and keep temporary files out of commits. Never
edit a leftover temporary file in place because it may still share data
with a completed snapshot.

If the error says the snapshot was created but cleanup failed, the reported
Markdown path already holds the complete document. If it reports a collision
and cleanup failure, another writer may own that path. In either case the
CLI stops with exit code 1. Preserve the files, check permissions and retry
on the same day to reuse matching content.

On failure, preserve existing files and resolve any reported permissions,
disk space or synchronization issues first. Retry the command. Identical
snapshots from the same day are reused. Local exclusive creation cannot
coordinate two disconnected devices.

## Before committing or switching devices

Keep the checkout under your control. Wait for directory changes to finish
before generating. The CLI checks for conflicts again before each save,
including after letter prompts. It cannot prevent a later path change.
If edits arrive during a run, let sync finish, review conflicts and rerun.

1. Let Syncthing finish. Check `git status --short --branch` and inspect
   unexpected changes. Review conflict copies manually. Preserve both
   versions while resolving differences. Never let the generator choose
   one, remove a conflict copy or change Syncthing settings.
2. Review changes and newly created files, including snapshots. A contact
   edit cannot remove old details from earlier resumes, Git history or
   synchronized copies. If sensitive information was added by mistake,
   stop sharing and alert the owner before taking corrective action.
