#!/usr/bin/env bash
# SpecSelf guard regression tests.
#
# Exercises the PreToolUse corpus-guard wrapper and doctor Check 2 against
# SYNTHETIC git repositories built in a temp dir. No real your-life/ corpus is
# ever touched: fixtures carry only synthetic your-life/x.md content we create
# here, and every fixture commit uses a command-local identity. The temp root
# is created with mktemp -d (honoring TMPDIR) and only that exact directory is
# removed on exit.
#
# Exits 0 when every expectation holds, 1 otherwise. Each check prints
# "ok <name>" or "FAIL <name>" so a wrong outcome fails the run, not just
# prints an observation.
set -uo pipefail

KIT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

PYBIN="$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)"
if [ -z "$PYBIN" ]; then
  echo "FATAL: need python3 or python on PATH (the guard wrapper uses stdlib json)." >&2
  exit 1
fi

TMPBASE="${TMPDIR:-/tmp}"
TMPBASE="${TMPBASE%/}"
TMPROOT="$(mktemp -d "$TMPBASE/ssrev34-guard.XXXXXX")" || exit 1
case "$TMPROOT" in
  "$TMPBASE"/ssrev34-guard.*) ;;
  *) echo "FATAL: refusing to work in unexpected temp root: $TMPROOT" >&2; exit 1 ;;
esac
cleanup() {
  # Remove ONLY the exact validated temp root this script created.
  case "$TMPROOT" in
    "$TMPBASE"/ssrev34-guard.*) rm -rf -- "$TMPROOT" ;;
    *) echo "WARN: skipping cleanup of unexpected path: $TMPROOT" >&2 ;;
  esac
}
trap cleanup EXIT

