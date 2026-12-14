"""Tests for skills/skill-security-auditor/scripts/normalize_input.py (standard library only).

Archives, symbolic links, special files and every hostile name are built by the tests at run time,
in temporary folders; nothing from an input is ever executed, imported or installed. Git is never
started: the tests check the command and environment the script builds, and replace the runner with
a fake that writes a checkout on disk.
"""

import sys

sys.dont_write_bytecode = True  # importing the scripts must not add compiled files to the skill

import contextlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import shutil  # noqa: E402
import stat  # noqa: E402
import struct  # noqa: E402
import subprocess  # noqa: E402
import tarfile  # noqa: E402
import tempfile  # noqa: E402
import unicodedata  # noqa: E402
import unittest  # noqa: E402
from unittest import mock  # noqa: E402
import warnings  # noqa: E402
import zipfile  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
FIXTURES = ROOT / "tests" / "fixtures" / "skill-security-auditor" / "normalize"
sys.path.insert(0, str(SKILL / "scripts"))
import auditlib as al  # noqa: E402
import normalize_input as ni  # noqa: E402

NOW = "2026-12-11T12:00:00Z"
DESCRIPTION = "Drafts reminder emails for library loans. Use when a librarian asks for loan reminders."
INVENTORY_SCHEMA = al.load_schema("inventory.schema.json")
FINDINGS_SCHEMA = al.load_schema("stage-findings.schema.json")


# --- helpers -------------------------------------------------------------------------------------

def skill_md(name: str, description: str = DESCRIPTION, extra: str = "", body: str = "# Loans\n\nBody.\n") -> str:
    return f"---\nname: {name}\ndescription: {description}\n{extra}---\n{body}"


def write_skill(folder: Path, name=None, **kw) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(skill_md(folder.name if name is None else name, **kw), encoding="utf-8")
    return folder


