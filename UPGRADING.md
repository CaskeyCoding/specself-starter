# Upgrading your fork

You forked SpecSelf Starter, then made it yours: you tuned templates and steering
to taste, and you filled `your-life/` with your corpus. Later, upstream ships
improvements: a sharper template, a new skill, a validator or privacy fix. This is how
you pull those **structure** improvements **without losing your edits and without
ever touching your corpus**.

## The one guarantee

**`your-life/` is never upgraded.** It is yours: not compared, not proposed, not
written, ever. The upgrade only ever touches the kit's *structure*: `templates/`,
`steering/`, `personas/`, `.claude/`, `examples/`, `scripts/`, `schemas/`, `.github/`,
`.gitignore`, `.pre-commit-config.yaml`, and the top-level docs. This includes the
validator, schema contract, CI, and privacy configuration. Your principles,
journal, goals, and reviews are out of scope by construction (the
[`upgrade_diff.py` script](scripts/upgrade_diff.py) hard-excludes
`your-life/` — `.claude/skills/upgrade/upgrade-diff.sh` remains as a thin POSIX
wrapper). Git's default ignore rules and the active commit guard are
separate protections. See [the privacy guide](steering/privacy.md) for the
structure exceptions, hook setup, and private opt-in.

## One-time setup

Point your fork at the starter as a remote named `upstream`:

```bash
git remote add upstream <the-starter-repo-url>
git fetch upstream
```

## Run the upgrade

In Claude Code, invoke the **`/upgrade`** skill: it reads `CHANGELOG.md` for the
*why*, runs the diff, and proposes each change for you to accept or skip (it applies
nothing on its own). Or run the cross-platform Python diff yourself (works natively
on Windows, macOS, and Linux with no Git Bash required):

```bash
git fetch upstream
python scripts/upgrade_diff.py upstream/main
```

On POSIX shells, `bash .claude/skills/upgrade/upgrade-diff.sh upstream/main`
delegates to the same Python script.

It is a **dry run**: it writes nothing. It compares the common ancestor of `HEAD`
and `upstream/main` (their Git merge base) with upstream, so edits made only in your
fork are not reported as upstream changes. Both the file list and summary use that
same base. If the histories have no common ancestor, it stops with an error (exit
2); fetch the shared history or choose the correct upstream ref before retrying.

It then prints the commands to apply each file *you* choose. Read
[`CHANGELOG.md`](CHANGELOG.md) alongside it so each change has a reason.

## Worked dry-run (a fixture fork)

The regression fixtures in `scripts/test_upgrade_diff.py` (cross-platform) and
`scripts/test_upgrade_diff.sh` (POSIX wrapper) create a fork that drops
the `Tensions` section from `templates/principle.md`. Upstream adds a comment line
to each of `scripts/validate.py` and `.pre-commit-config.yaml`. Both sides also
change the same synthetic `your-life/principles/honesty.md` file. The script prints
this actual dry-run output from that fixture:

```text
$ python scripts/upgrade_diff.py upstream/main
SpecSelf upgrade: upstream structure changes since merge base with upstream/main
(your-life/ corpus is never compared or touched)

 .pre-commit-config.yaml | 1 +
 scripts/validate.py     | 1 +
 2 files changed, 2 insertions(+)

Upstream changed these structure files (your edits win where you diverged):
  .pre-commit-config.yaml
  scripts/validate.py

DRY RUN: nothing was written. Apply selectively, one file at a time:
  git checkout upstream/main -- <path>     # take upstream's version of one file
  git difftool upstream/main -- <path>     # or merge by hand, keeping your edits

Then bump your local note of the version you're on (see CHANGELOG.md).
```

The fork-only `templates/principle.md` edit is absent from both the summary and
file list. The upstream validator and privacy-config changes appear. The synthetic
`your-life/principles/honesty.md` corpus is absent even though both sides changed
it: the path allowlist excludes it from the comparison.

## Deciding per file

- **A skill/persona/steering doc you never touched** → `git checkout upstream/main --
  <path>`: just take upstream's version.
- **A file changed upstream that you also edited to taste** →
  `git difftool upstream/main -- <path>` and merge by hand. **Your edits win**; fold
  in the upstream improvement you actually want.
- **A structure file removed or renamed away upstream** → the script lists it in a
  separate `Upstream removed or renamed away these structure files` section. If you
  locally modified a retired path since the merge base, the script emits a
  `WARNING (local edits on retired paths)` so you can review and migrate your edits
  first. Once reviewed (or if untouched), remove the stale path with
  `git rm -- <path>` (for example, when upstream moved `personas/_template.md` to
  `templates/persona-template.md`, removing the old file keeps
  `scripts/check_personas.py` clean). **Never** run `git rm` on anything under
  `your-life/`.
- **`.gitignore` on a private-mode fork (`.specself-allow-corpus` present)** →
  taking upstream's `.gitignore` resets ignore rules back to public mode (hiding
  untracked `your-life/` files from `git status`, without deleting them). The diff
  script emits a warning when this applies; immediately re-run
  `python scripts/set_privacy_mode.py --private` after applying `.gitignore`.
- **A change you don't want** → skip it. Divergence is allowed; the kit is a starting
  point, not a dependency.

After applying, note which `CHANGELOG.md` version you're now on (a line in your own
notes, or your fork's own changelog) so the next upgrade starts from the right place.

## What this deliberately is NOT

Not an auto-merge and not a package manager. There is no lockfile and no forced
update; a life OS you can't diverge from would defeat the point. The kit gives you a
**safe, corpus-free, dry-run-first** way to cherry-pick upstream improvements, and
leaves every decision with you. See `steering/privacy.md` and `AGENTS.md` § the one
rule.
