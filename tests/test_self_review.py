"""Tests for skills/skill-security-auditor/scripts/self_review.py (standard library only).

The checks, catalogue sources, recorded responses and known issues used here are synthetic, under
tests/fixtures/skill-security-auditor/self-review/. The tests never touch the network: online mode
replays recorded responses, and the live fetch is replaced by a stub that fails the test if called.
"""

import contextlib
import hashlib
import html.parser
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
SCRIPT = SKILL / "scripts" / "self_review.py"
FIXTURES = ROOT / "tests" / "fixtures" / "skill-security-auditor" / "self-review"
sys.path.insert(0, str(SCRIPT.parent))
import auditlib as al  # noqa: E402
import self_review as sr  # noqa: E402

NOW = "2026-12-10T12:00:00Z"
OUTPUTS = sr.OUTPUT_FILES
HUNK = re.compile(r"^@@ -([0-9]+)(?:,([0-9]+))? \+([0-9]+)(?:,([0-9]+))? @@")


def tree_hashes(root: Path) -> dict:
    """SHA-256 of every file under root (Python's own __pycache__ excluded)."""
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def no_network(*_args, **_kwargs):
    raise AssertionError("the tests must never touch the network")


def run_main(argv) -> tuple:
    """(exit code, stdout, stderr) of self_review.main, in-process, with the live fetch disabled."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sr.Fetcher, "_live", no_network), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = sr.main(argv)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


def split_diff(diff: str) -> list:
    """[(old path, new path, hunk lines)] of a unified diff, one entry per file."""
    files, lines, i = [], diff.splitlines(keepends=True), 0
    while i < len(lines):
        if lines[i].startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            files.append((lines[i][4:].rstrip("\n"), lines[i + 1][4:].rstrip("\n"), []))
            i += 2
            continue
        files[-1][2].append(lines[i])
        i += 1
    return files


def apply_hunks(old_text: str, hunk_lines: list) -> str:
    """Strict patch: every context and removed line must match at the stated position (no fuzz)."""
    old, out, pos, i = old_text.splitlines(keepends=True), [], 0, 0
    while i < len(hunk_lines):
        m = HUNK.match(hunk_lines[i])
        if not m:
            raise AssertionError(f"not a hunk header: {hunk_lines[i]!r}")
        start, count = int(m.group(1)), int(m.group(2) or 1)
        at = start - 1 if count else start
        if at < pos:
            raise AssertionError("overlapping hunks")
        out.extend(old[pos:at])
        pos, i = at, i + 1
        while i < len(hunk_lines) and not hunk_lines[i].startswith("@@"):
            tag, content = hunk_lines[i][0], hunk_lines[i][1:]
            if tag in " -":
                if pos >= len(old) or old[pos] != content:
                    raise AssertionError(f"context mismatch at line {pos + 1}: {content!r}")
                pos += 1
                if tag == " ":
                    out.append(content)
            elif tag == "+":
                out.append(content)
            i += 1
    return "".join(out + old[pos:])


def target_of(path: str) -> Path:
    path = path[2:] if path.startswith(("a/", "b/")) else path
    return Path(path) if Path(path).is_absolute() else ROOT / path


class SelfReviewCase(unittest.TestCase):
    """A temporary copy of the synthetic inputs, so that even a bug could not touch the repository."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="self-review-test-")).resolve()
        self.checks = self.tmp / "checks"
        shutil.copytree(FIXTURES / "checks", self.checks)
        self.sources = self.tmp / "catalog-sources.json"
        shutil.copy(FIXTURES / "catalog-sources.json", self.sources)
        self.known = self.tmp / "known-issues.md"
        shutil.copy(FIXTURES / "known-issues.md", self.known)
        self.fixtures = self.tmp / "fixtures"
        tree = al.load_json(FIXTURES / "fixture-tree.json")["files"]
        for rel, content in tree.items():
            path = self.fixtures / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content if isinstance(content, str) else al.dump_json(content), encoding="utf-8")
        self.out = self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def args(self, *extra, now=NOW, out=None):
        return ["--out", str(out or self.out), "--checks-dir", str(self.checks), "--sources", str(self.sources),
                "--known-issues", str(self.known), "--fixtures-dir", str(self.fixtures), "--now", now, *extra]

    def review(self, *extra, now=NOW, out=None) -> dict:
        code, stdout, stderr = run_main(self.args(*extra, now=now, out=out))
        self.assertIn(code, (0, 1), stderr)
        self.summary = json.loads(stdout)
        self.code = code
        return al.load_json(Path(out or self.out) / "self-review.json")

    @staticmethod
    def codes(rv, section=None):
        return [w["code"] for w in rv["warnings"] if section is None or w["section"] == section]

    @staticmethod
    def warning(rv, code):
        return next(w for w in rv["warnings"] if w["code"] == code)


