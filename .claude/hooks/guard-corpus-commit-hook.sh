#!/usr/bin/env bash
# SpecSelf Claude Code PreToolUse wrapper — thin backwards-compatible wrapper
# around `scripts/guard_corpus_commit.py --hook` (stdlib Python 3.11+, works
# natively on Windows, macOS, and Linux without Git Bash).
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
kit_root="$(cd "$here/../.." && pwd)"
pybin="$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)"
if [ -z "$pybin" ]; then
  echo "SpecSelf guard: python3 or python is required on PATH." >&2
  exit 2
fi
exec "$pybin" "$kit_root/scripts/guard_corpus_commit.py" --hook "$@"
