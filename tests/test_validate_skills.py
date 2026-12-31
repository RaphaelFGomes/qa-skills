"""Tests for scripts/validate_skills.py (standard library only)."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate_skills as vs  # noqa: E402


class SharedFilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.skills = self.root / "skills"
        self.saved_root = vs.ROOT
        vs.ROOT = self.root
        vs.errors.clear()

    def tearDown(self):
        vs.ROOT = self.saved_root
        vs.errors.clear()
        self.tmp.cleanup()

    def write(self, skill, rel, content):
        path = self.skills / skill / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_identical_copies_pass(self):
        for s in ("a", "b", "c"):
            self.write(s, "references/shared.md", "same\n")
        vs.check_shared(self.skills, [("references/shared.md", ("a", "b", "c"))])
        self.assertEqual(vs.errors, [])

    def test_reports_the_copy_that_drifted(self):
        self.write("a", "references/shared.md", "same\n")
        self.write("b", "references/shared.md", "edited\n")
        self.write("c", "references/shared.md", "same\n")
        vs.check_shared(self.skills, [("references/shared.md", ("a", "b", "c"))])
        self.assertEqual(len(vs.errors), 1)
        self.assertIn("skills/b/references/shared.md", vs.errors[0])
        self.assertIn("differs from skills/a/references/shared.md", vs.errors[0])

    def test_reports_a_missing_copy(self):
        self.write("a", "references/shared.md", "same\n")
        vs.check_shared(self.skills, [("references/shared.md", ("a", "b"))])
        self.assertEqual(len(vs.errors), 1)
        self.assertIn("missing shared file", vs.errors[0])

    def test_two_groups_may_share_a_file_name(self):
        for s, body in (("a", "one\n"), ("b", "one\n"), ("c", "two\n"), ("d", "two\n")):
            self.write(s, "references/shared.md", body)
        groups = [("references/shared.md", ("a", "b")), ("references/shared.md", ("c", "d"))]
        vs.check_shared(self.skills, groups)
        self.assertEqual(vs.errors, [])

    def test_repo_shared_files_are_in_sync(self):
        vs.ROOT = self.saved_root
        vs.check_shared(self.saved_root / "skills", vs.SHARED_FILES)
        self.assertEqual(vs.errors, [])


class IgnoredPathsTest(unittest.TestCase):
    """Files git ignores are never committed, so the validator does not check them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved_root = vs.ROOT
        vs.ROOT = self.root
        vs._ignored = None

    def tearDown(self):
        vs.ROOT = self.saved_root
        vs._ignored = None
        self.tmp.cleanup()

    def write(self, rel, content="text\n"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def scanned(self):
        return {p.relative_to(self.root).as_posix() for p in vs.text_files()}

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_ignored_and_excluded_paths_are_skipped_but_tracked_files_are_not(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
        self.write(".gitignore", "local-reports/\n*.log.md\n")
        self.write(".git/info/exclude", "private/\n")
        for rel in ("docs/guide.md", "local-reports/other-project.md", "private/notes.md", "docs/run.log.md",
                    "docs/kept.log.md"):
            self.write(rel)
        subprocess.run(["git", "-C", str(self.root), "add", "-f", "docs/kept.log.md"], check=True,
                       capture_output=True)
        files = self.scanned()
        self.assertIn("docs/guide.md", files)
        self.assertIn("docs/kept.log.md", files)  # tracked, even though a pattern matches it
        self.assertNotIn("local-reports/other-project.md", files)
        self.assertNotIn("private/notes.md", files)
        self.assertNotIn("docs/run.log.md", files)
        self.assertTrue(vs.is_ignored(self.root / "local-reports" / "other-project.md"))

    def test_outside_a_git_work_tree_every_file_is_checked(self):
        self.write("local-reports/other-project.md")
        self.write("docs/guide.md")
        self.assertEqual(vs.ignored_paths(), set())
        self.assertEqual(self.scanned(), {"local-reports/other-project.md", "docs/guide.md"})


if __name__ == "__main__":
    unittest.main()
