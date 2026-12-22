#!/usr/bin/env python3
"""Generate read-only `specself-local` policy manifests and MCP client configs.

Zero-dependency Python 3.11+ helper for connecting your SpecSelf Starter
`your-life/` markdown corpus to AI clients via `specself-local`
(https://github.com/CaskeyCoding/specself-local).

`specself-starter` is the plain-markdown life OS kit and method; `specself-local`
is the separate read-only MCP server package that owns the `specself` CLI. This
script only inspects filenames (never reads your markdown content, never follows
symlinks, and never touches `your-life/.sensitive/`) and outputs copy-pasteable
configuration snippets.

Examples:
  # 1. Generate a v1 policy JSON manifest for your-life/
  python scripts/mcp-config.py --target policy --corpus your-life

  # 2. Write a policy file and print a 1-line Claude Code registration command
  python scripts/mcp-config.py --target claude-code --write-policy specself-policy.json

  # 3. Generate Claude Desktop / generic MCP JSON with explicit --allow flags
  python scripts/mcp-config.py --target claude-desktop --corpus examples/sam-rivers --include-journal

  # 4. Generate a Codex CLI TOML snippet using an existing policy file
  python scripts/mcp-config.py --target codex --policy-file specself-policy.json

  # 5. Select specific files explicitly with a 14-day rolling journal window
  python scripts/mcp-config.py --target generic \\
      --allow vision.md --allow principles/core/example.md \\
      --allow journal/2026-10-10.md --journal-days 14
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from datetime import date
from pathlib import Path
from typing import Sequence, TextIO

DEFAULT_KIT_ROOT = Path(__file__).resolve().parents[1]

# Mirrors specself-local's confined selection contract.
MAX_SELECTIONS = 100
MAX_SELECTOR_LEN = 240
MAX_JOURNAL_DAYS = 3650
DEFAULT_JOURNAL_DAYS = 14

DOMAIN_ENUM = frozenset({
    "core",
    "health",
    "integrity",
    "learning",
    "money",
    "relationships",
    "work",
})
FLAT_HORIZONS = frozenset({"goals", "areas", "projects", "habits", "journal"})
SINGLETONS = frozenset({"vision.md", "aspirational.md"})
VALID_LAYOUTS = ("auto", "flat", "starter")
VALID_TARGETS = ("policy", "claude-code", "claude-desktop", "codex", "generic")
VALID_LAUNCHERS = ("specself", "uvx")

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$", re.ASCII)
_DEVICE_RE = re.compile(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])$", re.ASCII)
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$", re.ASCII)
_SERVER_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$", re.ASCII)


class ConfigError(ValueError):
    """Actionable configuration or selector validation error."""


def normalize_selector(raw: str) -> str:
    """Normalize separators and optional `your-life/` prefix on a selector."""
    if not isinstance(raw, str):
        raise ConfigError("Selector must be a string.")
    sel = raw.strip().replace("\\", "/")
    while sel.startswith("./"):
        sel = sel[2:]
    if sel.startswith("your-life/"):
        sel = sel[len("your-life/"):]
    return sel


def validate_selector(raw: str) -> str:
    """Validate a selector against specself-local's allowlist grammar."""
    sel = normalize_selector(raw)
    if not sel or len(sel) > MAX_SELECTOR_LEN or not sel.endswith(".md"):
        raise ConfigError(
            f"Unsupported selector '{raw}': expected a lowercase .md path under "
            "vision.md, aspirational.md, principles/<domain>/, goals/, areas/, "
            "projects/, habits/, or journal/."
        )
    parts = sel.split("/")
    if any(part in ("", ".", "..", ".sensitive") for part in parts):
        raise ConfigError(f"Unsupported selector '{raw}': forbidden path segment.")
    stem = parts[-1][:-3]
    if not _SLUG_RE.fullmatch(stem) or _DEVICE_RE.fullmatch(stem):
        raise ConfigError(
            f"Unsupported selector '{raw}': filename stem '{stem}' must be "
            "lowercase ASCII [a-z0-9][a-z0-9_-]* and not a reserved device name."
        )
    if sel in SINGLETONS:
        return sel
    if len(parts) == 2 and parts[0] in FLAT_HORIZONS:
        return sel
    if len(parts) == 3 and parts[0] == "principles" and parts[1] in DOMAIN_ENUM:
        return sel
    raise ConfigError(
        f"Unsupported selector '{raw}': must be vision.md, aspirational.md, "
        "principles/<domain>/<slug>.md, or (goals|areas|projects|habits|journal)/<slug>.md."
    )


