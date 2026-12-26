# grok-x-search-skill

Search current X (Twitter) discussion through the **Grok Build CLI** in
read-only mode, safely — plus the agent skill notes from running it in
production twice a day for AI trend collection.

Built with Grok: the wrapper (`grok_x_search.py`) was written by Grok from a
spec, then verified with the test suite in `tests/` (6 tests, mock CLI, no
account or network needed). The operational gotchas in `SKILL.md` come from
real daily use since 2026-12-23.

## Why

Grok's `x_search` is a good real-time sensor for what people on X are saying,
but driving the Grok Build CLI headless has sharp edges:

- Without `--always-approve`, the `x_search` tool call silently does not run
  in headless mode and the model reports zero results.
- Running from your home/project directory leaks project instruction files
  (`AGENTS.md` etc.) into the search context.
- Long multi-condition prompts produce fabricated posts; one narrow topic
  per call returns real ones.

This repo packages the safe invocation pattern so an agent (or a cron job)
can use Grok as a read-only X sensor without ever posting, liking, or
touching local files.

## Usage

Requires Python 3.10+ and the Grok Build CLI signed in (`grok models` to
check; `grok login --device-code` to sign in).

```bash
# Human-readable answer + format-checked post URLs
python3 grok_x_search.py "Grok for Builders" --max-posts 5 --lang en

# Machine-readable
python3 grok_x_search.py "Grok for Builders" --json

# See the exact prompt and command without running anything
python3 grok_x_search.py "Grok for Builders" --dry-run
```

Options: `--max-posts`, `--lang`, `--timeout`, `--grok-bin`
(default: `$GROK_BIN`, else `~/.grok/bin/grok`, else `grok` on PATH).

Exit codes: `0` ok, `2` usage, `3` grok binary missing / not signed in,
`4` timeout, `5` grok exited non-zero.

## Safety model

- Read-only prompt: posting, replying, liking, reposting, following, and
  local file access are explicitly forbidden in every run.
- Isolated disposable working directory per run, so no project instructions
  or files leak into the search context.
- Returned status URLs are extracted, ID-length checked (15–20 digits), and
  deduplicated. Format-checking is not existence-checking — verify URLs
  through an independent route before citing them.
- No network calls of its own; never reads auth/token files.

## Agent skill

`SKILL.md` is a drop-in skill file for coding agents: when to use Grok X
search, setup facts, the load-bearing flags, and measured prompt-shape
guidance.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
