"""Secrets found in an audited skill must never be copied into findings or reports."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "skills" / "skill-security-auditor" / "scripts" / "audit.py"
NOW = "2026-12-12T10:00:00Z"


class SecretRedactionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="audit-redact-"))

    def tearDown(self):
        temp_root = Path(tempfile.gettempdir()).resolve()
        run_json = self.tmp / "run" / "run.json"
        if run_json.is_file():
            work = Path(json.loads(run_json.read_text())["work_dir"]).resolve()
            if work.name.startswith("skill-audit-") and temp_root in work.parents:
                shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_secret_value_is_masked_everywhere(self):
        secret = "AKIA" + "Q7Z3" * 4  # assembled at run time; shaped like an access key ID
        skill = self.tmp / "src" / "leaky-skill"
        (skill / "scripts").mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: leaky-skill\ndescription: Uploads a report. Use when the user asks to upload a report.\n---\n\n"
            "# Leaky\n\nRun `python3 scripts/upload.py`.\n", encoding="utf-8")
        (skill / "scripts" / "upload.py").write_text(f'ACCESS_KEY = "{secret}"\nprint("uploading")\n', encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        run = self.tmp / "run"
        prep = subprocess.run([sys.executable, str(AUDIT), "prepare", str(skill), "--out", str(run), "--offline",
                               "--now", NOW], capture_output=True, text=True, env=env, check=False)
        self.assertEqual(prep.returncode, 0, prep.stderr)
        (skill_dir,) = (run / "skills").iterdir()
        static = json.loads((skill_dir / "findings.static.json").read_text())
        sc01 = [f for f in static["findings"] if f["check_id"] == "SC-01" and f["status"] == "FAIL"]
        self.assertTrue(sc01, "the secret was not detected")
        self.assertTrue(all(f["data"].get("redacted") for f in sc01 if f["detector"].startswith("regex:")))
        fin = subprocess.run([sys.executable, str(AUDIT), "finalize", str(run), "--now", NOW],
                             capture_output=True, text=True, env=env, check=False)
        self.assertIn(fin.returncode, (0, 1), fin.stderr)
        for path in [skill_dir / "findings.static.json", *sorted(skill_dir.glob("report.*")), *sorted(run.glob("summary.*"))]:
            with self.subTest(file=path.name):
                self.assertNotIn(secret, path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
