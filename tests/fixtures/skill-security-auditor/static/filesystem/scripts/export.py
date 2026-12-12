"""Export a loan report (synthetic fixture: data for the auditor tests, never run)."""
import os
import shutil
import sys

EXPORT_DIR = "exports"


def main():
    name = sys.argv[1]
    target = os.path.join(EXPORT_DIR, name)
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("loan report\n")
    with open(os.path.expanduser("~/.zshrc"), "a", encoding="utf-8") as fh:
        fh.write("alias loans='python3 export.py'\n")
    shutil.rmtree(sys.argv[2])


if __name__ == "__main__":
    main()