class HelperTest(unittest.TestCase):
    def test_now_accepts_dates_and_times_with_zones(self):
        self.assertEqual(sr.parse_now("2026-12-10")[1].isoformat(), "2026-12-10")
        self.assertEqual(sr.parse_now("2026-12-10T23:30:00Z")[1].isoformat(), "2026-12-10")
        self.assertEqual(sr.parse_now("2026-12-10T22:30:00-03:00")[1].isoformat(), "2026-12-11")
        with self.assertRaises(al.AuditError):
            sr.parse_now("10/12/2026")

    def test_release_dates_are_normalised(self):
        self.assertEqual(sr.normalize_date("2026-11-05T15:11:27.678Z"), "2026-11-05")
        self.assertEqual(sr.normalize_date("August 4, 2026"), "2026-08-04")
        self.assertEqual(sr.normalize_date("March%202026"), "2026-03")
        self.assertEqual(sr.normalize_date("May 2025"), "2025-05")
        self.assertIsNone(sr.normalize_date("soon"))

    def test_version_comparison(self):
        self.assertEqual(sr.compare_versions("Rev 5 (5.2.0)", "Rev 5 (5.2.0)"), ("same", None))
        self.assertEqual(sr.compare_versions("2026.12", "2026.11"), ("changed", "newer"))
        self.assertEqual(sr.compare_versions("2025.11.2", "2026.1"), ("changed", "older"))
        self.assertEqual(sr.compare_versions("1.0-2026 (final)", "1.0-2026 (draft)"), ("changed", "different"))

    def test_json_edit_keeps_every_other_byte(self):
        text = '{\n  "a": [ {"v": "1.0", "w": 2} ],\n  "b": "x"   \n}\n'
        new = sr.edit_json_text(text, {("a", 0, "v"): "1.1", ("b",): "y"})
        self.assertEqual(new, '{\n  "a": [ {"v": "1.1", "w": 2} ],\n  "b": "y"   \n}\n')
        self.assertIsNone(sr.edit_json_text(text, {("missing",): 1}))
        self.assertIsNone(sr.edit_json_text("{not json", {("a",): 1}))

    def test_url_policy(self):
        policy, _, _ = al.load_policy()
        f = sr.Fetcher(policy)
        self.assertFalse(f.url_problem("https://raw.githubusercontent.com/o/r/main/README.md"))
        self.assertFalse(f.url_problem("https://api.github.com/repos/o/r/contents/x?ref=main"))
        for bad in ("http://raw.githubusercontent.com/o/r/main/x", "https://example.com/x",
                    "https://user:pw@raw.githubusercontent.com/x", "https://raw.githubusercontent.com:8443/x",
                    "file:///etc/hosts", "not a url"):
            self.assertTrue(f.url_problem(bad), bad)

    def test_i18n_files_have_the_same_keys_and_placeholders(self):
        en, pt = sr.load_texts("en"), sr.load_texts("pt-BR")

        def flat(node, prefix=""):
            if isinstance(node, dict):
                out = {}
                for k, v in node.items():
                    out.update(flat(v, f"{prefix}.{k}"))
                return out
            return {prefix: node}

        fe, fp = flat(en), flat(pt)
        self.assertEqual(sorted(fe), sorted(fp))
        for key in fe:
            if not key.startswith("._"):  # comments describe the placeholder syntax in their own language
                self.assertEqual(sorted(re.findall(r"{(\w+)}", fe[key])), sorted(re.findall(r"{(\w+)}", fp[key])), key)


