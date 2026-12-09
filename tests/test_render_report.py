"""Tests for the load-test report renderer shared by perf-locust and perf-k6."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCUST = ROOT / "skills" / "perf-locust"
K6 = ROOT / "skills" / "perf-k6"
SCRIPT = LOCUST / "scripts" / "render_report.py"

for _d in (LOCUST, K6):
    sys.path.insert(0, str(_d / "scripts"))
import parse_k6  # noqa: E402
import parse_locust  # noqa: E402
import render_report as rr  # noqa: E402

SLOS = {"p95Ms": 800, "p99Ms": 1500, "errorRatePct": 1.0}


def stage(label, load, rps, p95, err=0.0, **kw):
    d = {"label": label, "users": load, "rps": rps, "p95Ms": p95, "p99Ms": p95 * 1.5, "errorRatePct": err,
         "requests": int(rps * 30), "failures": int(rps * 30 * err / 100)}
    d.update(kw)
    return d


def results(test_type, stages=None, summary=None, **kw):
    d = {"schema": "qa-perf-results/1", "tool": {"name": "locust"}, "title": "Library loans API",
         "testType": test_type, "slos": dict(SLOS), "summary": summary, "stages": stages or []}
    d.update(kw)
    return d


def diag(data):
    errors, _ = rr.validate(data)
    assert not errors, errors
    return rr.diagnose(data)


class SharedFiles(unittest.TestCase):
    def test_both_skills_ship_identical_renderer_and_template(self):
        for rel in ("scripts/render_report.py", "assets/report-template.html", "references/report-format.md"):
            self.assertEqual((LOCUST / rel).read_bytes(), (K6 / rel).read_bytes(), rel)


class Validation(unittest.TestCase):
    def test_rejects_wrong_schema_unknown_type_and_empty_results(self):
        errors, _ = rr.validate({"schema": "x", "tool": {"name": "ab"}, "title": "", "testType": "magic"})
        self.assertGreaterEqual(len(errors), 4)

    def test_stress_needs_two_stages(self):
        errors, _ = rr.validate(results("stress", [stage("a", 10, 5, 100)]))
        self.assertTrue(any("two stages" in e for e in errors))

    def test_no_slos_is_a_warning(self):
        data = results("load", summary=stage("x", 5, 5, 100), slos={})
        errors, warnings = rr.validate(data)
        self.assertFalse(errors)
        self.assertTrue(any("SLO" in w for w in warnings))

    def test_negative_and_non_numeric_metrics(self):
        errors, _ = rr.validate(results("load", summary={"p95Ms": -1, "rps": "fast"}))
        self.assertEqual(len(errors), 2)

    def test_error_details_that_do_not_add_up_warn(self):
        data = results("load", summary=stage("x", 5, 5, 100, requests=100, failures=10),
                       errors=[{"error": "e", "endpoint": "GET /a", "occurrences": 3}])
        self.assertTrue(any("add up" in w for w in rr.validate(data)[1]))


class Statuses(unittest.TestCase):
    def test_upper_and_floor(self):
        self.assertEqual(rr.status_upper(100, 800), "pass")
        self.assertEqual(rr.status_upper(700, 800), "near")
        self.assertEqual(rr.status_upper(900, 800), "fail")
        self.assertEqual(rr.status_upper(None, 800), "na")
        self.assertEqual(rr.status_floor(5, 10), "fail")
        self.assertEqual(rr.status_floor(11, 10), "near")
        self.assertEqual(rr.status_floor(20, 10), "pass")


class Diagnosis(unittest.TestCase):
    def test_load_pass_and_fail(self):
        ok = diag(results("load", summary=stage("x", 10, 20, 200)))
        self.assertEqual(ok["verdict"], "pass")
        bad = diag(results("load", summary=stage("x", 10, 20, 200, err=5.0)))
        self.assertEqual(bad["verdict"], "fail")
        self.assertIn("errors 5", bad["headline"])

    def test_stress_finds_the_breaking_point(self):
        stages = [stage("20 users", 20, 20, 100), stage("40 users", 40, 38, 300), stage("80 users", 80, 50, 2500, 6.0)]
        d = diag(results("stress", stages))
        self.assertEqual(d["verdict"], "fail")
        self.assertIn("between 40 users and 80 users", d["headline"])
        self.assertEqual(d["headlineStage"], "40 users")

    def test_stress_without_a_break(self):
        d = diag(results("stress", [stage("a", 10, 10, 100), stage("b", 20, 20, 120)]))
        self.assertEqual(d["verdict"], "pass")
        self.assertIn("No breaking point", d["headline"])

    def test_stress_failing_from_the_first_stage(self):
        d = diag(results("stress", [stage("a", 10, 10, 2000), stage("b", 20, 20, 3000)]))
        self.assertIn("first stage", d["headline"])

    def test_scalability_linear_sublinear_and_ceiling(self):
        linear = [stage(f"{u}", u, u * 1.0, 100 + u) for u in (10, 20, 30, 40, 50)]
        d = diag(results("scalability", linear))
        self.assertEqual(d["curve"], "linear")
        self.assertEqual(d["stages"][-1]["efficiencyPct"], 100.0)
        sub = [stage(f"{u}", u, r, 100) for u, r in ((10, 10), (20, 19), (30, 24), (40, 28), (50, 31))]
        self.assertEqual(diag(results("scalability", sub))["curve"], "sub-linear")
        ceiling = [stage(f"{u}", u, r, 100) for u, r in ((10, 10), (20, 20), (30, 20), (40, 20), (50, 20))]
        d = diag(results("scalability", ceiling))
        self.assertEqual((d["curve"], d["verdict"]), ("ceiling", "fail"))
        self.assertIn("throughput stopped growing", d["headline"])

    def test_scalability_open_model_uses_the_offered_rate(self):
        stages = [stage(f"{r}/s", None, r * 0.99, 100, targetRate=r) for r in (10, 20, 30, 40, 50)]
        d = diag(results("scalability", stages, model="open"))
        self.assertEqual(d["curve"], "linear")
        self.assertIn("req/s offered", d["headline"])

    def test_spike_not_absorbed_and_absorbed(self):
        bad = [stage("baseline", 5, 5, 100), stage("spike", 60, 50, 1500, 8.0), stage("recovery", 5, 5, 110)]
        d = diag(results("spike", bad))
        self.assertEqual(d["verdict"], "fail")
        self.assertIn("not absorbed", d["headline"])
        good = [stage("baseline", 5, 5, 100), stage("spike", 60, 55, 300), stage("recovery", 5, 5, 105)]
        d = diag(results("spike", good))
        self.assertEqual(d["verdict"], "pass")
        self.assertIn("recovered", d["headline"])

    def test_spike_that_does_not_recover(self):
        stages = [stage("baseline", 5, 5, 100), stage("spike", 60, 50, 300), stage("recovery", 5, 5, 900)]
        d = diag(results("spike", stages))
        self.assertEqual(d["verdict"], "fail")
        self.assertIn("did not recover", d["headline"])

    def test_soak_drift_from_two_windows(self):
        d = diag(results("soak", [stage("first hour", 20, 20, 100), stage("last hour", 20, 20, 400)]))
        self.assertEqual(d["verdict"], "fail")
        self.assertIn("Degrading over time", d["headline"])
        stable = diag(results("soak", [stage("a", 20, 20, 100), stage("b", 20, 20, 105)]))
        self.assertEqual(stable["verdict"], "pass")

    def test_soak_drift_from_a_timeline(self):
        points = [{"t": i, "users": 5, "rps": 5, "p95Ms": 100 + i * 4, "errorRatePct": 0} for i in range(60)]
        d = diag(results("soak", summary=stage("run", 5, 5, 200), timeline={"points": points}))
        self.assertIn(d["verdict"], ("near", "fail"))
        self.assertTrue(any("p95 went from" in f for f in d["findings"]))

    def test_errors_thresholds_checks_and_dropped_iterations_are_findings(self):
        data = results("load", summary=stage("x", 10, 20, 200, err=2.0, requests=1000, failures=20),
                       errors=[{"error": "HTTP 503 Service Unavailable", "endpoint": "POST /loans", "occurrences": 20}],
                       thresholds=[{"metric": "http_req_failed", "expression": "rate<0.01", "ok": False}],
                       checks=[{"name": "status is 2xx", "passes": 980, "fails": 20}],
                       generator={"droppedIterations": 12, "warnings": [], "scriptErrors": []})
        text = " ".join(diag(data)["findings"])
        for needle in ("20 failed requests", "HTTP 503", "k6 thresholds: 0 of 1", "status is 2xx", "12 iterations"):
            self.assertIn(needle, text)

    def test_local_target_adds_a_caveat(self):
        d = diag(results("load", summary=stage("x", 1, 1, 10), environment={"target": "http://localhost:8099"}))
        self.assertTrue(any("target is local" in c for c in d["caveats"]))


class Html(unittest.TestCase):
    TEMPLATE = (SCRIPT.parent.parent / "assets" / "report-template.html").read_text(encoding="utf-8")

    def test_injected_json_is_escaped(self):
        data = results("load", summary=stage("x", 1, 1, 10), title="</script><script>alert(1)</script> & co",
                       notes=["<b>x</b>"])
        page = rr.render_html(data, rr.diagnose(data), self.TEMPLATE)
        tail = page.split("const DATA = ", 1)[1]
        _, end = json.JSONDecoder().raw_decode(tail)
        literal = tail[:end]
        self.assertNotIn("<", literal)
        self.assertNotIn(">", literal)
        self.assertNotIn("&", literal)
        self.assertIn("&lt;/script&gt;", page.split("<title>", 1)[1].split("</title>", 1)[0])
        self.assertEqual(page.count("</script>"), self.TEMPLATE.count("</script>"))

    def test_template_has_no_network_references(self):
        urls = set(re.findall(r"https?://[^\s\"')]+", self.TEMPLATE))
        self.assertLessEqual(urls, {"http://www.w3.org/2000/svg"})
        self.assertNotRegex(self.TEMPLATE, r"<link[^>]+href|<script[^>]+src|@import|fetch\(|XMLHttpRequest")
        self.assertIn("Download PNG", self.TEMPLATE)
        self.assertIn("Download SVG", self.TEMPLATE)


class Cli(unittest.TestCase):
    def run_cli(self, data, args):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "results.json"
            src.write_text(json.dumps(data), encoding="utf-8")
            proc = subprocess.run([sys.executable, "-I", str(SCRIPT), str(src), *args(tmp)],
                                  capture_output=True, text=True)
            out = Path(tmp) / "report.html"
            return proc, out.read_text(encoding="utf-8") if out.exists() else None

    def test_writes_a_report(self):
        data = results("load", summary=stage("x", 10, 20, 200))
        proc, html = self.run_cli(data, lambda tmp: ["--out", str(Path(tmp) / "report.html")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["verdict"], "pass")
        self.assertIn("const DATA", html)
        self.assertIn("Library loans API", html)

    def test_check_writes_nothing(self):
        proc, html = self.run_cli(results("load", summary=stage("x", 10, 20, 200)), lambda tmp: ["--check"])
        self.assertEqual(proc.returncode, 0)
        self.assertIsNone(html)
        self.assertEqual(json.loads(proc.stdout)["written"], [])

    def test_invalid_results_exit_1_and_missing_out_exits_2(self):
        proc, _ = self.run_cli({"schema": "nope"}, lambda tmp: ["--check"])
        self.assertEqual(proc.returncode, 1)
        proc, _ = self.run_cli(results("load", summary=stage("x", 1, 1, 1)), lambda tmp: [])
        self.assertEqual(proc.returncode, 2)

    def test_unreadable_file_exits_2(self):
        proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "/nonexistent/results.json", "--check"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)


class EndToEnd(unittest.TestCase):
    """Parsers -> renderer on the committed fixtures."""

    def test_k6_stress_fixture_finds_the_breaking_point(self):
        fix = ROOT / "tests" / "fixtures" / "perf-k6"
        plan = {"title": "t", "testType": "stress", "model": "open", "slos": SLOS,
                "runs": [{"label": f"{r} req/s", "summary": str(fix / f"stress-r{r}.json"), "targetRate": r}
                         for r in (20, 40, 80, 160, 320)]}
        d = diag(parse_k6.build_results(plan, fix))
        self.assertIn("between 80 req/s and 160 req/s", d["headline"])

    def test_k6_scalability_fixture_is_sublinear(self):
        fix = ROOT / "tests" / "fixtures" / "perf-k6"
        plan = {"title": "t", "testType": "scalability", "model": "open", "slos": SLOS,
                "runs": [{"label": f"{r} req/s", "summary": str(fix / f"scale-r{r}.json"), "targetRate": r}
                         for r in (20, 40, 60, 80, 100)]}
        self.assertEqual(diag(parse_k6.build_results(plan, fix))["curve"], "sub-linear")

    def test_locust_stress_fixture_renders(self):
        fix = ROOT / "tests" / "fixtures" / "perf-locust"
        plan = {"title": "t", "testType": "stress", "slos": SLOS,
                "runs": [{"label": f"{u} users", "csvPrefix": str(fix / f"stress-u{u}"), "users": u} for u in (5, 10, 20)]}
        data = parse_locust.build_results(plan, fix)
        d = diag(data)
        template = (LOCUST / "assets" / "report-template.html").read_text(encoding="utf-8")
        page = rr.render_html(data, d, template)
        self.assertIn("qa-perf-results/1", page)


if __name__ == "__main__":
    unittest.main()
