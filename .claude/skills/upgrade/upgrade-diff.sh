#!/usr/bin/env bash
# SpecSelf kit upgrade diff — thin backwards-compatible wrapper around
# scripts/upgrade_diff.py (stdlib Python 3.11+, works natively on Windows,
# macOS, and Linux without Git Bash).
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
kit_root="$(cd "$here/../../.." && pwd)"
pybin=""
if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then
  pybin="$(command -v python3)"
elif command -v python >/dev/null 2>&1 && python --version >/dev/null 2>&1; then
  pybin="$(command -v python)"
fi
if [ -z "$pybin" ]; then
  echo "SpecSelf upgrade-diff: python3 or python is required on PATH." >&2
  exit 1
fi
exec "$pybin" "$kit_root/scripts/upgrade_diff.py" "$@"
