# .claude/ — Claude Code Accelerators

Optional conveniences for [Claude Code](https://claude.com/claude-code). None of
this is required — the kit works with any agent via [`../AGENTS.md`](../AGENTS.md).
These just make the loop faster in Claude Code.

```
.claude/
├── agents/         Persona subagents — invoke a lens with @coach, @skeptic, …
├── skills/         Cadence sessions — /foundation /daily /weekly /monthly /quarterly /annual
├── commands/       Any-time helpers — /capture /coherence-check
├── hooks/          Privacy guard (corpus-leak + secrets) for git commit/push
└── settings.json   SessionStart nudge + PreToolUse privacy guard
```

## Personas as subagents

Each file in `agents/` is a thin subagent that loads the matching
[`../personas/`](../personas/) file plus `../steering/` and runs a session through
that lens. All nine lenses ship as subagents (coach, skeptic, journalist,
future-self, intake, therapist, stoic, biographer, forensic-auditor) — the mapping
is 1:1 with `personas/`. To add your own, copy `../templates/agent-template.md` and point it
at a new `personas/` file; keep the body thin so the persona file stays the single
source of truth.

## Skills and commands

The cadence sessions are skills in `skills/` (`/foundation`, `/daily`, `/weekly`,
`/monthly`, `/quarterly`, `/annual`); `commands/` holds the two any-time helpers
(`/capture`, `/coherence-check`). Each loads the right steering + persona +
template and runs the session. See `CLAUDE.md` for the table.

## The hooks

`settings.json` runs two stdlib-only Python 3.11+ hooks:

- `SessionStart` (`../scripts/overdue.py`) computes per-tier overdue status from
  `your-life/reviews/` filenames and prints one line per overdue tier — silent
  when everything is current, and it only prints, never writes a review.
- `PreToolUse` (`../scripts/guard_corpus_commit.py --hook`) blocks any
  `git commit`/`git push` of `your-life/` corpus or secrets. The same guard also
  runs without Claude via the `pre-commit` fallback; see `GETTING-STARTED.md`.

Thin `.sh` wrappers remain in `.claude/hooks/` and `scripts/` for backwards
compatibility. Edit or remove either hook block freely.

### Windows

Both hooks in `settings.json`, the `pre-commit` privacy guard, and
`../scripts/set_privacy_mode.py` run natively on Windows with Python 3.11+ and
need neither Git Bash nor WSL. `../bundle-context.ps1` and
`../scripts/overdue.ps1` remain available for native PowerShell users.
