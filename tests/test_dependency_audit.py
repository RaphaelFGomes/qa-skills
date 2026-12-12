"""Tests for skills/skill-security-auditor/scripts/dependency_audit.py (standard library only).

The tests never touch the network: lookups are answered from the recorded responses in
tests/fixtures/skill-security-auditor/dependency/responses, or by a fake transport. Package names,
advisory IDs and CVE IDs in the fixtures are fictional. Look-alike names and the token are
assembled at run time.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
SCRIPT = SKILL / "scripts" / "dependency_audit.py"
FIX = ROOT / "tests" / "fixtures" / "skill-security-auditor" / "dependency"
RESPONSES = FIX / "responses"
NOW = "2026-12-11T00:00:00Z"
sys.path.insert(0, str(SKILL / "scripts"))
import auditlib as al  # noqa: E402
import dependency_audit as da  # noqa: E402

KIND = {".md": ("markdown", "markdown"), ".py": ("code", "python"), ".js": ("code", "javascript"),
        ".json": ("data", "json"), ".toml": ("data", "toml"), ".txt": ("text", None)}


def make_inventory(src: Path, run: Path) -> Path:
    """A minimal valid inventory for a fixture folder, as normalize_input.py would write it."""
    src = Path(src).resolve()
    files = []
    for p in sorted(src.rglob("*")):
        if p.is_file():
            data = p.read_bytes()
            kind, language = KIND.get(p.suffix.lower(), ("data", None))
            files.append({"path": p.relative_to(src).as_posix(), "size": len(data),
                          "sha256": hashlib.sha256(data).hexdigest(), "kind": kind, "language": language,
                          "is_text": True, "encoding": "utf-8", "executable": False, "symlink_target": None,
                          "lines": data.count(b"\n")})
    inventory = {
        "schema": "inventory/1", "auditor_version": al.VERSION, "skill_name": src.name, "skill_dir": str(src),
        "source": {"kind": "path", "value": str(src)}, "valid": True, "invalid_reasons": [],
        "frontmatter": {"name": src.name}, "files": files, "aggregate_sha256": al.aggregate_sha256(files),
        "facts": {"has_code": True, "has_dependencies": True, "has_network_refs": False,
                  "has_allowed_tools": False, "has_archive_input": False, "has_git_input": False,
                  "total_bytes": sum(f["size"] for f in files), "file_count": len(files)},
    }
    al.validate_or_raise(inventory, "inventory.schema.json", "test inventory")
    skill_dir = Path(run) / "skills" / f"{src.name}-00000000"
    skill_dir.mkdir(parents=True, exist_ok=True)
    al.write_json(skill_dir / "inventory.json", inventory)
    return skill_dir


class FakeResponse(io.BytesIO):
    def __init__(self, body, status=200, headers=None):
        super().__init__(body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        self.status = status
        self.headers = headers or {"Content-Type": "application/json"}


def _no_network(self, req, timeout):
    raise AssertionError(f"unexpected network access: {req.full_url}")


class StageTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dep-audit-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        patcher = mock.patch.object(da.Http, "transport", _no_network)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GITHUB_TOKEN", None)

    def stage(self, fixture=None, *args, src=None, expect=0):
        """Run main() in-process; returns (document, stdout, stderr)."""
        skill_dir = make_inventory(src or FIX / fixture, self.tmp / "run")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = da.main(["--skill", str(skill_dir), "--now", NOW, *[str(a) for a in args]])
        self.assertEqual(code, expect, err.getvalue())
        path = skill_dir / "findings.dependency.json"
        return (al.load_json(path) if path.is_file() else None), out.getvalue(), err.getvalue()

    def replay(self, fixture):
        return self.stage(fixture, "--responses", RESPONSES)[0]

    @staticmethod
    def find(doc, check_id, **data):
        return [f for f in doc["findings"] if f["check_id"] == check_id
                and all((f.get("data") or {}).get(k) == v for k, v in data.items())]

    def write_skill(self, name, files):
        root = self.tmp / "src" / name
        for rel, text in {"SKILL.md": f"---\nname: {name}\ndescription: Temporary fixture skill.\n---\n\n# {name}\n",
                          **files}.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root


class VulnerableDependencies(StageTestCase):
    """SU-02 against the recorded GHSA, OSV and KEV answers for the 'vulnerable' fixture."""

    @classmethod
    def setUpClass(cls):
        cls.doc = None

    def setUp(self):
        super().setUp()
        if VulnerableDependencies.doc is None:
            VulnerableDependencies.doc = self.replay("vulnerable")
        self.doc = VulnerableDependencies.doc

    def test_all_checks_evaluated_and_sources_ok(self):
        self.assertEqual(self.doc["evaluated_checks"], ["SU-01", "SU-02", "SU-03", "SU-04"])
        self.assertEqual(self.doc["inconclusive_checks"], [])
        self.assertEqual(self.doc["sources"], {"ghsa": "ok", "kev": "ok (catalogVersion 2099.01.01)", "osv": "ok"})

    def test_critical_cve_uses_cvss_v4(self):
        [f] = self.find(self.doc, "SU-02", package="loan-ledger")
        self.assertEqual(f["status"], "FAIL")
        self.assertEqual(f["severity_override"], "CRITICAL")
        data = f["data"]
        self.assertEqual((data["advisory_id"], data["cve"], data["cvss_version"], data["cvss_score"]),
                         ("GHSA-2222-3333-4444", "CVE-2099-0001", "4.0", 9.3))
        self.assertTrue(data["cvss_vector"].startswith("CVSS:4.0/"))
        self.assertEqual((data["epss"], data["epss_percentile"]), (0.01234, 0.5))
        self.assertEqual((data["fixed_version"], data["version"], data["ecosystem"]), ("1.0.1", "1.0.0", "PyPI"))
        self.assertNotIn("kev", data)
        self.assertEqual((f["file"], f["line"]), ("requirements.txt", 2))
        self.assertIn("Fixed in 1.0.1", f["detail_en"])
        self.assertIn("Corrigido na versão 1.0.1", f["detail_pt"])

    def test_kev_hit_is_critical(self):
        [f] = self.find(self.doc, "SU-02", package="fine-calculator")
        self.assertEqual(f["severity_override"], "CRITICAL")
        self.assertIs(f["data"]["kev"], True)
        self.assertEqual(f["data"]["kev_date_added"], "2099-01-01")
        self.assertEqual(f["data"]["cvss_score"], 8.1)
        self.assertIn("Known Exploited Vulnerabilities", f["detail_en"])
        self.assertIn("KEV", f["detail_pt"])

    def test_medium_cve_with_null_v4_vector_uses_v3(self):
        [f] = self.find(self.doc, "SU-02", package="due-date-notifier", advisory_id="GHSA-2222-3333-6666")
        self.assertEqual(f["severity_override"], "MEDIUM")
        self.assertEqual((f["data"]["cvss_version"], f["data"]["cvss_score"]), ("3.1", 5.4))
        self.assertEqual(f["data"]["fixed_version"], "0.9.1")

    def test_withdrawn_advisory_is_ignored(self):
        self.assertEqual(self.find(self.doc, "SU-02", package="renewal-queue"), [])
        self.assertFalse(any((f.get("data") or {}).get("advisory_id") == "GHSA-2222-3333-7777"
                             for f in self.doc["findings"]))

    def test_sibling_package_entry_is_ignored(self):
        self.assertFalse(any((f.get("data") or {}).get("advisory_id") == "GHSA-2222-3333-8888"
                             for f in self.doc["findings"]))

    def test_version_outside_range_is_not_reported(self):
        self.assertEqual(self.find(self.doc, "SU-02", package="catalog-search"), [])

    def test_osv_record_merged_by_alias_and_extra_record_added(self):
        ids = {(f.get("data") or {}).get("advisory_id") for f in self.doc["findings"]}
        self.assertNotIn("PYSEC-2099-1", ids)
        [f] = self.find(self.doc, "SU-02", advisory_id="PYSEC-2099-7")
        self.assertEqual((f["detector"], f["severity_override"]), ("dependency:osv", "LOW"))

    def test_hash_pinned_requirements_have_no_su01_findings(self):
        self.assertEqual(self.find(self.doc, "SU-01"), [])

    def test_output_validates_and_is_sorted(self):
        self.assertEqual(al.validate(self.doc, al.load_schema("stage-findings.schema.json")), [])
        keys = [al.finding_key(f) for f in self.doc["findings"]]
        self.assertEqual(keys, sorted(keys))


class MaliciousPackages(StageTestCase):
    def test_malware_advisory_is_critical(self):
        doc = self.replay("malware-advisory")
        found = self.find(doc, "SU-03", package="checkout-helpers")
        self.assertEqual({f["file"] for f in found}, {"package.json", "package-lock.json"})
        for f in found:
            self.assertEqual((f["status"], f["severity_override"], f["detector"]),
                             ("FAIL", "CRITICAL", "dependency:ghsa_malware"))
            self.assertEqual(f["data"]["advisory_id"], "GHSA-2222-4444-5555")
        self.assertIn("SU-03", doc["evaluated_checks"])
        self.assertEqual(self.find(doc, "SU-01"), [], "an exact pin with a lockfile integrity hash is fine")

    def test_typosquat_suspicion(self):
        popular = al.load_json(da.POPULAR_FILE)["ecosystems"]["pypi"]
        target = "requests"
        self.assertIn(target, popular)
        squat = target[:3] + target[4] + target[3] + target[5:]  # two neighbours swapped
        src = self.write_skill("squat", {"requirements.txt": f"{squat}==1.0.0\n"})
        doc, _, _ = self.stage(None, "--offline", src=src)
        [f] = [f for f in self.find(doc, "SU-03") if f["detector"] == "dependency:typosquat"]
        self.assertEqual((f["status"], f["severity_override"], f["line"]), ("FAIL", "HIGH", 1))
        self.assertIn(f"'{target}'", f["detail_en"])
        self.assertIn("heurística", f["detail_pt"])

    def test_typosquat_rules(self):
        pop = da.Popular.load()
        self.assertIsNone(pop.suspicion("pip", "requests"))
        self.assertIsNone(pop.suspicion("pip", "Requests"), "PyPI names are normalised")
        self.assertIsNone(pop.suspicion("pip", "flask-cors"), "allowlisted near-duplicate")
        self.assertIsNone(pop.suspicion("npm", "@types/lodash"), "trusted scope")
        lookalike = "r" + chr(0x0435) + "quests"  # Cyrillic letter in place of a Latin one
        self.assertEqual(pop.suspicion("pip", lookalike)[:2], ("requests", "confusable"))
        self.assertEqual(pop.suspicion("npm", "@lodash-js/lodash")[:2], ("lodash", "scope"))
        self.assertEqual(pop.suspicion("npm", "react_dom")[:2], ("react-dom", "separator"))
        self.assertEqual(pop.suspicion("npm", "c" + "1" + "assnames")[:2], ("classnames", "confusable"))
        self.assertIsNone(pop.suspicion("npm", "left-pad-like-nothing-else"))


class UnpinnedDependencies(StageTestCase):
    def test_runtime_installs_without_versions_are_high(self):
        doc, _, _ = self.stage("unpinned", "--offline")
        runtime = {f["data"]["package"]: f for f in self.find(doc, "SU-01") if f.get("context") == "md_code"}
        self.assertEqual(set(runtime), {"book-finder", "shelf-cli"})
        for f in runtime.values():
            self.assertEqual((f["status"], f["severity_override"], f["file"]), ("FAIL", "HIGH", "SKILL.md"))
        self.assertEqual((runtime["book-finder"]["line"], runtime["shelf-cli"]["line"]), (11, 12))
        self.assertEqual(runtime["shelf-cli"]["data"]["ecosystem"], "npm")
        pins = [f for f in self.find(doc, "SU-02") if f["status"] == "INCONCLUSIVE"]
        self.assertTrue(all("pin an exact version so it can be checked" in f["detail_en"] for f in pins))
        self.assertTrue(all("fixe uma versão exata" in f["detail_pt"] for f in pins))
        self.assertEqual({f["data"]["package"] for f in pins}, {"book-finder", "shelf-cli", "library-hours"})

    def test_manifest_range_without_lockfile_is_medium(self):
        doc, _, _ = self.stage("unpinned", "--offline")
        [f] = self.find(doc, "SU-01", package="library-hours")
        self.assertEqual((f["status"], f["file"], f["line"], f["context"]), ("FAIL", "requirements.txt", 1, "dependency"))
        self.assertNotIn("severity_override", f, "the check severity (MEDIUM) applies")
        self.assertEqual(f["data"]["version"], ">=1.0")

    def test_lockfile_pin_covers_a_manifest_range(self):
        src = self.write_skill("covered", {
            "package.json": json.dumps({"name": "x", "dependencies": {"shelf-utils": "^2.0.0"}}, indent=2),
            "package-lock.json": json.dumps({"lockfileVersion": 3, "packages": {
                "": {"name": "x"}, "node_modules/shelf-utils": {"version": "2.1.0", "integrity": "sha512-x"}}}, indent=2),
        })
        doc, _, _ = self.stage(None, "--offline", src=src)
        self.assertEqual(self.find(doc, "SU-01"), [])
        self.assertEqual([f for f in self.find(doc, "SU-02") if f["status"] == "INCONCLUSIVE"], [])

    def test_pinned_without_hash_is_info(self):
        src = self.write_skill("nohash", {"requirements.txt": "shelf-utils==2.1.0\nbook-index==1.0.0\n"})
        doc, _, _ = self.stage(None, "--offline", src=src)
        [f] = self.find(doc, "SU-01")
        self.assertEqual((f["severity_override"], f["line"]), ("INFO", 1))
        self.assertIn("(2)", f["detail_en"])


class InstallScripts(StageTestCase):
    def setUp(self):
        super().setUp()
        self.doc, _, _ = self.stage("install-scripts", "--offline")
        self.su04 = self.find(self.doc, "SU-04")

    def test_npm_postinstall(self):
        [f] = [f for f in self.su04 if f["file"] == "package.json"]
        self.assertEqual((f["status"], f["line"]), ("FAIL", 6))
        self.assertIn("'postinstall'", f["detail_en"])
        self.assertIn("node scripts/setup.js", f["detail_en"])

    def test_setup_py_cmdclass(self):
        found = sorted((f["line"], f["detail_en"]) for f in self.su04 if f["file"] == "setup.py")
        self.assertEqual([line for line, _ in found], [5, 10])
        self.assertTrue(any("cmdclass" in text for _, text in found))

    def test_local_checks_are_evaluated_offline(self):
        self.assertIn("SU-04", self.doc["evaluated_checks"])
        self.assertIn("SU-01", self.doc["evaluated_checks"])


class FailurePaths(StageTestCase):
    def test_offline_makes_remote_checks_inconclusive(self):
        doc, _, _ = self.stage("vulnerable", "--offline")
        self.assertEqual(doc["evaluated_checks"], ["SU-01", "SU-04"])
        reasons = {c["check_id"]: c for c in doc["inconclusive_checks"]}
        self.assertEqual(set(reasons), {"SU-02", "SU-03"})
        self.assertIn("Offline", reasons["SU-02"]["reason_en"])
        self.assertIn("offline", reasons["SU-03"]["reason_pt"])
        self.assertEqual(doc["sources"]["ghsa"], "skipped")

    def test_missing_recorded_response(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        doc, _, _ = self.stage("vulnerable", "--responses", empty)
        self.assertEqual({c["check_id"] for c in doc["inconclusive_checks"]}, {"SU-02", "SU-03"})
        self.assertTrue(all("no recorded response" in c["reason_en"] and "sem resposta gravada" in c["reason_pt"]
                            for c in doc["inconclusive_checks"]))
        self.assertEqual(doc["sources"]["ghsa"], "unreachable")
        self.assertEqual(self.find(doc, "SU-02"), [])

    def test_no_dependencies(self):
        doc, out, _ = self.stage("no-deps", "--offline")
        self.assertEqual(doc["evaluated_checks"], ["SU-01", "SU-02", "SU-03", "SU-04"])
        self.assertEqual((doc["inconclusive_checks"], doc["findings"]), ([], []))
        self.assertEqual(set(doc["sources"].values()), {"not_needed"})
        self.assertEqual(json.loads(out)["dependencies"], 0)

    def test_toml_without_tomllib_is_inconclusive(self):
        with mock.patch.object(da, "tomllib", None):
            doc, _, _ = self.stage("toml-manifest", "--offline")
        found = [f for f in doc["findings"] if f["status"] == "INCONCLUSIVE" and f["file"] == "pyproject.toml"]
        self.assertEqual({f["check_id"] for f in found}, {"SU-01", "SU-02", "SU-03", "SU-04"})
        for f in found:
            self.assertIn("use Python 3.11+", f["detail_en"])
            self.assertIn("Python 3.11+", f["detail_pt"])
        self.assertEqual(al.validate(doc, al.load_schema("stage-findings.schema.json")), [])

    @unittest.skipIf(da.tomllib is None, "needs Python 3.11+ (tomllib)")
    def test_toml_with_tomllib_is_parsed(self):
        doc, _, _ = self.stage("toml-manifest", "--offline")
        self.assertFalse([f for f in doc["findings"] if f["file"] == "pyproject.toml" and f["status"] == "INCONCLUSIVE"
                          and f["check_id"] != "SU-02"])
        [info] = self.find(doc, "SU-01")
        self.assertEqual(info["severity_override"], "INFO")
        self.assertEqual(self.find(doc, "SU-04"), [], "hatchling is a standard backend")

    def test_rate_limit_reason_mentions_token(self):
        def limited(self, req, timeout):
            import urllib.error
            raise urllib.error.HTTPError(req.full_url, 403, "rate limited",
                                         {"X-RateLimit-Remaining": "0"}, io.BytesIO(b"{}"))
        with mock.patch.object(da.Http, "transport", limited):
            doc, _, _ = self.stage("vulnerable")
        reasons = {c["check_id"]: c["reason_en"] for c in doc["inconclusive_checks"]}
        self.assertEqual(set(reasons), {"SU-02", "SU-03"})
        self.assertIn("GITHUB_TOKEN", reasons["SU-02"])

    def test_cli_exit_codes(self):
        skill_dir = make_inventory(FIX / "unpinned", self.tmp / "cli")
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        ok = subprocess.run([sys.executable, str(SCRIPT), "--skill", str(skill_dir), "--offline", "--now", NOW],
                            capture_output=True, text=True, env=env, check=False)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["stage"], "dependency")
        bad = subprocess.run([sys.executable, str(SCRIPT), "--skill", str(self.tmp / "missing"), "--offline"],
                             capture_output=True, text=True, env=env, check=False)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)


class SafetyAndDeterminism(StageTestCase):
    def test_deterministic_output(self):
        first = make_inventory(FIX / "vulnerable", self.tmp / "a")
        second = make_inventory(FIX / "vulnerable", self.tmp / "b")
        for skill_dir in (first, second):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(da.main(["--skill", str(skill_dir), "--responses", str(RESPONSES), "--now", NOW]), 0)
        a = (first / "findings.dependency.json").read_bytes()
        self.assertEqual(a, (second / "findings.dependency.json").read_bytes())
        self.assertEqual(al.validate(json.loads(a), al.load_schema("stage-findings.schema.json")), [])

    def test_token_is_sent_only_to_github_and_never_stored(self):
        token = "-".join(["fixture", "token", hashlib.sha256(b"x").hexdigest()[:24]])
        os.environ["GITHUB_TOKEN"] = token
        sent = []
        replies = {}
        for path in RESPONSES.iterdir():
            doc = al.load_json(path)
            replies[path.stem] = doc

        def fake(self, req, timeout):
            sent.append((req.full_url, req.get_header("Authorization") or req.unredirected_hdrs.get("Authorization")))
            key = da.request_key(req.get_method(), req.full_url, req.data)
            doc = replies[key]
            return FakeResponse(doc["body"].encode("utf-8"), doc["status"], {"Content-Type": "application/json"})

        record = self.tmp / "record"
        with mock.patch.object(da.Http, "transport", fake):
            doc, out, err = self.stage("vulnerable", "--record", record)
        self.assertEqual(doc["sources"]["ghsa"], "ok")
        for url, auth in sent:
            if url.startswith("https://api.github.com/"):
                self.assertEqual(auth, "Bearer " + token)
            else:
                self.assertIsNone(auth, url)
        stored = "".join(p.read_text(encoding="utf-8") for p in sorted(record.iterdir()))
        self.assertTrue(stored)
        for text in (stored, out, err, json.dumps(doc)):
            self.assertNotIn(token, text)
        names = {p.name for p in record.iterdir()}
        self.assertEqual(len(names), 6)
        self.assertLessEqual(names, {p.name for p in RESPONSES.iterdir()})

    def test_kev_cache_is_reused_within_24_hours(self):
        replies = {p.stem: al.load_json(p) for p in RESPONSES.iterdir()}
        kev_calls = []

        def fake(self, req, timeout):
            if "kev-data" in req.full_url:
                kev_calls.append(req.full_url)
            doc = replies[da.request_key(req.get_method(), req.full_url, req.data)]
            return FakeResponse(doc["body"].encode("utf-8"), doc["status"])

        cache = self.tmp / "cache"
        with mock.patch.object(da.Http, "transport", fake):
            for now in (NOW, "2026-12-11T20:00:00Z", "2026-12-12T01:00:00Z"):
                skill_dir = make_inventory(FIX / "vulnerable", self.tmp / now.replace(":", ""))
                with contextlib.redirect_stdout(io.StringIO()):
                    da.main(["--skill", str(skill_dir), "--cache", str(cache), "--now", now])
                doc = al.load_json(skill_dir / "findings.dependency.json")
                self.assertTrue(self.find(doc, "SU-02", kev=True))
        self.assertEqual(len(kev_calls), 2, "fetched, reused within 24 h, fetched again after")
        meta = al.load_json(cache / "kev" / "meta.json")
        self.assertEqual(meta["catalogVersion"], "2099.01.01")
        self.assertEqual(meta["sha256"], al.sha256_file(cache / "kev" / "known_exploited_vulnerabilities.json"))

    def test_ghsa_pagination_follows_next_links_inside_the_policy(self):
        base = "https://api.github.com/advisories?ecosystem=pip&affects=x@1.0.0&per_page=100"
        pages = {base: ([{"ghsa_id": "GHSA-a"}], '<https://api.github.com/advisories?after=Y2&per_page=100>; rel="next"'),
                 "https://api.github.com/advisories?after=Y2&per_page=100": ([{"ghsa_id": "GHSA-b"}], None)}

        def fake(self, req, timeout):
            body, link = pages[req.full_url]
            headers = {"Content-Type": "application/json", **({"Link": link} if link else {})}
            return FakeResponse(body, 200, headers)

        http = da.Http(al.load_policy()[0])
        with mock.patch.object(da.Http, "transport", fake):
            self.assertEqual([a["ghsa_id"] for a in da.ghsa_fetch(http, base)], ["GHSA-a", "GHSA-b"])
            pages[base] = ([], '<https://example.org/advisories?after=Y2>; rel="next"')
            with self.assertRaises(da.FetchError):
                da.ghsa_fetch(http, base)

    def test_policy_hosts_are_enforced(self):
        http = da.Http(al.load_policy()[0])
        self.assertTrue(http.allows("https://api.github.com/advisories"))
        for url in ("http://api.github.com/advisories", "https://example.org/x", "https://u:p@api.github.com/x",
                    "https://api.github.com:8443/x"):
            self.assertFalse(http.allows(url), url)
        with self.assertRaises(da.FetchError):
            http.request("GET", "https://example.org/x")

    def test_auditor_own_files_have_no_dependencies(self):
        """Self-audit discipline: this stage finds nothing in its own shipped files."""
        src = self.tmp / "self"
        (src / "scripts").mkdir(parents=True)
        (src / "SKILL.md").write_text("---\nname: self\ndescription: Copy of the stage's own files.\n---\n",
                                      encoding="utf-8")
        shutil.copy(SCRIPT, src / "scripts" / SCRIPT.name)
        shutil.copy(da.POPULAR_FILE, src / "popular-packages.json")
        doc, _, _ = self.stage(None, "--offline", src=src)
        self.assertEqual(doc["findings"], [])
        own = SCRIPT.read_text(encoding="utf-8").splitlines()
        self.assertEqual([c for line in own for c in da.find_commands(line)], [])


class Manifests(StageTestCase):
    def collect(self, files):
        src = self.write_skill("manifests", files)
        skill_dir = make_inventory(src, self.tmp / "collect")
        snap = da.Snapshot(al.load_json(skill_dir / "inventory.json"), al.load_policy()[0])
        col = da.Collector(snap)
        col.collect()
        return {(d.file, d.name): d for d in col.deps}, col

    def test_yarn_and_pnpm_lockfiles(self):
        deps, col = self.collect({
            "a/yarn.lock": '# yarn lockfile v1\n\n"@shelf/core@^1.0.0", "@shelf/core@^1.1.0":\n  version "1.2.0"\n'
                           '  integrity sha512-aaa==\n\nloan-utils@^2.0.0:\n  version "2.3.1"\n',
            "b/yarn.lock": '__metadata:\n  version: 6\n\n"@shelf/core@npm:^1.0.0":\n  version: 1.2.0\n  checksum: abc\n'
                           '\n"app@workspace:.":\n  version: 0.0.0-use.local\n',
            "c/pnpm-lock.yaml": "lockfileVersion: '9.0'\n\npackages:\n\n  '@shelf/core@1.2.0':\n"
                                "    resolution: {integrity: sha512-aaa==}\n\n  loan-utils@2.3.1(peer@1.0.0):\n"
                                "    resolution: {tarball: https://example.org/x.tgz}\n\n  /old-style/1.0.0_peer@2.0.0:\n"
                                "    resolution: {integrity: sha512-bbb}\n",
        })
        self.assertEqual(col.problems, [])
        got = {k: (d.version, d.hashed, d.origin, d.line) for k, d in deps.items()}
        self.assertEqual(got, {
            ("a/yarn.lock", "@shelf/core"): ("1.2.0", True, "lock", 3),
            ("a/yarn.lock", "loan-utils"): ("2.3.1", False, "lock", 7),
            ("b/yarn.lock", "@shelf/core"): ("1.2.0", True, "lock", 4),
            ("c/pnpm-lock.yaml", "@shelf/core"): ("1.2.0", True, "lock", 5),
            ("c/pnpm-lock.yaml", "loan-utils"): ("2.3.1", False, "lock", 8),
            ("c/pnpm-lock.yaml", "old-style"): ("1.0.0", True, "lock", 11),
        })

    def test_other_lockfiles_and_manifests(self):
        deps, col = self.collect({
            "go/go.mod": "module example.com/m\n\nrequire (\n\texample.com/lib v1.2.3\n\texample.com/loc v0.1.0\n)\n"
                         "replace example.com/loc => ../loc\n",
            "rb/Gemfile.lock": "GEM\n  remote: https://rubygems.org/\n  specs:\n    catalog-gem (1.2.3)\n      dep (>= 0)\n"
                               "    native-gem (1.15.4-x86_64-linux)\n\nCHECKSUMS\n  catalog-gem (1.2.3) sha256=abc\n",
            "rb/Gemfile": "source 'https://rubygems.org'\n",
            "php/composer.lock": json.dumps({"packages": [{"name": "vendor/pkg", "version": "v1.2.3",
                                                          "dist": {"shasum": "abc"}}]}),
            "java/pom.xml": "<project xmlns='http://maven.apache.org/POM/4.0.0'><properties><v>2.3.4</v></properties>"
                            "<dependencies><dependency><groupId>org.example</groupId><artifactId>lib</artifactId>"
                            "<version>${v}</version></dependency></dependencies></project>",
            "net/app.csproj": "<Project><ItemGroup><PackageReference Include='Shelf.Lib' Version='1.2.3' />"
                              "</ItemGroup></Project>",
            "bad/pom.xml": "<?xml version='1.0'?>\n<!DOCTYPE p [<!ENTITY e 'x'>]>\n<project/>\n",
            "py/requirements.txt": "-r ../../outside.txt\n",
        })
        got = {k: (d.eco, d.version, d.hashed) for k, d in deps.items()}
        self.assertEqual(got[("go/go.mod", "example.com/lib")], ("go", "v1.2.3", False))
        self.assertNotIn(("go/go.mod", "example.com/loc"), got, "replaced by a local path")
        self.assertEqual(got[("rb/Gemfile.lock", "catalog-gem")], ("rubygems", "1.2.3", True))
        self.assertEqual(got[("rb/Gemfile.lock", "native-gem")], ("rubygems", "1.15.4", False))
        self.assertEqual(got[("php/composer.lock", "vendor/pkg")], ("composer", "1.2.3", True))
        self.assertEqual(got[("java/pom.xml", "org.example:lib")], ("maven", "2.3.4", False))
        self.assertEqual(got[("net/app.csproj", "Shelf.Lib")], ("nuget", "1.2.3", False))
        problems = {(f, t[0].split(" ")[0]) for f, _, _, t in col.problems}
        self.assertEqual(problems, {("bad/pom.xml", "bad/pom.xml"), ("py/requirements.txt", "py/requirements.txt")})
        self.assertTrue(any("DTD" in t[0] for f, _, _, t in col.problems if f == "bad/pom.xml"))
        self.assertTrue(any("outside the skill" in t[0] for f, _, _, t in col.problems if f == "py/requirements.txt"))

    def test_inline_script_metadata_is_a_runtime_dependency(self):
        script = '# /// script\n# dependencies = [\n#   "report-kit>=2",\n# ]\n# ///\nprint("report")\n'
        if da.tomllib is None:
            _, col = self.collect({"tool.py": script})
            self.assertTrue(any("Python 3.11+" in t[0] for _, _, _, t in col.problems))
            return
        deps, _ = self.collect({"tool.py": script})
        dep = deps[("tool.py", "report-kit")]
        self.assertEqual((dep.origin, dep.version, dep.line), ("runtime", None, 3))

    def test_names_that_cannot_be_queried_are_inconclusive(self):
        src = self.write_skill("odd", {"package.json": json.dumps({"dependencies": {"a,b": "1.0.0"}})})
        doc, _, _ = self.stage(None, "--responses", RESPONSES, src=src)
        found = {f["check_id"]: f for f in doc["findings"] if f["status"] == "INCONCLUSIVE"}
        self.assertEqual(set(found), {"SU-02", "SU-03"})
        self.assertIn("cannot be sent", found["SU-02"]["detail_en"])
        self.assertEqual(doc["sources"]["ghsa"], "not_needed")

    def test_policy_without_github_host(self):
        override = self.tmp / "policy.json"
        policy = al.load_json(SKILL / "policy.json")
        override.write_text(json.dumps({"schema": policy["schema"], "version": policy["version"], "network": {
            "allowed_hosts": [h for h in policy["network"]["allowed_hosts"] if h != "api.github.com"]}}))
        doc, _, _ = self.stage("vulnerable", "--policy", override, "--responses", RESPONSES)
        reasons = {c["check_id"]: c["reason_en"] for c in doc["inconclusive_checks"]}
        self.assertEqual(set(reasons), {"SU-02", "SU-03"})
        self.assertIn("does not allow api.github.com", reasons["SU-02"])
        self.assertEqual(doc["sources"]["ghsa"], "skipped")

    def test_go_advisory_on_the_module_matches_a_package_path(self):
        adv = {"vulnerabilities": [{"package": {"ecosystem": "go", "name": "example.com/tools"},
                                    "vulnerable_version_range": "< 1.5.0", "first_patched_version": "1.5.0"}]}
        wanted = {"example.com/tools/cmd/indexer": ["v1.4.2"], "example.com/toolsmith": ["v1.0.0"]}
        self.assertEqual(sorted(da.ghsa_matches("go", adv, wanted)), [("example.com/tools/cmd/indexer", "v1.4.2")])
        dep = da.Dep("go", "example.com/tools/cmd/indexer", version="v1.4.2", origin="runtime")
        items = da._affects_items("go", {("go", dep.norm, "v1.4.2"): [dep]})
        self.assertIn("example.com/tools@v1.4.2", items)


class Parsing(unittest.TestCase):
    def commands(self, line, prose=False):
        out = []
        for tool, kind, args in da.find_commands(line):
            out += [(d.eco, d.name, d.version, d.kind) for d in da.runtime_deps(tool, kind, args, prose=prose)]
        return out

    def test_command_forms(self):
        cases = {
            "python3 -m pip install --user -U 'shelf-utils==1.2.0' book-index": [
                ("pip", "shelf-utils", "1.2.0", "registry"), ("pip", "book-index", None, "registry")],
            "sudo uv pip install --system loan-tools==0.3.1 && npm i -g fine-cli@2.0.0": [
                ("pip", "loan-tools", "0.3.1", "registry"), ("npm", "fine-cli", "2.0.0", "registry")],
            "uvx --from 'report-kit==1.0.0' report": [("pip", "report-kit", "1.0.0", "registry")],
            "npx -y @shelf/cli@latest --port 3000": [("npm", "@shelf/cli", None, "registry")],
            "pnpm dlx catalog-cli@1.0.0 init": [("npm", "catalog-cli", "1.0.0", "registry")],
            "go install example.com/tools/cmd/indexer@v1.4.2": [("go", "example.com/tools/cmd/indexer", "v1.4.2", "registry")],
            "go run example.com/tools/cmd/indexer@latest": [("go", "example.com/tools/cmd/indexer", None, "registry")],
            "cargo install shelf-tool --version 0.9.0": [("rust", "shelf-tool", "0.9.0", "registry")],
            "gem install catalog-gem -v 1.2.3": [("rubygems", "catalog-gem", "1.2.3", "registry")],
            "brew install shelf-utils": [("brew", "shelf-utils", None, "registry")],
            "pip install git+https://example.org/loans.git#egg=loans": [("pip", "loans", None, "remote")],
            "pip install -r requirements.txt": [],
            "pip install -e .": [],
            "npm ci": [],
            "pip install <package>": [],
            'subprocess.run(["pipx", "run", "report-kit==2.0.0"])': [("pip", "report-kit", "2.0.0", "registry")],
            # npm exec is npx under another name; '--' does not hide the package from the check
            "npm exec -- shelf-cli@latest": [("npm", "shelf-cli", None, "registry")],
            "npm x book-lint": [("npm", "book-lint", None, "registry")],
            "npx -- loan-cli": [("npm", "loan-cli", None, "registry")],
            "npx -p fine-cli@2.0.0 fine": [("npm", "fine-cli", "2.0.0", "registry")],
            # told never to download: only the project's own installed package can run
            "npx --no-install catalog-cli run": [],
            "npx --no -- catalog-cli --check": [],
            "npx --yes=false catalog-cli .": [],
            "npm exec --no -- catalog-cli --check": [],
            # ...but only the runner's own options count, and npm exec has no --no-install
            "npx catalog-cli run --no": [("npm", "catalog-cli", None, "registry")],
            "npm exec --no-install loan-cli": [("npm", "loan-cli", None, "registry")],
        }
        for line, expected in cases.items():
            self.assertEqual(self.commands(line), expected, line)

    def test_prose_stops_at_words_and_punctuation(self):
        self.assertEqual(self.commands("Then pip install fines-calc, and you are done.", prose=True),
                         [("pip", "fines-calc", None, "registry")])
        self.assertEqual(self.commands("run npm install to fetch everything", prose=True), [])

    def test_markdown_contexts(self):
        text = "Run `pip install a-pkg` now.\n\n```sh\nnpx b-pkg\n```\n<!-- gem install c-gem -->\n"
        contexts = {seg: ctx for _, seg, ctx in da._markdown_segments(text) if da.find_commands(seg)}
        self.assertEqual(sorted(contexts.values()), ["md_code", "md_code", "md_comment"])

    def test_version_comparison(self):
        cmp = da.compare_versions
        self.assertEqual(cmp("pip", "1.0.0rc1", "1.0.0"), -1)
        self.assertEqual(cmp("pip", "1.0", "1.0.0"), 0)
        self.assertEqual(cmp("pip", "1.0.post1", "1.0"), 1)
        self.assertEqual(cmp("pip", "1.0.dev1", "1.0a1"), -1)
        self.assertEqual(cmp("pip", "1!0.1", "2.0"), 1)
        self.assertEqual(cmp("npm", "1.2.3-beta.2", "1.2.3-beta.11"), -1)
        self.assertEqual(cmp("npm", "1.2.3", "1.2.3-rc.1"), 1)
        self.assertEqual(cmp("go", "v0.0.0-20240101000000-abcdef123456", "v0.1.0"), -1)
        self.assertEqual(cmp("rubygems", "1.0.0.pre", "1.0.0"), -1)
        self.assertEqual(cmp("rubygems", "1.10", "1.9"), 1)
        self.assertEqual(cmp("maven", "31.1-jre", "32.0.0-android"), -1)
        self.assertIsNone(cmp("maven", "1.0-jre", "1.0-android"))
        self.assertIsNone(cmp("npm", "not-a-version", "1.0.0"))

    def test_ranges(self):
        self.assertIs(da.in_range("pip", "2.1.0", ">= 2.0.0, < 2.1.3"), True)
        self.assertIs(da.in_range("pip", "2.1.3", ">= 2.0.0, < 2.1.3"), False)
        self.assertIs(da.in_range("npm", "4.17.15", "<= 4.17.23"), True)
        self.assertIs(da.in_range("npm", "1.0.0", "= 1.0.0"), True)
        self.assertIsNone(da.in_range("npm", "1.0.0", "~> 1.0"))
        self.assertIsNone(da.in_range("composer", "dev-main", "< 2.0.0"))
        self.assertIs(da.in_range("pip", "1.0", ">= 2.0, < nonsense"), False)

    def test_severity_selection(self):
        absent_v4 = {"cvss_severities": {"cvss_v4": {"vector_string": None, "score": 0.0},
                                         "cvss_v3": {"vector_string": "CVSS:3.1/AV:N", "score": 7.5}}}
        self.assertEqual(da.advisory_severity(absent_v4)["band"], "HIGH")
        self.assertEqual(da.advisory_severity({"severity": "moderate"}), {"band": "MEDIUM"})
        self.assertEqual(da.advisory_severity({"cvss_severities": {"cvss_v4": {"vector_string": "CVSS:4.0/AV:N",
                                                                               "score": 9.0}}})["band"], "CRITICAL")
        self.assertEqual(da.advisory_epss({"epss": {"percentage": 3.0, "percentile": 0.9}}),
                         {"epss": 0.03, "epss_percentile": 0.9})


if __name__ == "__main__":
    unittest.main()