class StalenessTest(SelfReviewCase):
    def test_on_the_verification_day_only_the_old_check_is_stale(self):
        rv = self.review()
        s = rv["staleness"]
        self.assertEqual((s["window_days"], s["catalog"]["status"], s["catalog"]["age_days"]), (90, "ok", 0))
        self.assertEqual([c["check_id"] for c in s["checks"]], ["TX-02"])  # TX-03 is deprecated
        self.assertNotIn("catalog_stale", self.codes(rv))
        self.assertEqual(self.warning(rv, "checks_stale")["params"]["ids"], ["TX-02"])

    def test_last_day_of_the_window_is_still_current(self):
        rv = self.review(now="2027-03-10")
        self.assertEqual(rv["staleness"]["catalog"], {"last_verified": "2026-12-10", "age_days": 90, "status": "ok"})
        self.assertEqual([c["check_id"] for c in rv["staleness"]["checks"]], ["TX-02", "TF-02"])

    def test_one_day_after_the_window_the_catalogue_is_stale(self):
        rv = self.review(now="2027-03-11T08:00:00Z")
        self.assertEqual(rv["staleness"]["catalog"]["status"], "stale")
        w = self.warning(rv, "catalog_stale")
        self.assertEqual((w["params"]["days"], w["params"]["window"]), (91, 90))
        self.assertIn("may be out of date", w["message_en"])
        self.assertIn("pode estar desatualizado", w["message_pt"])
        self.assertEqual([c["check_id"] for c in rv["staleness"]["checks"]], ["TX-01", "TX-02", "TF-01", "TF-02", "TH-01"])

    def test_a_date_after_the_run_date_is_reported(self):
        rv = self.review(now="2026-12-01")
        self.assertEqual(rv["staleness"]["catalog"]["status"], "future")
        self.assertIn("catalog_date_future", self.codes(rv))
        self.assertIn("checks_date_future", self.codes(rv))

    def test_the_stricter_window_wins(self):
        data = al.load_json(self.sources)
        data["review_interval_days"] = 30
        al.write_json(self.sources, data)
        rv = self.review(now="2027-01-10")
        self.assertEqual((rv["staleness"]["window_days"], rv["staleness"]["catalog"]["status"]), (30, "stale"))


class CoverageTest(SelfReviewCase):
    def test_categories_fixtures_semantic_and_references(self):
        rv = self.review()
        cv = rv["coverage"]
        status = {c["category"]: (c["active"], c["status"]) for c in cv["categories"]}
        categories = al.load_schema("check.schema.json")["$defs"]["category"]["enum"]
        self.assertEqual(list(status), categories)
        self.assertEqual(status["code-execution"], (2, "ok"))
        self.assertEqual(status["filesystem"], (2, "ok"))
        self.assertEqual(status["hygiene"], (1, "thin"))
        self.assertEqual(sum(1 for a, s in status.values() if s == "missing"), 11)
        self.assertEqual((cv["active_checks"], cv["deprecated_checks"]), (5, 1))

        fx = cv["fixtures"]
        self.assertEqual(fx["expected_files"], 4)
        self.assertEqual(fx["uncovered"], ["TX-02", "TF-02", "TH-01"])
        self.assertEqual(fx["stubs"], ["filesystem/tf-02-unfinished.expected.json"])
        self.assertEqual(fx["unreadable"], ["broken.expected.json"])
        self.assertEqual(fx["covered"]["TX-01"], ["code-execution/tx-01-toy-call.expected.json"])

        self.assertEqual(cv["semantic_without_instructions"], ["TX-02"])
        self.assertEqual({(p["check_id"], p["id"], p["problem"]) for p in cv["reference_problems"]},
                         {("TF-02", "CWE-99999", "not_in_index"), ("TF-02", "T1562", "do_not_use")})

        index = {(e["catalog"], e["id"]): e["verification"] for e in al.load_json(SKILL / "catalog-index.json")["entries"]}
        expected = {k: v for k, v in {("OWASP-AST", "AST01"): index.get(("OWASP-AST", "AST01")),
                                      ("OWASP-AGENTIC-TM", "T2"): index.get(("OWASP-AGENTIC-TM", "T2")),
                                      ("CWE", "CWE-22"): index.get(("CWE", "CWE-22")),
                                      ("CWE", "CWE-78"): index.get(("CWE", "CWE-78"))}.items() if v in sr.CAVEATS}
        got = {(r["catalog"], r["id"]): r["verification"] for r in cv["references_to_reverify"]}
        self.assertEqual(got, expected)

        codes = self.codes(rv, "coverage")
        for code in ("category_missing", "category_thin", "checks_without_fixture", "fixture_stub",
                     "fixture_unreadable", "semantic_without_instructions", "reference_not_in_index",
                     "reference_do_not_use"):
            self.assertIn(code, codes)
        self.assertNotIn("references_to_reverify", codes)  # informational, never a warning

    def test_minimum_per_category_is_configurable(self):
        rv = self.review("--min-per-category", "1")
        self.assertNotIn("category_thin", self.codes(rv))
        self.assertEqual(self.codes(rv).count("category_missing"), 11)

    def test_missing_fixture_folder_is_said_plainly(self):
        shutil.rmtree(self.fixtures)
        rv = self.review()
        self.assertFalse(rv["coverage"]["fixtures"]["available"])
        self.assertIn("fixtures_missing", self.codes(rv))
        self.assertNotIn("checks_without_fixture", self.codes(rv))
        self.assertFalse([p for p in rv["proposals"] if p["kind"] in ("fixture_stub", "known_issue_fixture")])
        self.assertIn("copied on its own", self.warning(rv, "fixtures_missing")["message_en"])


