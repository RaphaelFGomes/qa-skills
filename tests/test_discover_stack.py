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


WORKFLOW = """\
name: e2e
on: [push]
defaults:
  run:
    working-directory: web
jobs:
  e2e:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        shard: [1, 2]
    steps:
      - uses: actions/checkout@v5
      - name: Run the tests
        run: npx playwright test --shard=${{ matrix.shard }}/2
      - uses: actions/upload-artifact@v5
        if: ${{ !cancelled() }}
        with:
          name: results-${{ matrix.shard }}
          path: |
            web/test-results/
            !web/test-results/**/*.webm
      - uses: actions/upload-artifact@v5
        with: { name: screenshots, path: web/screenshots }
  api:
    runs-on: ubuntu-latest
    steps:
    # steps at the same indentation as the key are valid YAML too
    - name: API tests
      working-directory: api
      run: |
        pytest \\
          --junitxml=reports/junit.xml
    - uses: actions/upload-artifact@v5
      with:
        name: api-results
        path: api/reports
  bundle:
    runs-on: ubuntu-latest
    steps:
      - name: Run and collect
        run: |
          npx playwright test
          mkdir -p out && cp -r test-results out/
      - uses: actions/upload-artifact@v5
        with:
          name: everything
          path: out
  lint:
    runs-on: ubuntu-latest
    steps:
      - run: npx eslint .
      - uses: actions/upload-artifact@v5
        with:
          name: lint-log
          path: lint.txt
"""


class TestResultsTest(RepoTest):
    def found(self):
        return {(f["path"], f["format"]) for f in ds.detect(self.root)["test_results"]["files"]}

    def test_result_files_from_runner_configs_scripts_and_build_defaults(self):
        self.write("web/playwright.config.ts", """export default defineConfig({
  reporter: [['html'], ['json', { outputFile: 'test-results/results.json' }], ['junit', { outputFile: 'junit.xml' }]],
});""")
        self.write("cypress.config.ts", "export default defineConfig({ reporter: 'junit', reporterOptions: { mochaFile: 'results/junit-[hash].xml' } })")
        self.write("vitest.config.ts", "export default { test: { reporters: ['junit', 'json'], outputFile: { junit: './reports/junit.xml', json: './reports/unit.json' } } }")
        self.write("package.json", json.dumps({"scripts": {
            "test:unit": "jest --json --outputFile=jest-results.json",
            "test:net": 'dotnet test --logger "trx;LogFileName=results.trx"',
        }}))
        self.write("api/pyproject.toml", '[tool.pytest.ini_options]\naddopts = "-ra --junitxml=out/junit.xml"\n')
        self.write("pom.xml", "<project><artifactId>parent</artifactId><packaging>pom</packaging></project>")
        self.write("service/pom.xml", """<project><artifactId>service</artifactId>
  <dependencies><dependency><artifactId>junit-jupiter</artifactId></dependency></dependencies>
  <build><plugins><plugin><artifactId>maven-failsafe-plugin</artifactId></plugin></plugins></build>
</project>""")
        self.write("lib/build.gradle.kts", "plugins { kotlin(\"jvm\") }\n")
        self.write("lib/src/test/kotlin/LoanTest.kt")
        self.assertEqual(self.found(), {
            ("web/test-results/results.json", "playwright-json"),
            ("web/junit.xml", "junit-xml"),
            ("results/junit-*.xml", "junit-xml"),
            ("reports/junit.xml", "junit-xml"),
            ("reports/unit.json", "jest-json"),
            ("jest-results.json", "jest-json"),
            ("**/TestResults/*.trx", "trx"),
            ("api/out/junit.xml", "junit-xml"),
            ("service/target/surefire-reports/", "junit-xml"),
            ("service/target/failsafe-reports/", "junit-xml"),
            ("lib/build/test-results/", "junit-xml"),
        })

    def test_paths_built_from_variables_or_outside_the_repo_are_left_out(self):
        self.write("package.json", json.dumps({"scripts": {
            "a": "pytest --junitxml=$RESULTS/junit.xml",
            "b": "pytest --junitxml=/tmp/junit.xml",
            "c": "pytest --junitxml=../elsewhere/junit.xml",
            "d": "go test -json ./... 2>&1 | tee go-test.json",
        }}))
        self.assertEqual(self.found(), {("go-test.json", "go-test-json")})

    def test_github_actions_artifacts_that_keep_the_results(self):
        self.write("web/playwright.config.ts", "export default { reporter: [['json', { outputFile: 'test-results/results.json' }]] }")
        self.write(".github/workflows/e2e.yml", WORKFLOW)
        facts = ds.detect(self.root)["test_results"]
        # The step's own working-directory wins over the workflow default (web).
        self.assertIn({"path": "api/reports/junit.xml", "format": "junit-xml", "source": ".github/workflows/e2e.yml"}, facts["files"])
        artifacts = {a["artifact"]: a for a in facts["ci_artifacts"]}
        self.assertEqual(list(artifacts), ["results-${{ matrix.shard }}", "screenshots", "api-results", "everything", "lint-log"])

        shards = artifacts["results-${{ matrix.shard }}"]
        self.assertEqual((shards["workflow"], shards["job"]), ("e2e.yml", "e2e"))
        self.assertEqual(shards["pattern"], "results-*")
        self.assertEqual(shards["paths"], ["web/test-results/"])  # the ! exclusion is not a path
        self.assertTrue(shards["holds_results"])
        self.assertIn("uploads web/test-results/results.json", shards["evidence"])
        self.assertEqual(shards["runs"], ["playwright test"])

        self.assertFalse(artifacts["screenshots"]["holds_results"])  # flow mapping read; not results
        self.assertIn("uploads api/reports/junit.xml", artifacts["api-results"]["evidence"])
        # Results copied into a folder of other files: known from what the job does, not from the path.
        self.assertTrue(artifacts["everything"]["holds_results"])
        self.assertIn("the job mentions test-results", artifacts["everything"]["evidence"])
        self.assertFalse(artifacts["lint-log"]["holds_results"])
        self.assertNotIn("runs", artifacts["lint-log"])

    def test_a_workflow_without_jobs_or_uploads_gives_nothing(self):
        self.write(".github/workflows/odd.yml", "name: odd\non: push\n")
        self.write(".github/workflows/plain.yml", "jobs:\n  build:\n    steps:\n      - run: make\n")
        self.assertEqual(ds.detect(self.root)["test_results"], {"files": [], "ci_artifacts": []})


if __name__ == "__main__":
    unittest.main()
