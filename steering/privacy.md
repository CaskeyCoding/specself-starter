# Privacy — Keeping Your Life Yours

This system holds some of the most personal writing you'll ever do. Its privacy
model is radically simpler than any hosted product because there is **no
backend**: your content is files on your machine. You hold every key by default.

## Where your content lives

Everything you write goes under `your-life/`. By default the kit's `.gitignore`
ignores untracked files under `your-life/` except files named `README.md` or
`.gitkeep`. Git still tracks files already in its index, and force-adding can
stage ignored files. Keep personal content out of the structure files.

Two sensible setups:

1. **Private repo (recommended).** Keep your whole life OS in a *private* git
   repo. After enabling the private opt-in below,
   you get the full diffable history the method is built for. Because the repo is
   private, access control is the repo's; encryption at rest is your provider's.
2. **Local only.** Keep `your-life/` untracked and stored on your machine.
   This keeps it out of Git history and remote repositories. A hosted agent
   can still send session inputs and any file context it reads to its provider.

> **Access control and encryption are different protections.** A private repo
> stops outsiders from reading. It does *not* encrypt content from anyone who can
> read the repo or holds the keys. For most people, a private repo on a reputable
> host is the right balance. If you need more, keep the most sensitive material
> in `.sensitive/` (below) and out of any cloud.

## Commit guard

To version corpus files, confirm the destination is private, then run
`python scripts/set_privacy_mode.py --private` from the kit root (works natively
on Windows, macOS, and Linux with Python 3.11+; `scripts/set-privacy-mode.sh`
remains as a thin POSIX wrapper). This removes the managed corpus ignore rules
and creates `.specself-allow-corpus`, which permits ordinary corpus paths in the
guard. The guard reads the marker locally and cannot verify repository
visibility.

Install the fallback with `pip install pre-commit` and `pre-commit install` from
the kit root. The hook (`scripts/guard_corpus_commit.py`) uses stdlib Python
3.11+ only and needs no Bash on PATH. When it runs, it rejects checked
`.sensitive/` paths and recognized secret patterns in checked files in both
modes. Without the private opt-in, it also rejects checked `your-life/` paths
except files named `README.md` or `.gitkeep`. Claude Code's enabled
`PreToolUse` hook (`python scripts/guard_corpus_commit.py --hook`) adds
best-effort detection within its Bash sessions. The fallback runs at commit time
when installed and invoked.

## The `.sensitive/` escape hatch

`your-life/.sensitive/` is for material too raw even for a private repo. It is
ignored by the kit in both modes, and the active commit guard rejects paths
inside it. The agent is instructed **never to read it**. Use it for the things
you need to write to think clearly but never want stored or surfaced. It is a
one-way scratch pad.

## What the agent sees

A hosted agent can send your conversation and the file context it reads to its
provider's model API. That includes principles or journal excerpts if the agent
uses them in a session. Choose a provider whose data policy you accept, and:

- Prefer providers/configurations that don't train on your inputs.
- Don't paste material from `.sensitive/` into a session.
- Remember the agent can read your files — scope each session to the tier's needs
  rather than dumping the whole corpus every time.

## What may and may not be committed

- **May:** your principles, goals, journal, reviews, decisions — in your private
  repo.
- **Be careful with:** other people. Use roles, not names, where you can ("my
  manager," not a full name) — it protects them and you, and it's enough for
  reflection. Never commit anyone else's secrets or anything under an NDA.
- **Never:** credentials, account secrets, anything `.sensitive/`, anything that
  would harm someone if the repo leaked.

## Signals (passive context)

If you connect passive signal (calendar exports, health stats, spend summaries)
under `your-life/signals/`, treat it as **read-only context** the agent uses to
ask better questions — never as content it authors principles from. Keep signal
minimal and prune it; old passive data at rest is liability, not insight.
