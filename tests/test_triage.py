"""Tests for test-failure-triage's triage.py (stdlib only)."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "test-failure-triage" / "scripts" / "triage.py"

sys.path.insert(0, str(SCRIPT.parent))
import triage as tr  # noqa: E402


def run(args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, input=stdin,
                          check=False)


def attempt(status, message=None, location=None, stack=None):
    return {"status": status, "duration_ms": 10, "message": message, "error_type": None, "stack": stack,
            "location": location, "attachments": []}


def test(tid, outcome, message=None, location=None, file=None, title=None):
    if outcome == "failed":
        attempts = [attempt("failed", message, location)]
    elif outcome == "flaky":
        attempts = [attempt("failed", message, location), attempt("passed")]
    else:
        attempts = [attempt(outcome)]
    return {"id": tid, "file": file, "line": None, "title": title or tid, "full_title": title or tid,
            "project": None, "outcome": outcome, "duration_ms": 10, "attempts": attempts}


def results(*runs):
    return {"schema": "test-results/1", "generated_at": "2026-12-30T10:00:00Z", "warnings": [], "runs": [
        {"label": label, "source": "ci", "commit": commit, "branch": "main", "started_at": None, "url": None,
         "files": [], "errors": errors, "tests": tests}
        for label, commit, tests, errors in runs]}


ASSERT = "Error: expect(received).toBe(expected)\n\nExpected: 4.5\nReceived: 4"
LOCATOR = "Error: locator.click: Test timeout of 30000ms exceeded.\nCall log:\n  - waiting for getByRole('button', { name: 'Borrow' })"
DB_DOWN = "Error: connect ECONNREFUSED 127.0.0.1:5432"


def three_runs():
    """Three CI runs of a small library app suite, oldest first."""
    env = [test(f"src/f{i}.test.ts::loads {i}", "failed", DB_DOWN, f"src/f{i % 3}.test.ts:5", f"src/f{i % 3}.test.ts")
           for i in range(5)]
    return results(
        ("CI #1", "c1", [test("fines::charges per day", "passed"), test("loans::renews", "failed", ASSERT, "loans.test.ts:9"),
                         test("catalog::search", "passed"), test("fines::waives", "failed", ASSERT, "fines.test.ts:30")],
         []),
        ("CI #2", "c2", [test("fines::charges per day", "passed"), test("loans::renews", "failed", ASSERT, "loans.test.ts:9"),
                         test("catalog::search", "flaky", LOCATOR, "catalog.spec.ts:14"), test("fines::waives", "passed")],
         []),
        ("CI #3", "c3", [test("fines::charges per day", "failed", ASSERT, "fines.test.ts:12"),
                         test("loans::renews", "failed", ASSERT, "loans.test.ts:9"), test("catalog::search", "passed"),
                         test("fines::waives", "passed")] + env,
         [{"message": "build failed: example/loans [example/loans.test]\nloans/loan.go:14:2: undefined: rules",
           "file": "go-test.json"}]),
    )


def decide(doc, overrides=None):
    """Give every group a decision that follows its hint; overrides by group key."""
    doc = copy.deepcopy(doc)
    doc["title"], doc["generated_at"] = "Test failure triage: library app", "2026-12-30"
    defaults = {
        "app": {"category": "app", "confidence": "medium", "evidence": ["The requirement says 4.50."],
                "next_step": "bug-report"},
        "test": {"category": "test", "confidence": "high", "evidence": ["The button was renamed."],
                 "next_step": "fix-test", "action": "Update the locator."},
        "environment": {"category": "environment", "confidence": "high", "evidence": ["The database was down."],
                        "next_step": "rerun", "action": "Re-run once the database is up."},
        None: {"category": "unknown", "confidence": "low", "evidence": [], "next_step": "investigate",
               "action": "Read the build log."},
    }
    for g in doc["groups"]:
        g["decision"] = copy.deepcopy((overrides or {}).get(g["key"]) or defaults[g["hint"]["category"]])
    return doc


class HintTest(unittest.TestCase):
    def test_environment_first(self):
        cat, conf, reasons, token = tr.hint_for("Error: expect(page).toHaveURL failed\n" + DB_DOWN)
        self.assertEqual((cat, conf, token), ("environment", "medium", "ECONNREFUSED"))
        self.assertIn("unreachable", reasons[0])
        self.assertEqual(tr.hint_for("page.goto: net::ERR_NAME_NOT_RESOLVED at https://x.test/")[0], "environment")
        self.assertEqual(tr.hint_for("Expected status 200, received 503")[0], "environment")

    def test_locator_problems_point_at_the_test(self):
        self.assertEqual(tr.hint_for(LOCATOR)[:2], ("test", "medium"))
        self.assertEqual(tr.hint_for("Error: strict mode violation: getByRole('row') resolved to 3 elements")[0], "test")
        self.assertEqual(tr.hint_for("Timed out retrying after 4000ms: Expected to find element: [data-cy=pay]")[0],
                         "test")
        self.assertEqual(tr.hint_for("NoSuchElementException: no such element: Unable to locate element")[0], "test")
        # The element was found; the click itself timed out: not a missing element.
        found = LOCATOR + "\n  - locator resolved to <button>Borrow</button>"
        self.assertIsNone(tr.hint_for(found)[0])
        self.assertIn("ran out of time", tr.hint_for(found)[2][0])

    def test_open_rules_have_no_category(self):
        cat, _, reasons, _ = tr.hint_for("build failed: example/loans\nloans/loan.go:14:2: undefined: rules")
        self.assertIsNone(cat)
        self.assertIn("did not compile", reasons[0])
        self.assertIsNone(tr.hint_for("Error: expect(page).toHaveScreenshot() failed\n120 pixels (ratio 0.01 of all "
                                      "image pixels) are different")[0])
        self.assertIsNone(tr.hint_for("Test timeout of 30000ms exceeded.")[0])

    def test_app_and_code_errors(self):
        self.assertEqual(tr.hint_for("Expected: 201\nReceived: 500")[:2], ("app", "medium"))
        self.assertEqual(tr.hint_for(ASSERT)[:2], ("app", "low"))
        self.assertEqual(tr.hint_for("AssertionError: assert 4.0 == 4.5")[:2], ("app", "low"))
        self.assertEqual(tr.hint_for("Cannot find module './loan-rules' from 'src/loans.test.ts'")[:2], ("test", "low"))
        self.assertEqual(tr.hint_for("something odd happened"), (None, None, [], None))


class SignatureTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(tr.normalize("org.opentest4j.AssertionFailedError: expected: <3> but was: <5>"),
                         "org.opentest4j.AssertionFailedError: expected: <#> but was: <#>")
        self.assertEqual(tr.normalize("order 3f2b8c1e-1d2a-4b5c-9e8f-0a1b2c3d4e5f at 2026-12-14T10:00:00.123Z"),
                         "order <uuid> at <time>")
        self.assertEqual(tr.normalize("wrote /tmp/run-123/out.png  and\tLoanTest.java:58"),
                         "wrote <tmp> and LoanTest.java:#")

    def test_environment_groups_by_error_and_host(self):
        a = tr.signature(DB_DOWN, "environment", "ECONNREFUSED", "a.test.ts:1", "a")
        b = tr.signature("connect ECONNREFUSED 127.0.0.1:5432 while seeding", "environment", "ECONNREFUSED",
                         "b.test.ts:9", "b")
        c = tr.signature("connect ECONNREFUSED 127.0.0.1:6379", "environment", "ECONNREFUSED", "a.test.ts:1", "a")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_missing_locator_groups_by_locator(self):
        playwright_json = "Error: expect(locator).toBeVisible() failed\n\nLocator: getByRole('button', { name: 'Borrow' })"
        junit = LOCATOR
        self.assertEqual(tr.signature(playwright_json, "test", None, "a.spec.ts:3", "a"),
                         tr.signature(junit, "test", None, "b.spec.ts:9", "b"))

    def test_default_uses_head_line_and_location(self):
        one = tr.signature(ASSERT, "app", None, "fines.test.ts:12", "t1")
        same = tr.signature(ASSERT.replace("4.5", "9.5"), "app", None, "fines.test.ts:12", "t2")
        other = tr.signature(ASSERT, "app", None, "fines.test.ts:40", "t3")
        self.assertEqual(one, same)
        self.assertNotEqual(one, other)
        self.assertTrue(tr.signature("", None, None, None, "t9").endswith("@ t9"))


class StabilityTest(unittest.TestCase):
    def label(self, history, commits=None):
        return tr.stability(history, commits or [None] * len(history))

    def test_labels(self):
        self.assertEqual(self.label(["failed"])["stability"], "single run")
        self.assertEqual(self.label(["failed", "failed"])["stability"], "consistent")
        self.assertEqual(self.label(["passed", "passed", "failed"])["stability"], "new failure")
        self.assertEqual(self.label(["failed", "passed"])["stability"], "fixed")
        self.assertEqual(self.label(["passed", "failed", "passed", "failed"])["stability"], "intermittent")
        self.assertEqual(self.label(["passed", "failed"], ["c1", "c1"])["stability"], "intermittent")
        self.assertEqual(self.label(["passed", "flaky", "passed"])["stability"], "flaky")

    def test_rate_needs_two_runs(self):
        self.assertIsNone(self.label(["flaky"])["flake_rate"])
        self.assertEqual(self.label(["passed", "flaky", "passed"])["flake_rate"], 33)
        self.assertEqual(self.label(["passed", "failed", "passed", "failed"])["flake_rate"], 50)
        self.assertIsNone(self.label(["passed", "passed", "failed"])["flake_rate"])

    def test_skipped_and_missing_runs_do_not_count(self):
        st = self.label(["passed", None, "skipped", "failed"])
        self.assertEqual((st["stability"], st["runs_executed"]), ("new failure", 2))


class AnalyzeTest(unittest.TestCase):
    def setUp(self):
        self.doc = tr.analyze(three_runs())
        self.by_sig = {g["signature"]: g for g in self.doc["groups"]}

    def group_of(self, test_id):
        return next(g for g in self.doc["groups"] if test_id in g["tests"])

    def test_tests_and_stability(self):
        t = self.doc["tests"]
        self.assertEqual(t["fines::charges per day"]["stability"], "new failure")
        self.assertEqual(t["fines::charges per day"]["since"], "CI #3")
        self.assertEqual(t["loans::renews"]["stability"], "consistent")
        self.assertEqual(t["catalog::search"]["stability"], "flaky")
        self.assertEqual(t["fines::waives"]["stability"], "fixed")
        self.assertEqual(t["loans::renews"]["history"], ["failed", "failed", "failed"])
        self.assertEqual(self.doc["latest"], "CI #3")

    def test_groups(self):
        groups = self.doc["groups"]
        self.assertEqual([g["key"] for g in groups], [f"G{i}" for i in range(1, len(groups) + 1)])
        env = self.group_of("src/f0.test.ts::loads 0")
        self.assertEqual(len(env["tests"]), 5)
        self.assertEqual(env["hint"]["category"], "environment")
        self.assertEqual(env["hint"]["confidence"], "high")  # widespread: 5 tests in 3 files
        self.assertTrue(any("widespread" in r for r in env["hint"]["reasons"]))
        new = self.group_of("fines::charges per day")
        self.assertTrue(any("started failing in CI #3" in r for r in new["hint"]["reasons"]))
        flaky = self.group_of("catalog::search")
        self.assertFalse(flaky["in_latest"])
        self.assertTrue(any("intermittent" in r for r in flaky["hint"]["reasons"]))
        renews = self.group_of("loans::renews")
        self.assertEqual((renews["occurrences"], renews["runs"]), (3, ["CI #1", "CI #2", "CI #3"]))
        run_error = next(g for g in groups if g["kind"] == "run-error")
        self.assertTrue(run_error["in_latest"])
        self.assertIsNone(run_error["hint"]["category"])
        # Groups of the latest run come first; older ones after.
        flags = [g["in_latest"] for g in groups]
        self.assertEqual(flags, sorted(flags, reverse=True))
        self.assertTrue(all(g["decision"] is None for g in groups))

    def test_a_run_error_repeated_across_runs_is_one_group(self):
        build = {"message": "build failed: example/loans\nloans/loan.go:14:2: undefined: rules", "file": "go-test.json"}
        doc = tr.analyze(results(("CI #1", "c1", [test("a", "passed")], [build]),
                                 ("CI #2", "c2", [test("a", "passed")], [dict(build)])))
        errors = [g for g in doc["groups"] if g["kind"] == "run-error"]
        self.assertEqual(len(errors), 1)
        self.assertEqual((errors[0]["runs"], errors[0]["occurrences"]), (["CI #1", "CI #2"], 2))

    def test_intermittent_app_hint_is_low_confidence(self):
        doc = tr.analyze(results(("CI #1", "c1", [test("loans::limit", "flaky", "Error: expect(received).toBe(expected)\n"
                                                         "Expected: 500\nReceived: 200", "l.test.ts:4")], []),
                                 ("CI #2", "c2", [test("loans::limit", "passed")], [])))
        g = doc["groups"][0]
        self.assertEqual((g["hint"]["category"], g["hint"]["confidence"]), ("app", "low"))

    def test_only_tests_that_failed_somewhere_are_kept(self):
        doc = tr.analyze(results(("CI #1", None, [test("a", "passed"), test("b", "failed", ASSERT, "b.ts:1"),
                                                  test("c", "skipped")], [])))
        self.assertEqual(list(doc["tests"]), ["b"])
        self.assertEqual(doc["runs"][0]["counts"], {"passed": 1, "failed": 1, "flaky": 0, "skipped": 1})

    def test_duplicate_labels_are_numbered(self):
        doc = tr.analyze(results(("nightly", None, [test("a", "failed", ASSERT, "a.ts:1")], []),
                                 ("nightly", None, [test("a", "failed", ASSERT, "a.ts:1")], [])))
        self.assertEqual([r["label"] for r in doc["runs"]], ["nightly (1)", "nightly (2)"])

    def test_bad_input(self):
        with self.assertRaises(tr.Invalid):
            tr.analyze({"schema": "something-else"})
        with self.assertRaises(tr.Invalid):
            tr.analyze(results())
        broken = results(("CI #1", None, [{"outcome": "failed"}], []))
        with self.assertRaisesRegex(tr.Invalid, "needs a non-empty 'id'"):
            tr.analyze(broken)
        with self.assertRaisesRegex(tr.Invalid, "outcome must be one of"):
            tr.analyze(results(("CI #1", None, [{"id": "a", "outcome": "broken"}], [])))


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.doc = tr.analyze(three_runs())
        self.latest = [g for g in self.doc["groups"] if g["in_latest"]]

    def errors(self, doc):
        return tr.validate(doc)[0]

    def test_needs_title_date_and_a_decision_per_latest_group(self):
        errors = self.errors(self.doc)
        self.assertIn("'title' is required", errors)
        self.assertIn("'generated_at' is required", errors)
        self.assertEqual(sum("needs a decision" in e for e in errors), len(self.latest))
        self.assertEqual(self.errors(decide(self.doc)), [])
        older = decide(self.doc)
        for g in older["groups"]:
            if not g["in_latest"]:
                g["decision"] = None
        self.assertEqual(self.errors(older), [])

    def test_decision_rules(self):
        key = next(g["key"] for g in self.latest if g["hint"]["category"] == "app")

        def check(decision):
            return self.errors(decide(self.doc, {key: decision}))

        base = {"category": "app", "confidence": "medium", "evidence": ["The requirement says 4.50."],
                "next_step": "bug-report"}
        self.assertEqual(check(base), [])
        self.assertTrue(any("category must be" in e for e in check({**base, "category": "flaky"})))
        self.assertTrue(any("confidence must be" in e for e in check({**base, "confidence": "sure"})))
        self.assertTrue(any("needs evidence" in e for e in check({**base, "evidence": []})))
        self.assertTrue(any("non-empty" in e for e in check({**base, "evidence": ["  "]})))
        self.assertTrue(any("does not fit" in e for e in check({**base, "next_step": "fix-test"})))
        self.assertTrue(any("needs a 'reason'" in e for e in check({**base, "category": "test", "next_step": "fix-test",
                                                                     "action": "Wait for the response."})))
        self.assertTrue(any("needs an 'action'" in e
                            for e in check({**base, "category": "test", "next_step": "fix-test",
                                            "reason": "The test reads the text too early."})))
        unknown = {"category": "unknown", "confidence": "low", "evidence": [], "next_step": "investigate",
                   "action": "Ask the product owner.", "reason": "The requirement is ambiguous."}
        self.assertEqual(check(unknown), [])
        warnings = tr.validate(decide(self.doc, {key: {**base, "confidence": "low"}}))[1]
        self.assertTrue(any("low confidence" in w for w in warnings))


class BuildTest(unittest.TestCase):
    def test_model(self):
        doc = decide(tr.analyze(three_runs()))
        model, errors, _ = tr.build(doc)
        self.assertEqual(errors, [])
        self.assertTrue(model["headline"].startswith("7 failing tests in the latest run (CI #3): "))
        self.assertIn("2 probable app bugs", model["headline"])
        self.assertIn("1 environment problem", model["headline"])
        self.assertIn("1 group to investigate", model["headline"])
        self.assertIn("1 test was flaky across the 3 runs.", model["headline"])
        self.assertEqual((model["verdict"], model["verdict_label"]), ("bad", "Action needed"))
        self.assertEqual(len(model["handoffs"]["bug-report"]), 2)
        self.assertEqual(len(model["handoffs"]["environment"]), 1)
        self.assertEqual(len(model["handoffs"]["investigate"]), 1)
        self.assertTrue(all(not g["in_latest"] for g in model["older_groups"]))
        self.assertTrue(any("run-level error" in line for line in model["summary"]))
        self.assertTrue(any("least stable" in line for line in model["summary"]))
        self.assertTrue(model["summary"][0].startswith("2 tests fail because the app"))

    def test_verdicts_and_retry_only_headline(self):
        flaky_only = decide(tr.analyze(results(("CI #9", None, [test("catalog::search", "flaky", LOCATOR, "c.ts:3"),
                                                                test("fines::rate", "passed")], []))))
        model = tr.build(flaky_only)[0]
        self.assertEqual(model["headline"], "No failing tests in the latest run (CI #9), but 1 passed only on retry: "
                                            "1 test problem.")
        self.assertEqual((model["verdict"], model["verdict_label"]), ("warn", "Some failures"))
        self.assertFalse(any("least stable" in line for line in model["summary"]))  # one run: no rate
        self.assertTrue(model["summary"][0].startswith("1 test fails because of the tests themselves"))
        clean = decide(tr.analyze(results(("CI #1", None, [test("a", "failed", ASSERT, "a.ts:1")], []),
                                          ("CI #2", None, [test("a", "passed")], []))))
        model = tr.build(clean)[0]
        self.assertEqual(model["headline"], "No failing tests in the latest run (CI #2).")
        self.assertEqual((model["verdict"], model["verdict_label"]), ("good", "All clear"))
        self.assertEqual(len(model["older_groups"]), 1)

    def test_errors_stop_the_build(self):
        model, errors, _ = tr.build(tr.analyze(three_runs()))
        self.assertIsNone(model)
        self.assertTrue(errors)


class RenderHtmlTest(unittest.TestCase):
    def test_escaping(self):
        doc = decide(tr.analyze(results(("CI #1", None, [
            test("xss", "failed", "Expected: <b>ok</b>\nReceived: </script><script>alert(1)</script> & more",
                 "x.ts:1")], []))))
        doc["title"] = "Triage <script>alert(1)</script>"
        model = tr.build(doc)[0]
        template = (SCRIPT.parent.parent / "assets" / "template.html").read_text(encoding="utf-8")
        out = tr.render_html(model, template)
        self.assertIn("Triage &lt;script&gt;alert(1)&lt;/script&gt;", out)
        self.assertEqual(out.count("</script>"), template.count("</script>"))
        self.assertIn("\\u003c/script\\u003e", out)
        self.assertNotIn("{{", out)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "runs.json").write_text(json.dumps(three_runs()), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_analyze_then_render(self):
        p = run(["analyze", str(self.dir / "runs.json"), "--out", str(self.dir / "triage.json")])
        self.assertEqual(p.returncode, 0, p.stderr)
        summary = json.loads(p.stdout)
        self.assertEqual((summary["runs"], summary["latest"]), (3, "CI #3"))
        triage_path = self.dir / "triage.json"
        p = run(["render", str(triage_path), "--check"])
        self.assertEqual(p.returncode, 1)
        self.assertFalse(json.loads(p.stdout)["ok"])
        self.assertIn("needs a decision", p.stderr)
        triage_path.write_text(json.dumps(decide(json.loads(triage_path.read_text(encoding="utf-8")))),
                               encoding="utf-8")
        p = run(["render", str(triage_path), "--check"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse((self.dir / "triage.html").exists())
        p = run(["render", str(triage_path)])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["out"], str(self.dir / "triage.html"))
        self.assertIn("Test failure triage: library app", (self.dir / "triage.html").read_text(encoding="utf-8"))

    def test_usage_errors(self):
        self.assertEqual(run(["analyze", str(self.dir / "missing.json"), "--out", str(self.dir / "t.json")]).returncode, 2)
        (self.dir / "bad.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(run(["render", str(self.dir / "bad.json")]).returncode, 2)
        self.assertEqual(run(["analyze", str(self.dir / "bad.json"), "--out", str(self.dir / "t.json")]).returncode, 2)
        doc = decide(tr.analyze(three_runs()))
        self.assertEqual(run(["render", "-"], stdin=json.dumps(doc)).returncode, 2)  # stdin needs --out
        p = run(["render", "-", "--out", str(self.dir / "r.html")], stdin=json.dumps(doc))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(run(["analyze", str(self.dir / "runs.json")]).returncode, 2)  # --out is required


if __name__ == "__main__":
    unittest.main()
