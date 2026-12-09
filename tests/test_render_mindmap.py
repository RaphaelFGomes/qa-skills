"""Tests for skills/test-strategy-mindmap/scripts/render_mindmap.py (standard library only)."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "test-strategy-mindmap"
SCRIPT = SKILL / "scripts" / "render_mindmap.py"
TEMPLATE = SKILL / "assets" / "template.html"
FORMAT_DOC = SKILL / "references" / "mindmap-format.md"

sys.path.insert(0, str(SCRIPT.parent))
import render_mindmap as rm  # noqa: E402


def example_from_format_doc():
    """The mindmap in the '## Example' section of the format reference."""
    text = FORMAT_DOC.read_text(encoding="utf-8")
    section = text.split("## Example", 1)[1]
    return re.search(r"```\n(.*?)```", section, re.S).group(1)


def run(args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False
    )


class FormatReferenceTest(unittest.TestCase):
    def test_reference_example_is_valid_and_warning_free(self):
        root, errors = rm.parse(example_from_format_doc())
        self.assertEqual(errors, [])
        summary, warnings = rm.analyse(root)
        self.assertEqual(warnings, [])
        self.assertGreater(summary["test_cases"], 0)

    def test_template_colours_match_script(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        for category, colour in rm.TAGS.values():
            self.assertRegex(template, rf"'{re.escape(category)}':\s*'{colour}'")


class ParseTest(unittest.TestCase):
    def test_rejects_spaces_blank_lines_jumps_and_bad_tags(self):
        bad = "Root\n  Strategy\n\n\t\t\tToo deep\n\t[E2EE] Typo\n\t[API]No space\n"
        _, errors = rm.parse(bad)
        joined = "\n".join(errors)
        self.assertIn("spaces", joined)
        self.assertIn("blank line", joined)
        self.assertIn("deeper", joined)
        self.assertIn("unknown tag [E2EE]", joined)
        self.assertIn("add a space after the tag [API]", joined)

    def test_rejects_second_root(self):
        _, errors = rm.parse("Root\nAnother root\n")
        self.assertTrue(any("second root" in e for e in errors))

    def test_accepts_crlf_bom_and_legacy_branch_names(self):
        legacy = "\ufeffR\r\n\tStrategy\r\n\tRisks\r\n\tData mass\r\n\tEnvironment\r\n\tScenarios\r\n\t\tOutlines\r\n"
        root, errors = rm.parse(legacy)
        self.assertEqual(errors, [])
        _, warnings = rm.analyse(root)
        self.assertTrue(any("legacy branch name 'Data mass'" in w for w in warnings))
        self.assertFalse(any("missing top-level" in w for w in warnings))

    def test_warns_on_case_without_expected_results(self):
        root, _ = rm.parse("R\n\tScenarios\n\t\tHappy path\n\t\t\tArea\n\t\t\t\t[E2E] Lonely case\n")
        _, warnings = rm.analyse(root)
        self.assertTrue(any("no 'Expected results:'" in w for w in warnings))


class RenderTest(unittest.TestCase):
    HOSTILE = '[E2E] Verify </script><img src=x onerror=alert(1)> & "quotes"'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        body = example_from_format_doc().rstrip("\n").split("\n")
        # Add a hostile case under the first Happy path area.
        idx = next(i for i, line in enumerate(body) if line.strip() == "Forgot password page")
        body[idx + 1:idx + 1] = [
            "\t\t\t\t" + self.HOSTILE,
            "\t\t\t\t\tExpected results:",
            "\t\t\t\t\t\t1- Nothing breaks.",
        ]
        self.txt = self.dir / "auth-042-mindmap.txt"
        self.txt.write_text("\n".join(body) + "\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_writes_html_and_mm_that_mirror_the_text(self):
        res = run([str(self.txt)])
        self.assertEqual(res.returncode, 0, res.stderr)
        summary = json.loads(res.stdout)
        self.assertTrue(summary["ok"])
        self.assertEqual(len(summary["written"]), 2)

        page = (self.dir / "auth-042-mindmap.html").read_text(encoding="utf-8")
        self.assertNotIn("{{", page)
        self.assertEqual(page.count("</script>"), 1, "node text must not close the script tag")
        data = json.loads(re.search(r"const DATA = (\{.*?\});\nconst TITLE", page, re.S).group(1))

        mm = ET.parse(self.dir / "auth-042-mindmap.mm").getroot()
        self.assertEqual(mm.get("version"), "freeplane 1.9.0")

        def count(node):
            return 1 + sum(count(c) for c in node.get("children", []))

        text_nodes = len(self.txt.read_text(encoding="utf-8").strip("\n").split("\n"))
        self.assertEqual(count(data), text_nodes)
        self.assertEqual(len(mm.findall(".//node")), text_nodes)

        hostile_json = [n for n in self._walk(data) if "onerror" in n["name"]][0]
        self.assertEqual(hostile_json["category"], "e2e")
        self.assertFalse(hostile_json["name"].startswith("[E2E]"), "HTML strips the tag")
        hostile_mm = [n for n in mm.iter("node") if "onerror" in n.get("TEXT")][0]
        self.assertEqual(hostile_mm.get("TEXT"), self.HOSTILE, ".mm keeps the tag and exact text")
        self.assertEqual(hostile_mm.get("COLOR"), rm.TAGS["E2E"][1])

        positions = [n.get("POSITION") for n in mm.find("node").findall("node")]
        self.assertEqual(positions[:3], ["right", "left", "right"])

    def test_check_mode_writes_nothing(self):
        res = run(["--check", str(self.txt)])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.dir / "auth-042-mindmap.html").exists())

    def test_invalid_input_exits_1_with_line_numbers(self):
        bad = self.dir / "bad.txt"
        bad.write_text("Root\n    Spaces\n", encoding="utf-8")
        res = run([str(bad)])
        self.assertEqual(res.returncode, 1)
        self.assertIn("line 2", res.stderr)

    def test_missing_file_exits_2(self):
        self.assertEqual(run([str(self.dir / "nope.txt")]).returncode, 2)

    @staticmethod
    def _walk(node):
        yield node
        for c in node.get("children", []):
            yield from RenderTest._walk(c)


if __name__ == "__main__":
    unittest.main()
