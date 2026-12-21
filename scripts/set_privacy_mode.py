#!/usr/bin/env python3
"""SpecSelf privacy-mode switcher (cross-platform stdlib Python 3.11+).

Manages the fenced privacy-mode block in `.gitignore` plus the
`.specself-allow-corpus` marker read by `scripts/guard_corpus_commit.py`.
Works natively on Windows, macOS, and Linux without Git Bash.

Usage:
    python scripts/set_privacy_mode.py --status
    python scripts/set_privacy_mode.py --private
    python scripts/set_privacy_mode.py --public

`--private` and `--public` are idempotent: running either twice changes nothing
the second time. `your-life/.sensitive/**` stays ignored in both modes.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Sequence, TextIO

DEFAULT_KIT_ROOT = Path(__file__).resolve().parents[1]

BEGIN_MARKER_PREFIX = "# >>> specself privacy mode"
END_MARKER = "# <<< specself privacy mode"

PUBLIC_BLOCK = (
    "your-life/**\n"
    "!your-life/\n"
    "!your-life/**/\n"
    "!your-life/**/README.md\n"
    "!your-life/**/.gitkeep\n"
    "!your-life/README.md"
)

# The escape hatch stays uncommittable even when the rest of your-life/ is
# versioned in private mode.
PRIVATE_BLOCK = "your-life/.sensitive/**"

STRUCTURE_NAMES = frozenset({"README.md", ".gitkeep"})


def _find_markers(lines: list[str]) -> tuple[int | None, int | None]:
    begin_idx = None
    end_idx = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if begin_idx is None and stripped.startswith(BEGIN_MARKER_PREFIX):
            begin_idx = idx
        elif begin_idx is not None and stripped == END_MARKER:
            end_idx = idx
            break
    return begin_idx, end_idx


def _read_gitignore_lines(gitignore: Path) -> list[str] | None:
    if not gitignore.is_file():
        return None
    return gitignore.read_text(encoding="utf-8").splitlines()


def get_privacy_mode(root: Path) -> str:
    """Return 'public' or 'private' for the given kit root."""
    gitignore = root / ".gitignore"
    allow_marker = root / ".specself-allow-corpus"
    lines = _read_gitignore_lines(gitignore)
    if lines is None:
        return "private"
    begin_idx, end_idx = _find_markers(lines)
    if begin_idx is None or end_idx is None:
        return "private"
    current = "\n".join(lines[begin_idx + 1 : end_idx])
    if current == PUBLIC_BLOCK and not allow_marker.is_file():
        return "public"
    return "private"


def _replace_block(root: Path, new_block: str, *, stderr: TextIO) -> bool:
    gitignore = root / ".gitignore"
    lines = _read_gitignore_lines(gitignore)
    if lines is None:
        print(f"set-privacy-mode: {gitignore.name} not found in {root}.", file=stderr)
        return False
    begin_idx, end_idx = _find_markers(lines)
    if begin_idx is None or end_idx is None:
        print(f"set-privacy-mode: markers not found in {gitignore.name}.", file=stderr)
        print(
            f"Expected '{BEGIN_MARKER_PREFIX}...' and '{END_MARKER}'. "
            "Not touching the file.",
            file=stderr,
        )
        return False

    updated = (
        lines[: begin_idx + 1]
        + new_block.splitlines()
        + lines[end_idx:]
    )
    gitignore.write_text("\n".join(updated) + "\n", encoding="utf-8", newline="\n")
    return True


def _tracked_corpus_files(root: Path) -> list[str]:
    """Return tracked non-structure files under your-life/, if inside a git repo."""
    try:
        probe = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if probe.returncode != 0:
            return []
        ls = subprocess.run(
            ["git", "ls-files", "your-life"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if ls.returncode != 0:
            return []
    except OSError:
        return []

    tracked: list[str] = []
    for raw in ls.stdout.splitlines():
        norm = raw.strip().replace("\\", "/")
        if not norm:
            continue
        base = norm.rsplit("/", 1)[-1]
        if base not in STRUCTURE_NAMES:
            tracked.append(norm)
    return tracked


def do_status(root: Path, *, stdout: TextIO) -> int:
    mode = get_privacy_mode(root)
    if mode == "public":
        print("public", file=stdout)
        print(
            "your-life/ corpus is gitignored; only README.md and .gitkeep commit.",
            file=stdout,
        )
    else:
        print("private", file=stdout)
        print(
            "your-life/ corpus is versioned in this repo; "
            "your-life/.sensitive/** still ignored.",
            file=stdout,
        )
    return 0


def do_private(root: Path, *, stdout: TextIO, stderr: TextIO) -> int:
    if not _replace_block(root, PRIVATE_BLOCK, stderr=stderr):
        return 1
    allow_marker = root / ".specself-allow-corpus"
    if allow_marker.is_file():
        print(".specself-allow-corpus already present.", file=stdout)
    else:
        allow_marker.write_text("", encoding="utf-8", newline="\n")
        print("Created .specself-allow-corpus.", file=stdout)
    print("Private mode set: your-life/ corpus will now be tracked by git.", file=stdout)
    print("your-life/.sensitive/** stays ignored, no exceptions.", file=stdout)
    print("The commit guard now allows corpus commits. Only use this in a", file=stdout)
    print("PRIVATE remote (see steering/privacy.md).", file=stdout)
    return 0


def do_public(root: Path, *, stdout: TextIO, stderr: TextIO) -> int:
    if not _replace_block(root, PUBLIC_BLOCK, stderr=stderr):
        return 1
    allow_marker = root / ".specself-allow-corpus"
    if allow_marker.is_file():
        allow_marker.unlink()
        print("Removed .specself-allow-corpus.", file=stdout)
    else:
        print(".specself-allow-corpus already absent.", file=stdout)
    print("Public mode restored: your-life/ corpus is gitignored again.", file=stdout)

    tracked = _tracked_corpus_files(root)
    if tracked:
        print("------------------------------------------------------------", file=stderr)
        print("WARNING: these your-life/ files are already tracked by git and", file=stderr)
        print("will STAY tracked (restoring .gitignore does not untrack them):", file=stderr)
        for path in tracked:
            print(f"  {path}", file=stderr)
        print("To remove them from git (your local copies are kept):", file=stderr)
        print("  git rm --cached -r <path>   # for each path above, then commit", file=stderr)
        print("------------------------------------------------------------", file=stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Switch SpecSelf Starter between public mode (your-life/ gitignored) "
            "and private mode (your-life/ versioned in a private repo)."
        )
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--status",
        action="store_true",
        help="Print the current privacy mode.",
    )
    group.add_argument(
        "--private",
        action="store_true",
        help="Version your-life/ corpus (private remote only).",
    )
    group.add_argument(
        "--public",
        action="store_true",
        help="Restore the default: your-life/ corpus stays uncommitted.",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Override the kit root directory (defaults to the repo containing this script).",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else DEFAULT_KIT_ROOT

    if args.status:
        return do_status(root, stdout=out)
    if args.private:
        return do_private(root, stdout=out, stderr=err)
    return do_public(root, stdout=out, stderr=err)


if __name__ == "__main__":
    raise SystemExit(main())
