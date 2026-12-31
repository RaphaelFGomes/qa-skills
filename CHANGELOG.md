# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `test-failure-triage`: reads the result files a test runner already wrote (JUnit XML, Playwright
  JSON, Jest or Vitest JSON, `go test -json`, .NET TRX), locally or from GitHub Actions runs,
  groups failures that share a cause, measures which tests are flaky across runs, and decides each
  group's cause (probable app bug, test problem, environment, needs investigation) from evidence.
  Writes an offline HTML report with what to do next, and never files bugs or edits tests itself.
- `release-readiness`: checks a requirement, or a release, against the QA Definition of Done,
  using the mindmap, automated and manual results, defects, performance and coverage reports and
  the sign-off, and writes an offline HTML and Markdown report with a traceability matrix. It
  reports the evidence and leaves the release decision to the stakeholder.
- `a11y-audit`: audits pages and UI states for WCAG 2.2 accessibility in a real browser (Chrome
  DevTools, Playwright or Safari MCP), with automated checks, a reflow check at 320 px, an optional
  keyboard walk with real Tab presses and, with Chrome, Lighthouse. Writes an offline HTML report
  that maps every finding to WCAG criteria and lists what a person still has to check, without
  claiming conformance.
- New `.qa-skills.yml` keys: `test_results`, `triage`, `readiness` and `a11y`.
- `docs/qa-process.md`: the end-to-end QA process the skills support, from the requirement to
  sign-off, automation, failure triage, bugs, performance, accessibility and release readiness, with
  who does what, a QA Definition of Ready and Done, and links to the REQ-001 example output of each
  step.
- `examples/`: a demo app (Demo Library) and one requirement (REQ-001) run through all 21 skills,
  with each skill's output, a transcript of each run, a CI workflow that runs the suites, load tests,
  browser measurements and accessibility checks, and a gallery published on GitHub Pages.

### Fixed

- `skill-security-auditor` 1.0.1: run folders and reports no longer reveal local account names or
  machine folders, and `finalize --cleanup` also removes the snapshot paths and the self-audit copy.

### Changed

- README: how to use the skills in other projects, as a plugin for yourself or for a whole team,
  as copied folders, or as your organization's own copy, and how to set up `skill-security-auditor`
  there (reports folder, stricter policy, checks of your own).
- README and the examples gallery: links to a short overview video of the skills, in English and
  Brazilian Portuguese, attached to the v0.2.0 release.
- Plugin description and keywords: failure triage, release readiness and accessibility.
- `qa-setup` discovers where the runners write test results (Playwright, Cypress and Vitest
  reporters, `package.json` scripts, pytest options, Maven and Gradle defaults, CI commands) and
  which GitHub Actions artifacts keep them, for the `test_results` keys. Browser MCP tools also
  suggest `a11y.adapter`.
- `scripts/validate_skills.py` skips files git ignores (`.gitignore`, `.git/info/exclude`), so
  local reports kept in the repo folder no longer fail the banned-terms check.

## [0.2.0] - 2026-12-12

### Added

- `skill-security-auditor`: fail-closed security audit of Agent Skills (folders, archives, Git
  repositories, pasted text) with a binary APPROVED or REJECTED verdict bound to the content hash.
  66 declarative checks in 14 categories, each mapped to catalogue IDs verified in the owners'
  official data (MITRE ATT&CK 20.1, ATLAS 2026.11, CWE 5.0, CAPEC 3.9, OWASP LLM Top 10 2026,
  OWASP Agentic Top 10 2026, OWASP ASVS 5.0, OWASP Top 10 2025, NIST SP 800-53 Rev 5, NIST SSDF
  1.1, NIST AI RMF 1.0, CIS Controls v8.0). Static analysis only, dependency audit against the
  GitHub Advisory Database and the CISA KEV catalogue, a recorded semantic stage with verified
  evidence, a stricter-only policy, self-audit and self-review, and reports in Markdown, HTML and
  JSON in English and Brazilian Portuguese. Its README, check texts and reports are bilingual by
  design (the documented exception to the English-only rule).

### Changed

- Every other skill now passes `skill-security-auditor` (structure, static and dependency stages):
  - The E2E and API skills run Node tools with `npx --no-install`, so a missing tool fails instead
    of being downloaded: in a non-interactive shell, such as an agent's, plain `npx` installs a
    missing package without asking.
  - Greenfield installs pin exact versions: Cypress 16.5.1, Playwright 1.66.0, TypeScript 7.0.2,
    `@types/node` 26.6.12, `@types/k6` 2.4.1 and Locust 2.48.0. The Playwright installs now include
    TypeScript, which the type-check step needs.
  - `bug-report`, `test-suite-export` and `qa-setup` name in their README every host they can
    contact, and what they send there.
  - `perf-ui` shows the MCP server setup for the user to apply, and never changes the agent's MCP
    configuration itself.
