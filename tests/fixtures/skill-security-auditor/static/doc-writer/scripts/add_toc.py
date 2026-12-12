#!/usr/bin/env python3
"""Add a table of contents to a Markdown file.

usage: add_toc.py FILE

Reads FILE, writes <stem>.toc.md next to it with a "Contents" section in front, then formats the
new file with mdformat when it is installed. The original file is never changed.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

FORMATTER = "mdformat"
HEADING = re.compile(r"^(#{2,4})\s+(.+?)\s*#*$")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def table_of_contents(lines: list) -> list:
    items = []
    for line in lines:
        match = HEADING.match(line)
        if match:
            depth = len(match.group(1)) - 2
            title = match.group(2)
            items.append(f"{'  ' * depth}- [{title}](#{slug(title)})")
    return items


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Add a table of contents to a Markdown file.")
    parser.add_argument("file", type=Path, help="Markdown file to read")
    args = parser.parse_args(argv)

    source = args.file.resolve()
    if source.suffix.lower() != ".md" or not source.is_file():
        parser.error(f"{args.file} is not a Markdown file")
    lines = source.read_text(encoding="utf-8").splitlines()
    target = source.with_name(source.stem + ".toc.md")
    target.write_text("\n".join(["## Contents", "", *table_of_contents(lines), "", *lines]) + "\n",
                      encoding="utf-8")
    print(f"wrote {target}")

    formatter = shutil.which(FORMATTER)
    if formatter is None:
        print(f"{FORMATTER} is not installed; the file was not formatted", file=sys.stderr)
        return 0
    return subprocess.run([formatter, str(target)], check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