FAILURES=0
ok()  { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n' "$1"; FAILURES=$((FAILURES + 1)); }

# ---------------------------------------------------------------------------
# Fixture builders (synthetic repos only)
# ---------------------------------------------------------------------------

FIXTURE_NAME="Fixture"
FIXTURE_EMAIL="fixture@example.invalid"

# A minimal repo with the guard hooks copied in. Public mode by default (no
# .specself-allow-corpus); deliberately NO .gitignore so the fixture shell can
# stage synthetic corpus paths directly for the staged-set tests.
build_hook_repo() {
  local dest="$1"
  mkdir -p "$dest/.claude/hooks" "$dest/scripts"
  cp "$KIT_ROOT/.claude/hooks/guard-corpus-commit-hook.sh" "$dest/.claude/hooks/"
  cp "$KIT_ROOT/.claude/hooks/guard-corpus-commit.sh" "$dest/.claude/hooks/"
  cp "$KIT_ROOT/scripts/guard_corpus_commit.py" "$dest/scripts/"
  git -C "$dest" init -q
  git -C "$dest" -c user.name="$FIXTURE_NAME" -c user.email="$FIXTURE_EMAIL" \
    commit -q --allow-empty -m "synthetic fixture init"
}

# The minimum synthetic kit structure doctor.py needs: settings.json, both
# hook scripts, overdue.py/overdue.sh, validate.py, .pre-commit-config.yaml,
# the kit .gitignore posture, and empty your-life/ structure. $2 = doctor.py source.
build_doctor_repo() {
  local dest="$1" doctor_src="$2"
  mkdir -p "$dest/.claude/hooks" "$dest/scripts" \
    "$dest/your-life/reviews" "$dest/your-life/journal"
  cp "$KIT_ROOT/.claude/hooks/guard-corpus-commit-hook.sh" "$dest/.claude/hooks/"
  cp "$KIT_ROOT/.claude/hooks/guard-corpus-commit.sh" "$dest/.claude/hooks/"
  cp "$KIT_ROOT/.claude/settings.json" "$dest/.claude/"
  cp "$KIT_ROOT/.pre-commit-config.yaml" "$dest/"
  cp "$KIT_ROOT/scripts/guard_corpus_commit.py" "$dest/scripts/"
  cp "$KIT_ROOT/scripts/overdue.py" "$dest/scripts/"
  cp "$KIT_ROOT/scripts/overdue.sh" "$dest/scripts/"
  cp "$KIT_ROOT/scripts/validate.py" "$dest/scripts/"
  cp "$doctor_src" "$dest/scripts/doctor.py"
  cp "$KIT_ROOT/.gitignore" "$dest/.gitignore"
  printf '# synthetic corpus structure (fixture only)\n' > "$dest/your-life/README.md"
  git -C "$dest" init -q
  git -C "$dest" add .gitignore your-life/README.md
  git -C "$dest" -c user.name="$FIXTURE_NAME" -c user.email="$FIXTURE_EMAIL" \
    commit -q -m "synthetic fixture init"
}

# ---------------------------------------------------------------------------
# Hook assertions
# ---------------------------------------------------------------------------

json_event() {
  "$PYBIN" -c 'import json, sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$1"
}

# run_hook REPO EVENT [ENV=VAL ...] -> RC, output in $TMPROOT/hook.out
run_hook() {
  local repo="$1" event="$2"
  shift 2
  (cd "$repo" && env "$@" bash .claude/hooks/guard-corpus-commit-hook.sh \
      <<<"$event") >"$TMPROOT/hook.out" 2>&1
  RC=$?
}

# expect_hook NAME REPO COMMAND EXPECTED_EXIT [ENV=VAL ...]
expect_hook() {
  local name="$1" repo="$2" command_text="$3" want="$4"
  shift 4
  run_hook "$repo" "$(json_event "$command_text")" "$@"
  if [ "$RC" -eq "$want" ]; then
    ok "$name (expected exit $want, got $RC): $command_text"
  else
    bad "$name — expected exit $want, got $RC"
    sed 's/^/    hook: /' "$TMPROOT/hook.out"
  fi
}

# expect_hook_raw NAME REPO RAWJSON EXPECTED_EXIT — for malformed-event cases.
expect_hook_raw() {
  local name="$1" repo="$2" raw="$3" want="$4"
  run_hook "$repo" "$raw"
  if [ "$RC" -eq "$want" ]; then
    ok "$name"
  else
    bad "$name — expected exit $want, got $RC"
    sed 's/^/    hook: /' "$TMPROOT/hook.out"
  fi
}

# ---------------------------------------------------------------------------
# Doctor assertions (Check 2 line only; other checks are covered by the
# explicit unchanged-check expectations at the end)
# ---------------------------------------------------------------------------

# run_doctor KITDIR [ENV=VAL ...] -> RC, output in $TMPROOT/doctor.out
run_doctor() {
  local kit="$1"
  shift
  (cd "$kit" && env "$@" "$PYBIN" scripts/doctor.py --today 2026-10-07) \
    >"$TMPROOT/doctor.out" 2>&1
  RC=$?
}

# expect_check2 NAME KITDIR PASS|FAIL [ENV=VAL ...]
expect_check2() {
  local name="$1" kit="$2" want="$3"
  shift 3
  run_doctor "$kit" "$@"
  if grep -q "^$want  Check 2 " "$TMPROOT/doctor.out"; then
    ok "$name"
  else
    bad "$name — expected '$want  Check 2', got:"
    grep 'Check 2' "$TMPROOT/doctor.out" | sed 's/^/    /'
  fi
}

# ===========================================================================
# Part 1: the PreToolUse wrapper — compound-command blind spot
# ===========================================================================

H1="$TMPROOT/h1"
build_hook_repo "$H1"
mkdir -p "$H1/your-life"
printf 'synthetic corpus\n' > "$H1/your-life/x.md"   # untracked => your-life is dirty

# -- compound add-your-life + commit must block BEFORE staging ----------------
expect_hook "compound add your-life + commit blocks" \
  "$H1" 'git add your-life/x.md && git commit -m x' 2

# Wrappers and global options must also trigger the pre-staging layer while
# the corpus is still untracked, before layer 2 has anything to inspect.
for git_prefix in \
  'git -c user.name=Fixture' \
  'env git' \
  'command git' \
  'FIXTURE=value git' \
  'FIXTURE="two words" env command git -c user.name="Fixture User" -C .' \
  'git -C .' \
  'git --git-dir .git' \
  'git --work-tree .' \
  'git --git-dir=.git --work-tree=.'; do
  expect_hook "wrapped compound command blocks before staging" \
    "$H1" "$git_prefix add your-life/x.md && $git_prefix commit -m x" 2
  expect_hook "wrapped auto-stage commit with dirty corpus blocks" \
    "$H1" "$git_prefix commit -a -m x" 2
done

# -- quoted / wildcard pathspecs and the other write verbs --------------------
expect_hook "double-quoted your-life pathspec blocks" \
  "$H1" 'git add "your-life/x.md" && git commit -m x' 2
expect_hook "single-quoted wildcard pathspec blocks" \
  "$H1" "git add 'your-life/*' && git commit -m x" 2
expect_hook "globstar pathspec blocks" \
  "$H1" 'git add your-life/** && git commit -m x' 2
expect_hook "bare your-life dir pathspec blocks" \
  "$H1" 'git add your-life && git commit -m x' 2
expect_hook "stash with your-life pathspec blocks" \
  "$H1" 'git stash push -- your-life/x.md' 2
expect_hook "push with your-life pathspec blocks" \
  "$H1" 'git push origin your-life/x.md' 2

# -- auto-stage flags with a dirty synthetic corpus block ---------------------
expect_hook "commit -a with dirty your-life blocks" \
  "$H1" 'git commit -a -m x' 2
expect_hook "commit --all with dirty your-life blocks" \
  "$H1" 'git commit --all -m x' 2
expect_hook "commit -A with dirty your-life blocks" \
  "$H1" 'git commit -A -m x' 2
expect_hook "commit --include with dirty your-life blocks" \
  "$H1" 'git commit --include your-life/x.md -m x' 2

# -- the same flags with a CLEAN synthetic corpus must not falsely block ------
H2="$TMPROOT/h2"
build_hook_repo "$H2"   # no your-life/ at all => porcelain empty
expect_hook "commit -a with clean corpus passes" "$H2" 'git commit -a -m x' 0
expect_hook "commit --all with clean corpus passes" "$H2" 'git commit --all -m x' 0
expect_hook "commit -A with clean corpus passes" "$H2" 'git commit -A -m x' 0

# -- ordinary and read-only commands pass -------------------------------------
expect_hook "ordinary README add+commit passes" \
  "$H2" 'git add README.md && git commit -m x' 0
expect_hook "non-git command passes" "$H2" 'ls -la && echo done' 0
expect_hook "git read-only command passes" "$H2" 'git status && git diff your-life/' 0
expect_hook "echo mentioning git+corpus passes" \
  "$H2" 'echo "git add your-life/x.md"' 0

# -- unrelated JSON fields must not control command matching ------------------
run_hook "$H2" "$("$PYBIN" -c 'import json; print(json.dumps({
    "tool_input": {"command": "echo harmless"},
    "session_id": "git add your-life/x.md && git commit -m x",
    "note": "git push your-life secrets"}))')"