def validate_selectors(raw_selectors: Sequence[str]) -> list[str]:
    """Validate, deduplicate-check, and verify limits across a selection list."""
    validated: list[str] = []
    seen_paths: set[str] = set()
    seen_basenames: dict[str, str] = {}

    for raw in raw_selectors:
        sel = validate_selector(raw)
        if sel in seen_paths:
            continue
        basename = sel.rsplit("/", 1)[-1]
        if basename in seen_basenames:
            raise ConfigError(
                f"Duplicate basename '{basename}' between '{seen_basenames[basename]}' "
                f"and '{sel}'; specself-local rejects duplicate basenames."
            )
        seen_paths.add(sel)
        seen_basenames[basename] = sel
        validated.append(sel)

    if len(validated) > MAX_SELECTIONS:
        raise ConfigError(
            f"Too many selected files ({len(validated)}); specself-local allows "
            f"at most {MAX_SELECTIONS}."
        )
    return validated


def validate_journal_bounds(
    journal_days: int | None,
    journal_since: str | None,
) -> tuple[int | None, str | None]:
    """Validate --journal-days / --journal-since values and mutual exclusion."""
    if journal_days is not None and journal_since is not None:
        raise ConfigError("Cannot specify both --journal-days and --journal-since.")
    if journal_days is not None:
        if isinstance(journal_days, bool) or not isinstance(journal_days, int):
            raise ConfigError("--journal-days must be an integer.")
        if not 1 <= journal_days <= MAX_JOURNAL_DAYS:
            raise ConfigError(
                f"--journal-days must be between 1 and {MAX_JOURNAL_DAYS}."
            )
    if journal_since is not None:
        if not _DATE_RE.fullmatch(journal_since):
            raise ConfigError("--journal-since must be a real YYYY-MM-DD date.")
        try:
            date.fromisoformat(journal_since)
        except ValueError:
            raise ConfigError("--journal-since must be a real YYYY-MM-DD calendar date.") from None
    return journal_days, journal_since


def resolve_corpus_paths(corpus_arg: Path, layout: str) -> tuple[Path, Path]:
    """Return (mcp_root, scan_dir) for the given --corpus path and --layout.

    - `layout == 'starter'`: `mcp_root` is the repo root containing `your-life/`
      and `scan_dir` is `mcp_root / 'your-life'`.
    - `layout == 'flat'`: both `mcp_root` and `scan_dir` are `corpus_arg`.
    - `layout == 'auto'`: if `corpus_arg` contains a `your-life/` subdirectory
      and no flat `principles/` or `vision.md`, target `corpus_arg / 'your-life'`
      directly so configs point cleanly at `your-life/`.
    """
    resolved = corpus_arg.resolve()
    if layout == "starter":
        if resolved.name == "your-life":
            return resolved.parent, resolved
        return resolved, resolved / "your-life"
    if layout == "flat":
        return resolved, resolved

    # layout == "auto"
    nested = resolved / "your-life"
    has_flat = (resolved / "principles").is_dir() or (resolved / "vision.md").is_file()
    if nested.is_dir() and not has_flat:
        return nested, nested
    return resolved, resolved


