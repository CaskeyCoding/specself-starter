#!/bin/sh
# SpecSelf privacy-mode switcher — thin backwards-compatible wrapper around
# scripts/set_privacy_mode.py (stdlib Python 3.11+, works natively on
# Windows, macOS, and Linux without Git Bash).
set -eu

script_dir=$(cd -- "$(dirname -- "$0")" >/dev/null 2>&1 && pwd)
pybin=$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)
if [ -z "$pybin" ]; then
  echo "set-privacy-mode: python3 or python is required on PATH." >&2
  exit 1
fi
exec "$pybin" "$script_dir/set_privacy_mode.py" "$@"
