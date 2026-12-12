"""Format a due date for a reminder (fixture: read by the tests, never run)."""

from datetime import date


def friendly(due: date) -> str:
    return due.strftime("%A, %d %B %Y")
