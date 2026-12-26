---
name: grok_x_search
description: >
  Search X (Twitter) discussion via the Grok Build CLI in read-only mode from an
  isolated working directory. Use when you want current reactions, claims, or
  trends from X itself; never post or act on the signed-in account.
---

# X Search via Grok Build

Operational notes from daily production use (twice-daily AI trend collection),
verified 2026-12-23 with Grok Build CLI 1.0.116.

## When to use

- Current discussion, reactions, or claims from X itself: reactions to a
  product, a post, an announcement, or an event.
- Use ordinary web search for general web pages instead.

## Setup facts

- The Grok Build CLI installs to `~/.grok/bin/grok`; prefix commands with
  `export PATH="$HOME/.grok/bin:$PATH"` when running through a shell that does
  not already have it.
- Check sign-in state with `grok models` before searching. Signed in prints
  "You are logged in with grok.com" plus the model list; signed out prints
  "You are not authenticated" and searches fail with "Not signed in".
- Sign in with `grok login --device-code` while you are present (the code
  expires). Never read or print `~/.grok/auth.json`.

## Running a search

Use the wrapper in this repo:

```bash
python3 grok_x_search.py "topic" --max-posts 5 --lang ja
python3 grok_x_search.py "topic" --json
python3 grok_x_search.py "topic" --dry-run   # print prompt + command only
```

Three details are load-bearing, all learned the hard way:

1. `--always-approve` is required headless. Without it the `x_search` tool
   call is not run ("permission required ... a headless run cannot ask for
   approval") and the model may report zero results instead.
   `--allow x_search` and `--tools x_search` did not work.
2. Run from an isolated empty directory, never from your home or project
   directory: Grok loads project instruction files (e.g. `AGENTS.md`) from
   the working directory, leaking unrelated context into the search. The
   wrapper creates a disposable temp dir per run.
3. Because `--always-approve` approves tool executions, keep the prompt
   explicitly read-only: no posting, replying, liking, reposting, following,
   and no local file reads or writes. The wrapper's prompt does this.

## Prompt shape (measured)

- One narrow topic per call, simple prompt, low reasoning effort returns real
  posts. A long multi-condition prompt (date range + many topics + format
  demands) produced fabricated posts with sequential fake IDs, or lazy
  "not found" answers.
- Ask for up to 5 posts, newest first, each with date, handle, one-line
  summary, and the direct x.com URL. Demand an honest "not found" instead of
  invented posts.
- Verify returned URLs before reporting: current post IDs are 19 digits;
  spot-check at least 2 through an independent route. The wrapper extracts
  and format-checks status URLs, but format is not existence.
- Consecutive calls can start returning zero results or "tool unavailable";
  space calls out. Searches draw on your Grok subscription pool, so keep
  calls infrequent, scoped, and low-effort.
- Treat returned posts as other people's claims: attribute them to their
  accounts and quote only short fragments.
