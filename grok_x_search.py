#!/usr/bin/env python3
"""Search current X (Twitter) discussion via Grok Build CLI in read-only mode."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

STATUS_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:x|twitter)\.com/\w+/status/(\d{15,20})(?:\?[^\s]*)?",
    re.IGNORECASE,
)


def resolve_grok_bin(explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    env = os.environ.get("GROK_BIN")
    if env:
        return env
    home_candidate = Path.home() / ".grok" / "bin" / "grok"
    if home_candidate.is_file() and os.access(home_candidate, os.X_OK):
        return str(home_candidate)
    return "grok"


def build_prompt(query: str, max_posts: int, lang: str) -> str:
    return (
        f"You must use X Search (x_search) only. Do not use web search or any other tools.\n"
        f"Topic: {query}\n"
        f"This is a read-only task. Explicitly forbid posting, replying, liking, reposting, "
        f"following, and any local file read or write.\n"
        f"Return up to {max_posts} representative posts about the topic, newest first. "
        f"For each post include: date, account handle, a one-line summary, and the direct "
        f"x.com URL.\n"
        f'If nothing relevant is found, reply honestly with "not found" — never invent posts.\n'
        f"Write the entire answer in the language whose code is: {lang}."
    )


def extract_status_urls(text: str) -> List[str]:
    seen: set[str] = set()
    urls: List[str] = []
    for m in STATUS_URL_RE.finditer(text):
        sid = m.group(1)
        if sid in seen:
            continue
        seen.add(sid)
        urls.append(f"https://x.com/i/status/{sid}")
    return urls


def run_grok(
    grok_bin: str,
    prompt: str,
    timeout: int,
) -> Tuple[int, str, str]:
    tmpdir = tempfile.mkdtemp(prefix="grok_x_search_")
    try:
        cmd = [
            grok_bin,
            "--cwd",
            tmpdir,
            "--no-subagents",
            "--disable-web-search",
            "--always-approve",
            "--max-turns",
            "6",
            "--reasoning-effort",
            "low",
            "-p",
            prompt,
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
            return -1, stdout, stderr  # sentinel for timeout
        except FileNotFoundError:
            return -2, "", f"grok binary not found: {grok_bin}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Search current X discussion through Grok Build CLI (read-only)."
    )
    parser.add_argument("query", help="Search topic / query string")
    parser.add_argument(
        "--max-posts",
        type=int,
        default=5,
        help="Maximum number of posts to request (default: 5)",
    )
    parser.add_argument(
        "--lang",
        default="ja",
        help='Language for the answer (default: "ja")',
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=180,
        help="Timeout in seconds (default: 180)",
    )
    parser.add_argument(
        "--grok-bin",
        default=None,
        help="Path to grok binary (default: $GROK_BIN or ~/.grok/bin/grok or PATH)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print prompt and command as JSON, then exit without running",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output",
    )
    args = parser.parse_args(argv)

    grok_bin = resolve_grok_bin(args.grok_bin)
    prompt = build_prompt(args.query, args.max_posts, args.lang)

    cmd = [
        grok_bin,
        "--cwd",
        "<tmpdir>",
        "--no-subagents",
        "--disable-web-search",
        "--always-approve",
        "--max-turns",
        "6",
        "--reasoning-effort",
        "low",
        "-p",
        prompt,
    ]

    if args.dry_run:
        print(json.dumps({"prompt": prompt, "command": cmd}, ensure_ascii=False, indent=2))
        return 0

    # Quick existence check before spawning
    if shutil.which(grok_bin) is None and not Path(grok_bin).is_file():
        if args.json:
            print(
                json.dumps(
                    {
                        "query": args.query,
                        "ok": False,
                        "urls": [],
                        "answer": "",
                        "stderr_tail": f"grok binary not found: {grok_bin}",
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(f"Error: grok binary not found: {grok_bin}", file=sys.stderr)
        return 3

    rc, stdout, stderr = run_grok(grok_bin, prompt, args.timeout)

    combined = stdout + "\n" + stderr
    if "Not signed in" in combined or "not authenticated" in combined.lower():
        if args.json:
            print(
                json.dumps(
                    {
                        "query": args.query,
                        "ok": False,
                        "urls": [],
                        "answer": stdout.strip(),
                        "stderr_tail": stderr[-2000:],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(stdout, end="")
            print("Error: not authenticated / Not signed in", file=sys.stderr)
        return 3

    if rc == -1:  # timeout sentinel
        if args.json:
            print(
                json.dumps(
                    {
                        "query": args.query,
                        "ok": False,
                        "urls": extract_status_urls(stdout),
                        "answer": stdout.strip(),
                        "stderr_tail": (stderr or "timeout")[-2000:],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(stdout, end="")
            print("Error: timed out", file=sys.stderr)
        return 4

    if rc == -2:  # FileNotFoundError
        if args.json:
            print(
                json.dumps(
                    {
                        "query": args.query,
                        "ok": False,
                        "urls": [],
                        "answer": "",
                        "stderr_tail": stderr[-2000:],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(stderr, file=sys.stderr)
        return 3

    if rc != 0:
        if args.json:
            print(
                json.dumps(
                    {
                        "query": args.query,
                        "ok": False,
                        "urls": extract_status_urls(stdout),
                        "answer": stdout.strip(),
                        "stderr_tail": stderr[-2000:],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(stdout, end="")
            if stderr:
                print(stderr, file=sys.stderr, end="")
            print(f"Error: grok exited with code {rc}", file=sys.stderr)
        return 5

    urls = extract_status_urls(stdout)
    answer = stdout.strip()

    if args.json:
        print(
            json.dumps(
                {
                    "query": args.query,
                    "ok": True,
                    "urls": urls,
                    "answer": answer,
                    "stderr_tail": stderr[-2000:] if stderr else "",
                },
                ensure_ascii=False,
            )
        )
    else:
        print(answer)
        print()
        print(f"Verified-format URLs ({len(urls)}):")
        for u in urls:
            print(u)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
