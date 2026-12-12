"""Tests for skills/skill-security-auditor/scripts/validate_checks.py (standard library only).

Broken check files are synthetic and use a fictional `frobnicate(` call.
"""

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
sys.path.insert(0, str(SKILL / "scripts"))
import validate_checks as vc  # noqa: E402

GOOD = {
    "id": "EX-01", "category": "code-execution",
    "title_en": "Toy check", "title_pt": "Check de teste",
    "plain_question_en": "Does this skill call the toy function?",
    "plain_question_pt": "Esta SKILL chama a função de teste?",
    "severity": "HIGH", "blocking": True, "applies_when": {"condition": "always"},
    "detection": [{"type": "regex", "patterns": [{
        "id": "EX-01-a", "regex": "frob[n]icate\\s{0,3}\\(", "contexts": ["code"],
        "on_match": "fail", "note_en": "toy pattern"}]}],
    "references": [{"catalog": "CWE", "id": "CWE-78"}],
    "remediation_en": "Remove the toy call from the scripts.",
    "remediation_pt": "Remova a chamada de teste dos scripts.",
    "false_positive_notes": "Toy check used only in tests.",
    "added_in": "1.0.0", "last_reviewed": "2026-12-10", "status": "active",
}


class ValidateChecksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vc-test-"))
        self.checks = self.tmp / "checks"
        self.checks.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_with(self, *checks, name="03-code-execution.json", fixtures=None):
        doc = {"schema": "checks/1", "category": "code-execution",
               "category_title_en": "Dangerous code execution", "category_title_pt": "Execução de código perigosa",
               "checks": list(checks)}
        (self.checks / name).write_text(json.dumps(doc), encoding="utf-8")
        return vc.validate(self.checks, fixtures, require_fixtures=False)

    def variant(self, **changes):
        c = copy.deepcopy(GOOD)
        c.update(changes)
        return c

    def assert_error(self, summary, fragment):
        self.assertFalse(summary["valid"])
        self.assertTrue(any(fragment in e for e in summary["errors"]), summary["errors"])

    def test_good_check_is_valid(self):
        summary = self.run_with(copy.deepcopy(GOOD))
        self.assertTrue(summary["valid"], summary["errors"])

    def test_unknown_reference(self):
        self.assert_error(self.run_with(self.variant(references=[{"catalog": "CWE", "id": "CWE-99999"}])),
                          "not in catalog-index.json")

    def test_do_not_use_reference(self):
        self.assert_error(self.run_with(self.variant(references=[{"catalog": "ATTACK", "id": "T1562"},
                                                                 {"catalog": "CWE", "id": "CWE-78"}])),
                          "do_not_use")

    def test_draft_only_reference(self):
        self.assert_error(self.run_with(self.variant(references=[{"catalog": "OWASP-AST", "id": "AST01"}])),
                          "not verified_draft")

    def test_pattern_matching_its_own_source(self):
        check = copy.deepcopy(GOOD)
        check["detection"][0]["patterns"][0]["regex"] = "frobnicate"
        self.assert_error(self.run_with(check), "matches its own source")

    def test_nested_quantifier(self):
        check = copy.deepcopy(GOOD)
        check["detection"][0]["patterns"][0]["regex"] = "(?:fro[b]+)+x"
        self.assert_error(self.run_with(check), "nested quantifier")

    def test_identical_languages(self):
        self.assert_error(self.run_with(self.variant(title_pt="Toy check")), "identical")

    def test_duplicate_id(self):
        self.assert_error(self.run_with(copy.deepcopy(GOOD), copy.deepcopy(GOOD)), "duplicate id")

    def test_unknown_param_and_rule(self):
        bad_param = self.variant(detection=[{"type": "builtin", "detector": "hidden_unicode", "params": {"colour": "red"}}])
        self.assert_error(self.run_with(bad_param), "unknown param")
        bad_rule = self.variant(detection=[{"type": "ast", "detector": "python_ast", "params": {"rules": ["teleport"]}}])
        self.assert_error(self.run_with(bad_rule), "unknown python_ast rule")

    def test_wrong_file_category(self):
        self.assert_error(self.run_with(copy.deepcopy(GOOD), name="05-credentials.json"), "file name category")

    def test_missing_not_applicable_text(self):
        self.assert_error(self.run_with(self.variant(applies_when={"condition": "has_code"})), "not_applicable_en")

    def test_fixture_coverage(self):
        fixtures = self.tmp / "fixtures"
        fixtures.mkdir()
        summary = self.run_with(copy.deepcopy(GOOD), fixtures=fixtures)
        self.assertEqual(summary["uncovered"], ["EX-01"])
        (fixtures / "toy.expected.json").write_text(json.dumps({"must_fail": ["EX-01"]}))
        self.assertEqual(self.run_with(copy.deepcopy(GOOD), fixtures=fixtures)["uncovered"], [])

    def test_real_catalogue_is_valid(self):
        summary = vc.validate(SKILL / "checks", None, require_fixtures=False)
        self.assertTrue(summary["valid"], summary["errors"][:10])
        self.assertEqual(summary["active"], 66)


if __name__ == "__main__":
    unittest.main()
