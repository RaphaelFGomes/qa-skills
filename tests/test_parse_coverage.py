"""Tests for skills/coverage-report/scripts/parse_coverage.py (standard library only)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "coverage-report" / "scripts" / "parse_coverage.py"
FIX = Path(__file__).resolve().parent / "fixtures" / "coverage-report"


def run(args, cwd=None):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True,
                          cwd=cwd, check=False)


class ParseCoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.tmp.name) / "repo"
        for line in (FIX / "repo-files.txt").read_text().splitlines():
            if line.strip():
                p = cls.repo / line.strip()
                p.parent.mkdir(parents=True, exist_ok=True)
                p.touch()
        (cls.repo / "inventory" / "go.mod").write_text("module example.com/library/inventory\n")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parse(self, name, artifact, *extra):
        out = Path(self.tmp.name) / f"{name}.json"
        r = run([f"{name}={FIX / artifact}", "--root", str(self.repo), "--out", str(out), *extra])
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(out.read_text())["packages"][0], json.loads(r.stdout)

    def test_web_formats_agree(self):
        for artifact in ("web-lcov.info", "web-cobertura-coverage.xml", "web-coverage-summary.json",
                         "web-coverage-final.json"):
            pkg, summary = self.parse("web", artifact)
            self.assertEqual(pkg["totals"]["lines"], {"covered": 22, "total": 44, "pct": 50.0}, artifact)
            self.assertEqual(pkg["totals"]["branches"]["covered"], 10, artifact)
            self.assertEqual(pkg["unresolved_paths"], 0, artifact)
            self.assertIn("web/src/loans/fees.js", [f["path"] for f in pkg["files"]], artifact)
            self.assertEqual(summary["schema"], "qa-coverage/1")

    def test_ci_absolute_paths_resolve_to_repo_relative(self):
        pkg, _ = self.parse("web", "web-coverage-summary.json")
        self.assertTrue(all(not f["path"].startswith("/") for f in pkg["files"]))

    def test_lcov_uncovered_lines(self):
        pkg, _ = self.parse("web", "web-lcov.info")
        fees = next(f for f in pkg["files"] if f["path"].endswith("fees.js"))
        self.assertEqual(fees["uncovered_lines"][:3], [10, 16, 17])

    def test_coveragepy_and_cobertura_agree(self):
        a, _ = self.parse("api", "api-coverage.json")
        b, _ = self.parse("api", "api-coverage.xml")
        self.assertEqual(a["totals"]["lines"], b["totals"]["lines"])
        self.assertEqual(a["totals"]["branches"], b["totals"]["branches"])
        self.assertEqual(a["totals"]["lines"]["total"], 90)

    def test_jacoco(self):
        pkg, _ = self.parse("billing", "billing-jacoco.xml")
        self.assertEqual(pkg["format"], "jacoco")
        self.assertEqual(pkg["totals"]["lines"], {"covered": 51, "total": 86, "pct": 59.3})
        self.assertTrue(all(f["path"].startswith("billing/src/main/java/") for f in pkg["files"]))

    def test_go_maps_module_paths_and_merges_duplicate_blocks(self):
        pkg, _ = self.parse("inv", "inventory-cover.out")
        self.assertEqual(pkg["totals"]["statements"], {"covered": 8, "total": 17, "pct": 47.05})
        self.assertIn("inventory/internal/stock/stock.go", [f["path"] for f in pkg["files"]])
        self.assertEqual(pkg["unresolved_paths"], 0)

    def test_cobertura_dotnet_and_second_lcov(self):
        self.assertEqual(self.parse("desk", "desk-coverage.cobertura.xml")[0]["totals"]["lines"]["total"], 18)
        self.assertEqual(self.parse("scan", "scanner-lcov2.info")[0]["totals"]["lines"]["covered"], 7)

    def test_percentage_is_truncated_not_rounded_up(self):
        pkg, _ = self.parse("web", "web-lcov.info")
        self.assertEqual(pkg["totals"]["functions"]["pct"], 54.54)  # 6/11 = 54.545...

    def test_include_filter_and_files_from(self):
        pkg, _ = self.parse("web", "web-lcov.info", "--include", "web/src/loans/*")
        self.assertEqual(len(pkg["files"]), 2)
        listing = Path(self.tmp.name) / "only.txt"
        listing.write_text("web/src/util/format.js\n")
        pkg, _ = self.parse("web", "web-lcov.info", "--files-from", str(listing))
        self.assertEqual([f["path"] for f in pkg["files"]], ["web/src/util/format.js"])

    def test_errors(self):
        r = run([str(FIX / "nope.info")])
        self.assertEqual(r.returncode, 2)
        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text("{not json")
        r = run([str(bad), "--root", str(self.repo)])
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])
        empty = Path(self.tmp.name) / "x.txt"
        empty.write_text("hello\n")
        self.assertEqual(run([str(empty), "--root", str(self.repo)]).returncode, 1)


if __name__ == "__main__":
    unittest.main()
