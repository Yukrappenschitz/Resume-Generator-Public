# Working on Resume-Generator

Keep tracked examples fictional. Leave personal inputs, templates, filename
settings and generated documents out of commits. Review the staged diff and
use temporary fictional projects for tests. Push only when explicitly asked.

## Commit attribution

Use the checkout's configured Git identity. Never change global Git settings.
Keep the existing numbered commit subjects. For each commit you create,
add a blank line after the message and an `Assisted-by` trailer identifying
your tool. For OpenAI Codex, use the following trailer.

```text
Assisted-by: OpenAI Codex
```

Leave manual commits unmarked. Do not rewrite earlier commits or add
co-author credit for a tool. Verify the trailer with
`git log -1 --format=%B` after committing.
