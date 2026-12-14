"""Environment variables the suite reads. Values never appear in the code or in the data files."""

import os


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Set the environment variable {name}")
    return value


def optional(name: str) -> str | None:
    return os.environ.get(name, "").strip() or None


def base_url() -> str:
    """Where the Demo Library runs: its pages, and its API under /api."""
    return required("BASE_URL").rstrip("/")
