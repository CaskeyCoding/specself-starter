# SpecSelf Starter

[![Validate](https://github.com/CaskeyCoding/specself-starter/actions/workflows/validate.yml/badge.svg)](https://github.com/CaskeyCoding/specself-starter/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/CaskeyCoding/specself-starter)](https://github.com/CaskeyCoding/specself-starter/releases)
[![License: MIT](https://img.shields.io/github/license/CaskeyCoding/specself-starter)](LICENSE)
[![specself-local on PyPI](https://img.shields.io/pypi/v/specself-local?label=specself-local)](https://pypi.org/project/specself-local/)
[![MCP Registry](https://img.shields.io/badge/MCP_Registry-ai.specself%2Fspecself--local-blue)](https://registry.modelcontextprotocol.io/v0.1/servers/ai.specself%2Fspecself-local/versions/latest)
[![Listed in ToolIndex](https://toolindex.org/badges/specself-local.svg)](https://toolindex.org/tools/specself-local/)

[![SpecSelf Local MCP server](https://mcprush.com/badge/specself-local-mcp/card.svg)](https://toolindex.org/tools/specself-local)

**A life operating system your AI agent runs *with* you.**

SpecSelf Starter is a clone-and-go template for organizing your whole life
(principles, vision, goals, areas, projects, habits) as plain markdown that an
AI agent (Claude Code or any agent that reads files) can reason over with you.

It applies the rigor of spec-driven development to living: every part of your
life becomes a diffable, dated, falsifiable artifact. The agent surfaces,
connects, and challenges. **You decide and author.** The kit stores your content
as files in `your-life/` and sends nothing to SpecSelf. A hosted agent can send
session inputs and file context to its provider.

> "Specs for the self." The discipline you'd apply to a system, applied to a life.

"Spec" here means exactly what it means in software: a dated, versioned
statement of intent that reality gets checked against. Your principles and
goals are written as specs; the reviews are the tests.

**Start and read more:** [Quick-start guide (`specself.ai/start`)](https://specself.ai/start/) | [Browse the worked corpus (`specself.ai/example`)](https://specself.ai/example) | [Landing page (`specself.ai`)](https://specself.ai) | [SpecSelf Starter case study](https://caskeycoding.com/case-studies/specself-starter) | [Spec-Driven Development and Folder Architecture](https://caskeycoding.com/blog/spec-driven-development-and-the-folder-architecture-that-makes-it-work)

*Badge note: viewing this README on GitHub (directly or via GitHub's Camo image
proxy) or on PyPI (directly or via a PyPI platform image proxy) fetches external
badge SVGs from `github.com`, `img.shields.io`, `toolindex.org`, and
`mcprush.com`. Local kit execution and the `specself-local` runtime make no
badge requests.*

---

## Test drive it in five minutes

Start with a decision: in the fictional [February 26 journal](examples/sam-rivers/journal/2026-02-26.md),
Sam Rivers kept coding past midnight and skipped a second run. What should
change next week is Sam's call. The [first weekly review](FIRST-WEEKLY-REVIEW.md)
walks from that dated source to one question, then shows how one observation
in a disposable copy changes the report. It includes a copyable Codex and
Claude Code prompt, keep/discard choices, and stop/resume recovery.

Install Git and Python 3.11. The fictional demo runs locally without a
GitHub sign-in or an agent account. From a terminal outside the repo, run:

```bash
git clone https://github.com/CaskeyCoding/specself-starter.git
cd specself-starter
python scripts/coherence.py examples/sam-rivers --today 2026-03-15
```

The fictional Sam Rivers report for March 15, 2026 flags one starved area
and one stalled project, with zero stale artifacts and zero drift findings.
To evaluate the same fictional corpus as of today, omit `--today 2026-03-15`.

And a foundation sitting looks like this: the agent asks, you answer, and it
drafts a candidate principle from your own words for you to keep or discard. It
never saves anything as yours until you say so.

![A foundation sitting over the Sam Rivers example: two intake questions, Sam's answers, and a candidate principle the agent drafts in the kit's format for the human to decide on.](.github/assets/demo-sitting1.png)

*A scripted foundation sitting over the fictional Sam Rivers corpus. The agent
surfaces and drafts; you decide and author.*

Star [CaskeyCoding/specself-starter](https://github.com/CaskeyCoding/specself-starter) on GitHub to bookmark the template before creating your own private repository.

## The one rule

> **You decide and commit. The agent organizes, connects, surfaces, and
> challenges, but never silently authors your life.**

Every design choice in this kit serves that rule. It is what makes it safe to
hand an agent your whole life. See [`steering/philosophy.md`](steering/philosophy.md).

## See it work

This is not an abstract framework. After a few weeks of use, a weekly review
ends like this: a short report that names the gaps you would otherwise miss,
followed by one question worth sitting with.

<!-- source: python scripts/coherence.py examples/sam-rivers --today 2026-03-15 -->

```text
Coherence - 2026-03-15 (examples/sam-rivers)

Orphans:        0
Contradictions: not mechanically checkable, deferred to persona review (see script docstring / personas/skeptic.md)
Starved areas:  1
  area:health -> 0 dated evidence (domain 'health') in 21d
Over-capacity:  no (1 active project(s) (ceiling 3), 1 stalled (no last_moved in 7d), 1 active goal(s) (ceiling 3))
Stale:          0
Drift:          0

Mechanical findings only; ranking the single sharpest question is a persona judgment call (steering/coherence.md) that this script does not attempt.
```

The agent surfaces and challenges here; it never authors your record.

## The spine: horizons of focus

Your daily actions connect all the way up to who you want to be. The agent's
core job is keeping these layers **coherent**: flagging the project that serves
no goal, the goal that contradicts a principle, the area you've starved all week.

| Horizon | Artifact | Lives in |
|---|---|---|
| **5: Purpose & Principles** | what you stand for | `your-life/principles/`, `your-life/aspirational.md` |
| **4: Vision** (3-5 yr) | who you're becoming | `your-life/vision.md` |
| **3: Goals** (6-24 mo) | outcomes with success criteria | `your-life/goals/` |
| **2: Areas** (ongoing) | roles & standards to maintain | `your-life/areas/` |
| **1: Projects** (weeks-months) | outcomes with a finish line | `your-life/projects/` |
| **Ground: Actions** | daily capture & plans | `your-life/journal/`, `reviews/` |

See [`steering/coherence.md`](steering/coherence.md) for how the agent checks
alignment across horizons.

## Get started (setup: about 5 minutes; first sitting: 15-20 minutes)

For local-only use, keep this checkout on your machine and leave the default
ignore rules in place. To use GitHub, sign in and choose **Use this template**.
Select your owner and repository name, choose **Private** under visibility,
then create the repository. Use **Code, then HTTPS** in your new private repository
to copy its clone URL. Substitute that URL for the public URL in the commands
above and use your new repository name in the `cd` command. Open that private
checkout for personal work.

The foundation session needs a file-reading agent and any sign-in its provider
requires. SpecSelf has no account. A hosted agent can send session inputs and
file context to its provider, even when the checkout is local-only. Read the
[privacy guide](steering/privacy.md) before sharing personal material. Save a
first principle you approve under
`your-life/principles/<domain>/<slug>.md` in your chosen checkout. For example,
a fictional principle could go in `your-life/principles/core/pause-before-commit.md`.
The default Git ignore rules still apply in a private clone.

1. Open the checkout with your agent. Tell it:
   > "Read `AGENTS.md` and everything in `steering/`, then walk me through `GETTING-STARTED.md`."
2. Do the **first foundation sitting** once (about 15-20 minutes, per
   `GETTING-STARTED.md`): the agent interviews you and drafts your first
   candidate principles. The rest of the foundation (vision, areas, goals,
   projects) spreads across three more short sittings over your first week, so
   the largest ask never lands on day one. Arriving with years of notes
   already? Run `/adopt` instead and draft a first corpus from them.
3. Run the loop from there: `/daily` capture, `/weekly` review, monthly+ deep
   sessions. The agent reminds; you reflect.

Any time, run `python scripts/doctor.py` for proof the privacy posture holds
(and the single next step to take). It ships with CI too: `.github/workflows/validate.yml`
runs the schema validator and a corpus-leak tripwire on every push.

Your content goes in `your-life/`, which is **gitignored by default**. Commit the
*structure*, keep the *content* private. See [`steering/privacy.md`](steering/privacy.md).

## What's in the box

```
specself-starter/
├── AGENTS.md            The operating contract (works with any agent)
├── CLAUDE.md            Claude Code accelerators (subagents, slash commands)
├── GETTING-STARTED.md   The one-time foundation session
├── CHANGELOG.md         Structure changes, versioned (for upgrading a fork)
├── UPGRADING.md         Pull kit improvements without touching your corpus
├── examples/            A fictional worked corpus: see the system alive
├── steering/            The method: your agent reads this every session
│   ├── philosophy.md    The contract: you decide, the agent organizes
│   ├── methodology.md   Two-axis principles + the horizons model + lifecycle
│   ├── cadence.md       The daily → annual review loop
│   ├── coherence.md     How the agent checks alignment across horizons
│   ├── privacy.md       Keeping your life yours
│   └── tone.md          How the agent challenges without lecturing
├── personas/            Lenses the agent adopts to interview and challenge you
├── templates/           One template per artifact: principle, goal, project, …
├── scripts/             Zero-dependency Python tools (validate, coherence, doctor, privacy hooks, mcp-config)
├── .claude/             Claude Code extras: persona subagents, /commands, hooks
└── your-life/           YOUR content (gitignored; structure committed)
```

## Works with any agent

The kit is plain markdown. `AGENTS.md` is the agent-neutral contract; point any
capable agent at it. If you use **Claude Code**, the `.claude/` directory adds
accelerators: each persona becomes a subagent, each cadence tier becomes a skill
(`/foundation`, `/daily`, `/weekly`, `/monthly`, `/quarterly`, `/annual`) with
`/capture` and `/coherence-check` as helpers, plus cross-platform Python hooks
for the SessionStart overdue nudge and the privacy guard that blocks committing
your corpus or secrets (no Git Bash required on Windows).

## Connect your corpus via MCP (`specself-local`)

To expose a deliberate, **read-only** slice of your `your-life/` markdown to any
MCP-capable AI client (Claude Code, Claude Desktop, Codex, Cursor, etc.) without
pasting files manually, pair this kit with
[**`specself-local`**](https://github.com/CaskeyCoding/specself-local).

The two repositories have a clear boundary so there is no CLI namespace collision:

- **`specself-starter` (this repo)** is the plain-markdown life OS kit, method,
  templates, steering, personas, and standalone `scripts/*.py` helpers. It does
  not install a `specself` CLI package.
- **`specself-local`** owns the `specself` CLI (`specself init`, `specself setup`,
  `specself doctor`, `specself mcp`) and runs a zero-dependency local stdio MCP
  server that serves only the files you explicitly allowlist from `your-life/`.
  No MCP tool can edit your corpus, expand your allowlist, or read
  `your-life/.sensitive/`.

Install `specself-local==0.3.3` from [PyPI](https://pypi.org/project/specself-local/)
(also listed in the [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/ai.specself%2Fspecself-local/versions/latest)
as `ai.specself/specself-local`), or run the built-in `0.3.3` clone-free
`specself setup` command directly with `uvx` if you want to connect an existing
folder of markdown notes without cloning `specself-starter`:

```bash
# Install specself-local 0.3.3 from PyPI
python -m pip install specself-local==0.3.3

# Or run clone-free setup directly via uvx (supports codex, claude-code, and cursor)
uvx --from specself-local==0.3.3 specself setup --corpus /path/to/notes --select goal-alpha.md --client codex
```

Then use `scripts/mcp-config.py` (stdlib-only Python 3.11+) to generate a policy
manifest or ready-to-paste client config pointing at `your-life/` and your
installed `specself` executable (pass `--specself-bin /path/to/specself` if you
installed it inside a virtual environment):

```bash
# Write a v1 policy manifest and print a 1-line Claude Code registration command
python scripts/mcp-config.py --target claude-code --corpus your-life --write-policy specself-policy.json

# Or generate Claude Desktop / generic MCP JSON or Codex TOML directly
python scripts/mcp-config.py --target claude-desktop --corpus your-life --include-journal
python scripts/mcp-config.py --target codex --corpus your-life --policy-file specself-policy.json
```

Or register the installed `specself` executable directly in Claude Code with
either a `--policy-file` or explicit `--allow` flags targeting `your-life/`:

```bash
# Using a policy manifest
claude mcp add --transport stdio specself -- specself mcp /path/to/specself-starter/your-life --policy-file /path/to/specself-policy.json

# Or passing explicit selectors and a rolling 14-day journal window
claude mcp add --transport stdio specself -- specself mcp /path/to/specself-starter/your-life --allow vision.md --allow principles/core/pause-before-commit.md --allow journal/2026-10-10.md --journal-days 14
```

See [`GETTING-STARTED.md`](GETTING-STARTED.md#4-local-read-only-mcp-server-specself-local)
for full client snippets (Claude Code, Claude Desktop, Codex, and generic MCP JSON).
As with any hosted assistant, your MCP client may send selected content to its
model provider; select only what you intend to share.

## The hosted companion (optional)

There is a hosted SpecSelf app, and it is deliberately **narrower** than this
kit: a principles + journal engine (the foundation interview, daily capture,
weekly and monthly reviews, principle synthesis, and a principles-scope
coherence report). It does not manage goals, areas, projects, or habits, and
it will not grow those surfaces; this repo layout is the wider system of
record. The app is a **private, owner-only companion** and is not open for
public signup; nothing in this kit requires it, and you can ignore it
entirely. It speaks the same contracts this kit defines (the schemas,
personas, prompts, and question bank here are the single source it vendors),
and it exports the owner's corpus in exactly this kit's `your-life/` shape, so
the owner's path out of the app is to export and graduate into a private clone
of this kit. The export includes an `EXPORT-REPORT.md` that names anything
that needs backfill (a revealed principle still missing its dated evidence,
say) before `scripts/validate.py` passes, so graduation is honest about what
is left to do rather than promising a clean round trip. The kit is the whole
method and works from files you control with your chosen agent; the app is one convenient engine for part of it.

## Upgrading after you've diverged

The kit is a starting point, not a dependency. When upstream ships a better
template or a new skill, you can pull those **structure** improvements without
losing your edits and **without ever touching your `your-life/` corpus**. Add the
starter as an `upstream` remote, then run the **`/upgrade`** skill (or
`bash .claude/skills/upgrade/upgrade-diff.sh upstream/main`): it's a dry run that
shows what changed in the structure and lets you apply each file you want, one at a
time. [`CHANGELOG.md`](CHANGELOG.md) tracks what changed; [`UPGRADING.md`](UPGRADING.md)
walks the flow with a worked example.

## License & attribution

SpecSelf Starter is MIT-licensed (see [`LICENSE`](LICENSE)): fork it, adapt
it, build on it, commercially or not. The method here is the structure and
the prompts. Your principles and your life are entirely your own and never
part of this license.
