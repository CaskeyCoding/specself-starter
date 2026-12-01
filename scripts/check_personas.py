#!/usr/bin/env python3
"""Check every personas/*.md file carries the required machine contract.

Stdlib only. Parses the --- frontmatter block with simple line parsing (no
pyyaml) and fails if any of the required keys — spine, tiers, cooldown_days,
voice_prompt (schemas/persona.schema.yaml) — is missing, or if cooldown_days
is not a non-negative integer. Exits 0 with a one-line summary otherwise.
"""
import re
import sys
from pathlib import Path

REQUIRED_KEYS = ("spine", "tiers", "cooldown_days", "voice_prompt")
KEY_RE = re.compile(r"^([a-z_]+):")
INT_RE = re.compile(r"^\d+$")

PERSONAS_DIR = Path(__file__).resolve().parent.parent / "personas"


def frontmatter_keys(path):
    """Return {key: raw value} for top-level keys in the --- block."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    keys = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return keys
        if line[:1] in (" ", "\t", "#"):
            continue  # continuation line or comment, not a top-level key
        m = KEY_RE.match(line)
        if m:
            keys[m.group(1)] = line[m.end():].split(" #", 1)[0].strip()
    return None  # unterminated block


def main():
    failures = []
    checked = 0
    for path in sorted(PERSONAS_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        checked += 1
        keys = frontmatter_keys(path)
        if keys is None:
            failures.append(f"{path.name}: no --- frontmatter block")
            continue
        for key in REQUIRED_KEYS:
            if key not in keys:
                failures.append(f"{path.name}: missing required key '{key}'")
        value = keys.get("cooldown_days")
        if value is not None and not INT_RE.match(value):
            failures.append(
                f"{path.name}: cooldown_days '{value}' is not a non-negative integer"
            )
    if failures:
        for line in failures:
            print(f"ERROR {line}")
        sys.exit(1)
    print(f"OK personas contract: {checked} persona files checked, all required keys present")


if __name__ == "__main__":
    main()
