"""Tests for skills/perf-locust/scripts/parse_locust.py (standard library only)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "perf-locust" / "scripts" / "parse_locust.py"
FIX = ROOT / "tests" / "fixtures" / "perf-locust"

sys.path.insert(0, str(SCRIPT.parent))
import parse_locust as pl  # noqa: E402


def run(plan, tmp):
    path = Path(tmp) / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    out = Path(tmp) / "results.json"
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), str(path), "--out", str(out)],
                          capture_output=True, text=True)
    return proc, out


def plan(**kw):
    base = {"title": "Library loans API", "testType": "load", "runs": [{"label": "load", "csvPrefix": str(FIX / "load")}]}
    base.update(kw)
    return base


class HumanizeError(unittest.TestCase):
    def test_http_errors(self):
        self.assertEqual(pl.humanize_error("HTTPError('503 Server Error: Service Unavailable for url: /loans')"),
                         "HTTP 503 Service Unavailable")
        self.assertEqual(pl.humanize_error("HTTPError('404 Client Error: Not Found for url: /x')"), "HTTP 404 Not Found")

    def test_catch_response_error_keeps_the_message(self):
        self.assertEqual(pl.humanize_error("CatchResponseError('Book not found (404)')"), "Book not found (404)")

    def test_connection_errors_group_without_addresses(self):
        raw = ("ConnectionError(\"HTTPConnectionPool(host='stub.invalid', port=80): Max retries exceeded with url: "
               "/health (Caused by NewConnectionError('<x at 0x1>: Failed to establish a new connection: "
               "[Errno 61] Connection refused'))\")")
        self.assertEqual(pl.humanize_error(raw), "ConnectionError: Connection refused")

    def test_incomplete_read(self):
        self.assertIn("IncompleteRead (10 of 30 bytes)",
                      pl.humanize_error("ChunkedEncodingError(IncompleteRead(10 bytes read, 20 more expected))"))

    def test_sandbox_error_is_named(self):
        self.assertIn("sandbox", pl.humanize_error("PermissionError(1, 'Operation not permitted')"))


class Helpers(unittest.TestCase):
    def test_num_handles_blanks_and_na(self):
        self.assertIsNone(pl.num("N/A"))
        self.assertIsNone(pl.num(""))
        self.assertEqual(pl.num("12.5"), 12.5)

    def test_percentile_column_accepts_both_label_styles(self):
        self.assertEqual(pl.percentile_column({"95%": "120"}, "95%"), 120.0)
        self.assertEqual(pl.percentile_column({"95.0%": "130"}, "95%"), 130.0)


class ParseFixtures(unittest.TestCase):
    def test_single_load_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = run(plan(slos={"p95Ms": 800}), tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["ok"])
            res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(res["schema"], "qa-perf-results/1")
        self.assertEqual(res["tool"]["name"], "locust")
        agg = res["summary"]
        self.assertEqual(agg["requests"], sum(e["requests"] for e in res["endpoints"]))
        self.assertEqual(agg["failures"], sum(e["failures"] for e in res["endpoints"]))
        self.assertEqual(agg["failures"], sum(e["occurrences"] for e in res["errors"]))
        self.assertGreater(agg["failures"], 0)
        self.assertEqual(agg["errorRatePct"], round(agg["failures"] / agg["requests"] * 100, 2))
        self.assertIn("GET /books", [e["name"] for e in res["endpoints"]])
        self.assertTrue(res["timeline"]["points"])
        self.assertEqual(res["slos"], {"p95Ms": 800})

    def test_clean_run_has_no_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = run(plan(runs=[{"label": "clean", "csvPrefix": str(FIX / "clean")}]), tmp)
            res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(res["summary"]["failures"], 0)
        self.assertEqual(res["errors"], [])

    def test_staged_run_gives_one_stage_per_csv_prefix(self):
        runs = [{"label": f"{u} users", "csvPrefix": str(FIX / f"stress-u{u}"), "users": u} for u in (5, 10, 20)]
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = run(plan(testType="stress", runs=runs), tmp)
            res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIsNone(res["summary"])
        self.assertEqual([s["label"] for s in res["stages"]], ["5 users", "10 users", "20 users"])
        self.assertEqual([s["users"] for s in res["stages"]], [5, 10, 20])
        self.assertTrue(all(s["endpoints"] for s in res["stages"]))

    def test_phases_split_one_run_and_are_marked_approximate(self):
        with tempfile.TemporaryDirectory() as tmp:
            phases = [{"label": "baseline", "fromS": 0, "toS": 5}, {"label": "spike", "fromS": 5, "toS": 12}]
            proc, out = run(plan(testType="spike", runs=[{"label": "spike", "csvPrefix": str(FIX / "spike")}],
                                 phases=phases), tmp)
            res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual([s["label"] for s in res["stages"]], ["baseline", "spike"])
        self.assertTrue(all(s["approx"] for s in res["stages"]))
        self.assertLessEqual(sum(s["requests"] for s in res["stages"]), res["summary"]["requests"])

    def test_cumulative_history_drops_percentiles(self):
        hist, full = pl.read_history(str(FIX / "cumulative"))
        self.assertFalse(full)
        self.assertTrue(all(h[4] is None and h[5] is None for h in hist))

    def test_full_history_keeps_percentiles(self):
        hist, full = pl.read_history(str(FIX / "load"))
        self.assertTrue(full)
        self.assertTrue(any(h[5] for h in hist))


class Errors(unittest.TestCase):
    def test_missing_csv_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = run(plan(runs=[{"label": "x", "csvPrefix": str(Path(tmp) / "nothing")}]), tmp)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--csv", proc.stderr)

    def test_bad_plan_is_a_validation_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = run({"title": "", "testType": "magic", "runs": []}, tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(json.loads(proc.stdout)["ok"])

    def test_phases_need_exactly_one_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = [{"label": "a", "csvPrefix": "a"}, {"label": "b", "csvPrefix": "b"}]
            proc, _ = run(plan(runs=runs, phases=[{"label": "p", "fromS": 0, "toS": 1}]), tmp)
        self.assertEqual(proc.returncode, 1)

    def test_not_a_stats_csv_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "bad_stats.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            proc, _ = run(plan(runs=[{"label": "x", "csvPrefix": str(Path(tmp) / "bad")}]), tmp)
        self.assertEqual(proc.returncode, 1)


if __name__ == "__main__":
    unittest.main()
