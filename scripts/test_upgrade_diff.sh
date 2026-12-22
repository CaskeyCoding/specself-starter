#!/usr/bin/env bash
# Exercise the real upgrade script in synthetic, disposable git repos.
# No real your-life/ corpus is read. Only the validated mktemp root is removed.
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
TMPBASE="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
TMPROOT="$(mktemp -d "$TMPBASE/ssrev32-upgrade.XXXXXX")"
TMPROOT="$(cd "$TMPROOT" && pwd -P)"
case "$TMPROOT" in
  "$TMPBASE"/ssrev32-upgrade.*) ;;
  *) echo "FATAL: unexpected temp root: $TMPROOT" >&2; exit 1 ;;
esac
cleanup() {
  # Check the canonical parent and name before removing this exact fixture root.
  if [ "$(dirname "$TMPROOT")" = "$TMPBASE" ]; then
    case "$(basename "$TMPROOT")" in
      ssrev32-upgrade.*) rm -rf -- "$TMPROOT" ;;
      *) echo "WARN: refusing cleanup of unexpected path: $TMPROOT" >&2 ;;
    esac
  fi
}
trap cleanup EXIT

# Ignore the caller's repository environment, global settings, hooks, and signing.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_CONFIG GIT_CONFIG_COUNT
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
export GIT_AUTHOR_NAME=Fixture GIT_COMMITTER_NAME=Fixture
export GIT_AUTHOR_EMAIL=fixture@example.invalid GIT_COMMITTER_EMAIL=fixture@example.invalid
mkdir "$TMPROOT/no-hooks"
fixture_git() {
  git -c core.hooksPath="$TMPROOT/no-hooks" -c commit.gpgSign=false \
    -c core.autocrlf=false "$@"
}
fail() { printf 'FAIL %s\n' "$1" >&2; exit 1; }
ok() { printf 'ok   %s\n' "$1"; }

UPSTREAM_REPO="$TMPROOT/upstream"
FORK_REPO="$TMPROOT/fork"
mkdir "$UPSTREAM_REPO"
fixture_git -C "$UPSTREAM_REPO" init -q --initial-branch=main \
  --template="$TMPROOT/no-hooks"
for dir in templates steering personas .claude scripts schemas .github examples; do
  mkdir -p "$UPSTREAM_REPO/$dir"
  printf 'synthetic fixture\n' > "$UPSTREAM_REPO/$dir/.gitkeep"
done
for doc in AGENTS.md CLAUDE.md GETTING-STARTED.md README.md CHANGELOG.md UPGRADING.md EXTRACTION.md; do
  printf '# Synthetic fixture\n' > "$UPSTREAM_REPO/$doc"
done
mkdir -p "$UPSTREAM_REPO/.claude/skills/upgrade" "$UPSTREAM_REPO/your-life/principles"
cp "$KIT_ROOT/.claude/skills/upgrade/upgrade-diff.sh" \
  "$UPSTREAM_REPO/.claude/skills/upgrade/upgrade-diff.sh"
cp "$KIT_ROOT/scripts/upgrade_diff.py" \
  "$UPSTREAM_REPO/scripts/upgrade_diff.py"
printf '# Principle\n\n## Tensions\n' > "$UPSTREAM_REPO/templates/principle.md"
printf '# synthetic validator fixture\n' > "$UPSTREAM_REPO/scripts/validate.py"
printf 'repos: []\n' > "$UPSTREAM_REPO/.pre-commit-config.yaml"
printf '# synthetic ignore configuration\n' > "$UPSTREAM_REPO/.gitignore"
printf '# Synthetic honesty: initial\n' > "$UPSTREAM_REPO/your-life/principles/honesty.md"
fixture_git -C "$UPSTREAM_REPO" add -- templates steering personas .claude scripts \
  schemas .github examples .gitignore .pre-commit-config.yaml AGENTS.md CLAUDE.md \
  GETTING-STARTED.md README.md CHANGELOG.md UPGRADING.md EXTRACTION.md \
  your-life/principles/honesty.md
fixture_git -C "$UPSTREAM_REPO" commit -qm 'Synthetic starter kit'
fixture_git clone -q --template="$TMPROOT/no-hooks" "$UPSTREAM_REPO" "$FORK_REPO"
fixture_git -C "$FORK_REPO" branch fixture-base
fixture_git -C "$FORK_REPO" remote add upstream "$UPSTREAM_REPO"
fixture_git -C "$FORK_REPO" fetch -q upstream

run_upgrade() {
  if (cd "$FORK_REPO" && bash .claude/skills/upgrade/upgrade-diff.sh "$@") \
      > "$TMPROOT/upgrade.out" 2>&1; then
    RC=0
  else
    RC=$?
  fi
}
expect_exit() {
  if [ "$RC" -ne "$1" ]; then
    cat "$TMPROOT/upgrade.out" >&2
    fail "$2: expected exit $1, got $RC"
  fi
  ok "$2"
}
expect_path() {
  grep -Fxq "  $1" "$TMPROOT/upgrade.out" || fail "missing upstream path: $1"
  ok "reports upstream $1"
}
expect_no_corpus_paths() {
  # Boilerplate may mention your-life/ itself, but no corpus file may appear.
  if grep -Eq 'your-life/[^[:space:])]' "$TMPROOT/upgrade.out"; then
    cat "$TMPROOT/upgrade.out" >&2
    fail 'reported a your-life file path'
  fi
  ok 'does not report any your-life file path'
}

