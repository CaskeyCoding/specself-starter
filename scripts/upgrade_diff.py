#!/usr/bin/env python3
"""SpecSelf kit upgrade diff: STRUCTURE ONLY, read-only (stdlib Python 3.11+).

Shows what upstream changed in the kit's *structure* (templates/, steering/,
personas/, .claude/, scripts/, schemas/, .github/, privacy config, and docs)
since the merge base with your fork, so you can pull upstream improvements
after you've diverged, WITHOUT ever touching your private `your-life/` corpus.
Distinguishes added/modified structure files (apply via `git checkout`) from
deleted or renamed-away structure files (remove via `git rm`) and warns
private-mode forks when upstream updates `.gitignore`.

This script never reads, diffs, proposes, removes, or writes anything under
`your-life/`; it is a dry run that writes nothing at all.

Works natively on Windows, macOS, and Linux without Git Bash.

Usage:
    python scripts/upgrade_diff.py [UPSTREAM_REF]

UPSTREAM_REF defaults to "upstream/main". Set up the remote once:
    git remote add upstream <the-starter-repo-url>
    git fetch upstream
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Sequence, TextIO

# The committed structure the kit ships and upgrades. `your-life/` is
# DELIBERATELY absent: your corpus is never compared, proposed, or touched.
STRUCTURE: tuple[str, ...] = (
    "templates",
    "steering",
    "personas",
    ".claude",
    "scripts",
    "schemas",
    ".github",
    ".gitignore",
    ".pre-commit-config.yaml",
    "AGENTS.md",
    "CLAUDE.md",
    "GETTING-STARTED.md",
    "FIRST-WEEKLY-REVIEW.md",
    "README.md",
    "CHANGELOG.md",
    "UPGRADING.md",
    "EXTRACTION.md",
    "examples",
)

REFUSE_CORPUS_MSG = (
    "refusing: your-life is your corpus, not kit structure; never upgraded."
)

CHANGED_HEADER = (
    "Upstream changed these structure files (your edits win where you diverged):"
)
REMOVED_HEADER = (
    "Upstream removed or renamed away these structure files (review before deleting):"
)


def _normalize_rel_path(path: str) -> str:
    """Normalize slashes and strip leading `./` for consistent path checks."""
    norm = path.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.rstrip("/")


def is_corpus_path(path: str) -> bool:
    """Return True if *path* targets `your-life` or anything inside it."""
    norm = _normalize_rel_path(path).lower()
    return norm == "your-life" or norm.startswith("your-life/")


def validate_structure_paths(paths: Sequence[str]) -> str | None:
    """Hard guard: refuse if any path targets `your-life/`."""
    for p in paths:
        if is_corpus_path(p):
            return REFUSE_CORPUS_MSG
    return None


def parse_name_status_z(raw: str) -> tuple[list[str], list[str]]:
    """Parse `git diff --name-status -z` output into `(updated, removed)` lists.

    Returns deduplicated, sorted lists of POSIX paths:
      - `updated`: added, modified, type-changed, copied, or rename destinations
        (apply with `git checkout <upstream> -- <path>`).
      - `removed`: deleted or renamed-away source paths
        (remove with `git rm -- <path>`).
    """
    tokens = raw.split("\0")
    updated: set[str] = set()
    removed: set[str] = set()
    i = 0
    n = len(tokens)
    while i < n:
        status = tokens[i]
        if not status:
            i += 1
            continue
        code = status[0]
        if code in ("R", "C"):
            if i + 2 >= n:
                break
            old_path = tokens[i + 1]
            new_path = tokens[i + 2]
            i += 3
            if code == "R" and old_path:
                removed.add(old_path)
            if new_path:
                updated.add(new_path)
        else:
            if i + 1 >= n:
                break
            path = tokens[i + 1]
            i += 2
            if not path:
                continue
            if code == "D":
                removed.add(path)
            else:
                updated.add(path)
    return sorted(updated), sorted(removed)


def _run_git(
    args: Sequence[str], *, cwd: Path
) -> tuple[int | None, str, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return None, "", "git not found on PATH"


def _resolve_repo_root(explicit_root: str | None) -> Path:
    if explicit_root is not None:
        return Path(explicit_root).resolve()
    cwd = Path.cwd()
    rc, out, _err = _run_git(["rev-parse", "--show-toplevel"], cwd=cwd)
    if rc == 0 and out.strip():
        return Path(out.strip()).resolve()
    return cwd


def _locally_modified_retired_paths(
    repo_root: Path, base: str, removed: Sequence[str]
) -> list[str]:
    """Return retired paths that still exist locally and differ from *base*.

    Comparing *base* to the working tree catches both committed fork edits in
    HEAD and uncommitted local edits on files upstream deleted or renamed away.
    """
    if not removed:
        return []
    rc, diff_out, _diff_err = _run_git(
        [
            "-c",
            "core.quotepath=false",
            "diff",
            "--name-only",
            base,
            "--",
            *removed,
        ],
        cwd=repo_root,
    )
    if rc != 0:
        return []
    modified: set[str] = set()
    for line in diff_out.splitlines():
        path = line.strip()
        if path and (repo_root / path).exists():
            modified.add(path)
    return sorted(modified)


def run_upgrade_diff(
    upstream: str = "upstream/main",
    *,
    root: Path | None = None,
    structure: Sequence[str] = STRUCTURE,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the read-only structure-only upgrade diff and return an exit code.

    Exit codes:
      0 - Up to date, or upstream structure changes listed successfully.
      1 - Missing upstream ref (or git not available).
      2 - Guard violation (your-life/ in path list) or no merge base
          (unrelated histories).
    """
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr

    guard_error = validate_structure_paths(structure)
    if guard_error is not None:
        print(guard_error, file=err)
        return 2

    repo_root = (
        root.resolve() if root is not None else _resolve_repo_root(None)
    )

    rc, _verify_out, verify_err = _run_git(
        ["rev-parse", "--verify", "--quiet", upstream], cwd=repo_root
    )
    if rc is None:
        print(f"Can't run git: {verify_err}", file=err)
        return 1
    if rc != 0:
        print(
            f"Can't find '{upstream}'. Add the starter as a remote and fetch it:",
            file=err,
        )
        print(
            "  git remote add upstream <the-starter-repo-url> && git fetch upstream",
            file=err,
        )
        return 1

    rc, base_out, _base_err = _run_git(
        ["merge-base", "HEAD", upstream], cwd=repo_root
    )
    if rc != 0 or not base_out.strip():
        print(
            f"Can't find a merge base between HEAD and '{upstream}' "
            "(unrelated histories).",
            file=err,
        )
        print(
            "Fetch the shared history or choose an upstream ref with a "
            "common ancestor.",
            file=err,
        )
        return 2
    base = base_out.strip()

    print(
        f"SpecSelf upgrade: upstream structure changes since merge base with {upstream}",
        file=out,
    )
    print("(your-life/ corpus is never compared or touched)", file=out)
    print("", file=out)

    rc, status_out, status_err = _run_git(
        [
            "-c",
            "core.quotepath=false",
            "diff",
            "--name-status",
            "-z",
            base,
            upstream,
            "--",
            *structure,
        ],
        cwd=repo_root,
    )
    if rc != 0:
        print(
            f"git diff --name-status failed: {status_err.strip()}",
            file=err,
        )
        return 2

    updated, removed = parse_name_status_z(status_out)

    # Defense-in-depth: even if git ever returned a corpus path in either
    # added/modified or removed/renamed lists, fail closed.
    for path in (*updated, *removed):
        if is_corpus_path(path):
            print(REFUSE_CORPUS_MSG, file=err)
            return 2

    if not updated and not removed:
        print(
            "Up to date: no upstream structure changes since your fork. "
            "Nothing to do.",
            file=out,
        )
        return 0

    rc, stat_out, stat_err = _run_git(
        [
            "-c",
            "core.quotepath=false",
            "diff",
            "--stat",
            base,
            upstream,
            "--",
            *structure,
        ],
        cwd=repo_root,
    )
    if rc != 0:
        print(f"git diff --stat failed: {stat_err.strip()}", file=err)
        return 2

    stat_clean = stat_out.rstrip("\r\n")
    if stat_clean:
        print(stat_clean, file=out)

    if updated:
        print("", file=out)
        print(CHANGED_HEADER, file=out)
        for path in updated:
            print(f"  {path}", file=out)

    if removed:
        print("", file=out)
        print(REMOVED_HEADER, file=out)
        for path in removed:
            print(f"  {path}", file=out)

    print("", file=out)
    print(
        "DRY RUN: nothing was written. Apply selectively, one file at a time:",
        file=out,
    )
    if updated:
        print(
            f"  git checkout {upstream} -- <path>     # take upstream's version of one file",
            file=out,
        )
        print(
            f"  git difftool {upstream} -- <path>     # or merge by hand, keeping your edits",
            file=out,
        )
    if removed:
        print(
            "  git rm -- <path>                      # remove a deleted or renamed-away structure file",
            file=out,
        )

    modified_retired = _locally_modified_retired_paths(repo_root, base, removed)
    if modified_retired:
        print("", file=out)
        print(
            "WARNING (local edits on retired paths): these removed/renamed-away "
            "structure files have local edits since the merge base:",
            file=out,
        )
        for path in modified_retired:
            print(f"  {path}", file=out)
        print(
            "Review and migrate your local edits before running `git rm -- <path>`.",
            file=out,
        )

    if ".gitignore" in updated and (repo_root / ".specself-allow-corpus").is_file():
        print("", file=out)
        print(
            "WARNING (private mode): .specself-allow-corpus is present and "
            "upstream changed .gitignore.",
            file=out,
        )
        print(
            "Checking out upstream's .gitignore resets it to public-mode rules "
            "(hiding untracked your-life/ files from git status).",
            file=out,
        )
        print(
            "If you apply .gitignore, re-run:",
            file=out,
        )
        print(
            "  python scripts/set_privacy_mode.py --private",
            file=out,
        )

    print("", file=out)
    print(
        "Then bump your local note of the version you're on (see CHANGELOG.md).",
        file=out,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "SpecSelf kit upgrade diff (structure only, read-only, never "
            "compares or touches your-life/)."
        )
    )
    parser.add_argument(
        "upstream",
        nargs="?",
        default="upstream/main",
        help="Upstream Git ref to compare against (default: upstream/main).",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Override the repository root directory (defaults to current Git repo).",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else None
    return run_upgrade_diff(
        args.upstream,
        root=root,
        stdout=stdout,
        stderr=stderr,
    )


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", newline="\n")
            except OSError:
                pass
    raise SystemExit(main())
