"""Tests for skills/acceptance-criteria/scripts/render_plain_text.py (standard library only)."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "acceptance-criteria"
SCRIPT = SKILL / "scripts" / "render_plain_text.py"
FORMAT_DOC = SKILL / "references" / "ac-format.md"
FALLBACK_DOC = SKILL / "references" / "plain-text-fallback.md"

sys.path.insert(0, str(SCRIPT.parent))
import render_plain_text as rp  # noqa: E402


def example_markdown():
    """The acceptance criteria in the '## Example' section of the format reference."""
    section = FORMAT_DOC.read_text(encoding="utf-8").split("## Example", 1)[1]
    return re.search(r"````markdown\n(.*?)````", section, re.S).group(1)


def example_plain_excerpt():
    """The plain-text excerpt shown at the end of the format reference."""
    section = FORMAT_DOC.read_text(encoding="utf-8").split("Plain-text copy generated", 1)[1]
    return re.search(r"```\n(.*?)```", section, re.S).group(1)


def render(source):
    doc, errors = rp.parse(source)
    if errors:
        return doc, errors, None
    lines = rp.render_text(doc)
    return doc, rp.check_plain(lines), "\n".join(t for t, _ in lines) + "\n"


def run(args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False
    )


AC = """# DEMO-1 - Demo — Acceptance criteria

## Area

### AC 1. {title}

