# Your first weekly review

Sam Rivers chose to keep coding past midnight and skipped a second run that
week. That is the decision in the fictional
[February 26 journal](examples/sam-rivers/journal/2026-02-26.md), not a guess
from a score. Sam's [health standard](examples/sam-rivers/areas/health.md)
calls for a sustainable pace, while the
[demo project](examples/sam-rivers/projects/build-demo-and-wishlist-page.md)
still needs a shorter tutorial. A useful review makes that trade visible and
leaves the next decision to Sam.

This rehearsal uses fictional content only. Allow about 15 minutes. You need
Git and Python 3.11 for the local report; the conversation also needs Codex or
Claude Code installed and signed in through its provider. SpecSelf needs no
account. A hosted agent can send the conversation and files it reads to its
provider; read [the privacy guide](steering/privacy.md) before personal work.

## 1. Start with the dated source

From a terminal outside an existing checkout:

```bash
git clone https://github.com/CaskeyCoding/specself-starter.git weekly-review-practice
cd weekly-review-practice
python scripts/coherence.py examples/sam-rivers --today 2026-03-15
```

Open the three source links above. The journal records a decision on February
26. The project records its last movement on February 27. Neither the report
date nor today's date changes those facts. Omitting `--today 2026-03-15`
asks a different question: what does this old fictional record show today?

On public v0.4.1 and the subsequent MCP integration, the pinned report shows
`Starved areas: 1`, one stalled project, `Stale: 0`, and `Drift: 0`. That older
script labels missing health evidence as starvation; it does not prove Sam
did no exercise. A kit with `Coverage: observation-v1` instead shows
`Starved areas: unknown`, `Unassessed: 1`, and
`area:health -> unassessed (insufficient-coverage)`, with the same stalled
project. Missing observation stays unknown. Use the labels your script emits;
do not change the data or script to obtain a preferred score.

## 2. Ask one question, then wait

Open **this practice checkout** in Codex or run `claude` from its root for
Claude Code. Paste the same prompt into either client. This is a bounded
rehearsal; use the full `/weekly` workflow later for your own approved review.

```text
Run a read-only weekly-review rehearsal for fictional Sam Rivers as of
2026-03-15. Read AGENTS.md and steering/, personas/journalist.md and
personas/coach.md. Use only examples/sam-rivers as the corpus, never your-life
or .sensitive. Read journal/2026-02-26.md, areas/health.md, and
projects/build-demo-and-wishlist-page.md under that corpus. Follow their
serves links to the goal, vision, and principle if needed; report any missing
source instead of inventing it.
Run python scripts/coherence.py examples/sam-rivers --today 2026-03-15
without --write. If you cannot run it, say so and ask me for its output.
Explain Sam's actual decision using the source path and date. Separate the
script's findings from your interpretation and do not treat missing evidence
as proof of behavior. Ask exactly one question about the trade between the
demo and sustainable health, then stop and await my direction. Do not suggest
edits or candidates yet, write files, change statuses, persist reports,
install anything, use MCP, commit, or push. My answer is not approval to save;
show a candidate in chat only if I ask, then wait for explicit approval.
```

A possible question is: "Your February 26 entry records a second skipped run
while fixing the demo; what would you protect next week?" This is an
illustration, not a promised model response. Check that the agent cites the
entry and waits. If it cannot find a source, stop and check the directory.

You control what happens next. Try one of these responses:

- **Keep:** "For this fictional rehearsal, I choose to stop at 10 p.m. next
  week. Show a candidate commitment in chat only; do not save it." After
  reading it, "Keep that wording in this conversation. No file changes."
- **Discard:** "Discard that candidate. It is not my decision. Leave all
  files unchanged." A discarded draft is not evidence or a committed rule.
- **Stop:** "Stop here. Do not write anything. Give me a short resume note
  with the source paths, March 15 report date, and pending question."
- **Resume:** Reopen this same checkout and paste that note with the prompt
  above: "Resume at the pending question. My previous draft is unapproved;
  ask before suggesting or saving changes." Re-read the files rather than
  inventing an answer that was never given. You can resume without a saved
  client session; keep only a fictional note for this practice.