- `e2e-playwright` and `api-playwright` target Playwright 1.66: project-level `webServer`, `getByLabel`
  on form-associated custom elements, and the 1.66 behaviour changes (aria snapshots with
  `[required]` and option labels, `locator.waitForFunction` awaiting async predicates, the default
  path of cookies added with a `url`). Suite-wide switches such as `locateOnlyVisible` and
  conditional retries are mirrored from the repo, never turned on by the skills.
- Repository: CI runs the tests on Python 3.9 (ubuntu-24.04) and 3.15 (ubuntu-latest), and the
  skill validator no longer checks links inside test fixtures.

## [0.1.0] - 2026-12-09

### Added

- `test-strategy-mindmap`: requirement → test-strategy mindmap in `.txt`, `.html` and `.mm`.
  - New `[API]` tag for cases best proven below the UI.
  - New `Open questions` branch for gaps found in the requirement.
  - Bundled `render_mindmap.py` validates the text and generates the HTML and `.mm` from it, so
    the three files always match.
  - The legend is drawn inside the image, so it is part of PNG/SVG exports.
  - Branch names `Data mass`, `Outlines`, `Environment` and `Non function requirements` are now
    `Test data`, `Edge cases`, `Environments` and `Non-functional`. The old names are still
    accepted when parsing.
- E2E skills, one per framework, that turn a mindmap, acceptance criteria or a description into
  specs that follow the repo's own conventions, with a default architecture for repos starting
  from zero. Generated specs use only stable APIs of the framework's current release.
  - `e2e-cypress`: Cypress.
  - `e2e-playwright`: Playwright Test (TypeScript).
  - `e2e-selenium`: Selenium WebDriver, with default architectures for Java and Python; other
    bindings follow the repo's existing tests.
  - The three share one set of non-negotiable principles (`references/principles.md`); the
    validator keeps the copies identical.
- `acceptance-criteria`: mindmap → Gherkin acceptance criteria, one declarative scenario per case,
  Scenario Outlines for data-only variations, each case's layer kept as a tag (`@e2e`, `@api`…).
  Writes Markdown plus a wiki-safe plain-text copy generated by a bundled script.
- `business-rule-slide`: business rule → a slide (entry points, conditions, outcomes) as HTML with
  PNG/SVG export, after an ambiguity check and an analysis preview; theme from `slides:`.
- API skills, one per framework, from `[API]` mindmap cases, acceptance criteria, an OpenAPI file or
  a description: contract, CRUD, validation, auth, filters, sorting and pagination. They research
  filter, sort and paging syntax before writing, seed idempotently, and validate contracts with the
  repo's own schema validator.
  - `api-cypress`: Cypress 16, with `cy.env()` / `Cypress.expose()` and one request-command layer.
  - `api-playwright`: Playwright Test `APIRequestContext`, with worker-scoped clients.
  - The two share one set of API principles, kept identical by the validator.
- `coverage-report`: coverage for any stack in one offline HTML report (manager summary, developer
  worklist, appendix). A bundled parser normalises lcov, Cobertura, JaCoCo, Istanbul, coverage.py
  and Go profiles; static mode maps coverage without running tests.
- `risk-prioritization`: ranks coverage gaps by risk with an additive criticality / churn / blast
  radius / defect model, a critical floor, and a manager plus developer HTML pair.
- `test-pyramid`: per-feature test-suite shape (healthy, inverted, hollow, diamond, redundant), rules
  tested only through the UI, skipped tests, and a rebalancing plan in an HTML report.
- `perf-ui`: page-load and flow performance through Chrome DevTools MCP, Playwright MCP or Safari MCP,
  with an honest capability matrix, budgets based on Core Web Vitals, and an HTML report.
- Load-test skills, one per tool: plan, write, run and report API load tests (load, stress, spike,
  soak, scalability) in one HTML report with a plain-language diagnosis. They confirm before every
  run and never touch an environment marked `allow_load_tests: false`.
  - `perf-locust`: Locust 2.x.
  - `perf-k6`: k6 1.x and 2.x, with TypeScript scripts, arrival-rate scenarios and thresholds as SLOs.
  - The two share the report template, the renderer and the results format, kept identical by the
    validator.
- `bug-report`: strict, greppable bug reports filed through an MCP server, a CLI (`gh`, `glab`,
  `az boards`) or copy-paste, after a preview; accepts a failing test as evidence.
- `test-suite-export`: mindmap → step-by-step test cases as CSV and Markdown (bundled
  `mindmap_to_cases.py`), or a suite created in Azure Test Plans or Qase; import files for TestRail,
  Xray and Zephyr Scale.
- `qa-setup`: discovers the stack (frameworks with their installed versions, CI, tracker, OpenAPI
  files) with a bundled script and writes a commented `.qa-skills.yml`.
- Shared `.qa-skills.yml` configuration, conventions doc, skill validator and CI. The validator keeps
  files shared by several skills identical.
