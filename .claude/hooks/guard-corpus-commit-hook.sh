#!/usr/bin/env bash
# SpecSelf Claude Code PreToolUse wrapper for the corpus guard.
#
# Claude Code runs this before every Bash tool call, passing the event JSON on
# stdin. We parse tool_input.command with Python stdlib (jq is not guaranteed)
# and NEVER execute that string. Two layers then apply, in order:
#
#   1. Pre-staging block (exit 2, one stderr line): a git write verb
#      (add/commit/push/stash) combined with a your-life/ pathspec (quoted and
#      wildcard forms included), or a commit with an auto-stage flag
#      (-a/--all/-A/--include) while `git status --porcelain -- your-life` is
#      non-empty. This closes the compound-command blind spot: PreToolUse fires
#      BEFORE the command runs, so for `git add your-life/x.md && git commit`
#      the staged set is still empty and layer 2 alone would see nothing.
#      .sensitive/ paths block unconditionally; ordinary corpus paths honor the
#      same private-repo opt-in as the guard (.specself-allow-corpus or
#      SPECSELF_ALLOW_CORPUS=1). This layer is a best-effort TEXT wrapper, not
#      a complete shell parser; the installed pre-commit fallback remains the
#      authoritative gate.
#   2. Staged-set guard (unchanged second line of defense): when the command
#      commits or pushes, run guard-corpus-commit.sh, which BLOCKS (exit 2,
#      whose stderr Claude surfaces) on staged corpus/.sensitive/secret hits.
#
# Anything else no-ops (exit 0). If the event JSON is missing or carries no
# tool_input.command string, we fall back to the legacy coarse text match for
# layer 2 only (no invented event shapes).
input=$(cat 2>/dev/null || true)
here="$(cd "$(dirname "$0")" && pwd)"

run_staged_guard() {
  if ! bash "$here/guard-corpus-commit.sh"; then
    echo "SpecSelf guard: refused this commit/push (see the reason above)." >&2
    echo "Unstage the flagged corpus/secret and retry." >&2
    exit 2
  fi
}

# Legacy coarse match: layer 2 always retains the baseline staged protection.
legacy_match() {
  printf '%s' "$input" | grep -q 'git' && \
  printf '%s' "$input" | grep -Eq '(commit|push)'
}

PYBIN="$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)"

if [ -z "$PYBIN" ]; then
  # No Python to parse the event: keep the pre-repair behavior (layer 2 only).
  legacy_match && run_staged_guard
  exit 0
fi

# The event JSON and the Python source need SEPARATE inputs: the heredoc owns
# stdin (the script), so the event travels as an argument. Piping the event
# into the heredoc hands stdin to the script source and leaves the parser with
# nothing to read. The command string inside is only ever parsed, never
# executed or shell-evaluated.
verdict=$("$PYBIN" - "$input" <<'PYEOF'
import json
import os
import re
import subprocess
import sys

raw = sys.argv[1] if len(sys.argv) > 1 else ""
try:
    event = json.loads(raw)
except ValueError:
    print("unparsed")
    sys.exit(0)

tool_input = event.get("tool_input") if isinstance(event, dict) else None
command = tool_input.get("command") if isinstance(tool_input, dict) else None
if not isinstance(command, str) or not command.strip():
    # The event contract carries no command to analyze; do not invent one.
    print("unparsed")
    sys.exit(0)

allow_corpus = (
    os.path.isfile(".specself-allow-corpus")
    or os.environ.get("SPECSELF_ALLOW_CORPUS") == "1"
)

# Best-effort text analysis, NOT a shell parser: split compound commands on
# shell operators and inspect each segment. The command string is never
# executed or evaluated.
segments = re.split(r"&&|\|\||[;|]", command)

WRITE_VERBS = {"add", "commit", "push", "stash"}
# Recognize common shell wrappers and git global options without evaluating
# any command text. Quoted option values may contain whitespace.
SHELL_WORD = r'''(?:[^\s"'\\]|\\.|"[^"]*"|'[^']*')+'''
GIT_RE = re.compile(
    rf"^\s*(?:(?:env|command|[A-Za-z_][A-Za-z0-9_]*=(?:{SHELL_WORD})?)\s+)*"
    rf"git\s+(?:(?:-c|-C|--git-dir|--work-tree)\s+{SHELL_WORD}\s+"
    rf"|-{SHELL_WORD}\s+)*([a-z][a-z-]*)\b(.*)$",
    re.S,
)
CORPUS_PATH_RE = re.compile(r"(^|[\s\"'`=])your-life([/\"'\s*]|$)")
SENSITIVE_PATH_RE = re.compile(r"\.sensitive/")
QUOTED_RE = re.compile(r"\"[^\"]*\"|'[^']*'")

blocked = None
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
        blocked = "git {} names a .sensitive/ path".format(verb)
        break
    if not allow_corpus and CORPUS_PATH_RE.search(segment):
        blocked = "git {} names a your-life/ corpus path".format(verb)
        break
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
        if autostage:
            try:
                probe = subprocess.run(
                    ["git", "status", "--porcelain", "--", "your-life"],
                    capture_output=True, text=True, timeout=20,
                )
                if probe.returncode == 0 and probe.stdout.strip():
                    blocked = "git commit auto-stage flag would sweep in a dirty your-life/"
                    break
            except Exception:
                pass  # best effort; the staged-set guard and fallback remain

if blocked:
    print("block:" + blocked)
elif commitish:
    print("commitish")
else:
    print("pass")
PYEOF
)

case "$verdict" in
  block:*)
    echo "SpecSelf guard: BLOCKED before staging: ${verdict#block:}. your-life/ corpus stays out of git (see steering/privacy.md)." >&2
    exit 2
    ;;
  *)
    # The parser may add blocks, but never narrow the baseline staged guard.
    legacy_match && run_staged_guard
    ;;
esac
exit 0
