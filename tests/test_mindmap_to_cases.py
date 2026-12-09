"""Tests for skills/test-suite-export/scripts/mindmap_to_cases.py (standard library only)."""

import csv
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "test-suite-export"
SCRIPT = SKILL / "scripts" / "mindmap_to_cases.py"
FIXTURES = ROOT / "tests" / "fixtures" / "test-suite-export"
FORMAT_DOC = ROOT / "skills" / "test-strategy-mindmap" / "references" / "mindmap-format.md"

sys.path.insert(0, str(SCRIPT.parent))
import mindmap_to_cases as m  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, check=False)


def load(name):
    root, errors, _ = m.read_mindmap(FIXTURES / name)
    assert not errors, errors
    return m.extract(root, set(), None, "", [])


STEPS = {
    "Verify a registered user can request a reset link from the Forgot password page": [
        "Open the Forgot password page",
        {"action": "Submit a registered email", "expected": "The confirmation message is shown"},
    ],
}


def with_steps(doc):
    for c in doc["cases"]:
        c["steps"] = STEPS.get(c["title"], ["Do the thing"])
    return doc


class ReferenceExampleTest(unittest.TestCase):
    def test_fixture_is_the_example_in_the_format_reference(self):
        section = FORMAT_DOC.read_text(encoding="utf-8").split("## Example", 1)[1]
        example = re.search(r"```\n(.*?)```", section, re.S).group(1)
        self.assertEqual((FIXTURES / "auth-042-mindmap.txt").read_text(encoding="utf-8"), example)


