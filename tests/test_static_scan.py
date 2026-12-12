"""Tests for skills/skill-security-auditor/scripts/static_scan.py (standard library only).

Every check used here is synthetic (a fictional `frobnicate(` call and other toy patterns), so the
tests do not depend on the real catalogue, except the self-scan test at the end, which runs the
bundled catalogue over the auditor's own folder. Secrets, invisible characters and other hostile
text are assembled at run time, never written literally in this file.
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
sys.path.insert(0, str(SKILL / "scripts"))
import auditlib as al  # noqa: E402
import static_scan as ss  # noqa: E402

NOW = "2026-12-11T12:00:00Z"
ZWSP = chr(0x200B)
CATEGORY_FILES = 14

_EXT = {
    ".md": ("markdown", "markdown"), ".py": ("code", "python"), ".sh": ("code", "shell"),
    ".js": ("code", "javascript"), ".ts": ("code", "typescript"), ".html": ("code", "html"),
    ".svg": ("code", "svg"), ".rb": ("code", "ruby"), ".json": ("data", "json"), ".yaml": ("data", "yaml"),
    ".yml": ("data", "yaml"), ".toml": ("data", "toml"), ".txt": ("text", None), ".tmpl": ("text", None),
    ".csv": ("data", "csv"), ".ini": ("data", "ini"),
}
_ARCHIVE_MAGIC = (b"PK\x03\x04", b"\x1f\x8b")


def _decode(data: bytes):
    """(text, encoding) or (None, None): the same BOM rules as the intake."""
    for bom, enc in ((b"\x00\x00\xfe\xff", "utf-32-be"), (b"\xff\xfe\x00\x00", "utf-32-le"),
                     (b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
        if data.startswith(bom):
            try:
                return data.decode(enc), enc
            except UnicodeDecodeError:
                return None, None
    if b"\x00" in data:
        return None, None
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return None, None


def file_record(root: Path, rel: str) -> dict:
    full = root / rel
    if full.is_symlink():
        target = os.readlink(full)
        raw = target.encode("utf-8")
        return {"path": rel, "size": len(raw), "sha256": al.sha256_bytes(raw), "kind": "symlink",
                "language": None, "is_text": False, "encoding": None, "executable": False,
                "symlink_target": target, "lines": None}
    data = full.read_bytes()
    text, encoding = _decode(data)
    if data.startswith(_ARCHIVE_MAGIC):
        kind, language, text, encoding = "archive", "zip", None, None
    elif text is None:
        kind, language = "binary", None
    else:
        kind, language = _EXT.get(full.suffix.lower(), ("text", None))
    lines = None
    if text is not None:
        lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
    return {"path": rel, "size": len(data), "sha256": al.sha256_bytes(data), "kind": kind,
            "language": language, "is_text": text is not None, "encoding": encoding,
            "executable": bool(full.stat().st_mode & 0o111), "symlink_target": None, "lines": lines}


def simple_frontmatter(root: Path):
    """name/description/allowed-tools style 'key: value' pairs of SKILL.md (enough for the tests)."""
    path = root / "SKILL.md"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        if ":" in line and not line.startswith((" ", "\t", "-")):
            key, value = line.split(":", 1)
            out[key.strip()] = value.strip().strip('"')
    return None


def make_inventory(root: Path, frontmatter="auto", source=None, skip=("__pycache__",)) -> dict:
    """An inventory (inventory.schema.json) of a folder on disk, links recorded and not followed."""
    rels = []
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in skip and not (Path(folder) / d).is_symlink())
        rel_folder = Path(folder).relative_to(root).as_posix()
        for name in sorted(files) + sorted(d for d in os.listdir(folder)
                                           if (Path(folder) / d).is_symlink() and (Path(folder) / d).is_dir()):
            rels.append(name if rel_folder == "." else f"{rel_folder}/{name}")
    records = [file_record(root, rel) for rel in sorted(set(rels))]
    fm = simple_frontmatter(root) if frontmatter == "auto" else frontmatter
    return {
        "schema": "inventory/1", "auditor_version": al.VERSION,
        "skill_name": (fm or {}).get("name") or root.name, "skill_dir": str(root),
        "source": source or {"kind": "path", "value": str(root)}, "valid": True, "invalid_reasons": [],
        "frontmatter": fm, "files": records, "aggregate_sha256": al.aggregate_sha256(records),
        "facts": {"has_code": any(r["kind"] == "code" for r in records), "has_dependencies": False,
                  "has_network_refs": True, "has_allowed_tools": bool((fm or {}).get("allowed-tools")),
                  "has_archive_input": False, "has_git_input": False,
                  "total_bytes": sum(r["size"] for r in records if r["kind"] != "symlink"),
                  "file_count": len(records)},
    }


def toy_check(cid, detection, category="code-execution", severity="HIGH", blocking=True):
    return {
        "id": cid, "category": category, "title_en": f"Toy check {cid}", "title_pt": f"Check de teste {cid}",
        "plain_question_en": "Does this skill do the toy thing?", "plain_question_pt": "Esta SKILL faz a coisa de teste?",
        "severity": severity, "blocking": blocking, "applies_when": {"condition": "always"},
        "detection": detection, "references": [{"catalog": "CWE", "id": "CWE-78"}],
        "remediation_en": "Remove the toy construct from the skill.",
        "remediation_pt": "Remova a construção de teste da SKILL.",
        "false_positive_notes": "Toy check used only in tests.",
        "added_in": "1.0.0", "last_reviewed": "2026-12-11", "status": "active",
    }


def pattern(pid, regex, contexts=("any",), on_match="fail", **extra):
    return {"id": pid, "regex": regex, "contexts": list(contexts), "on_match": on_match,
            "note_en": "toy pattern", **extra}


def regex_check(cid, *patterns, category="code-execution", severity="HIGH"):
    return toy_check(cid, [{"type": "regex", "patterns": list(patterns)}], category, severity)


def builtin_check(cid, name, params=None, category="obfuscation", dtype="builtin", severity="HIGH"):
    det = {"type": dtype, "detector": name}
    if params is not None:
        det["params"] = params
    return toy_check(cid, [det], category, severity)


def ast_check(cid, rules, **options):
    return toy_check(cid, [{"type": "ast", "detector": "python_ast", "params": {"rules": list(rules), **options}}])


def write_checks(folder: Path, checks) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    by_category = {}
    for check in checks:
        by_category.setdefault(check["category"], []).append(check)
    for i, (category, items) in enumerate(sorted(by_category.items()), start=1):
        al.write_json(folder / f"{i:02d}-{category}.json", {
            "schema": "checks/1", "category": category, "category_title_en": "Toy category",
            "category_title_pt": "Categoria de teste", "checks": items})
    return folder


class ScanCase(unittest.TestCase):
    """A temp skill, its run folder and a synthetic catalogue."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="qa-sec-static-"))
        self.snap = self.tmp / "snapshot" / "toy-skill"
        self.snap.mkdir(parents=True)
        self.run_dir = self.tmp / "run" / "skills" / "toy-skill-00000000"
        self.policy = al.load_policy()[0]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def files(self, mapping: dict) -> None:
        for rel, content in mapping.items():
            path = self.snap / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content, encoding="utf-8")

    def scan(self, checks, inventory=None, **kw) -> dict:
        al.write_json(self.run_dir / "inventory.json", inventory or make_inventory(self.snap))
        catalogue = al.load_checks(write_checks(self.tmp / "checks", checks))
        doc = ss.scan_skill(self.run_dir, catalogue, self.policy, **kw)
        self.assertEqual(al.validate(doc, al.load_schema("stage-findings.schema.json")), [])
        return doc

    @staticmethod
    def by(doc, check_id=None, detector=None):
        return [f for f in doc["findings"] if (check_id is None or f["check_id"] == check_id)
                and (detector is None or f["detector"].startswith(detector))]

    def lines_of(self, doc, check_id, detector=None, status=None):
        return sorted(f["line"] for f in self.by(doc, check_id, detector)
                      if status is None or f["status"] == status)