[ "$RC" -eq 0 ] && ok "unrelated JSON fields do not control matching" \
  || bad "unrelated JSON fields do not control matching — expected exit 0, got $RC"

# -- the staged-set guard remains the second line of defense ------------------
H3="$TMPROOT/h3"
build_hook_repo "$H3"
mkdir -p "$H3/your-life/.sensitive"
printf 'synthetic corpus\n' > "$H3/your-life/x.md"
printf 'synthetic secret AKIAIOSFODNN7EXAMPLE\n' > "$H3/keys.txt"
git -C "$H3" add your-life/x.md
expect_hook "staged synthetic corpus still blocks" "$H3" 'git commit -m x' 2
# Wrapped git invocations must still reach the baseline staged-set guard.
expect_hook "staged corpus blocks via git -c ... commit" \
  "$H3" 'git -c user.name=Fixture commit -m x' 2
expect_hook "staged corpus blocks via env git commit" \
  "$H3" 'env git commit -m x' 2
expect_hook "staged corpus blocks via command git commit" \
  "$H3" 'command git commit -m x' 2
expect_hook "staged corpus blocks via git -C . commit" \
  "$H3" 'git -C . commit -m x' 2
# A parser pass or unparsed verdict must not suppress the legacy coarse match.
expect_hook "unrecognized wrapper retains staged corpus protection" \
  "$H3" 'env -i git commit -m x' 2