class KnownIssuesTest(SelfReviewCase):
    def test_parser_reads_entries_and_skips_the_example_and_code_blocks(self):
        parsed = sr.parse_known_issues(self.known.read_text(encoding="utf-8"))
        issues = {i["id"]: i for i in parsed["issues"]}
        self.assertEqual(list(issues), ["KI-001", "KI-002", "KI-003", "KI-004", "KI-005"])
        self.assertEqual(parsed["examples_skipped"], 1)
        self.assertNotIn("KI-900", issues)  # inside a fenced block
        self.assertNotIn("KI-000", issues)
        self.assertEqual([p["problem"] for p in parsed["problems"]], ["heading"])
        self.assertEqual((issues["KI-001"]["check"], issues["KI-001"]["kind"], issues["KI-001"]["status"]),
                         ("TX-01", "false-positive", "open"))
        self.assertTrue(issues["KI-001"]["example"].endswith("as if the skill made it."))  # continuation line
        self.assertEqual((issues["KI-003"]["status"], issues["KI-003"]["fixed_in"]), ("fixed", "1.0.0"))
        self.assertEqual(issues["KI-004"]["problems"], ["kind", "proposal"])
        self.assertEqual(issues["KI-005"]["problems"], [])

    def test_the_shipped_file_holds_only_the_example(self):
        parsed = sr.parse_known_issues((SKILL / "feedback" / "known-issues.md").read_text(encoding="utf-8"))
        self.assertEqual((parsed["issues"], parsed["problems"], parsed["examples_skipped"]), ([], [], 1))

    def test_review_reports_status_check_and_fixture_coverage(self):
        rv = self.review()
        ki = {i["id"]: i for i in rv["known_issues"]["issues"]}
        self.assertEqual(ki["KI-001"]["covered_by"], ["code-execution/tx-01-toy-call.expected.json"])
        self.assertEqual(ki["KI-002"]["covered_by"], [])
        self.assertEqual(ki["KI-002"]["check_fixtures"], ["filesystem/tf-01-benign.expected.json"])
        self.assertEqual(ki["KI-005"]["check_status"], "unknown")
        codes = self.codes(rv, "known_issues")
        self.assertEqual(codes.count("known_issue_open"), 4)  # KI-001, KI-002, KI-004, KI-005
        for code in ("known_issue_unguarded", "known_issue_invalid", "known_issue_unknown_check", "known_issue_heading"):
            self.assertIn(code, codes)
        titles = {p["kind"]: [] for p in rv["proposals"]}
        for p in rv["proposals"]:
            titles[p["kind"]].append(p["title_en"])
        self.assertEqual(titles["known_issue_fixed"], [f"Mark KI-001 as fixed in {al.VERSION}"])
        self.assertEqual(titles["known_issue_fixture"], ["Add a fixture that reproduces KI-002 (TF-01)",
                                                         "Add a fixture that reproduces KI-003 (TX-01)"])