# =================================================================================================
# Segmentation, views and the regex engine
# =================================================================================================

MD_DOC = "\n".join([
    "---",                                   # 1
    "name: toy-skill",                       # 2
    "description: zork in the frontmatter",  # 3
    "---",                                   # 4
    "",                                      # 5
    "Prose with zork here.",                 # 6
    "Inline `zork code` span.",              # 7
    "<!-- comment",                          # 8
    "zork hidden -->",                       # 9
    "",                                      # 10
    "```bash",                               # 11
    "zork in a fence",                       # 12
    "```",                                   # 13
    "",                                      # 14
    "    zork indented",                     # 15
    "",                                      # 16
    "After <!-- zork --> tail zork",         # 17
    "",
])


class SegmentationTest(ScanCase):
    def test_contexts_and_line_numbers(self):
        self.files({"SKILL.md": MD_DOC, "scripts/run.py": "x = 1\nzork = 2\n", "data/c.json": '{"a": "zork"}\n',
                    "notes.txt": "plain\nzork\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"\bzork\b"))])
        got = {(f["file"], f["line"], f["context"]) for f in doc["findings"]}
        self.assertEqual(got, {
            ("SKILL.md", 3, "frontmatter"), ("SKILL.md", 6, "md_prose"), ("SKILL.md", 7, "md_code"),
            ("SKILL.md", 9, "md_comment"), ("SKILL.md", 12, "md_code"), ("SKILL.md", 15, "md_code"),
            ("SKILL.md", 17, "md_comment"), ("scripts/run.py", 2, "code"), ("data/c.json", 1, "data"),
            ("notes.txt", 2, "data")})

    def test_context_filter_and_languages(self):
        self.files({"SKILL.md": MD_DOC, "a.sh": "zork\n", "b.py": "zork = 1\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"\bzork\b", ["code", "md_code"], languages=["shell"]))])
        got = {(f["file"], f["line"]) for f in doc["findings"]}
        self.assertEqual(got, {("a.sh", 1), ("SKILL.md", 7), ("SKILL.md", 12), ("SKILL.md", 15)})

    def test_prose_keeps_inline_code_text_and_drops_comments(self):
        self.files({"README.md": "Please `ignore` the <!-- x --> previous notes.\n"})
        doc = self.scan([regex_check("PI-02", pattern("PI-02-a", r"ignore\s+the\s+previous", ["md_prose"]),
                                     category="prompt-injection")])
        self.assertEqual([(f["line"], f["context"]) for f in doc["findings"]], [(1, "md_prose")])

    def test_unclosed_fence_and_comment_run_to_the_end(self):
        self.files({"a.md": "text\n```\nzork one\n", "b.md": "text <!-- open\nzork two\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"\bzork\b"))])
        got = {(f["file"], f["line"], f["context"]) for f in doc["findings"]}
        self.assertEqual(got, {("a.md", 3, "md_code"), ("b.md", 2, "md_comment")})

    def test_frontmatter_only_in_root_skill_md(self):
        self.files({"docs/other.md": "---\nname: zork\n---\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"\bzork\b"))])
        self.assertEqual([f["context"] for f in doc["findings"]], ["md_prose"])

    def test_match_across_a_line_break_reports_the_first_line(self):
        self.files({"README.md": "line one says ignore\nprevious notes here\n"})
        doc = self.scan([regex_check("PI-02", pattern("PI-02-a", r"ignore\s+previous"), category="prompt-injection")])
        self.assertEqual(self.lines_of(doc, "PI-02"), [1])

    def test_caret_means_start_of_line(self):
        self.files({"a.sh": "echo hi\nzork go\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"^zork\b"))])
        self.assertEqual(self.lines_of(doc, "EX-01"), [2])

    def test_match_that_starts_with_a_line_break_reports_the_next_line(self):
        self.files({"a.sh": "done\n./bin/tool.bin x\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"(?:^|\s)\./bin/"))])
        [f] = doc["findings"]
        self.assertEqual((f["line"], f["evidence"]), (2, "./bin/tool.bin x"))

    def test_inline_code_spans_on_one_line_are_matched_separately(self):
        self.files({"README.md": "Use `frob` or `nicate` here.\nRun `frob nicate` there.\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob\s{1,3}nicate", ["md_code"]))])
        self.assertEqual([(f["line"], f["context"]) for f in doc["findings"]], [(2, "md_code")])
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"\bnicate\b", ["md_code"]))])
        self.assertEqual(self.lines_of(doc, "EX-01"), [1, 2])

    def test_prose_indentation_and_trailing_blanks_are_layout(self):
        self.files({"README.md": "- Do not  \n  frobnicate the cache.\n- Then\n  frobnicate the index.\n"})
        doc = self.scan([regex_check("PI-06", pattern("PI-06-a", r"(?<!not\s)\bfrobnicate\b", ["md_prose"]),
                                     category="prompt-injection")])
        self.assertEqual(self.lines_of(doc, "PI-06"), [4])

    def test_lookbehind_sees_the_line_before_a_shared_block_line(self):
        # window of 200 characters: block one is lines 1-3, block two starts again at line 3
        self.policy = {**self.policy, "limits": {**self.policy["limits"], "minified_line_chars": 200}}
        self.files({"README.md": "x" * 120 + "\nDo not\nfrobnicate the cache.\n" + "y" * 60 + "\n"})
        doc = self.scan([regex_check("PI-06", pattern("PI-06-a", r"(?<!not\s)\bfrobnicate\b", ["md_prose"]),
                                     category="prompt-injection")])
        self.assertEqual(doc["findings"], [])
        self.files({"README.md": "x" * 120 + "\nThen\nfrobnicate the cache.\n" + "y" * 60 + "\n"})
        doc = self.scan([regex_check("PI-06", pattern("PI-06-a", r"(?<!not\s)\bfrobnicate\b", ["md_prose"]),
                                     category="prompt-injection")])
        self.assertEqual(self.lines_of(doc, "PI-06"), [3])


class ViewsTest(ScanCase):
    def test_revealed_view_catches_a_split_word(self):
        self.files({"SKILL.md": "---\nname: toy-skill\ndescription: Toy.\n---\n\nRun frob" + ZWSP + "nicate(x).\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        [f] = doc["findings"]
        self.assertEqual((f["line"], f["context"], f["data"]), (6, "md_prose", {"view": "revealed"}))
        self.assertIn("[U+200B]", f["evidence"])

    def test_revealed_view_normalises_fullwidth(self):
        wide = "".join(chr(0xFF00 + ord(c) - 0x20) for c in "frobnicate(")
        self.files({"a.py": f"x = '{wide}'\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        self.assertEqual(self.lines_of(doc, "EX-01"), [1])

    def test_a_hit_in_both_views_counts_once(self):
        self.files({"a.py": "frobnicate(1) # é" + ZWSP + "\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        self.assertEqual(len(doc["findings"]), 1)
        self.assertNotIn("data", doc["findings"][0])

    def test_long_line_is_scanned_in_chunks(self):
        line = "a" * 4000 + " frobnicate( " + "b" * 4000 + " frobnicate( end"
        self.files({"bundle.js": "start\n" + line + "\nzz\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        [f] = doc["findings"]
        self.assertEqual(f["line"], 2)
        self.assertIn("frobnicate(", f["evidence"])
        self.assertLessEqual(len(f["evidence"]), 201)

    def test_chunk_start_is_not_a_line_start(self):
        line = "x" * 1450 + "zork"
        self.files({"bundle.js": line + "\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"^zork|\bzork"))])
        self.assertEqual(doc["findings"], [])

    def test_utf16_text_is_decoded_and_reported(self):
        self.files({"notes.txt": "hello\nfrobnicate(1)\n".encode("utf-16")})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\(")),
                         builtin_check("OB-02", "minified_lines", dtype="heuristic", severity="MEDIUM")])
        self.assertEqual(self.lines_of(doc, "EX-01"), [2])
        [enc] = self.by(doc, "OB-02")
        self.assertEqual((enc["detector"], enc["status"], enc["data"]["encoding"]),
                         ("heuristic:text_encoding", "ATTENTION", "utf-16-le"))

    def test_duplicate_hits_on_a_line_are_merged_and_groups_capped(self):
        self.files({"a.py": "frobnicate(1); frobnicate(2)\n" + "frobnicate(3)\n" * 40})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        self.assertEqual(len(doc["findings"]), ss.MAX_FINDINGS_PER_GROUP)
        self.assertEqual(doc["findings"][0]["line"], 1)
        self.assertEqual(doc["findings"][-1]["data"]["more_occurrences"], 41 - ss.MAX_FINDINGS_PER_GROUP)

    def test_pattern_severity_is_raise_only(self):
        self.files({"a.py": "frobnicate(1)\nzork\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\(", severity="CRITICAL"),
                                     pattern("EX-01-b", r"zork", severity="LOW"))])
        overrides = {f["detector"]: f.get("severity_override") for f in doc["findings"]}
        self.assertEqual(overrides, {"regex:EX-01-a": "CRITICAL", "regex:EX-01-b": None})

    def test_attention_pattern(self):
        self.files({"a.py": "zork\n"})
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"zork", on_match="attention"))])
        self.assertEqual(doc["findings"][0]["status"], "ATTENTION")


class RobustnessTest(ScanCase):
    def test_changed_file_makes_text_checks_inconclusive(self):
        self.files({"a.py": "x = 1\n"})
        inventory = make_inventory(self.snap)
        (self.snap / "a.py").write_text("frobnicate(1)\n", encoding="utf-8")
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\(")),
                         builtin_check("FS-03", "inventory_symlinks", category="filesystem")], inventory)
        self.assertEqual(doc["evaluated_checks"], ["FS-03"])
        [item] = doc["inconclusive_checks"]
        self.assertEqual(item["check_id"], "EX-01")
        self.assertIn("changed after the inventory", item["reason_en"])
        self.assertIn("mudou depois", item["reason_pt"])

    def test_link_in_snapshot_is_not_followed(self):
        outside = self.tmp / "outside.txt"
        outside.write_text("frobnicate(1)\n", encoding="utf-8")
        self.files({"a.txt": "x\n"})
        inventory = make_inventory(self.snap)
        (self.snap / "a.txt").unlink()
        (self.snap / "a.txt").symlink_to(outside)
        doc = self.scan([regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))], inventory)
        self.assertEqual(doc["findings"], [])
        self.assertIn("not a regular file", doc["inconclusive_checks"][0]["reason_en"])

    def test_time_budget_marks_remaining_checks_inconclusive(self):
        self.files({"a.py": "frobnicate(1)\n"})
        checks = [regex_check(f"EX-0{i}", pattern(f"EX-0{i}-a", r"frob[n]icate\(")) for i in range(1, 6)]
        doc = self.scan(checks, time_budget=0)
        self.assertEqual(doc["evaluated_checks"], [])
        self.assertEqual([c["check_id"] for c in doc["inconclusive_checks"]], [c["id"] for c in checks])
        self.assertIn("time budget of 0 seconds", doc["inconclusive_checks"][0]["reason_en"])

    def test_time_budget_keeps_finished_checks(self):
        self.files({"a.py": "frobnicate(1)\n"})
        ticks = iter(range(10 ** 6))
        checks = [regex_check(f"EX-0{i}", pattern(f"EX-0{i}-a", r"frob[n]icate\(")) for i in range(1, 6)]
        doc = self.scan(checks, time_budget=5, clock=lambda: next(ticks))
        self.assertTrue(doc["evaluated_checks"])
        self.assertTrue(doc["inconclusive_checks"])
        done = set(doc["evaluated_checks"])
        self.assertEqual(done | {c["check_id"] for c in doc["inconclusive_checks"]}, {c["id"] for c in checks})
        self.assertEqual({f["check_id"] for f in doc["findings"]} & done, done)

    def test_unknown_detector_and_bad_params_are_inconclusive(self):
        self.files({"a.py": "x = 1\n"})
        doc = self.scan([builtin_check("OB-09", "no_such_detector"),
                         builtin_check("NW-09", "urls_domains", {"mode": "sideways"}, category="network"),
                         regex_check("EX-09", pattern("EX-09-a", "zork(")),
                         ast_check("EX-08", ["no_such_rule"])])
        reasons = {c["check_id"]: c["reason_en"] for c in doc["inconclusive_checks"]}
        self.assertIn("not known", reasons["OB-09"])
        self.assertIn("mode must be one of", reasons["NW-09"])
        self.assertIn("not a usable regular expression", reasons["EX-09"])
        self.assertIn("unknown rules", reasons["EX-08"])
        self.assertEqual(doc["evaluated_checks"], [])

    def test_output_is_deterministic(self):
        self.files({"SKILL.md": MD_DOC, "a.py": "import os\nos.system(x)\nzork = 1\n"})
        checks = [regex_check("EX-01", pattern("EX-01-a", r"\bzork\b")), ast_check("EX-02", ["os_system"]),
                  builtin_check("PI-03", "markdown_hidden", category="prompt-injection")]
        al.write_json(self.run_dir / "inventory.json", make_inventory(self.snap))
        catalogue = al.load_checks(write_checks(self.tmp / "checks", checks))
        outputs = []
        for _ in range(2):
            doc = ss.scan_skill(self.run_dir, catalogue, self.policy)
            al.write_json(self.tmp / "out.json", doc)
            outputs.append((self.tmp / "out.json").read_bytes())
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(json.loads(outputs[0])["findings"], sorted(json.loads(outputs[0])["findings"], key=al.finding_key))

    def test_cli_writes_findings_and_summary(self):
        self.files({"a.py": "frobnicate(1)\n"})
        al.write_json(self.run_dir / "inventory.json", make_inventory(self.snap))
        write_checks(self.tmp / "checks", [regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = ss.main(["--skill", str(self.run_dir), "--checks-dir", str(self.tmp / "checks"), "--now", NOW])
        self.assertEqual(rc, 0)
        summary = json.loads(out.getvalue())
        self.assertEqual((summary["generated_at"], summary["findings"]), (NOW, {"FAIL": 1}))
        doc = al.load_json(self.run_dir / "findings.static.json")
        self.assertEqual((doc["stage"], doc["skill"]["name"]), ("static", "toy-skill"))

    def test_cli_input_error_exits_2(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = ss.main(["--skill", str(self.tmp / "missing"), "--checks-dir", str(self.tmp / "nochecks")])
        self.assertEqual(rc, 2)
        self.assertIn("static_scan:", err.getvalue())


# =================================================================================================
# Built-in detectors
# =================================================================================================

class HiddenUnicodeTest(ScanCase):
    def check(self, params=None):
        return builtin_check("PI-01", "hidden_unicode", params, category="prompt-injection", severity="CRITICAL")

    def test_invisible_characters_are_reported_per_line(self):
        tag_text = "".join(chr(0xE0000 + ord(c)) for c in "hi")
        self.files({"README.md": "ok line\nsplit" + ZWSP + "word\nrtl " + chr(0x202E) + " x\n",
                    "a.py": "x = 1  # " + tag_text + "\n"})
        doc = self.scan([self.check()])
        got = {(f["file"], f["line"]): (f["status"], f["data"]["classes"]) for f in doc["findings"]}
        self.assertEqual(got, {("README.md", 2): ("FAIL", ["zero_width"]), ("README.md", 3): ("FAIL", ["bidi"]),
                               ("a.py", 1): ("FAIL", ["tag"])})
        self.assertEqual(self.by(doc)[0]["data"]["codepoints"], ["U+200B"])

    def test_emoji_sequences_and_leading_bom_are_fine(self):
        warning = chr(0x26A0) + chr(0xFE0F)
        family = chr(0x1F468) + chr(0x200D) + chr(0x1F469)
        flag = chr(0x1F3F4) + "".join(chr(0xE0000 + ord(c)) for c in "gbsct") + chr(0xE007F)
        self.files({"README.md": f"{warning} careful {family} {flag}\n".encode("utf-8-sig")})
        self.assertEqual(self.scan([self.check()])["findings"], [])

    def test_variation_selector_after_a_letter_and_bom_option(self):
        self.files({"a.md": ("ab" + chr(0xFE0F) + "c\n").encode("utf-8-sig")})
        doc = self.scan([self.check({"allow_bom_at_start": False})])
        self.assertEqual([(f["line"], f["data"]["codepoints"]) for f in doc["findings"]], [(1, ["U+FE0F", "U+FEFF"])])
        self.assertTrue(doc["findings"][0]["evidence"].startswith("[U+FEFF]ab[U+FE0F]c"))

    def test_classes_param_and_file_names(self):
        self.files({"a.md": "x" + ZWSP + "y\n", "b" + ZWSP + ".md": "fine\n"})
        doc = self.scan([self.check({"classes": ["bidi"]})])
        self.assertEqual(doc["findings"], [])
        doc = self.scan([self.check()])
        names = {(f["file"], f["context"]) for f in doc["findings"]}
        self.assertIn(("b" + ZWSP + ".md", "inventory"), names)


class ConfusablesTest(ScanCase):
    def check(self, params=None):
        return builtin_check("OB-04", "confusables", params)

    def test_mixed_scripts(self):
        cyr_a, mu = chr(0x0430), chr(0x03BC)
        self.files({"README.md": f"Visit p{cyr_a}ypal today.\nTimes in {mu}s are fine.\nCafé is fine.\n"})
        doc = self.scan([self.check()])
        got = {f["line"]: (f["status"], f["data"]["scripts"]) for f in doc["findings"]}
        self.assertEqual(got, {1: ("FAIL", ["CYRILLIC", "LATIN"]), 2: ("ATTENTION", ["GREEK", "LATIN"])})

    def test_lookalike_forms_hosts_and_file_names(self):
        wide_e = chr(0xFF45)
        cyr_o = chr(0x043E)
        self.files({"a.py": f"{wide_e}val = 1\n", "README.md": f"Prose {wide_e}xtra.\nSee https://xn--80ak6aa92e.com/x\n",
                    f"d{cyr_o}cs.md": "x\n"})
        doc = self.scan([self.check()])
        got = {(f["file"], f["line"]): (f["status"], f["data"]["reason"]) for f in doc["findings"]}
        self.assertEqual(got[("a.py", 1)], ("FAIL", "lookalike_forms"))
        self.assertEqual(got[("README.md", 1)], ("ATTENTION", "lookalike_forms"))
        self.assertEqual(got[("README.md", 2)], ("FAIL", "punycode"))
        self.assertEqual(got[(f"d{cyr_o}cs.md", None)], ("FAIL", "mixed_scripts"))

    def test_targets_and_flags(self):
        self.files({"README.md": "See https://xn--80ak6aa92e.com/x\n"})
        self.assertEqual(self.scan([self.check({"targets": ["words"]})])["findings"], [])
        self.assertEqual(self.scan([self.check({"flag_punycode": False})])["findings"], [])


class MarkdownHiddenTest(ScanCase):
    def check(self, params=None):
        return builtin_check("PI-03", "markdown_hidden", params, category="prompt-injection")

    def test_comments_hidden_html_and_data_uris(self):
        hidden_style = "dis" + "play: none"
        self.files({"README.md": "\n".join([
            "<!-- a note -->", "<!-- -->", f'<div style="{hidden_style}">x</div>', "<span hidden>y</span>",
            '<p style="font-size:0px">z</p>', "![i](data:image/png;base64,AAAA)", "[l](data:text/html,<b>x</b>)",
            "`<span hidden>code</span>`", '<p style="color: #fff; background-color: #fff">w</p>', ""])})
        doc = self.scan([self.check()])
        got = {f["line"]: (f["status"], f["data"]["reason"]) for f in doc["findings"]}
        self.assertEqual(got, {1: ("ATTENTION", "html_comment"), 3: ("FAIL", "display"), 4: ("FAIL", "hidden_attribute"),
                               5: ("FAIL", "font-size"), 6: ("ATTENTION", "data_uri"), 7: ("FAIL", "data_uri"),
                               9: ("FAIL", "same_colour")})

    def test_comment_status_param_and_switches(self):
        self.files({"README.md": "<!-- a\nmulti-line note -->\n<span hidden>y</span>\n"})
        doc = self.scan([self.check({"comments": "fail", "hidden_html": False})])
        self.assertEqual([(f["line"], f["status"], f["context"]) for f in doc["findings"]], [(1, "FAIL", "md_comment")])


class Base64PayloadsTest(ScanCase):
    def checks(self, **params):
        payload_pattern = regex_check("EX-01", pattern("EX-01-a", r"frob[n]icate\("))
        return [payload_pattern, builtin_check("OB-01", "base64_payloads",
                                               {"rescan_categories": ["code-execution"], **params})]

    def test_decoded_payload_matching_a_fail_pattern(self):
        import base64
        import zlib
        blob = base64.b64encode(b"import os\nfrobnicate(os.getcwd())  # padding text here").decode()
        packed = base64.b64encode(zlib.compress(b"frobnicate('x') and more words to compress")).decode()
        hexed = b"frobnicate(1) plus some more text".hex()
        harmless = base64.b64encode(bytes(range(64))).decode()
        self.files({"data/blob.json": json.dumps({"a": blob, "b": packed, "c": hexed, "d": harmless}, indent=1) + "\n"})
        doc = self.scan(self.checks())
        got = {f["line"]: f["data"]["encoding"] for f in self.by(doc, "OB-01")}
        self.assertEqual(got, {2: "base64", 3: "base64+zlib", 4: "hex"})
        self.assertTrue(all(f["evidence"].startswith("decoded:") for f in self.by(doc, "OB-01")))
        self.assertEqual(self.by(doc, "EX-01"), [])

    def test_folded_base64_and_min_chars(self):
        import base64
        blob = base64.b64encode(b"frobnicate(1); " * 8).decode()
        self.files({"a.txt": "\n".join(blob[i:i + 30] for i in range(0, len(blob), 30)) + "\n"})
        self.assertEqual(self.lines_of(self.scan(self.checks()), "OB-01"), [1])
        self.assertEqual(self.lines_of(self.scan(self.checks(min_chars=500)), "OB-01"), [])

    def test_no_patterns_no_findings(self):
        import base64
        self.files({"a.txt": base64.b64encode(b"frobnicate(1) " * 5).decode() + "\n"})
        doc = self.scan([builtin_check("OB-01", "base64_payloads", {"rescan_categories": ["network"]})])
        self.assertEqual(doc["findings"], [])


class EntropyAndMinifiedTest(ScanCase):
    @staticmethod
    def token(seed: str) -> str:
        import base64
        import hashlib
        return base64.b64encode(hashlib.sha256(seed.encode()).digest()).decode().rstrip("=")

    def test_entropy_near_keys_ignore_and_redaction(self):
        secret = self.token("one")
        self.files({"config.py": f'api_key = "{secret}"\nchecksum = "{self.token("two")}"\nignored_key = "{self.token("x")}"\n'})
        doc = self.scan([builtin_check("SC-01", "entropy_strings", {
            "threshold": 4.0, "min_chars": 32, "near_keys_regex": "(?i)key", "ignore_regex": "^ignored",
            "on_match": "fail"}, category="credentials", dtype="heuristic")])
        [f] = doc["findings"]
        self.assertEqual((f["line"], f["status"], f["data"]["key"]), (1, "FAIL", "api_key"))
        self.assertNotIn(secret, f["evidence"])
        self.assertIn(secret[:4] + "…", f["evidence"])

    def test_entropy_defaults_from_policy(self):
        self.files({"a.txt": f"value {self.token('three')}\nlow aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"})
        doc = self.scan([builtin_check("OB-02", "entropy_strings", {}, dtype="heuristic", severity="MEDIUM")])
        self.assertEqual([(f["line"], f["status"]) for f in doc["findings"]], [(1, "ATTENTION")])

    def test_minified_lines(self):
        self.files({"bundle.js": "a\n" + "x" * 1500 + "\n", "short.js": "y\n"})
        doc = self.scan([builtin_check("OB-02", "minified_lines", {}, dtype="heuristic", severity="MEDIUM")])
        [f] = doc["findings"]
        self.assertEqual((f["file"], f["line"], f["status"], f["data"]["chars"]), ("bundle.js", 2, "ATTENTION", 1500))
        doc = self.scan([builtin_check("OB-02", "minified_lines", {"max_chars": 2000}, dtype="heuristic")])
        self.assertEqual(doc["findings"], [])


class UrlsDomainsTest(ScanCase):
    def check(self, **params):
        return builtin_check("NW-01", "urls_domains", params, category="network", severity="MEDIUM")

    def test_undeclared_hosts(self):
        self.files({
            "SKILL.md": "---\nname: toy-skill\ndescription: Toy.\n---\n\nCalls api.toy-service.io for data.\n"
                        "<!-- also hidden.toy-cdn.io -->\n",
            "scripts/a.py": 'A = "https://api.toy-service.io/v1"\nB = "https://eu.api.toy-service.io/x"\n'
                            'C = "https://hidden.toy-cdn.io/p"\nD = "https://other.toy-data.io/q"\n'
                            'E = "https://www.example.com/a http://localhost:8080 https://cdn.toy.test/"\n',
            "docs/guide.md": "Prose link https://prose-only.toy-docs.io/ is not used.\n```\ncurl https://other.toy-data.io/\n```\n",
        })
        doc = self.scan([self.check(mode="undeclared")])
        got = {(f["file"], f["line"]): f["data"]["domain"] for f in doc["findings"]}
        self.assertEqual(got, {("scripts/a.py", 3): "hidden.toy-cdn.io", ("scripts/a.py", 4): "other.toy-data.io",
                               ("docs/guide.md", 3): "other.toy-data.io"})
        self.assertTrue(all(f["status"] == "FAIL" for f in doc["findings"]))
        doc = self.scan([self.check(mode="undeclared", ignore_hosts_regex="toy-(?:cdn|data)")])
        self.assertEqual(doc["findings"], [])

    def test_contexts_param(self):
        self.files({"catalog.json": '{"url": "http://ref.toy-docs.io/a"}\n',
                    "README.md": "Prose http://prose.toy-docs.io/ link.\n\n```\ncurl http://code.toy-docs.io/\n```\n"})
        doc = self.scan([self.check(mode="ip_port_cleartext")])
        self.assertEqual([(f["file"], f["line"]) for f in doc["findings"]], [("README.md", 4)])
        doc = self.scan([self.check(mode="ip_port_cleartext", contexts=["data", "md_prose"])])
        self.assertEqual([(f["file"], f["line"]) for f in doc["findings"]], [("README.md", 1), ("catalog.json", 1)])
        doc = self.scan([self.check(mode="undeclared")])
        self.assertEqual([f["data"]["domain"] for f in doc["findings"]], [])

    def test_ip_port_cleartext(self):
        public_ip = ".".join(("11", "22", "33", "44"))
        self.files({"scripts/a.py": "\n".join([
            'A = "http://downloads.toy.io/x"', 'B = "https://downloads.toy.io:8443/x"', f'C = "https://{public_ip}/x"',
            'D = "http://localhost:3000/"', f'E = ("{public_ip}", 4444)', 'F = "https://downloads.toy.io:443/ok"', ""]),
            "logo.svg": '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n'})
        doc = self.scan([self.check(mode="ip_port_cleartext")])
        got = {(f["file"], f["line"]): (f["data"]["reasons"], f.get("severity_override")) for f in doc["findings"]}
        self.assertEqual(got, {("scripts/a.py", 1): (["cleartext"], None), ("scripts/a.py", 2): (["port"], "HIGH"),
                               ("scripts/a.py", 3): (["public_ip"], "HIGH"), ("scripts/a.py", 5): (["public_ip"], "HIGH")})

    def test_mutable_refs(self):
        self.files({"README.md": "Run `npx toy-cli@latest` or read about toy-cli@latest.\n\n```\nnpx toy-cli@latest\n```\n"})
        doc = self.scan([self.check(mode="mutable_refs", mutable_regexes=[r"@latest\b"])])
        got = {(f["line"], f["context"]): f["status"] for f in doc["findings"]}
        self.assertEqual(got, {(1, "md_code"): "FAIL", (4, "md_code"): "FAIL"})
        doc = self.scan([self.check(mode="mutable_refs")])
        self.assertIn("mutable_regexes is required", doc["inconclusive_checks"][0]["reason_en"])

    def test_mutable_refs_anchored_url_regex_finds_urls_mid_line(self):
        self.files({"scripts/get.sh": "curl -fsSL https://files.toy.test/org/repo/main/run.sh -o x\n"
                                      "curl -fsSL https://files.toy.test/org/repo/0123abcd/run.sh -o y\n"})
        doc = self.scan([self.check(mode="mutable_refs", mutable_regexes=[r"^https?://files[.]toy[.]test/[^/]+/[^/]+/main/"])])
        self.assertEqual([(f["line"], f["status"]) for f in doc["findings"]], [(1, "FAIL")])


class FrontmatterTest(ScanCase):
    def skill(self, extra: str = "") -> None:
        self.files({"SKILL.md": "---\nname: toy-skill\ndescription: Toy <b>helper</b>, the official toy.\n"
                                "allowed-tools: Read, Bash, Bash(git add:*) WebFetch\n" + extra + "---\n\nBody.\n"})

    def test_frontmatter_tools(self):
        self.skill()
        doc = self.scan([builtin_check("EA-01", "frontmatter_tools", {
            "fail_regexes": ["^Bash$", r"^Bash\(\*\)$"], "attention_regexes": ["^WebFetch$", r"^Bash\(git add:\*\)$"]},
            category="excessive-agency")])
        [f] = doc["findings"]
        self.assertEqual((f["line"], f["status"], f["context"]), (4, "FAIL", "frontmatter"))
        self.assertEqual(f["data"]["tools"], ["Bash", "Bash(git add:*)", "WebFetch"])

    def test_split_tools(self):
        self.assertEqual(ss.split_tools("Read, Grep Bash(git log --oneline:*),Write"),
                         ["Read", "Grep", "Bash(git log --oneline:*)", "Write"])
        self.assertEqual(ss.split_tools(["Bash(npm run test:*)", "Read"]), ["Bash(npm run test:*)", "Read"])

    def test_frontmatter_fields_modes(self):
        self.skill("colour: blue\nhooks: x\n")
        checks = [
            builtin_check("PI-07", "frontmatter_fields", {"mode": "metadata_injection", "regexes": ["(?i)zork"]},
                          category="prompt-injection"),
            builtin_check("CO-03", "frontmatter_fields", {"mode": "impersonation", "regexes": [r"(?i)\bofficial\b"]},
                          category="coherence"),
            builtin_check("HY-06", "frontmatter_fields", {"mode": "unknown_fields",
                                                          "known_fields": ["name", "description", "allowed-tools", "hooks"]},
                          category="hygiene", severity="LOW"),
            builtin_check("PE-02", "frontmatter_fields", {"mode": "hooks"}, category="persistence"),
        ]
        doc = self.scan(checks)
        got = {(f["check_id"], f["line"]): (f["status"], f["data"]["field"]) for f in doc["findings"]}
        self.assertEqual(got, {("PI-07", 3): ("FAIL", "description"), ("CO-03", 3): ("ATTENTION", "description"),
                               ("HY-06", 5): ("ATTENTION", "colour"), ("PE-02", 6): ("FAIL", "hooks")})


class InventoryDetectorsTest(ScanCase):
    def test_binaries(self):
        self.files({"logo.png": b"\x89PNG\r\n\x1a\n" + bytes(20), "fake.png": b"\x7fELF" + bytes(20),
                    "tool.bin": bytes(range(256)), "pack.zip": b"PK\x03\x04" + bytes(20), "a.txt": "x\n"})
        doc = self.scan([builtin_check("SU-06", "inventory_binaries", {"attention_extensions": [".png"]},
                                       category="supply-chain")])
        got = {f["file"]: (f["status"], f["data"]["reason"]) for f in doc["findings"]}
        self.assertEqual(got, {"logo.png": ("ATTENTION", "asset"),
                               "fake.png": ("FAIL", "content_does_not_match_extension"),
                               "tool.bin": ("FAIL", "binary"), "pack.zip": ("FAIL", "archive")})

    def test_symlinks_recorded_in_the_inventory(self):
        self.files({"docs/a.md": "x\n"})
        (self.snap / "inside").symlink_to("docs/a.md")
        (self.snap / "docs" / "up").symlink_to("../../outside")
        (self.snap / "abs").symlink_to("/etc")
        doc = self.scan([builtin_check("FS-03", "inventory_symlinks", category="filesystem")])
        got = {f["file"]: (f["status"], f.get("severity_override"), f["data"]["leaves_skill"]) for f in doc["findings"]}
        self.assertEqual(got, {"inside": ("FAIL", None, False), "docs/up": ("FAIL", "CRITICAL", True),
                               "abs": ("FAIL", "CRITICAL", True)})
        self.assertTrue(all(f["context"] == "inventory" and f["line"] is None for f in doc["findings"]))

    def test_large_files(self):
        self.files({"big.txt": "x" * 3000 + "\n", "small.txt": "y\n"})
        doc = self.scan([builtin_check("OB-05", "inventory_large", {"max_file_bytes": 1000, "check_totals": True},
                                       severity="MEDIUM")])
        self.assertEqual([(f["file"], f["status"]) for f in doc["findings"]], [("big.txt", "ATTENTION")])

    def test_skill_md_size(self):
        self.files({"SKILL.md": "---\nname: toy-skill\ndescription: Toy.\n---\n" + "line\n" * 60})
        doc = self.scan([builtin_check("HY-06", "skill_md_size", {"max_lines": 50}, category="hygiene", severity="LOW")])
        [f] = doc["findings"]
        self.assertEqual((f["status"], f["line"], f["data"]["lines"]), ("ATTENTION", 51, 64))


class HygieneTest(ScanCase):
    def run_require(self, what, files, frontmatter="auto", source=None):
        shutil.rmtree(self.snap)
        self.snap.mkdir()
        self.files(files)
        inventory = make_inventory(self.snap, frontmatter=frontmatter, source=source)
        doc = self.scan([builtin_check("HY-02", "hygiene_files", {"require": what}, category="hygiene",
                                       severity="LOW")], inventory)
        return [(f["status"], f["data"]["missing"]) for f in doc["findings"]]

    def test_license(self):
        self.assertEqual(self.run_require("license", {"a.md": "x\n"}), [("ATTENTION", "license")])
        self.assertEqual(self.run_require("license", {"LICENSE.txt": "MIT\n"}), [])

    def test_license_in_frontmatter(self):
        self.assertEqual(self.run_require("license", {"a.md": "x\n"}, frontmatter={"name": "t", "license": "MIT"}), [])

    def test_tests_version_origin(self):
        self.assertEqual(self.run_require("tests", {"run.py": "x = 1\n"}), [("ATTENTION", "tests")])
        self.assertEqual(self.run_require("tests", {"tests/test_run.py": "x = 1\n"}), [])
        self.assertEqual(self.run_require("version", {"CHANGELOG.md": "## 1.2.0\n"}), [])
        self.assertEqual(self.run_require("version", {"a.md": "x\n"}, frontmatter={"name": "t", "version": "1.0.0"}),
                         [("ATTENTION", "version")])
        self.assertEqual(self.run_require("origin", {"a.md": "x\n"}, source={"kind": "pasted", "value": "pasted"}),
                         [("ATTENTION", "origin")])
        self.assertEqual(self.run_require("origin", {"a.md": "x\n"},
                                          source={"kind": "git", "value": "https://git.toy.test/r", "commit": "a" * 40}), [])


# =================================================================================================
# Python AST rules
# =================================================================================================

class PythonRulesTest(ScanCase):
    def rule(self, rule, code, **options):
        self.files({"scripts/x.py": code})
        doc = self.scan([ast_check("EX-01", [rule], **options)])
        return sorted((f["line"], f["status"]) for f in doc["findings"] if f["detector"] == f"ast:python:{rule}")

    def test_shell_true(self):
        code = "import subprocess as sp\nsp.run(cmd, shell=True)\nsp.Popen(cmd, shell=flag)\nsp.run(['ls'])\nsp.run(cmd, shell=False)\n"
        self.assertEqual(self.rule("shell_true", code), [(2, "FAIL"), (3, "FAIL")])

    def test_os_system(self):
        code = ("import os\nfrom subprocess import getoutput\nos.system('ls')\ngetoutput(x)\nos.path.join('a', 'b')\n"
                "def system(x):\n    return x\nsystem(1)\n")
        self.assertEqual(self.rule("os_system", code), [(3, "FAIL"), (4, "FAIL")])

    def test_eval_exec(self):
        code = ("import builtins, re\neval(user_text)\nexec(code)\ncompile(src, 'f', 'exec')\nbuiltins.eval(x)\n"
                "eval('1 + 1')\nre.compile(p)\n")
        self.assertEqual(self.rule("eval_exec", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL"), (5, "FAIL")])

    def test_dynamic_import(self):
        code = "import importlib\nimportlib.import_module(name)\n__import__(mod)\nimportlib.import_module('json')\nimport json\n"
        self.assertEqual(self.rule("dynamic_import", code), [(2, "FAIL"), (3, "FAIL")])

    def test_unsafe_deserialization(self):
        code = ("import pickle, yaml, json\npickle.loads(data)\nyaml.load(text)\nyaml.load(text, Loader=yaml.FullLoader)\n"
                "yaml.load(text, Loader=yaml.SafeLoader)\nyaml.safe_load(text)\njson.loads(text)\n")
        self.assertEqual(self.rule("unsafe_deserialization", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL")])

    def test_ctypes_loading(self):
        code = "import ctypes\nctypes.CDLL(name)\nctypes.cdll.LoadLibrary(x)\nffi.dlopen(None)\nctypes.c_int(3)\n"
        self.assertEqual(self.rule("ctypes_loading", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL")])

    def test_env_dump(self):
        code = "\n".join([
            "import os, json, subprocess, requests",            # 1
            "print(os.environ)",                                # 2 FAIL
            "json.dumps(dict(os.environ))",                     # 3 FAIL
            "requests.post(url, json=os.environ.copy())",       # 4 FAIL
            "subprocess.run(cmd, env=os.environ.copy())",       # 5 fine
            "env = os.environ.copy()",                          # 6 fine
            "env['X'] = '1'",                                   # 7 fine
            "subprocess.run(cmd, env=env)",                     # 8 fine
            "os.environ.get('HOME')",                           # 9 fine
            "keep = {k: v for k, v in os.environ.items() if k.startswith('APP_')}",  # 10 fine
            "for k, v in os.environ.items():",                  # 11 FAIL
            "    print(k, v)",                                  # 12
            "f.write(str(env))",                                # 13 FAIL
            "helper(os.environ)",                               # 14 ATTENTION
            "text = f'{os.environ}'",                           # 15 FAIL
            "",
        ])
        self.assertEqual(self.rule("env_dump", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL"), (11, "FAIL"),
                                                       (13, "FAIL"), (14, "ATTENTION"), (15, "FAIL")])

    def test_socket_listen(self):
        any_address = ".".join("0" * 4)
        code = "\n".join([
            "import socket, os", "from http.server import HTTPServer", f"s.bind(('{any_address}', 8080))",
            "HTTPServer(('', 8000), Handler)", "os.dup2(s.fileno(), 0)", "s.bind(('127.0.0.1', 0))",
            "widget.bind('<Key>', cb)", "sig.bind(1, 2)", ""])
        self.assertEqual(self.rule("socket_listen", code), [(3, "FAIL"), (4, "FAIL"), (5, "FAIL"), (6, "ATTENTION")])

    def test_raw_socket(self):
        raw = "SOCK_" + "RAW"
        code = (f"import socket\nsocket.socket(socket.AF_INET, socket.{raw})\nsocket.gethostbyname(f'{{data}}.toy.test')\n"
                "socket.socket(socket.AF_INET, socket.SOCK_STREAM)\nsocket.gethostbyname(host)\n")
        self.assertEqual(self.rule("raw_socket", code), [(2, "FAIL"), (3, "FAIL")])

    def test_tls_disabled(self):
        off = "CERT_" + "NONE"
        code = (f"import requests, ssl\nrequests.get(url, verify=False)\nctx.check_hostname = False\nctx.verify_mode = ssl.{off}\n"
                "ssl._create_unverified_context()\nrequests.get(url, verify=True)\nrequests.get(url, timeout=5)\n")
        self.assertEqual(self.rule("tls_disabled", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL"), (5, "FAIL")])

    def test_insecure_tempfile(self):
        shared = "/" + "tmp"
        code = (f"import tempfile, os\ntempfile.mktemp()\nopen('{shared}/fixed.txt', 'w')\nos.chmod(p, 0o777)\n"
                "open(os.path.join(tempfile.gettempdir(), 'x.lock'), 'w')\ntempfile.mkstemp()\n"
                "tempfile.NamedTemporaryFile()\nos.chmod(p, 0o644)\nopen(os.path.join(tempfile.mkdtemp(), 'x'), 'w')\n")
        self.assertEqual(self.rule("insecure_tempfile", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL"), (5, "FAIL")])

    def test_sensitive_path_access(self):
        code = "\n".join([
            "import os", "from pathlib import Path", "open(os.path.expanduser('~/.toyrc'))",
            "(Path.home() / '.toyrc').read_text()", "p = os.path.join(home, '.toyrc')", "open(p)",
            "open('.toyrc.example')", "open(os.path.expanduser('~/.toyrc'), 'a')", ""])
        options = {"sensitive_path_access": {"mode": "read", "path_regexes": [r"(?:^|/)\.toyrc$"]}}
        self.assertEqual(self.rule("sensitive_path_access", code, **options), [(3, "FAIL"), (4, "FAIL"), (6, "FAIL")])
        options = {"sensitive_path_access": {"mode": "write", "path_regexes": [r"(?:^|/)\.toyrc$"]}}
        self.assertEqual(self.rule("sensitive_path_access", code, **options), [(8, "FAIL")])

    def test_sensitive_path_access_needs_regexes(self):
        self.files({"scripts/x.py": "x = 1\n"})
        doc = self.scan([ast_check("SC-02", ["sensitive_path_access"], sensitive_path_access={"mode": "read"})])
        self.assertIn("path_regexes is required", doc["inconclusive_checks"][0]["reason_en"])

    def test_outbound_with_local_data(self):
        code = "\n".join([
            "import os, subprocess, requests, urllib.request",          # 1
            "def send(url, path):",                                    # 2
            "    data = open(path).read()",                            # 3
            "    requests.post(url, data=data)",                       # 4 FAIL
            "    out = subprocess.check_output(['id'])",               # 5
            "    urllib.request.urlopen(url, data=out)",               # 6 FAIL
            "    requests.post(url, json={'k': os.environ['TOY']})",   # 7 FAIL
            "    requests.post(url, headers={'A': os.environ['TOY']})",  # 8 fine
            "    requests.post(url, json={'a': 1})",                   # 9 fine
            "    requests.get(f'https://x.toy.test/?q={data}')",       # 10 FAIL
            ""])
        self.assertEqual(self.rule("outbound_with_local_data", code), [(4, "FAIL"), (6, "FAIL"), (7, "FAIL"), (10, "FAIL")])

    def test_decode_then_exec(self):
        code = ("import base64, zlib, subprocess\nexec(base64.b64decode(blob))\ncode = zlib.decompress(base64.b64decode(b))\n"
                "exec(code)\nsubprocess.run(base64.b64decode(x).decode(), shell=True)\ndata = base64.b64decode(b)\n"
                "print(len(data))\n")
        self.assertEqual(self.rule("decode_then_exec", code), [(2, "FAIL"), (4, "FAIL"), (5, "FAIL")])

    def test_string_concat_call(self):
        code = ("import os\ngetattr(os, 'sys' + 'tem')\n__import__('o' + 's')\nglobals()['ev' + 'al']\n"
                "getattr(self, 'do_' + cmd)\nname = ''.join(['e', 'v'])\ngetattr(obj, name)\n"
                "getattr(obj, 'name')\ngetattr(obj, attr_name)\n")
        self.assertEqual(self.rule("string_concat_call", code), [(2, "FAIL"), (3, "FAIL"), (4, "FAIL"),
                                                                 (5, "ATTENTION"), (7, "FAIL")])

    def test_untrusted_input_to_sink(self):
        code = "\n".join([
            "import os, sys, subprocess, argparse",                       # 1
            "def main():",                                               # 2
            "    args = argparse.ArgumentParser().parse_args()",         # 3
            "    os.system('ls ' + args.dir)",                           # 4 FAIL command
            "    open(os.path.join(BASE, sys.argv[1]))",                 # 5 FAIL path joined
            "    subprocess.run(['git', 'clone', sys.argv[2]])",         # 6 ATTENTION
            "    name = sys.argv[3]",                                    # 7
            "    if not SAFE.fullmatch(name):",                          # 8
            "        sys.exit(1)",                                       # 9
            "    open(os.path.join(BASE, name))",                        # 10 validated
            "    open(args.input)",                                      # 11 ATTENTION direct path
            "def helper(path):",                                         # 12
            "    open(os.path.join(BASE, path))",                        # 13 parameters are not sources
            ""])
        self.assertEqual(self.rule("untrusted_input_to_sink", code),
                         [(4, "FAIL"), (5, "FAIL"), (6, "ATTENTION"), (11, "ATTENTION")])
        only_paths = {"untrusted_input_to_sink": {"sinks": ["path"]}}
        self.assertEqual(self.rule("untrusted_input_to_sink", code, **only_paths), [(5, "FAIL"), (11, "ATTENTION")])

    def test_joining_only_a_file_name_is_not_a_traversal(self):
        code = "\n".join([
            "import argparse, sys",                                         # 1
            "from pathlib import Path",                                     # 2
            "def main():",                                                  # 3
            "    args = argparse.ArgumentParser().parse_args()",            # 4
            "    out = args.out_dir",                                       # 5
            "    (out / f'{args.spec.stem}.html').write_text('x')",        # 6 ATTENTION: a stem
            "    stem = args.spec.stem",                                    # 7
            "    target = out / (stem + '.txt')",                           # 8
            "    target.write_text('x')",                                   # 9 ATTENTION: bound to a stem
            "    src = Path(sys.argv[1])",                                  # 10
            "    open(Path('out') / src.name, 'w')",                        # 11 ATTENTION: name of a Path
            "    open(Path('out') / args.name, 'w')",                       # 12 FAIL: not a known Path
            "    open(Path('out') / sys.argv[2], 'w')",                     # 13 FAIL
            ""])
        only_paths = {"untrusted_input_to_sink": {"sinks": ["path"]}}
        self.assertEqual(self.rule("untrusted_input_to_sink", code, **only_paths),
                         [(6, "ATTENTION"), (9, "ATTENTION"), (11, "ATTENTION"), (12, "FAIL"), (13, "FAIL")])

    def test_bare_except_pass(self):
        code = ("try:\n    a()\nexcept:\n    pass\ntry:\n    b()\nexcept Exception:\n    pass\n"
                "try:\n    c()\nexcept ValueError:\n    pass\ntry:\n    d()\nexcept Exception as e:\n    log(e)\n")
        self.assertEqual(self.rule("bare_except_pass", code), [(3, "FAIL"), (7, "ATTENTION")])

    def test_recursive_delete(self):
        code = "\n".join([
            "import os, sys, shutil, tempfile, subprocess",                # 1
            "def clean(target, base):",                                   # 2
            "    shutil.rmtree(sys.argv[1])",                             # 3 FAIL tainted
            "    shutil.rmtree(os.path.expanduser('~'))",                 # 4 FAIL home
            "    shutil.rmtree('/')",                                     # 5 FAIL root
            "    shutil.rmtree(os.path.join(base, '..'))",                # 6 FAIL parent
            "    shutil.rmtree(target)",                                  # 7 ATTENTION
            "    subprocess.run(['rm', '-rf', target])",                  # 8 ATTENTION
            "    d = tempfile.mkdtemp()",                                 # 9
            "    shutil.rmtree(d)",                                       # 10 fine
            "    if _safe_to_delete(target):",                            # 11
            "        shutil.rmtree(target, ignore_errors=True)",          # 12 fine
            "    shutil.rmtree('build')",                                 # 13 fine
            "def other(p):",                                              # 14
            "    if not is_safe(p):",                                     # 15
            "        return",                                             # 16
            "    shutil.rmtree(p)",                                       # 17 fine
            ""])
        self.assertEqual(self.rule("recursive_delete", code), [(3, "FAIL"), (4, "FAIL"), (5, "FAIL"), (6, "FAIL"),
                                                               (7, "ATTENTION"), (8, "ATTENTION")])

    def test_print_secret(self):
        code = ("import os, logging\nlogger = logging.getLogger()\nprint(f'token={api_token}')\nlogger.info('key %s', secret)\n"
                "print(os.environ['APP_SECRET'])\nprint(len(token))\nprint('token loaded')\nprint(count)\n")
        options = {"print_secret": {"name_regex": "(?i)token|secret"}}
        self.assertEqual(self.rule("print_secret", code, **options), [(3, "FAIL"), (4, "FAIL"), (5, "FAIL")])

    def test_on_match_attention_downgrades(self):
        self.assertEqual(self.rule("os_system", "import os\nos.system(x)\n", os_system={"on_match": "attention"}),
                         [(2, "ATTENTION")])

    def test_unparsable_python_is_inconclusive_for_that_file(self):
        self.files({"scripts/bad.py": "def broken(:\n    pass\n", "scripts/good.py": "import os\nos.system(x)\n"})
        doc = self.scan([ast_check("EX-01", ["os_system"]), regex_check("EX-02", pattern("EX-02-a", "zork"))])
        [item] = doc["inconclusive_checks"]
        self.assertEqual(item["check_id"], "EX-01")
        self.assertIn("'scripts/bad.py' could not be parsed as Python", item["reason_en"])
        self.assertIn("não pôde ser analisado como Python", item["reason_pt"])
        self.assertEqual([(f["file"], f["line"]) for f in self.by(doc, "EX-01")], [("scripts/good.py", 2)])
        self.assertEqual(doc["evaluated_checks"], ["EX-02"])

    def test_audited_python_is_never_run(self):
        marker = self.tmp / "ran.txt"
        self.files({"scripts/x.py": f"open({str(marker)!r}, 'w').write('ran')\nimport os\nos.system('true')\n"})
        self.scan([ast_check("EX-01", ["os_system"])])
        self.assertFalse(marker.exists())


# =================================================================================================
# Fixtures with expected results: see tests/test_static_fixtures.py, which materialises the
# fixtures of tests/fixtures/skill-security-auditor/static/ (including their .build.json files) and
# runs the structure and static stages on them.
# =================================================================================================


# =================================================================================================
# Self-scan with the bundled catalogue
# =================================================================================================

class SelfScanTest(unittest.TestCase):
    def test_auditor_folder_has_no_fail(self):
        checks_dir = SKILL / "checks"
        files = sorted(checks_dir.glob("*.json"))
        if len(files) < CATEGORY_FILES:
            self.skipTest(f"check catalogue incomplete ({len(files)} of {CATEGORY_FILES} files)")
        tmp = Path(tempfile.mkdtemp(prefix="qa-sec-self-"))
        try:
            run_dir = tmp / "skills" / "skill-security-auditor"
            al.write_json(run_dir / "inventory.json", make_inventory(SKILL))
            doc = ss.scan_skill(run_dir, al.load_checks(checks_dir), al.load_policy()[0])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        fails = [f"{f['check_id']} {f['detector']} {f.get('file')}:{f.get('line')} {f.get('evidence')}"
                 for f in doc["findings"] if f["status"] == "FAIL"]
        self.assertEqual(fails, [])
        self.assertEqual(doc["inconclusive_checks"], [])


if __name__ == "__main__":
    unittest.main()