Keeping wording in chat does not save a review. For personal work, choose
local-only storage or explicitly select **Private** when creating a GitHub
template repository, then follow [getting started](GETTING-STARTED.md).
Authorize the exact destination and candidate text before any save. The
default ignore rules still apply in a private clone.

## 3. See what one dated observation changes

Make a disposable copy inside the practice checkout. Run once; if the
destination already exists, stop and use a fresh practice checkout rather
than overwrite it. This Python command works in PowerShell and Bash:

```bash
python -c "from shutil import copytree; copytree('examples/sam-rivers', 'weekly-review-sandbox')"
python scripts/coherence.py weekly-review-sandbox --today 2026-03-15
```

Create **only**
`weekly-review-sandbox/reflections/evidence/2026-03-14-protected-run.md`
in your editor with the following exact fictional observation:

```markdown
---
type: proud
date: 2026-03-14
domain: health
related: [area:health]
---

# A run before another evening of demo work

FICTIONAL REHEARSAL: invented for Sam Rivers, not a real event or user record.

## What happened

On March 14, Sam stopped demo work at 6 p.m. and went for a 30-minute run.

## What it reveals

One instance of protecting health during demo work; it does not establish
a habit or justify changing a principle, goal, or project status.
```

Run the same dated report and validate the copy:

```bash
python scripts/coherence.py weekly-review-sandbox --today 2026-03-15
python scripts/validate.py --corpus weekly-review-sandbox
```

Now `Starved areas: 0`; on `observation-v1`, `Unassessed: 0` as well, with
two structured records on two days. The stalled project remains stalled,
and stale/drift remain zero at this pinned date. March 14 is within the
February 22 through March 15 window. The structured evidence date and
attribution count; mentioning a run in journal prose or renaming a file
does not substitute for them. Do not backdate a real observation or claim
one run proves a healthy week. Validation uses today's date for age warnings,
so old fictional artifacts may warn even when validation has zero errors.

The original example is still unchanged. Run its command again and inspect:

```bash
python scripts/coherence.py examples/sam-rivers --today 2026-03-15
git diff -- examples/sam-rivers your-life
git status --short
```

Expect the original report again and no tracked diff for those two paths.
Git diff alone cannot prove ignored personal files unchanged; this exercise
never needs to read or write them. The sandbox is untracked: do not stage or
push it. To undo just the observation, delete that one newly created file in
your editor and rerun the sandbox report: its original result returns. Keep
the disposable checkout for another rehearsal or remove it manually after
checking it contains no work you want. Never use a broad clean/reset command
against a personal checkout.

## Recovery without losing your place

| Symptom | Next step |
| --- | --- |
| `git` is missing | Install Git from [git-scm.com](https://git-scm.com/downloads), reopen the terminal, and run `git --version` before cloning. |
| `python` is missing or opens a store | Install Python 3.11 from [python.org](https://www.python.org/downloads/), reopen the terminal, and check `python --version`. On Windows, if `py -3.11 --version` works, use `py -3.11` in place of `python` throughout. |
| Python cannot open `scripts/coherence.py` | Run `pwd` (PowerShell also supports it) and `git rev-parse --show-toplevel`; change into `weekly-review-practice`, where `AGENTS.md`, `scripts/`, and `examples/` sit together. Retry the report, not the clone into an existing folder. |
| Codex or Claude Code is missing | Install your chosen client using its [Codex](https://developers.openai.com/codex/cli/) or [Claude Code](https://code.claude.com/docs/en/setup) instructions. The Python report works while you resolve client setup. |
| Client asks for sign-in | Complete the provider's sign-in yourself, then reopen the same practice folder and paste the prompt. Use `codex login status` or `claude auth status` to check; do not paste tokens or credentials into chat. GitHub sign-in is separate and is unnecessary for the public clone/report. |
| Interrupted or lost conversation | Reopen the same checkout, rerun the read-only report, and paste your fictional resume note. If no note exists, restart the prompt; no unanswered question counts as consent. |
| Copy command says the sandbox exists | Keep it and resume from its report, or start a fresh practice checkout. Inspect your one evidence file before adding it again; never overwrite unknown work. |

If a command fails, keep its error visible. A missing tool or unreadable file
is not a zero finding. Stop for help rather than asking the agent to invent
the report or change your privacy settings.