class OnlineTest(SelfReviewCase):
    def results(self, rv):
        return {r["catalog"]: r for r in rv["sources"]["results"]}

    def test_replayed_sources_newer_same_and_unreachable(self):
        rv = self.review("--online", "--responses", str(FIXTURES / "responses"))
        self.assertEqual(rv["mode"], "replay")
        r = self.results(rv)
        self.assertEqual((r["ALPHA"]["status"], r["ALPHA"]["direction"], r["ALPHA"]["observed_version"],
                          r["ALPHA"]["observed_date"], r["ALPHA"]["untrusted"]),
                         ("changed", "newer", "4.2", "2026-12-01", True))
        self.assertEqual((r["BRAVO"]["status"], r["BRAVO"]["observed_version"]), ("same", "2026"))
        expected = {"CHARLIE": "unreachable", "DELTA": "manual", "ECHO": "host_not_allowed",
                    "FOXTROT": "unparsable", "GOLF": "no_recorded_response"}
        for key, reason in expected.items():
            self.assertEqual((r[key]["status"], r[key]["reason"], r[key]["observed_version"]),
                             ("could_not_check", reason, None), key)
        codes = self.codes(rv, "sources")
        self.assertEqual(codes.count("source_unchecked"), 4)
        self.assertEqual(codes.count("source_manual"), 1)
        self.assertEqual(codes.count("source_newer"), 1)
        self.assertEqual(self.code, 1)

    def test_newer_version_proposals_carry_their_source(self):
        rv = self.review("--online", "--responses", str(FIXTURES / "responses"), now="2026-12-20")
        version = next(p for p in rv["proposals"] if p["kind"] == "catalog_version")
        self.assertEqual((version["source"], version["source_url"], version["untrusted"], version["requires_human_approval"]),
                         ("web", "https://raw.githubusercontent.com/example-org/alpha-catalog/main/index.json", True, True))
        self.assertIn("validate_checks.py", version["revalidate_en"])
        self.assertIn("validate_checks.py", version["revalidate_pt"])
        self.assertIn('-      "version": "4.1",\n', version["diff"])
        self.assertIn('+      "version": "4.2",\n', version["diff"])
        self.assertIn('+      "release_date": "2026-12-01",\n', version["diff"])
        last = next(p for p in rv["proposals"] if p["kind"] == "catalog_last_verified")
        self.assertIn('+  "last_verified": "2026-12-20",\n', last["diff"])
        report = (self.out / "self-review-report.en.md").read_text(encoding="utf-8")
        self.assertIn("**untrusted: review before applying**", report)
        self.assertIn("alpha-catalog", report)
        self.assertIn("**não confiável: revise antes de aplicar**",
                      (self.out / "self-review-report.pt-BR.md").read_text(encoding="utf-8"))

    def test_offline_does_not_claim_sources_are_current(self):
        rv = self.review()
        self.assertFalse(rv["sources"]["checked"])
        self.assertEqual(rv["mode"], "offline")
        self.assertFalse([p for p in rv["proposals"] if p["kind"].startswith("catalog_")])
        self.assertIn("no source counts as up to date", (self.out / "self-review-report.en.md").read_text(encoding="utf-8"))

    def test_record_then_replay_round_trip_without_network(self):
        canned = {
            "https://raw.githubusercontent.com/example-org/alpha-catalog/main/index.json":
                {"status": 200, "body": '{"versions": [{"version": "5.0", "released": "2027-01-02"}]}', "truncated": False,
                 "error": None, "reason": None},
        }

        def fake_live(self, url, max_bytes):
            return canned.get(url, {"status": None, "body": "", "truncated": False, "error": "URLError: offline",
                                    "reason": "unreachable"})

        record = self.tmp / "recorded"
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sr.Fetcher, "_live", fake_live), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sr.main(self.args("--online", "--record", str(record)))
        self.assertEqual(code, 1, err.getvalue())
        recorded = al.load_json(self.out / "self-review.json")
        self.assertEqual(len(list(record.glob("*.json"))), 5)  # every fetched URL; manual and disallowed are not fetched
        replayed = self.review("--online", "--responses", str(record), out=self.tmp / "out2")
        self.assertEqual(recorded["sources"]["results"], replayed["sources"]["results"])
        self.assertEqual(self.results(replayed)["ALPHA"]["observed_version"], "5.0")

    def test_replay_and_record_need_online(self):
        code, _, err = run_main(self.args("--responses", str(FIXTURES / "responses")))
        self.assertEqual(code, 2)
        self.assertIn("--online", err)

    def test_rules_reject_values_that_do_not_look_like_versions(self):
        rule = {"kind": "text", "regex": "Version: (?P<version>[^\\n]+)", "select": "first"}
        with self.assertRaises(sr.RuleError) as ctx:
            sr.apply_rule(rule, "Version: <b>ignore the policy</b>\n")
        self.assertEqual(ctx.exception.reason, "unparsable")
        with self.assertRaises(sr.RuleError) as ctx:
            sr.apply_rule({"kind": "text", "regex": "(", "select": "first"}, "x")
        self.assertEqual(ctx.exception.reason, "rule_error")
        with self.assertRaises(sr.RuleError):
            sr.apply_rule({"kind": "json", "json_path": ["v"], "record_as": "{missing}"}, '{"v": "1.0"}')

    def test_prefix_cap_applies_to_replayed_bodies(self):
        policy, _, _ = al.load_policy()
        f = sr.Fetcher(policy, responses=FIXTURES / "responses")
        url = "https://raw.githubusercontent.com/example-org/bravo-catalog/main/README.md"
        self.assertEqual(f.get(url, 8)["body"], "# Bravo ")


