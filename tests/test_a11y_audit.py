"""Tests for skills/a11y-audit: render_a11y_report.py, its references and its collectors (standard library only)."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "a11y-audit"
SCRIPT = SKILL / "scripts" / "render_a11y_report.py"
TEMPLATE = SKILL / "assets" / "template.html"
COLLECTORS = SKILL / "assets" / "collectors"
REFS = SKILL / "references"
FIXTURES = ROOT / "tests" / "fixtures" / "a11y-audit"

sys.path.insert(0, str(SCRIPT.parent))
import render_a11y_report as ra  # noqa: E402


def fixture():
    d = json.loads((FIXTURES / "audit.json").read_text(encoding="utf-8"))
    errors = ra.resolve_files(d, FIXTURES)
    assert not errors, errors
    return d


def run(args, stdin=None, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                          check=False, cwd=cwd)


def res(rule, outcome, nodes=(), count=None):
    nodes = list(nodes)
    return {"rule": rule, "outcome": outcome, "count": len(nodes) if count is None else count, "nodes": nodes}


def node(selector, snippet=None, **extra):
    return dict({"selector": selector, "snippet": snippet or f"<div id=\"{selector.lstrip('#')}\">"}, **extra)


def target(name, results, **extra):
    url = "https://app.example.com/" + name.lower()
    t = {"name": name, "url": url, "scan": {"collector": "a11y-scan", "version": 1, "url": url, "title": name, "hidden": False,
                                             "viewport": {"w": 1280, "h": 800}, "errors": [], "results": results}}
    t.update(extra)
    return t


def doc(*targets, **top):
    d = {"title": "t", "generated_at": "2026-12-30 10:00:00", "adapter": "playwright", "level": "AA",
         "targets": list(targets) or [target("A", [])]}
    d.update(top)
    return d


def stop(selector, y=0, **extra):
    return dict({"is_body": False, "selector": selector, "snippet": f"<a id=\"{selector.lstrip('#')}\">", "rect": {"x": 0, "y": y, "w": 10, "h": 10},
                 "indicator": True, "obscured": False}, **extra)


BODY = {"is_body": True, "selector": None}


def groups(model, rule, outcome="fail", scope=None):
    pool = model["issues"] if outcome == "fail" else model["reviews"]
    return [g for g in pool if g["rule"] == rule and (scope is None or g["scope"] == scope)]


class ValidationTest(unittest.TestCase):
    def test_fixture_is_valid(self):
        self.assertEqual(ra.validate(fixture()), [])

    def test_required_fields_level_adapter_and_date(self):
        for change, expected in (({"title": ""}, "`title`"), ({"level": "AAA"}, "`level`"), ({"adapter": "selenium"}, "`adapter`"),
                                 ({"generated_at": "yesterday"}, "`generated_at`"), ({"targets": []}, "`targets`")):
            errors = ra.validate(doc(**change))
            self.assertTrue(any(expected in e for e in errors), (change, errors))

    def test_hidden_page_is_rejected(self):
        d = doc()
        d["targets"][0]["scan"]["hidden"] = True
        self.assertTrue(any("hidden" in e for e in ra.validate(d)))

    def test_missing_scan_duplicate_names_and_bad_outcome(self):
        t = target("A", [res("label", "maybe")])
        no_scan = {"name": "A", "url": "https://app.example.com/b"}
        errors = ra.validate(doc(t, no_scan))
        self.assertTrue(any("used twice" in e for e in errors), errors)
        self.assertTrue(any("`outcome`" in e for e in errors), errors)
        self.assertTrue(any("`scan` is missing" in e for e in ra.validate(doc({"name": "B", "url": "u"}))))

    def test_exceptions_need_rule_reason_and_a_date(self):
        errors = ra.validate(doc(exceptions=[{"rule": "label"}, {"rule": "label", "reason": "r", "until": "31/03/2027"}]))
        self.assertTrue(any("`reason`" in e for e in errors), errors)
        self.assertTrue(any("`until`" in e for e in errors), errors)

    def test_result_files_are_read_and_missing_ones_are_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            scan = target("A", [res("label", "fail", [node("#q")])])["scan"]
            Path(tmp, "a.txt").write_text("The script returned:\n```json\n" + json.dumps(scan) + "\n```\n", encoding="utf-8")
            d = doc(dict(target("A", []), scan="a.txt"), dict(target("B", []), scan=str(Path(tmp, "none.json"))))
            errors = ra.resolve_files(d, Path(tmp))
            self.assertEqual(d["targets"][0]["scan"]["results"][0]["rule"], "label")
            self.assertEqual(len(errors), 1)
            self.assertIn("none.json", errors[0])


class ComputeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.warnings = ra.build(fixture())

    def test_fixture_totals(self):
        t = self.model["totals"]
        self.assertEqual((t["issues"], t["instances"], t["review"], t["site_wide"], t["accepted"], t["lighthouse_other"]),
                         (8, 11, 8, 2, 1, 1))
        self.assertEqual(t["by_impact"], {"critical": 4, "serious": 4, "moderate": 0, "minor": 0})

    def test_headline_counts_distinct_issues_by_impact(self):
        hl = self.model["headline"]
        self.assertEqual(hl["text"], "8 accessibility issues found on 3 pages and states: 4 critical, 4 serious.")
        self.assertEqual(hl["tone"], "bad")
        self.assertTrue(2 <= len(hl["points"]) <= 4)
        self.assertIn("not a conformance claim", hl["points"][-1])

    def test_an_issue_on_several_targets_is_listed_once(self):
        menu = groups(self.model, "button-name", scope="site-wide")
        self.assertEqual(len(menu), 1)
        self.assertEqual(menu[0]["count"], 1)
        self.assertEqual(menu[0]["targets"], ["Catalogue", "Loan details", "Loan details, renew dialog open"])
        self.assertEqual(groups(self.model, "button-name"), menu)
        footer = groups(self.model, "color-contrast", scope="site-wide")[0]
        self.assertEqual(footer["targets"], ["Catalogue", "Loan details"])
        own = groups(self.model, "color-contrast", scope="Catalogue")[0]
        self.assertEqual([n["selector"] for n in own["nodes"]], ["#hint"])
        self.assertEqual(self.model["issues"][0]["scope"], "site-wide")

    def test_per_target_counts_keep_site_wide_occurrences(self):
        per = {t["name"]: (t["issues"], t["review"]) for t in self.model["targets"]}
        self.assertEqual(per, {"Catalogue": (4, 4), "Loan details": (5, 3), "Loan details, renew dialog open": (2, 1)})

    def test_accepted_exception_is_listed_apart_and_never_clean(self):
        self.assertEqual([(a["rule"], a["selectors"], a["target"]) for a in self.model["accepted"]],
                         [("target-size", ["#page-2"], "Catalogue")])
        self.assertEqual(groups(self.model, "target-size"), [])
        status = {r["num"]: r["status"] for r in self.model["sc"]}
        self.assertEqual(status["2.5.8"], "accepted")

    def test_expired_exception_reports_the_issue_again(self):
        self.assertIn("#hero-title", [n["selector"] for g in groups(self.model, "color-contrast", "review") for n in g["nodes"]])
        self.assertTrue(any("expired on 2026-12-01" in w for w in self.warnings), self.warnings)
        self.assertTrue(any("link-name (Catalogue) matched nothing" in w for w in self.warnings), self.warnings)

    def test_lighthouse_merges_without_double_counting(self):
        alt = groups(self.model, "image-alt", scope="Catalogue")[0]
        self.assertEqual((alt["count"], alt["lighthouse"]), (1, 1))
        self.assertEqual([o["id"] for o in self.model["lighthouse_other"]], ["list"])
        self.assertEqual(self.model["targets"][0]["lighthouse_score"], 82)

    def test_lighthouse_adds_what_the_scan_did_not_fail(self):
        lh = {"score": 90, "audits": [{"id": "image-alt", "title": "x", "nodes": [node("img.a"), node("img.b")]}]}
        model, _ = ra.build(doc(target("A", [res("image-alt", "pass", count=3)], lighthouse=lh)))
        g = groups(model, "image-alt")[0]
        self.assertEqual(g["count"], 2)
        self.assertEqual({n["source"] for n in g["nodes"]}, {"lighthouse"})

    def test_keyboard_walk_findings(self):
        def sels(rule, outcome, scope):
            return [n["selector"] for g in groups(self.model, rule, outcome, scope) for n in g["nodes"]]
        self.assertEqual(sels("focus-order", "review", "Loan details"), ["#return"])
        self.assertEqual(sels("keyboard-unreachable", "review", "Loan details"), ["body > footer > a"])
        self.assertEqual(groups(self.model, "focus-visible", "review", "Loan details")[0]["count"], 1)  # scan and walk agree
        self.assertEqual(sels("keyboard-trap", "review", "Loan details, renew dialog open"), ["#confirm"])
        self.assertEqual(groups(self.model, "keyboard-trap"), [])

    def test_trap_that_escape_does_not_release_is_a_fail(self):
        d = fixture()
        d["targets"][2]["keyboard"]["escape_released"] = []
        model, _ = ra.build(d)
        self.assertEqual(groups(model, "keyboard-trap")[0]["impact"], "critical")

    def test_one_focusable_element_is_not_a_trap(self):
        kb = {"install": {"focusables": ["#only"]}, "stops": [stop("#only"), stop("#only"), stop("#only")], "completed": False}
        model, _ = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual(groups(model, "keyboard-trap"), [])

    def test_walk_marked_complete_without_coming_back_is_not_trusted(self):
        kb = {"install": {"focusables": ["#a", "#b", "#c"]}, "stops": [stop("#a"), stop("#b")], "completed": True}
        model, warnings = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual(groups(model, "keyboard-unreachable", "review"), [])
        self.assertTrue(any("never came back" in w for w in warnings))
        kb["stops"].append(BODY)
        model, warnings = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual([n["selector"] for n in groups(model, "keyboard-unreachable", "review")[0]["nodes"]], ["#c"])

    def test_walk_that_began_mid_page_goes_past_the_end_back_to_its_first_stop(self):
        # a state's click left focus on #b, so the first Tab lands on #c: the end of the page is not the end of the walk
        kb = {"install": {"focusables": ["#a", "#b", "#c", "#d"]}, "stops": [stop("#c"), stop("#d"), BODY], "completed": True}
        model, warnings = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual(groups(model, "keyboard-unreachable", "review"), [])  # #a and #b were never judged unreachable
        self.assertTrue(any("never came back" in w for w in warnings))
        kb["stops"] += [stop("#a"), stop("#b"), stop("#c")]
        model, warnings = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual(groups(model, "keyboard-unreachable", "review"), [])
        self.assertFalse(any("never came back" in w for w in warnings))
        kb["stops"] = [stop("#c"), BODY, stop("#a"), stop("#b"), stop("#c")]  # all the way round, without #d
        model, _ = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual([n["selector"] for n in groups(model, "keyboard-unreachable", "review")[0]["nodes"]], ["#d"])

    def test_wrap_to_the_top_of_the_page_is_not_a_focus_order_jump(self):
        # a browser that wraps without leaving the page: from the bottom back to the first focusable element
        stops = [stop("#c", 900), stop("#d", 1800), stop("#a", 0), stop("#b", 50), stop("#c", 900)]
        kb = {"install": {"focusables": ["#a", "#b", "#c", "#d"], "viewport": {"w": 1280, "h": 800}}, "stops": stops, "completed": True}
        model, _ = ra.build(doc(target("A", [], keyboard=kb)))
        self.assertEqual(groups(model, "focus-order", "review"), [])
        self.assertEqual(groups(model, "keyboard-unreachable", "review"), [])

    def test_reflow_fail_review_and_wrong_width(self):
        self.assertEqual(groups(self.model, "reflow", scope="Loan details")[0]["nodes"][0]["selector"], "#loan-card")
        self.assertEqual(groups(self.model, "reflow", "review", "Catalogue")[0]["nodes"][0]["selector"], "#results-table")
        wide = {"width": 500, "overflow": True, "offenders": [{"selector": "#x", "two_d": False}]}
        model, warnings = ra.build(doc(target("A", [], reflow=wide)))
        self.assertEqual(groups(model, "reflow"), [])
        self.assertTrue(any("500 px" in w for w in warnings))
        self.assertEqual({r["num"]: r["status"] for r in model["sc"]}["1.4.10"], "not_run")

    def test_warnings_for_errors_unknown_rules_and_redirects(self):
        self.assertTrue(any("pointer-only failed to run" in w for w in self.warnings))
        t = target("A", [res("made-up", "fail", [node("#x")])])
        t["scan"]["url"] = "https://app.example.com/login?next=/a"
        model, warnings = ra.build(doc(t))
        self.assertTrue(any("'made-up'" in w for w in warnings))
        self.assertTrue(any("/login" in w for w in warnings))
        self.assertEqual(model["totals"]["issues"], 0)

    def test_review_findings_never_count_as_issues(self):
        model, _ = ra.build(doc(target("A", [res("label", "review", [node("#q", why="placeholder-only")])])))
        self.assertEqual(model["totals"]["issues"], 0)
        self.assertEqual(model["headline"]["tone"], "warn")
        self.assertEqual(model["reviews"][0]["nodes"][0]["why"], ra.WHY["placeholder-only"])


class LevelTest(unittest.TestCase):
    def test_aa_statuses(self):
        model, _ = ra.build(fixture())
        self.assertEqual(model["sc_total"], 55)
        self.assertEqual(model["sc_counts"], {"fail": 7, "accepted": 1, "review": 4, "clean": 7, "not_run": 0, "manual": 36})
        status = {r["num"]: r["status"] for r in model["sc"]}
        self.assertEqual((status["1.1.1"], status["2.1.2"], status["2.4.11"], status["1.2.2"]), ("fail", "review", "clean", "manual"))
        self.assertEqual(len(model["manual"]), 36)

    def test_level_a_drops_aa_rules_and_criteria(self):
        d = fixture()
        d["level"] = "A"
        model, warnings = ra.build(d)
        self.assertEqual(model["sc_total"], 31)
        self.assertEqual({r["level"] for r in model["sc"]}, {"A"})
        self.assertEqual(model["totals"]["hidden_by_level"], 8)
        aa_only = {"color-contrast", "meta-viewport", "reflow", "target-size", "focus-visible", "focus-obscured"}
        self.assertFalse(aa_only & {g["rule"] for g in model["issues"] + model["reviews"]})
        self.assertEqual((model["totals"]["issues"], model["totals"]["accepted"]), (5, 0))
        self.assertFalse(any("target-size" in w or "color-contrast" in w for w in warnings), warnings)
        self.assertTrue(any("level AA criteria" in c for c in model["caveats"]))

    def test_rules_that_did_not_run_are_not_run_not_clean(self):
        model, _ = ra.build(doc(target("A", [res("bypass", "pass", count=1)])))
        status = {r["num"]: r["status"] for r in model["sc"]}
        self.assertEqual((status["2.4.1"], status["2.1.2"], status["1.4.3"]), ("clean", "not_run", "not_run"))
        self.assertTrue(any("No keyboard walk" in c for c in model["caveats"]))


class ReferenceSyncTest(unittest.TestCase):
    def test_wcag_map_rules_table_matches_the_script(self):
        text = (REFS / "wcag-map.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| `([a-z-]+)` \| ([^|]+?) \| (critical|serious|moderate|minor) \|", text, re.M)
        documented = {rid: ([] if sc == "best practice" else [s.strip() for s in sc.split(",")], impact) for rid, sc, impact in rows}
        self.assertEqual(documented, {rid: (info["sc"], info["impact"]) for rid, info in ra.RULES.items()})

    def test_wcag_map_criteria_table_matches_the_script(self):
        text = (REFS / "wcag-map.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (\d\.\d+\.\d+) \| ([^|]+?) \| (A|AA) \| ([^|]+?) \|$", text, re.M)
        documented = {num: (name, level, re.findall(r"`([a-z-]+)`", rules)) for num, name, level, rules in rows}
        expected = {num: (name, level, [r for r, i in ra.RULES.items() if num in i["sc"]]) for num, name, level, _ in ra.SC}
        self.assertEqual(documented, expected)

    def test_criteria_are_wcag_22_levels_a_and_aa(self):
        nums = [s[0] for s in ra.SC]
        self.assertEqual(len(nums), len(set(nums)))
        self.assertEqual(sum(1 for s in ra.SC if s[2] == "A"), 31)
        self.assertEqual(sum(1 for s in ra.SC if s[2] == "AA"), 24)
        self.assertNotIn("4.1.1", nums)  # Parsing: obsolete and removed in WCAG 2.2
        for new in ("2.4.11", "2.5.7", "2.5.8", "3.2.6", "3.3.7", "3.3.8"):
            self.assertIn(new, nums)
        for rule in ra.RULES.values():
            self.assertTrue(set(rule["sc"]) <= set(nums))

    def test_manual_checks_cover_every_criterion(self):
        text = (REFS / "manual-checks.md").read_text(encoding="utf-8")
        for num, name, _, _ in ra.SC:
            self.assertIn(f"**{num} {name}**", text)

    def test_schema_example_shape_is_valid(self):
        text = (REFS / "audit-schema.md").read_text(encoding="utf-8")
        d = json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))
        with tempfile.TemporaryDirectory() as tmp:
            d["targets"][0]["scan"] = str(Path(tmp, "scan.json"))
            Path(tmp, "scan.json").write_text(json.dumps(target("Cart", [])["scan"]), encoding="utf-8")
            self.assertEqual(ra.resolve_files(d, Path(tmp)), [])
        self.assertEqual(ra.validate(d), [])
        ra.build(d)


class CollectorTest(unittest.TestCase):
    NAMES = ("a11y-scan.js", "reflow-probe.js", "focus-probe.js")

    def src(self, name):
        return (COLLECTORS / name).read_text(encoding="utf-8")

    def test_collectors_are_single_function_expressions_without_network_or_writes(self):
        for name in self.NAMES:
            src = self.src(name).strip()
            self.assertRegex(src, r"^\(\) => \{", name)
            self.assertTrue(src.endswith("}"), name)
            for pattern in (r"https?://", r"\bfetch\(", r"XMLHttpRequest", r"sendBeacon", r"WebSocket", r"localStorage",
                            r"sessionStorage", r"document\.cookie", r"\.innerHTML\s*=", r"\beval\(", r"new Function"):
                self.assertNotRegex(src, pattern, f"{name}: {pattern}")

    def test_scan_rule_ids_and_reason_codes_are_known_to_the_script(self):
        src = self.src("a11y-scan.js")
        ids = set(re.findall(r"\b(?:run|named|rule)\('([a-z-]+)'", src))
        self.assertGreaterEqual(len(ids), 20)
        self.assertTrue(ids <= set(ra.RULES), ids - set(ra.RULES))
        codes = ("no-alt", "no-name", "placeholder-only", "bg-image", "bg-scheme", "opacity", "text-shadow", "no-title", "no-lang",
                 "zoom-disabled", "max-scale", "hidden-focusable", "abstract-role", "unknown-role", "missing-id", "duplicate-id",
                 "no-bypass", "too-close", "positive-tabindex", "no-h1", "skipped-level", "autoplay-sound", "pointer-cursor",
                 "no-focus-change", "covered", "offscreen")
        for code in codes:
            self.assertIn(f"'{code}'", src, code)
            self.assertIn(code, ra.WHY, code)

    def test_scan_returns_the_keys_the_script_reads(self):
        src = self.src("a11y-scan.js")
        for key in ("collector", "version", "url", "title", "viewport", "ua", "hidden", "truncated", "focus_checked", "errors",
                    "results", "outcome", "count", "nodes", "selector", "snippet", "ratio", "required", "font_px", "near"):
            self.assertRegex(src, rf"\b{key}\b", key)

    def test_probes_return_the_keys_the_script_reads(self):
        reflow, focus = self.src("reflow-probe.js"), self.src("focus-probe.js")
        for key in ("probe", "width", "overflow", "offenders", "two_d", "right", "hidden", "scroll_width"):
            self.assertRegex(reflow, rf"\b{key}\b", key)
        for key in ("focusables", "is_body", "selector", "snippet", "rect", "indicator", "obscured", "obscured_by", "role", "hidden", "viewport"):
            self.assertRegex(focus, rf"\b{key}\b", key)
        self.assertIn("window.__a11yFocus", focus)

    def test_collectors_build_selectors_the_same_way(self):
        # one element, one selector across the report: it matches the scan's findings and the walk's by selector
        def sel_function(name):
            m = re.search(r"^( *)const sel = e => \{.*?^\1\};$", self.src(name), re.M | re.S)
            self.assertIsNotNone(m, name)
            return [line.strip() for line in m.group(0).splitlines()]
        first = sel_function(self.NAMES[0])
        for name in self.NAMES[1:]:
            self.assertEqual(sel_function(name), first, name)


class HtmlTest(unittest.TestCase):
    def test_injected_json_is_escaped(self):
        d = fixture()
        d["title"] = "</script><img src=x onerror=alert(1)>"
        model, _ = ra.build(d)
        page = ra.render_html(model, TEMPLATE.read_text(encoding="utf-8"))
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertNotIn("</script><img", page)
        self.assertIn("\\u003c/script\\u003e", page)
        self.assertIn("<title>&lt;/script&gt;&lt;img", page)
        self.assertEqual(page.count("</script>"), 1)

    def test_template_is_offline_safe_and_offers_exports(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(template.count("{{DATA_JSON}}"), 1)
        for pattern in (r"<link\b", r"<script[^>]+src=", r"@import", r"url\(\s*['\"]?https?:", r"\bfetch\(", r"XMLHttpRequest", r"innerHTML"):
            self.assertIsNone(re.search(pattern, template), pattern)
        urls = {u for u in re.findall(r"https?://[^\s'\"<)]+", template) if "w3.org" not in u}
        self.assertEqual(urls, set())
        for text in ("Download PNG", "Download SVG", '<html lang="en">', "Table view of the chart"):
            self.assertIn(text, template)

    def test_missing_placeholder_is_an_error(self):
        model, _ = ra.build(doc())
        with self.assertRaises(ValueError):
            ra.render_html(model, "<html></html>")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def inline(self):
        path = self.dir / "audit.json"
        path.write_text(json.dumps(fixture()), encoding="utf-8")
        return path

    def test_check_summarises_and_writes_nothing(self):
        before = sorted(p.name for p in FIXTURES.iterdir())
        r = run([str(FIXTURES / "audit.json"), "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["written"], [])
        self.assertEqual((out["issues"], out["review"], out["site_wide"]), (8, 8, 2))
        self.assertEqual(out["top_issues"][0]["scope"], "site-wide")
        self.assertEqual(len(out["needs_human"]), 36)
        self.assertIn("warning:", r.stderr)
        self.assertEqual(sorted(p.name for p in FIXTURES.iterdir()), before)

    def test_writes_the_report_and_the_bundle(self):
        out, bundle = self.dir / "reports" / "a11y-audit-2026-12-30.html", self.dir / "reports" / "a11y-audit-2026-12-30.json"
        r = run([str(FIXTURES / "audit.json"), "--out", str(out), "--bundle", str(bundle)])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["written"], [str(out), str(bundle)])
        page = out.read_text(encoding="utf-8")
        self.assertIn("const DATA", page)
        self.assertNotIn("{{", page)
        self.assertIsInstance(json.loads(bundle.read_text(encoding="utf-8"))["targets"][0]["scan"], dict)

    def test_bundle_cannot_be_combined_with_check(self):
        self.assertEqual(run([str(FIXTURES / "audit.json"), "--check", "--bundle", str(self.dir / "x.json")]).returncode, 2)
        self.assertFalse((self.dir / "x.json").exists())

    def test_stdin_needs_out(self):
        text = self.inline().read_text(encoding="utf-8")
        self.assertEqual(run(["-"], stdin=text).returncode, 2)
        self.assertEqual(run(["-", "--check"], stdin=text).returncode, 0)

    def test_validation_errors_exit_1_with_messages_on_stderr(self):
        bad = fixture()
        bad["targets"][1]["scan"]["hidden"] = True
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
        self.assertEqual(run([str(self.inline()), "--out", str(blocker / "sub" / "r.html")]).returncode, 2)

    def test_output_is_deterministic(self):
        a, b = self.dir / "a.html", self.dir / "b.html"
        run([str(FIXTURES / "audit.json"), "--out", str(a)])
        run([str(self.inline()), "--out", str(b)])
        self.assertEqual(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
