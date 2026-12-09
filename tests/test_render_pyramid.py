"""Tests for skills/test-pyramid/scripts/render_pyramid.py (standard library only)."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "test-pyramid"
SCRIPT = SKILL / "scripts" / "render_pyramid.py"
TEMPLATE = SKILL / "assets" / "template.html"
SCHEMA_DOC = SKILL / "references" / "inventory-schema.md"
FIXTURE = ROOT / "tests" / "fixtures" / "test-pyramid" / "library-inventory.json"

sys.path.insert(0, str(SCRIPT.parent))
import render_pyramid as rp  # noqa: E402


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def run(args, stdin=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True, check=False
    )


def compute(inv):
    valid, problems = rp.validate(inv)
    assert not problems.errors, problems.errors
    return rp.compute(valid)


def mini(tests, features=("Loans",), **extra):
    inv = {"features": [{"name": n} for n in features], "tests": tests}
    inv.update(extra)
    return inv


def t(layer, cases, feature="Loans", **kw):
    return {"file": f"{layer}-{cases}-{feature}.test", "feature": feature, "layer": layer, "cases": cases, **kw}


class ClassifyTest(unittest.TestCase):
    def shape(self, u, a, e, **kw):
        return rp.classify({"unit": u, "api": a, "e2e": e}, **kw)

    def test_ordered_rules(self):
        self.assertEqual(self.shape(0, 0, 0), "untested")
        self.assertEqual(self.shape(0, 0, 0, unknown=2), "unclassified")
        self.assertEqual(self.shape(0, 0, 7), "hollow")
        self.assertEqual(self.shape(2, 0, 14), "inverted")
        self.assertEqual(self.shape(5, 1, 5), "top-heavy")
        self.assertEqual(self.shape(12, 15, 4), "diamond")
        self.assertEqual(self.shape(46, 21, 9, redundancy=1), "redundant")
        self.assertEqual(self.shape(41, 9, 4), "healthy")

    def test_unit_only_is_healthy(self):
        self.assertEqual(self.shape(64, 0, 0), "healthy")

    def test_top_heavy_threshold_is_configurable(self):
        self.assertEqual(self.shape(10, 0, 6), "healthy")  # 37.5% E2E
        self.assertEqual(self.shape(10, 0, 6, top_heavy=30), "top-heavy")

    def test_equal_unit_and_e2e_is_not_inverted(self):
        self.assertNotEqual(self.shape(5, 5, 5), "inverted")

    def test_percents_add_up_to_100(self):
        for counts in ({"unit": 1, "api": 1, "e2e": 1}, {"unit": 18, "api": 6, "e2e": 72}, {"unit": 7, "api": 0, "e2e": 0}):
            self.assertEqual(sum(rp.percents(counts).values()), 100)
        self.assertEqual(rp.percents({"unit": 0, "api": 0, "e2e": 0}), {"unit": 0, "api": 0, "e2e": 0})


class FixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.warnings = compute(load_fixture())
        cls.features = {f["name"]: f for f in cls.model["features"]}

    def test_expected_shapes(self):
        expected = {
            "Member profile": "untested",
            "Fines": "hollow",
            "Catalog search": "inverted",
            "Reservations": "inverted",
            "Notifications": "top-heavy",
            "Password reset": "diamond",
            "Loans": "redundant",
            "Shared UI and utilities": "healthy",
        }
        self.assertEqual({k: v["shape"] for k, v in self.features.items()}, expected)

    def test_skipped_tests_are_not_counted(self):
        res = self.features["Reservations"]
        self.assertEqual(res["counts"], {"unit": 3, "api": 2, "e2e": 11})
        self.assertEqual(res["skipped"], 14)
        ids = [f["id"] for f in res["flags"]]
        self.assertIn("skipped", ids)
        self.assertIn("focused", ids)

    def test_unknown_and_unattributed_are_reported(self):
        catalog = self.features["Catalog search"]
        self.assertEqual(catalog["unknown"], 2)
        un = self.model["unattributed"]
        self.assertEqual(un["total"], 5)
        self.assertEqual(sum(self.model["portfolio"]["counts"].values()) + self.model["portfolio"]["unknown"],
                         sum(sum(f["counts"].values()) + f["unknown"] for f in self.model["features"]) + un["total"])

    def test_shared_feature_never_sets_the_verdict(self):
        inv = mini([t("unit", 9, "Utils")], features=("Utils",))
        inv["features"][0]["kind"] = "shared"
        model, _ = compute(inv)
        self.assertEqual(model["verdict"]["light"], "grey")  # nothing scored
        self.assertEqual(model["features"][0]["shape"], "healthy")

    def test_headline_names_the_worst_features(self):
        head = self.model["verdict"]["headline"]
        self.assertEqual(self.model["verdict"]["light"], "red")
        self.assertIn("Fines is hollow", head)
        self.assertIn("Catalog search and Reservations are inverted", head)

    def test_permutation_share_and_flags(self):
        catalog = self.features["Catalog search"]
        texts = " ".join(fl["text"] for fl in catalog["flags"])
        self.assertIn("89% of its E2E", texts)
        self.assertIn("not placed in a layer", texts)
        fines = " ".join(fl["text"] for fl in self.features["Fines"]["flags"])
        self.assertIn("checked only in E2E", fines)

    def test_critical_features_sort_first_among_equals(self):
        order = [f["name"] for f in self.model["features"]]
        self.assertLess(order.index("Fines"), order.index("Catalog search"))  # hollow before inverted
        self.assertEqual(order[-1], "Shared UI and utilities")

    def test_skipped_column_shown_when_skips_are_material(self):
        self.assertTrue(self.model["show_skipped_column"])

    def test_rebalancing_is_sorted_by_priority(self):
        inv = load_fixture()
        inv["rebalancing"].reverse()
        model, _ = compute(inv)
        self.assertEqual([r["priority"] for r in model["rebalancing"]], [1, 2, 3, 4, 5])


class ComputeEdgeTest(unittest.TestCase):
    def test_file_counting_unit(self):
        inv = mini([
            {"file": "a.test", "feature": "Loans", "layer": "unit"},
            {"file": "b.test", "feature": "Loans", "layer": "unit"},
            {"file": "c.test", "feature": "Loans", "layer": "e2e", "cases": 0, "skipped": 4},
        ], counting_unit="file")
        model, _ = compute(inv)
        f = model["features"][0]
        self.assertEqual(f["counts"], {"unit": 2, "api": 0, "e2e": 0})
        self.assertEqual(f["skipped"], 1)

    def test_fully_skipped_feature_is_untested_with_a_reason(self):
        inv = mini([t("e2e", 0, skipped=9)])
        model, _ = compute(inv)
        f = model["features"][0]
        self.assertEqual(f["shape"], "untested")
        self.assertIn("skipped", f["gloss"])

    def test_baseline_reports_a_shape_change(self):
        inv = mini([t("unit", 20), t("e2e", 2)])
        inv["features"][0]["baseline"] = {"unit": 2, "api": 0, "e2e": 10}
        model, _ = compute(inv)
        self.assertEqual(model["features"][0]["shape"], "healthy")
        self.assertEqual(model["features"][0]["baseline"]["shape"], "inverted")
        self.assertTrue(model["verdict"]["changes"])

    def test_unattributed_share_warns(self):
        inv = mini([t("unit", 5), t("unit", 5, feature=None)])
        _, warnings = compute(inv)
        self.assertTrue(any("unattributed" in w for w in warnings))

    def test_permutation_larger_than_feature_e2e_warns(self):
        inv = mini([t("unit", 5), t("e2e", 2)])
        inv["findings"] = {"permutations": [{"feature": "Loans", "spec": "x.spec", "cases": 9}]}
        _, warnings = compute(inv)
        self.assertTrue(any("only 2 active E2E" in w for w in warnings))

    def test_empty_inventory_is_valid(self):
        model, _ = compute({"features": [], "tests": []})
        self.assertEqual(model["verdict"]["light"], "grey")


class ValidationTest(unittest.TestCase):
    def errors(self, inv):
        return rp.validate(inv)[1].errors

    def test_unknown_feature_gets_a_suggestion(self):
        errs = self.errors(mini([t("unit", 1, feature="Loan")]))
        self.assertTrue(any("did you mean 'Loans'" in e for e in errs))

    def test_layer_cases_and_choices(self):
        bad = mini([{"file": "a", "feature": "Loans", "layer": "integration", "cases": 1},
                    {"file": "b", "feature": "Loans", "layer": "unit"},
                    {"file": "c", "feature": "Loans", "layer": "unit", "cases": -1}])
        joined = "\n".join(self.errors(bad))
        self.assertIn("'integration' is not one of", joined)
        self.assertIn("cases: is required", joined)
        self.assertIn("whole number", joined)

    def test_reserved_and_duplicate_feature_names(self):
        joined = "\n".join(self.errors({"features": [{"name": "Unattributed"}, {"name": "A"}, {"name": "a"}], "tests": []}))
        self.assertIn("reserved", joined)
        self.assertIn("duplicate", joined)

    def test_redundancy_needs_two_layers(self):
        inv = mini([t("unit", 1)])
        inv["findings"] = {"redundancy": [{"feature": "Loans", "scenario": "x", "layers": {"unit": ["a"]}}]}
        self.assertTrue(any("two or more layers" in e for e in self.errors(inv)))

    def test_types(self):
        self.assertTrue(self.errors([]))
        self.assertTrue(self.errors({"features": "x", "tests": []}))
        self.assertTrue(self.errors({"features": [], "tests": [], "ideal": {"unit": 0, "api": 0, "e2e": 0}}))
        self.assertTrue(self.errors({"features": [], "tests": [], "date": "08/12/2026"}))
        self.assertTrue(self.errors({"features": [], "tests": [], "top_heavy_share": 100}))

    def test_ideal_is_scaled_with_a_warning(self):
        valid, problems = rp.validate({"features": [], "tests": [], "ideal": {"unit": 7, "api": 2, "e2e": 1}})
        self.assertEqual(valid["ideal"], {"unit": 70, "api": 20, "e2e": 10})
        self.assertFalse(problems.errors)
        valid, problems = rp.validate({"features": [], "tests": [], "ideal": {"unit": 60, "api": 20, "e2e": 10}})
        self.assertTrue(any("scaled to 100" in w for w in problems.warnings))

    def test_missing_layer_rule_warns(self):
        _, problems = rp.validate({"features": [], "tests": []})
        self.assertTrue(any("layer_rule" in w for w in problems.warnings))


class SchemaDocTest(unittest.TestCase):
    def test_minimal_inventory_in_the_reference_is_valid(self):
        section = SCHEMA_DOC.read_text(encoding="utf-8").split("## Minimal valid inventory", 1)[1]
        inv = json.loads(re.search(r"```json\n(.*?)```", section, re.S).group(1))
        _, problems = rp.validate(inv)
        self.assertEqual(problems.errors, [])

    def test_findings_example_in_the_reference_is_valid_json(self):
        section = SCHEMA_DOC.read_text(encoding="utf-8").split("## `findings`", 1)[1]
        raw = re.search(r"```json\n(.*?)```", section, re.S).group(1)
        findings = json.loads(raw.replace('["..."]', '["a"]').replace('"note": "..."', '"note": "n"'))
        self.assertEqual(set(findings), {"permutations", "rule_only_in_e2e", "redundancy", "mirrored"})


class HtmlTest(unittest.TestCase):
    def test_injected_json_is_escaped(self):
        inv = mini([t("unit", 1)], project="</script><b>&x")
        inv["summary"] = ["</script><script>alert(1)</script>"]
        model, _ = compute(inv)
        page = rp.render_html(model, TEMPLATE.read_text(encoding="utf-8"))
        self.assertNotIn("</script><script>alert", page)
        self.assertIn("\\u003c/script\\u003e", page)
        self.assertIn("&lt;/script&gt;&lt;b&gt;&amp;x", page)  # title text

    def test_template_has_placeholders_and_is_offline(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(template.count("{{DATA_JSON}}"), 1)
        self.assertIn("{{TITLE_TEXT}}", template)
        for pattern in (r"<link\b", r"<script[^>]+src=", r"@import", r"url\(\s*['\"]?https?:", r"\bfetch\(", r"XMLHttpRequest"):
            self.assertIsNone(re.search(pattern, template), pattern)
        urls = set(re.findall(r"https?://[^\s'\"<)]+", template))
        self.assertEqual({u for u in urls if "w3.org" not in u}, set())

    def test_template_offers_png_and_svg_export(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("Download PNG", template)
        self.assertIn("Download SVG", template)

    def test_missing_placeholder_is_an_error(self):
        model, _ = compute(mini([t("unit", 1)]))
        with self.assertRaises(ValueError):
            rp.render_html(model, "<html>{{TITLE_TEXT}}</html>")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_prints_summary_and_writes_nothing(self):
        r = run([str(FIXTURE), "--check"])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["written"], [])
        self.assertEqual(out["verdict"]["light"], "red")
        self.assertFalse(FIXTURE.with_suffix(".html").exists())

    def test_writes_html_to_out(self):
        out = self.dir / "reports" / "test-pyramid-2026-12-08.html"
        r = run([str(FIXTURE), "--out", str(out)])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["written"], [str(out)])
        page = out.read_text(encoding="utf-8")
        self.assertIn("const DATA", page)
        self.assertNotIn("{{", page)

    def test_stdin_requires_out_unless_check(self):
        text = FIXTURE.read_text(encoding="utf-8")
        self.assertEqual(run(["-"], stdin=text).returncode, 2)
        self.assertEqual(run(["-", "--check"], stdin=text).returncode, 0)

    def test_validation_errors_exit_1(self):
        bad = load_fixture()
        bad["tests"][0]["feature"] = "Nope"
        path = self.dir / "bad.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        r = run([str(path), "--check"])
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])
        self.assertIn("Nope", r.stderr)

    def test_invalid_json_exits_1_and_missing_file_exits_2(self):
        path = self.dir / "broken.json"
        path.write_text("{not json", encoding="utf-8")
        self.assertEqual(run([str(path), "--check"]).returncode, 1)
        self.assertEqual(run([str(self.dir / "missing.json"), "--check"]).returncode, 2)

    def test_warnings_go_to_stderr_not_stdout_json(self):
        inv = load_fixture()
        inv.pop("layer_rule")
        path = self.dir / "w.json"
        path.write_text(json.dumps(inv), encoding="utf-8")
        r = run([str(path), "--check"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("layer_rule", r.stderr)
        self.assertTrue(any("layer_rule" in w for w in json.loads(r.stdout)["warnings"]))

    def test_output_is_deterministic(self):
        a, b = self.dir / "a.html", self.dir / "b.html"
        run([str(FIXTURE), "--out", str(a)])
        run([str(FIXTURE), "--out", str(b)])
        self.assertEqual(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
