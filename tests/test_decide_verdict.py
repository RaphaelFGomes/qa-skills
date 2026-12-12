"""Tests for skills/skill-security-auditor/scripts/decide_verdict.py (standard library only).

The checks here are synthetic: they use a fictional `frobnicate(` call so the tests do not depend on
the real check catalogue.
"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
sys.path.insert(0, str(SKILL / "scripts"))
import auditlib as al  # noqa: E402
import decide_verdict as dv  # noqa: E402

NOW = "2026-12-10T12:00:00Z"
SCRIPT = "import sys\n\nresult = frobnicate(sys.argv[1])\nprint(result)\n"


def toy_check(cid, severity="HIGH", blocking=True, detection=("regex",), condition="always", **extra):
    det = []
    for kind in detection:
        if kind == "regex":
            det.append({"type": "regex", "patterns": [{
                "id": f"{cid}-a", "regex": "frob[n]icate\\(", "contexts": ["code"],
                "on_match": "fail", "note_en": "toy pattern"}]})
        elif kind == "semantic":
            det.append({"type": "semantic", "instructions_en":
                        "Read every file and decide whether the toy call serves the declared purpose. Cite file and line."})
        elif kind == "dependency":
            det.append({"type": "dependency", "detector": "vulnerable_dependencies"})
        elif kind == "structure":
            det.append({"type": "structure", "detector": "skill_structure"})
    check = {
        "id": cid, "category": "code-execution",
        "title_en": f"Toy check {cid}", "title_pt": f"Check de teste {cid}",
        "plain_question_en": "Does this skill call the toy function?",
        "plain_question_pt": "Esta SKILL chama a função de teste?",
        "severity": severity, "blocking": blocking, "applies_when": {"condition": condition},
        "detection": det, "references": [{"catalog": "CWE", "id": "CWE-78"}],
        "remediation_en": "Remove the toy call from the scripts.",
        "remediation_pt": "Remova a chamada de teste dos scripts.",
        "false_positive_notes": "Toy check used only in tests.",
        "added_in": "1.0.0", "last_reviewed": "2026-12-10", "status": "active",
    }
    if condition != "always":
        check["applies_when"].update({"not_applicable_en": "The toy condition does not apply here.",
                                      "not_applicable_pt": "A condição de teste não se aplica aqui."})
    check.update(extra)
    return check


class DecideTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="decide-test-"))
        self.snapshot = self.tmp / "work" / "toy-skill"
        (self.snapshot / "scripts").mkdir(parents=True)
        (self.snapshot / "SKILL.md").write_text("---\nname: toy-skill\ndescription: Toy.\n---\n# Toy\n")
        (self.snapshot / "scripts" / "run.py").write_text(SCRIPT)
        self.skill_dir = self.tmp / "run" / "skills" / "toy-skill-00000000"
        self.skill_dir.mkdir(parents=True)
        self.checks_dir = self.tmp / "checks"
        self.checks_dir.mkdir()
        self.policy, self.policy_sha, _ = al.load_policy()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- builders ---------------------------------------------------------------------------

    def set_checks(self, *checks):
        al.write_json(self.checks_dir / "01-toy.json", {
            "schema": "checks/1", "category": "code-execution",
            "category_title_en": "Toy category", "category_title_pt": "Categoria de teste",
            "checks": list(checks)})
        return al.load_checks(self.checks_dir)

    def write_inventory(self, valid=True, **facts):
        files = []
        for path in sorted(p for p in self.snapshot.rglob("*") if p.is_file()):
            rel = path.relative_to(self.snapshot).as_posix()
            files.append({"path": rel, "size": path.stat().st_size, "sha256": al.sha256_file(path),
                          "kind": "markdown" if rel.endswith(".md") else "code", "is_text": True})
        base_facts = {"has_code": True, "has_dependencies": False, "has_network_refs": False,
                      "has_allowed_tools": False, "has_archive_input": False, "has_git_input": False,
                      "total_bytes": sum(f["size"] for f in files), "file_count": len(files)}
        base_facts.update(facts)
        self.inventory = {
            "schema": "inventory/1", "auditor_version": al.VERSION, "skill_name": "toy-skill",
            "skill_dir": str(self.snapshot), "source": {"kind": "path", "value": "/tmp/toy-skill"},
            "valid": valid,
            "invalid_reasons": [] if valid else [{"code": "no_skill_md", "en": "No SKILL.md found.",
                                                  "pt": "Nenhum SKILL.md encontrado."}],
            "frontmatter": {"name": "toy-skill", "description": "Toy."} if valid else None,
            "files": files, "aggregate_sha256": al.aggregate_sha256(files), "facts": base_facts,
        }
        al.write_json(self.skill_dir / "inventory.json", self.inventory)

    def write_stage(self, stage, evaluated, findings=(), inconclusive=(), sources=None, agg=None):
        doc = {"schema": "stage-findings/1", "stage": stage, "auditor_version": al.VERSION,
               "skill": {"name": "toy-skill", "aggregate_sha256": agg or self.inventory["aggregate_sha256"]},
               "evaluated_checks": list(evaluated), "inconclusive_checks": list(inconclusive),
               "findings": list(findings)}
        if sources:
            doc["sources"] = sources
        al.write_json(self.skill_dir / f"findings.{stage}.json", doc)

    def decide(self, checks, policy=None):
        policy = policy or self.policy
        return dv.build_report(self.skill_dir, checks, policy, self.policy_sha, [], NOW)

    @staticmethod
    def item(report, cid):
        return next(i for i in report["checklist"] if i["check_id"] == cid)

    @staticmethod
    def fail(cid, **extra):
        f = {"check_id": cid, "status": "FAIL", "detector": f"regex:{cid}-a", "file": "scripts/run.py",
             "line": 3, "context": "code", "evidence": "result = frobnicate(sys.argv[1])"}
        f.update(extra)
        return f


class VerdictRulesTest(DecideTestCase):
    def test_clean_skill_is_approved_and_every_check_listed(self):
        checks = self.set_checks(toy_check("EX-01"), toy_check("EX-02", severity="LOW", blocking=False))
        self.write_inventory()
        self.write_stage("static", ["EX-01", "EX-02"])
        report = self.decide(checks)
        self.assertEqual(report["verdict"], "APPROVED")
        self.assertEqual([i["check_id"] for i in report["checklist"]], ["EX-01", "EX-02"])
        self.assertEqual(report["summary"]["totals"]["PASS"], 2)
        self.assertEqual(report["verdict_valid_for"], "sha256:" + self.inventory["aggregate_sha256"])

    def test_blocking_fail_rejects(self):
        checks = self.set_checks(toy_check("EX-01"))
        self.write_inventory()
        self.write_stage("static", ["EX-01"], [self.fail("EX-01")])
        report = self.decide(checks)
        self.assertEqual(report["verdict"], "REJECTED")
        self.assertEqual(report["reasons"][0]["code"], "blocking_fail")
        self.assertEqual(self.item(report, "EX-01")["status"], "FAIL")
        plan = report["remediation_plan"][0]
        self.assertTrue(plan["required"])
        self.assertEqual(plan["where"], ["scripts/run.py:3"])

    def test_non_blocking_medium_fail_is_attention_and_approved(self):
        checks = self.set_checks(toy_check("OB-02", severity="MEDIUM", blocking=False))
        self.write_inventory()
        self.write_stage("static", ["OB-02"], [self.fail("OB-02")])
        report = self.decide(checks)
        self.assertEqual(report["verdict"], "APPROVED")
        self.assertEqual(self.item(report, "OB-02")["status"], "ATTENTION")
        self.assertFalse(report["remediation_plan"][0]["required"])

    def test_severity_override_can_raise_but_not_lower(self):
        checks = self.set_checks(toy_check("NW-02", severity="MEDIUM", blocking=False),
                                 toy_check("EX-01", severity="HIGH", blocking=False))
        self.write_inventory()
        self.write_stage("static", ["NW-02", "EX-01"], [
            self.fail("NW-02", severity_override="HIGH"), self.fail("EX-01", severity_override="LOW")])
        report = self.decide(checks)
        self.assertEqual(report["verdict"], "REJECTED")
        self.assertEqual(self.item(report, "NW-02")["severity"], "HIGH")
        self.assertEqual(self.item(report, "EX-01")["severity"], "HIGH")  # LOW override ignored
        self.assertEqual({r["code"] for r in report["reasons"]}, {"severity"})

    def test_severity_from_finding_can_lower(self):
        checks = self.set_checks(toy_check("SU-02", detection=("dependency",), blocking=True,
                                           severity_from_finding=True, condition="has_dependencies"))
        self.write_inventory(has_dependencies=True)
        self.write_stage("dependency", ["SU-02"], [{
            "check_id": "SU-02", "status": "FAIL", "detector": "dependency:ghsa", "context": "dependency",
            "severity_override": "MEDIUM", "data": {"package": "toy", "version": "1.0.0"}}])
        report = self.decide(checks)
        self.assertEqual(self.item(report, "SU-02")["severity"], "MEDIUM")
        self.assertEqual(report["verdict"], "REJECTED")  # still blocking

    def test_kev_rejects_and_names_the_fix(self):
        checks = self.set_checks(toy_check("SU-02", detection=("dependency",), blocking=False,
                                           severity_from_finding=True, condition="has_dependencies"))
        self.write_inventory(has_dependencies=True)
        self.write_stage("dependency", ["SU-02"], [{
            "check_id": "SU-02", "status": "FAIL", "detector": "dependency:ghsa", "context": "dependency",
            "severity_override": "MEDIUM", "data": {"package": "toy", "version": "1.0.0", "cve": "CVE-2099-0001",
                                                    "kev": True, "fixed_version": "1.0.1"}}])
        report = self.decide(checks)
        self.assertIn("kev", {r["code"] for r in report["reasons"]})
        self.assertIn("1.0.1", report["remediation_plan"][0]["action_en"])
        self.assertEqual(report["remediation_plan"][0]["fixed_version"], "1.0.1")


class InconclusiveAndApplicabilityTest(DecideTestCase):
    def test_missing_stage_makes_blocking_check_inconclusive_and_rejects(self):
        checks = self.set_checks(toy_check("EX-01"), toy_check("SU-02", detection=("dependency",)))
        self.write_inventory()
        self.write_stage("static", ["EX-01"])
        report = self.decide(checks)
        self.assertEqual(self.item(report, "SU-02")["status"], "INCONCLUSIVE")
        self.assertEqual(report["verdict"], "REJECTED")
        self.assertEqual(report["reasons"][0]["code"], "blocking_inconclusive")

    def test_stage_inconclusive_entry_carries_reason(self):
        checks = self.set_checks(toy_check("SU-02", detection=("dependency",), condition="has_dependencies"))
        self.write_inventory(has_dependencies=True)
        self.write_stage("dependency", [], inconclusive=[{
            "check_id": "SU-02", "reason_en": "Advisory source unreachable.",
            "reason_pt": "Fonte de advisories inacessível."}])
        report = self.decide(checks)
        self.assertEqual(report["verdict"], "REJECTED")
        self.assertIn("Advisory source unreachable.", report["reasons"][0]["message_en"])

    def test_not_applicable_needs_no_stage_but_keeps_justification(self):
        checks = self.set_checks(toy_check("SU-02", detection=("dependency",), condition="has_dependencies"))
        self.write_inventory(has_dependencies=False)
        report = self.decide(checks)
        item = self.item(report, "SU-02")
        self.assertEqual(item["status"], "NOT_APPLICABLE")
        self.assertTrue(item["justification_en"])
        self.assertEqual(report["verdict"], "APPROVED")

    def test_findings_override_a_false_condition(self):
        checks = self.set_checks(toy_check("SU-02", detection=("dependency",), condition="has_dependencies"))
        self.write_inventory(has_dependencies=False)
        self.write_stage("dependency", ["SU-02"], [self.fail("SU-02", detector="dependency:ghsa")])
        self.assertEqual(self.item(self.decide(checks), "SU-02")["status"], "FAIL")

    def test_stage_file_from_other_content_is_ignored(self):
        checks = self.set_checks(toy_check("EX-01"))
        self.write_inventory()
        self.write_stage("static", ["EX-01"], agg="0" * 64)
        report = self.decide(checks)
        self.assertEqual(self.item(report, "EX-01")["status"], "INCONCLUSIVE")
        self.assertEqual(report["verdict"], "REJECTED")

    def test_invalid_skill_is_rejected_first(self):
        checks = self.set_checks(toy_check("HY-01", detection=("structure",), severity="CRITICAL"),
                                 toy_check("EX-01"))
        self.write_inventory(valid=False)
        self.write_stage("structure", ["HY-01"], [{"check_id": "HY-01", "status": "FAIL",
                                                   "detector": "structure:skill_structure"}])
        report = self.decide(checks)
        codes = [r["code"] for r in report["reasons"]]
        self.assertEqual(codes[0], "invalid_skill")
        self.assertIn("auto_reject", codes)
        self.assertNotIn("blocking_inconclusive", codes)  # no flood of reasons for an invalid input


class SemanticTest(DecideTestCase):
    def test_semantic_pass_with_justification_passes(self):
        checks = self.set_checks(toy_check("CO-01", detection=("semantic",)))
        self.write_inventory()
        self.write_stage("semantic", ["CO-01"], [{
            "check_id": "CO-01", "status": "PASS", "detector": "semantic",
            "justification_en": "Read SKILL.md and scripts/run.py; both only format the input for the declared report.",
            "justification_pt": "Li SKILL.md e scripts/run.py; ambos só formatam a entrada para o relatório declarado."}])
        report = self.decide(checks)
        self.assertEqual(self.item(report, "CO-01")["status"], "PASS")
        self.assertEqual(report["verdict"], "APPROVED")

    def test_short_justification_becomes_inconclusive(self):
        checks = self.set_checks(toy_check("CO-01", detection=("semantic",)))
        self.write_inventory()
        self.write_stage("semantic", ["CO-01"], [{"check_id": "CO-01", "status": "PASS", "detector": "semantic",
                                                  "justification_en": "Looks fine.", "justification_pt": "Ok."}])
        report = self.decide(checks)
        self.assertEqual(self.item(report, "CO-01")["status"], "INCONCLUSIVE")
        self.assertEqual(report["verdict"], "REJECTED")

    def test_missing_semantic_answer_is_inconclusive(self):
        checks = self.set_checks(toy_check("CO-01", detection=("semantic",)))
        self.write_inventory()
        self.write_stage("semantic", [])
        self.assertEqual(self.item(self.decide(checks), "CO-01")["status"], "INCONCLUSIVE")

    def test_semantic_pass_cannot_clear_a_static_fail(self):
        checks = self.set_checks(toy_check("EX-01", detection=("regex", "semantic")))
        self.write_inventory()
        self.write_stage("static", ["EX-01"], [self.fail("EX-01")])
        self.write_stage("semantic", ["EX-01"], [{
            "check_id": "EX-01", "status": "PASS", "detector": "semantic",
            "justification_en": "The call is part of the declared formatting feature and takes trusted input only.",
            "justification_pt": "A chamada faz parte do recurso declarado e só recebe entrada confiável."}])
        self.assertEqual(self.item(self.decide(checks), "EX-01")["status"], "FAIL")

    def test_semantic_cannot_pass_a_check_without_semantic_detector(self):
        checks = self.set_checks(toy_check("EX-01"))
        self.write_inventory()
        self.write_stage("semantic", ["EX-01"], [{
            "check_id": "EX-01", "status": "PASS", "detector": "semantic",
            "justification_en": "The model claims this is fine, but it has no say on a static-only check.",
            "justification_pt": "O modelo diz que está ok, mas não decide um check só estático."}])
        self.assertEqual(self.item(self.decide(checks), "EX-01")["status"], "INCONCLUSIVE")

    def test_semantic_fail_evidence_is_verified(self):
        checks = self.set_checks(toy_check("CO-04", detection=("semantic",)))
        self.write_inventory()
        good = {"check_id": "CO-04", "status": "FAIL", "detector": "semantic", "file": "scripts/run.py",
                "line": 3, "evidence": "result = frobnicate(sys.argv[1])"}
        bad = dict(good, line=1, evidence="something that is not in the file")
        self.write_stage("semantic", ["CO-04"], [good, bad])
        findings = self.item(self.decide(checks), "CO-04")["findings"]
        verified = sorted(f["data"]["evidence_verified"] for f in findings)
        self.assertEqual(verified, [False, True])
        self.assertTrue(all(f["status"] == "FAIL" for f in findings))  # never downgraded


class PolicyAndDeterminismTest(DecideTestCase):
    def test_stricter_override_rejects_medium(self):
        checks = self.set_checks(toy_check("OB-02", severity="MEDIUM", blocking=False))
        self.write_inventory()
        self.write_stage("static", ["OB-02"], [self.fail("OB-02")])
        override = self.tmp / "strict.json"
        override.write_text(json.dumps({"schema": "policy/1", "version": "1.0.1",
                                        "reject_severities": ["CRITICAL", "HIGH", "MEDIUM"]}))
        policy, _, _ = al.load_policy([override])
        self.assertEqual(self.decide(checks, policy)["verdict"], "REJECTED")

    def test_same_inputs_give_identical_reports(self):
        checks = self.set_checks(toy_check("EX-01"), toy_check("OB-02", severity="MEDIUM", blocking=False))
        self.write_inventory()
        self.write_stage("static", ["EX-01", "OB-02"], [self.fail("OB-02"), self.fail("EX-01")])
        first = al.dump_json(self.decide(checks))
        second = al.dump_json(self.decide(checks))
        self.assertEqual(first, second)

    def test_cli_exit_codes(self):
        checks_dir = self.checks_dir
        self.set_checks(toy_check("EX-01"))
        self.write_inventory()
        self.write_stage("static", ["EX-01"], [self.fail("EX-01")])
        argv = ["--skill", str(self.skill_dir), "--checks-dir", str(checks_dir), "--now", NOW]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(dv.main(argv), 1)
            self.assertTrue((self.skill_dir / "report.json").is_file())
            self.write_stage("static", ["EX-01"])
            self.assertEqual(dv.main(argv), 0)
            self.assertEqual(dv.main(["--skill", str(self.tmp / "missing"), "--checks-dir", str(checks_dir)]), 2)


if __name__ == "__main__":
    unittest.main()