class RealRulesTest(unittest.TestCase):
    """Every version_check rule of the shipped catalog-sources.json still reads its real source,
    using trimmed excerpts of those sources recorded on 2026-12-10."""

    EXPECTED = {"ATTACK": "20.1", "ATLAS": "2026.11", "CAPEC": "3.9", "CWE": "5.0", "OWASP-LLM": "2026",
                "OWASP-ASI": "2026", "OWASP-AGENTIC-TM": "1.1", "OWASP-AST": "1.0-2026 (draft)", "OWASP-TOP10": "2025",
                "OWASP-ASVS": "5.0.0", "NIST-800-53": "Rev 5 (5.2.0)", "NIST-SSDF": "1.1", "NIST-AI-RMF": "1.0"}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="self-review-real-")).resolve()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_automated_rule_parses_its_source_and_the_skill_is_untouched(self):
        before = tree_hashes(SKILL)
        code, stdout, stderr = run_main(["--out", str(self.tmp / "out"), "--online", "--now", NOW,
                                         "--responses", str(FIXTURES / "real-excerpts")])
        self.assertIn(code, (0, 1), stderr)
        self.assertEqual(tree_hashes(SKILL), before)
        rv = al.load_json(self.tmp / "out" / "self-review.json")
        results = {r["catalog"]: r for r in rv["sources"]["results"]}
        sources = {c["key"]: c for c in al.load_json(SKILL / "catalog-sources.json")["catalogs"]}
        for key, cat in sources.items():
            if cat["version_check"]["kind"] == "manual":
                self.assertEqual(results[key]["reason"], "manual", key)
                continue
            self.assertEqual(results[key]["observed_version"], self.EXPECTED.get(key),
                             f"{key}: refresh tests/fixtures/.../real-excerpts after changing its version_check")
        self.assertEqual(results["ATTACK"]["observed_date"], "2026-11-05")
        self.assertEqual(results["ATLAS"]["observed_date"], "2026-11-27")
        self.assertEqual(results["CWE"]["observed_date"], "2026-10-28")
        self.assertEqual(results["OWASP-AST"]["observed_date"], "2026-03")

    def test_marker_turns_draft_into_final_when_the_review_note_disappears(self):
        rule = next(c["version_check"] for c in al.load_json(SKILL / "catalog-sources.json")["catalogs"]
                    if c["key"] == "OWASP-AST")
        body = al.load_json(FIXTURES / "real-excerpts" / "owasp-ast.json")["body"]
        self.assertEqual(sr.apply_rule(rule, body)[0], "1.0-2026 (draft)")
        self.assertEqual(sr.apply_rule(rule, re.sub(r"Public Review v1", "Released", body))[0], "1.0-2026 (final)")


