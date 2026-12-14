#!/usr/bin/env python3
"""Group a list of changes into Markdown release notes."""

import argparse
from pathlib import Path

GROUPS = (("feat", "Features"), ("fix", "Fixes"))


def group_changes(lines):
    groups = {title: [] for _, title in GROUPS}
    groups["Other"] = []
    for line in lines:
        text = line.strip()
        if not text:
            continue
        prefix, _, rest = text.partition(":")
        title = dict(GROUPS).get(prefix.strip().lower(), "Other")
        groups[title].append(rest.strip() if title != "Other" else text)
    return groups


def render(groups):
    out = ["# Release notes", ""]
    for title, items in groups.items():
        if items:
            out.append(f"## {title}")
            out.extend(f"- {item}" for item in items)
            out.append("")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("changes", type=Path, help="text file with one change per line")
    args = parser.parse_args()
    notes = render(group_changes(args.changes.read_text(encoding="utf-8").splitlines()))
    target = args.changes.with_suffix(".md")
    target.write_text(notes, encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
