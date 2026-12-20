#!/usr/bin/env python3
"""SpecSelf privacy guard — cross-platform corpus-leak and secrets protection.

Stdlib only (Python 3.11+). Works natively on Windows, macOS, and Linux with no
Git Bash or external tools required.

Refuses to commit (a) private your-life/ corpus content or (b) secret-shaped
strings. Checks file PATHS directly, not Git's ignore status, so editing
.gitignore to un-ignore your-life/ does not defeat it.

Two invocation modes:

  1. Direct / pre-commit mode (default):
       python scripts/guard_corpus_commit.py [FILES...]
     Checks the given file paths (or `git diff --cached --name-only` when no
     paths are supplied). Exits 0 if clean, 1 if blocked.

  2. Claude Code PreToolUse hook mode (`--hook`):
       python scripts/guard_corpus_commit.py --hook
     Reads the PreToolUse event JSON from stdin, inspects `tool_input.command`
     (never executing it), blocks compound git write commands targeting
     your-life/ or .sensitive/ BEFORE staging (layer 1), and runs the
     staged-set guard on commit/push commands (layer 2). Exits 0 if clean,
     2 if blocked (Claude Code surfaces stderr on exit 2).

Private-repo opt-in: create an empty `.specself-allow-corpus` file at the repo
root (or set SPECSELF_ALLOW_CORPUS=1) to allow ordinary your-life/ corpus
commits. `.sensitive/` paths and secret patterns stay blocked unconditionally.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Sequence, TextIO

STRUCTURE_NAMES = frozenset({".gitkeep", "README.md"})

SECRET_RE = re.compile(
    rb"(AKIA[0-9A-Z]{16}"
    rb"|sk-[A-Za-z0-9]{20,}"
    rb"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|aws_secret_access_key[ \t\r\n\f\v]*=)"
)

WRITE_VERBS = frozenset({"add", "commit", "push", "stash"})

# Recognize common shell wrappers and git global options without evaluating
# any command text. Quoted option values may contain whitespace.
_SHELL_WORD = r"""(?:[^\s"'\\]|\\.|"[^"]*"|'[^']*')+"""
GIT_RE = re.compile(
    rf"^\s*(?:(?:env|command|[A-Za-z_][A-Za-z0-9_]*=(?:{_SHELL_WORD})?)\s+)*"
    rf"git(?:\.exe)?\s+(?:(?:-c|-C|--git-dir|--work-tree)\s+{_SHELL_WORD}\s+"
    rf"|-{_SHELL_WORD}\s+)*([a-z][a-z-]*)\b(.*)$",
    re.S,
)
CORPUS_PATH_RE = re.compile(r"(^|[\s\"'`=])(?:\.[/\\])?your-life([/\\\"'\s*]|$)")
SENSITIVE_PATH_RE = re.compile(r"(^|[/\\\"'`\s=])\.sensitive([/\\\"'\s*]|$)")
QUOTED_RE = re.compile(r"\"[^\"]*\"|'[^']*'")
LEGACY_COMMIT_PUSH_RE = re.compile(r"(commit|push)")


def normalize_relpath(path_str: str) -> str:
    """Normalize Windows/POSIX separators and strip leading './'."""
    norm = path_str.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def corpus_versioning_allowed(cwd: Path | None = None) -> bool:
    """True when deliberate private-repo mode is active."""
    base = Path(cwd) if cwd is not None else Path.cwd()
    return (
        (base / ".specself-allow-corpus").is_file()
        or os.environ.get("SPECSELF_ALLOW_CORPUS") == "1"
    )


def is_sensitive_path(path_str: str) -> bool:
    """True if path sits inside a `.sensitive/` directory (unconditionally blocked)."""
    norm = normalize_relpath(path_str)
    parts = norm.split("/")
    return ".sensitive" in parts[:-1] or norm == ".sensitive" or norm.endswith("/.sensitive")


def is_corpus_path(path_str: str) -> bool:
    """True if path is private corpus content under your-life/ (not README.md / .gitkeep)."""
    norm = normalize_relpath(path_str)
    if not norm.startswith("your-life/"):
        return False
    base = norm.rsplit("/", 1)[-1]
    return base not in STRUCTURE_NAMES


def file_has_secret(path: Path) -> bool:
    """Return True if a text file matches a recognized secret pattern.

    Skips non-files and binary files (containing NUL bytes, mirroring `grep -I`).
    """
    if not path.is_file():
        return False
    try:
        raw = path.read_bytes()
    except OSError:
        return False
    if b"\x00" in raw:
        return False
    return SECRET_RE.search(raw) is not None


def get_staged_files(cwd: Path | None = None) -> list[str]:
    """Return paths currently staged in Git's index."""
    base = str(cwd) if cwd is not None else None
    try:
        proc = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=base,
            capture_output=True,
            text=True,
        )
    except OSError:
        return []
    if proc.returncode != 0:
        return []
    return [line for line in proc.stdout.splitlines() if line.strip()]


def check_files(
    files: Sequence[str] | None = None,
    *,
    cwd: Path | None = None,
    allow_corpus: bool | None = None,
) -> tuple[list[str], list[str]]:
    """Inspect candidate paths for corpus/.sensitive/secret hits.

    Returns (corpus_hits, secret_hits).
    """
    base = Path(cwd) if cwd is not None else Path.cwd()
    allowed = corpus_versioning_allowed(base) if allow_corpus is None else allow_corpus
    targets = list(files) if files is not None else get_staged_files(base)

    corpus_hits: list[str] = []
    secret_hits: list[str] = []

    for raw_path in targets:
        if not raw_path or not raw_path.strip():
            continue
        norm = normalize_relpath(raw_path.strip())
        # (a) The escape hatch is NEVER committed, allow_corpus notwithstanding.
        if is_sensitive_path(norm):
            corpus_hits.append(norm)
            continue
        # (b) Private corpus: anything under your-life/ beyond committed structure.
        if not allowed and is_corpus_path(norm):
            corpus_hits.append(norm)
        # (c) Secret shapes in file content.
        candidate = Path(raw_path)
        if not candidate.is_absolute():
            candidate = base / candidate
        if file_has_secret(candidate):
            secret_hits.append(norm)

    return corpus_hits, secret_hits


def run_commit_guard(
    files: Sequence[str] | None = None,
    *,
    cwd: Path | None = None,
    allow_corpus: bool | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the commit/staged-set guard. Exit 0 = clean, 1 = blocked."""
    err = stderr if stderr is not None else sys.stderr
    corpus_hits, secret_hits = check_files(files, cwd=cwd, allow_corpus=allow_corpus)
    if not corpus_hits and not secret_hits:
        return 0

    print("------------------------------------------------------------", file=err)
    print("SpecSelf privacy guard BLOCKED this commit. Your life stays yours.", file=err)
    if corpus_hits:
        print("Private corpus must never be committed:", file=err)
        for hit in corpus_hits:
            print(f"  {hit}", file=err)
    if secret_hits:
        print("Secret-shaped content detected:", file=err)
        for hit in secret_hits:
            print(f"  {hit}", file=err)
    print("This guard checks PATHS, so editing .gitignore does not bypass it.", file=err)
    print("Intentional (a private repo)? See steering/privacy.md and the guard", file=err)
    print("section in GETTING-STARTED.md.", file=err)
    print("------------------------------------------------------------", file=err)
    return 1


def _has_dirty_corpus(cwd: Path | None = None) -> bool:
    """Best-effort check whether `your-life` has modified or untracked entries."""
    base = str(cwd) if cwd is not None else None
    try:
        probe = subprocess.run(
            ["git", "status", "--porcelain", "--", "your-life"],
            cwd=base,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return probe.returncode == 0 and bool(probe.stdout.strip())
    except Exception:
        return False


def analyze_hook_command(
    command: str,
    *,
    allow_corpus: bool,
    cwd: Path | None = None,
) -> tuple[str, str | None]:
    """Best-effort text inspection of a shell command string (never executed).

    Returns ("block", reason), ("commitish", None), or ("pass", None).
    """
    segments = re.split(r"&&|\|\||[;|]", command)
    commitish = False

    for segment in segments:
        m = GIT_RE.match(segment)
        if not m:
            continue
        verb, rest = m.group(1), m.group(2)
        if verb in ("commit", "push"):
            commitish = True
        if verb not in WRITE_VERBS:
            continue
        # .sensitive/ is refused unconditionally, private mode or not.
        if SENSITIVE_PATH_RE.search(segment):
            return "block", f"git {verb} names a .sensitive/ path"
        if not allow_corpus and CORPUS_PATH_RE.search(segment):
            return "block", f"git {verb} names a your-life/ corpus path"
        # Auto-staging commits sweep a dirty corpus in without naming it.
        if verb == "commit" and not allow_corpus:
            tokens = QUOTED_RE.sub(" ", rest).split()
            autostage = False
            for tok in tokens:
                if tok in ("--all", "--include"):
                    autostage = True
                elif tok.startswith("-") and not tok.startswith("--") and (
                    "a" in tok[1:] or "A" in tok[1:]
                ):
                    autostage = True
            if autostage and _has_dirty_corpus(cwd):
                return "block", "git commit auto-stage flag would sweep in a dirty your-life/"

    if commitish:
        return "commitish", None
    return "pass", None


def _legacy_commit_push_match(text: str) -> bool:
    """Coarse fallback predicate ensuring unrecognized wrappers still hit layer 2."""
    return "git" in text and LEGACY_COMMIT_PUSH_RE.search(text) is not None


def run_pretool_hook(
    raw_input: str,
    *,
    cwd: Path | None = None,
    allow_corpus: bool | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Claude Code PreToolUse hook entrypoint. Exit 0 = clean, 2 = blocked."""
    err = stderr if stderr is not None else sys.stderr
    base = Path(cwd) if cwd is not None else Path.cwd()
    allowed = corpus_versioning_allowed(base) if allow_corpus is None else allow_corpus

    command: str | None = None
    try:
        event = json.loads(raw_input)
        if isinstance(event, dict):
            tool_input = event.get("tool_input")
            if isinstance(tool_input, dict):
                cmd = tool_input.get("command")
                if isinstance(cmd, str) and cmd.strip():
                    command = cmd
    except ValueError:
        command = None

    # Layer 1: pre-staging inspection on parsed command text.
    if command is not None:
        verdict, reason = analyze_hook_command(command, allow_corpus=allowed, cwd=base)
        if verdict == "block":
            print(
                f"SpecSelf guard: BLOCKED before staging: {reason}. "
                "your-life/ corpus stays out of git (see steering/privacy.md).",
                file=err,
            )
            return 2
        coarse_target = command
    else:
        # Unparsed / non-JSON / missing command: preserve baseline layer-2 fallback.
        coarse_target = raw_input

    # Layer 2: staged-set guard on any commit/push command.
    if _legacy_commit_push_match(coarse_target):
        if run_commit_guard(None, cwd=base, allow_corpus=allowed, stderr=err) != 0:
            print(
                "SpecSelf guard: refused this commit/push (see the reason above).",
                file=err,
            )
            print("Unstage the flagged corpus/secret and retry.", file=err)
            return 2

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "SpecSelf privacy guard: block private your-life/ corpus and "
            "secret-shaped content from being committed."
        )
    )
    parser.add_argument(
        "--hook",
        action="store_true",
        help="Run as a Claude Code PreToolUse hook reading event JSON from stdin (exit 2 on block).",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="File paths to check (defaults to `git diff --cached --name-only`).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.hook:
        raw_input = sys.stdin.read() if sys.stdin is not None else ""
        return run_pretool_hook(raw_input)
    files = args.files if args.files else None
    return run_commit_guard(files)


if __name__ == "__main__":
    raise SystemExit(main())