expect_hook_raw "unparsed event retains staged corpus protection" \
  "$H3" 'git commit -m x' 2
git -C "$H3" reset -q
# Harmless equivalents: a safe staged README passes the same wrapped forms.
printf '# synthetic readme\n' > "$H3/README.md"
git -C "$H3" add README.md
expect_hook "staged README passes plain git commit" "$H3" 'git commit -m x' 0
expect_hook "staged README passes git -c ... commit" \
  "$H3" 'git -c user.name=Fixture commit -m x' 0
expect_hook "staged README passes env git commit" "$H3" 'env git commit -m x' 0
expect_hook "staged README passes command git commit" "$H3" 'command git commit -m x' 0
expect_hook "staged README passes git -C . commit" "$H3" 'git -C . commit -m x' 0
git -C "$H3" reset -q
git -C "$H3" add keys.txt
expect_hook "staged synthetic secret still blocks" "$H3" 'git commit -m x' 2

# -- deliberate private mode: ordinary corpus allowed, sensitive/secret not ---
H4="$TMPROOT/h4"
build_hook_repo "$H4"
mkdir -p "$H4/your-life/.sensitive"
printf 'synthetic corpus\n' > "$H4/your-life/x.md"
printf 'synthetic sensitive\n' > "$H4/your-life/.sensitive/s.md"
touch "$H4/.specself-allow-corpus"
expect_hook "private mode (file opt-in) allows ordinary corpus" \
  "$H4" 'git add your-life/x.md && git commit -m x' 0
expect_hook "private mode (env opt-in) allows ordinary corpus" \
  "$H2" 'git add your-life/x.md && git commit -m x' 0 SPECSELF_ALLOW_CORPUS=1
expect_hook "private mode still blocks .sensitive pathspec" \
  "$H4" 'git add your-life/.sensitive/s.md && git commit -m x' 2
git -C "$H4" add your-life/.sensitive/s.md
expect_hook "private mode still blocks staged .sensitive" "$H4" 'git commit -m x' 2
git -C "$H4" reset -q
printf 'synthetic secret AKIAIOSFODNN7EXAMPLE\n' > "$H4/keys.txt"
git -C "$H4" add keys.txt
expect_hook "private mode still blocks staged secret" "$H4" 'git commit -m x' 2

# -- malformed events stay understandable (no crash, no invented shape) -------
expect_hook_raw "non-JSON input does not crash the wrapper" "$H2" 'not json at all' 0
expect_hook_raw "event missing tool_input.command falls through safely" \
  "$H2" '{"tool_input": {}}' 0

# ===========================================================================
# Part 2: doctor Check 2 — pre-commit fallback must be INSTALLED in public mode
# ===========================================================================

D_PUB="$TMPROOT/d-pub/kit"
build_doctor_repo "$D_PUB" "$KIT_ROOT/scripts/doctor.py"

expect_check2 "public mode without installed fallback fails Check 2" "$D_PUB" FAIL
run_doctor "$D_PUB"
if grep -q "pre-commit install" "$TMPROOT/doctor.out"; then
  ok "public-mode failure carries the install hint"
