# Changelog

All notable changes to the **SpecSelf Starter** kit's *structure* — `templates/`,
`steering/`, `personas/`, `.claude/`, and the top-level docs. This is the file a
fork reads to upgrade (see [`UPGRADING.md`](UPGRADING.md)). It tracks the **kit**,
never anyone's `your-life/` corpus.

The format follows [Keep a Changelog](https://keepachangelog.com/); versions are
[SemVer](https://semver.org/) for the structure contract:

- **major** — a breaking change to the artifact contract or directory layout a fork
  must hand-migrate (e.g. a template frontmatter field renamed or removed).
- **minor** — additive, backward-compatible: a new skill, persona, template, or
  steering doc; an existing one improved without breaking the contract.
- **patch** updates wording or fixes behavior within the existing artifact
  contract. Stricter validation of existing requirements can surface errors
  in artifacts that previously passed.

A fork upgrades by pulling **structure** changes here that it wants; its corpus is
never affected.

## [Unreleased]

### Weekly review walkthrough

- Added `FIRST-WEEKLY-REVIEW.md`: a fictional source-cited review, a
  Codex/Claude Code prompt, keep/discard and stop/resume choices, recovery
  steps, and a disposable-copy observation exercise.
- Fixed the v0.4.1 comparison link and Unreleased baseline without
  moving published tags.

### Added

- `scripts/mcp-config.py`: zero-dependency Python 3.11+ generator for
  [`specself-local`](https://github.com/CaskeyCoding/specself-local) v1 policy
  manifests and ready-to-use MCP client configs (Claude Code, Claude Desktop,
  Codex, generic MCP JSON) targeting `your-life/` via `--policy-file` or
  explicit `--allow` flags.
- `scripts/guard_corpus_commit.py`, `scripts/set_privacy_mode.py`, and
  `scripts/overdue.py`: cross-platform stdlib-only Python ports of the privacy
  guard, privacy-mode switcher, and overdue nudge so hooks work natively on
  Windows, macOS, and Linux without Git Bash.
- `scripts/test_privacy_hooks.py` and `scripts/test_mcp_config.py`: automated
  unit test suites wired into `.github/workflows/validate.yml`.

### Changed

- `README.md` and `GETTING-STARTED.md`: cross-linked `specself-local` read-only
  MCP integration with copy-paste `your-life/` examples and documented the
  separation between `specself-starter` (markdown kit + `scripts/`) and
  `specself-local` (`specself` CLI).
- `.claude/settings.json`, `.pre-commit-config.yaml`, `scripts/doctor.py`,
  `steering/privacy.md`, and `.claude/README.md`: wired the cross-platform
  Python hooks directly while keeping thin backwards-compatible `.sh` wrappers.
- `.gitignore`: ignore generated `specself-policy.json` by default.

## [0.4.1]

### Added

- `scripts/check_personas.py`: stdlib-only contract check that every
  `personas/*.md` carries the required machine-contract keys (`spine`, `tiers`,
  `cooldown_days`, `voice_prompt`) with a non-negative integer `cooldown_days`.
- `.github/workflows/validate.yml` now runs `check_personas.py` and validates
  the shipped `examples/sam-rivers` corpus before the `your-life/` step, so a
  fresh fork's CI validates what the kit ships, not just the user's own corpus.

### Changed

- Coach is eligible for quarterly and annual reviews and covers integrity.
  Skeptic and Journalist are eligible for annual reviews.
- The upgrade diff uses the merge base and includes scripts, schemas, CI,
  and privacy configuration. It excludes the fork's corpus.
- `personas/_template.md` moved to `templates/persona-template.md` and
  `.claude/agents/_template.md` to `templates/agent-template.md`: the two
  authoring templates no longer sit in live directories, where the persona
  template taught placeholder frontmatter and the agent template registered as
  a broken Claude Code subagent in every fork. References in
  `personas/README.md` and `.claude/README.md` updated.

### Fixed

- The corpus validator checks published enum values, dates, and required
  sections. Fork CI exercises those rules with synthetic fixtures.
- The corpus guard adds best-effort detection of compound Git commands that
  stage or commit corpus files. In public mode, the doctor reports a missing
  pre-commit hook as a failed check.
- `personas/{biographer,future-self,stoic}.md` gained `cooldown_days: 90`,
  `personas/{forensic-auditor,therapist}.md` gained `cooldown_days: 30`, and
  `personas/intake.md` gained `cooldown_days: 0` — the six personas were
  missing the required key entirely; values derive from the tier cadence in
  `steering/cadence.md`.
- `personas/therapist.md`: the pairing-rules prose now names Forensic-Auditor
  as the never-pair, matching its `exclusive_with` frontmatter (the prose
  previously claimed Skeptic and Coach).
- `personas/skeptic.md`: the "Deploy at" prose now includes annual, matching
  its `tiers` frontmatter.

## [0.4.0] — 2026-07-17

The v3 wave: proof and fork-confidence.

### Added

- `scripts/doctor.py`: one command for proof the privacy posture holds (corpus
  gitignored, guard hooks wired) plus the single next step to take.
- `.github/workflows/validate.yml`: CI a fork inherits — runs the schema
  validator and a corpus-leak tripwire on every push.
- Demo proof assets under `.github/assets/` (the real coherence report and a
  scripted foundation sitting over the Sam Rivers corpus), embedded in the
  README, plus a social preview card.
- The companion site gained an `/example` browser of the worked corpus, so a
  visitor can click through the system before cloning anything.

### Fixed

- `templates/daily-prompts.yaml`, `.claude/skills/daily/SKILL.md`: the daily
  tier's date-window rule now keys off the user's local calendar date instead
  of the UTC epoch day. The UTC anchoring inherited an app bug where an entry
  written near midnight local time could file under tomorrow's date; entries
  near midnight now file under the user's own date. Matches the app-side fix
  landed the same day, so kit and app users in the same timezone still see
  the same prompts on the same day.

## [0.3.0] — 2026-07-17

The v2 wave: a foundation you actually finish, and a record that persists.

### Added

- The foundation session is staged into four short sittings across week one,
  each ending with real drafts, with resume state in
  `your-life/reflections/foundation-progress.md`; the one-sitting path stays
  available. `GETTING-STARTED.md` walks the same staging.
- `/adopt` skill: for a human arriving with years of notes, reads a named
  source directory read-only and drafts bounded, source-cited candidates from
  it — never copying notes wholesale.
- Coherence reports persist per tier to `your-life/reviews/coherence/`
  (`scripts/coherence.py --write ... --tier ...`) and gained a **Trend**
  section; the weekly-through-annual skills read streaks back into the wrap so
  a finding on a streak outranks a fresh one.
- README: the coherence test drive (`python scripts/coherence.py
  examples/sam-rivers`) moved above the fold, the first-session ask is staged,
  the hosted-companion section documents the app's `EXPORT-REPORT.md` manifest
  of what to backfill before `scripts/validate.py` passes, and the license
  section is a plain MIT paragraph.

## [0.2.1] — 2026-07-15

### Added

- `scripts/coherence.py`: stdlib-only runnable coherence report implementing the
  mechanical checks from `steering/coherence.md` (orphan, starvation, capacity,
  staleness, revealed/aspirational drift) over a `your-life/` or `examples/`
  corpus, with a `--today` flag for reproducible runs. The contradiction check
  is deliberately deferred to persona review; it has no mechanical rule, and the
  script says so rather than inventing one. `steering/coherence.md` gained a
  one-line pointer to the script.

## [0.2.0] — 2026-07-15

The response to the 2026-07-15 external deep review (ADR-008 in the parent
specs repo), plus the app/kit seam alignment (ADR-009). While the kit is
pre-1.0, a breaking structure change bumps the minor version; the breaking
items are flagged below.

### Added

- `templates/README.md`: the schema doc. The file basename is the id; `serves:`
  references are `type:slug`; per-type status enums; life-ADR numbering.
- `templates/aspirational.md`: the scaffold for the `your-life/aspirational.md`
  singleton (principle-shaped entries, promotion bar, graduation log).
- `schemas/` (`enums.yaml`, `principle.schema.yaml`, `persona.schema.yaml`):
  machine-readable single source for enums and artifact/persona contracts.
- `scripts/validate.py`: stdlib-only corpus validator (required fields, enum
  membership, `serves:` resolution, revealed-principle evidence, goal success
  criteria, `ended_on` on terminal states). Opt-in pre-commit hook included,
  commented out.
- `scripts/overdue.sh` + `scripts/overdue.ps1`: the SessionStart nudge now
  computes per-tier overdue from review filenames and stays silent when
  everything is current.
- `scripts/set-privacy-mode.sh`: mechanical public/private switching for the
  `.gitignore` corpus block and the `.specself-allow-corpus` marker;
  `your-life/.sensitive/` stays blocked in both modes (the commit guard now
  refuses it unconditionally).
- `LICENSE` (MIT) ships with the kit instead of being authored at extraction.
- READMEs for `your-life/signals/`, `decisions/`, `reflections/` (+ `domains/`,
  `evidence/`), documenting the ADR numbering convention and the signals
  read-only rule.
- Example corpus extended to every artifact type: aspirational singleton, a
  habit, two journal entries, a monthly review, a life-ADR; it doubles as the
  validator fixture.
- Journal entries gained an optional `## Captures` section: `/capture` appends
  timestamped jots there; `/daily` fills the day-close sections once.

### Changed

- **Breaking (major):** template frontmatter normalized to the schema doc. The
  `id:` field is dropped everywhere (the filename is the id), `title:` is a
  free-text display title, and goal's `met_on:` is replaced by the uniform
  `ended_on:`. A fork migrates by renaming `met_on:` and deleting `id:` lines.
- Status enums standardized per type; `project` gains `contested`/`retired`,
  `area` and `vision` gain `contested`.
- The nine `.claude/agents/` subagents are slimmed to the template shape: the
  persona file is the single source of truth, and every agent reads all of
  `steering/` (no more per-agent drift).
- The Stoic leads a quarterly goal audit (cut-two test, borrowed ambition);
  Biographer and Forensic-Auditor are finished lenses, sketch footers dropped.
- The annual blank-slate-first protocol is stated in the agent-neutral layer
  (`steering/cadence.md`, `personas/future-self.md`), not only in a subagent.
- `/coherence-check` documents that its standalone report is ephemeral by
  design; the persisted trail is the weekly+ review's coherence section.
- `/daily` asks three rotating prompts from a shared pool aligned with the
  hosted app (ADR-009 seam).

## [0.1.0] — 2026-06-30

The first tagged structure baseline — the kit as it stands after the launch epic
(SS-0 … SS-15). Everything below is the structure a fork inherits and can later
upgrade.

### Added

- The agent-neutral contract (`AGENTS.md`) and the horizons method in `steering/`
  (philosophy, methodology, cadence, coherence, privacy, tone).
- One `templates/` file per artifact (principle, evidence, goal, vision, area,
  project, habit, decision, journal-entry, and the four review tiers).
- The `personas/` lenses and their `.claude/agents/` subagents.
- The cadence sessions as `.claude/skills/` (`foundation`, `daily`, `weekly`,
  `monthly`, `quarterly`, `annual`) plus the `capture` / `coherence-check` helpers.
- The deterministic privacy guard (`.claude/hooks/guard-corpus-commit.sh`) wired as
  a Claude Code `PreToolUse` hook and a `pre-commit` fallback (SS-9).
- A clearly-fictional worked corpus under `examples/` so a forker sees the system
  alive before their first session (SS-14).
- **This upgrade path: `CHANGELOG.md`, `UPGRADING.md`, and the `upgrade` skill** that
  diffs a fork's structure against upstream and proposes updates, never touching
  `your-life/` corpus (SS-15).

[Unreleased]: https://github.com/CaskeyCoding/specself-starter/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/CaskeyCoding/specself-starter/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/CaskeyCoding/specself-starter/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/CaskeyCoding/specself-starter/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/CaskeyCoding/specself-starter/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/CaskeyCoding/specself-starter/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/CaskeyCoding/specself-starter/releases/tag/v0.1.0
