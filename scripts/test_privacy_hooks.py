#!/usr/bin/env python3
"""Cross-platform unit tests for SpecSelf privacy hooks, mode switcher, and overdue check.

Stdlib only (Python 3.11+). Uses isolated synthetic git repositories in temp
directories; never touches any real `your-life/` corpus.

Run directly:
    python scripts/test_privacy_hooks.py
Or via unittest:
    python -m unittest scripts/test_privacy_hooks.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import guard_corpus_commit as guard
import overdue
import set_privacy_mode as privacy_mode

GUARD_SCRIPT = SCRIPTS_DIR / "guard_corpus_commit.py"
PRIVACY_SCRIPT = SCRIPTS_DIR / "set_privacy_mode.py"
OVERDUE_SCRIPT = SCRIPTS_DIR / "overdue.py"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("SPECSELF_ALLOW_CORPUS", None)
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(repo: Path) -> None:
    _git(repo, "init", "-q")
    _git(
        repo,
        "-c", "user.name=Fixture",
        "-c", "user.email=fixture@example.invalid",
        "commit", "-q", "--allow-empty", "-m", "synthetic init",
    )


def _run_py(
    script: Path,
    args: list[str],
    *,
    cwd: Path,
    stdin_text: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("SPECSELF_ALLOW_CORPUS", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        input=stdin_text,
        env=env,
        capture_output=True,
        text=True,
    )


class TestCommitGuard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="specself-guard-test-")
        self.repo = Path(self._tmp.name)
        _init_repo(self.repo)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_public_mode_blocks_staged_corpus_and_allows_structure(self) -> None:
        (self.repo / "your-life" / "principles" / "core").mkdir(parents=True)
        (self.repo / "your-life" / "README.md").write_text("# structure\n", encoding="utf-8")
        (self.repo / "your-life" / "principles" / "core" / ".gitkeep").write_text("", encoding="utf-8")
        _git(self.repo, "add", "your-life/README.md", "your-life/principles/core/.gitkeep")

        res = _run_py(GUARD_SCRIPT, [], cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)

        (self.repo / "your-life" / "principles" / "core" / "sample.md").write_text(
            "synthetic corpus\n", encoding="utf-8"
        )
        _git(self.repo, "add", "your-life/principles/core/sample.md")

        res = _run_py(GUARD_SCRIPT, [], cwd=self.repo)
        self.assertEqual(res.returncode, 1)
        self.assertIn("your-life/principles/core/sample.md", res.stderr)

    def test_windows_backslash_filenames_are_caught(self) -> None:
        (self.repo / "your-life").mkdir(parents=True)
        (self.repo / "your-life" / "vision.md").write_text("vision\n", encoding="utf-8")
        res = _run_py(GUARD_SCRIPT, [r"your-life\vision.md"], cwd=self.repo)
        self.assertEqual(res.returncode, 1)
        self.assertIn("your-life/vision.md", res.stderr)

    def test_private_mode_allows_corpus_but_blocks_sensitive_and_secrets(self) -> None:
        (self.repo / "your-life" / ".sensitive").mkdir(parents=True)
        (self.repo / "your-life" / "vision.md").write_text("synthetic vision\n", encoding="utf-8")
        (self.repo / "your-life" / ".sensitive" / "raw.md").write_text("private\n", encoding="utf-8")
        (self.repo / ".specself-allow-corpus").write_text("", encoding="utf-8")

        # Ordinary corpus allowed in private mode
        res = _run_py(GUARD_SCRIPT, ["your-life/vision.md"], cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)

        # .sensitive/ stays blocked unconditionally (POSIX and Windows separators)
        res = _run_py(GUARD_SCRIPT, ["your-life/.sensitive/raw.md"], cwd=self.repo)
        self.assertEqual(res.returncode, 1)
        self.assertIn("your-life/.sensitive/raw.md", res.stderr)

        res_win = _run_py(GUARD_SCRIPT, [r"your-life\.sensitive\raw.md"], cwd=self.repo)
        self.assertEqual(res_win.returncode, 1)

        # Secrets stay blocked in private mode
        (self.repo / "your-life" / "vision.md").write_text(
            "token " + "AKIA" + "IOSFODNN7EXAMPLE\n", encoding="utf-8"
        )
        res_sec = _run_py(GUARD_SCRIPT, ["your-life/vision.md"], cwd=self.repo)
        self.assertEqual(res_sec.returncode, 1)
        self.assertIn("Secret-shaped content detected", res_sec.stderr)

    def test_secret_patterns_and_binary_file_skip(self) -> None:
        # AWS key, OpenAI-like sk- key, PEM private key, aws_secret_access_key
        # Constructed dynamically so this test file itself does not trip the guard.
        secret_samples = {
            "aws.txt": "AKIA" + "IOSFODNN7EXAMPLE\n",
            "openai.txt": "sk-" + ("a" * 24) + "\n",
            "pem.txt": "-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n",
            "ini.txt": "aws_secret_" + "access_key = dummy\n",
        }
        for name, body in secret_samples.items():
            (self.repo / name).write_text(body, encoding="utf-8")
            res = _run_py(GUARD_SCRIPT, [name], cwd=self.repo)
            self.assertEqual(res.returncode, 1, f"{name} should be blocked")
            self.assertIn(name, res.stderr)

        # Binary file containing NUL bytes + secret bytes is skipped (like grep -I)
        (self.repo / "blob.bin").write_bytes(b"\x00\x01" + b"AKIA" + b"IOSFODNN7EXAMPLE\x00")
        res_bin = _run_py(GUARD_SCRIPT, ["blob.bin"], cwd=self.repo)
        self.assertEqual(res_bin.returncode, 0, res_bin.stderr)


class TestPreToolUseHook(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="specself-hook-test-")
        self.repo = Path(self._tmp.name)
        _init_repo(self.repo)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_hook(
        self,
        command: str,
        *,
        extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        event = json.dumps({"tool_input": {"command": command}})
        return _run_py(
            GUARD_SCRIPT,
            ["--hook"],
            cwd=self.repo,
            stdin_text=event,
            extra_env=extra_env,
        )

    def test_blocks_compound_and_windows_paths_before_staging(self) -> None:
        (self.repo / "your-life").mkdir(parents=True)
        (self.repo / "your-life" / "x.md").write_text("synthetic\n", encoding="utf-8")

        blocked_cmds = [
            "git add your-life/x.md && git commit -m x",
            r"git add your-life\x.md && git commit -m x",
            r"git.exe add your-life\x.md",
            'git add "your-life/x.md" && git commit -m x',
            "git add 'your-life/*' && git commit -m x",
            "git add your-life && git commit -m x",
            "git stash push -- your-life/x.md",
            "env git -c user.name=Fixture add your-life/x.md && git commit -m x",
            "git commit -a -m x",
            "git commit -am x",
            "git commit --all -m x",
            "git commit --include your-life/x.md -m x",
        ]
        for cmd in blocked_cmds:
            res = self._run_hook(cmd)
            self.assertEqual(res.returncode, 2, f"Expected block for: {cmd}\n{res.stderr}")

    def test_allows_safe_and_readonly_commands(self) -> None:
        allowed_cmds = [
            "git add README.md && git commit -m docs",
            "git commit -a -m clean",
            "git status && git diff your-life/",
            'echo "git add your-life/x.md"',
            "ls -la",
        ]
        for cmd in allowed_cmds:
            res = self._run_hook(cmd)
            self.assertEqual(res.returncode, 0, f"Expected pass for: {cmd}\n{res.stderr}")

    def test_unrelated_json_fields_do_not_trigger_block(self) -> None:
        event = json.dumps({
            "tool_input": {"command": "echo harmless"},
            "session_id": "git add your-life/x.md && git commit -m x",
        })
        res = _run_py(GUARD_SCRIPT, ["--hook"], cwd=self.repo, stdin_text=event)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_private_mode_allows_corpus_but_still_blocks_sensitive_and_secrets(self) -> None:
        (self.repo / "your-life" / ".sensitive").mkdir(parents=True)
        (self.repo / "your-life" / "x.md").write_text("synthetic\n", encoding="utf-8")
        (self.repo / "your-life" / ".sensitive" / "s.md").write_text("secret\n", encoding="utf-8")
        (self.repo / ".specself-allow-corpus").write_text("", encoding="utf-8")

        res_ok = self._run_hook("git add your-life/x.md && git commit -m x")
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)

        res_sens = self._run_hook("git add your-life/.sensitive/s.md && git commit -m x")
        self.assertEqual(res_sens.returncode, 2)

        res_sens_win = self._run_hook(r"git add your-life\.sensitive\s.md && git commit -m x")
        self.assertEqual(res_sens_win.returncode, 2)

        # Layer 2 staged secret check still fires in private mode
        (self.repo / "keys.txt").write_text("AKIA" + "IOSFODNN7EXAMPLE\n", encoding="utf-8")
        _git(self.repo, "add", "keys.txt")
        res_sec = self._run_hook("git commit -m x")
        self.assertEqual(res_sec.returncode, 2)

    def test_malformed_input_preserves_layer2_staged_guard(self) -> None:
        (self.repo / "your-life").mkdir(parents=True)
        (self.repo / "your-life" / "x.md").write_text("synthetic\n", encoding="utf-8")
        _git(self.repo, "add", "your-life/x.md")

        # Raw non-JSON text containing git + commit still invokes staged guard
        res_block = _run_py(GUARD_SCRIPT, ["--hook"], cwd=self.repo, stdin_text="git commit -m x")
        self.assertEqual(res_block.returncode, 2)

        # Unrelated non-JSON text does not crash
        res_safe = _run_py(GUARD_SCRIPT, ["--hook"], cwd=self.repo, stdin_text="not json at all")
        self.assertEqual(res_safe.returncode, 0)


class TestSetPrivacyMode(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="specself-privacy-mode-")
        self.root = Path(self._tmp.name)
        _init_repo(self.root)
        # Copy the kit's real .gitignore as baseline
        (self.root / ".gitignore").write_bytes((KIT_ROOT / ".gitignore").read_bytes())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_toggle_public_private_public_idempotent(self) -> None:
        # Default status is public
        res = _run_py(PRIVACY_SCRIPT, ["--status", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res.returncode, 0)
        self.assertTrue(res.stdout.startswith("public\n"))

        # Switch to private
        res_priv = _run_py(PRIVACY_SCRIPT, ["--private", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_priv.returncode, 0, res_priv.stderr)
        self.assertTrue((self.root / ".specself-allow-corpus").is_file())
        self.assertEqual(privacy_mode.get_privacy_mode(self.root), "private")
        gi_priv = (self.root / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("your-life/.sensitive/**", gi_priv)
        self.assertNotIn("\nyour-life/**\n", gi_priv)
        # Ensure LF endings are preserved
        self.assertNotIn(b"\r\n", (self.root / ".gitignore").read_bytes())

        # Idempotent second --private call
        res_priv2 = _run_py(PRIVACY_SCRIPT, ["--private", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_priv2.returncode, 0)
        self.assertIn("already present", res_priv2.stdout)
        self.assertEqual((self.root / ".gitignore").read_text(encoding="utf-8"), gi_priv)

        # Status now reports private
        res_st = _run_py(PRIVACY_SCRIPT, ["--status", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_st.returncode, 0)
        self.assertTrue(res_st.stdout.startswith("private\n"))

        # Switch back to public
        res_pub = _run_py(PRIVACY_SCRIPT, ["--public", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_pub.returncode, 0, res_pub.stderr)
        self.assertFalse((self.root / ".specself-allow-corpus").exists())
        self.assertEqual(privacy_mode.get_privacy_mode(self.root), "public")
        gi_pub = (self.root / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("your-life/**", gi_pub)

        # Idempotent second --public call
        res_pub2 = _run_py(PRIVACY_SCRIPT, ["--public", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_pub2.returncode, 0)
        self.assertIn("already absent", res_pub2.stdout)

    def test_public_warns_when_corpus_files_remain_tracked(self) -> None:
        (self.root / "your-life").mkdir(parents=True)
        (self.root / "your-life" / "vision.md").write_text("# vision\n", encoding="utf-8")
        _run_py(PRIVACY_SCRIPT, ["--private", "--root", str(self.root)], cwd=self.root)
        _git(self.root, "add", "your-life/vision.md")

        res_pub = _run_py(PRIVACY_SCRIPT, ["--public", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res_pub.returncode, 0)
        self.assertIn("WARNING:", res_pub.stderr)
        self.assertIn("your-life/vision.md", res_pub.stderr)

    def test_missing_markers_fails_safely(self) -> None:
        (self.root / ".gitignore").write_text("*.log\n", encoding="utf-8")
        res = _run_py(PRIVACY_SCRIPT, ["--private", "--root", str(self.root)], cwd=self.root)
        self.assertEqual(res.returncode, 1)
        self.assertIn("markers not found", res.stderr)
        self.assertEqual((self.root / ".gitignore").read_text(encoding="utf-8"), "*.log\n")
        self.assertFalse((self.root / ".specself-allow-corpus").exists())


class TestOverdueScript(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="specself-overdue-test-")
        self.reviews = Path(self._tmp.name) / "reviews"
        self.reviews.mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_empty_reviews_nudges_getting_started(self) -> None:
        res = _run_py(
            OVERDUE_SCRIPT,
            [str(self.reviews), "--today", "2026-04-15"],
            cwd=self.reviews.parent,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("no reviews yet", res.stdout)

    def test_current_vs_overdue_tiers(self) -> None:
        # On 2026-04-15 (2026-W16, 2026-04, 2026-Q2, 2026):
        # 2026-W15, 2026-03, 2026-Q1, 2025 are only 1 period behind -> NOT overdue.
        (self.reviews / "2026-W15-weekly.md").write_text("", encoding="utf-8")
        (self.reviews / "2026-03-monthly.md").write_text("", encoding="utf-8")
        (self.reviews / "2026-Q1-quarterly.md").write_text("", encoding="utf-8")
        (self.reviews / "2025-annual.md").write_text("", encoding="utf-8")
        (self.reviews / "coherence").mkdir()
        (self.reviews / "coherence" / "2026-04-10.md").write_text("", encoding="utf-8")

        res_ok = _run_py(
            OVERDUE_SCRIPT,
            [str(self.reviews), "--today", "2026-04-15"],
            cwd=self.reviews.parent,
        )
        self.assertEqual(res_ok.returncode, 0)
        self.assertEqual(res_ok.stdout.strip(), "")

        # Two months later (2026-06-15): weekly, monthly, and coherence are overdue.
        res_late = _run_py(
            OVERDUE_SCRIPT,
            [str(self.reviews), "--today", "2026-06-15"],
            cwd=self.reviews.parent,
        )
        self.assertEqual(res_late.returncode, 0)
        self.assertIn("weekly review overdue", res_late.stdout)
        self.assertIn("monthly review overdue", res_late.stdout)
        self.assertIn("latest coherence report is", res_late.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
