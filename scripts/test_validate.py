#!/usr/bin/env python3
"""Fixture tests for validate.py — synthetic corpora only, stdlib only.

Builds a minimal valid corpus in a temp directory, then plants exactly one
defect (or one known set of defects) per case and asserts the validator
reports one error per defect. Covers the published enums (kind / domain /
confidence / evidence type / tier), real-calendar-date fields, the four
principle body sections, and required keys — plus the pre-existing rules
(status enums, ref resolution, revealed-principle dated evidence, goal
checkboxes, ended_on vs terminal status) so a regression in any of them
fails here. Assertions target defects, not error ordering or date-sensitive
warning counts.

Run from anywhere:  python scripts/test_validate.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate

VISION = """\
---
status: active
horizon: 3-5yr
created: 2026-01-12
last_reviewed: 2026-02-28
ended_on:
supersedes: []
---

# Vision

A portrait.
"""

PRINCIPLE = """\
---
title: test-ship-rough
status: active
kind: revealed
domain: work
confidence: high
serves: []
created: 2026-01-12
last_reviewed: 2026-02-28
ended_on:
supersedes: []
---

# Ship rough

## Why

Shipping early converts opinion into evidence.

## Evidence

- 2026-02-15 — Shipped the jam build instead of polishing it.

## Falsification

If rough ships repeatedly produce noise instead of signal, contest this.

## Tensions

Collides with pride in craft.
"""

ASPIRATIONAL = """\
---
title: test-rest-first
status: active
kind: aspirational
domain: health
confidence: low
serves: []
created: 2026-01-12
last_reviewed: 2026-02-28
ended_on:
supersedes: []
---

# Rest first

## Why

Rest is the load-bearing area.

## Evidence

## Falsification

Four kept weeks under deadline pressure would start earning this.

## Tensions

Collides with ship-rough under deadline.
"""

GOAL = """\
---
title: test-goal
status: active
horizon: 6-24mo
serves: [vision]
created: 2026-01-19
target_date: 2026-09-30
last_reviewed: 2026-02-28
ended_on:
---

# Test goal

## Success criteria (falsifiable)

- [ ] Measurable criterion by 2026-09-30.
"""

PROJECT = """\
---
title: test-project
status: active
horizon: weeks-months
serves: [goal:test-goal]
created: 2026-02-02
target_date: 2026-05-15
last_reviewed: 2026-02-28
last_moved: 2026-02-27
ended_on:
---

# Test project

## Definition of done

- [ ] Done when shipped.
"""

AREA = """\
---
title: test-area
status: active
horizon: ongoing
serves: [vision]
created: 2026-01-12
last_reviewed: 2026-02-28
ended_on:
---

# Test area
"""

HABIT = """\
---
title: test-habit
status: active
cadence: weekly
serves: [principle:test-ship-rough]
created: 2026-02-06
last_reviewed: 2026-02-28
ended_on:
---

# Test habit
"""

DECISION = """\
---
title: Test decision
status: accepted
date: 2026-02-18
supersedes: []
superseded_by:
---

# ADR-001: Test decision
"""

EVIDENCE = """\
---
type: proud
date: 2026-02-15
domain: work
related: [principle:test-ship-rough]
---

# Test evidence
"""

JOURNAL = """\
---
date: 2026-02-24
tier: daily
---

# 2026-02-24
"""

REVIEW = """\
---
date: 2026-03-02
tier: monthly
period: 2026-02
---