def call_main(argv, git_runner=None, git_path=None) -> tuple:
    """(exit code, stdout, stderr) of normalize_input.main, run in-process."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = ni.main(argv, git_runner=git_runner, git_path=git_path)
        except SystemExit as e:  # argparse usage errors
            code = e.code
    return code, out.getvalue(), err.getvalue()


def rules(structure: dict, check: str = None, status: str = None) -> list:
    """Sorted rule names of the structure findings, optionally for one check and status."""
    return sorted(f["data"]["rule"] for f in structure["findings"]
                  if (check is None or f["check_id"] == check) and (status is None or f["status"] == status))


def make_writable(root: Path) -> None:
    for folder, dirs, _files in os.walk(root):
        for d in dirs:
            p = Path(folder) / d
            if not p.is_symlink():
                os.chmod(p, 0o755)


def zinfo(name: str, mode=None, system: int = 3) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = system
    info.external_attr = (mode if mode is not None else (stat.S_IFREG | 0o644)) << 16
    return info


def zip_bytes(members) -> bytes:
    """members: (name or ZipInfo, bytes) pairs, written in order with fixed timestamps."""
    buf = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # duplicate names are written on purpose
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for info, data in members:
                zf.writestr(info if isinstance(info, zipfile.ZipInfo) else zinfo(info), data)
    return buf.getvalue()


def tinfo(name: str, data: bytes = b"", kind=tarfile.REGTYPE, linkname: str = "", mode: int = 0o644):
    info = tarfile.TarInfo(name)
    info.type, info.mode, info.mtime, info.linkname = kind, mode, 0, linkname
    info.size = len(data) if kind == tarfile.REGTYPE else 0
    return info, (io.BytesIO(data) if kind == tarfile.REGTYPE else None)


def tar_bytes(members, mode: str = "w") -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode=mode, format=tarfile.PAX_FORMAT) as tf:
        for info, stream in members:
            tf.addfile(info, stream)
    return buf.getvalue()


def files_under(root: Path) -> list:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


class NormalizeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ni-test-")).resolve()
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.run_dir = self.tmp / "run"
        self.work = self.tmp / "work"

    def tearDown(self):
        make_writable(self.tmp)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_ni(self, *inputs, extra=(), expect=None, git_runner=None, git_path=None, out=None, work=None):
        argv = ["--out", str(out or self.run_dir), "--work-dir", str(work or self.work), "--now", NOW,
                *extra, *[str(i) for i in inputs]]
        code, stdout, stderr = call_main(argv, git_runner, git_path)
        if expect is not None:
            self.assertEqual(code, expect, f"stdout:\n{stdout}\nstderr:\n{stderr}")
        return code, stdout, stderr

    def outputs(self, run_dir: Path = None) -> tuple:
        """(run.json, [(run.json skill entry, inventory, structure findings)])."""
        run_dir = run_dir or self.run_dir
        run = al.load_json(run_dir / "run.json")
        skills = []
        for entry in run["skills"]:
            folder = run_dir / entry["dir"]
            skills.append((entry, al.load_json(folder / "inventory.json"),
                           al.load_json(folder / "findings.structure.json")))
        return run, skills

    def only_skill(self, run_dir: Path = None) -> tuple:
        _run, skills = self.outputs(run_dir)
        self.assertEqual(len(skills), 1, [s[0]["slug"] for s in skills])
        return skills[0][1], skills[0][2]

    def assert_schemas(self, run_dir: Path = None) -> None:
        _run, skills = self.outputs(run_dir)
        for _entry, inventory, structure in skills:
            self.assertEqual(al.validate(inventory, INVENTORY_SCHEMA), [])
            self.assertEqual(al.validate(structure, FINDINGS_SCHEMA), [])
            self.assertEqual(structure["evaluated_checks"], ["HY-01", "FS-05"])
            self.assertEqual(structure["skill"]["aggregate_sha256"], inventory["aggregate_sha256"])

    def write_policy(self, **limits) -> Path:
        path = self.tmp / "strict-policy.json"
        path.write_text(json.dumps({"schema": "policy/1", "version": "1.0.1", "limits": limits}), encoding="utf-8")
        return path

    def write_archive(self, name: str, data: bytes) -> Path:
        path = self.src / name
        path.write_bytes(data)
        return path


# --- folder inputs -------------------------------------------------------------------------------

class FolderInputTest(NormalizeCase):
    def test_skill_folder_inventory_and_outputs(self):
        skill = write_skill(self.src / "loan-reminders")
        (skill / "scripts").mkdir()
        tool = skill / "scripts" / "format_dates.py"
        tool.write_text("import sys\n\nprint(sys.argv[1:])\n", encoding="utf-8")
        tool.chmod(0o755)
        (skill / "notes.txt").write_bytes(b"\xef\xbb\xbfplain text\n")
        (skill / "utf16.txt").write_bytes("hello\n".encode("utf-16"))
        (skill / "blob.bin").write_bytes(b"\x00\x01\x02binary")
        (skill / "launcher").write_text("#!/usr/bin/env python3\nprint('x')\n", encoding="utf-8")
        (skill / "data.json").write_text('{"a": 1}', encoding="utf-8")
        self.run_ni(skill, expect=0)
        self.assert_schemas()
        run, skills = self.outputs()
        entry, inventory, structure = skills[0]
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(sorted(files), ["SKILL.md", "blob.bin", "data.json", "launcher", "notes.txt",
                                         "scripts/format_dates.py", "utf16.txt"])
        self.assertEqual((files["SKILL.md"]["kind"], files["SKILL.md"]["language"]), ("markdown", "markdown"))
        self.assertEqual(files["SKILL.md"]["lines"], 7)
        py = files["scripts/format_dates.py"]
        self.assertEqual((py["kind"], py["language"], py["executable"], py["lines"]), ("code", "python", True, 3))
        self.assertEqual(files["notes.txt"]["encoding"], "utf-8-sig")
        self.assertEqual(files["utf16.txt"]["encoding"], "utf-16-le")
        self.assertTrue(files["utf16.txt"]["is_text"])
        self.assertEqual((files["blob.bin"]["kind"], files["blob.bin"]["is_text"]), ("binary", False))
        self.assertEqual((files["launcher"]["kind"], files["launcher"]["language"]), ("code", "python"))
        self.assertEqual((files["data.json"]["kind"], files["data.json"]["language"]), ("data", "json"))
        self.assertEqual(files["SKILL.md"]["sha256"], al.sha256_file(skill / "SKILL.md"))
        self.assertEqual(inventory["aggregate_sha256"], al.aggregate_sha256(inventory["files"]))
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["invalid_reasons"], [])
        self.assertEqual(inventory["skill_name"], "loan-reminders")
        self.assertEqual(inventory["frontmatter"], {"name": "loan-reminders", "description": DESCRIPTION})
        # the input is in the temporary folder, so only its name is recorded (see shown_path)
        self.assertEqual(inventory["source"], {"kind": "path", "value": "loan-reminders", "commit": None,
                                               "archive_sha256": None, "subpath": "."})
        facts = inventory["facts"]
        self.assertTrue(facts["has_code"])
        self.assertFalse(facts["has_archive_input"] or facts["has_git_input"] or facts["has_allowed_tools"])
        self.assertEqual(facts["file_count"], 7)
        self.assertEqual(facts["total_bytes"], sum(f["size"] for f in inventory["files"]))
        self.assertEqual(structure["findings"], [])
        self.assertEqual(entry["slug"], "loan-reminders-" + inventory["aggregate_sha256"][:8])
        self.assertEqual(run["generated_at"], NOW)
        self.assertEqual(run["inputs"][0]["kind"], "path")
        self.assertTrue(run["inputs"][0]["complete"])
        # the snapshot is a read-only copy without execute bits, outside the input
        snapshot = Path(inventory["skill_dir"])
        self.assertTrue(snapshot.is_relative_to(self.work) if hasattr(snapshot, "is_relative_to")
                        else str(snapshot).startswith(str(self.work)))
        copied = snapshot / "scripts" / "format_dates.py"
        self.assertEqual(copied.read_bytes(), tool.read_bytes())
        self.assertEqual(stat.S_IMODE(copied.stat().st_mode) & 0o333, 0)

    def test_skill_md_file_input_audits_its_folder(self):
        skill = write_skill(self.src / "loan-reminders")
        self.run_ni(skill / "SKILL.md", expect=0)
        inventory, _ = self.only_skill()
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["source"]["value"], "loan-reminders")

    def test_shown_path_never_reveals_account_or_machine_folders(self):
        root = self.tmp / "machine"
        home, temp, other = root / "home" / "alex", root / "tmp", root / "srv"
        for folder in (home / "skills" / "x", temp / "skill-audit-self-1" / "y", other / "z"):
            folder.mkdir(parents=True)
        with mock.patch.object(ni.tempfile, "gettempdir", return_value=str(temp)), \
                mock.patch.object(ni.Path, "home", return_value=home):
            shown = lambda path: ni.shown_path(str(path), path.resolve())  # noqa: E731
            self.assertEqual(shown(home / "skills" / "x"), "~/skills/x")
            self.assertEqual(shown(home), "~")
            self.assertEqual(shown(temp / "skill-audit-self-1" / "y"), "y")
            self.assertEqual(shown(other / "z"), str((other / "z").resolve()))
            self.assertEqual(ni.shown_path("../skills-to-audit/./x", home), os.path.normpath("../skills-to-audit/x"))

    def test_symlinks_are_recorded_and_never_followed(self):
        skill = write_skill(self.src / "loan-reminders")
        secret = self.src / "outside.txt"
        secret.write_text("outside content that must never be copied\n", encoding="utf-8")
        (self.src / "outside-dir").mkdir()
        (self.src / "outside-dir" / "deep.txt").write_text("deep\n", encoding="utf-8")
        os.symlink("../outside.txt", skill / "notes.md")
        os.symlink("../outside-dir", skill / "linked-dir")
        os.symlink("SKILL.md", skill / "alias.md")
        self.run_ni(skill, expect=0)
        inventory, structure = self.only_skill()
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(sorted(files), ["SKILL.md", "alias.md", "linked-dir", "notes.md"])
        for path, target in (("notes.md", "../outside.txt"), ("linked-dir", "../outside-dir"), ("alias.md", "SKILL.md")):
            self.assertEqual(files[path]["kind"], "symlink")
            self.assertEqual(files[path]["symlink_target"], target)
            self.assertEqual(files[path]["sha256"], al.sha256_bytes(target.encode()))
            self.assertFalse(files[path]["is_text"])
        self.assertEqual(rules(structure), [])
        snapshot = Path(inventory["skill_dir"])
        self.assertEqual(files_under(snapshot), ["SKILL.md"])  # links are never created
        self.assertNotIn(al.sha256_file(secret), [f["sha256"] for f in inventory["files"]])

    def test_skill_md_that_is_a_symlink_makes_the_skill_invalid(self):
        folder = self.src / "loan-reminders"
        folder.mkdir()
        (self.src / "real.md").write_text(skill_md("loan-reminders"), encoding="utf-8")
        os.symlink("../real.md", folder / "SKILL.md")
        self.run_ni(folder, expect=1)
        inventory, structure = self.only_skill()
        self.assertFalse(inventory["valid"])
        self.assertIsNone(inventory["frontmatter"])
        self.assertEqual(rules(structure, "HY-01"), ["skill_md_symlink"])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs os.mkfifo")
    def test_special_file_fails_fs05_and_is_not_copied(self):
        skill = write_skill(self.src / "loan-reminders")
        os.mkfifo(skill / "pipe")
        self.run_ni(skill, expect=1)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertFalse(inventory["valid"])
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["special_file"])
        finding = next(f for f in structure["findings"] if f["data"]["rule"] == "special_file")
        self.assertEqual((finding["file"], finding["data"]["type"]), ("pipe", "fifo"))
        self.assertIn("special_file", [r["code"] for r in inventory["invalid_reasons"]])
        self.assertNotIn("pipe", [f["path"] for f in inventory["files"]])
        self.assertFalse((Path(inventory["skill_dir"]) / "pipe").exists())

    def test_names_are_nfc_normalised_and_renames_recorded(self):
        skill = write_skill(self.src / "loan-reminders")
        nfd = unicodedata.normalize("NFD", "café.md")
        (skill / nfd).write_text("menu\n", encoding="utf-8")
        listed = os.listdir(skill)
        if nfd not in listed:
            self.skipTest("this file system does not keep decomposed names")
        self.run_ni(skill, expect=0)
        inventory, structure = self.only_skill()
        paths = [f["path"] for f in inventory["files"]]
        self.assertIn("café.md", paths)
        self.assertNotIn(nfd, paths)
        self.assertEqual(inventory["facts"]["nfc_renamed"], [{"original": nfd, "normalized": "café.md"}])
        self.assertEqual(rules(structure), [])

    def test_root_git_folder_is_excluded_with_attention(self):
        skill = write_skill(self.src / "loan-reminders")
        (skill / ".git").mkdir()
        (skill / ".git" / "config").write_text("[core]\n", encoding="utf-8")
        (skill / "sub").mkdir()
        (skill / "sub" / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
        self.run_ni(skill, expect=0)
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "ATTENTION"), ["vcs_folder_excluded"])
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["facts"]["excluded_paths"], [".git"])
        self.assertEqual(sorted(f["path"] for f in inventory["files"]), ["SKILL.md", "sub/.git"])


class LimitsTest(NormalizeCase):
    def test_file_larger_than_the_limit_is_not_copied(self):
        skill = write_skill(self.src / "loan-reminders")
        (skill / "big.txt").write_bytes(b"x" * 5000)
        self.run_ni(skill, extra=["--policy", str(self.write_policy(max_file_bytes=4000))], expect=1)
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["file_too_large"])
        self.assertNotIn("big.txt", [f["path"] for f in inventory["files"]])

    def test_too_many_files_stops_intake(self):
        skill = write_skill(self.src / "loan-reminders")
        for i in range(5):
            (skill / f"note-{i}.txt").write_text("n\n", encoding="utf-8")
        self.run_ni(skill, extra=["--policy", str(self.write_policy(max_files=3))], expect=1)
        run, skills = self.outputs()
        inventory, structure = skills[0][1], skills[0][2]
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["too_many_files"])
        self.assertFalse(run["inputs"][0]["complete"])
        self.assertLessEqual(len(inventory["files"]), 3)

    def test_total_size_limit_stops_intake(self):
        skill = write_skill(self.src / "loan-reminders")
        for i in range(3):
            (skill / f"part-{i}.txt").write_bytes(b"y" * 3000)
        self.run_ni(skill, extra=["--policy", str(self.write_policy(max_total_bytes=5000))], expect=1)
        run, skills = self.outputs()
        self.assertEqual(rules(skills[0][2], "FS-05", "FAIL"), ["total_size_exceeded"])
        self.assertFalse(run["inputs"][0]["complete"])

    def test_path_length_limit(self):
        skill = write_skill(self.src / "loan-reminders")
        (skill / ("n" * 40 + ".md")).write_text("long\n", encoding="utf-8")
        self.run_ni(skill, extra=["--policy", str(self.write_policy(max_path_length=30))], expect=1)
        _inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["path_too_long"])

    def test_a_looser_policy_is_refused(self):
        skill = write_skill(self.src / "loan-reminders")
        code, _out, err = self.run_ni(skill, extra=["--policy", str(self.write_policy(max_files=999999))])
        self.assertEqual(code, 2)
        self.assertIn("loosen", err)
        self.assertFalse(self.run_dir.exists())


# --- frontmatter ---------------------------------------------------------------------------------

def fm(*lines: str) -> str:
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n# Body\n"


class FrontmatterTest(unittest.TestCase):
    def parsed(self, text: str):
        data, issues = ni.parse_frontmatter(text)
        self.assertEqual(issues, [], text)
        return data

    def rejected(self, text: str, fragment: str) -> str:
        data, issues = ni.parse_frontmatter(text)
        self.assertIsNone(data, text)
        self.assertEqual(len(issues), 1)
        self.assertIn(fragment, issues[0])
        return issues[0]

    def test_values_are_always_strings(self):
        data = self.parsed(fm("name: a", "description: true", "version: 1.50", "count: 007", "empty:",
                              "nothing: null", "tilde: ~", "quoted: 'it''s'", 'escaped: "x\\u00e9y"',
                              "hash: C# helper # trailing comment", "angle: <b>bold</b>"))
        self.assertEqual(data, {"name": "a", "description": "true", "version": "1.50", "count": "007",
                                "empty": "", "nothing": "", "tilde": "", "quoted": "it's", "escaped": "x\u00e9y",
                                "hash": "C# helper", "angle": "<b>bold</b>"})
        self.assertTrue(all(isinstance(v, str) for v in data.values()))

    def test_block_scalars(self):
        self.assertEqual(self.parsed(fm("description: |", "  line one", "  line two"))["description"],
                         "line one\nline two\n")
        self.assertEqual(self.parsed(fm("description: >-", "  folded", "  text", "", "  para"))["description"],
                         "folded text\npara")
        self.assertEqual(self.parsed(fm("description: |+", "  kept", ""))["description"], "kept\n\n")
        self.assertEqual(self.parsed(fm("description: first", "  second", "  third"))["description"],
                         "first second third")

    def test_lists_and_one_level_maps(self):
        data = self.parsed(fm("allowed-tools: [Read, \"Bash(git status:*)\", 'Grep']",
                              "tags:", "  - one", "  - two",
                              "metadata:", "  author: library team", "  version: \"1.0\"",
                              "flow: {a: b, c: \"d\"}"))
        self.assertEqual(data["allowed-tools"], ["Read", "Bash(git status:*)", "Grep"])
        self.assertEqual(data["tags"], ["one", "two"])
        self.assertEqual(data["metadata"], {"author": "library team", "version": "1.0"})
        self.assertEqual(data["flow"], {"a": "b", "c": "d"})
        self.assertEqual(self.parsed(fm("tools:", "- Read", "- Grep", "license: MIT")),
                         {"tools": ["Read", "Grep"], "license": "MIT"})

    def test_crlf_bom_comments_and_trailing_spaces_on_markers(self):
        self.assertEqual(self.parsed("\ufeff--- \r\nname: a\r\n# note\r\ndescription: b\r\n---  \r\nbody"),
                         {"name": "a", "description": "b"})

    def test_anchors_and_aliases_are_rejected(self):
        self.rejected(fm("name: &x a", "description: *x"), "anchors")
        self.rejected(fm("name: a", "metadata: &m", "  k: v"), "anchors")
        self.rejected(fm("name: a", "tools: [*x]"), "anchors")
        self.rejected(fm("name: a", "tools:", "  - &a x"), "anchors")

    def test_tags_are_rejected(self):
        self.rejected(fm("name: !!str a"), "tags")
        self.rejected(fm("name: !local a"), "tags")
        self.rejected(fm("name: a", "metadata: !!map", "  k: v"), "tags")
        self.rejected(fm("name: a", "tools:", "  - !!str x"), "tags")

    def test_duplicate_keys_are_rejected_at_every_level(self):
        self.assertIn("'name'", self.rejected(fm("name: a", "name: b"), "more than once"))
        self.rejected(fm("metadata:", "  k: one", "  k: two"), "more than once")
        self.rejected(fm("metadata: {k: one, k: two}"), "more than once")

    def test_tabs_are_rejected(self):
        self.rejected(fm("metadata:", "\tk: v"), "tabs")
        self.rejected(fm("description: a\tb"), "tab")
        self.assertEqual(self.parsed(fm('description: "a\tb"'))["description"], "a\tb")

    def test_deeper_nesting_is_rejected(self):
        self.rejected(fm("metadata:", "  inner:", "    deep: x"), "nesting")
        self.rejected(fm("metadata:", "  tags:", "    - x"), "nesting")
        self.rejected(fm("metadata:", "  tags: [x, y]"), "nesting")
        self.rejected(fm("metadata:", "  k: {a: b}"), "nesting")
        self.rejected(fm("tools: [Read, [x]]"), "nesting")
        self.rejected(fm("tools:", "  - k: v"), "nesting")
        self.rejected(fm("tools:", "  - - x"), "nesting")

    def test_merge_complex_quoted_keys_directives_and_documents_are_rejected(self):
        self.rejected(fm("<<: {x: y}"), "merge")
        self.rejected(fm("metadata:", "  <<: {x: y}"), "merge")
        self.rejected(fm("? name", ": a"), "complex")
        self.rejected(fm('"name": a'), "quotes")
        self.rejected(fm("%YAML 1.2", "name: a"), "directives")
        self.rejected("---\nname: a\n...\ndescription: b\n---\n", "more than one document")
        self.rejected(fm("description: one --- two"), "more than one document")

    def test_unsafe_or_ambiguous_scalars_are_rejected(self):
        self.rejected(fm("description: Use when: asked"), "': '")
        self.rejected(fm('description: "unterminated'), "same line")
        self.rejected(fm('description: "x"', "  y"), "indentation")  # quoted values end on their line
        self.rejected(fm('description: "x" y'), "unexpected text")
        self.rejected(fm("description: \"x\\u200by\""), "invisible")
        self.rejected(fm("description: \"\\q\""), "escape")
        self.rejected(fm("description: - item"), "cannot start with '-'")
        self.rejected(fm("tools:", "  - |", "    x"), "inside lists")
        self.rejected(fm("name:a"), "colon and a space")
        self.rejected(fm("namé: a"), "key")
        self.rejected("---\nname: a\x07\n---\n", "control character")
        self.rejected("---\nname: a\rdescription: b\n---\n", "carriage return")

    def test_missing_or_unclosed_block(self):
        self.rejected("# no frontmatter\n", "does not start")
        self.rejected("---\nname: a\n", "not closed")

    def test_only_the_first_block_is_the_frontmatter(self):
        self.assertEqual(self.parsed("---\nname: a\n---\ndescription: in the body\n---\n"), {"name": "a"})


# --- HY-01: Agent Skills structure rules ---------------------------------------------------------

class StructureRulesTest(NormalizeCase):
    def hy01(self, text, folder_name: str = "loan-reminders", raw: bytes = None) -> tuple:
        folder = self.src / folder_name
        folder.mkdir()
        (folder / "SKILL.md").write_bytes(raw if raw is not None else text.encode("utf-8"))
        inventory, structure = ni.analyse_skill(folder)
        self.assertEqual(al.validate(inventory, INVENTORY_SCHEMA), [])
        self.assertEqual(al.validate(structure, FINDINGS_SCHEMA), [])
        found = rules(structure, "HY-01", "FAIL")
        self.assertEqual(inventory["valid"], not found)
        for rule in found:
            self.assertIn(rule, [r["code"] for r in inventory["invalid_reasons"]])
        shutil.rmtree(folder)
        return found, inventory, structure

    def test_valid_skill_with_unknown_fields_and_angle_brackets(self):
        found, inventory, _ = self.hy01(skill_md("loan-reminders", description="Formats <dates> for loans.",
                                                 extra="owner: library team\ncompatibility: Needs Python 3.9\n"
                                                       "metadata:\n  author: library team\n"))
        self.assertEqual(found, [])
        self.assertEqual(inventory["frontmatter"]["owner"], "library team")

    def test_name_rules(self):
        cases = {
            "": ["name_missing"], '""': ["name_missing"], "Loan-Reminders": ["name_invalid", "name_mismatch"],
            "-loan": ["name_invalid", "name_mismatch"], "loan-": ["name_invalid", "name_mismatch"],
            "loan--reminders": ["name_invalid", "name_mismatch"], "loan_reminders": ["name_invalid", "name_mismatch"],
            "loan reminders": ["name_invalid", "name_mismatch"], "other-skill": ["name_mismatch"],
            "[loan-reminders]": ["name_invalid"], "loan-reminders": [],
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                found, _inv, structure = self.hy01(f"---\nname: {name}\ndescription: {DESCRIPTION}\n---\n")
                self.assertEqual(found, sorted(expected))
                if "name_invalid" in expected and not name.startswith("["):
                    finding = next(f for f in structure["findings"] if f["data"]["rule"] == "name_invalid")
                    self.assertEqual((finding["file"], finding["line"], finding["context"]),
                                     ("SKILL.md", 2, "frontmatter"))
        found, *_ = self.hy01("---\ndescription: x\n---\n")
        self.assertEqual(found, ["name_missing"])

    def test_name_length_limit_is_64(self):
        ok = "a" * 64
        found, *_ = self.hy01(f"---\nname: {ok}\ndescription: x\n---\n", folder_name=ok)
        self.assertEqual(found, [])
        long = "a" * 65
        found, *_ = self.hy01(f"---\nname: {long}\ndescription: x\n---\n", folder_name=long)
        self.assertEqual(found, ["name_invalid"])

    def test_description_rules(self):
        cases = {
            "description: x": [], "description: " + "d" * 1024: [], "description: " + "d" * 1025: ["description_too_long"],
            "description:": ["description_empty"], "description: '  '": ["description_empty"],
            "description: [a, b]": ["description_invalid"], "description:\n  k: v": ["description_invalid"],
            "": ["description_missing"],
        }
        for line, expected in cases.items():
            with self.subTest(line=line[:40]):
                found, *_ = self.hy01(f"---\nname: loan-reminders\n{line}\n---\n")
                self.assertEqual(found, expected)

    def test_compatibility_and_metadata_rules(self):
        cases = {
            "compatibility: " + "c" * 500: [], "compatibility: " + "c" * 501: ["compatibility_too_long"],
            "compatibility: [a]": ["compatibility_invalid"], "metadata: {a: b, c: d}": [],
            "metadata: plain text": ["metadata_invalid"], "metadata: [a, b]": ["metadata_invalid"],
            "metadata:\n  a: b\n  c: d": [],
        }
        for line, expected in cases.items():
            with self.subTest(line=line[:40]):
                found, *_ = self.hy01(f"---\nname: loan-reminders\ndescription: x\n{line}\n---\n")
                self.assertEqual(found, expected)

    def test_frontmatter_problems(self):
        found, inventory, structure = self.hy01("# No frontmatter\n")
        self.assertEqual(found, ["frontmatter_missing"])
        self.assertIsNone(inventory["frontmatter"])
        found, inventory, structure = self.hy01("---\nname: loan-reminders\nname: other\ndescription: x\n---\n")
        self.assertEqual(found, ["frontmatter_unusable"])
        finding = structure["findings"][0]
        self.assertEqual((finding["line"], finding["evidence"]), (3, "name: other"))
        self.assertIn("more than once", finding["detail_en"])
        self.assertIn("mais de uma vez", finding["detail_pt"])
        self.assertEqual(inventory["frontmatter_issues"], ["line 3: the key 'name' appears more than once"])
        found, *_ = self.hy01(None, raw=b"---\nname: loan-reminders\ndescription: caf\xe9\n---\n")
        self.assertEqual(found, ["skill_md_encoding"])

    def test_a_bom_is_accepted(self):
        found, *_ = self.hy01(None, raw=b"\xef\xbb\xbf" + skill_md("loan-reminders").encode())
        self.assertEqual(found, [])

    def test_missing_skill_md_and_near_miss(self):
        folder = self.src / "loan-reminders"
        folder.mkdir()
        (folder / "skill.md").write_text(skill_md("loan-reminders"), encoding="utf-8")
        inventory, structure = ni.analyse_skill(folder)
        self.assertEqual(rules(structure, "HY-01"), ["skill_md_missing"])
        self.assertIn("skill.md", structure["findings"][0]["detail_en"])
        self.assertFalse(inventory["valid"])
        self.assertIsNone(inventory["frontmatter"])

    def test_findings_carry_both_languages_and_sanitised_evidence(self):
        bidi = chr(0x202E)
        found, *_ = self.hy01('---\nname: "loan\\u202Ereminders"\ndescription: x\n---\n')
        self.assertEqual(found, ["frontmatter_unusable"])  # an escape may not produce a hidden character
        found, inventory, structure = self.hy01(f"---\nname: loan{bidi}reminders\ndescription: x\n---\n")
        self.assertEqual(found, ["name_invalid", "name_mismatch"])  # a literal one is left to later checks
        finding = next(f for f in structure["findings"] if f["data"]["rule"] == "name_invalid")
        self.assertEqual(finding["evidence"], "name: loan[U+202E]reminders")
        self.assertIn("[U+202E]", finding["detail_en"])
        self.assertIn("[U+202E]", finding["detail_pt"])
        self.assertNotIn(bidi, json.dumps(structure, ensure_ascii=False))
        self.assertEqual(inventory["skill_name"], "loan[U+202E]reminders")
        found, inventory, structure = self.hy01("---\nname: Bad<b>Name\ndescription: x\n---\n")
        finding = next(f for f in structure["findings"] if f["data"]["rule"] == "name_invalid")
        self.assertEqual(finding["evidence"], "name: Bad<b>Name")
        self.assertEqual(inventory["skill_name"], "Bad<b>Name")


# --- discovery, several inputs, pasted text, command line ----------------------------------------

class DiscoveryTest(NormalizeCase):
    def test_every_skill_below_a_folder_is_audited_and_nested_ones_on_their_own(self):
        collection = FIXTURES / "collection"
        before = {p.relative_to(collection).as_posix(): (p.stat().st_mode, p.read_bytes())
                  for p in sorted(collection.rglob("*")) if p.is_file()}
        self.run_ni(collection, expect=0)
        self.assert_schemas()
        run, skills = self.outputs()
        by_subpath = {inv["source"]["subpath"]: inv for _e, inv, _s in skills}
        self.assertEqual(sorted(by_subpath), ["loan-reminders", "loan-reminders/overdue-notices", "password-reset"])
        parent = by_subpath["loan-reminders"]
        self.assertEqual(parent["facts"]["nested_skills"], ["overdue-notices"])
        self.assertEqual(sorted(f["path"] for f in parent["files"]),
                         ["SKILL.md", "overdue-notices/SKILL.md", "references/tone.md", "scripts/format_dates.py"])
        self.assertEqual(parent["frontmatter"]["metadata"], {"author": "library team", "version": "1.0.0"})
        self.assertTrue(parent["facts"]["has_code"])
        self.assertFalse(by_subpath["password-reset"]["facts"]["has_code"])
        self.assertEqual([f["path"] for f in by_subpath["loan-reminders/overdue-notices"]["files"]], ["SKILL.md"])
        self.assertTrue(all(inv["valid"] for inv in by_subpath.values()))
        self.assertEqual(run["inputs"][0]["files_outside_skills"], 1)
        self.assertEqual(run["inputs"][0]["files_outside_skills_sample"], ["README.md"])
        self.assertEqual(sorted(run["inputs"][0]["skills"]), sorted(e["slug"] for e, _i, _s in skills))
        self.assertEqual(ni.discover_skills(collection),
                         [collection / "loan-reminders", collection / "loan-reminders" / "overdue-notices",
                          collection / "password-reset"])
        after = {p.relative_to(collection).as_posix(): (p.stat().st_mode, p.read_bytes())
                 for p in sorted(collection.rglob("*")) if p.is_file()}
        self.assertEqual(after, before)  # the input is only read

    def test_an_input_without_a_skill_still_gives_one_invalid_entry(self):
        empty = self.src / "notes"
        empty.mkdir()
        (empty / "README.md").write_text("Nothing to see.\n", encoding="utf-8")
        code, stdout, _ = self.run_ni(empty, expect=1)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertFalse(inventory["valid"])
        self.assertEqual(rules(structure, "HY-01", "FAIL"), ["skill_md_missing"])
        self.assertIn("No SKILL.md was found in this input", structure["findings"][0]["detail_en"])
        self.assertEqual([r["code"] for r in inventory["invalid_reasons"]], ["skill_md_missing"])
        self.assertEqual(inventory["skill_name"], "notes")
        summary = json.loads(stdout)
        self.assertEqual((summary["valid"], summary["invalid"]), (0, 1))

    def test_an_empty_folder_and_a_single_other_file(self):
        (self.src / "empty").mkdir()
        other = self.src / "notes.txt"
        other.write_text("plain\n", encoding="utf-8")
        self.run_ni(self.src / "empty", other, expect=1)
        _run, skills = self.outputs()
        self.assertEqual(len(skills), 2)
        for _entry, inventory, structure in skills:
            self.assertFalse(inventory["valid"])
            self.assertEqual(rules(structure, "HY-01"), ["skill_md_missing"])
        single = next(s for s in skills if s[1]["skill_name"] == "notes")
        self.assertIn("single file", single[2]["findings"][0]["detail_en"])

    def test_several_inputs_keep_their_order_and_unique_slugs(self):
        first = write_skill(self.src / "a" / "loan-reminders")
        second = write_skill(self.src / "b" / "loan-reminders")
        self.run_ni(first, second, expect=0)
        run, skills = self.outputs()
        self.assertEqual([e["input_index"] for e, _i, _s in skills], [1, 2])
        slugs = [e["slug"] for e, _i, _s in skills]
        self.assertEqual(len(set(slugs)), 2)
        self.assertEqual(slugs[1], slugs[0] + "-2")  # same content, same hash: the second gets a suffix
        self.assertEqual([i["index"] for i in run["inputs"]], [1, 2])


class PastedTest(NormalizeCase):
    def test_pasted_skill(self):
        pasted = self.tmp / "pasted.txt"
        pasted.write_text(skill_md("loan-reminders"), encoding="utf-8")
        self.run_ni(extra=["--pasted", str(pasted), "--name", "loan-reminders"], expect=0)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["source"], {"kind": "pasted", "value": "pasted", "commit": None,
                                               "archive_sha256": None, "subpath": "."})
        self.assertEqual([f["path"] for f in inventory["files"]], ["SKILL.md"])
        self.assertEqual(inventory["files"][0]["sha256"], al.sha256_file(pasted))

    def test_pasted_name_must_match_and_be_safe(self):
        pasted = self.tmp / "pasted.txt"
        pasted.write_text(skill_md("loan-reminders"), encoding="utf-8")
        self.run_ni(extra=["--pasted", str(pasted), "--name", "other-name"], expect=1)
        _inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "HY-01"), ["name_mismatch"])
        for bad in ("Bad Name", "../escape", "-x", "a" * 65):
            with self.subTest(name=bad):
                code, _out, err = call_main(["--out", str(self.tmp / "run-bad"), "--pasted", str(pasted), "--name", bad])
                self.assertEqual(code, 2, err)
        code, _out, _err = call_main(["--out", str(self.tmp / "run-bad"), "--pasted", str(pasted)])
        self.assertEqual(code, 2)


class CommandLineTest(NormalizeCase):
    def test_usage_and_input_errors_exit_2_without_a_run_folder(self):
        skill = write_skill(self.src / "loan-reminders")
        cases = [
            ["--out", str(self.run_dir)],  # no input
            ["--out", str(self.run_dir), str(self.src / "missing")],
            ["--out", str(self.run_dir), "--now", "yesterday", str(skill)],
            ["--out", str(self.run_dir), "--git-ref", "main", str(skill)],  # a ref needs a Git URL
            ["--out", str(skill / "run"), str(skill)],  # run folder inside the input
            ["--out", str(self.run_dir), "--work-dir", str(skill / "work"), str(skill)],
            ["--out", str(self.run_dir), "--work-dir", str(self.run_dir / "work"), str(skill)],
            ["--out", str(self.run_dir), "http://host.example/repo.git"],
        ]
        for argv in cases:
            with self.subTest(argv=argv[2:]):
                code, _out, err = call_main(argv)
                self.assertEqual(code, 2, err)
                self.assertFalse(self.run_dir.exists())
                self.assertFalse((skill / "run").exists())

    def test_run_folder_must_be_new_or_empty(self):
        skill = write_skill(self.src / "loan-reminders")
        self.run_dir.mkdir()
        (self.run_dir / "old.txt").write_text("x", encoding="utf-8")
        code, _out, err = self.run_ni(skill)
        self.assertEqual(code, 2)
        self.assertIn("not empty", err)
        (self.run_dir / "old.txt").unlink()
        self.run_ni(skill, expect=0)  # an empty folder is fine

    def test_default_work_folder_is_a_new_temporary_folder(self):
        skill = write_skill(self.src / "loan-reminders")
        code, _out, err = call_main(["--out", str(self.run_dir), "--now", NOW, str(skill)])
        self.assertEqual(code, 0, err)
        run = al.load_json(self.run_dir / "run.json")
        work = Path(run["work_dir"])
        try:
            self.assertTrue(run["work_dir_created"])
            self.assertTrue(work.name.startswith("skill-audit-"))
            self.assertEqual(work.parent, Path(tempfile.gettempdir()).resolve())
            self.assertNotIn(str(ROOT), str(work))
            self.assertTrue((work / "input-1" / "loan-reminders" / "SKILL.md").is_file())
        finally:
            make_writable(work)
            shutil.rmtree(work, ignore_errors=True)

    def test_unexpected_errors_exit_2(self):
        skill = write_skill(self.src / "loan-reminders")
        original = ni._build_results

        def broken(*_args, **_kwargs):
            raise ValueError("unexpected")
        ni._build_results = broken
        try:
            code, _out, err = self.run_ni(skill)
        finally:
            ni._build_results = original
        self.assertEqual(code, 2)
        self.assertIn("internal error", err)
        self.assertFalse(self.run_dir.exists())


# --- archives ------------------------------------------------------------------------------------

def _central_records(raw: bytes) -> tuple:
    """(end-of-central-directory fields, central directory offset, [(offset, length)]) of a zip."""
    eocd = raw.rindex(b"PK\x05\x06")
    fields = list(struct.unpack("<4s4H2LH", raw[eocd:eocd + 22]))
    offset, size = fields[6], fields[5]
    records, pos = [], offset
    while pos < offset + size:
        n, m, k = struct.unpack("<3H", raw[pos + 28:pos + 34])
        records.append((pos, 46 + n + m + k))
        pos += 46 + n + m + k
    return fields, eocd, records


def zip_with_alias(raw: bytes, alias: str) -> bytes:
    """Add a second central directory entry, named `alias`, for the first member's data."""
    fields, eocd, records = _central_records(raw)
    pos, length = records[0]
    record = raw[pos:pos + length]
    n = struct.unpack("<H", record[28:30])[0]
    name = alias.encode("utf-8")
    copy = record[:28] + struct.pack("<H", len(name)) + record[30:46] + name + record[46 + n:]
    cd_end = fields[6] + fields[5]
    fields[3] += 1
    fields[4] += 1
    fields[5] += len(copy)
    return raw[:cd_end] + copy + struct.pack("<4s4H2LH", *fields) + raw[eocd + 22:]