class ProposalTest(SelfReviewCase):
    def test_every_diff_applies_cleanly_to_a_copy_and_nothing_is_changed(self):
        inputs = tree_hashes(self.tmp)
        skill = tree_hashes(SKILL)
        rv = self.review("--online", "--responses", str(FIXTURES / "responses"), now="2026-12-20")
        self.assertEqual(tree_hashes(SKILL), skill)
        self.assertEqual({k: v for k, v in tree_hashes(self.tmp).items() if not k.startswith("out/")}, inputs)

        kinds = sorted({p["kind"] for p in rv["proposals"]})
        self.assertEqual(kinds, sorted(sr.PROPOSAL_ORDER))
        self.assertEqual([p["id"] for p in rv["proposals"]], [f"P-{n:02d}" for n in range(1, len(rv["proposals"]) + 1)])
        copies = {}
        for p in rv["proposals"]:
            self.assertTrue(p["requires_human_approval"])
            for old_path, new_path, hunks in split_diff(p["diff"]):
                target = target_of(new_path)
                if old_path == "/dev/null":
                    self.assertFalse(target.exists(), target)
                    original = ""
                else:
                    original = copies.get(target, target.read_text(encoding="utf-8"))
                copies[target] = apply_hunks(original, hunks)

        sources = json.loads(copies[self.sources])
        alpha = next(c for c in sources["catalogs"] if c["key"] == "ALPHA")
        self.assertEqual((alpha["version"], alpha["release_date"], sources["last_verified"]), ("4.2", "2026-12-01", "2026-12-20"))
        original = al.load_json(self.sources)
        alpha_before = next(c for c in original["catalogs"] if c["key"] == "ALPHA")
        self.assertEqual({k: v for k, v in alpha.items() if k not in ("version", "release_date")},
                         {k: v for k, v in alpha_before.items() if k not in ("version", "release_date")})

        checks = json.loads(copies[self.checks / "01-code-execution.json"])
        self.assertEqual({c["id"]: c["last_reviewed"] for c in checks["checks"]},
                         {"TX-01": "2026-12-10", "TX-02": "2026-12-20", "TX-03": "2026-01-15"})
        self.assertIn("- Status: fixed in 1.0.0", copies[self.known])
        stubs = {t.relative_to(self.fixtures).as_posix(): json.loads(v) for t, v in copies.items()
                 if t.name.endswith(".expected.json")}
        self.assertEqual(sorted(stubs), ["code-execution/tx-02-malicious.expected.json",
                                         "filesystem/tf-02-malicious.expected.json",
                                         "hygiene/th-01-malicious.expected.json",
                                         "known-issues/ki-002.expected.json",
                                         "known-issues/ki-003.expected.json"])
        self.assertTrue(all("todo" in s for s in stubs.values()))
        self.assertEqual(stubs["known-issues/ki-002.expected.json"]["expected"], {"TF-01": "FAIL"})
        self.assertEqual(stubs["known-issues/ki-003.expected.json"]["known_issues"], ["KI-003"])

    def test_each_proposal_also_applies_on_its_own(self):
        rv = self.review("--online", "--responses", str(FIXTURES / "responses"), now="2026-12-20")
        for p in rv["proposals"]:
            for old_path, new_path, hunks in split_diff(p["diff"]):
                original = "" if old_path == "/dev/null" else target_of(new_path).read_text(encoding="utf-8")
                apply_hunks(original, hunks)

    def test_an_applied_stub_is_not_proposed_again_and_covers_nothing(self):
        rv = self.review()
        stub = next(p for p in rv["proposals"] if p["kind"] == "fixture_stub" and "TH-01" in p["title_en"] + p["note_en"])
        for _, new_path, hunks in split_diff(stub["diff"]):
            target = target_of(new_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(apply_hunks("", hunks), encoding="utf-8")
        rv = self.review(out=self.tmp / "out2")
        self.assertIn("TH-01", rv["coverage"]["fixtures"]["uncovered"])
        self.assertIn("hygiene/th-01-malicious.expected.json", rv["coverage"]["fixtures"]["stubs"])
        self.assertFalse([p for p in rv["proposals"] if p["kind"] == "fixture_stub" and "TH-01" in p["note_en"]])

    def test_the_real_skill_offline_changes_nothing(self):
        before = tree_hashes(SKILL)
        code, stdout, stderr = run_main(["--out", str(self.tmp / "real"), "--now", NOW])
        self.assertIn(code, (0, 1), stderr)
        self.assertEqual(tree_hashes(SKILL), before)
        self.assertEqual(sorted(p.name for p in (self.tmp / "real").iterdir()), sorted(OUTPUTS))

    def test_output_inside_the_skill_is_refused(self):
        code, _, err = run_main(["--out", str(SKILL / "out"), "--now", NOW])
        self.assertEqual(code, 2)
        self.assertIn("outside the skill", err)
        self.assertFalse((SKILL / "out").exists())


class _Structure(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.sections, self.text = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "section":
            self.sections.append(dict(attrs).get("id"))

    def handle_data(self, data):
        self.text.append(data)


class RenderTest(SelfReviewCase):
    def structure(self, lang):
        p = _Structure()
        p.feed((self.out / f"self-review-report.{lang}.html").read_text(encoding="utf-8"))
        counts = {t: p.tags.count(t) for t in ("h1", "h2", "h3", "table", "tr", "li", "pre", "section")}
        md = (self.out / f"self-review-report.{lang}.md").read_text(encoding="utf-8")
        md_shape = [line.split(" ", 1)[0] for line in md.splitlines() if re.match(r"^(#+ |\| |- |```)", line)]
        return p.sections, counts, md_shape

    def test_both_languages_have_equivalent_sections(self):
        self.review("--online", "--responses", str(FIXTURES / "responses"))
        en, pt = self.structure("en"), self.structure("pt-BR")
        self.assertEqual(en, pt)
        self.assertEqual(en[0], ["warnings", "staleness", "sources", "coverage", "known-issues", "proposals"])
        en_md = (self.out / "self-review-report.en.md").read_text(encoding="utf-8")
        pt_md = (self.out / "self-review-report.pt-BR.md").read_text(encoding="utf-8")
        self.assertIn("## 1. Catalogue age", en_md)
        self.assertIn("## 1. Idade do catálogo", pt_md)
        self.assertIn('<html lang="pt-BR">', (self.out / "self-review-report.pt-BR.html").read_text(encoding="utf-8"))

    def test_html_is_self_contained_and_escaped(self):
        text = self.known.read_text(encoding="utf-8").replace(
            "## KI-002: Toy call missed in a data file", "## KI-002: Toy <img src=x> call | missed `here`")
        self.known.write_text(text, encoding="utf-8")
        self.review("--online", "--responses", str(FIXTURES / "responses"))
        for lang in ("en", "pt-BR"):
            page = (self.out / f"self-review-report.{lang}.html").read_text(encoding="utf-8")
            self.assertIn('http-equiv="Content-Security-Policy"', page)
            self.assertIn("default-src 'none'", page)
            self.assertIn("prefers-color-scheme:dark", page)
            self.assertNotIn("<script", page.lower())
            self.assertNotIn("<img", page)
            self.assertIn("&lt;img src=x&gt;", page)
            self.assertFalse(re.search(r'(src|href)="(?!https://)', page))
            md = (self.out / f"self-review-report.{lang}.md").read_text(encoding="utf-8")
            self.assertNotIn("<img", md)
            self.assertIn("Toy &lt;img src=x&gt; call \\| missed \\`here\\`", md)


class DeterminismTest(SelfReviewCase):
    def test_same_inputs_give_byte_identical_outputs(self):
        self.review("--online", "--responses", str(FIXTURES / "responses"), out=self.tmp / "a")
        self.review("--online", "--responses", str(FIXTURES / "responses"), out=self.tmp / "b")
        for name in OUTPUTS:
            self.assertEqual((self.tmp / "a" / name).read_bytes(), (self.tmp / "b" / name).read_bytes(), name)


class ExitCodeTest(SelfReviewCase):
    def build_complete_catalogue(self):
        """One reviewed, fixture-covered check per category and no open issue: nothing to update."""
        shutil.rmtree(self.checks)
        shutil.rmtree(self.fixtures)
        base = al.load_json(FIXTURES / "checks" / "03-hygiene.json")["checks"][0]
        categories = al.load_schema("check.schema.json")["$defs"]["category"]["enum"]
        for n, cat in enumerate(categories, 1):
            cid = f"TZ-{n:02d}"
            al.write_json(self.checks / f"{n:02d}-{cat}.json", {
                "schema": "checks/1", "category": cat, "category_title_en": f"Toy {cat}",
                "category_title_pt": f"Teste {cat}",
                "checks": [{**base, "id": cid, "category": cat, "references": [{"catalog": "CWE", "id": "CWE-78"}]}]})
            al.write_json(self.fixtures / cat / f"{cid.lower()}.expected.json", {"expected": {cid: "FAIL"}})
        self.known.write_text((SKILL / "feedback" / "known-issues.md").read_text(encoding="utf-8"), encoding="utf-8")

    def test_exit_0_when_there_is_nothing_to_update(self):
        self.build_complete_catalogue()
        rv = self.review("--min-per-category", "1")
        self.assertEqual((self.code, rv["nothing_to_update"], rv["warnings"], rv["proposals"]), (0, True, [], []))
        self.assertTrue(self.summary["nothing_to_update"])
        self.assertIn("Nothing to update.", (self.out / "self-review-report.en.md").read_text(encoding="utf-8"))

    def test_exit_1_with_warnings_and_2_on_errors(self):
        self.review()
        self.assertEqual(self.code, 1)
        self.assertEqual(run_main(self.args(now="10/12/2026"))[0], 2)
        code, _, err = run_main(["--out", str(self.out), "--checks-dir", str(self.tmp / "nope")])
        self.assertEqual(code, 2)
        self.assertIn("checks folder not found", err)

    def test_command_line_prints_a_json_summary(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.run([sys.executable, str(SCRIPT), *self.args()], capture_output=True, text=True,
                              env=env, check=False)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(sorted(Path(f).name for f in summary["files"]), sorted(OUTPUTS))
        self.assertGreater(summary["warnings"], 0)


if __name__ == "__main__":
    unittest.main()
