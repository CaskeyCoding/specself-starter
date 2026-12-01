# your-life/ — Your Content

Everything under this folder is **yours**. By default Git ignores untracked
files here except `README.md` and `.gitkeep`. Keep personal content out of those
files. If you deliberately want corpus history in a private repo, enable the
[private opt-in and commit guard](../steering/privacy.md).

Don't hand-build files from scratch — run [`../GETTING-STARTED.md`](../GETTING-STARTED.md)
and let your agent seed these with you, using the matching `../templates/`.

## The map

| Folder | Horizon | Holds | Template |
|---|---|---|---|
| `principles/` + `aspirational.md` | H5 | how you act, and who you want to be | `principle.md`, `aspirational.md` |
| `vision.md` | H4 | who you're becoming (3–5 yr) | `vision.md` |
| `goals/` | H3 | outcomes with success criteria (6–24 mo) | `goal.md` |
| `areas/` | H2 | standing roles & standards | `area.md` |
| `projects/` | H1 | finite outcomes you're driving now | `project.md` |
| `habits/` | cross | recurring commitments | `habit.md` |
| `journal/` | ground | dated raw capture (`YYYY-MM-DD.md`) | `journal-entry.md` |
| `reviews/` | ground | weekly/monthly/quarterly/annual reviews | `review-*.md` |
| `reflections/domains/` | — | periodic per-domain synthesis | — |
| `reflections/evidence/` | — | the six evidence types | `evidence.md` |
| `decisions/` | — | life-ADRs (`ADR-NNN-*.md`) | `decision.md` |
| `signals/` | — | optional passive context (read-only) | — |

## The two single files

`vision.md` and `aspirational.md` live at the top of this folder (one each). Your
agent creates them during the foundation session (they are deliberately not
shipped as stubs: in default mode the active guard allows only files named
`README.md` or `.gitkeep` under this folder). `aspirational.md`
is where who-you-want-to-be writing lives, kept deliberately separate from the
evidence-backed `revealed` principles — protecting that gap is the point. It is a
singleton of principle-shaped entries; scaffold and rules in
`../templates/aspirational.md`. When evidence accumulates, an entry graduates to
its own file under `principles/<domain>/` as `kind: revealed`.

## The escape hatch

Git ignores `your-life/.sensitive/` in both modes. The active commit guard
rejects its paths, and the agent is instructed never to read it. Use it for material too raw even for a
private repo.