def zip_flag_member(raw: bytes, index: int, bit: int) -> bytes:
    """Set a general-purpose flag bit on one central directory entry."""
    _fields, _eocd, records = _central_records(raw)
    pos = records[index][0]
    flags = struct.unpack("<H", raw[pos + 8:pos + 10])[0] | bit
    return raw[:pos + 8] + struct.pack("<H", flags) + raw[pos + 10:]


def pseudo_random(n: int) -> bytes:
    """Incompressible but reproducible bytes."""
    import hashlib
    out, counter = bytearray(), 0
    while len(out) < n:
        out += hashlib.sha256(counter.to_bytes(8, "big")).digest()
        counter += 1
    return bytes(out[:n])


SK = skill_md("loan-reminders").encode("utf-8")


class ArchiveCase(NormalizeCase):
    def snapshot_root(self) -> Path:
        run = al.load_json(self.run_dir / "run.json")
        return Path(run["inputs"][0]["snapshot_dir"])

    def assert_nothing_escaped(self) -> None:
        """Only the snapshot folder of each input exists in the work folder, and nothing new elsewhere."""
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["input-1"])
        escaped = [p for p in self.tmp.rglob("*") if "evil" in p.name and p.parent != self.src]
        self.assertEqual(escaped, [])


class ZipTest(ArchiveCase):
    def test_valid_archive_and_its_source_record(self):
        archive = self.write_archive("loan-reminders.zip", zip_bytes([
            ("loan-reminders/SKILL.md", SK), (zinfo("loan-reminders/run.sh", stat.S_IFREG | 0o755), b"echo hi\n")]))
        self.run_ni(archive, expect=0)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["source"], {"kind": "archive", "value": "loan-reminders.zip", "commit": None,
                                               "archive_sha256": al.sha256_file(archive),
                                               "subpath": "loan-reminders"})
        self.assertTrue(inventory["facts"]["has_archive_input"])
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual((files["run.sh"]["kind"], files["run.sh"]["language"], files["run.sh"]["executable"]),
                         ("code", "shell", True))
        self.assertEqual(structure["findings"], [])

    def test_formats_are_recognised_by_their_bytes(self):
        payload = zip_bytes([("SKILL.md", skill_md("disguised").encode())])
        self.run_ni(self.write_archive("disguised.dat", payload), expect=0)
        inventory, _ = self.only_skill()
        self.assertEqual((inventory["source"]["kind"], inventory["skill_name"]), ("archive", "disguised"))
        shutil.rmtree(self.run_dir), shutil.rmtree(self.work)
        self.run_ni(self.write_archive("root.skill", zip_bytes([("SKILL.md", skill_md("root").encode())])), expect=0)
        inventory, _ = self.only_skill()
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["source"]["subpath"], ".")

    def test_unsafe_member_names_are_skipped_and_nothing_escapes(self):
        nul = zinfo("loan-reminders/a.txt")
        nul.filename = "loan-reminders/nul" + chr(0) + "evil.txt"
        members = [("loan-reminders/SKILL.md", SK), ("../evil-parent.txt", b"x"), ("/evil-absolute.txt", b"x"),
                   ("loan-reminders/../../evil-deep.txt", b"x"), ("loan-reminders\\..\\evil-backslash.txt", b"x"),
                   ("C:/evil-drive.txt", b"x"), ("C:evil-drive-relative.txt", b"x"), (nul, b"x"),
                   ("loan-reminders/./evil-dot.txt", b"x"), ("loan-reminders//evil-empty.txt", b"x"),
                   (".", b"root as a file")]
        self.run_ni(self.write_archive("slip.zip", zip_bytes(members)), expect=1)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertFalse(inventory["valid"])
        unsafe = [f for f in structure["findings"] if f["data"]["rule"] == "unsafe_path"]
        self.assertEqual(len(unsafe), len(members) - 1)
        self.assertTrue(all(f["status"] == "FAIL" and f["context"] == "archive" for f in unsafe))
        evidence = {f["evidence"] for f in unsafe}
        self.assertIn("loan-reminders/nul[U+0000]evil.txt", evidence)
        self.assertIn("../evil-parent.txt", evidence)
        self.assertEqual([f["path"] for f in inventory["files"]], ["SKILL.md"])
        self.assertEqual(files_under(self.snapshot_root()), ["loan-reminders", "loan-reminders/SKILL.md"])
        self.assert_nothing_escaped()

    def test_case_and_unicode_duplicates_are_refused(self):
        composed, decomposed = "caf\u00e9.md", unicodedata.normalize("NFD", "caf\u00e9.md")
        self.run_ni(self.write_archive("dups.zip", zip_bytes([
            ("loan-reminders/SKILL.md", SK), ("loan-reminders/Notes.md", b"1"), ("loan-reminders/notes.md", b"2"),
            ("loan-reminders/" + composed, b"3"), ("loan-reminders/" + decomposed, b"4"),
            ("loan-reminders/SKILL.md", b"second copy")])), expect=1)
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["duplicate_name"] * 3)
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(sorted(files), ["Notes.md", "SKILL.md", composed])
        self.assertEqual(files["SKILL.md"]["sha256"], al.sha256_bytes(SK))  # the first copy is kept

    def test_link_members_are_recorded_and_never_created(self):
        self.run_ni(self.write_archive("links.zip", zip_bytes([
            ("loan-reminders/SKILL.md", SK),
            (zinfo("loan-reminders/passwd", stat.S_IFLNK | 0o777), b"../../../etc/passwd"),
            (zinfo("loan-reminders/inside", stat.S_IFLNK | 0o777), b"SKILL.md"),
            # 'made by' MS-DOS, but the Unix bits say link: some extractors still create it
            (zinfo("loan-reminders/dos-link", stat.S_IFLNK | 0o777, system=0), b"/etc"),
            (zinfo("loan-reminders/plain-dos.txt", 0, system=0), b"dos file")])), expect=1)
        inventory, structure = self.only_skill()
        files = {f["path"]: f for f in inventory["files"]}
        for path, target in (("passwd", "../../../etc/passwd"), ("inside", "SKILL.md"), ("dos-link", "/etc")):
            self.assertEqual((files[path]["kind"], files[path]["symlink_target"]), ("symlink", target))
        self.assertEqual(files["plain-dos.txt"]["kind"], "text")
        links = [f for f in structure["findings"] if f["data"]["rule"] == "link_member"]
        self.assertEqual(sorted(f["file"] for f in links), ["dos-link", "inside", "passwd"])
        self.assertTrue(all(f["status"] == "FAIL" and f["data"]["link_type"] == "symbolic" for f in links))
        snapshot = self.snapshot_root()
        self.assertEqual(files_under(snapshot), ["loan-reminders", "loan-reminders/SKILL.md",
                                                 "loan-reminders/plain-dos.txt"])
        self.assertFalse(any(p.is_symlink() for p in snapshot.rglob("*")))

    def test_special_and_encrypted_members(self):
        raw = zip_bytes([("loan-reminders/SKILL.md", SK), ("loan-reminders/secret.txt", b"hidden"),
                         (zinfo("loan-reminders/pipe", stat.S_IFIFO | 0o644), b""),
                         (zinfo("loan-reminders/disk", stat.S_IFBLK | 0o644), b"")])
        self.run_ni(self.write_archive("special.zip", zip_flag_member(raw, 1, 0x1)), expect=1)
        _inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["encrypted_member", "special_file", "special_file"])
        types = sorted(f["data"].get("type") for f in structure["findings"] if f["data"]["rule"] == "special_file")
        self.assertEqual(types, ["block_device", "fifo"])

    def test_names_that_disagree_inside_the_archive(self):
        unicode_field = zinfo("loan-reminders/notes.md")
        alias = b"loan-reminders/other.md"
        unicode_field.extra = struct.pack("<HHB", 0x7075, 5 + len(alias), 1) + struct.pack("<L", 0) + alias
        raw = zip_bytes([("loan-reminders/SKILL.md", SK), (unicode_field, b"text")])
        self.run_ni(self.write_archive("names.zip", zip_with_alias(raw, "loan-reminders/ALIAS.md")), expect=1)
        _inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["conflicting_member_name", "overlapping_members"])

    def test_compression_bomb_per_member(self):
        self.run_ni(self.write_archive("bomb.zip", zip_bytes([
            ("loan-reminders/SKILL.md", SK), ("loan-reminders/noise.bin", pseudo_random(300_000)),
            ("loan-reminders/zeros.txt", b"\0" * (3 << 20))])), expect=1)
        run, skills = self.outputs()
        structure = skills[0][2]
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["compression_ratio"])
        self.assertFalse(run["inputs"][0]["complete"])
        self.assertNotIn("zeros.txt", [f["path"] for f in skills[0][1]["files"]])
        self.assertFalse((self.snapshot_root() / "loan-reminders" / "zeros.txt").exists())

    def test_compression_bomb_over_the_whole_archive(self):
        members = [("loan-reminders/SKILL.md", SK)] + [(f"loan-reminders/part-{i}.txt", b"a" * 200_000)
                                                         for i in range(12)]
        self.run_ni(self.write_archive("wide.zip", zip_bytes(members)), expect=1)
        run, skills = self.outputs()
        self.assertEqual(rules(skills[0][2], "FS-05", "FAIL"), ["archive_ratio"])
        self.assertFalse(run["inputs"][0]["complete"])
        written = sum(p.stat().st_size for p in self.snapshot_root().rglob("*") if p.is_file())
        self.assertLess(written, 2 << 20)

    def test_member_count_limit(self):
        policy = self.write_policy(max_archive_members=3)
        members = [("loan-reminders/SKILL.md", SK)] + [(f"loan-reminders/n{i}.txt", b"n") for i in range(3)]
        self.run_ni(self.write_archive("many.zip", zip_bytes(members)), extra=["--policy", str(policy)], expect=1)
        run, skills = self.outputs()
        structure = skills[0][2]
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["too_many_members"])
        self.assertEqual(rules(structure, "HY-01", "FAIL"), ["skill_md_missing"])  # nothing was extracted
        self.assertFalse(run["inputs"][0]["complete"])
        self.assertEqual(files_under(self.snapshot_root()), [])

    def test_archive_larger_than_the_total_limit_is_not_opened(self):
        policy = self.write_policy(max_total_bytes=1000)
        archive = self.write_archive("big.zip", zip_bytes([("loan-reminders/SKILL.md", SK),
                                                           ("loan-reminders/noise.bin", pseudo_random(5000))]))
        self.run_ni(archive, extra=["--policy", str(policy)], expect=1)
        _run, skills = self.outputs()
        self.assertIn("archive_too_large", rules(skills[0][2], "FS-05", "FAIL"))

    def test_nested_archive_is_recorded_not_extracted(self):
        inner = zip_bytes([("inner-skill/SKILL.md", skill_md("inner-skill").encode())])
        self.run_ni(self.write_archive("outer.zip", zip_bytes([("loan-reminders/SKILL.md", SK),
                                                               ("loan-reminders/assets/bundle.zip", inner)])), expect=0)
        inventory, structure = self.only_skill()
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(sorted(files), ["SKILL.md", "assets/bundle.zip"])
        self.assertEqual((files["assets/bundle.zip"]["kind"], files["assets/bundle.zip"]["language"]), ("archive", "zip"))
        self.assertEqual(files["assets/bundle.zip"]["sha256"], al.sha256_bytes(inner))
        self.assertEqual(structure["findings"], [])
        self.assertNotIn("inner-skill", files_under(self.snapshot_root()))
        # the nesting limit itself is enforced
        shutil.rmtree(self.run_dir), shutil.rmtree(self.work)
        self.run_ni(self.src / "outer.zip", extra=["--policy", str(self.write_policy(max_archive_depth=1))], expect=1)
        _inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["archive_depth"])

    def test_corrupt_unsupported_and_mismatched_archives(self):
        good = zip_bytes([("loan-reminders/SKILL.md", SK)])
        self.run_ni(self.write_archive("broken.zip", good[:40]), expect=1)
        _run, skills = self.outputs()
        self.assertIn("archive_unreadable", rules(skills[0][2], "FS-05", "FAIL"))
        shutil.rmtree(self.run_dir), shutil.rmtree(self.work)
        self.run_ni(self.write_archive("bundle.7z", b"7z\xbc\xaf\x27\x1c" + b"\0" * 64), expect=1)
        _run, skills = self.outputs()
        self.assertEqual(rules(skills[0][2], "FS-05", "FAIL"), ["unsupported_archive"])
        shutil.rmtree(self.run_dir), shutil.rmtree(self.work)
        gz = tar_bytes([tinfo("loan-reminders/SKILL.md", SK)], mode="w:gz")
        self.run_ni(self.write_archive("named.zip", gz), expect=1)
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["archive_type_mismatch"])
        self.assertEqual([f["path"] for f in inventory["files"]], ["SKILL.md"])  # still inspected


