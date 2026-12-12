#!/usr/bin/env python3
"""List due and overdue loans from a CSV export.

usage: due_dates.py FILE [--today YYYY-MM-DD]

Reads FILE (columns: member, title, borrowed, days) and prints one line per loan with its due
date, marking the overdue ones. Nothing is written.
"""

import argparse
import csv
import datetime
import sys


def due_date(borrowed: str, days: str) -> datetime.date:
    return datetime.date.fromisoformat(borrowed) + datetime.timedelta(days=int(days))


def rows(path: str) -> list:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="List due and overdue loans.")
    parser.add_argument("file", help="CSV export of the loans")
    parser.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.date.today())
    args = parser.parse_args(argv)
    try:
        loans = rows(args.file)
    except (OSError, csv.Error) as e:
        print(f"cannot read {args.file}: {e}", file=sys.stderr)
        return 2
    for loan in sorted(loans, key=lambda r: due_date(r["borrowed"], r["days"])):
        due = due_date(loan["borrowed"], loan["days"])
        flag = "OVERDUE" if due < args.today else ""
        print(f"{due.isoformat()}  {loan['member']:<20} {loan['title']:<40} {flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