class ExtractTest(unittest.TestCase):
    def setUp(self):
        self.doc, self.by_tag, self.excluded, self.warnings = load("auth-042-mindmap.txt")

    def test_counts_and_suite(self):
        self.assertEqual(self.by_tag, {"E2E": 1, "API": 4, "E2E-COSTLY": 1, "UNIT": 0, "MANUAL": 1, "": 0})
        self.assertEqual(self.warnings, [])
        suite = self.doc["suite"]
        self.assertEqual((suite["id"], suite["title"], suite["slug"]),
                         ("AUTH-042", "Password reset via email link", "auth-042"))
        self.assertEqual(suite["name"], "AUTH-042 - Password reset via email link")
        self.assertEqual([e["name"] for e in suite["environments"]], ["DEV", "STAGING"])
        self.assertEqual(len(suite["test_data"]), 2)
        self.assertFalse(suite["test_data"][0].endswith(";"))
        self.assertEqual(len(suite["open_questions"]), 1)

    def test_case_fields(self):
        first, token = self.doc["cases"][0], self.doc["cases"][1]
        self.assertEqual(first["tag"], "E2E")
        self.assertEqual((first["group"], first["area"]), ("Happy path", "Forgot password page"))
        self.assertEqual(first["seq"], 1)
        self.assertEqual(first["expected"][0], "Submitting a registered email shows 'Check your inbox for a reset link'")
        self.assertEqual(token["area"], "Reset password API")
        self.assertEqual(len(token["expected"]), 3)
        self.assertTrue(all(not e.endswith((";", ".")) for c in self.doc["cases"] for e in c["expected"]))

    def test_groups_in_mindmap_order(self):
        self.assertEqual([c["group"] for c in self.doc["cases"]],
                         ["Happy path"] * 3 + ["Edge cases"] * 3 + ["Non-functional"])
        self.assertEqual(self.doc["cases"][3]["area"], "")

    def test_mm_and_html_give_the_same_cases_as_txt(self):
        for name in ("auth-042-mindmap.mm", "auth-042-mindmap.html"):
            with self.subTest(name):
                doc, by_tag, _, warnings = load(name)
                self.assertEqual(doc["cases"], self.doc["cases"])
                self.assertEqual(doc["suite"], self.doc["suite"])
                self.assertEqual((by_tag, warnings), (self.by_tag, []))

    def test_include_filter(self):
        root, _, _ = m.read_mindmap(FIXTURES / "auth-042-mindmap.txt")
        doc, by_tag, excluded, _ = m.extract(root, {"API", "MANUAL"}, None, "", [])
        self.assertEqual({c["tag"] for c in doc["cases"]}, {"API", "MANUAL"})
        self.assertEqual(len(doc["cases"]), 5)
        self.assertEqual(excluded, 2)
        self.assertEqual([c["seq"] for c in doc["cases"]], [1, 2, 3, 4, 5])

    def test_legacy_names_untagged_cases_data_and_steps(self):
        doc, by_tag, _, warnings = load("legacy-mindmap.txt")
        self.assertEqual(by_tag[""], 1)
        self.assertTrue(any("no classification tag" in w for w in warnings))
        case = doc["cases"][0]
        self.assertEqual(case["group"], "Edge cases")
        self.assertEqual(case["data"], ["A loan already renewed once"])
        self.assertEqual(case["steps"], ["Open the loan", "Press Renew"])
        self.assertEqual(case["expected"], ["The second renewal is refused with the message 'Renewal limit reached'"])
        self.assertEqual(doc["suite"]["test_data"], ["One member with 2 active loans"])
        self.assertEqual(doc["suite"]["id"], "")
        self.assertEqual(doc["suite"]["slug"], "library-loans-renewals")

    def test_spaces_and_unknown_tags_are_errors(self):
        _, errors, _ = m.parse_txt("ROOT-1 - x\n  Scenarios\n")
        self.assertTrue(any("spaces" in e for e in errors))
        _, errors, _ = m.parse_txt("ROOT-1 - x\n\t[WEB] Verify a thing\n")
        self.assertTrue(any("unknown tag" in e for e in errors))


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.doc = with_steps(load("auth-042-mindmap.txt")[0])
        self.doc["suite"]["prefix"] = "[Release 1] "
        self.doc["suite"]["labels"] = ["auth", "release-1"]

    def test_csv_shape(self):
        text = m.render_csv(self.doc, "suite+case")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], m.CSV_COLUMNS)
        self.assertEqual(len(rows), 8)
        row = dict(zip(rows[0], rows[1]))
        self.assertEqual(row["Suite"], "[Release 1] AUTH-042 - Password reset via email link")
        self.assertEqual(row["Type"], "[E2E]")
        self.assertEqual(row["Layer"], "UI")
        self.assertEqual(row["Labels"], "auth,release-1,e2e")
        self.assertEqual(row["Steps"], "1. Open the Forgot password page\n2. Submit a registered email")
        self.assertTrue(row["Expected result"].startswith("1. Submitting a registered email"))
        self.assertTrue(row["Preconditions"].startswith("Environments: DEV, STAGING\nOne active user"))
        case_only = list(csv.reader(io.StringIO(m.render_csv(self.doc, "case"))))
        self.assertEqual(case_only[1][case_only[0].index("Preconditions")], "")

    def test_csv_blocks_formula_cells(self):
        self.doc["cases"][0]["title"] = "=HYPERLINK(\"x\")"
        rows = list(csv.reader(io.StringIO(m.render_csv(self.doc, "case"))))
        self.assertEqual(rows[1][3], "'=HYPERLINK(\"x\")")

    def test_markdown(self):
        text = m.render_md(self.doc, "case")
        self.assertTrue(text.startswith("# [Release 1] AUTH-042 - Password reset via email link\n"))
        self.assertIn("Environments: DEV, STAGING", text)
        self.assertIn("### 1. Verify a registered user can request a reset link", text)
        self.assertIn("2. Submit a registered email (expected: The confirmation message is shown)", text)
        self.assertIn("## Open questions", text)
        self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))
        self.assertNotIn("<!--", text)

    def test_qase_payload(self):
        errors = []
        payload = json.loads(m.render_qase(self.doc, 7, errors))
        self.assertEqual(errors, [])
        first = payload["cases"][0]
        self.assertEqual(first["suite_id"], 7)
        self.assertEqual(first["title"], self.doc["cases"][0]["title"])
        self.assertEqual(first["steps"][1], {"action": "Submit a registered email",
                                              "expected_result": "The confirmation message is shown"})
        last = payload["cases"][1]["steps"][-1]  # no per-step expected: the case's go on the last step
        self.assertIn("returns 204", last["expected_result"])
        self.assertIn("e2e", first["tags"])
        self.assertNotIn("suite_id", json.loads(m.render_qase(self.doc, None, []))["cases"][0])

    def test_azure_payload(self):
        warnings, errors = [], []
        self.doc["cases"][1]["steps"] = ["Send a | pipe"]
        payload = json.loads(m.render_azure(self.doc, warnings, errors))
        self.assertEqual(errors, [])
        self.assertEqual(payload["test_cases"][0]["steps"],
                         "1. Open the Forgot password page|\n2. Submit a registered email|The confirmation message is shown")
        self.assertTrue(payload["test_cases"][1]["steps"].startswith("1. Send a / pipe|"))
        self.assertEqual(len(warnings), 1)

    def test_validation(self):
        errors, warnings = m.validate(self.doc, True)
        self.assertEqual((errors, warnings), ([], []))
        self.doc["cases"][0]["steps"] = []
        errors, warnings = m.validate(self.doc, True)
        self.assertTrue(any("no steps" in e for e in errors))
        errors, warnings = m.validate(self.doc, False)
        self.assertEqual(errors, [])
        self.assertTrue(any("no steps" in w for w in warnings))
        self.doc["cases"][0]["steps"] = ["Do it <!-- REVIEW -->"]
        self.assertTrue(any("REVIEW marker" in e for e in m.validate(self.doc, False)[0]))
        self.assertTrue(m.validate({"version": 9}, False)[0])


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.mindmap = FIXTURES / "auth-042-mindmap.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def extract(self, *extra):
        return run("extract", self.mindmap, "--out", self.tmp / "cases.json", *extra)

    def test_extract_then_render_end_to_end(self):
        r = self.extract("--labels", "auth", "--prefix", "[R1] ")
        self.assertEqual(r.returncode, 0, r.stderr)
        summary = json.loads(r.stdout)
        self.assertEqual((summary["test_cases"], summary["suite"]["slug"]), (7, "auth-042"))
        cases_path = self.tmp / "cases.json"
        doc = json.loads(cases_path.read_text(encoding="utf-8"))
        for c in doc["cases"]:
            c["steps"] = ["Step for " + c["title"][:20]]
        cases_path.write_text(json.dumps(doc), encoding="utf-8")

        out = self.tmp / "out"
        r = run("render", cases_path, "--out-dir", out, "--format", "csv,md,qase,azure", "--require-steps")
        self.assertEqual(r.returncode, 0, r.stderr)
        names = sorted(p.name for p in out.iterdir())
        self.assertEqual(names, ["auth-042-azure-cases.json", "auth-042-qase-cases.json",
                                 "auth-042-test-cases.csv", "auth-042-test-cases.json",
                                 "auth-042-test-cases.md"])
        first = {p.name: p.read_bytes() for p in out.iterdir()}
        run("render", cases_path, "--out-dir", out, "--format", "csv,md,qase,azure", "--overwrite")
        self.assertEqual(first, {p.name: p.read_bytes() for p in out.iterdir()}, "output must be deterministic")

    def test_render_refuses_to_overwrite_and_supports_suffix(self):
        self.extract()
        out = self.tmp / "out"
        self.assertEqual(run("render", self.tmp / "cases.json", "--out-dir", out).returncode, 0)
        r = run("render", self.tmp / "cases.json", "--out-dir", out)
        self.assertEqual(r.returncode, 2)
        self.assertIn("pass --overwrite", r.stderr)
        self.assertEqual(run("render", self.tmp / "cases.json", "--out-dir", out, "--suffix", "v2").returncode, 0)
        self.assertTrue((out / "auth-042-v2-test-cases.csv").exists())

    def test_check_writes_nothing(self):
        r = run("extract", self.mindmap, "--check")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["written"], [])
        self.extract()
        r = run("render", self.tmp / "cases.json", "--check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["written"], [])

    def test_qase_without_steps_is_a_validation_error(self):
        self.extract()
        r = run("render", self.tmp / "cases.json", "--out-dir", self.tmp / "o", "--format", "qase")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])

    def test_exit_codes(self):
        bad = self.tmp / "bad.txt"
        bad.write_text("ROOT-1 - x\n  child\n", encoding="utf-8")
        self.assertEqual(run("extract", bad, "--check").returncode, 1)
        self.assertEqual(run("extract", self.tmp / "missing.txt", "--check").returncode, 2)
        image = self.tmp / "map.png"
        image.write_bytes(b"\x89PNG")
        r = run("extract", image, "--check")
        self.assertEqual(r.returncode, 2)
        self.assertIn("image or PDF", r.stderr)
        self.assertEqual(run("extract", self.mindmap).returncode, 2)  # --out missing
        self.assertEqual(run("extract", self.mindmap, "--check", "--include", "WEB").returncode, 2)
        self.assertEqual(run("render", self.tmp / "nope.json", "--check").returncode, 2)
        self.assertEqual(run("render", self.mindmap, "--check").returncode, 2)  # not JSON
        self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
