"""Tests for skills/release-readiness/scripts/readiness.py (standard library only)."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "release-readiness"
SCRIPT = SKILL / "scripts" / "readiness.py"
TEMPLATE = SKILL / "assets" / "template.html"
FIXTURES = ROOT / "tests" / "fixtures" / "release-readiness"

sys.path.insert(0, str(SCRIPT.parent))
import readiness as rd  # noqa: E402

E2E_RESERVE = "tests/e2e/reservations.spec.ts::Reservations › reserves a book that has no copy on the shelf"
E2E_CANCEL = "tests/e2e/reservations.spec.ts::Reservations › cancels a reservation from My reservations"
API_QUEUE = "tests/api/reservations.spec.ts::Reservations API › puts a new reservation at the end of the queue"
API_NOTIFY = "tests/api/reservations.spec.ts::Reservations API › notifies the first member in the queue when a copy is returned"
API_REFUSE = "tests/api/reservations.spec.ts::Reservations API › refuses a reservation when a copy is on the shelf"
LOCAL_ONLY = "tests/api/reservations-extra.spec.ts::Reservations API › lists reservations of a member"


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def answered_mindmap():
    """The fixture mindmap without its Open questions branch."""
    lines = read("loans-mindmap.txt").splitlines()
    cut = lines.index("\tOpen questions")
    return "\n".join(lines[:cut]) + "\n"


def runs_data():
    return json.loads(read("runs.json"))


class Workspace:
    """A temporary repo root holding the mindmap and runs files an evidence dict points at."""

    def __init__(self, mindmap=None, runs=None):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / "mindmap.txt").write_text(mindmap if mindmap is not None else answered_mindmap(), encoding="utf-8")
        (self.root / "runs.json").write_text(json.dumps(runs if runs is not None else runs_data()), encoding="utf-8")

    def write(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def close(self):
        self.dir.cleanup()


def ready_requirement():
    """Evidence for LIB-12 where every built-in check is met."""
    return {
        "id": "LIB-12", "title": "Reserve a book that is on loan", "slug": "lib-12",
        "mindmap": "mindmap.txt", "results": "runs.json",
        "trace": [
            {"case": 1, "tests": [E2E_RESERVE], "basis": "title match confirmed by reading the spec", "confidence": "high"},
            {"case": 2, "tests": [E2E_CANCEL], "basis": "title match confirmed by reading the spec", "confidence": "high"},
            {"case": 3, "tests": [API_QUEUE], "basis": "title match confirmed by reading the spec", "confidence": "high"},
            {"case": 4, "tests": [API_NOTIFY], "basis": "title match confirmed by reading the spec", "confidence": "high"},
            {"case": 5, "tests": [API_REFUSE], "basis": "title match confirmed by reading the spec", "confidence": "high"},
            {"case": 8, "not_automated": "Measured by the load test"},
        ],
        "manual_results": [
            {"case": 6, "status": "Passed", "date": "2026-12-15", "source": "export"},
            {"case": 8, "status": "Passed", "date": "2026-12-15", "source": "perf-k6 report"},
            {"case": 9, "status": "Passed", "date": "2026-12-15", "source": "export"},
        ],
        "defects": {
            "query": "gh issue list --search LIB-12 --state all", "source": "gh CLI", "date": "2026-12-16",
            "items": [
                {"id": "#41", "title": "Queue skips a member", "state": "closed", "severity": "Major", "retested": True},
                {"id": "#44", "title": "Label spacing", "state": "open", "severity": "Minor"},
            ],
        },
        "perf": [{"tool": "perf-k6", "report": "docs/qa/reports/perf-k6-2026-12-15.html", "date": "2026-12-15",
                  "verdict": "pass", "headline": "Holds 50 members within the SLOs"}],
        "coverage": {"report": "docs/qa/reports/coverage-report-2026-12-14.html", "date": "2026-12-14",
                     "verdict": "pass", "detail": "Lines 86% (threshold 80%)"},
        "signoff": {"by": "Product owner", "date": "2026-12-01", "link": "https://tracker.example.com/12"},
    }


def evidence(*reqs, **top):
    doc = {
        "schema": "readiness/1", "generated_at": "2026-12-16 14:05", "scope": "requirement",
        "settings": {"blocking_severities": ["Critical", "Major"], "max_evidence_age_days": 14},
        "requirements": list(reqs) or [ready_requirement()],
    }
    doc.update(top)
    return doc


class Base(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()

    def tearDown(self):
        self.ws.close()

    def build(self, doc):
        model, errors, warnings, review = rd.build(doc, self.ws.root)
        self.assertEqual(errors, [], errors)
        return model, warnings, review

    def errors_of(self, doc):
        model, errors, _, _ = rd.build(doc, self.ws.root)
        self.assertIsNone(model)
        return errors

    def item(self, model, item_id, req=0):
        return next(i for i in model["requirements"][req]["items"] if i["id"] == item_id)

    def status(self, req_raw, item_id, **top):
        model, _, _ = self.build(evidence(req_raw, **top))
        return self.item(model, item_id)["status"]


class MindmapTest(unittest.TestCase):
    def setUp(self):
        self.model, errors, self.warnings = rd.parse_mindmap(read("loans-mindmap.txt"))
        self.assertEqual(errors, [])

    def test_cases_are_numbered_in_mindmap_order_with_group_and_area(self):
        cases = self.model["cases"]
        self.assertEqual([c["case"] for c in cases], list(range(1, 10)))
        self.assertEqual([c["tag"] for c in cases], ["E2E", "E2E", "API", "API", "API", "E2E-COSTLY", "UNIT", "API", "MANUAL"])
        self.assertEqual((cases[0]["group"], cases[0]["area"]), ("Happy path", "Book page"))
        self.assertEqual((cases[4]["group"], cases[4]["area"]), ("Edge cases", ""))
        self.assertEqual(cases[7]["group"], "Non-functional")
        self.assertEqual(self.model["id"], "LIB-12")

    def test_open_questions_and_non_functional_items(self):
        self.assertEqual(self.model["open_questions"][0], "Can a member hold more than 3 reservations at once?")
        self.assertEqual(len(self.model["open_questions"]), 2)
        self.assertEqual([n["performance"] for n in self.model["non_functional"]], [True, False])
        self.assertTrue(self.model["perf_applicable"])

    def test_old_branch_names_are_accepted(self):
        model, errors, _ = rd.parse_mindmap(read("legacy-mindmap.txt"))
        self.assertEqual(errors, [])
        self.assertEqual([(c["tag"], c["group"]) for c in model["cases"]], [("API", "Happy path"), ("E2E", "Edge cases")])
        self.assertEqual(model["non_functional"], [])
        self.assertFalse(model["perf_applicable"])
        self.assertEqual(model["open_questions"], [])

    def test_spaces_in_the_indentation_are_an_error(self):
        _, errors, _ = rd.parse_mindmap("REQ-1 - Title\n  Scenarios\n")
        self.assertTrue(any("spaces" in e for e in errors), errors)

    def test_an_untagged_case_is_counted_and_flagged(self):
        text = "REQ-1 - T\n\tScenarios\n\t\tHappy path\n\t\t\tVerify a thing\n\t\t\t\tExpected results:\n\t\t\t\t\t1- Done.\n"
        model, errors, warnings = rd.parse_mindmap(text)
        self.assertEqual(errors, [])
        self.assertEqual(model["cases"][0]["tag"], "")
        self.assertTrue(any("no classification tag" in w for w in warnings))

    def test_performance_words(self):
        for text, expected in (("answers in under 300 ms at the 95th percentile", True), ("p95 under 1.5 s", True),
                               ("Largest Contentful Paint (LCP) is good", True), ("works with a screen reader", False),
                               ("passes an automated WCAG 2.2 AA scan", False), ("shows a loading spinner", False)):
            self.assertEqual(bool(rd.PERF_RE.search(text)), expected, text)


class StatusTest(unittest.TestCase):
    def test_every_tool_vocabulary_is_normalised(self):
        expected = {
            # TestRail
            "Passed": "passed", "Blocked": "blocked", "Untested": "not_run", "Retest": "not_run", "Failed": "failed",
            # Azure Test Plans
            "Not applicable": "not_applicable", "Paused": "not_run", "In progress": "not_run", "Active": "not_run",
            # Qase
            "skipped": "not_run", "invalid": "not_run",
            # Xray
            "PASSED": "passed", "FAILED": "failed", "TODO": "not_run", "EXECUTING": "not_run", "ABORTED": "not_run",
            # Zephyr Scale
            "Pass": "passed", "Fail": "failed", "Not Executed": "not_run", "In Progress": "not_run",
            "N/A": "not_applicable",
        }
        for raw, norm in expected.items():
            self.assertEqual(rd.norm_status(raw), norm, raw)
        self.assertIsNone(rd.norm_status("Sort of"))


class CasesExecutedTest(Base):
    def test_met_when_every_case_in_scope_has_a_result(self):
        self.assertEqual(self.status(ready_requirement(), "cases-executed"), "met")

    def test_not_met_when_a_case_has_no_result(self):
        req = ready_requirement()
        req["manual_results"] = [m for m in req["manual_results"] if m["case"] != 9]
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "cases-executed")
        self.assertEqual(item["status"], "not_met")
        self.assertIn("#9", item["reason"])

    def test_an_unknown_status_counts_as_not_run_and_is_flagged(self):
        req = ready_requirement()
        req["manual_results"][2]["status"] = "Sort of"
        model, warnings, review = self.build(evidence(req))
        self.assertEqual(self.item(model, "cases-executed")["status"], "not_met")
        self.assertTrue(any("unknown status" in w for w in warnings))
        self.assertTrue(review)

    def test_a_manual_result_can_name_its_case_by_title(self):
        req = ready_requirement()
        req["manual_results"][2] = {"title": "  verify the reservation flow works with a SCREEN reader. ", "status": "Pass"}
        self.assertEqual(self.status(req, "cases-executed"), "met")

    def test_a_performance_report_is_the_result_of_the_cases_it_measured(self):
        req = ready_requirement()
        req["manual_results"] = [m for m in req["manual_results"] if m["case"] != 8]
        self.assertEqual(self.status(req, "cases-executed"), "not_met")
        req["perf"][0]["cases"] = [8]
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "cases-executed")
        self.assertEqual(item["status"], "met")
        self.assertIn(("perf-k6: docs/qa/reports/perf-k6-2026-12-15.html", "result of #8"),
                      [(e["label"], e["detail"]) for e in item["evidence"]])
        req_model = model["requirements"][0]
        self.assertEqual([p["verdict"] for p in req_model["cases"][7]["perf"]], ["pass"])
        self.assertEqual(req_model["case_counts"]["measured"], 1)
        req["perf"][0]["verdict"] = "fail"  # still executed: the failure counts against perf-checked
        model, _, _ = self.build(evidence(req))
        self.assertEqual(self.item(model, "cases-executed")["status"], "met")
        self.assertEqual(self.item(model, "perf-checked")["status"], "not_met")

    def test_no_evidence_without_any_result(self):
        req = ready_requirement()
        for key in ("manual_results", "results", "trace"):
            del req[key]
        self.assertEqual(self.status(req, "cases-executed"), "no_evidence")

    def test_not_applicable_when_no_case_is_in_scope(self):
        self.ws.write("legacy.txt", read("legacy-mindmap.txt"))
        req = {"id": "LIB-3", "title": "Renew a loan", "mindmap": "legacy.txt"}
        status = self.status(req, "cases-executed", settings={"include_tags": ["MANUAL"]})
        self.assertEqual(status, "not_applicable")


class AutomationTracedTest(Base):
    def test_met_with_tests_or_a_reason_for_every_e2e_and_api_case(self):
        model, _, _ = self.build(evidence(ready_requirement()))
        item = self.item(model, "automation-traced")
        self.assertEqual(item["status"], "met")
        self.assertIn("5 of 6", item["reason"])

    def test_not_met_when_a_case_is_missing(self):
        req = ready_requirement()
        req["trace"] = [t for t in req["trace"] if t["case"] != 5]
        self.assertEqual(self.status(req, "automation-traced"), "not_met")

    def test_no_evidence_without_traceability(self):
        req = ready_requirement()
        del req["trace"]
        self.assertEqual(self.status(req, "automation-traced"), "no_evidence")

    def test_not_applicable_without_e2e_or_api_cases(self):
        self.ws.write("manual.txt", "REQ-9 - Manual only\n\tScenarios\n\t\tHappy path\n\t\t\t[MANUAL] Verify the leaflet reads well\n"
                      "\t\t\t\tExpected results:\n\t\t\t\t\t1- It reads well.\n")
        req = {"id": "REQ-9", "title": "Manual only", "mindmap": "manual.txt"}
        model, _, _ = self.build(evidence(req))
        self.assertEqual(self.item(model, "automation-traced")["status"], "not_applicable")
        self.assertEqual(self.item(model, "specs-green")["status"], "not_applicable")


class SpecsGreenTest(Base):
    def with_runs(self, change):
        data = runs_data()
        change(data)
        self.ws.write("runs.json", json.dumps(data))

    def test_met_when_every_traced_test_passed_in_ci(self):
        self.assertEqual(self.status(ready_requirement(), "specs-green"), "met")

    def test_not_met_when_a_traced_test_failed_in_ci(self):
        def fail_firefox(data):
            for t in data["runs"][1]["tests"]:
                if t["id"] == E2E_CANCEL + " [firefox]":
                    t["outcome"] = "failed"
        self.with_runs(fail_firefox)
        model, _, _ = self.build(evidence(ready_requirement()))
        item = self.item(model, "specs-green")
        self.assertEqual(item["status"], "not_met")
        self.assertTrue(any("failed in CI #812" in d for d in item["details"]))

    def test_flaky_is_not_a_pass(self):
        def flaky(data):
            for t in data["runs"][1]["tests"]:
                if t["id"] == API_QUEUE:
                    t["outcome"] = "flaky"
        self.with_runs(flaky)
        model, _, _ = self.build(evidence(ready_requirement()))
        item = self.item(model, "specs-green")
        self.assertEqual(item["status"], "not_met")
        self.assertTrue(any("passed only on retry" in d for d in item["details"]))

    def test_no_evidence_with_local_runs_only(self):
        self.with_runs(lambda data: data["runs"][1].update(source="local"))
        model, _, _ = self.build(evidence(ready_requirement()))
        item = self.item(model, "specs-green")
        self.assertEqual(item["status"], "no_evidence")
        self.assertIn("no CI results", item["reason"])

    def test_no_evidence_when_a_traced_test_is_in_no_ci_run(self):
        req = ready_requirement()
        req["trace"][2]["tests"] = [LOCAL_ONLY]
        self.assertEqual(self.status(req, "specs-green"), "no_evidence")

    def test_not_applicable_when_nothing_is_automated(self):
        req = ready_requirement()
        req["trace"] = [{"case": t["case"], "not_automated": "Checked by hand"} for t in req["trace"]]
        self.assertEqual(self.status(req, "specs-green"), "not_applicable")

    def test_no_evidence_without_results(self):
        req = ready_requirement()
        del req["results"]
        self.assertEqual(self.status(req, "specs-green"), "no_evidence")


class DefectsTest(Base):
    def test_met_when_only_non_blocking_bugs_are_open(self):
        self.assertEqual(self.status(ready_requirement(), "defects-closed"), "met")

    def test_not_met_with_an_open_blocking_bug(self):
        req = ready_requirement()
        req["defects"]["items"][1]["severity"] = "major"
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "defects-closed")
        self.assertEqual(item["status"], "not_met")
        self.assertIn("#44", item["reason"])

    def test_not_met_when_a_closed_blocking_bug_was_not_retested(self):
        req = ready_requirement()
        req["defects"]["items"][0]["retested"] = False
        self.assertEqual(self.status(req, "defects-closed"), "not_met")

    def test_no_evidence_when_the_retest_is_not_recorded(self):
        req = ready_requirement()
        del req["defects"]["items"][0]["retested"]
        self.assertEqual(self.status(req, "defects-closed"), "no_evidence")

    def test_no_evidence_for_an_open_bug_without_severity(self):
        req = ready_requirement()
        del req["defects"]["items"][1]["severity"]
        model, _, review = self.build(evidence(req))
        self.assertEqual(self.item(model, "defects-closed")["status"], "no_evidence")
        self.assertTrue(any("#44" in r for r in review))

    def test_not_met_when_a_failed_case_has_no_bug(self):
        req = ready_requirement()
        req["manual_results"][2]["status"] = "Failed"
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "defects-closed")
        self.assertEqual(item["status"], "not_met")
        self.assertIn("#9", item["reason"])
        req["manual_results"][2]["bug"] = "#44"
        model, _, _ = self.build(evidence(req))
        self.assertEqual(self.item(model, "defects-closed")["status"], "met")

    def test_met_when_the_query_found_nothing(self):
        req = ready_requirement()
        req["defects"]["items"] = []
        self.assertEqual(self.status(req, "defects-closed"), "met")

    def test_no_evidence_without_a_defect_list(self):
        req = ready_requirement()
        del req["defects"]
        self.assertEqual(self.status(req, "defects-closed"), "no_evidence")

    def test_a_linked_bug_missing_from_the_list_is_a_warning(self):
        req = ready_requirement()
        req["manual_results"][2].update(status="Failed", bug="#99")
        _, warnings, _ = self.build(evidence(req))
        self.assertTrue(any("#99" in w for w in warnings))

    def test_an_unfiled_bug_counts_as_open_until_its_fix_is_retested(self):
        req = ready_requirement()
        bug = {"id": "docs/qa/bugs/queue-skips-bug.md", "title": "Queue skips a member", "state": "unfiled",
               "severity": "Major"}
        req["defects"]["items"].append(bug)
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "defects-closed")
        self.assertEqual(item["status"], "not_met")
        self.assertIn("not filed in the tracker, at a blocking severity", item["reason"])
        bug["retested"] = True
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "defects-closed")
        self.assertEqual(item["status"], "met")
        self.assertIn("not filed in the tracker, its fix re-tested: docs/qa/bugs/queue-skips-bug.md (Major)", item["details"])
        bug.update(severity="Minor", retested=False)
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "defects-closed")
        self.assertEqual(item["status"], "met")
        self.assertIn("not filed in the tracker, not blocking: docs/qa/bugs/queue-skips-bug.md (Minor)", item["details"])
        del bug["severity"]
        model, _, review = self.build(evidence(req))
        self.assertEqual(self.item(model, "defects-closed")["status"], "no_evidence")
        self.assertTrue(any("queue-skips-bug.md has no known severity" in r for r in review))

    def test_a_defect_is_open_closed_or_unfiled(self):
        req = ready_requirement()
        req["defects"]["items"][0]["state"] = "resolved"
        self.assertTrue(any("open, closed or unfiled" in e for e in self.errors_of(evidence(req))))


class PerfAndCoverageTest(Base):
    def test_perf_verdicts(self):
        req = ready_requirement()
        self.assertEqual(self.status(req, "perf-checked"), "met")
        req["perf"][0]["verdict"] = "fail"
        self.assertEqual(self.status(req, "perf-checked"), "not_met")
        req["perf"][0]["verdict"] = "warn"
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "perf-checked")
        self.assertEqual(item["status"], "met")
        self.assertIn("warnings", item["reason"])

    def test_perf_no_evidence_when_the_mindmap_has_a_performance_item(self):
        req = ready_requirement()
        del req["perf"]
        self.assertEqual(self.status(req, "perf-checked"), "no_evidence")

    def test_perf_cases_must_be_case_numbers_of_the_mindmap(self):
        for bad in ([99], "8", [], [True]):
            req = ready_requirement()
            req["perf"][0]["cases"] = bad
            self.assertTrue(any("perf[0]: case" in e for e in self.errors_of(evidence(req))), bad)
        req = ready_requirement()
        for key in ("mindmap", "trace", "manual_results"):
            del req[key]
        req["perf"][0]["cases"] = [8]
        self.assertTrue(any("cases need the mindmap" in e for e in self.errors_of(evidence(req))))

    def test_perf_not_applicable_without_a_performance_item(self):
        self.ws.write("legacy.txt", read("legacy-mindmap.txt"))
        req = {"id": "LIB-3", "title": "Renew a loan", "mindmap": "legacy.txt"}
        self.assertEqual(self.status(req, "perf-checked"), "not_applicable")

    def test_perf_applicability_override(self):
        req = ready_requirement()
        del req["perf"]
        req["applicability"] = {"perf-checked": {"applicable": False, "reason": "Covered by the release-wide load test"}}
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "perf-checked")
        self.assertEqual(item["status"], "not_applicable")
        self.assertEqual(item["reason"], "Covered by the release-wide load test")
        req["applicability"]["perf-checked"] = {"applicable": False}
        self.assertTrue(any("reason" in e for e in self.errors_of(evidence(req))))

    def test_coverage(self):
        req = ready_requirement()
        self.assertEqual(self.status(req, "coverage-threshold"), "met")
        req["coverage"]["verdict"] = "fail"
        self.assertEqual(self.status(req, "coverage-threshold"), "not_met")
        del req["coverage"]
        self.assertEqual(self.status(req, "coverage-threshold"), "no_evidence")

    def test_coverage_must_be_one_object_with_pass_or_fail(self):
        req = ready_requirement()
        req["coverage"] = [req["coverage"]]
        self.assertTrue(self.errors_of(evidence(req)))
        req = ready_requirement()
        req["coverage"]["verdict"] = "amber"
        self.assertTrue(any("verdict" in e for e in self.errors_of(evidence(req))))


class DorItemsTest(Base):
    def test_open_questions(self):
        self.assertEqual(self.status(ready_requirement(), "open-questions"), "met")
        self.ws.write("mindmap.txt", read("loans-mindmap.txt"))
        model, _, _ = self.build(evidence(ready_requirement()))
        item = self.item(model, "open-questions")
        self.assertEqual(item["status"], "not_met")
        self.assertEqual(len(item["details"]), 2)
        req = ready_requirement()
        for key in ("mindmap", "trace", "manual_results"):
            del req[key]
        self.assertEqual(self.status(req, "open-questions"), "no_evidence")

    def test_signoff(self):
        req = ready_requirement()
        self.assertEqual(self.status(req, "signoff"), "met")
        del req["signoff"]
        self.assertEqual(self.status(req, "signoff"), "no_evidence")
        req["signoff"] = {"date": "2026-12-01"}
        self.assertTrue(any("signoff" in e for e in self.errors_of(evidence(req))))


class CustomItemsAndWaiversTest(Base):
    DOD = [{"id": "cases-executed"}, {"id": "security-review", "text": "The security review is recorded", "check": "manual"}]

    def test_a_manual_item_needs_the_teams_confirmation(self):
        req = ready_requirement()
        self.assertEqual(self.status(req, "security-review", dod=self.DOD), "no_evidence")
        req["manual_items"] = {"security-review": {"status": "met", "by": "Security lead", "date": "2026-12-15"}}
        self.assertEqual(self.status(req, "security-review", dod=self.DOD), "met")
        req["manual_items"]["security-review"]["status"] = "not_met"
        self.assertEqual(self.status(req, "security-review", dod=self.DOD), "not_met")

    def test_the_checklist_replaces_the_default_one(self):
        model, _, _ = self.build(evidence(ready_requirement(), dod=self.DOD))
        self.assertEqual([i["id"] for i in model["requirements"][0]["items"]], ["cases-executed", "security-review"])

    def test_checklist_errors(self):
        self.assertTrue(self.errors_of(evidence(ready_requirement(), dod=[{"id": "my-item"}])))
        self.assertTrue(self.errors_of(evidence(ready_requirement(), dod=[{"id": "x", "check": "nope", "text": "X"}])))
        self.assertTrue(self.errors_of(evidence(ready_requirement(), dod=["signoff", "signoff"])))

    def test_a_waiver_is_shown_and_never_counted_as_met(self):
        req = ready_requirement()
        del req["coverage"]
        req["waivers"] = [{"item": "coverage-threshold", "reason": "No coverage tooling for this service yet",
                           "approved_by": "Engineering manager", "date": "2026-12-15"}]
        model, _, _ = self.build(evidence(req))
        item = self.item(model, "coverage-threshold")
        self.assertEqual((item["status"], item["underlying"]), ("waived", "no_evidence"))
        self.assertEqual(model["verdict"], "ready")
        self.assertEqual(model["requirements"][0]["counts"]["met"], 7)
        self.assertTrue(any("Waived by Engineering manager" in s for s in model["sentences"]))

    def test_a_waiver_on_a_met_item_is_not_applied(self):
        req = ready_requirement()
        req["waivers"] = [{"item": "signoff", "reason": "r", "approved_by": "PO", "date": "2026-12-15"}]
        model, warnings, _ = self.build(evidence(req))
        self.assertEqual(self.item(model, "signoff")["status"], "met")
        self.assertTrue(any("waiver was not applied" in w for w in warnings))

    def test_a_waiver_needs_who_approved_it(self):
        req = ready_requirement()
        req["waivers"] = [{"item": "signoff", "reason": "r", "date": "2026-12-15"}]
        self.assertTrue(any("approved_by" in e for e in self.errors_of(evidence(req))))


class VerdictTest(Base):
    def test_ready(self):
        model, _, _ = self.build(evidence(ready_requirement()))
        self.assertEqual(model["verdict"], "ready")
        self.assertEqual(model["verdict_label"], "Ready per the Definition of Done")

    def test_not_met_beats_no_evidence(self):
        req = ready_requirement()
        del req["coverage"]  # no evidence
        self.assertEqual(self.build(evidence(req))[0]["verdict"], "incomplete")
        req["perf"][0]["verdict"] = "fail"  # not met
        self.assertEqual(self.build(evidence(req))[0]["verdict"], "not_ready")

    def test_a_release_takes_the_worst_requirement(self):
        incomplete = ready_requirement()
        incomplete.update(id="LIB-13")
        del incomplete["signoff"]
        doc = evidence(ready_requirement(), incomplete, scope="release", release={"name": "R1.4"})
        model, _, _ = self.build(doc)
        self.assertEqual(model["verdict"], "incomplete")
        self.assertIn("1 with incomplete evidence", model["sentences"][0])
        blocked = ready_requirement()
        blocked.update(id="LIB-14")
        blocked["coverage"]["verdict"] = "fail"
        doc["requirements"].append(blocked)
        model, _, _ = self.build(doc)
        self.assertEqual(model["verdict"], "not_ready")
        self.assertEqual(model["title"], "Release R1.4")

    def test_scope_errors(self):
        two = ready_requirement(), dict(ready_requirement(), id="LIB-13")
        self.assertTrue(self.errors_of(evidence(*two)))
        self.assertTrue(self.errors_of(evidence(ready_requirement(), scope="release")))
        self.assertTrue(self.errors_of(evidence(ready_requirement(), generated_at="soon")))
        self.assertTrue(self.errors_of({"schema": "something-else"}))

    def test_the_report_never_says_go_or_no_go(self):
        model, _, _ = self.build(evidence(ready_requirement()))
        text = json.dumps(model).lower() + rd.render_md(model).lower()
        self.assertNotIn("no-go", text)
        self.assertNotIn("go/no", text)
        self.assertIn("belongs to the stakeholder", text)


class StaleTest(Base):
    def test_old_evidence_is_flagged_but_keeps_its_status(self):
        req = ready_requirement()
        req["perf"][0]["date"] = "2026-11-20"
        model, _, review = self.build(evidence(req))
        item = self.item(model, "perf-checked")
        self.assertEqual(item["status"], "met")
        self.assertTrue(item["evidence"][0]["stale"])
        self.assertEqual(item["evidence"][0]["age_days"], 26)
        self.assertTrue(model["requirements"][0]["stale"])
        self.assertTrue(any("older than the agreed age" in s for s in model["sentences"]))
        self.assertTrue(any("stale" in r for r in review))

    def test_a_sign_off_does_not_go_stale(self):
        req = ready_requirement()
        req["signoff"]["date"] = "2026-10-01"
        model, _, _ = self.build(evidence(req))
        self.assertFalse(self.item(model, "signoff")["evidence"][0]["stale"])
        self.assertEqual(model["requirements"][0]["stale"], [])

    def test_a_report_cited_by_two_items_is_listed_once(self):
        req = ready_requirement()
        req["perf"][0].update(date="2026-11-20", cases=[8])
        model, _, review = self.build(evidence(req))
        self.assertTrue(self.item(model, "cases-executed")["evidence"][-1]["stale"])
        self.assertEqual(len([s for s in model["requirements"][0]["stale"] if "perf-k6" in s]), 1)
        self.assertEqual(len([r for r in review if "perf-k6" in r]), 1)


class TraceTest(Base):
    def rows(self, req):
        model, warnings, _ = self.build(evidence(req))
        return {r["case"]: r for r in model["requirements"][0]["cases"]}, warnings

    def test_an_id_without_project_matches_every_project(self):
        data = runs_data()
        for t in data["runs"][1]["tests"]:
            if t["id"] == E2E_RESERVE + " [firefox]":
                t["outcome"] = "failed"
        self.ws.write("runs.json", json.dumps(data))
        rows, _ = self.rows(ready_requirement())
        self.assertEqual(rows[1]["ci"], "failed")  # worst of chromium (passed) and firefox (failed)
        req = ready_requirement()
        req["trace"][0]["tests"] = [E2E_RESERVE + " [chromium]"]
        rows, _ = self.rows(req)
        self.assertEqual(rows[1]["ci"], "passed")

    def test_latest_skips_runs_where_the_test_did_not_run(self):
        data = runs_data()
        for t in data["runs"][1]["tests"]:
            if t["id"].startswith(E2E_CANCEL):
                t["outcome"] = "skipped"
        self.ws.write("runs.json", json.dumps(data))
        rows, _ = self.rows(ready_requirement())
        self.assertEqual(rows[2]["automated"], "failed")  # the older local run, where it executed
        self.assertEqual(rows[2]["ci"], "skipped")  # the newest CI run counts as it is

    def test_unknown_ids_warn_and_all_unknown_is_an_error(self):
        req = ready_requirement()
        req["trace"][0]["tests"] = ["tests/e2e/nowhere.spec.ts::Nothing"]
        _, warnings = self.rows(req)
        self.assertTrue(any("not found in the results" in w for w in warnings))
        req = ready_requirement()
        for t in req["trace"]:
            if "tests" in t:
                t["tests"] = ["tests/e2e/nowhere.spec.ts::Nothing"]
        self.assertTrue(any("matches the results" in e for e in self.errors_of(evidence(req))))

    def test_duplicate_entries_merge_and_bad_entries_fail(self):
        req = ready_requirement()
        req["trace"].append({"case": 1, "tests": [E2E_CANCEL], "basis": "b", "confidence": "low"})
        model, warnings, review = self.build(evidence(req))
        row = model["requirements"][0]["cases"][0]
        self.assertEqual([t["id"] for t in row["tests"]], [E2E_RESERVE, E2E_CANCEL])
        self.assertEqual(row["confidence"], "low")
        self.assertTrue(any("traced more than once" in w for w in warnings))
        self.assertTrue(any("low confidence" in r for r in review))
        for bad in ({"case": 1, "tests": [E2E_RESERVE], "not_automated": "x"}, {"case": 1}, {"case": 99, "tests": [E2E_RESERVE]}):
            req = ready_requirement()
            req["trace"] = [bad]
            self.assertTrue(self.errors_of(evidence(req)), bad)

    def test_medium_and_low_confidence_go_to_review_with_the_basis(self):
        req = ready_requirement()
        req["trace"][3].update(confidence="medium", basis="asserts the notification, not who receives it")
        model, _, review = self.build(evidence(req))
        self.assertEqual([r for r in review if "confidence" in r],
                         ["requirement LIB-12: case #4 is mapped to its tests with medium confidence: "
                          "asserts the notification, not who receives it"])
        self.assertEqual(model["requirements"][0]["cases"][3]["basis"], ["asserts the notification, not who receives it"])
        req["trace"].append({"case": 4, "tests": [API_QUEUE], "basis": "shares the queue set-up", "confidence": "low"})
        _, _, review = self.build(evidence(req))
        self.assertEqual([r for r in review if "confidence" in r],  # one line per case, at its lowest confidence
                         ["requirement LIB-12: case #4 is mapped to its tests with low confidence: "
                          "asserts the notification, not who receives it; shares the queue set-up"])


class SuggestTest(unittest.TestCase):
    def setUp(self):
        self.mindmap, _, _ = rd.parse_mindmap(read("loans-mindmap.txt"))
        self.runs = runs_data()["runs"]

    def test_the_best_candidate_comes_first(self):
        out = rd.suggest(self.mindmap, self.runs, ["E2E", "API"], 3)
        top = {c["case"]: c["candidates"][0]["test"] for c in out["cases"] if c["candidates"]}
        self.assertEqual(top[1], E2E_RESERVE)
        self.assertEqual(top[2], E2E_CANCEL)
        self.assertEqual(top[3], API_QUEUE)
        self.assertEqual(top[4], API_NOTIFY)
        self.assertEqual(top[5], API_REFUSE)
        first = out["cases"][0]["candidates"][0]
        self.assertEqual(first["projects"], ["chromium", "firefox"])

    def test_suggestions_are_deterministic_and_ranked(self):
        a = rd.suggest(self.mindmap, self.runs, ["E2E", "API"], 3)
        b = rd.suggest(copy.deepcopy(self.mindmap), list(reversed(copy.deepcopy(self.runs))), ["E2E", "API"], 3)
        self.assertEqual(json.dumps(a["cases"]), json.dumps(b["cases"]))
        for c in a["cases"]:
            scores = [k["score"] for k in c["candidates"]]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertLessEqual(len(c["candidates"]), 3)

    def test_only_the_requested_tags(self):
        out = rd.suggest(self.mindmap, self.runs, ["UNIT"], 3)
        self.assertEqual([c["case"] for c in out["cases"]], [7])


class RenderTest(Base):
    def test_injected_json_is_escaped(self):
        model, _, _ = self.build(evidence(ready_requirement(), title="</script><img src=x onerror=alert(1)>",
                                          notes=["<b>&</b>"]))
        page = rd.render_html(model, TEMPLATE.read_text(encoding="utf-8"))
        self.assertNotIn("</script><img", page)
        self.assertIn("\\u003c/script\\u003e", page)
        self.assertIn("<title>&lt;/script&gt;&lt;img", page)
        self.assertNotIn("<b>&</b>", page)

    def test_template_has_both_placeholders(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("{{DATA_JSON}}", text)
        self.assertIn("{{TITLE_TEXT}}", text)
        self.assertNotRegex(text, r"(src|href)=[\"']https?://")  # no CDN, no network

    def test_markdown_has_the_verdict_and_every_item(self):
        req = ready_requirement()
        req["defects"]["items"][1]["title"] = "Pipe | in the title"
        model, _, _ = self.build(evidence(req))
        text = rd.render_md(model)
        self.assertIn("**Ready per the Definition of Done**", text)
        for item in model["requirements"][0]["items"]:
            self.assertIn(item["text"], text)
        self.assertIn("Pipe \\| in the title", text)
        self.assertIn("## Traceability", text)

    def test_release_markdown_has_a_section_per_requirement(self):
        other = ready_requirement()
        other.update(id="LIB-13", title="Cancel a reservation")
        model, _, _ = self.build(evidence(ready_requirement(), other, scope="release", release={"name": "R1.4"}))
        text = rd.render_md(model)
        self.assertIn("## Requirements", text)
        self.assertIn("## LIB-12 — Reserve a book that is on loan", text)
        self.assertIn("## LIB-13 — Cancel a reservation", text)

    def test_markdown_matrix_says_how_each_trace_was_confirmed(self):
        model, _, _ = self.build(evidence(ready_requirement()))
        text = rd.render_md(model)
        self.assertIn(E2E_RESERVE + " — mapping confidence high; basis: title match confirmed by reading the spec", text)
        self.assertNotIn("Performance |", text)  # no case is measured by a performance report

    def test_markdown_shows_performance_results_and_unfiled_bugs(self):
        req = ready_requirement()
        req["perf"][0]["cases"] = [8]
        req["defects"]["items"].append({"id": "docs/qa/bugs/label-bug.md", "title": "Label", "state": "unfiled",
                                        "severity": "Minor"})
        model, _, _ = self.build(evidence(req))
        text = rd.render_md(model)
        self.assertIn("1 measured by a performance report.", text)
        self.assertIn("| Pass (perf-k6, 2026-12-15) |", text)
        self.assertIn("| docs/qa/bugs/label-bug.md | Label | Not filed | Minor | No | Not recorded |", text)
        lines = text.splitlines()
        start = lines.index("| Case | Tag | Title | Automated tests | Latest automated | Latest CI | Manual result | "
                            "Performance | Bugs |")
        table = lines[start:lines.index("", start)]
        self.assertEqual(len(table), 11)  # header, separator and the 9 cases
        self.assertEqual({len(re.findall(r"(?<!\\)\|", line)) for line in table}, {10})


class ReportHygieneTest(Base):
    def test_only_the_file_name_of_the_results_reaches_the_report(self):
        req = ready_requirement()
        req["results"] = str(self.ws.root / "runs.json")
        model, _, _ = self.build(evidence(req))
        self.assertEqual(model["requirements"][0]["inputs"]["results"], "runs.json")
        self.assertNotIn(str(self.ws.root), json.dumps(model))

    def test_a_final_full_stop_does_not_survive_the_join(self):
        self.assertEqual(rd.short_list(["Coverage is under the bar.", "8 open questions", "Wait..."]),
                         "Coverage is under the bar; 8 open questions; Wait...")


class CliTest(unittest.TestCase):
    def test_check_prints_the_summary_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = sorted(Path(tmp).iterdir())
            proc = subprocess.run([sys.executable, str(SCRIPT), "build", str(FIXTURES / "evidence.json"),
                                   "--root", str(FIXTURES), "--check"], capture_output=True, text=True, cwd=tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(sorted(Path(tmp).iterdir()), before)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["verdict"], "not_ready")
        self.assertEqual(summary["requirements"][0]["items"]["defects-closed"], "not_met")
        self.assertEqual(summary["requirements"][0]["items"]["open-questions"], "not_met")

    def test_html_and_markdown_are_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            html_out, md_out = Path(tmp) / "out" / "r.html", Path(tmp) / "out" / "r.md"
            proc = run(["build", str(FIXTURES / "evidence.json"), "--root", str(FIXTURES),
                        "--html", str(html_out), "--md", str(md_out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("const DATA = {", html_out.read_text(encoding="utf-8"))
            self.assertIn("**Not ready**", md_out.read_text(encoding="utf-8"))
            self.assertEqual(sorted(json.loads(proc.stdout)["written"]), sorted([str(html_out), str(md_out)]))

    def test_exit_codes(self):
        self.assertEqual(run(["build", str(FIXTURES / "evidence.json"), "--root", str(FIXTURES)]).returncode, 2)
        self.assertEqual(run(["build", str(FIXTURES / "missing.json"), "--check"]).returncode, 2)
        self.assertEqual(run([]).returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"schema": "readiness/1", "scope": "requirement"}), encoding="utf-8")
            proc = run(["build", str(bad), "--check"])
            self.assertEqual(proc.returncode, 1)
            self.assertFalse(json.loads(proc.stdout)["ok"])
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(run(["build", str(bad), "--check"]).returncode, 1)

    def test_cases_and_suggest(self):
        proc = run(["cases", str(FIXTURES / "loans-mindmap.txt")])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(len(out["cases"]), 9)
        self.assertEqual([c["case"] for c in out["cases"] if not c["in_scope"]], [7])
        proc = run(["suggest", str(FIXTURES / "loans-mindmap.txt"), str(FIXTURES / "runs.json"), "--top", "1"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(all(len(c["candidates"]) <= 1 for c in json.loads(proc.stdout)["cases"]))
        self.assertEqual(run(["cases", str(FIXTURES / "runs.json")]).returncode, 2)  # not a .txt mindmap
        self.assertEqual(run(["cases", str(FIXTURES / "loans-mindmap.txt"), "--include", "NOPE"]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
