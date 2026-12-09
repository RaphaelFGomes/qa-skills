# Discovery: packages, runners, coverage commands

Build a stack map before running anything: `{package, language, runner, coverage command, artifact,
thresholds, E2E layers}`. Read the repo, do not assume.

## 1. Packages

One manifest at the root means one package. A monorepo shows `workspaces` in the root
`package.json`, `pnpm-workspace.yaml`, `lerna.json`, `turbo.json`, `nx.json`, several `pom.xml`,
`build.gradle*`, `go.mod`, `Cargo.toml`, `pyproject.toml` or `*.csproj`, or `packages/`, `apps/`,
`services/` folders that each hold a manifest. Each manifest with its own tests is a package.

## 2. Command: the repo first

In order: a command in the user's message, `coverage.packages[].command` in `.qa-skills.yml`, the
repo's own script (`test:coverage`, `coverage`, a Makefile target, a CI step), then the table
below. Prefer the repo's script and append only what a machine-readable artifact needs.

Confirm what the script runs. A script named `test:unit` that matches a handful of files measures
a thin slice. Count the test files it matches and lead the report with the real suite.

## 3. Verified command forms

Only forms checked against the tool's own documentation are listed. For anything else, read the
build file and CI config to find the command and the artifact path, and ask when they are not there.

| Runner | Form that writes a machine-readable file | Artifact |
|---|---|---|
| Jest | `jest --coverage --coverageReporters=lcov` (the default reporters already include `json` and `lcov`) | `coverage/lcov.info` |
| Vitest | `vitest run --coverage --coverage.reporter=lcov` | `coverage/lcov.info` |
| nyc | `nyc --reporter=lcov <test command>` | `coverage/lcov.info` |
| c8 | `c8 --reporter=lcov <test command>` | `coverage/lcov.info` |
| Node test runner | `node --test --experimental-test-coverage --test-reporter=lcov --test-reporter-destination=lcov.info` | `lcov.info` |
| pytest with pytest-cov | `pytest --cov --cov-report=json:coverage.json` (also `xml:` and `lcov:`) | the path given |
| coverage.py | `coverage run -m pytest` then `coverage json` | `coverage.json` |
| Go | `go test ./... -coverprofile=cover.out` | `cover.out` |
| Rust | `cargo llvm-cov --lcov --output-path lcov.info` (needs cargo-llvm-cov) | `lcov.info` |
| .NET with coverlet.collector | `dotnet test --collect:"XPlat Code Coverage"` | `TestResults/<guid>/coverage.cobertura.xml` |
| Java with JaCoCo | the project's own Maven or Gradle build; the plugin must be configured to write XML | `jacoco.xml` under the build output |

Notes that change results:

- **Vitest** reports only files imported during the run unless `coverage.include` names the source
  files, so an unset include flatters the number.
- **coverlet.collector** works with the VSTest runner; it is not compatible with the Microsoft
  Testing Platform runner.
- **JaCoCo, SimpleCov, PHPUnit, Karma and others**: read the build file for the report type and
  path rather than trusting a remembered command.

## 4. Thresholds

Read them from the tool's config: Jest `coverageThreshold`, Vitest `test.coverage.thresholds`,
nyc `.nycrc`, coverage.py `fail_under`, JaCoCo rules, coverlet thresholds. A package with no
configured threshold uses `coverage.thresholds.default`, else 80% of lines, labelled as a stated
default. Thresholds are rarely uniform across packages.

## 5. Behavioural layers

Cypress (`cypress.config.*`), Playwright (`playwright.config.*`), Selenium or WebdriverIO
(`wdio.conf.*`), TestCafe, Robot Framework, Cucumber (`*.feature`). They have no percentage. See
[behavioural-coverage.md](behavioural-coverage.md).

## 6. Existing artifacts

Glob for the artifact paths above and note their modification time. Offer fresh or cached.

## 7. When the shell cannot run the suite

Sandboxed shells often cannot reach a database, a broker or the Docker socket that integration
suites need, even when the user runs them fine. Do not fight it: ask the user (or CI) to run the
suite once with a machine-readable reporter, then read the artifact from disk. Probe ports with
`nc`, never `/dev/tcp`, which is a bash feature that silently fails in zsh.