else
  bad "public-mode failure carries the install hint"
fi
if [ "$RC" -eq 1 ]; then
  ok "doctor exit code is 1 when public-mode fallback is missing"
else
  bad "doctor exit code is 1 when public-mode fallback is missing — got $RC"
fi

# -- deliberate private mode stays PASS-with-note -----------------------------
D_PRIV_FILE="$TMPROOT/d-priv-file/kit"
build_doctor_repo "$D_PRIV_FILE" "$KIT_ROOT/scripts/doctor.py"
touch "$D_PRIV_FILE/.specself-allow-corpus"
expect_check2 "private mode (file opt-in) keeps Check 2 PASS" "$D_PRIV_FILE" PASS

D_PRIV_ENV="$TMPROOT/d-priv-env/kit"
build_doctor_repo "$D_PRIV_ENV" "$KIT_ROOT/scripts/doctor.py"
expect_check2 "private mode (env opt-in) keeps Check 2 PASS" \
  "$D_PRIV_ENV" PASS SPECSELF_ALLOW_CORPUS=1

# -- installed default fallback (.git/hooks/pre-commit) passes ----------------
D_INST="$TMPROOT/d-inst/kit"
build_doctor_repo "$D_INST" "$KIT_ROOT/scripts/doctor.py"
HOOKS_DIR="$(git -C "$D_INST" rev-parse --git-path hooks)"
printf '#!/bin/sh\n# shim installed by pre-commit (synthetic fixture)\n' \
  > "$D_INST/$HOOKS_DIR/pre-commit"
expect_check2 "installed default fallback passes Check 2" "$D_INST" PASS

# -- configured core.hooksPath: relative and absolute -------------------------
D_REL="$TMPROOT/d-rel/kit"
build_doctor_repo "$D_REL" "$KIT_ROOT/scripts/doctor.py"
git -C "$D_REL" config core.hooksPath custom-hooks
expect_check2 "relative hooksPath without its pre-commit file fails" "$D_REL" FAIL
mkdir -p "$D_REL/custom-hooks"
printf '#!/bin/sh\n# shim installed by pre-commit (synthetic fixture)\n' \
  > "$D_REL/custom-hooks/pre-commit"
expect_check2 "relative hooksPath with its pre-commit file passes" "$D_REL" PASS

D_ABS="$TMPROOT/d-abs/kit"
build_doctor_repo "$D_ABS" "$KIT_ROOT/scripts/doctor.py"
ABS_HOOKS="$TMPROOT/d-abs-hooks"
git -C "$D_ABS" config core.hooksPath "$ABS_HOOKS"
expect_check2 "absolute hooksPath without its pre-commit file fails" "$D_ABS" FAIL
mkdir -p "$ABS_HOOKS"
printf '#!/bin/sh\n# shim installed by pre-commit (synthetic fixture)\n' \
  > "$ABS_HOOKS/pre-commit"
expect_check2 "absolute hooksPath with its pre-commit file passes" "$D_ABS" PASS

# Git expands ~/ in path-valued configuration; doctor must use the same path.
TILDE_HOOKS="$("$PYBIN" -c 'import os, sys; from pathlib import Path; print("~/" + os.path.relpath(sys.argv[1], Path.home()).replace(os.sep, "/"))' "$ABS_HOOKS")"
git -C "$D_ABS" config core.hooksPath "$TILDE_HOOKS"
expect_check2 "tilde-expanded hooksPath with its pre-commit file passes" "$D_ABS" PASS

# -- linked worktree: .git is a FILE; the hook must be found via git ----------
D_WT_BASE="$TMPROOT/d-wt/base"
build_doctor_repo "$D_WT_BASE" "$KIT_ROOT/scripts/doctor.py"
WT_HOOKS="$(git -C "$D_WT_BASE" rev-parse --git-path hooks)"
printf '#!/bin/sh\n# shim installed by pre-commit (synthetic fixture)\n' \
  > "$D_WT_BASE/$WT_HOOKS/pre-commit"
