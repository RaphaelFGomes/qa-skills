"""Tests for skills/business-rule-slide/scripts/render_slide.py (standard library only)."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "business-rule-slide"
SCRIPT = SKILL / "scripts" / "render_slide.py"
FIXTURES = ROOT / "tests" / "fixtures" / "business-rule-slide"
THEMES_DOC = SKILL / "references" / "themes.md"
SPEC_DOC = SKILL / "references" / "slide-spec.md"

sys.path.insert(0, str(SCRIPT.parent))
import render_slide as rs  # noqa: E402


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def errors_of(spec):
    return rs.validate(spec)[4].errors


def warnings_of(spec):
    return rs.validate(spec)[4].warnings


class DocsTest(unittest.TestCase):
    def test_preset_table_matches_script(self):
        doc = THEMES_DOC.read_text(encoding="utf-8")
        for key in rs.COLOR_KEYS:
            row = re.search(rf"^\| `{key}` \| `(#\w+)` \| `(#\w+)` \|", doc, re.M)
            self.assertIsNotNone(row, key)
            self.assertEqual(row.group(1), rs.PRESETS["light"]["colors"][key])
            self.assertEqual(row.group(2), rs.PRESETS["dark"]["colors"][key])

    def test_spec_example_is_valid_and_warning_free(self):
        doc = SPEC_DOC.read_text(encoding="utf-8")
        spec = json.loads(re.search(r"```json\n(.*?)```", doc, re.S).group(1))
        _, _, _, _, ck = rs.validate(spec)
        self.assertEqual(ck.errors, [])
        self.assertEqual(ck.warnings, [])


class ValidateTest(unittest.TestCase):
    def test_fixtures_are_clean(self):
        for f in FIXTURES.glob("*-rule-slide.json"):
            _, _, _, _, ck = rs.validate(json.loads(f.read_text(encoding="utf-8")))
            self.assertEqual((ck.errors, ck.warnings), ([], []), f.name)

    def test_required_fields(self):
        joined = "\n".join(errors_of({}))
        self.assertIn("title: is required", joined)
        self.assertIn("conditions: is required", joined)
        self.assertIn("outcomes: is required", joined)

    def test_too_many_cards_and_review_marker(self):
        spec = load("password-reset-rule-slide.json")
        spec["conditions"] = [copy.deepcopy(spec["conditions"][0]) for _ in range(5)]
        spec["title"] = "Reset <!-- REVIEW --> link"
        joined = "\n".join(errors_of(spec))
        self.assertIn("at most 4 fit a lane", joined)
        self.assertIn("REVIEW marker", joined)

    def test_badges_must_exist_and_be_unique(self):
        spec = load("library-loan-limit-rule-slide.json")
        spec["entry"][1]["badge"] = "DESK"
        spec["outcomes"][0]["badges"] = ["NOPE"]
        joined = "\n".join(errors_of(spec))
        self.assertIn("used twice", joined)
        self.assertIn("'NOPE' is not the badge", joined)

    def test_unbalanced_highlight_and_bad_state(self):
        spec = load("password-reset-rule-slide.json")
        spec["conditions"][0]["text"] = "The link is **under 30 minutes"
        spec["outcomes"][0]["state"] = "great"
        joined = "\n".join(errors_of(spec))
        self.assertIn("unbalanced", joined)
        self.assertIn("'great' is not one of", joined)

    def test_length_and_unused_legend_warnings(self):
        spec = load("password-reset-rule-slide.json")
        spec["subtitle"] = "word " * 40
        spec["legend"] = {"warn": "Review"}
        joined = "\n".join(warnings_of(spec))
        self.assertIn("characters", joined)
        self.assertIn("legend.warn", joined)

    def test_entry_badge_without_outcome_warns(self):
        spec = load("library-loan-limit-rule-slide.json")
        for o in spec["outcomes"]:
            if "badges" in o:
                o["badges"] = [b for b in o["badges"] if b != "SYNC"]
        self.assertIn("badge 'SYNC' appears on no outcome", "\n".join(warnings_of(spec)))


class ThemeTest(unittest.TestCase):
    def test_overrides_merge_on_preset(self):
        spec = load("password-reset-rule-slide.json")
        _, theme, preset, overrides, ck = rs.validate(spec)
        self.assertEqual(ck.errors, [])
        self.assertEqual(preset, "dark")
        self.assertEqual(theme["colors"]["accent"], "#38BDF8")
        self.assertEqual(theme["colors"]["pass"], rs.PRESETS["dark"]["colors"]["pass"])
        self.assertEqual(theme["logo_text"], "Acme QA")
        self.assertEqual(overrides, ["logo_text", "colors.accent"])

    def test_bad_theme_values_are_errors(self):
        spec = load("password-reset-rule-slide.json")
        spec["theme"] = {"preset": "neon", "font": "x;}</style>", "colors": {"accent": "red"}}
        joined = "\n".join(errors_of(spec))
        self.assertIn("not a preset", joined)
        self.assertIn("theme.font", joined)
        self.assertIn("not a hex colour", joined)

    def test_low_contrast_warns(self):
        spec = load("password-reset-rule-slide.json")
        spec["theme"] = {"preset": "light", "colors": {"text": "#EEEEEE"}}
        self.assertIn("contrast", "\n".join(warnings_of(spec)))


class RenderTest(unittest.TestCase):
    def test_renders_self_contained_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            res = run([str(FIXTURES / "library-loan-limit-rule-slide.json"), "--out-dir", str(out)])
            self.assertEqual(res.returncode, 0, res.stderr)
            summary = json.loads(res.stdout)
            self.assertEqual((summary["lanes"], summary["entry_points"], summary["outcomes"]), (3, 4, 3))
            html = (out / "library-loan-limit-rule-slide.html").read_text(encoding="utf-8")
            self.assertNotIn("{{", html)
            self.assertNotRegex(html, r"(?i)(src|href)=[\"']https?://")
            self.assertNotIn("http://", html.replace("http://www.w3.org/2000/svg", ""))
            self.assertIn("Download PNG", html)
            self.assertIn("Loan limit per member", html)

    def test_injected_json_is_escaped(self):
        spec = load("password-reset-rule-slide.json")
        spec["title"] = "A </script><b>&amp; rule"
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "x-rule-slide.json"
            src.write_text(json.dumps(spec), encoding="utf-8")
            self.assertEqual(run([str(src)]).returncode, 0)
            html = (Path(tmp) / "x-rule-slide.html").read_text(encoding="utf-8")
            self.assertEqual(html.count("</script>"), 1)
            self.assertIn("\\u003c/script\\u003e", html)
            self.assertIn("A &lt;/script&gt;&lt;b&gt;&amp;amp; rule", html)

    def test_check_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            res = run([str(FIXTURES / "password-reset-rule-slide.json"), "--check", "--out-dir", str(out)])
            self.assertEqual(res.returncode, 0)
            self.assertFalse(out.exists())
            self.assertEqual(json.loads(res.stdout)["written"], [])

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run([str(Path(tmp) / "missing.json")]).returncode, 2)
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(run([str(bad)]).returncode, 1)
            bad.write_text("{}", encoding="utf-8")
            res = run([str(bad)])
            self.assertEqual(res.returncode, 1)
            self.assertFalse(json.loads(res.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
