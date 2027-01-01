# Working on Resume-Generator

Keep tracked examples fictional. Leave personal inputs, templates, filename
settings and generated documents out of commits. Review the staged diff and
use temporary fictional projects for tests. Push only when explicitly asked.

## Commit attribution

Keep the checkout's configured author identity and numbered subject.
Never change global Git settings or rewrite earlier commits. Leave
manual commits unmarked. For each commit you create, add a blank line
after the message and a `Co-authored-by` trailer for the tool that
actually assisted. For OpenAI Codex, use this exact trailer.

```text
Co-authored-by: OpenAI Codex <199175422+chatgpt-codex-connector[bot]@users.noreply.github.com>
```

Other agents should use their own verified co-author identity. Never
guess an address or credit a tool that did not participate. Verify the
trailer with `git log -1 --format=%B` after committing.
