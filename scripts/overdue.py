#!/usr/bin/env python3
"""SpecSelf per-tier overdue check (cross-platform stdlib Python 3.11+).

Reads review filenames out of a reviews directory and prints one line per tier
(weekly/monthly/quarterly/annual) whose newest recorded period is more than one
period behind the current one. The period currently in progress is never
overdue. Prints nothing and exits 0 when every tier is current. Never writes a
review.

Usage:
    python scripts/overdue.py [reviews-dir] [--today YYYY-MM-DD]
    default reviews-dir: ${CLAUDE_PROJECT_DIR:-.}/your-life/reviews
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Sequence, TextIO

WEEK_RE = re.compile(r"^(\d{4})-W(\d{2})")
QUARTER_RE = re.compile(r"^(\d{4})-Q([1-4])")
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])(?!\d)")
YEAR_RE = re.compile(r"^(\d{4})")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def find_overdue_messages(reviews_dir: Path, today: date) -> list[str]:
    """Compute overdue nudge messages for the given reviews directory."""
    weekly_latest: str | None = None
    monthly_latest: str | None = None
    quarterly_latest: str | None = None
    annual_latest: str | None = None
    found_any = False

    if reviews_dir.is_dir():
        for entry in sorted(reviews_dir.iterdir()):
            if not entry.is_file():
                continue
            base = entry.name
            m = WEEK_RE.match(base)
            if m:
                tok = f"{m.group(1)}-W{m.group(2)}"
                found_any = True
                if weekly_latest is None or tok > weekly_latest:
                    weekly_latest = tok
                continue
            m = QUARTER_RE.match(base)
            if m:
                tok = f"{m.group(1)}-Q{m.group(2)}"
                found_any = True
                if quarterly_latest is None or tok > quarterly_latest:
                    quarterly_latest = tok
                continue
            m = MONTH_RE.match(base)
            if m:
                tok = f"{m.group(1)}-{m.group(2)}"
                found_any = True
                if monthly_latest is None or tok > monthly_latest:
                    monthly_latest = tok
                continue
            m = YEAR_RE.match(base)
            if m:
                tok = m.group(1)
                found_any = True
                if annual_latest is None or tok > annual_latest:
                    annual_latest = tok

    coherence_newest: str | None = None
    coherence_dir = reviews_dir / "coherence"
    if coherence_dir.is_dir():
        for entry in sorted(coherence_dir.iterdir()):
            if not entry.is_file() or entry.suffix != ".md":
                continue
            if DATE_RE.match(entry.stem):
                if coherence_newest is None or entry.stem > coherence_newest:
                    coherence_newest = entry.stem
    if coherence_newest is not None:
        found_any = True

    if not found_any:
        return [
            "SpecSelf: no reviews yet — run GETTING-STARTED.md to seed your life OS."
        ]

    messages: list[str] = []
    iso = today.isocalendar()
    now_gyear, now_week = iso[0], iso[1]
    now_week_tok = f"{now_gyear}-W{now_week:02d}"
    now_month_tok = f"{today.year:04d}-{today.month:02d}"
    now_q = (today.month - 1) // 3 + 1
    now_quarter_tok = f"{today.year:04d}-Q{now_q}"

    if weekly_latest is not None:
        m = WEEK_RE.match(weekly_latest)
        assert m is not None
        ly, lw = int(m.group(1)), int(m.group(2))
        now_monday = date.fromisocalendar(now_gyear, now_week, 1)
        latest_monday = date.fromisocalendar(ly, lw, 1)
        if (now_monday - latest_monday).days // 7 > 1:
            messages.append(
                f"SpecSelf: weekly review overdue (latest {weekly_latest}, now {now_week_tok})."
            )

    if monthly_latest is not None:
        ly_s, lm_s = monthly_latest.split("-")
        now_idx = today.year * 12 + today.month
        latest_idx = int(ly_s) * 12 + int(lm_s)
        if now_idx - latest_idx > 1:
            messages.append(
                f"SpecSelf: monthly review overdue (latest {monthly_latest}, now {now_month_tok})."
            )

    if quarterly_latest is not None:
        ly_s, lq_s = quarterly_latest.split("-Q")
        now_idx = today.year * 4 + now_q
        latest_idx = int(ly_s) * 4 + int(lq_s)
        if now_idx - latest_idx > 1:
            messages.append(
                f"SpecSelf: quarterly review overdue (latest {quarterly_latest}, now {now_quarter_tok})."
            )

    if annual_latest is not None:
        if today.year - int(annual_latest) > 1:
            messages.append(
                f"SpecSelf: annual review overdue (latest {annual_latest}, now {today.year:04d})."
            )

    if coherence_newest is not None:
        try:
            coherence_date = date.fromisoformat(coherence_newest)
            age_days = (today - coherence_date).days
            if age_days > 7:
                messages.append(
                    f"SpecSelf: latest coherence report is {age_days}d old "
                    f"({coherence_newest}); run /weekly to refresh it."
                )
        except ValueError:
            pass

    return messages


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = argparse.ArgumentParser(
        description="SpecSelf per-tier overdue check (prints nudges; never writes files)."
    )
    parser.add_argument(
        "reviews_dir",
        nargs="?",
        default=None,
        help="Path to reviews directory (defaults to ${CLAUDE_PROJECT_DIR:-.}/your-life/reviews).",
    )
    parser.add_argument(
        "--today",
        default=None,
        help="Override today's date (YYYY-MM-DD) for deterministic checks.",
    )
    args = parser.parse_args(argv)

    if args.today:
        try:
            today = datetime.strptime(args.today, "%Y-%m-%d").date()
        except ValueError:
            print(f"ERROR: --today '{args.today}' is not YYYY-MM-DD", file=err)
            return 1
    else:
        today = date.today()

    if args.reviews_dir:
        reviews_dir = Path(args.reviews_dir)
    else:
        project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or "."
        reviews_dir = Path(project_dir) / "your-life" / "reviews"

    for line in find_overdue_messages(reviews_dir, today):
        print(line, file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
