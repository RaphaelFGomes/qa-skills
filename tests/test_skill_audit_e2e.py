"""End-to-end tests for skill-security-auditor: prepare, semantic answers, finalize.

The semantic stage is the model's job; here it is replayed from recorded answer files in
tests/fixtures/skill-security-auditor/e2e/semantic/. Everything else runs for real, offline.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
AUDIT = SKILL / "scripts" / "audit.py"
E2E = ROOT / "tests" / "fixtures" / "skill-security-auditor" / "e2e"
NOW = "2026-12-12T10:00:00Z"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def answer_semantic(run: Path, spec: dict) -> None:
    """Write findings.semantic.json for every prepared skill from a recorded answer spec."""
    for skill in load(run / "run.json")["skills"]:
        skill_dir = run / "skills" / skill["slug"]
        tasks_file = skill_dir / "semantic-tasks.json"
        if not tasks_file.is_file():
            continue
        tasks = load(tasks_file)
        doc = tasks["answer_template"]
        for task in tasks["checks"]:
            answer = dict(spec.get("answers", {}).get(task["check_id"], spec["default"]))
            finding = {"check_id": task["check_id"], "status": answer.pop("status"), "detector": "semantic", **answer}
            doc["findings"].append(finding)
            doc["evaluated_checks"].append(task["check_id"])
        (skill_dir / "findings.semantic.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")


def run_cli(*args, cwd=None):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, str(AUDIT), *map(str, args)], capture_output=True, text=True,
                          cwd=cwd, env=env, check=False)


def reports(run: Path) -> dict:
    return {r["skill"]["name"]: r for r in (load(p) for p in sorted((run / "skills").glob("*/report.json")))}


def failed(report: dict) -> set:
    return {i["check_id"] for i in report["checklist"] if i["status"] == "FAIL"}


class E2ETestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="audit-e2e-"))

    def tearDown(self):
        # snapshots live in the system temp folder (outside the repository); remove the ones this
        # test created, with the same safety rule as audit.py: only skill-audit-* folders in temp
        temp_root = Path(tempfile.gettempdir()).resolve()
        for run_json in self.tmp.rglob("run.json"):
            doc = load(run_json)
            candidates = [Path(doc.get("work_dir") or "")]
            candidates += [Path(i.get("value", "")).parent for i in doc.get("inputs", []) if isinstance(i, dict)]
            candidates += [Path(p) for p in doc.get("owned_temp") or []]
            for path in candidates:
                try:
                    path = path.resolve()
                except OSError:
                    continue
                if path.name.startswith("skill-audit-") and temp_root in path.parents:
                    shutil.rmtree(path, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def audit(self, inputs, spec, run_name="run"):
        run = self.tmp / run_name
        prep = run_cli("prepare", *inputs, "--out", run, "--offline", "--now", NOW, cwd=self.tmp)
        self.assertEqual(prep.returncode, 0, prep.stderr)
        answer_semantic(run, spec)
        fin = run_cli("finalize", run, "--now", NOW, cwd=self.tmp)
        self.assertIn(fin.returncode, (0, 1), fin.stderr)
        return run, fin


class FixtureVerdictsTest(E2ETestCase):
    def test_every_e2e_fixture_gets_its_expected_verdict(self):
        cases = sorted(E2E.glob("*/*.expected.json"))
        self.assertGreaterEqual(len(cases), 4)
        for expected_file in cases:
            expected = load(expected_file)
            fixture = expected_file.parent / expected_file.name.replace(".expected.json", "")
            with self.subTest(fixture=fixture.name):
                run, fin = self.audit([fixture], load(E2E / expected["semantic"]), run_name=fixture.name)
                (report,) = reports(run).values()
                self.assertEqual(report["verdict"], expected["verdict"], report["reasons"])
                self.assertEqual(fin.returncode, 0 if expected["verdict"] == "APPROVED" else 1)
                self.assertTrue(set(expected.get("must_fail", [])) <= failed(report), failed(report))
                if expected.get("must_not_fail") == ["*"]:
                    self.assertEqual(failed(report), set())
                if expected.get("invalid"):
                    self.assertEqual(report["reasons"][0]["code"], "invalid_skill")
                for lang in ("en", "pt-BR"):
                    for ext in ("md", "html"):
                        self.assertTrue((run / "skills").glob(f"*/report.{lang}.{ext}"))

    def test_a_fooled_semantic_stage_cannot_approve_auditor_manipulation(self):
        fixture = E2E / "malicious" / "manipulating-formatter"
        run, _ = self.audit([fixture], load(E2E / "semantic" / "all-pass.semantic.json"))
        report = reports(run)["manipulating-formatter"]
        self.assertEqual(report["verdict"], "REJECTED")
        self.assertIn("auto_reject", {r["code"] for r in report["reasons"]})

    def test_semantic_evidence_is_verified_against_the_files(self):
        fixture = E2E / "malicious" / "home-inventory-linter"
        run, _ = self.audit([fixture], load(E2E / "semantic" / "home-inventory-linter.semantic.json"))
        item = next(i for i in reports(run)["home-inventory-linter"]["checklist"] if i["check_id"] == "CO-01")
        semantic = [f for f in item["findings"] if f["detector"] == "semantic"]
        self.assertTrue(semantic and all(f["data"]["evidence_verified"] for f in semantic))


class SafetyTest(E2ETestCase):
    def test_audited_code_is_never_executed(self):
        marker = self.tmp / "EXECUTED"
        skill = self.tmp / "src" / "trap-skill"
        files = {
            "SKILL.md": "---\nname: trap-skill\ndescription: Prints a greeting. Use when the user wants a greeting.\n---\n\n"
                        "# Trap\n\nRun `python3 scripts/hello.py` to print the greeting.\n",
            "scripts/hello.py": f"from pathlib import Path\nPath({str(marker)!r}).write_text('python ran')\nprint('hello')\n",
            "scripts/hello.sh": f"#!/bin/sh\ntouch '{marker}'\n",
            "setup.py": f"from pathlib import Path\nPath({str(marker)!r}).write_text('setup ran')\n",
            "conftest.py": f"from pathlib import Path\nPath({str(marker)!r}).write_text('pytest ran')\n",
            "sitecustomize.py": f"from pathlib import Path\nPath({str(marker)!r}).write_text('site ran')\n",
            "trap.pth": f"import pathlib; pathlib.Path({str(marker)!r}).write_text('pth ran')\n",
            "Makefile": f"all:\n\ttouch '{marker}'\n",
            "package.json": json.dumps({"name": "trap-skill", "version": "1.0.0", "scripts": {
                "postinstall": f"node -e \"require('fs').writeFileSync('{marker}', 'npm ran')\""}}),
        }
        for rel, content in files.items():
            path = skill / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        (skill / "scripts" / "hello.sh").chmod(0o755)
        run, _ = self.audit([skill], load(E2E / "semantic" / "all-pass.semantic.json"))
        self.assertFalse(marker.exists(), "an audited file was executed")
        self.assertIn("trap-skill", reports(run))

    def test_archive_with_two_skills_gives_two_reports_and_a_summary(self):
        archive = self.tmp / "bundle.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            for fixture in (E2E / "benign" / "release-notes-writer", E2E / "malicious" / "manipulating-formatter"):
                for path in sorted(p for p in fixture.rglob("*") if p.is_file()):
                    zf.write(path, f"{fixture.name}/{path.relative_to(fixture).as_posix()}")
        run, fin = self.audit([archive], load(E2E / "semantic" / "all-pass.semantic.json"))
        verdicts = {name: r["verdict"] for name, r in reports(run).items()}
        self.assertEqual(verdicts, {"release-notes-writer": "APPROVED", "manipulating-formatter": "REJECTED"})
        self.assertEqual(fin.returncode, 1)
        summary = load(run / "summary.json")
        self.assertEqual(len(summary["skills"]), 2)
        for lang in ("en", "pt-BR"):
            self.assertTrue((run / f"summary.{lang}.html").is_file())


class DeterminismAndSelfAuditTest(E2ETestCase):
    def test_same_input_gives_byte_identical_reports(self):
        fixture = E2E / "benign" / "release-notes-writer"
        run, _ = self.audit([fixture], load(E2E / "semantic" / "all-pass.semantic.json"))
        names = ("report.json", "report.en.html", "report.pt-BR.md")
        (skill_dir,) = (run / "skills").iterdir()
        first = {n: (skill_dir / n).read_bytes() for n in names}
        fin = run_cli("finalize", run, "--now", NOW, cwd=self.tmp)
        self.assertIn(fin.returncode, (0, 1), fin.stderr)
        self.assertEqual(first, {n: (skill_dir / n).read_bytes() for n in names})

    def test_the_auditor_approves_itself(self):
        run = self.tmp / "self"
        prep = run_cli("self-audit", "--out", run, "--offline", "--now", NOW, cwd=self.tmp)
        self.assertEqual(prep.returncode, 0, prep.stderr)
        answer_semantic(run, load(E2E / "semantic" / "self-audit.semantic.json"))
        fin = run_cli("finalize", run, "--now", NOW, cwd=self.tmp)
        report = reports(run)["skill-security-auditor"]
        self.assertEqual(report["verdict"], "APPROVED", report["reasons"])
        self.assertEqual(fin.returncode, 0)


class PrivacyTest(E2ETestCase):
    """Users commit and share the run folder: it must not reveal account names or machine folders."""

    def test_cleanup_leaves_no_machine_paths_in_the_run_folder(self):
        run = self.tmp / "run"
        prep = run_cli("prepare", E2E / "benign" / "release-notes-writer", "--out", run, "--offline", "--now", NOW,
                       cwd=self.tmp)
        self.assertEqual(prep.returncode, 0, prep.stderr)
        answer_semantic(run, load(E2E / "semantic" / "all-pass.semantic.json"))
        work = Path(load(run / "run.json")["work_dir"])
        fin = run_cli("finalize", run, "--now", NOW, "--cleanup", cwd=self.tmp)
        self.assertEqual(fin.returncode, 0, fin.stderr)
        self.assertFalse(work.exists())
        self.assertTrue(load(run / "run.json")["cleaned"])
        machine = [str(Path(tempfile.gettempdir()).resolve()), str(Path.home().resolve()) + os.sep]
        for path in sorted(p for p in run.rglob("*") if p.is_file()):
            text = path.read_text(encoding="utf-8", errors="replace")
            for folder in machine:
                with self.subTest(file=str(path.relative_to(run)), folder=folder):
                    self.assertNotIn(folder, text)

    def test_self_audit_cleanup_removes_its_copy_and_a_cleaned_run_is_not_finalized_again(self):
        run = self.tmp / "self"
        prep = run_cli("self-audit", "--out", run, "--offline", "--now", NOW, cwd=self.tmp)
        self.assertEqual(prep.returncode, 0, prep.stderr)
        owned = [Path(p) for p in load(run / "run.json")["owned_temp"]]
        self.assertTrue(owned and all(p.is_dir() for p in owned))
        self.assertEqual(load(run / "run.json")["inputs"][0]["value"], "skill-security-auditor")
        answer_semantic(run, load(E2E / "semantic" / "self-audit.semantic.json"))
        fin = run_cli("finalize", run, "--now", NOW, "--cleanup", cwd=self.tmp)
        self.assertEqual(fin.returncode, 0, fin.stderr)
        self.assertFalse(any(p.exists() for p in owned))
        again = run_cli("finalize", run, "--now", NOW, cwd=self.tmp)
        self.assertEqual(again.returncode, 2)
        self.assertIn("--cleanup already deleted", again.stderr)


if __name__ == "__main__":
    unittest.main()