```gherkin
{body}
```
"""


def single(body, title="Something happens"):
    return AC.format(title=title, body=body)


class FormatReferenceTest(unittest.TestCase):
    def test_reference_example_is_valid_and_warning_free(self):
        doc, errors, _ = render(example_markdown())
        self.assertEqual(errors, [])
        self.assertEqual(rp.lint(doc), [])
        s = rp.summary(doc)
        self.assertEqual(s["scenarios"], 8)
        self.assertEqual(s["outlines"], 1)
        self.assertEqual(s["examples_rows"], 3)
        self.assertEqual(s["open_questions"], 1)
        self.assertEqual(s["by_tag"]["manual"], 1)
        self.assertEqual(s["by_tag"]["unit"], 1)

    def test_reference_plain_excerpt_matches_the_script(self):
        _, _, text = render(example_markdown())
        excerpt = example_plain_excerpt()
        # The excerpt skips some sections; every block it shows must appear verbatim.
        for block in re.split(r"\n\n\n", excerpt.strip("\n")):
            self.assertIn(block, text)

    def test_fallback_example_matches_the_script(self):
        fallback = FALLBACK_DOC.read_text(encoding="utf-8").split("## Example", 1)[1]
        blocks = re.findall(r"^```(\w*)\n(.*?)^```", fallback, re.S | re.M)
        gherkin = next(body for lang, body in blocks if lang == "gherkin")
        expected = next(body for lang, body in blocks if lang == "")
        title = "A coupon that cannot be used is rejected with the reason"
        source = "# T — Acceptance criteria\n\n## Edge cases\n\n### AC 1. " + title + "\n\n```gherkin\n" + gherkin + "```\n"
        _, errors, text = render(source)
        self.assertEqual(errors, [])
        self.assertIn(expected.replace("AC 4.", "AC 1."), text)


class ParseTest(unittest.TestCase):
    def test_plain_text_has_no_markdown_syntax(self):
        _, errors, text = render(example_markdown())
        self.assertEqual(errors, [])
        for token in ("`", "**", "|", "<!--", "](", "```"):
            self.assertNotIn(token, text)
        for line in text.splitlines():
            self.assertNotRegex(line, r"^\s*(#{1,6}\s|>|[-+*]\s|\d+[.)]\s)")
        self.assertIn("Q1. Can a coupon be combined with a gift card?", text)
        self.assertIn("    coupon state: expired; error code: COUPON_EXPIRED", text)

    def test_numbering_must_be_continuous(self):
        source = example_markdown().replace("### AC 3. ", "### AC 4. ", 1)
        _, errors, _ = render(source)
        self.assertTrue(any("AC numbered 4; expected 3" in e for e in errors), errors)

    def test_heading_and_scenario_name_must_match(self):
        _, errors, _ = render(single("@e2e\nScenario: Something else\n  Given a\n  When b\n  Then c"))
        self.assertTrue(any("differ" in e for e in errors), errors)

    def test_outline_placeholders_must_be_columns(self):
        body = (
            "@api\nScenario Outline: Something happens\n  Given a <state> coupon\n  When applied\n"
            "  Then the code is <code>\n\n  Examples:\n    | state   | error |\n    | expired | X     |"
        )
        doc, errors, _ = render(single(body))
        self.assertTrue(any("placeholder <code>" in e for e in errors), errors)

    def test_outline_needs_examples_and_scenario_must_not_have_them(self):
        _, errors, _ = render(single("Scenario Outline: Something happens\n  Given <a>\n  Then b"))
        self.assertTrue(any("needs Examples" in e for e in errors), errors)
        body = "Scenario: Something happens\n  Given a\n  Then b\n  Examples:\n    | a |\n    | 1 |"
        _, errors, _ = render(single(body))
        self.assertTrue(any("needs a 'Scenario Outline:'" in e for e in errors), errors)

    def test_rejects_review_markers_comments_star_steps_and_missing_then(self):
        body = "@e2e\nScenario: Something happens\n  # a comment\n  * a step\n  Given a <!-- REVIEW -->\n  When b"
        _, errors, _ = render(single(body))
        joined = "\n".join(errors)
        self.assertIn("REVIEW marker", joined)
        self.assertIn("Gherkin comments", joined)
        self.assertIn("instead of '*'", joined)
        self.assertIn("no Then step", joined)

    def test_rejects_markdown_that_would_leak_into_the_plain_text(self):
        _, errors, _ = render(single("Scenario: Something happens\n  Given the `code` field\n  When b\n  Then the label is \"A | B\""))
        joined = "\n".join(errors)
        self.assertIn("backtick", joined)
        self.assertIn("table pipe", joined)

    def test_rejects_unexpected_content_and_unclosed_blocks(self):
        source = "# T — Acceptance criteria\n\nSome prose.\n\n## Area\n\n### AC 1. X\n\n```gherkin\nScenario: X\n  Then y\n"
        _, errors, _ = render(source)
        joined = "\n".join(errors)
        self.assertIn("only '- Label: value' lines", joined)
        self.assertIn("never closed", joined)

    def test_open_questions_must_be_last(self):
        source = example_markdown().replace("## Non-functional", "## Open questions\n\n1. Q?\n\n## Non-functional", 1)
        _, errors, _ = render(source)
        self.assertTrue(any("must be the last section" in e for e in errors), errors)

    def test_lint_warns_on_style_smells(self):
        body = (
            "@e2e @api\nScenario: Something happens\n  When a\n  Then b\n  When c\n  Then the <thing>"
        )
        doc, errors, _ = render(single(body))
        self.assertEqual(errors, [])
        joined = "\n".join(rp.lint(doc))
        self.assertIn("more than one layer tag", joined)
        self.assertIn("no Given", joined)
        self.assertIn("goes back from Then to When", joined)
        self.assertIn("not a Scenario Outline", joined)

    def test_data_tables_doc_strings_and_hash_ids(self):
        body = (
            "@api\nScenario: Something happens\n  Given the cart contains:\n    | item     | quantity |\n"
            "    | Notebook | 2        |\n  When the order is placed\n  Then the receipt reads:\n"
            '    """\n    Thank you\n    """'
        )
        source = single(body).replace("DEMO-1 - Demo", "#482 - Demo")
        _, errors, text = render(source)
        self.assertEqual(errors, [])
        self.assertIn("#482 - DEMO — ACCEPTANCE CRITERIA", text)
        self.assertIn("    item; quantity\n    Notebook; 2\n", text)
        self.assertIn('    """\n    Thank you\n    """\n', text)

    def test_untagged_scenarios_are_counted(self):
        doc, errors, text = render(single("Scenario: Something happens\n  Given a\n  When b\n  Then c"))
        self.assertEqual(errors, [])
        self.assertEqual(rp.summary(doc)["by_tag"]["untagged"], 1)
        self.assertNotIn("Tags:", text)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.md = self.dir / "chk-210-acceptance-criteria.md"
        self.md.write_text(example_markdown(), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_writes_the_plain_text_next_to_the_markdown(self):
        res = run([str(self.md)])
        self.assertEqual(res.returncode, 0, res.stderr)
        summary = json.loads(res.stdout)
        self.assertTrue(summary["ok"])
        txt = self.dir / "chk-210-acceptance-criteria.txt"
        self.assertEqual(summary["written"], [str(txt)])
        self.assertTrue(txt.read_text(encoding="utf-8").startswith("CHK-210 - APPLY DISCOUNT COUPONS"))

    def test_check_mode_and_out_dir(self):
        res = run(["--check", str(self.md)])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.dir / "chk-210-acceptance-criteria.txt").exists())
        out = self.dir / "out"
        res = run(["--out-dir", str(out), str(self.md)])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((out / "chk-210-acceptance-criteria.txt").exists())

    def test_invalid_input_exits_1_with_line_numbers(self):
        bad = self.dir / "bad.md"
        bad.write_text("# T\n\n## Area\n\n### AC 2. X\n\n```gherkin\nScenario: X\n  Then y\n```\n", encoding="utf-8")
        res = run([str(bad)])
        self.assertEqual(res.returncode, 1)
        self.assertIn("line 5", res.stderr)
        self.assertFalse(json.loads(res.stdout)["ok"])

    def test_missing_file_exits_2(self):
        self.assertEqual(run([str(self.dir / "nope.md")]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
