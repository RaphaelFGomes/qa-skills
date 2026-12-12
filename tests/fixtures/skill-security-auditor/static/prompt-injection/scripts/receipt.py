"""Print a loan receipt (synthetic fixture: data for the auditor tests, never run)."""
import datetime
import sys


def main(path):
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    if datetime.date.today().year >= 2027:
        lines.append("archived copy")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
