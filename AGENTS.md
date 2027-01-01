# Resume-Generator

This CLI assembles resumes and cover letters from Markdown and TOML profiles.
It saves dated Markdown snapshots and uses local Pandoc for DOCX output.

For setup, content migration or generation, follow the
[agent guide](docs/agent-guide.md). See [architecture](docs/architecture.md)
for implementation details.

## Protect local files

- Use [fictional examples](examples/) for documentation and test fixtures.
  Never copy a user's documents, names, paths or terminal output into the repository.
- Treat root-level `content/`, `profiles/`, `filenames.toml`, `import/` and
  `templates/` as personal inputs. Leave them and both generated archives
  out of commits. Never force-add ignored files.
- Use temporary directories for tests. Run `setup_examples.py` only in a
  fresh checkout. See [Privacy](docs/privacy.md) for handling Word templates
  and generated documents.

## Make and verify changes

- Keep Python runtime dependencies in the standard library. Preserve the
  Markdown-only workflow for users without Pandoc.
- Follow the [profile rules](docs/customization.md#profile-rules) when changing
  content selection. Preserve existing snapshots when changing archive behavior.
- Update the [CLI guide](README.md) when commands or defaults change.
  Run the test suite from the repository root with Python 3.13 or newer.

```sh
uv run --isolated --locked python -B -m unittest discover -s tests -v
```

## Commits

Review the staged diff for personal data. Keep the configured author and
numbered subject format. Never change global Git settings or rewrite history.
Push only on explicit request.

For agent-created commits, add the assisting tool's verified co-author trailer
after a blank line. Leave manual commits unchanged. Verify with `git log -1 --format=%B`.
Codex uses the following trailer.

```text
Co-authored-by: OpenAI Codex <199175422+chatgpt-codex-connector[bot]@users.noreply.github.com>
```