git -C "$D_WT_BASE" worktree add -q "$TMPROOT/d-wt/wt" -b fixture-wt 2>/dev/null
# Populate the linked worktree with the same synthetic kit structure.
cp -r "$D_WT_BASE/.claude" "$TMPROOT/d-wt/wt/"
cp -r "$D_WT_BASE/scripts" "$TMPROOT/d-wt/wt/"
cp "$D_WT_BASE/.pre-commit-config.yaml" "$D_WT_BASE/.gitignore" "$TMPROOT/d-wt/wt/"
mkdir -p "$TMPROOT/d-wt/wt/your-life/reviews" "$TMPROOT/d-wt/wt/your-life/journal"
printf '# synthetic corpus structure (fixture only)\n' > "$TMPROOT/d-wt/wt/your-life/README.md"
if [ -f "$TMPROOT/d-wt/wt/.git" ]; then
  ok "linked worktree fixture has a .git file"
else
  bad "linked worktree fixture has a .git file"
fi
expect_check2 "linked worktree finds the hook through the .git file" \
  "$TMPROOT/d-wt/wt" PASS

# ===========================================================================
# Part 3: checks other than 2 retain their expected empty-kit results
# ===========================================================================

# A HEAD comparison becomes a self-comparison once this patch is committed.
# Fixed expectations keep this regression check meaningful in every kit fork.
run_doctor "$D_INST"
cat > "$TMPROOT/doctor-unchanged.expected" <<'EXPECTED'
PASS  Check 1 privacy posture: public mode; your-life/** corpus and .sensitive/ are gitignored and the pre-commit guard is reachable.
PASS  Check 3 corpus health: scripts/validate.py passes over your-life/. OK: 0 file(s) validated in your-life, 0 error(s), 0 warning(s)
PASS  Check 4 cadence state: no cadence artifacts yet; the loop begins once you start writing.
Next: run /foundation (sitting 1) to seed your stack, or /adopt if you arrive with existing notes.
EXPECTED
grep -E '^(PASS|FAIL)  Check (1|3|4) |^Next:' "$TMPROOT/doctor.out" \
  | tr -d '\r' > "$TMPROOT/doctor-unchanged.actual"
if diff -u "$TMPROOT/doctor-unchanged.expected" "$TMPROOT/doctor-unchanged.actual" \
    > "$TMPROOT/eq.diff" 2>&1; then
  ok "doctor checks other than 2 retain expected empty-kit results"
else
  bad "doctor checks other than 2 retain expected empty-kit results"
  sed 's/^/    /' "$TMPROOT/eq.diff"
fi

# ===========================================================================
# Part 4: the workflow's leak tripwire + schema check over synthetic empty
# structure (never a real corpus)
# ===========================================================================

LEAK="$(git -C "$D_PUB" ls-files your-life | grep -vE '(^|/)(README\.md|\.gitkeep)$' || true)"
if [ -z "$LEAK" ]; then
  ok "leak tripwire is clean over synthetic empty structure"
else
  bad "leak tripwire is clean over synthetic empty structure — found: $LEAK"
fi

if (cd "$D_PUB" && "$PYBIN" scripts/validate.py --corpus your-life) \
    >"$TMPROOT/validate.out" 2>&1; then
  ok "schema validation passes over synthetic empty structure"
else
  bad "schema validation passes over synthetic empty structure"
  sed 's/^/    /' "$TMPROOT/validate.out"
fi

# ---------------------------------------------------------------------------

echo
if [ "$FAILURES" -gt 0 ]; then
  echo "RESULT: $FAILURES expectation(s) FAILED"
  exit 1
fi
echo "RESULT: all expectations hold"
exit 0