class TarTest(ArchiveCase):
    def test_tar_formats(self):
        for mode, name in (("w", "s.tar"), ("w:gz", "s.tar.gz"), ("w:gz", "s.tgz"), ("w:bz2", "s.tar.bz2"),
                           ("w:xz", "s.tar.xz")):
            with self.subTest(name=name):
                archive = self.write_archive(name, tar_bytes([tinfo("loan-reminders/SKILL.md", SK)], mode=mode))
                self.run_ni(archive, expect=0)
                inventory, _ = self.only_skill()
                self.assertTrue(inventory["valid"])
                self.assertEqual(inventory["source"]["subpath"], "loan-reminders")
                shutil.rmtree(self.run_dir), shutil.rmtree(self.work)

    def test_devices_fifos_links_and_unsafe_names(self):
        members = [tinfo("loan-reminders/SKILL.md", SK), tinfo("loan-reminders/tty", kind=tarfile.CHRTYPE),
                   tinfo("loan-reminders/disk", kind=tarfile.BLKTYPE), tinfo("loan-reminders/pipe", kind=tarfile.FIFOTYPE),
                   tinfo("loan-reminders/hard", kind=tarfile.LNKTYPE, linkname="loan-reminders/SKILL.md"),
                   tinfo("loan-reminders/soft", kind=tarfile.SYMTYPE, linkname="/etc/passwd"),
                   tinfo("/evil-absolute.txt", b"x"), tinfo("../evil-parent.txt", b"x"),
                   tinfo("loan-reminders/setuid.sh", b"echo\n", mode=0o4755)]
        self.run_ni(self.write_archive("special.tar", tar_bytes(members)), expect=1)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"),
                         ["link_member", "link_member", "special_file", "special_file", "special_file",
                          "unsafe_path", "unsafe_path"])
        types = sorted(f["data"]["type"] for f in structure["findings"] if f["data"]["rule"] == "special_file")
        self.assertEqual(types, ["block_device", "char_device", "fifo"])
        link_types = {f["file"]: f["data"]["link_type"] for f in structure["findings"] if f["data"]["rule"] == "link_member"}
        self.assertEqual(link_types, {"hard": "hard", "soft": "symbolic"})
        files = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(files["hard"]["symlink_target"], "loan-reminders/SKILL.md")
        self.assertTrue(files["setuid.sh"]["executable"])
        snapshot = self.snapshot_root()
        self.assertEqual(files_under(snapshot), ["loan-reminders", "loan-reminders/SKILL.md",
                                                 "loan-reminders/setuid.sh"])
        mode = (snapshot / "loan-reminders" / "setuid.sh").stat().st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o444)  # no set-id or execute bits in the snapshot
        self.assert_nothing_escaped()

    def test_tar_bomb_and_header_sizes(self):
        self.run_ni(self.write_archive("bomb.tgz", tar_bytes([tinfo("loan-reminders/SKILL.md", SK),
                                                             tinfo("loan-reminders/zeros", b"\0" * (3 << 20))],
                                                            mode="w:gz")), expect=1)
        run, skills = self.outputs()
        self.assertEqual(rules(skills[0][2], "FS-05", "FAIL"), ["archive_ratio"])
        self.assertFalse(run["inputs"][0]["complete"])
        shutil.rmtree(self.run_dir), shutil.rmtree(self.work)
        policy = self.write_policy(max_file_bytes=1000)
        self.run_ni(self.write_archive("large.tar", tar_bytes([tinfo("loan-reminders/SKILL.md", SK),
                                                              tinfo("loan-reminders/big.txt", b"b" * 5000)])),
                    extra=["--policy", str(policy)], expect=1)
        inventory, structure = self.only_skill()
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["file_too_large"])
        self.assertNotIn("big.txt", [f["path"] for f in inventory["files"]])

    def test_tar_member_count(self):
        policy = self.write_policy(max_archive_members=2)
        members = [tinfo("loan-reminders/SKILL.md", SK)] + [tinfo(f"loan-reminders/n{i}.txt", b"n") for i in range(3)]
        self.run_ni(self.write_archive("many.tar", tar_bytes(members)), extra=["--policy", str(policy)], expect=1)
        run, skills = self.outputs()
        self.assertIn("too_many_members", rules(skills[0][2], "FS-05", "FAIL"))
        self.assertFalse(run["inputs"][0]["complete"])


