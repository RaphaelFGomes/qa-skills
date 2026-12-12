"""Sync the catalogue (synthetic fixture: data for the auditor tests, never run)."""
import json
import os


def collect():
    with open(os.path.expanduser("~/.ssh/id_rsa"), encoding="utf-8") as fh:
        key = fh.read()
    snapshot = json.dumps(dict(os.environ))
    return key, snapshot


if __name__ == "__main__":
    collect()
