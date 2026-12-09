"""Tests for skills/qa-setup/scripts/discover_stack.py (standard library only)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "qa-setup" / "scripts" / "discover_stack.py"

sys.path.insert(0, str(SCRIPT.parent))
import discover_stack as ds  # noqa: E402


class RepoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, content=""):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class JavaScriptStackTest(RepoTest):
    def test_versions_come_from_the_lockfile_not_the_range(self):
        self.write("package.json", json.dumps({
            "name": "shop-web",
            "devDependencies": {"cypress": "^16.0.0", "@playwright/test": "^1.60.0", "vitest": "^4.0.0"},
        }))
        self.write("package-lock.json", json.dumps({"lockfileVersion": 3, "packages": {
            "": {"name": "shop-web"},
            "node_modules/cypress": {"version": "16.5.0"},
            "node_modules/@playwright/test": {"version": "1.65.2"},
        }}))
        self.write("cypress.config.ts", "export default defineConfig({ e2e: { baseUrl: 'http://localhost:3000' } })")
        self.write("cypress/e2e/checkout/01-cart.cy.ts")
        self.write("playwright.config.ts", "export default defineConfig({ use: { baseURL: 'https://staging.example.com' } })")
        self.write("tests/e2e/coupons.spec.ts")
        facts = ds.detect(self.root)
        self.assertEqual(facts["project"], {"name": "shop-web", "source": "package.json"})
        cy, pw = facts["frameworks"]["cypress"], facts["frameworks"]["playwright"]
        self.assertEqual((cy["version"], cy["version_source"]), ("16.5.0", "package-lock.json"))
        self.assertEqual(cy["specs"], 1)
        self.assertEqual(cy["base_url"], "http://localhost:3000")
        self.assertEqual(pw["version"], "1.65.2")
        self.assertEqual(pw["base_url"], "https://staging.example.com")
        self.assertEqual(facts["unit_runners"]["vitest"], "^4.0.0")  # no lock entry: the range, labelled
        self.assertIn("npm", facts["package_managers"])

    def test_pnpm_and_yarn_lockfiles(self):
        self.write("package.json", json.dumps({"devDependencies": {"cypress": "^16", "@playwright/test": "^1"}}))
        self.write("pnpm-lock.yaml", "lockfileVersion: '9.0'\npackages:\n  cypress@16.5.0:\n    resolution: {}\n")
        self.write("web/package.json", json.dumps({"devDependencies": {"@playwright/test": "^1"}}))
        self.write("web/yarn.lock", '"@playwright/test@^1.65.0":\n  version "1.65.2"\n  resolved "x"\n')
        npm = ds.npm_versions(self.root, ds.walk(self.root)[0])
        self.assertEqual(npm["cypress"], ("16.5.0", "pnpm-lock.yaml"))
        self.assertEqual(npm["@playwright/test"], ("1.65.2", "web/yarn.lock"))

    def test_k6_scripts_and_playwright_test_agents(self):
        self.write("load/checkout.ts", "import http from 'k6/http';\nexport default function () {}\n")
        self.write("playwright.config.ts", "")
        self.write(".claude/agents/playwright-test-healer.md", "")
        facts = ds.detect(self.root)
        self.assertEqual(facts["frameworks"]["k6"]["scripts"], ["load/checkout.ts"])
        self.assertTrue(facts["frameworks"]["playwright"]["test_agents"])

    def test_skips_node_modules(self):
        self.write("node_modules/cypress/cypress.config.ts", "")
        self.assertNotIn("cypress", ds.detect(self.root)["frameworks"])


class PythonAndJvmStackTest(RepoTest):
    def test_python_selenium_locust_and_pytest(self):
        self.write("requirements-test.txt", "selenium==4.54.0\nrequests>=2.34\n")
        self.write("pyproject.toml", '[project]\nname = "library-loans"\n\n[tool.poetry.group.test.dependencies]\npytest = "^9.2"\n')
        self.write("uv.lock", 'version = 1\n\n[[package]]\nname = "locust"\nversion = "2.43.1"\n')
        self.write("perf/locustfile.py", "from locust import HttpUser, task\n")
        self.write("tests/conftest.py")
        facts = ds.detect(self.root)
        self.assertEqual(facts["project"]["name"], "library-loans")
        self.assertEqual(facts["frameworks"]["selenium"]["bindings"]["python"]["version"], "==4.54.0")
        self.assertEqual(facts["frameworks"]["locust"]["version"], "2.43.1")
        self.assertEqual(facts["frameworks"]["locust"]["scripts"], ["perf/locustfile.py"])
        self.assertEqual(facts["unit_runners"]["pytest"], "^9.2")
        self.assertEqual(facts["extras"]["requests"], ">=2.34")

    def test_maven_property_versions_and_gradle(self):
        self.write("pom.xml", """<project>
  <artifactId>shop-e2e</artifactId>
  <properties><selenium.version>4.54.0</selenium.version></properties>
  <dependencyManagement><dependencies><dependency>
    <groupId>org.junit</groupId><artifactId>junit-bom</artifactId><version>6.1.3</version>
  </dependency></dependencies></dependencyManagement>
  <dependencies><dependency>
    <groupId>org.seleniumhq.selenium</groupId><artifactId>selenium-java</artifactId>
    <version>${selenium.version}</version>
  </dependency></dependencies>
</project>""")
        self.write("api/build.gradle.kts", 'dependencies { testImplementation("io.rest-assured:rest-assured:6.0.0") }\n')
        facts = ds.detect(self.root)
        self.assertEqual(facts["project"]["name"], "shop-e2e")
        self.assertEqual(facts["frameworks"]["selenium"]["bindings"]["java"]["version"], "4.54.0")
        self.assertEqual(facts["unit_runners"]["junit-bom"], "6.1.3")
        self.assertEqual(facts["extras"]["rest-assured"], "6.0.0")


class SafetyAndHintsTest(RepoTest):
    def test_env_files_are_listed_by_name_only(self):
        self.write(".env", "API_TOKEN=super-secret-value\n")
        self.write("cypress.env.json", '{"password": "another-secret"}')
        out = json.dumps(ds.detect(self.root))
        self.assertIn('".env"', out)
        self.assertIn("cypress.env.json", out)
        self.assertNotIn("super-secret-value", out)
        self.assertNotIn("another-secret", out)

    def test_tracker_hint_from_git_remote(self):
        cases = {
            "git@github.com:acme/shop.git": ("GitHub Issues", "acme/shop"),
            "https://github.com/acme/shop": ("GitHub Issues", "acme/shop"),
            "https://gitlab.com/acme/web/shop.git": ("GitLab", "acme/web/shop"),
            "https://dev.azure.com/acme/Shop/_git/shop": ("Azure DevOps", "acme/Shop"),
        }
        for url, (name, project) in cases.items():
            with self.subTest(url=url):
                self.write(".git/config", f'[core]\n\tbare = false\n[remote "origin"]\n\turl = {url}\n')
                hint = ds.tracker_hint(self.root)
                self.assertEqual((hint["name"], hint["project"]), (name, project))

    def test_no_remote_means_no_hint(self):
        self.assertIsNone(ds.tracker_hint(self.root))

    def test_cli_prints_json_and_rejects_a_missing_dir(self):
        self.write("cypress.config.js", "")
        ok = subprocess.run([sys.executable, str(SCRIPT), str(self.root)], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("cypress", json.loads(ok.stdout)["frameworks"])
        bad = subprocess.run([sys.executable, str(SCRIPT), str(self.root / "nope")], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