def discover_selectors(
    scan_dir: Path,
    *,
    include_journal: bool = False,
) -> tuple[list[str], list[str]]:
    """Discover valid `specself-local` selectors in `scan_dir` without reading content.

    Returns (selectors, warnings). Skips symlinks, `.sensitive/`, `README.md`,
    `.gitkeep`, unsupported folders, and invalid/duplicate filenames.
    """
    selectors: list[str] = []
    warnings: list[str] = []
    if not scan_dir.is_dir():
        return selectors, warnings

    candidates: list[str] = []

    for singleton in ("vision.md", "aspirational.md"):
        p = scan_dir / singleton
        if p.is_file() and not p.is_symlink():
            candidates.append(singleton)

    principles_dir = scan_dir / "principles"
    if principles_dir.is_dir() and not principles_dir.is_symlink():
        for domain in sorted(DOMAIN_ENUM):
            ddir = principles_dir / domain
            if not ddir.is_dir() or ddir.is_symlink():
                continue
            for entry in sorted(ddir.iterdir()):
                if entry.is_symlink() or not entry.is_file():
                    continue
                if entry.name in ("README.md", ".gitkeep") or entry.suffix != ".md":
                    continue
                candidates.append(f"principles/{domain}/{entry.name}")

    horizons = ["goals", "areas", "projects", "habits"]
    if include_journal:
        horizons.append("journal")

    for horizon in horizons:
        hdir = scan_dir / horizon
        if not hdir.is_dir() or hdir.is_symlink():
            continue
        for entry in sorted(hdir.iterdir()):
            if entry.is_symlink() or not entry.is_file():
                continue
            if entry.name in ("README.md", ".gitkeep") or entry.suffix != ".md":
                continue
            candidates.append(f"{horizon}/{entry.name}")

    seen_basenames: dict[str, str] = {}
    for cand in candidates:
        try:
            sel = validate_selector(cand)
        except ConfigError:
            warnings.append(f"skipped unsupported filename: {cand}")
            continue
        basename = sel.rsplit("/", 1)[-1]
        if basename in seen_basenames:
            warnings.append(
                f"skipped duplicate basename '{basename}': {sel} "
                f"(already selected {seen_basenames[basename]})"
            )
            continue
        if len(selectors) >= MAX_SELECTIONS:
            warnings.append(
                f"reached specself-local limit of {MAX_SELECTIONS} files; "
                "remaining files omitted"
            )
            break
        seen_basenames[basename] = sel
        selectors.append(sel)

    return selectors, warnings


def build_policy_manifest(
    selectors: Sequence[str],
    *,
    layout: str = "auto",
    journal_days: int | None = None,
    journal_since: str | None = None,
) -> dict[str, object]:
    """Build a specself-local v1 policy manifest object."""
    manifest: dict[str, object] = {
        "version": 1,
        "layout": layout,
        "allow": list(selectors),
    }
    if journal_days is not None:
        manifest["journal_days"] = journal_days
    elif journal_since is not None:
        manifest["journal_since"] = journal_since
    return manifest


def build_mcp_command(
    mcp_root: Path,
    *,
    launcher: str = "specself",
    specself_bin: str | None = None,
    policy_file: Path | None = None,
    selectors: Sequence[str] = (),
    layout: str = "auto",
    journal_days: int | None = None,
    journal_since: str | None = None,
) -> tuple[str, list[str]]:
    """Build (command, args) for launching `specself mcp` over stdio."""
    if specself_bin:
        command = specself_bin.replace("\\", "/")
        args: list[str] = ["mcp", mcp_root.as_posix()]
    elif launcher == "uvx":
        command = "uvx"
        args = ["--from", "specself-local", "specself", "mcp", mcp_root.as_posix()]
    else:
        command = "specself"
        args = ["mcp", mcp_root.as_posix()]

    if policy_file is not None:
        args.extend(["--policy-file", policy_file.resolve().as_posix()])
        if layout != "auto":
            args.extend(["--layout", layout])
    else:
        if layout != "auto":
            args.extend(["--layout", layout])
        for sel in selectors:
            args.extend(["--allow", sel])
        if journal_days is not None:
            args.extend(["--journal-days", str(journal_days)])
        elif journal_since is not None:
            args.extend(["--journal-since", journal_since])

    return command, args


