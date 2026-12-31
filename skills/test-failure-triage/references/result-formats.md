# Result formats per runner

The parser reads five formats, detected from the content (see `results-schema.md`). This page
says, for each common runner, how to make it write one of them, where the file usually lands, what
the format shows about retries, and how to re-run a single test when the user approves a re-run.

Always **confirm the location in the project's own config** (the runner config, the `package.json`
scripts, the CI workflow) before relying on a default below. Use Glob to find the real files.

## Quick reference

| Runner | Turn it on | Usual location | Retries visible? |
|---|---|---|---|
| Playwright | `reporter: [['json', { outputFile: 'test-results/results.json' }]]` | wherever `outputFile` points | Yes (JSON) |
| Cypress | `--reporter junit --reporter-options "mochaFile=results/junit-[hash].xml"` | the `mochaFile` folder | No |
| Jest | `jest --json --outputFile=jest-results.json` | the `--outputFile` path | No |
| Vitest | `vitest run --reporter=json --outputFile=vitest-results.json` | the `--outputFile` path | No |
| pytest | `pytest --junitxml=results/junit.xml` | the `--junitxml` path | No |
| Maven Surefire / Failsafe | on by default | `target/surefire-reports/TEST-*.xml`, `target/failsafe-reports/TEST-*.xml` | Yes, with `surefire.rerunFailingTestsCount` |
| Gradle | on by default | `build/test-results/<task>/TEST-*.xml` | Not as attempts (below) |
| Go | `go test -json ./... > go-test.json` | wherever the output was redirected | No |
| .NET (`dotnet test`) | `--logger "trx;LogFileName=results.trx"` | `TestResults/` under each test project | No |

"No" means the file holds the final result only. A test that failed and then passed on retry looks
like a pass, so flakiness shows only when several runs are compared.

## Playwright

- **JSON** (preferred: it keeps retries and projects apart):
  `reporter: [['json', { outputFile: 'test-results/results.json' }]]` in `playwright.config.*`, or
  `PLAYWRIGHT_JSON_OUTPUT_NAME=results.json npx playwright test --reporter=json`. Several reporters
  can run together, for example `[['html'], ['json', { outputFile: '…' }]]`.
- **JUnit**: `['junit', { outputFile: 'results.xml' }]`. Retries are not shown, and when several
  projects write one file the same test appears once per project, which the parser merges and may
  report as flaky. Prefer JSON.
- `playwright-report/` is the HTML report: not readable. Traces, screenshots and videos go to
  `test-results/` (the `outputDir`); the JSON lists them as attachments.
- Re-run one test: `npx playwright test <file>:<line> --project=<name> --retries=0`. Check for
  flakiness: add `--repeat-each=10`. Every test that failed in the last local run:
  `--last-failed`.

## Cypress

- Cypress bundles Mocha's reporters and a JUnit reporter:
  `npx cypress run --reporter junit --reporter-options "mochaFile=results/junit-[hash].xml"`, or the
  same under `reporter` and `reporterOptions` in `cypress.config.*`. One file per spec; `[hash]`
  keeps them apart.
- Retries (`retries: { runMode: 2 }`) are not visible in the JUnit file.
- Screenshots go to `cypress/screenshots/`, videos to `cypress/videos/` by default.
- mochawesome writes JSON in its own shape, which the parser does not read: use the JUnit reporter
  as well.
- Re-run one spec: `npx cypress run --spec <path>`. There is no built-in repeat: run the command
  several times.

## Jest

- `npx jest --json --outputFile=jest-results.json`. JUnit needs the `jest-junit` package.
- `jest.retryTimes(n)` retries are not visible in the JSON.
- A test file that could not run (a syntax error, a missing module) becomes one failed test titled
  `(test file failed to run)`.
- Re-run one test: `npx jest <file> -t "<test name>"`. No built-in repeat.

## Vitest

- `npx vitest run --reporter=json --outputFile=vitest-results.json` (the same shape as Jest's), or
  `--reporter=junit --outputFile=junit.xml`.
- `--retry=<n>` retries are not visible in either file.
- Re-run one test: `npx vitest run <file> -t "<test name>"`.

## pytest

- `pytest --junitxml=results/junit.xml`.
- Re-runs from plugins (`pytest-rerunfailures`) are not read as attempts.
- Re-run one test: `pytest "<file>::<test name>"`. Repeating needs a plugin (`pytest-repeat`:
  `--count=10`); otherwise run the command several times.

## JVM: Maven and Gradle

- **Maven Surefire** (unit tests) writes `target/surefire-reports/TEST-<class>.xml`; **Failsafe**
  (integration tests) writes `target/failsafe-reports/`. With
  `-Dsurefire.rerunFailingTestsCount=2` (or `failsafe.rerunFailingTestsCount`), the XML records
  `flakyFailure`, `flakyError`, `rerunFailure` and `rerunError` elements, which the parser reads as
  attempts.
- **Gradle** writes `build/test-results/test/TEST-<class>.xml` (one folder per test task). When a
  retry plugin writes each attempt as its own test case, the parser merges them into one test with
  several attempts.
- Re-run one test: `mvn test -Dtest='<Class>#<method>'` (Failsafe: `-Dit.test=…`), or
  `./gradlew test --tests '<package>.<Class>.<method>'`.
- TestNG run by Maven or Gradle: read the same Surefire or Gradle XML. TestNG's own
  `testng-results.xml` is not read.

## Go

- `go test -json ./... > go-test.json`. The output must be the `-json` stream, not plain text. A
  JUnit file from `gotestsum --junitfile` also works.
- The stream has no file paths: `file` is empty, and `location` is the `_test.go` file and line
  printed in the output. Build failures become run-level errors.
- Re-run one test: `go test -run '^TestName$' -count=1 ./<package>` (`-count=1` skips the test
  cache). Subtest: `-run '^TestName$/^subtest_name$'`. Repeat: `-count=10`.

## .NET

- `dotnet test --logger "trx;LogFileName=results.trx"`, written to `TestResults/` under each test
  project unless `--results-directory` says otherwise. Works for MSTest, NUnit and xUnit.
- NUnit's own `TestResult.xml` (root element `test-run`) is not read: use the TRX logger.
- Re-run one test: `dotnet test --filter "FullyQualifiedName~<Class>.<Method>"`.

## Other runners

Most runners can write JUnit XML through a reporter or plugin: RSpec (`rspec_junit_formatter`),
PHPUnit (`--log-junit junit.xml`), Robot Framework (`--xunit xunit.xml`), WebdriverIO
(`@wdio/junit-reporter`), Karma (`karma-junit-reporter`). Selenium is a library: its results come
from the runner that drives it (JUnit, TestNG, pytest, NUnit, Mocha).

Anything else: ask the user for the runner's machine-readable output. When there is none,
transcribe the console output by hand (`results-schema.md`, "Writing a run by hand").
