"""Tests for skills/risk-prioritization/scripts/score_risk.py (standard library only)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "risk-prioritization" / "scripts" / "score_risk.py"
FIX = Path(__file__).resolve().parent / "fixtures" / "risk-prioritization"
COV_FIX = Path(__file__).resolve().parent / "fixtures" / "coverage-report"
NOW = "2026-12-09T00:00:00Z"

sys.path.insert(0, str(SCRIPT.parent))
import score_risk as sr  # noqa: E402


def git(repo, *args, date=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def write(repo, rel, text="x = 1\n"):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def make_repo(base):
    repo = base / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    for rel in ("src/loans/refund_service.py", "src/catalog/search.py", "src/util/format.py",
                "src/loans/delete_account.py", "src/loans/renewal.py"):
        write(repo, rel)
    for i in range(6):
        write(repo, f"src/pages/page{i}.py", "from catalog import search\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "initial", date="2026-01-01T10:00:00Z")
    write(repo, "src/loans/renewal.py", "x = 2\n")
    git(repo, "commit", "-q", "-am", "fix renewal date bug", date="2026-12-05T10:00:00Z")
    write(repo, "src/loans/renewal.py", "x = 3\n")
    git(repo, "commit", "-q", "-am", "fix another renewal bug", date="2026-12-06T10:00:00Z")
    write(repo, "src/loans/refund_service.py", "x = 99\n")  # uncommitted: in the diff
    return repo


def run(args, check=True):
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)
    if check:
        assert r.returncode == 0, r.stderr
    return r


class UnitTest(unittest.TestCase):
    def test_bands_and_defect_buckets(self):
        self.assertEqual([sr.band_of(x) for x in (0.66, 0.659, 0.33, 0.329)], ["HIGH", "MEDIUM", "MEDIUM", "LOW"])
        self.assertEqual([sr.defect_score(n) for n in (0, 1, 2, 3, 5, 6)], [0.0, 0.4, 0.4, 0.7, 0.7, 1.0])
        self.assertEqual([sr.fan_in_score(n) for n in (0, 2, 5, 10, 11)], [0.1, 0.3, 0.5, 0.7, 0.9])

    def test_criticality_heuristics(self):
        self.assertEqual(sr.criticality("src/payment/charge.py", None, [], [])[0], 0.9)
        self.assertEqual(sr.criticality("src/util/strings.py", None, [], [])[0], 0.2)
        value, _, assumed = sr.criticality("src/thing.py", None, [], [])
        self.assertEqual((value, assumed), (0.5, True))
        self.assertEqual(sr.criticality("src/util/strings.py", None, ["src/util/*"], [])[0], 1.0)

    def test_weights(self):
        self.assertEqual(sr.parse_weights(None), sr.DEFAULT_WEIGHTS)
        self.assertEqual(sr.parse_weights("C=1,B=2")["B"], 2.0)
        for bad in ("X=1", "C=-1", "C=abc", "C=0,H=0,B=0,D=0"):
            with self.assertRaises(sr.InputError):
                sr.parse_weights(bad)

    def test_camel_case_and_danger_tokens(self):
        self.assertTrue(sr.has_word("src/AccountDeletion/DeleteAccount.java", sr.DANGER_WORDS))
        self.assertFalse(sr.has_word("src/catalog/search.py", sr.DANGER_WORDS))


class ScoreRiskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.repo = make_repo(cls.base)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def score(self, *extra, gaps=FIX / "gaps.json", root=None):
        out = self.base / "scored.json"
        run(["--gaps", str(gaps), "--root", str(root or self.repo), "--now", NOW, "--out", str(out), *extra])
        return json.loads(out.read_text())

    def by_path(self, doc):
        return {g["path"]: g for g in doc["gaps"]}

    def test_full_signals_and_ranking(self):
        doc = self.score("--signals", str(FIX / "signals.json"), "--no-diff")
        g = self.by_path(doc)
        refund = g["src/loans/refund_service.py"]
        self.assertEqual(refund["signals"]["D"], 0.7)  # 4 tracker defects
        self.assertEqual(refund["signals"]["B"], 0.9)  # danger keyword in the path
        self.assertEqual(refund["signals"]["C"], 0.9)
        self.assertEqual(doc["defects_source"], "tracker")
        total = sum(doc["weights"][k] for k in "CHBD")
        expected = sum(doc["weights"][k] * refund["signals"][k] for k in "CHBD") / total
        self.assertAlmostEqual(refund["risk"], round(expected, 4), places=4)
        order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        keys = [(order[x["band"]], -x["uncovered"]) for x in doc["gaps"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual([x["rank"] for x in doc["gaps"]], list(range(1, 6)))

    def test_churn_from_git_and_working_tree(self):
        doc = self.score("--signals", str(FIX / "signals.json"))
        g = self.by_path(doc)
        self.assertEqual(g["src/loans/refund_service.py"]["signals"]["H"], 1.0)  # uncommitted change
        self.assertTrue(g["src/loans/refund_service.py"]["raw"]["churn"]["in_diff"])
        renewal = g["src/loans/renewal.py"]["raw"]["churn"]
        self.assertEqual(renewal["days_since_change"], 2)
        self.assertEqual(g["src/loans/renewal.py"]["signals"]["H"], 0.84)  # 0.8 recency + 0.04 frequency
        old = g["src/util/format.py"]
        self.assertEqual(old["signals"]["H"], 0.1)  # last change about 11 months ago
        self.assertIn("git status --porcelain --untracked-files=all", doc["commands"])

    def test_fan_in_from_import_scan(self):
        doc = self.score()
        search = self.by_path(doc)["src/catalog/search.py"]
        self.assertEqual(search["raw"]["fan_in"], 6)
        self.assertEqual(search["signals"]["B"], 0.7)

    def test_git_defects_counted_from_fix_commits(self):
        doc = self.score("--git-defects", "--no-diff")
        renewal = self.by_path(doc)["src/loans/renewal.py"]
        self.assertEqual(renewal["raw"]["defects"], 2)
        self.assertEqual(renewal["signals"]["D"], 0.4)
        self.assertEqual(doc["defects_source"], "git fix commits")

    def test_defect_signal_dropped_and_declared_without_a_source(self):
        doc = self.score("--no-diff")
        self.assertEqual(doc["signal_availability"]["D"]["available_for"], 0)
        self.assertTrue(any("Defect history" in w for w in doc["warnings"]))
        g = self.by_path(doc)["src/catalog/search.py"]
        sig = g["signals"]
        w = doc["weights"]
        expected = (w["C"] * sig["C"] + w["H"] * sig["H"] + w["B"] * sig["B"]) / (w["C"] + w["H"] + w["B"])
        self.assertAlmostEqual(g["risk"], round(expected, 4), places=4)

    def test_not_a_git_repo_drops_churn(self):
        plain = self.base / "plain"
        write(plain, "src/loans/refund_service.py")
        gaps = self.base / "one.json"
        gaps.write_text(json.dumps([{"path": "src/loans/refund_service.py", "uncovered": 5, "pct": 10}]))
        doc = self.score(gaps=gaps, root=plain)
        self.assertIsNone(doc["gaps"][0]["signals"]["H"])
        self.assertEqual(doc["signal_availability"]["H"]["available_for"], 0)

    def test_critical_floor_promotes_but_only_when_needed(self):
        args = ["--signals", str(FIX / "signals.json"), "--no-diff", "--weights", "C=1,H=1,B=0.2,D=1"]
        doc = self.score(*args)
        d = self.by_path(doc)["src/loans/delete_account.py"]
        self.assertGreaterEqual(d["signals"]["B"], 0.8)
        self.assertLess(d["risk"], 0.33)
        self.assertEqual(d["band"], "MEDIUM")
        self.assertTrue(d["promoted_by_floor"])
        self.assertFalse(self.by_path(doc)["src/util/format.py"]["promoted_by_floor"])

    def test_accepts_qa_coverage_document(self):
        repo = self.base / "covrepo"
        for line in (COV_FIX / "repo-files.txt").read_text().splitlines():
            if line.strip():
                write(repo, line.strip())
        cov = self.base / "cov.json"
        parser = ROOT / "skills" / "coverage-report" / "scripts" / "parse_coverage.py"
        subprocess.run([sys.executable, "-I", str(parser), f"web={COV_FIX / 'web-lcov.info'}", "--root", str(repo),
                        "--out", str(cov)], check=True, capture_output=True)
        doc = self.score(gaps=cov, root=repo)
        self.assertEqual(sorted(g["path"] for g in doc["gaps"]),
                         ["web/src/catalog/search.js", "web/src/loans/fees.js", "web/src/loans/renewal.js",
                          "web/src/util/format.js"])
        self.assertEqual(self.by_path(doc)["web/src/util/format.js"]["uncovered"], 9)

    def test_max_gaps_include_and_errors(self):
        doc = self.score("--max-gaps", "2", "--no-diff")
        self.assertEqual(len(doc["gaps"]), 2)
        self.assertTrue(any("--max-gaps" in w for w in doc["warnings"]))
        doc = self.score("--include", "src/util/*", "--no-diff")
        self.assertEqual(len(doc["gaps"]), 1)
        r = run(["--gaps", str(FIX / "gaps.json"), "--include", "nothing/*"], check=False)
        self.assertEqual(r.returncode, 1)
        r = run(["--gaps", str(self.base / "missing.json")], check=False)
        self.assertEqual(r.returncode, 2)
        bad = self.base / "bad.json"
        bad.write_text(json.dumps([{"path": "a.py"}]))
        self.assertEqual(run(["--gaps", str(bad), "--root", str(self.repo)], check=False).returncode, 1)
        self.assertEqual(run(["--gaps", str(FIX / "gaps.json"), "--weights", "Z=1"], check=False).returncode, 1)


if __name__ == "__main__":
    unittest.main()
