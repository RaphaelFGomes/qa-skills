"""Tests for skills/perf-ui/scripts/render_perf_report.py (standard library only)."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "perf-ui"
SCRIPT = SKILL / "scripts" / "render_perf_report.py"
TEMPLATE = SKILL / "assets" / "template.html"
COLLECTORS = SKILL / "assets" / "collectors"
SCHEMA_DOC = SKILL / "references" / "measurements-schema.md"
FIXTURES = ROOT / "tests" / "fixtures" / "perf-ui"

sys.path.insert(0, str(SCRIPT.parent))
import render_perf_report as rp  # noqa: E402


def fx(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def run(args, stdin=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True, check=False
    )


def loads(values, key="lcp", **extra):
    return [{key: v, **extra} for v in values]


def doc(target_loads, **top):
    d = {
        "title": "t", "generated_at": "2026-01-15 10:00", "adapter": "chrome-devtools",
        "targets": [{"label": "A", "url": "https://app.example.com/x", "loads": target_loads}],
    }
    d.update(top)
    return d


def metric(model, key, target=0):
    return next(m for m in model["targets"][target]["load"]["metrics"] if m["key"] == key)


class MathTest(unittest.TestCase):
    def test_median_ignores_nulls_and_averages_even_counts(self):
        self.assertEqual(rp.med([5, None, 1, 3]), 3)
        self.assertEqual(rp.med([1, 2, 3, 10]), 2.5)
        self.assertIsNone(rp.med([None, None]))

    def test_status_thresholds(self):
        self.assertEqual(rp.status_of(2500, (2500, 4000)), "pass")
        self.assertEqual(rp.status_of(2501, (2500, 4000)), "warn")
        self.assertEqual(rp.status_of(4001, (2500, 4000)), "fail")
        self.assertEqual(rp.status_of(None, (2500, 4000)), "na")
        self.assertEqual(rp.status_of(5, None), "none")

    def test_default_budgets_are_the_web_vitals_good_and_poor_thresholds(self):
        defaults = {k: d for k, _, _, d in rp.LOAD_METRICS + rp.FLOW_METRICS}
        self.assertEqual(defaults["lcp"], (2500, 4000))
        self.assertEqual(defaults["inp"], (200, 500))
        self.assertEqual(defaults["cls"], (0.1, 0.25))
        self.assertEqual(defaults["fcp"], (1800, 3000))
        self.assertEqual(defaults["ttfb"], (800, 1800))
        self.assertIsNone(defaults["load"])

    def test_glossary_lists_the_same_defaults(self):
        glossary = (SKILL / "references" / "metrics-glossary.md").read_text(encoding="utf-8")
        for needle in ("| 2500 ms | 4000 ms |", "| 200 ms | 500 ms |", "| 0.1 | 0.25 |", "| 1800 ms | 3000 ms |", "| 800 ms | 1800 ms |"):
            self.assertIn(needle, glossary)

    def test_fmt_never_shows_a_missing_value_as_a_number(self):
        self.assertEqual(rp.fmt(None, "ms"), "—")
        self.assertEqual(rp.fmt(None, ""), "—")
        self.assertEqual(rp.fmt(0.118, ""), "0.118")
        self.assertEqual(rp.fmt(1234.4, "ms"), "1,234 ms")
        self.assertEqual(rp.fmt(2214.6, "KB"), "2,215 KB")

    def test_series_flags_the_cold_first_run_and_spread(self):
        s = rp.series([3000, 1000, 1100, 1000, 1050], (2500, 4000))
        self.assertEqual(s["median"], 1050)
        self.assertGreaterEqual(s["first_run_ratio"], rp.COLD_RATIO)
        self.assertGreater(s["spread"], rp.SPREAD_RATIO)
        calm = rp.series([1000, 1010, 990, 1000, 1005], None)
        self.assertLess(calm["first_run_ratio"], rp.COLD_RATIO)
        self.assertLess(calm["spread"], rp.SPREAD_RATIO)

    def test_browser_name(self):
        self.assertEqual(rp.browser_name("Mozilla/5.0 (Macintosh) AppleWebKit/605 Version/27.2 Safari/605"), "Safari 27.2")
        self.assertEqual(rp.browser_name("Mozilla/5.0 AppleWebKit/537 Chrome/159.0 Safari/537"), "Chrome 159")
        self.assertEqual(rp.browser_name("Mozilla/5.0 HeadlessChrome/158.0 Safari/537"), "Chrome (headless)" + " 158")
        self.assertIsNone(rp.browser_name(None))


class ValidationTest(unittest.TestCase):
    def errors(self, d):
        return rp.validate(d)

    def test_fixtures_are_valid(self):
        for name in ("load", "flow", "compare"):
            self.assertEqual(self.errors(fx(name)), [], name)

    def test_required_fields_and_adapter(self):
        d = doc(loads([1, 2, 3]))
        d.pop("title")
        d["adapter"] = "selenium"
        joined = "\n".join(self.errors(d))
        self.assertIn("'title' is required", joined)
        self.assertIn("'adapter' must be one of", joined)
        self.assertEqual(self.errors([]), ["the measurements must be a JSON object"])

    def test_needs_three_runs_for_a_median(self):
        self.assertTrue(any("at least 3" in e for e in self.errors(doc(loads([1, 2])))))

    def test_hidden_page_is_rejected(self):
        d = doc(loads([1, 2, 3]))
        d["targets"][0]["loads"][1]["hidden"] = True
        self.assertTrue(any("page was hidden" in e for e in self.errors(d)))

    def test_negative_or_non_numeric_metrics_are_rejected(self):
        d = doc(loads([1, -5, "fast"]))
        joined = "\n".join(self.errors(d))
        self.assertIn("must be a number >= 0 or null", joined)

    def test_probe_error_and_wrong_step_count(self):
        step = {"result_ms": 100, "api_ms": 0}
        d = doc([])
        d["targets"][0].pop("loads")
        d["targets"][0]["flow"] = {"name": "f", "steps": ["a", "b"], "runs": [[step, step], [step], [step, {"error": "no step armed"}]]}
        joined = "\n".join(self.errors(d))
        self.assertIn("must hold exactly 2 step results", joined)
        self.assertIn("the probe returned an error", joined)

    def test_target_needs_loads_or_flow_and_compare_needs_matching_modes(self):
        d = doc(loads([1, 2, 3]))
        d["targets"].append({"label": "B"})
        joined = "\n".join(self.errors(d))
        self.assertIn("needs 'loads', 'flow', or both", joined)
        d["targets"].append({"label": "C", "loads": loads([1, 2, 3])})
        self.assertIn("one target, or two", "\n".join(self.errors(d)))

    def test_budgets_forms(self):
        errs = []
        b, src = rp.parse_budgets({"lcp": 3000, "load": [2000, 3500], "ttfb": None, "cls": [0.3, 0.1], "nope": 1}, errs)
        self.assertEqual(b["lcp"], (3000, 3000 * rp.WARN_FACTOR))
        self.assertEqual(b["load"], (2000, 3500))
        self.assertIsNone(b["ttfb"])
        self.assertEqual(src["lcp"], "config")
        self.assertEqual(len(errs), 2)  # cls order, unknown key

    def test_invalid_budget_container(self):
        errs = []
        rp.parse_budgets([1], errs)
        self.assertTrue(errs)


class ComputeTest(unittest.TestCase):
    def build(self, d):
        errors = rp.validate(d)
        self.assertEqual(errors, [])
        return rp.build(d)

    def test_null_metric_stays_null_and_is_reported_unsupported(self):
        runs = [{"lcp": None, "cls": None, "load": 1000, "supported": {"lcp": False, "cls": False}} for _ in range(3)]
        model, _ = self.build(doc(runs))
        lcp = metric(model, "lcp")
        self.assertIsNone(lcp["median"])
        self.assertTrue(lcp["unsupported"])
        self.assertEqual(lcp["status"], "na")
        self.assertIn("Largest Contentful Paint", model["targets"][0]["load"]["flags"]["unsupported"])
        self.assertIn("Not available in this browser", " ".join(model["diagnosis"][0]["points"]))

    def test_a_missing_metric_is_never_invented(self):
        model, _ = self.build(doc([{"load": 1000}, {"load": 1100}, {"load": 900}]))
        for key in ("ttfb", "fcp", "lcp", "cls", "dcl", "transfer_kb", "requests"):
            self.assertIsNone(metric(model, key)["median"], key)

    def test_budget_overrides_apply(self):
        d = doc(loads([1600, 1700, 1800]), budgets={"lcp": 1500})
        model, _ = self.build(d)
        self.assertEqual(metric(model, "lcp")["status"], "warn")
        self.assertEqual(metric(model, "lcp")["budget_source"], "config")
        d["budgets"] = {"lcp": None}
        model, _ = self.build(d)
        self.assertEqual(metric(model, "lcp")["status"], "none")

    def test_cold_first_run_and_cold_cache_are_flagged(self):
        runs = [{"load": v, "cached": c} for v, c in [(3200, 0), (1000, 20), (1100, 22), (1000, 21), (1050, 20)]]
        model, _ = self.build(doc(runs))
        flags = model["targets"][0]["load"]["flags"]
        self.assertTrue(flags["first_run_slow"])
        self.assertTrue(flags["cold_cache"])
        text = " ".join(model["diagnosis"][0]["points"])
        self.assertIn("empty cache", text)

    def test_dev_server_markers_warn(self):
        runs = loads([1000, 1100, 1200], key="load", dev_markers=["vite-client"])
        model, warnings = self.build(doc(runs))
        self.assertTrue(any("dev-server markers" in w for w in warnings))
        self.assertIn("hot-reloading dev server", " ".join(model["diagnosis"][0]["points"]))
        self.assertTrue(any("dev-server" in c for c in model["caveats"]))

    def test_landing_on_another_path_warns(self):
        runs = loads([1000, 1100, 1200], key="load", url="https://app.example.com/login?next=%2Fx")
        _, warnings = self.build(doc(runs))
        self.assertTrue(any("ended on /login instead of /x" in w for w in warnings))

    def test_urls_lose_query_strings(self):
        runs = [{"load": 1000, "top": [{"name": "https://app.example.com/a.js?token=SECRET#x", "ms": 5, "type": "script"}]} for _ in range(3)]
        model, _ = self.build(doc(runs))
        page = rp.js_literal(model)
        self.assertNotIn("SECRET", page)

    def test_load_fixture_values(self):
        model, warnings = rp.build(fx("load"))
        self.assertEqual(warnings, [])
        self.assertEqual(metric(model, "lcp")["median"], 2860)
        self.assertEqual(metric(model, "lcp")["status"], "warn")
        self.assertEqual(metric(model, "ttfb")["status"], "pass")
        self.assertEqual(model["mode"], "load")
        self.assertEqual(model["browser"], "Chrome 159")
        self.assertEqual(model["targets"][0]["insights"][0]["name"], "LCPBreakdown")
        self.assertIn("3 of 7 budgeted metrics are outside budget", model["diagnosis"][0]["headline"])
        self.assertEqual(model["diagnosis"][0]["tone"], "warn")

    def test_flow_fixture_values(self):
        model, warnings = rp.build(fx("flow"))
        flow = model["targets"][0]["flow"]
        self.assertEqual(model["mode"], "flow")
        self.assertEqual([s["label"] for s in flow["steps"]], ["Open the cart drawer", "Apply coupon SAVE10", "Remove one item"])
        coupon = flow["steps"][1]
        self.assertEqual(coupon["result"]["median"], 702)
        self.assertEqual(coupon["api_ms"], 466)
        self.assertEqual(coupon["browser_ms"], 702 - 466)
        self.assertEqual(flow["steps"][2]["inconclusive"], 1)
        self.assertTrue(any("never reached its done condition" in w for w in warnings))
        self.assertIn("feels noticeable", model["diagnosis"][0]["headline"])
        self.assertIn("Safari", model["adapter"])
        self.assertTrue(any("No CPU or network throttling" in c for c in model["caveats"]))
        self.assertIn("Cumulative Layout Shift", model["targets"][0]["load"]["flags"]["unsupported"])

    def test_flow_total_is_median_of_run_sums_not_sum_of_medians(self):
        step = lambda ms, api: {"result_ms": ms, "api_ms": api, "latency_ms": 50, "trusted": True}  # noqa: E731
        runs = [[step(100, 0), step(500, 400)], [step(300, 0), step(100, 50)], [step(200, 0), step(300, 200)]]
        d = {"title": "t", "generated_at": "x", "adapter": "playwright",
             "targets": [{"label": "A", "flow": {"name": "F", "steps": ["one", "two"], "runs": runs}}]}
        model, _ = self.build(d)
        flow = model["targets"][0]["flow"]
        self.assertEqual(flow["total"]["median"], 500)  # run sums 600, 400, 500
        self.assertEqual(sum(s["result"]["median"] for s in flow["steps"]), 200 + 300)
        self.assertEqual(flow["inp"]["median"], 50)

    def test_synthetic_input_has_no_latency_and_says_so(self):
        step = {"result_ms": 400, "api_ms": 100, "latency_ms": None, "trusted": False}
        d = {"title": "t", "generated_at": "x", "adapter": "safari",
             "targets": [{"label": "A", "flow": {"name": "F", "steps": ["one"], "runs": [[step], [step], [step]]}}]}
        model, warnings = self.build(d)
        self.assertIsNone(model["targets"][0]["flow"]["inp"]["median"])
        self.assertTrue(any("synthetic input" in w for w in warnings))
        self.assertIn("synthetic input does not produce Event Timing", " ".join(model["diagnosis"][0]["points"]))

    def test_api_versus_browser_split_wording(self):
        def model_for(ms, api):
            step = {"result_ms": ms, "api_ms": api, "latency_ms": 40, "trusted": True}
            d = {"title": "t", "generated_at": "x", "adapter": "playwright",
                 "targets": [{"label": "A", "flow": {"name": "F", "steps": ["one"], "runs": [[step]] * 3}}]}
            return self.build(d)[0]["diagnosis"][0]
        self.assertIn("the back end", " ".join(model_for(500, 450)["points"]))
        self.assertIn("the front end", " ".join(model_for(500, 50)["points"]))
        self.assertIn("evenly", " ".join(model_for(500, 250)["points"]))

    def test_compare_fixture(self):
        model, _ = rp.build(fx("compare"))
        self.assertEqual(model["mode"], "compare")
        rows = {r["label"]: r for r in model["compare"]}
        self.assertEqual(rows["Time to First Byte"]["verdict"], "worse")
        self.assertEqual(rows["Cumulative Layout Shift"]["verdict"], "same")
        self.assertEqual(rows["Largest Contentful Paint"]["within_spread"], False)
        self.assertIn("compared with DEV", model["diagnosis"][0]["headline"])
        self.assertEqual(model["diagnosis"][0]["tone"], "bad")

    def test_compare_marks_noise(self):
        a = rp.series([1000, 1400, 1100, 1300, 1200], None)
        b = rp.series([1250, 1150, 1350, 1050, 1300], None)
        rows = rp.compare_targets({"load": {"metrics": [dict(a, label="LCP", unit="ms")]}},
                                  {"load": {"metrics": [dict(b, label="LCP", unit="ms")]}})
        self.assertTrue(rows[0]["within_spread"])
        block = rp.compare_block([dict(rows[0], verdict="worse", pct=5.0)], "A", "B")
        self.assertEqual(block["tone"], "warn")
        self.assertIn("may be noise", " ".join(block["points"]))


class SchemaDocTest(unittest.TestCase):
    def test_minimal_example_in_the_reference_is_valid(self):
        section = SCHEMA_DOC.read_text(encoding="utf-8").split("## Minimal example", 1)[1]
        d = json.loads(re.search(r"```json\n(.*?)```", section, re.S).group(1))
        self.assertEqual(rp.validate(d), [])
        model, _ = rp.build(d)
        self.assertEqual(metric(model, "lcp")["median"], 890)

    def test_documented_budget_keys_exist(self):
        text = SCHEMA_DOC.read_text(encoding="utf-8")
        for key in rp.METRIC_INFO:
            self.assertIn(f"`{key}`", text, key)


class CollectorTest(unittest.TestCase):
    def test_collectors_are_single_function_expressions(self):
        for name in ("page-load.js", "flow-probe.js"):
            src = (COLLECTORS / name).read_text(encoding="utf-8").strip()
            self.assertRegex(src, r"^(async )?\(\) => \{", name)
            self.assertTrue(src.endswith("}"), name)
            self.assertNotRegex(src, r"https?://", name)  # no network calls, no hard-coded hosts

    def test_page_load_collector_emits_every_key_the_script_reads(self):
        src = (COLLECTORS / "page-load.js").read_text(encoding="utf-8")
        for key in ("ttfb", "fcp", "lcp", "cls", "dcl", "load", "transfer_kb", "requests", "cached",
                    "buffer_full", "top", "supported", "dev_markers", "hidden", "viewport", "ua", "url"):
            self.assertRegex(src, rf"\b{key}\b", key)

    def test_flow_probe_returns_the_fields_the_script_reads(self):
        src = (COLLECTORS / "flow-probe.js").read_text(encoding="utf-8")
        for key in ("result_ms", "latency_ms", "api_ms", "requests", "trusted", "hidden", "timed_out", "no_input"):
            self.assertRegex(src, rf"\b{key}\b", key)


class HtmlTest(unittest.TestCase):
    def test_injected_json_is_escaped(self):
        d = doc(loads([1, 2, 3]), title="</script><img src=x onerror=alert(1)>", notes=["<b>&</b>"])
        model, _ = rp.build(d)
        page = rp.render_html(model, TEMPLATE.read_text(encoding="utf-8"))
        self.assertNotIn("</script><img", page)
        self.assertIn("\\u003c/script\\u003e", page)
        self.assertIn("&lt;/script&gt;&lt;img", page)

    def test_template_is_offline_and_offers_exports(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(template.count("{{DATA_JSON}}"), 1)
        for pattern in (r"<link\b", r"<script[^>]+src=", r"@import", r"url\(\s*['\"]?https?:", r"\bfetch\(", r"XMLHttpRequest"):
            self.assertIsNone(re.search(pattern, template), pattern)
        urls = {u for u in re.findall(r"https?://[^\s'\"<)]+", template) if "w3.org" not in u}
        self.assertEqual(urls, set())
        self.assertIn("Download PNG", template)
        self.assertIn("Download SVG", template)

    def test_missing_placeholder_is_an_error(self):
        model, _ = rp.build(doc(loads([1, 2, 3])))
        with self.assertRaises(ValueError):
            rp.render_html(model, "<html></html>")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_summarises_and_writes_nothing(self):
        r = run([str(FIXTURES / "load.json"), "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["written"], [])
        lcp = next(m for m in out["targets"][0]["metrics"] if m["key"] == "lcp")
        self.assertEqual((lcp["display"], lcp["budget"], lcp["status"]), ("2,860 ms", "2,500 ms", "warn"))

    def test_writes_the_report_where_asked(self):
        out = self.dir / "reports" / "perf-ui-2026-12-08.html"
        for name in ("load", "flow", "compare"):
            r = run([str(FIXTURES / f"{name}.json"), "--out", str(out)])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["written"], [str(out)])
            page = out.read_text(encoding="utf-8")
            self.assertIn("const DATA", page)
            self.assertNotIn("{{", page)

    def test_null_metrics_render_as_dash_in_the_summary(self):
        r = run([str(FIXTURES / "flow.json"), "--check"])
        cls = next(m for m in json.loads(r.stdout)["targets"][0]["metrics"] if m["key"] == "cls")
        self.assertEqual((cls["display"], cls["status"]), ("—", "na"))

    def test_stdin_needs_out(self):
        text = (FIXTURES / "load.json").read_text(encoding="utf-8")
        self.assertEqual(run(["-"], stdin=text).returncode, 2)
        self.assertEqual(run(["-", "--check"], stdin=text).returncode, 0)

    def test_validation_errors_exit_1_with_messages_on_stderr(self):
        bad = fx("load")
        bad["targets"][0]["loads"][0]["hidden"] = True
        path = self.dir / "bad.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        r = run([str(path), "--check"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("page was hidden", r.stderr)
        self.assertFalse(json.loads(r.stdout)["ok"])

    def test_bad_json_exits_1_and_missing_file_exits_2(self):
        path = self.dir / "broken.json"
        path.write_text("{oops", encoding="utf-8")
        self.assertEqual(run([str(path), "--check"]).returncode, 1)
        self.assertEqual(run([str(self.dir / "none.json"), "--check"]).returncode, 2)

    def test_unwritable_output_exits_2(self):
        blocker = self.dir / "file"
        blocker.write_text("x", encoding="utf-8")
        r = run([str(FIXTURES / "load.json"), "--out", str(blocker / "sub" / "r.html")])
        self.assertEqual(r.returncode, 2)

    def test_output_is_deterministic(self):
        a, b = self.dir / "a.html", self.dir / "b.html"
        run([str(FIXTURES / "flow.json"), "--out", str(a)])
        run([str(FIXTURES / "flow.json"), "--out", str(b)])
        self.assertEqual(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
