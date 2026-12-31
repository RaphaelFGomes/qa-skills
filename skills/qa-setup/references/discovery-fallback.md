# Discovery without Python

Use this only when `discover_stack.py` cannot run. Tell the user you discovered by hand. Use Glob
and Grep, skipping `node_modules`, `.git`, `.venv`, `dist`, `build`, `target` and `vendor`.

| Look for | How | Gives |
|---|---|---|
| UI frameworks | Glob `**/cypress.config.*`, `**/playwright.config.*`; Grep `selenium-java` in `pom.xml` / `build.gradle*`, `selenium` in `pyproject.toml` / `requirements*.txt`, `selenium-webdriver` in `package.json`, `Selenium.WebDriver` in `*.csproj` | `e2e.framework`, `e2e.language` |
| Installed versions | Lockfiles first: `package-lock.json` (`"node_modules/<name>"` → `version`), `pnpm-lock.yaml` (`<name>@<version>:`), `yarn.lock` (`version`), `uv.lock` / `poetry.lock` (`name` then `version`), `pom.xml` properties | Version notes in the preview |
| API tests | A Playwright project named for API tests, a `tests/api` or `cypress/api` folder, `cypress-plugin-api` in `package.json` | `api.*` |
| OpenAPI | Glob `**/openapi*.{yaml,yml,json}`, `**/swagger*.{yaml,yml,json}` | `api.openapi` |
| Load tests | Grep `from locust import` in `*.py`; Grep `from 'k6` in `*.js` / `*.ts` | `load.tool`, `load.scripts_dir` |
| Coverage | `@vitest/coverage-*`, `nyc`, `c8`, `pytest-cov`, `jacoco`, `coverlet.collector`; coverage scripts in `package.json` | `coverage.packages[]` |
| CI | `.github/workflows/*.yml`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `Jenkinsfile` | Which commands CI runs |
| Test result files | In the runner configs: Playwright `reporter` entries `['json', { outputFile }]` and `['junit', { outputFile }]`, Cypress `mochaFile` (`[hash]` becomes `*`), Vitest `outputFile`; in `package.json` scripts, pytest `addopts` and CI commands: `--junitxml`, `--outputFile`, `--log-junit`, `--logger trx`, `go test -json > <file>`. Build defaults: `target/surefire-reports/`, `build/test-results/`. Paths are relative to the config's folder, or the step's `working-directory` | `test_results.paths` |
| CI artifacts | `uses: actions/upload-artifact` steps in `.github/workflows/*.yml`: the `name` and `path` under `with`, and whether the path, or what the job copies, holds those result files | `test_results.ci_workflow`, `test_results.ci_artifact` |
| Tracker | `url` under `[remote "origin"]` in `.git/config`: github.com, gitlab.com, dev.azure.com | `tracker.name`, `tracker.project` |
| Base URLs | `baseUrl` / `baseURL` string literals in the framework configs | Candidate `environments[].url` |
| Env files | File names only: `.env*`, `cypress.env*.json`. Never open them | Where secrets live |