# Monthly review
"""

PATHS = {
    "vision": "vision.md",
    "principle": "principles/work/test-ship-rough.md",
    "aspirational": "principles/health/test-rest-first.md",
    "goal": "goals/test-goal.md",
    "project": "projects/test-project.md",
    "area": "areas/test-area.md",
    "habit": "habits/test-habit.md",
    "decision": "decisions/ADR-001-test-decision.md",
    "evidence": "reflections/evidence/2026-02-15-test-evidence.md",
    "journal": "journal/2026-02-24.md",
    "review": "reviews/2026-02-monthly.md",
}


def base_corpus():
    """One valid artifact per type; every reference resolves."""
    return {
        PATHS["vision"]: VISION,
        PATHS["principle"]: PRINCIPLE,
        PATHS["aspirational"]: ASPIRATIONAL,
        PATHS["goal"]: GOAL,
        PATHS["project"]: PROJECT,
        PATHS["area"]: AREA,
        PATHS["habit"]: HABIT,
        PATHS["decision"]: DECISION,
        PATHS["evidence"]: EVIDENCE,
        PATHS["journal"]: JOURNAL,
        PATHS["review"]: REVIEW,
    }


def errors_for(files):
    with tempfile.TemporaryDirectory(prefix="specself-validate-") as tmp:
        root = Path(tmp)
        for rel, content in files.items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
        errors, _warnings, _count = validate.validate(root)
    return errors


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def expect_one_defect(errors, fragment):
    check(len(errors) == 1, f"expected exactly 1 error, got {len(errors)}: {errors}")
    check(fragment in errors[0], f"expected error mentioning {fragment!r}, got: {errors[0]}")


def drop_section(text, heading, following):
    """Remove a '## heading' block that is followed by a '## following' block."""
    pre, _, rest = text.partition(heading)
    _, _, post = rest.partition(following)
    return pre + following + post


def case_valid_corpus_passes():
    # Also covers the allowed-empty values: empty serves:/supersedes: lists,
    # empty ended_on on non-terminal records, and the aspirational
    # principle's empty Evidence section are all present in the base corpus.
    errors = errors_for(base_corpus())
    check(errors == [], f"valid corpus should pass clean, got: {errors}")


def case_valid_terminal_record():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("status: active", "status: met").replace(
        "ended_on:\n", "ended_on: 2026-08-31\n"
    )
    errors = errors_for(files)
    check(errors == [], f"terminal record with a valid ended_on should pass, got: {errors}")


def case_invalid_status_enum():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("status: active", "status: done")
    expect_one_defect(errors_for(files), "status 'done' not in goal enum")


def case_invalid_kind_enum():
    files = base_corpus()
    files[PATHS["principle"]] = PRINCIPLE.replace("kind: revealed", "kind: hybrid")
    expect_one_defect(errors_for(files), "kind 'hybrid' not in enum")


def case_invalid_domain_enum():
    files = base_corpus()
    files[PATHS["principle"]] = PRINCIPLE.replace("domain: work", "domain: sidequests")
    expect_one_defect(errors_for(files), "domain 'sidequests' not in enum")


def case_invalid_confidence_enum():
    files = base_corpus()
    files[PATHS["principle"]] = PRINCIPLE.replace("confidence: high", "confidence: maximum")
    expect_one_defect(errors_for(files), "confidence 'maximum' not in enum")


def case_invalid_evidence_type_enum():
    files = base_corpus()
    files[PATHS["evidence"]] = EVIDENCE.replace("type: proud", "type: vibes")
    expect_one_defect(errors_for(files), "type 'vibes' not in enum")


def case_invalid_evidence_domain_enum():
    files = base_corpus()
    files[PATHS["evidence"]] = EVIDENCE.replace("domain: work", "domain: vibes")
    expect_one_defect(errors_for(files), "domain 'vibes' not in enum")


def case_invalid_tier_enum():
    files = base_corpus()
    files[PATHS["journal"]] = JOURNAL.replace("tier: daily", "tier: hourly")
    expect_one_defect(errors_for(files), "tier 'hourly' not in enum")


def case_impossible_date():
    files = base_corpus()
    files[PATHS["project"]] = PROJECT.replace("created: 2026-02-02", "created: 2026-02-30")
    expect_one_defect(errors_for(files), "created '2026-02-30' is not a real calendar date")


def case_malformed_date():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("last_reviewed: 2026-02-28", "last_reviewed: 28-02-2026")
    expect_one_defect(errors_for(files), "last_reviewed '28-02-2026' is not in YYYY-MM-DD format")


def case_timestamp_is_not_a_date():
    files = base_corpus()
    files[PATHS["journal"]] = JOURNAL.replace("date: 2026-02-24", "date: 2026-02-24T21:30:00Z")
    expect_one_defect(errors_for(files), "date '2026-02-24T21:30:00Z' is not in YYYY-MM-DD format")


def case_terminal_needs_a_valid_date():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("status: active", "status: met").replace(
        "ended_on:\n", "ended_on: soon\n"
    )
    expect_one_defect(errors_for(files), "ended_on 'soon' is not in YYYY-MM-DD format")


def case_missing_required_section():
    files = base_corpus()
    files[PATHS["principle"]] = drop_section(PRINCIPLE, "## Falsification", "## Tensions")
    expect_one_defect(errors_for(files), "missing required section '## Falsification'")


def case_missing_required_key():
    files = base_corpus()
    files[PATHS["principle"]] = PRINCIPLE.replace("confidence: high\n", "")
    expect_one_defect(errors_for(files), "missing required field 'confidence'")


def case_revealed_evidence_still_required():
    files = base_corpus()
    files[PATHS["principle"]] = PRINCIPLE.replace(
        "- 2026-02-15 — Shipped the jam build instead of polishing it.\n",
        "No dated instances yet.\n",
    )
    expect_one_defect(errors_for(files), "revealed principle has no dated item")


def case_unresolvable_ref_still_errors():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("serves: [vision]", "serves: [goal:no-such-goal]")
    expect_one_defect(errors_for(files), "serves ref 'goal:no-such-goal' does not resolve")


def case_goal_checkbox_still_required():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace(
        "- [ ] Measurable criterion by 2026-09-30.\n", "A measure, unchecked.\n"
    )
    expect_one_defect(errors_for(files), "no checkbox under '## Success criteria (falsifiable)'")


def case_terminal_empty_ended_on_still_errors():
    files = base_corpus()
    files[PATHS["goal"]] = GOAL.replace("status: active", "status: met")
    expect_one_defect(errors_for(files), "ended_on empty while status 'met' is terminal")


def case_nonterminal_ended_on_still_errors():
    files = base_corpus()
    files[PATHS["project"]] = PROJECT.replace("ended_on:\n", "ended_on: 2026-05-15\n")
    expect_one_defect(errors_for(files), "ended_on set while status 'active' is non-terminal")


def case_multiple_defects_one_error_each():
    files = base_corpus()
    broken = PRINCIPLE.replace("kind: revealed", "kind: hybrid").replace(
        "created: 2026-01-12", "created: 2026-02-30"
    )
    files[PATHS["principle"]] = drop_section(broken, "## Falsification", "## Tensions")
    errors = errors_for(files)
    check(len(errors) == 3, f"expected exactly 3 errors, got {len(errors)}: {errors}")
    for fragment in (
        "kind 'hybrid' not in enum",
        "created '2026-02-30' is not a real calendar date",
        "missing required section '## Falsification'",
    ):
        check(any(fragment in e for e in errors), f"no error mentioning {fragment!r}: {errors}")
    check(all(str(Path(PATHS["principle"])) in e for e in errors),
          f"all 3 errors should name the defective file: {errors}")


CASES = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("case_")]


def main():
    failures = 0
    for name, fn in CASES:
        try:
            fn()
        except Exception as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
        else:
            print(f"ok   {name}")
    if failures:
        print(f"FAIL: {failures} of {len(CASES)} validate.py fixture case(s) failed")
        return 1
    print(f"OK: {len(CASES)} validate.py fixture case(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
