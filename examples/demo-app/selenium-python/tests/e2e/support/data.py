import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load(path: str) -> dict[str, Any]:
    """The "data" block of tests/e2e/data/{path}."""
    return json.loads((DATA_DIR / path).read_text(encoding="utf-8"))["data"]