def render_target(
    target: str,
    *,
    server_name: str,
    command: str,
    args: Sequence[str],
    policy_manifest: dict[str, object],
) -> str:
    """Render the requested output target as a string."""
    if target == "policy":
        return json.dumps(policy_manifest, indent=2) + "\n"

    if target in ("generic", "claude-desktop"):
        payload = {
            "mcpServers": {
                server_name: {
                    "command": command,
                    "args": list(args),
                }
            }
        }
        return json.dumps(payload, indent=2) + "\n"

    if target == "claude-code":
        cmd_tokens = [
            "claude",
            "mcp",
            "add",
            "--transport",
            "stdio",
            server_name,
            "--",
            command,
            *args,
        ]
        return shlex.join(cmd_tokens) + "\n"

    if target == "codex":
        lines = [
            f"[mcp_servers.{server_name}]",
            f"command = {json.dumps(command)}",
        ]
        if args:
            lines.append("args = [")
            for item in args:
                lines.append(f"  {json.dumps(item)},")
            lines.append("]")
        else:
            lines.append("args = []")
        return "\n".join(lines) + "\n"

    raise ConfigError(f"Unsupported target: {target}")


def _assert_not_sensitive_output(path: Path) -> None:
    parts = [p.lower() for p in path.resolve().parts]
    if ".sensitive" in parts:
        raise ConfigError("Refusing to write configuration inside a .sensitive/ directory.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-config.py",
        description=(
            "Generate read-only specself-local policy manifests and MCP client "
            "configs pointing at your SpecSelf Starter your-life/ corpus."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/mcp-config.py --target policy --corpus your-life\n"
            "  python scripts/mcp-config.py --target claude-code --write-policy specself-policy.json\n"
            "  python scripts/mcp-config.py --target claude-desktop --corpus examples/sam-rivers --include-journal\n"
            "  python scripts/mcp-config.py --target codex --policy-file specself-policy.json\n"
            "  python scripts/mcp-config.py --target generic --allow vision.md --allow principles/core/example.md\n"
        ),
    )
    parser.add_argument(
        "--corpus",
        default=str(DEFAULT_KIT_ROOT / "your-life"),
        help="Path to your-life/ (or a starter kit root, or examples/sam-rivers). Defaults to <repo>/your-life.",
    )
    parser.add_argument(
        "--target",
        choices=VALID_TARGETS,
        default="generic",
        help="Output format: policy, claude-code, claude-desktop, codex, or generic (default: generic).",
    )
    parser.add_argument(
        "--policy-file",
        default=None,
        metavar="PATH",
        help="Emit MCP args using `--policy-file PATH` instead of repeating `--allow` flags.",
    )
    parser.add_argument(
        "--write-policy",
        default=None,
        metavar="PATH",
        help="Write the generated v1 policy JSON manifest to PATH (also sets --policy-file unless already given).",
    )
    parser.add_argument(
        "--allow",
        action="append",
        default=[],
        metavar="RELPATH",
        help="Explicit relative selector to include (repeatable; skips auto-discovery when provided).",
    )
    parser.add_argument(
        "--include-journal",
        action="store_true",
        help=(
            "Include journal/*.md entries when auto-discovering from --corpus "
            f"(defaults to --journal-days {DEFAULT_JOURNAL_DAYS} if no journal boundary is set)."
        ),
    )
    parser.add_argument(
        "--journal-days",
        type=int,
        default=None,
        metavar="DAYS",
        help=f"Rolling journal window in days (1..{MAX_JOURNAL_DAYS}); mutually exclusive with --journal-since.",
    )
    parser.add_argument(
        "--journal-since",
        default=None,
        metavar="YYYY-MM-DD",
        help="Fixed journal start date (YYYY-MM-DD); mutually exclusive with --journal-days.",
    )
    parser.add_argument(
        "--layout",
        choices=VALID_LAYOUTS,
        default="auto",
        help="Corpus layout passed to specself-local: auto (default), flat, or starter.",
    )
    parser.add_argument(
        "--launcher",
        choices=VALID_LAUNCHERS,
        default="specself",
        help=(
            "How the MCP client invokes specself-local: specself (default, using "
            "the installed specself executable from GitHub Release v0.3.0) or "
            "uvx (explicit opt-in)."
        ),
    )
    parser.add_argument(
        "--specself-bin",
        default=None,
        metavar="PATH",
        help="Explicit path to an installed specself executable (e.g. .venv/Scripts/specself.exe).",
    )
    parser.add_argument(
        "--server-name",
        default="specself",
        help="MCP server name in generated client configs (default: specself).",
    )
    parser.add_argument(
        "--output",
        default=None,
        metavar="PATH",
        help="Write generated output to PATH instead of stdout.",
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

    try:
        if not _SERVER_NAME_RE.fullmatch(args.server_name):
            raise ConfigError(
                f"Invalid --server-name '{args.server_name}': use ASCII letters, digits, '-' or '_'."
            )

        journal_days, journal_since = validate_journal_bounds(
            args.journal_days, args.journal_since
        )
        mcp_root, scan_dir = resolve_corpus_paths(Path(args.corpus), args.layout)

        if args.allow:
            selectors = validate_selectors(args.allow)
            warnings: list[str] = []
        else:
            want_journal = (
                args.include_journal
                or journal_days is not None
                or journal_since is not None
            )
            if want_journal and journal_days is None and journal_since is None:
                journal_days = DEFAULT_JOURNAL_DAYS
            selectors, warnings = discover_selectors(
                scan_dir, include_journal=want_journal
            )

        has_journal = any(s.startswith("journal/") for s in selectors)
        if has_journal and journal_days is None and journal_since is None:
            raise ConfigError(
                "Journal files were selected, so specself-local requires "
                "--journal-days N or --journal-since YYYY-MM-DD."
            )

        policy_manifest = build_policy_manifest(
            selectors,
            layout=args.layout,
            journal_days=journal_days,
            journal_since=journal_since,
        )

        policy_path = Path(args.policy_file) if args.policy_file else None
        if args.write_policy:
            write_target = Path(args.write_policy)
            _assert_not_sensitive_output(write_target)
            write_target.parent.mkdir(parents=True, exist_ok=True)
            write_target.write_text(
                json.dumps(policy_manifest, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            if policy_path is None:
                policy_path = write_target

        command, cmd_args = build_mcp_command(
            mcp_root,
            launcher=args.launcher,
            specself_bin=args.specself_bin,
            policy_file=policy_path,
            selectors=selectors,
            layout=args.layout,
            journal_days=journal_days,
            journal_since=journal_since,
        )

        rendered = render_target(
            args.target,
            server_name=args.server_name,
            command=command,
            args=cmd_args,
            policy_manifest=policy_manifest,
        )

        if args.output:
            out_path = Path(args.output)
            _assert_not_sensitive_output(out_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8", newline="\n")
        else:
            out.write(rendered)

        for note in warnings:
            print(f"mcp-config: note: {note}", file=err)

        if not selectors and policy_path is None and not args.allow:
            print(
                "mcp-config: note: no authored artifacts found under "
                f"{scan_dir.as_posix()} yet (generated a zero-exposure config; "
                "pass --corpus examples/sam-rivers to try with the worked example, "
                "or re-run after drafting your-life/ artifacts).",
                file=err,
            )
        return 0
    except ConfigError as exc:
        print(f"mcp-config: error: {exc}", file=err)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
