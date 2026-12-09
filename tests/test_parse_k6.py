"""Tests for skills/perf-k6/scripts/parse_k6.py (standard library only).

The fixtures in tests/fixtures/perf-k6 are synthetic: they follow the file layouts of k6 2.4
(--summary-export, handleSummary() data, the machine-readable summary, --out json) but were
generated, not recorded from a real k6 run.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "perf-k6" / "scripts" / "parse_k6.py"
FIX = ROOT / "tests" / "fixtures" / "perf-k6"
SLOS = {"p95Ms": 800, "p99Ms": 1500, "errorRatePct": 1}

sys.path.insert(0, str(SCRIPT.parent))
import parse_k6 as pk  # noqa: E402


def run(plan, tmp):
    path = Path(tmp) / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    out = Path(tmp) / "results.json"
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), str(path), "--out", str(out)],
                          capture_output=True, text=True)
    return proc, out


def single(summary, points=None, **kw):
    r = {"label": "load", "summary": str(FIX / summary)}
    if points:
        r["points"] = str(FIX / points)
    plan = {"title": "Library loans API", "testType": "load", "slos": SLOS, "runs": [r]}
    plan.update(kw)
    return plan


def parse(plan):
    with tempfile.TemporaryDirectory() as tmp:
        proc, out = run(plan, tmp)
        res = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return proc, res


class SummaryShapes(unittest.TestCase):
    def test_summary_export_shape(self):
        proc, res = parse(single("load_summary.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        s = res["summary"]
        self.assertEqual((s["requests"], s["failures"], s["errorRatePct"]), (400, 3, 0.75))
        self.assertEqual(s["p99Ms"], 431.0)
        self.assertEqual(res["tool"]["name"], "k6")
        # in --summary-export a threshold value of false means "passed"
        self.assertTrue(res["thresholds"] and all(t["ok"] for t in res["thresholds"]))
        self.assertEqual(res["checks"][0]["fails"], 3)

    def test_handle_summary_shape_gives_the_same_numbers(self):
        _, a = parse(single("load_summary.json"))
        proc, b = parse(single("load_handle_summary.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for key in ("requests", "failures", "errorRatePct", "p50Ms", "p95Ms", "p99Ms", "maxMs"):
            self.assertEqual(a["summary"][key], b["summary"][key], key)
        self.assertEqual(b["summary"]["durationS"], 40.5)
        self.assertTrue(all(t["ok"] for t in b["thresholds"]))

    def test_machine_readable_shape(self):
        proc, res = parse(single("load_machine_readable.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        s = res["summary"]
        self.assertEqual((s["requests"], s["failures"]), (400, 3))
        self.assertEqual(s["rps"], round(400 / 40.5, 2))  # derived: the format has no counter rates
        self.assertIsNone(s["p99Ms"])
        self.assertEqual(res["tool"]["version"], "2.4.0")
        self.assertEqual(res["thresholds"], [])
        self.assertTrue(any("machine-readable" in n for n in res["notes"]))

    def test_failed_threshold_is_reported_in_the_flat_shape(self):
        proc, res = parse({"title": "t", "testType": "stress", "slos": SLOS, "model": "open",
                           "runs": [{"label": f"{r}", "summary": str(FIX / f"stress-r{r}.json"), "targetRate": r}
                                    for r in (20, 320)]})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertGreater(json.loads(proc.stdout)["thresholdsFailed"], 0)
        self.assertGreater(res["generator"]["droppedIterations"], 0)

    def test_unknown_json_is_a_validation_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"hello": 1}', encoding="utf-8")
            proc, _ = run({"title": "t", "testType": "load", "runs": [{"label": "x", "summary": str(bad)}]}, tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("metrics", proc.stderr)


class Points(unittest.TestCase):
    def test_gzipped_points_give_endpoints_errors_and_timeline(self):
        proc, res = parse(single("load_summary.json", "load_points.json.gz"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        eps = {e["name"]: e for e in res["endpoints"]}
        self.assertEqual(set(eps), {"GET /books", "GET /books/:id", "POST /loans"})
        self.assertEqual(sum(e["requests"] for e in eps.values()), res["summary"]["requests"])
        self.assertEqual(sum(e["failures"] for e in eps.values()), res["summary"]["failures"])
        self.assertEqual(sum(e["occurrences"] for e in res["errors"]), res["summary"]["failures"])
        labels = {e["error"] for e in res["errors"]}
        self.assertIn("HTTP 503 Service Unavailable", labels)
        self.assertIn("Request timeout (k6 error 1050)", labels)
        self.assertEqual(len(res["timeline"]["points"]), 40)

    def test_plain_points_file(self):
        proc, res = parse(single("load_summary.json", "small_points.json"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(res["endpoints"] and sum(e["failures"] for e in res["endpoints"]) > 0, True)

    def test_phases_cut_the_run_into_windows(self):
        phases = [{"label": "baseline", "fromS": 0, "toS": 20}, {"label": "spike", "fromS": 20, "toS": 35},
                  {"label": "recovery", "fromS": 38, "toS": 60}]
        proc, res = parse(single("spike_summary.json", "spike_points.json.gz", testType="spike", phases=phases))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        base, spike, rec = res["stages"]
        self.assertGreater(spike["rps"], base["rps"] * 5)
        self.assertGreater(spike["p95Ms"], base["p95Ms"] * 2)
        self.assertGreater(spike["errorRatePct"], 1)
        self.assertEqual(rec["errorRatePct"], 0)

    def test_phases_without_points_are_rejected(self):
        proc, _ = parse(single("spike_summary.json", testType="spike",
                               phases=[{"label": "a", "fromS": 0, "toS": 5}]))
        self.assertEqual(proc.returncode, 1)

    def test_empty_points_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            pts = Path(tmp) / "pts.json"
            pts.write_text('{"type":"Metric","data":{},"metric":"x"}\n', encoding="utf-8")
            plan = single("load_summary.json")
            plan["runs"][0]["points"] = str(pts)
            proc, _ = run(plan, tmp)
        self.assertEqual(proc.returncode, 1)

    def test_failures_without_points_say_how_to_get_details(self):
        _, res = parse(single("load_summary.json"))
        self.assertTrue(any("--out json" in n for n in res["notes"]))


class Helpers(unittest.TestCase):
    def test_percentile_matches_k6_interpolation(self):
        self.assertEqual(pk.percentile([1.0, 2.0, 3.0, 4.0], 0.5), 2.5)
        self.assertEqual(pk.percentile([5.0], 0.99), 5.0)
        self.assertIsNone(pk.percentile([], 0.5))

    def test_error_label_prefers_status_then_error_code(self):
        self.assertEqual(pk.error_label({"status": "503"}), "HTTP 503 Service Unavailable")
        self.assertEqual(pk.error_label({"status": "0", "error_code": "1212", "error": "dial tcp 1.2.3.4:80: x"}),
                         "Connection refused (k6 error 1212)")
        self.assertEqual(pk.error_label({"status": "0", "error": "boom"}), "boom")
        self.assertEqual(pk.error_label({"status": "0"}), "No response (status 0)")

    def test_to_epoch_handles_offsets_and_fractions(self):
        self.assertEqual(pk.to_epoch("2026-12-09T10:00:00Z"), pk.to_epoch("2026-12-09T11:00:00+01:00"))
        self.assertAlmostEqual(pk.to_epoch("2026-12-09T10:00:00.25Z") - pk.to_epoch("2026-12-09T10:00:00Z"), 0.25)

    def test_submetric_tags(self):
        self.assertEqual(pk.submetric_tags("http_req_duration{name:GET /books}"),
                         ("http_req_duration", {"name": "GET /books"}))
        self.assertEqual(pk.submetric_tags("http_reqs")[0], None)


class Plan(unittest.TestCase):
    def test_bad_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = run({"title": "", "testType": "x", "runs": [{"label": "a"}]}, tmp)
        self.assertEqual(proc.returncode, 1)

    def test_missing_summary_file_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = run({"title": "t", "testType": "load",
                           "runs": [{"label": "a", "summary": str(Path(tmp) / "nope.json")}]}, tmp)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