run_upgrade
expect_exit 0 'unchanged default upstream succeeds'
grep -Fq 'Up to date:' "$TMPROOT/upgrade.out" || fail 'unchanged upstream reported changes'
ok 'unchanged upstream reports nothing to do'

# Fork-only template edit plus different edits to the same synthetic corpus file.
printf '# Principle\n' > "$FORK_REPO/templates/principle.md"
printf '# Synthetic honesty: fork\n' > "$FORK_REPO/your-life/principles/honesty.md"
fixture_git -C "$FORK_REPO" add -- templates/principle.md your-life/principles/honesty.md
fixture_git -C "$FORK_REPO" commit -qm 'Synthetic fork edits'
printf '# upstream validator improvement\n' >> "$UPSTREAM_REPO/scripts/validate.py"
printf '# upstream privacy improvement\n' >> "$UPSTREAM_REPO/.pre-commit-config.yaml"
printf '# Synthetic honesty: upstream\n' > "$UPSTREAM_REPO/your-life/principles/honesty.md"
fixture_git -C "$UPSTREAM_REPO" add -- scripts/validate.py .pre-commit-config.yaml \
  your-life/principles/honesty.md
fixture_git -C "$UPSTREAM_REPO" commit -qm 'Synthetic upstream executable contract edits'
fixture_git -C "$FORK_REPO" fetch -q upstream

run_upgrade
expect_exit 0 'diverged default upstream succeeds'
expect_path scripts/validate.py
expect_path .pre-commit-config.yaml
if grep -Fq 'templates/principle.md' "$TMPROOT/upgrade.out"; then
  fail 'fork-only template edit was reported as an upstream change'
fi
ok 'fork-only template edit is absent from the file list and stat'
expect_no_corpus_paths
cp "$TMPROOT/upgrade.out" "$TMPROOT/worked-example.out"
printf '\n--- BEGIN WORKED EXAMPLE ---\n'
cat "$TMPROOT/worked-example.out"
printf '%s\n\n' '--- END WORKED EXAMPLE ---'

run_upgrade upstream/main
expect_exit 0 'explicit upstream ref succeeds'
cmp -s "$TMPROOT/worked-example.out" "$TMPROOT/upgrade.out" \
  || fail 'default and explicit upstream outputs differ'
ok 'default and explicit upstream outputs match'
run_upgrade fixture-base
expect_exit 0 'explicit shared ancestor ref succeeds'
grep -Fq 'Up to date:' "$TMPROOT/upgrade.out" \
  || fail 'explicit shared ancestor ref was ignored'
ok 'explicit ref overrides upstream/main'

# Verify the rest of the executable-contract allowlist after the worked example.
mkdir -p "$UPSTREAM_REPO/.github/workflows"
printf 'name: synthetic fixture\n' > "$UPSTREAM_REPO/.github/workflows/validate.yml"
printf 'type: object\n' > "$UPSTREAM_REPO/schemas/fixture.schema.yaml"
printf 'synthetic-cache/\n' >> "$UPSTREAM_REPO/.gitignore"
fixture_git -C "$UPSTREAM_REPO" add -- .github/workflows/validate.yml \
  schemas/fixture.schema.yaml .gitignore
fixture_git -C "$UPSTREAM_REPO" commit -qm 'Synthetic upstream schema and CI edits'
fixture_git -C "$FORK_REPO" fetch -q upstream
run_upgrade
expect_exit 0 'remaining executable contract changes succeed'
expect_path .github/workflows/validate.yml
expect_path schemas/fixture.schema.yaml
expect_path .gitignore
expect_no_corpus_paths

# An independent root commit is a valid ref with no common history.
UNRELATED_REPO="$TMPROOT/unrelated"
mkdir "$UNRELATED_REPO"
fixture_git -C "$UNRELATED_REPO" init -q --initial-branch=main \
  --template="$TMPROOT/no-hooks"
fixture_git -C "$UNRELATED_REPO" commit -qm 'Synthetic unrelated history' --allow-empty
fixture_git -C "$FORK_REPO" fetch -q "$UNRELATED_REPO" main:fixture-unrelated
run_upgrade fixture-unrelated
expect_exit 2 'unrelated histories fail closed'
grep -Fq 'merge base' "$TMPROOT/upgrade.out" || fail 'missing merge-base error'
grep -Fq 'common ancestor' "$TMPROOT/upgrade.out" || fail 'missing shared-history recovery hint'
ok 'unrelated-history error explains how to recover'
run_upgrade fixture-missing-ref
expect_exit 1 'missing upstream ref retains exit 1'
grep -Fq "Can't find 'fixture-missing-ref'" "$TMPROOT/upgrade.out" \
  || fail 'missing useful invalid-ref error'
ok 'invalid-ref error identifies the missing ref'

printf '\nRESULT: all upgrade-diff expectations hold\n'
