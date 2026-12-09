"""Tests for skills/risk-prioritization/scripts/render_risk.py (standard library only)."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_score_risk as ts  # noqa: E402

ROOT = ts.ROOT
SCRIPT = ROOT / "skills" / "risk-prioritization" / "scripts" / "render_risk.py"
FIX = ts.FIX


class RenderRiskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        repo = ts.make_repo(cls.base)
        cls.scored = cls.base / "scored.json"
        ts.run(["--gaps", str(FIX / "gaps.json"), "--root", str(repo), "--signals", str(FIX / "signals.json"),
                "--now", ts.NOW, "--out", str(cls.scored)])
        cls.doc = json.loads(cls.scored.read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def render(self, *extra, narrative=FIX / "narrative.json", out="out"):
        args = [sys.executable, "-I", str(SCRIPT), "--scored", str(self.scored), "--reports-dir", str(self.base / out),
                "--date", "2026-12-09", *extra]
        if narrative:
            args += ["--narrative", str(narrative)]
        return subprocess.run(args, capture_output=True, text=True)

    def test_two_files_always_written(self):
        r = self.render("--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = self.base / "out"
        manager = (out / "risk-prioritization-2026-12-09.html").read_text(encoding="utf-8")
        dev = (out / "risk-prioritization-2026-12-09-dev.html").read_text(encoding="utf-8")
        for text in (manager, dev):
            self.assertNotRegex(text, r"\{\{[A-Z_]+\}\}")
            self.assertNotRegex(text, r"""(src|href)=["']https?:""")
            self.assertNotIn("REVIEW", text)
            self.assertIn("risk-chart", text)
            self.assertIn("Download PNG", text)
            self.assertIn("default weights, not a project rule", text)
        self.assertIn("Start at the top", manager)
        self.assertIn("Refund approval", manager)
        self.assertIn("Start here", manager)
        self.assertNotIn("src/loans/refund_service.py</span></h3>", manager)  # paths stay out of manager cards
        self.assertIn("src/loans/refund_service.py", dev)
        self.assertIn("Attack list", dev)
        self.assertIn("git status --porcelain", dev)

    def test_floor_and_dropped_signals_are_declared(self):
        second = self.base / "second"
        second.mkdir()
        repo = ts.make_repo(second)
        scored = self.base / "floor.json"
        ts.run(["--gaps", str(FIX / "gaps.json"), "--root", str(repo), "--signals", str(FIX / "signals.json"),
                "--no-diff", "--weights", "C=1,H=1,B=0.2,D=1", "--now", ts.NOW, "--out", str(scored)])
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), "--scored", str(scored), "--reports-dir",
                            str(self.base / "floor"), "--date", "2026-12-09"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = (self.base / "floor" / "risk-prioritization-2026-12-09.html").read_text(encoding="utf-8")
        self.assertIn("Critical floor applied to 1 gap", text)
        self.assertIn("weights from the settings", text)

    def test_injected_json_escaped(self):
        nar = self.base / "nar.json"
        nar.write_text(json.dumps({"title": "</script><i>&"}))
        self.assertEqual(self.render("--force", narrative=nar, out="esc").returncode, 0)
        text = (self.base / "esc" / "risk-prioritization-2026-12-09.html").read_text(encoding="utf-8")
        data = re.search(r'id="report-data">(.*?)</script>', text, re.S).group(1)
        self.assertNotRegex(data, r"[<>&]")
        self.assertEqual(json.loads(data)["title"], "</script><i>&")

    def test_existing_files_need_force(self):
        self.render("--force", out="exists")
        r = self.render(out="exists")
        self.assertEqual(r.returncode, 2)
        self.assertIn("already exists", r.stderr)

    def test_unnamed_gaps_are_declared_and_bad_input_rejected(self):
        r = self.render("--force", narrative=None, out="plain")
        self.assertEqual(json.loads(r.stdout)["unnamed_gaps"], 2)  # only two gaps carry labels in signals.json
        bad = self.base / "bad.json"
        bad.write_text(json.dumps({"schema": "nope"}))
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), "--scored", str(bad)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), "--scored", str(self.base / "none.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
