"""Tests for grok_x_search.py using a fake grok binary (no network, no account)."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "grok_x_search.py"


def make_fake_grok(body: str) -> str:
    fd, path = tempfile.mkstemp(prefix="fake_grok_", suffix=".py")
    with os.fdopen(fd, "w") as f:
        f.write("#!/usr/bin/env python3\n" + body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


class TestGrokXSearch(unittest.TestCase):
    def test_dry_run(self):
        proc = run_cli("Grok for Builders", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("x_search", data["prompt"])
        self.assertIn("read-only", data["prompt"])
        self.assertIn("--always-approve", data["command"])
        self.assertIn("--disable-web-search", data["command"])

    def test_success_extracts_and_dedupes_urls(self):
        fake = make_fake_grok(
            "print('post https://x.com/someone/status/2136507907231404347')\n"
            "print('dup https://twitter.com/other/status/2136507907231404347?s=46')\n"
            "print('short id https://x.com/a/status/12345')\n"
            "print('second https://x.com/b/status/2136654427604087202')\n"
        )
        proc = run_cli("topic", "--grok-bin", fake, "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(
            data["urls"],
            [
                "https://x.com/i/status/2136507907231404347",
                "https://x.com/i/status/2136654427604087202",
            ],
        )

    def test_not_signed_in_exit_3(self):
        fake = make_fake_grok("print('Not signed in')\n")
        proc = run_cli("topic", "--grok-bin", fake, "--json")
        self.assertEqual(proc.returncode, 3)
        self.assertFalse(json.loads(proc.stdout)["ok"])

    def test_missing_binary_exit_3(self):
        proc = run_cli("topic", "--grok-bin", "/nonexistent/grok-xyz", "--json")
        self.assertEqual(proc.returncode, 3)
        self.assertFalse(json.loads(proc.stdout)["ok"])

    def test_timeout_exit_4(self):
        fake = make_fake_grok("import time; time.sleep(5)\n")
        proc = run_cli("topic", "--grok-bin", fake, "--timeout", "1", "--json")
        self.assertEqual(proc.returncode, 4)

    def test_nonzero_exit_5(self):
        fake = make_fake_grok("import sys; print('boom'); sys.exit(7)\n")
        proc = run_cli("topic", "--grok-bin", fake, "--json")
        self.assertEqual(proc.returncode, 5)
        self.assertFalse(json.loads(proc.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