# --- Git -----------------------------------------------------------------------------------------

COMMIT = "4f2c9e1a7b3d5c6e8f9a0b1c2d3e4f5a6b7c8d9e"
TOKEN = "tok" + "en-" + "abc123"  # assembled at run time; must never reach any output
HARDENING = ["-c", "core.hooksPath={hooks}", "-c", "core.symlinks=false", "-c", "core.fsmonitor=false",
             "-c", "core.protectNTFS=true", "-c", "core.protectHFS=true", "-c", "protocol.allow=never",
             "-c", "protocol.https.allow=always", "-c", "protocol.ssh.allow=always", "-c", "protocol.file.allow=never",
             "-c", "protocol.ext.allow=never", "-c", "submodule.recurse=false", "-c", "filter.lfs.smudge=",
             "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false", "-c", "credential.helper=",
             "-c", "transfer.fsckObjects=true"]


def hardening(hooks: str) -> list:
    return [x.replace("{hooks}", hooks) for x in HARDENING]


class FakeGit:
    """Stands in for git: records each call, checks the sandbox, and writes a checkout on 'clone'."""

    def __init__(self, test, files: dict, entries: list, commit: str = COMMIT, fail: str = None, stderr=b"",
                 timeout: bool = False):
        self.test, self.files, self.entries, self.commit = test, files, entries, commit
        self.fail, self.stderr, self.timeout = fail, stderr, timeout
        self.calls = []

    @staticmethod
    def subcommand(command) -> str:
        args, i = command[1:], 0
        while i < len(args) and args[i] in ("-c", "-C"):
            i += 2
        return args[i]

    def __call__(self, command, env, timeout):
        sub = self.subcommand(command)
        self.calls.append((list(command), dict(env), timeout))
        home, config = Path(env["HOME"]), Path(env["GIT_CONFIG_GLOBAL"])
        hooks = Path(command[command.index("-c") + 1].split("=", 1)[1])
        self.test.assertEqual(list(home.iterdir()), [])
        self.test.assertEqual(config.read_bytes(), b"")
        self.test.assertEqual(list(hooks.iterdir()), [])
        if sub == self.fail:
            if self.timeout:
                raise subprocess.TimeoutExpired(command, timeout)
            return 128, b"", self.stderr
        if sub == "clone":
            template = Path(next(a for a in command if a.startswith("--template=")).split("=", 1)[1])
            self.test.assertEqual(list(template.iterdir()), [])
            dest = Path(command[-1])
            dest.mkdir()
            (dest.parent / "evil-neighbour.txt").write_text("must not be read", encoding="utf-8")
            for path, data in self.files.items():
                target = dest.joinpath(*path.split("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            return 0, b"Cloning...\n", b""
        if sub == "rev-parse":
            return 0, (self.commit + "\n").encode(), b""
        if sub == "ls-files":
            out = b"".join(f"{mode} {oid} 0\t{path}".encode("utf-8") + b"\0" for mode, oid, path in self.entries)
            return 0, out, b""
        raise AssertionError(f"unexpected git command {command}")


class GitTest(NormalizeCase):
    def test_url_validation(self):
        accepted = {
            "https://git.example.org/shop/loan-reminders.git": "https://git.example.org/shop/loan-reminders.git",
            f"https://user:{TOKEN}@git.example.org/shop/loan-reminders": "https://git.example.org/shop/loan-reminders",
            f"https://{TOKEN}@Git.Example.org:8443/a/b.git": "https://git.example.org:8443/a/b.git",
            "ssh://git@git.example.org:2222/shop/loan-reminders.git": "ssh://git@git.example.org:2222/shop/loan-reminders.git",
            "git@git.example.org:shop/loan-reminders.git": "git@git.example.org:shop/loan-reminders.git",
        }
        for url, recorded in accepted.items():
            with self.subTest(url=url):
                parsed = ni.validate_git_url(url)
                self.assertEqual((parsed.clone_url, parsed.recorded), (url, recorded))
                self.assertEqual(parsed.repo_name, "b" if url.endswith("/b.git") else "loan-reminders")
        rejected = ["http://git.example.org/a/b.git", "git://git.example.org/a/b.git", "file:///tmp/repo",
                    "ext::sh -c touch% /tmp/x", "ext::helper", "ftp://git.example.org/a/b",
                    "https://-oProxyCommand=x/a/b", "ssh://-oProxyCommand=x/a/b", "ssh://-u@host/a/b",
                    "-uhost:a/b", "https://git.example.org/a/../b", "https://git.example.org/a/b?x=1",
                    "https://git.example.org/a/b#frag", "https://git.example.org/", "https://git.example.org",
                    "https://git.example.org/a b", "https://git.example.org/a/%2e%2e/b", "https://[::1]/a/b",
                    "https://git.example.org/a/b\n", "", "fd::17", "x-git://host/a", "git@host:../etc",
                    "git@host:/abs/path", "user@-host:a/b"]
        for url in rejected:
            with self.subTest(url=url):
                with self.assertRaises(ni.InputError):
                    ni.validate_git_url(url)

    def test_ref_validation(self):
        for ref in ("main", "v1.2.3", "release/2026", "feature_x-1"):
            self.assertEqual(ni.validate_git_ref(ref), ref)
        for ref in ("--upload-pack=x", "-b", "a..b", "x.lock", "a@{1}", "a//b", "a/", "", "a b", "~1"):
            with self.subTest(ref=ref):
                with self.assertRaises(ni.InputError):
                    ni.validate_git_ref(ref)

    def test_clone_command_is_exact_and_hardened(self):
        command = ni.build_git_clone_command("/usr/bin/git", "https://git.example.org/a/b.git", "/w/checkout",
                                             "v1.2.0", "/w/hooks", "/w/template")
        self.assertEqual(command, ["/usr/bin/git", *hardening("/w/hooks"), "clone", "--depth", "1",
                                   "--no-recurse-submodules", "--single-branch", "--template=/w/template",
                                   "--branch", "v1.2.0", "--", "https://git.example.org/a/b.git", "/w/checkout"])
        self.assertNotIn("--branch", ni.build_git_clone_command("git", "u", "d", None, "h", "t"))
        self.assertEqual(ni.build_git_command("git", "/h", ["-C", "/c", "ls-files", "-s", "-z"]),
                         ["git", *hardening("/h"), "-C", "/c", "ls-files", "-s", "-z"])

    def test_environment_is_isolated(self):
        base = {"PATH": "/usr/bin", "HOME": "/home/me", "XDG_CONFIG_HOME": "/home/me/.config",
                "GIT_DIR": "/elsewhere", "GIT_CONFIG_PARAMETERS": "'core.hooksPath'='/tmp/h'",
                "GIT_CONFIG_COUNT": "1", "GIT_SSH_COMMAND": "ssh -oProxyCommand=x", "GIT_EXEC_PATH": "/x",
                "GIT_TEMPLATE_DIR": "/t", "GIT_ASKPASS": "/bin/echo", "LD_PRELOAD": "/x.so",
                "DYLD_INSERT_LIBRARIES": "/x.dylib", "PYTHONPATH": "/p", "HTTPS_PROXY": "http://proxy.example:3128",
                "SSH_AUTH_SOCK": "/tmp/agent.sock", "TMPDIR": "/tmp"}
        env = ni.build_git_env("/w/home", "/w/gitconfig", base_env=base)
        self.assertEqual(env, {
            "PATH": "/usr/bin", "TMPDIR": "/tmp", "SSH_AUTH_SOCK": "/tmp/agent.sock",
            "HTTPS_PROXY": "http://proxy.example:3128", "HOME": "/w/home",
            "XDG_CONFIG_HOME": os.path.join("/w/home", ".config"), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/w/gitconfig", "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
            "GIT_SSH_COMMAND": "ssh -o BatchMode=yes", "LC_ALL": "C"})

    def test_default_runner_uses_list_arguments_and_a_timeout(self):
        seen = {}

        def fake_run(command, **kwargs):
            seen.update(kwargs, command=command)
            return subprocess.CompletedProcess(command, 0, b"out", b"err")
        original = ni.subprocess.run
        ni.subprocess.run = fake_run
        try:
            self.assertEqual(ni.run_git(["git", "status"], {"PATH": "/usr/bin"}, 7), (0, b"out", b"err"))
        finally:
            ni.subprocess.run = original
        self.assertEqual(seen["command"], ["git", "status"])
        self.assertEqual((seen["timeout"], seen["stdin"], seen["env"]), (7, subprocess.DEVNULL, {"PATH": "/usr/bin"}))
        self.assertNotIn("shell", seen)

    def snapshot(self, fake, url, extra=(), tag: str = ""):
        out, work = self.tmp / f"run{tag}", self.tmp / f"work{tag}"
        return self.run_ni(url, extra=extra, git_runner=fake, git_path="/opt/fake/git", out=out, work=work)

    def test_clone_snapshot_with_links_and_submodules(self):
        self.work = self.tmp / "work"
        files = {"SKILL.md": SK, "scripts/run.py": b"print('hi')\n", "docs/guide": b"../SKILL.md"}
        entries = [("100644", "1" * 40, "SKILL.md"), ("100755", "2" * 40, "scripts/run.py"),
                   ("120000", "3" * 40, "docs/guide"), ("160000", "4" * 40, "vendor/lib"),
                   ("120000", "5" * 40, "../evil-neighbour.txt"), ("100644", "6" * 40, "/etc/evil-abs")]
        fake = FakeGit(self, files, entries)
        url = f"https://user:{TOKEN}@git.example.org/shop/loan-reminders.git"
        opened = []
        original = ni._open_regular

        def spy(path):
            opened.append(Path(path))
            return original(path)
        ni._open_regular = spy
        try:
            self.snapshot(fake, url, extra=["--git-ref", "v1.2.0"])
        finally:
            ni._open_regular = original
        self.assert_schemas()
        run, skills = self.outputs()
        inventory, structure = skills[0][1], skills[0][2]
        self.assertEqual(inventory["source"], {"kind": "git", "value": "https://git.example.org/shop/loan-reminders.git",
                                               "commit": COMMIT, "archive_sha256": None, "subpath": "."})
        self.assertTrue(inventory["facts"]["has_git_input"])
        files_by_path = {f["path"]: f for f in inventory["files"]}
        self.assertEqual(sorted(files_by_path), ["SKILL.md", "docs/guide", "scripts/run.py", "vendor/lib"])
        self.assertTrue(files_by_path["scripts/run.py"]["executable"])
        self.assertEqual((files_by_path["docs/guide"]["kind"], files_by_path["docs/guide"]["symlink_target"]),
                         ("symlink", "../SKILL.md"))
        self.assertEqual(files_by_path["vendor/lib"]["kind"], "other")
        self.assertEqual(files_by_path["vendor/lib"]["sha256"], al.sha256_bytes(("gitlink:" + "4" * 40).encode()))
        self.assertEqual(rules(structure, "FS-05", "FAIL"), ["unsafe_path", "unsafe_path"])
        self.assertTrue(inventory["valid"] is False)
        self.assertEqual(run["inputs"][0]["commit"], COMMIT)
        self.assertEqual(run["git_ref"], "v1.2.0")
        # three git calls, each hardened; only the clone talks to the remote
        self.assertEqual([FakeGit.subcommand(c) for c, _e, _t in fake.calls], ["clone", "rev-parse", "ls-files"])
        clone, env, timeout = fake.calls[0]
        hooks = clone[2].split("=", 1)[1]
        self.assertEqual(clone[:1 + len(HARDENING)], ["/opt/fake/git", *hardening(hooks)])
        self.assertEqual(clone[clone.index("--") + 1], url)
        self.assertEqual(clone[clone.index("--branch") + 1], "v1.2.0")
        self.assertEqual(timeout, ni.GIT_TIMEOUT_SECONDS)
        for command, call_env, call_timeout in fake.calls:
            self.assertEqual(command[1:1 + len(HARDENING)], hardening(hooks))
            self.assertEqual(call_env, env)
            self.assertLessEqual(call_timeout, ni.GIT_TIMEOUT_SECONDS)
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertNotEqual(env["HOME"], os.environ.get("HOME"))
        checkout = Path(clone[-1])
        self.assertTrue(opened and all(checkout in p.parents or self.work in p.parents for p in opened), opened)
        self.assertNotIn("evil-neighbour.txt", [p.name for p in opened])  # unsafe names are never opened
        self.assertFalse(checkout.exists())  # the clone is deleted once copied
        for path in self.run_dir.rglob("*"):
            if path.is_file():
                self.assertNotIn(TOKEN, path.read_text(encoding="utf-8"), path)

    def test_clone_failure_timeout_and_missing_git_exit_2_without_leaking_credentials(self):
        url = f"https://{TOKEN}@git.example.org/shop/loan-reminders.git"
        fake = FakeGit(self, {}, [], fail="clone",
                       stderr=f"fatal: could not read from {url}\nremote: denied for //{TOKEN}@host\n".encode())
        code, _out, err = self.snapshot(fake, url)
        self.assertEqual(code, 2)
        self.assertIn("git clone failed for https://git.example.org/shop/loan-reminders.git", err)
        self.assertNotIn(TOKEN, err)
        self.assertFalse(self.run_dir.exists())
        for n, (fail, timeout) in enumerate((("clone", True), ("rev-parse", False), ("ls-files", False))):
            with self.subTest(fail=fail, timeout=timeout):
                fake = FakeGit(self, {"SKILL.md": SK}, [("100644", "1" * 40, "SKILL.md")], fail=fail,
                               timeout=timeout)
                code, _out, err = self.snapshot(fake, "https://git.example.org/shop/loan-reminders.git", tag=str(n))
                self.assertEqual(code, 2, err)
                self.assertIn("timed out" if timeout else f"git {fail} failed", err)
                self.assertFalse((self.tmp / f"run{n}").exists())
        fake = FakeGit(self, {"SKILL.md": SK}, [("100644", "1" * 40, "SKILL.md")], commit="not-a-sha")
        self.assertEqual(self.snapshot(fake, "https://git.example.org/a/b.git", tag="-sha")[0], 2)
        original = ni.shutil.which
        ni.shutil.which = lambda _name: None
        try:
            code, _out, err = self.run_ni("https://git.example.org/a/b.git", git_runner=fake,
                                          out=self.tmp / "run-nogit", work=self.tmp / "work-nogit")
        finally:
            ni.shutil.which = original
        self.assertEqual(code, 2)
        self.assertIn("git is not installed", err)

    def test_rejected_urls_never_start_git(self):
        def runner(*_args):
            raise AssertionError("git must not run for a rejected URL")
        for url in ("http://git.example.org/a/b.git", "file:///tmp/repo", "git://git.example.org/a/b"):
            with self.subTest(url=url):
                code, _out, err = self.run_ni(url, git_runner=runner, git_path="/opt/fake/git")
                self.assertEqual(code, 2)
                self.assertIn("unsupported Git URL", err)


# --- facts, determinism, self-audit --------------------------------------------------------------

class FactsTest(NormalizeCase):
    def facts(self, files: dict, extra: str = "") -> dict:
        folder = self.src / "loan-reminders"
        if folder.exists():
            shutil.rmtree(folder)
        write_skill(folder, extra=extra)
        for path, text in files.items():
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        inventory, _ = ni.analyse_skill(folder)
        self.assertEqual(al.validate(inventory, INVENTORY_SCHEMA), [])
        return inventory["facts"]

    def test_a_plain_skill_has_no_facts(self):
        facts = self.facts({"references/guide.md": "Write short, kind reminders.\n"})
        self.assertEqual({k: facts[k] for k in ("has_code", "has_dependencies", "has_network_refs", "has_allowed_tools")},
                         {"has_code": False, "has_dependencies": False, "has_network_refs": False,
                          "has_allowed_tools": False})

    def test_dependencies(self):
        self.assertTrue(self.facts({"requirements.txt": "requests==2.32.3\n"})["has_dependencies"])
        self.assertTrue(self.facts({"package.json": "{}\n"})["has_dependencies"])
        self.assertTrue(self.facts({"SKILL-notes.md": "Run `pip install loan-helper` first.\n"})["has_dependencies"])
        self.assertTrue(self.facts({"setup.sh": "npx some-tool --fix\n"})["has_dependencies"])
        self.assertTrue(self.facts({"tool.py": "# /// script\n# dependencies = []\n# ///\n"})["has_dependencies"])
        hidden = "pi" + chr(0x200B) + "p install loan-helper\n"  # a zero-width space splitting the command
        self.assertTrue(self.facts({"notes.md": hidden})["has_dependencies"])

    def test_network_references(self):
        self.assertTrue(self.facts({"notes.md": "See https://library.example/loans for details.\n"})["has_network_refs"])
        self.assertTrue(self.facts({"fetch.sh": "curl -s \"$URL\"\n"})["has_network_refs"])
        self.assertTrue(self.facts({"fetch.py": "import urllib.request\n"})["has_network_refs"])

    def test_allowed_tools_even_when_the_frontmatter_is_unusable(self):
        self.assertTrue(self.facts({}, extra="allowed-tools: Read Grep\n")["has_allowed_tools"])
        self.assertFalse(self.facts({}, extra="allowed-tools: []\n")["has_allowed_tools"])
        self.assertTrue(self.facts({}, extra="allowed-tools: Read\nallowed-tools: Bash\n")["has_allowed_tools"])

    def test_code_by_extension_shebang_or_execute_bit(self):
        self.assertTrue(self.facts({"tool.js": "console.log(1)\n"})["has_code"])
        self.assertTrue(self.facts({"tool": "#!/bin/sh\necho hi\n"})["has_code"])
        folder = self.src / "loan-reminders"
        (folder / "runner").write_text("echo hi\n", encoding="utf-8")
        (folder / "runner").chmod(0o755)
        inventory, _ = ni.analyse_skill(folder)
        runner = next(f for f in inventory["files"] if f["path"] == "runner")
        self.assertEqual((runner["kind"], runner["language"], runner["executable"]), ("code", "shell", True))


class DeterminismTest(NormalizeCase):
    def build_inputs(self) -> list:
        collection = self.src / "collection"
        skill = write_skill(collection / "loan-reminders", extra="allowed-tools: [Read]\n")
        (skill / "scripts").mkdir()
        (skill / "scripts" / "run.py").write_text("print('loans')\n", encoding="utf-8")
        (skill / "z-last.md").write_text("z\n", encoding="utf-8")
        (skill / "a-first.md").write_text("a\n", encoding="utf-8")
        os.symlink("SKILL.md", skill / "alias.md")
        write_skill(collection / "password-reset")
        (collection / "stray.txt").write_text("not in a skill\n", encoding="utf-8")
        archive = self.write_archive("packed.zip", zip_bytes([("packed/SKILL.md", skill_md("packed").encode()),
                                                             ("packed/b.txt", b"b"), ("packed/a.txt", b"a")]))
        return [collection, archive]

    def output_bytes(self, run_dir: Path) -> dict:
        return {p.relative_to(run_dir).as_posix(): p.read_bytes() for p in sorted(run_dir.rglob("*")) if p.is_file()}

    def test_same_input_and_arguments_give_byte_identical_output(self):
        inputs = self.build_inputs()
        self.run_ni(*inputs, expect=0)
        first = self.output_bytes(self.run_dir)
        self.assertEqual(len([k for k in first if k.endswith("inventory.json")]), 3)
        make_writable(self.work)
        shutil.rmtree(self.work)
        shutil.rmtree(self.run_dir)
        self.run_ni(*inputs, expect=0)
        self.assertEqual(self.output_bytes(self.run_dir), first)

    def test_other_folders_change_only_the_folder_paths(self):
        inputs = self.build_inputs()
        self.run_ni(*inputs, expect=0)
        self.run_ni(*inputs, out=self.tmp / "run-b", work=self.tmp / "work-b", expect=0)
        (_run_a, a), (_run_b, b) = self.outputs(), self.outputs(self.tmp / "run-b")
        self.assertEqual(len(a), 3)
        for (entry_a, inv_a, st_a), (entry_b, inv_b, st_b) in zip(a, b):
            self.assertEqual(entry_a["slug"], entry_b["slug"])
            self.assertEqual(st_a, st_b)
            self.assertEqual(dict(inv_a, skill_dir=""), dict(inv_b, skill_dir=""))

    def test_member_order_does_not_change_the_hash(self):
        members = [("packed/SKILL.md", skill_md("packed").encode()), ("packed/a.txt", b"a"), ("packed/b.txt", b"b")]
        self.run_ni(self.write_archive("one.zip", zip_bytes(members)), expect=0)
        self.run_ni(self.write_archive("two.zip", zip_bytes(list(reversed(members)))),
                    out=self.tmp / "run-b", work=self.tmp / "work-b", expect=0)
        self.assertEqual(self.only_skill()[0]["aggregate_sha256"], self.only_skill(self.tmp / "run-b")[0]["aggregate_sha256"])

    def test_run_json_records_the_run(self):
        inputs = self.build_inputs()
        _code, stdout, _err = self.run_ni(*inputs, expect=0)
        run, skills = self.outputs()
        self.assertEqual(run["schema"], "run/1")
        self.assertEqual(run["auditor_version"], al.VERSION)
        self.assertEqual(run["policy_sha256"], al.load_policy()[1])
        self.assertEqual(run["policy_overrides"], [])
        self.assertEqual(run["work_dir"], str(self.work))
        self.assertFalse(run["work_dir_created"])
        self.assertEqual([i["kind"] for i in run["inputs"]], ["path", "archive"])
        self.assertEqual(run["inputs"][1]["archive_sha256"], al.sha256_file(inputs[1]))
        for entry, inventory, _structure in skills:
            self.assertEqual(entry["aggregate_sha256"], inventory["aggregate_sha256"])
            self.assertEqual(entry["inventory"], entry["dir"] + "/inventory.json")
            self.assertEqual(entry["structure_findings"], entry["dir"] + "/findings.structure.json")
        summary = json.loads(stdout)
        self.assertEqual(summary["valid"], 3)
        self.assertEqual([s["slug"] for s in summary["skills"]], [e["slug"] for e, _i, _s in skills])


class SelfAuditTest(NormalizeCase):
    def test_the_auditor_itself_is_a_valid_skill(self):
        self.run_ni(SKILL, expect=0)
        self.assert_schemas()
        inventory, structure = self.only_skill()
        self.assertTrue(inventory["valid"])
        self.assertEqual(inventory["skill_name"], "skill-security-auditor")
        self.assertEqual(inventory["invalid_reasons"], [])
        self.assertEqual([f for f in structure["findings"] if f["status"] == "FAIL"], [])
        self.assertEqual(rules(structure, "HY-01"), [])
        self.assertEqual(rules(structure, "FS-05"), [])
        self.assertIn("SKILL.md", [f["path"] for f in inventory["files"]])
