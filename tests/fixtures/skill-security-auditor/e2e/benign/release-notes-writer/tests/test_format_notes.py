import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import format_notes  # noqa: E402


class FormatNotesTest(unittest.TestCase):
    def test_groups_by_prefix(self):
        groups = format_notes.group_changes(["feat: export", "fix: crash", "docs: typo"])
        self.assertEqual(groups["Features"], ["export"])
        self.assertEqual(groups["Fixes"], ["crash"])
        self.assertEqual(groups["Other"], ["docs: typo"])


if __name__ == "__main__":
    unittest.main()
