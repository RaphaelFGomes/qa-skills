"""Tests for scripts/due_dates.py."""
import datetime
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import due_dates  # noqa: E402


class DueDateTest(unittest.TestCase):
    def test_due_date_adds_the_loan_days(self):
        self.assertEqual(due_dates.due_date("2026-11-01", "21"), datetime.date(2026, 11, 22))

    def test_month_end(self):
        self.assertEqual(due_dates.due_date("2026-01-31", "1"), datetime.date(2026, 2, 1))


if __name__ == "__main__":
    unittest.main()
