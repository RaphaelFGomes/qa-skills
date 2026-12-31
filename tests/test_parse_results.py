"""Tests for the shared parse_results.py (test-failure-triage and release-readiness; stdlib only)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "test-failure-triage" / "scripts" / "parse_results.py"
FIXTURES = ROOT / "tests" / "fixtures" / "test-failure-triage"

sys.path.insert(0, str(SCRIPT.parent))
import parse_results as pr  # noqa: E402

CI_FILES = [
    "test/e2e/loans/01-borrow.spec.ts", "test/e2e/loans/03-renew.spec.ts", "src/fines.test.ts",
    "src/loans.test.ts", "tests/Library.Tests/FineTests.cs",
]


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


class RepoTestCase(unittest.TestCase):
    """A fake checkout holding the files the fixtures name, so CI paths can be localized."""

    def setUp(self):
        # The parser shortens paths under the home folder to "~". The fixtures hold CI paths under
        # /home/runner, the home folder on GitHub's runners, so the tests set a home of their own.
        home = mock.patch.dict(os.environ, {"HOME": "/nonexistent-home"})
        home.start()
        self.addCleanup(home.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        for rel in CI_FILES:
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_text("// test\n", encoding="utf-8")
        self.ctx = pr.Context(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def parse(self, name):
        parsed = pr.detect_and_parse(FIXTURES / name, self.ctx)
        self.assertIsNotNone(parsed, name)
        fmt, tests, errors, started = parsed
        return fmt, {t["id"]: t for t in tests}, errors, started


class PlaywrightTest(RepoTestCase):
    def test_outcomes_ids_and_attempts(self):
        fmt, tests, errors, started = self.parse("playwright-results.json")
        self.assertEqual(fmt, "playwright-json")
        self.assertEqual(started, "2026-12-14T10:00:00.000Z")
        self.assertEqual(errors, [])
        borrow = tests["test/e2e/loans/01-borrow.spec.ts::Borrow › borrows a book from the catalog [chromium]"]
        self.assertEqual(borrow["outcome"], "failed")
        self.assertEqual([a["status"] for a in borrow["attempts"]], ["timedout"] * 3)
        self.assertEqual(borrow["line"], 11)
        self.assertEqual(borrow["project"], "chromium")
        self.assertEqual(borrow["full_title"], "Borrow › borrows a book from the catalog")  # no file-level suite
        first = borrow["attempts"][0]
        self.assertEqual(first["location"], "test/e2e/loans/01-borrow.spec.ts:14")
        self.assertNotIn("\x1b", first["message"])
        self.assertIn("waiting for getByRole('button', { name: 'Borrow' })", first["message"])
        self.assertEqual([a["name"] for a in first["attachments"]], ["trace"])  # body-only attachments dropped
        flaky = tests["test/e2e/loans/01-borrow.spec.ts::Borrow › refuses a sixth loan and says why [chromium]"]
        self.assertEqual(flaky["outcome"], "flaky")
        self.assertEqual([a["status"] for a in flaky["attempts"]], ["failed", "passed"])
        skipped = tests["test/e2e/loans/01-borrow.spec.ts::Borrow › borrows with a library card scan [chromium]"]
        self.assertEqual(skipped["outcome"], "skipped")
        renew = tests["test/e2e/loans/03-renew.spec.ts::renews a loan from My loans [chromium]"]
        self.assertEqual(renew["outcome"], "failed")
        self.assertEqual(renew["attempts"][0]["error_type"], "Error")

    def test_global_errors_become_run_errors(self):
        data = json.loads((FIXTURES / "playwright-results.json").read_text(encoding="utf-8"))
        data["errors"] = [{"message": "Error: global setup failed: connect ECONNREFUSED 127.0.0.1:3000"}]
        _, errors, _ = pr.parse_playwright(data, self.ctx)
        self.assertEqual(len(errors), 1)
        self.assertIn("ECONNREFUSED", errors[0]["message"])

    def test_expected_to_fail_but_passed_is_a_failure_with_a_message(self):
        data = {"config": {}, "suites": [{"title": "a.spec.ts", "file": "a.spec.ts", "specs": [{
            "title": "known bug", "file": "a.spec.ts", "line": 3, "tests": [{
                "projectName": "", "status": "unexpected", "expectedStatus": "failed",
                "results": [{"status": "passed", "duration": 10}]}]}]}]}
        tests, _, _ = pr.parse_playwright(data, self.ctx)
        self.assertEqual(tests[0]["outcome"], "failed")
        self.assertIn("test.fail()", tests[0]["attempts"][-1]["message"])
        self.assertEqual(tests[0]["id"], "a.spec.ts::known bug")  # no project, no suffix


class JUnitTest(RepoTestCase):
    def test_surefire_flaky_rerun_error_and_skipped(self):
        fmt, tests, _, started = self.parse("junit-surefire.xml")
        self.assertEqual(fmt, "junit-xml")
        self.assertEqual(started, "2026-12-14T10:02:00")
        flaky = tests["com.example.library.LoanServiceTest::refusesSixthLoan"]
        self.assertEqual(flaky["outcome"], "flaky")
        self.assertEqual([a["status"] for a in flaky["attempts"]], ["failed", "passed"])
        self.assertEqual(flaky["attempts"][0]["message"], "expected: <409> but was: <201>")
        self.assertEqual(flaky["attempts"][0]["location"], "LoanServiceTest.java:58")
        rerun = tests["com.example.library.LoanServiceTest::computesFine"]
        self.assertEqual(rerun["outcome"], "failed")
        self.assertEqual([a["status"] for a in rerun["attempts"]], ["failed", "failed"])
        self.assertEqual(rerun["attempts"][0]["error_type"], "org.opentest4j.AssertionFailedError")
        error = tests["com.example.library.LoanRepositoryIT::savesLoan"]
        self.assertEqual(error["attempts"][0]["status"], "error")
        self.assertNotIn("hunter2", error["attempts"][0]["stack"])  # redacted
        self.assertEqual(tests["com.example.library.LoanServiceTest::exportsReport"]["outcome"], "skipped")
        self.assertEqual(tests["com.example.library.LoanServiceTest::borrowsABook"]["outcome"], "passed")
        self.assertEqual(tests["com.example.library.LoanServiceTest::borrowsABook"]["duration_ms"], 120)

    def test_pytest_setup_error_and_failure_location(self):
        _, tests, _, _ = self.parse("junit-pytest.xml")
        setup = tests["tests.test_loans::test_borrow_limit"]
        self.assertEqual(setup["attempts"][0]["status"], "error")
        self.assertTrue(setup["attempts"][0]["message"].startswith("failed on setup with"))
        failure = tests["tests.test_fines::test_fine_per_day"]
        self.assertEqual(failure["full_title"], "tests.test_fines › test_fine_per_day")
        self.assertEqual(failure["attempts"][0]["location"], "tests/test_fines.py:12")

    def test_playwright_junit_file_from_classname_and_attachments(self):
        _, tests, _, _ = self.parse("junit-playwright.xml")
        t = tests["loans/01-borrow.spec.ts::Borrow › borrows a book from the catalog"]
        self.assertEqual(t["file"], "loans/01-borrow.spec.ts")
        self.assertEqual([a["name"] for a in t["attempts"][-1]["attachments"]], ["trace.zip", "test-failed-1.png"])


class JestGoTrxTest(RepoTestCase):
    def test_jest_assertions_and_file_that_failed_to_run(self):
        fmt, tests, _, started = self.parse("jest-results.json")
        self.assertEqual(fmt, "jest-json")
        self.assertEqual(started, "2026-12-14T10:00:00Z")
        t = tests["src/fines.test.ts::fines › charges 0.50 per day late"]
        a = t["attempts"][0]
        self.assertEqual(t["outcome"], "failed")
        self.assertEqual(t["line"], 10)
        self.assertEqual(a["location"], "src/fines.test.ts:12")
        self.assertTrue(a["message"].startswith("Error: expect(received).toBe(expected)"))
        self.assertNotIn("\x1b", a["message"])
        self.assertTrue(a["stack"].lstrip().startswith("at Object.<anonymous>"))
        self.assertEqual(tests["src/fines.test.ts::fines › waives fines for staff"]["outcome"], "skipped")
        broken = tests["src/loans.test.ts::(test file failed to run)"]
        self.assertEqual(broken["outcome"], "failed")
        self.assertIn("Cannot find module './loan-rules'", broken["attempts"][0]["message"])
        # a CI path whose file does not exist here is kept as written
        self.assertIn("/home/runner/work/library/library/src/catalog.test.ts::lists the books on the shelf", tests)

    def test_go_subtests_roll_up_and_build_failures(self):
        fmt, tests, errors, started = self.parse("go-test.json")
        self.assertEqual(fmt, "go-test-json")
        self.assertEqual(started, "2026-12-14T10:07:00.123456789Z")
        self.assertNotIn("example.com/library/fines::TestFine", tests)  # explained by its subtest
        sub = tests["example.com/library/fines::TestFine/nine_days_late"]
        self.assertEqual(sub["outcome"], "failed")
        self.assertEqual(sub["title"], "nine_days_late")
        self.assertEqual(sub["attempts"][0]["message"], "fine_test.go:21: fine(9) = 4.00, want 4.50")
        self.assertEqual(sub["attempts"][0]["location"], "fine_test.go:21")
        self.assertEqual(tests["example.com/library/fines::TestFineNeedsDatabase"]["outcome"], "skipped")
        self.assertEqual(len(errors), 1)  # the package failure repeats the build failure: reported once
        self.assertIn("undefined: rules", errors[0]["message"])

    def test_trx_outcomes_inner_results_and_location(self):
        fmt, tests, _, started = self.parse("results.trx")
        self.assertEqual(fmt, "trx")
        self.assertEqual(started, "2026-12-14T10:08:00.1234567+00:00")
        fine = tests["Library.Tests.FineTests::ComputesFine"]
        self.assertEqual(fine["outcome"], "failed")
        self.assertEqual(fine["full_title"], "Library.Tests.FineTests › ComputesFine")
        self.assertEqual(fine["attempts"][0]["location"], "tests/Library.Tests/FineTests.cs:21")
        self.assertEqual(fine["duration_ms"], 50)
        self.assertEqual(tests["Library.Tests.DateTests::ParsesDueDates"]["outcome"], "skipped")
        self.assertNotIn("Library.Tests.FineTests::LateDays", tests)  # data-driven parent
        self.assertEqual(tests["Library.Tests.FineTests::LateDays (9)"]["outcome"], "failed")
        self.assertEqual(tests["Library.Tests.FineTests::LateDays (1)"]["outcome"], "passed")


class HelpersTest(unittest.TestCase):
    def test_redaction_of_common_secret_shapes(self):
        text = (
            "Authorization: Bearer abc.def.ghi\nGET /api?api_key=s3cr3t&page=2\n"
            "token=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.c2lnbmF0dXJlLXZhbHVl\n"
            "Cookie: session=xyz; theme=dark\npassword: \"hunter2\"\n"
            "ghp_" + "a" * 36 + "\nAKIA" + "B" * 16 + "\n"
            "-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----"
        )
        out = pr.redact(text)
        for secret in ("abc.def.ghi", "s3cr3t", "eyJzdWIiOiIxMjMifQ", "session=xyz", "hunter2", "a" * 36,
                       "B" * 16, "MIIE"):
            self.assertNotIn(secret, out, secret)
        self.assertIn("page=2", out)

    def test_clean_strips_ansi_and_trims(self):
        self.assertIsNone(pr.clean("  \n\n "))
        long = "\n".join(f"line {i}" for i in range(40))
        out = pr.clean(long)
        self.assertEqual(len(out.splitlines()), pr.MSG_LINES + 1)
        self.assertTrue(out.endswith("…"))
        self.assertEqual(pr.clean("\x1b[31mred\x1b[39m"), "red")

    def test_outcome_rules(self):
        a = pr.attempt
        self.assertEqual(pr.outcome_of([a("passed")]), "passed")
        self.assertEqual(pr.outcome_of([a("failed"), a("passed")]), "flaky")
        self.assertEqual(pr.outcome_of([a("passed"), a("timedout")]), "flaky")  # a repeat that failed
        self.assertEqual(pr.outcome_of([a("failed"), a("error")]), "failed")
        self.assertEqual(pr.outcome_of([a("skipped")]), "skipped")

    def test_merge_duplicates_as_repeats(self):
        ctx = pr.Context(".")
        t1 = pr.test_record("x::t", None, None, "t", "t", None, "passed", 5, [pr.attempt("passed", 5)])
        t2 = pr.test_record("x::t", None, None, "t", "t", None, "failed", 7, [pr.attempt("failed", 7)])
        merged = pr.merge_duplicates([t1, t2], "run", ctx)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["outcome"], "flaky")
        self.assertEqual(merged[0]["repeats"], 2)
        self.assertEqual(merged[0]["duration_ms"], 12)
        self.assertTrue(ctx.warnings)

    def test_localize(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "test" / "e2e").mkdir(parents=True)
            (repo / "test" / "e2e" / "a.spec.ts").write_text("", encoding="utf-8")
            ctx = pr.Context(repo)
            self.assertEqual(ctx.localize(str(repo / "test" / "e2e" / "a.spec.ts")), "test/e2e/a.spec.ts")
            self.assertEqual(ctx.localize("/home/runner/work/app/app/test/e2e/a.spec.ts"), "test/e2e/a.spec.ts")
            self.assertEqual(ctx.localize("/opt/ci/elsewhere/b.spec.ts"), "/opt/ci/elsewhere/b.spec.ts")
            self.assertEqual(ctx.localize("test/../test/e2e/a.spec.ts"), "test/e2e/a.spec.ts")
            home_file = str(Path.home() / "private" / "c.spec.ts")
            self.assertTrue(ctx.localize(home_file).startswith("~/"))

    def test_parse_iso_accepts_z_and_long_fractions(self):
        self.assertIsNotNone(pr.parse_iso("2026-12-14T10:07:00.123456789Z"))
        self.assertIsNotNone(pr.parse_iso("2026-12-14T10:08:00.1234567+00:00"))
        self.assertIsNone(pr.parse_iso("yesterday"))


class CliTest(unittest.TestCase):
    def test_single_run_with_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "runs.json"
            p = run([str(FIXTURES / "junit-surefire.xml"), "--label", "CI #9", "--source", "ci", "--commit", "abc1234",
                     "--branch", "main", "--out", str(out)])
            self.assertEqual(p.returncode, 0, p.stderr)
            summary = json.loads(p.stdout)
            self.assertEqual(summary["runs"][0]["failed"], 2)
            self.assertEqual(summary["runs"][0]["flaky"], 1)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc["schema"], "test-results/1")
            run0 = doc["runs"][0]
            self.assertEqual((run0["label"], run0["source"], run0["commit"], run0["branch"]),
                             ("CI #9", "ci", "abc1234", "main"))
            for t in run0["tests"]:
                self.assertEqual(set(t) - {"repeats"}, {"id", "file", "line", "title", "full_title", "project",
                                                        "outcome", "duration_ms", "attempts"})
                self.assertIn(t["outcome"], pr.OUTCOMES)

    def test_manifest_sorts_runs_and_append_adds_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            manifest = tmp / "m.json"
            manifest.write_text(json.dumps({"runs": [
                {"label": "later", "source": "ci", "started_at": "2026-12-15T09:00:00Z",
                 "paths": [str(FIXTURES / "junit-pytest.xml")]},
                {"label": "earlier", "source": "ci", "started_at": "2026-12-14T09:00:00Z",
                 "paths": [str(FIXTURES / "jest-results.json")]},
            ]}), encoding="utf-8")
            out = tmp / "runs.json"
            p = run(["--manifest", str(manifest), "--out", str(out)])
            self.assertEqual(p.returncode, 0, p.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([r["label"] for r in doc["runs"]], ["earlier", "later"])
            p = run([str(FIXTURES / "results.trx"), "--label", "rerun 1", "--source", "rerun",
                     "--started-at", "2026-12-16T09:00:00Z", "--append", "--out", str(out)])
            self.assertEqual(p.returncode, 0, p.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([r["label"] for r in doc["runs"]], ["earlier", "later", "rerun 1"])

    def test_no_results_is_exit_1_and_bad_usage_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            junk = Path(tmp) / "package.json"
            junk.write_text('{"name": "app"}', encoding="utf-8")
            p = run([str(junk), "--out", str(Path(tmp) / "o.json")])
            self.assertEqual(p.returncode, 1)
            self.assertIn("no test results found", p.stderr)
            self.assertFalse((Path(tmp) / "o.json").exists())
            p = run([str(junk), "--manifest", str(junk), "--out", str(Path(tmp) / "o.json")])
            self.assertEqual(p.returncode, 2)

    def test_folder_input_skips_unknown_files_with_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "results"
            folder.mkdir()
            (folder / "junit.xml").write_bytes((FIXTURES / "junit-pytest.xml").read_bytes())
            (folder / "settings.json").write_text('{"a": 1}', encoding="utf-8")
            out = Path(tmp) / "runs.json"
            p = run([str(folder), "--out", str(out)])
            self.assertEqual(p.returncode, 0, p.stderr)
            summary = json.loads(p.stdout)
            self.assertEqual(len(summary["skipped_files"]), 1)
            self.assertTrue(any("not a known result format" in w for w in summary["warnings"]))

    def test_xml_that_declares_entities_is_not_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            bomb = Path(tmp) / "junit.xml"
            bomb.write_text('<?xml version="1.0"?>\n<!DOCTYPE t [<!ENTITY a "aaaaaaaaaa">'
                            '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]>\n'
                            '<testsuite name="s"><testcase name="&b;"/></testsuite>\n', encoding="utf-8")
            p = run([str(bomb), "--out", str(Path(tmp) / "o.json")])
            self.assertEqual(p.returncode, 1)
            self.assertIn("declares XML entities", p.stderr + p.stdout)


if __name__ == "__main__":
    unittest.main()
