# `.qa-skills.yml` keys

Every key every qa skill reads. All keys are optional; unknown keys are ignored, so one file serves
every skill. The two sections below mirror the repo's `docs/configuration.md` word for word (a
test keeps them identical); the mapping at the end is specific to this skill.

## Reference

```yaml
version: 1

project:
  name: Acme Shop                 # used in report headers
  glossary: [SKU, PDP, BOPIS]     # terms kept verbatim: never translated or expanded

paths:
  requirements: docs/requirements # where requirement documents live (helps find them by ID)
  artifacts: docs/qa              # skill outputs, one folder per requirement: docs/qa/<id>/
  reports: docs/qa/reports        # HTML reports from the report and measure skills

environments:                     # ordered; names are used as written
  - name: DEV
    url: https://dev.example.com
    api_url: https://api.dev.example.com
  - name: STAGING
    url: https://staging.example.com
    api_url: https://api.staging.example.com
    allow_load_tests: true        # false: perf-locust and perf-k6 never run against it
default_environment: STAGING

roles:
  default: shopper                # the role used when a case does not name one
  all: [shopper, admin, support]

e2e:                              # e2e-cypress, e2e-playwright, e2e-selenium
  framework: playwright           # the repo's main UI framework: cypress | playwright | selenium
  language: typescript            # typescript | javascript; Selenium also java | python | csharp | …
  specs_dir: tests/e2e
  data_dir: tests/e2e/data        # test data files (Cypress calls this folder "fixtures")
  support_dir: tests/e2e/support  # commands, page objects, fixtures, API helpers
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install playwright test
  typecheck_command: npx --no-install tsc --noEmit
  lint_command: npx --no-install eslint tests/e2e

api:                              # api-cypress, api-playwright
  framework: playwright           # cypress | playwright
  language: typescript            # typescript | javascript
  specs_dir: tests/api
  data_dir: tests/api/data        # Cypress calls this folder "fixtures"
  support_dir: tests/api/support  # API client or commands, setup helpers
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install playwright test --project=api
  typecheck_command: npx --no-install tsc --noEmit
  lint_command: npx --no-install eslint tests/api
  openapi: docs/openapi.json      # the API description, if the repo has one

coverage:                         # coverage-report
  thresholds:
    default: { lines: 80 }        # packages without their own entry
    packages:
      web: { lines: 75, branches: 55 }   # metric -> minimum percent
  packages:                       # one per package or workspace
    - name: web
      path: web
      command: npm run test:coverage     # optional: the repo's own coverage command
      artifact: web/coverage/lcov.info
  e2e_dirs: [tests/e2e]           # where the behavioural (E2E) inventory comes from

risk:                             # risk-prioritization
  weights: { C: 0.30, H: 0.20, B: 0.35, D: 0.15 }   # criticality, churn, blast radius, defects
  critical_globs: ["src/payments/**"]   # criticality 1.0
  low_globs: ["**/generated/**"]        # criticality 0.1
  danger_keywords: [refund, purge]      # replaces the built-in list
  window_days: 90                       # churn window
  defects: { source: tracker, query: "label:bug" }   # tracker | git | none

pyramid:                          # test-pyramid
  counting_unit: case             # case | file
  ideal: { unit: 70, api: 20, e2e: 10 }
  top_heavy_share: 40             # % of E2E above which a feature is top-heavy
  layers: { unit: "...", api: "...", e2e: "..." }   # the layer rules, in the repo's words
  features:                       # name -> globs; critical: true; kind: shared
    - { name: Checkout, critical: true, paths: ["web/src/checkout/**", "e2e/checkout/**"] }
  exclude: ["e2e/pages/**"]       # helper folders, not tests

test_results:                     # test-failure-triage, release-readiness
  paths: [test-results/results.json, "**/junit*.xml"]   # result files or folders (globs)
  ci_workflow: e2e.yml            # GitHub Actions workflow whose runs hold the results
  ci_artifact: test-results       # the artifacts holding the result files: a name, a glob or a list

triage:                           # test-failure-triage
  history: 10                     # past CI runs to read when checking flakiness (1-50)

readiness:                        # release-readiness
  dod:                            # replaces the default checklist, in this order
    - cases-executed
    - specs-green
    - { id: security-review, text: "The security review is recorded", check: manual }
  blocking_severities: [Critical, Major]   # default: the first two of bug_report.severity
  max_evidence_age_days: 14       # older evidence is flagged stale

perf_ui:                          # perf-ui
  adapter: chrome-devtools        # chrome-devtools | playwright | safari
  runs: 5                         # at least 3; the median is reported
  viewport: 1366x768
  throttling: { cpu: 4, network: Fast 4G }   # Chrome DevTools MCP only
  budgets: { lcp: 2500, load: 3000, transfer_kb: [1500, 2500] }  # number = good limit; [good, poor]
  pages: [{ name: Checkout, path: /checkout }]
  flows: [{ name: Apply a coupon, path: /cart, writes_data: false, steps: [] }]

a11y:                             # a11y-audit
  adapter: chrome-devtools        # chrome-devtools | playwright | safari
  level: AA                       # WCAG 2.2 level: A | AA
  viewport: 1280x800
  pages: [{ name: Checkout, path: /checkout }]
  states:                         # a page in a given state: a dialog open, a form showing errors
    - name: Coupon form open
      path: /checkout
      steps: [{ label: Open the coupon form, do: "click the button named 'Have a coupon?'", done: { selector: "#coupon-code" } }]
  keyboard: false                 # true: also walk each page with the Tab key (slower)
  max_tab_stops: 50               # Tab presses per page before the walk stops
  exceptions:                     # accepted issues: shown apart, never counted as fixed
    - { rule: color-contrast, selector: "#promo-banner", page: Checkout, reason: "Brand colours under review", until: 2027-03-31 }

load:                             # perf-locust, perf-k6
  tool: locust                    # locust | k6
  scripts_dir: tests/load         # where the load scripts live
  run_command: locust -f tests/load/locustfile.py
  profiles:                       # defaults per test type; Locust reads users/spawn_rate, k6 reads rate
    load: { users: 50, spawn_rate: 5, rate: 20, duration: 5m }
    stress: { steps: [50, 100, 200, 400], step_duration: 3m }   # users (Locust) or req/s (k6)
  thresholds: { p95_ms: 800, p99_ms: 1500, error_rate_pct: 1, min_rps: null }

security_audit:                   # skill-security-auditor
  reports_dir: docs/qa/reports/skill-audits   # default: <paths.reports>/skill-audits
  policy: .qa/skill-audit-policy.json         # extra policy; it can only be stricter than the bundled one
  offline: false                    # true: never query advisory sources (dependency checks become inconclusive)

slides:                           # business-rule-slide (neutral light theme by default)
  preset: light                   # light | dark
  logo_text: Acme QA              # top-right text label, at most 40 characters
  font: "Inter, 'Segoe UI', sans-serif"   # fonts installed on the viewer's machine
  font_mono: "Menlo, monospace"
  colors:                         # any key listed in the skill's references/themes.md
    accent: "#4338CA"

tracker:                          # bug-report; also risk-prioritization's defect query
  name: GitHub Issues             # GitHub Issues | GitLab | Jira | Azure DevOps | Linear | other
  how: cli                        # mcp | cli | manual
  project: my-org/my-repo         # owner/repo, group/project, Jira key, Azure DevOps project
  organization: https://dev.azure.com/my-org   # Azure DevOps only
  issue_type: Bug
  board: 12                       # Jira board, only for sprint assignment
  team: Web Team                  # Azure DevOps team, only for sprint assignment

bug_report:                       # bug-report
  title_prefix: "[BUG]"           # "" for none
  layers: [FRONT, BACK, INFRA]    # [] drops the layer tag
  modules:                        # optional area tags
    - name: CHECKOUT
      sub: [PAYMENT, SHIPPING]
    - LOGIN
  labels: [bug]                   # applied to every report
  layer_labels: { FRONT: ui, BACK: api }
  severity: [Critical, Major, Minor, Trivial]
  priority: [P1, P2, P3, P4]
  sprint: false                   # true: put the report in the active sprint, where supported
  epics:                          # parent issue per environment name, where supported
    STAGING: PROJ-12

test_management:                  # test-suite-export
  tool: Azure Test Plans          # Azure Test Plans | Qase | TestRail | Xray | Zephyr Scale | other
  how: mcp                        # mcp | cli | manual (cli = API calls through curl)
  project: Web
  suite: ""                       # existing suite to add to; empty creates a new one
  import_format: csv              # csv | md | both
  suite_prefix: "[R1] "
  labels: [regression]
  include: [E2E, API, E2E-COSTLY, MANUAL]   # default: every tag except UNIT
  token_env: QASE_API_TOKEN       # the variable's name, never the token
```

## Keys by skill

| Skill | Keys |
|---|---|
| `test-strategy-mindmap` | `project.glossary`, `paths.artifacts`, `environments[].name`, `e2e.framework`, `api.framework` |
| `e2e-cypress` | `paths.artifacts`, `e2e.*`, `roles.default` |
| `e2e-playwright` | `paths.artifacts`, `e2e.*`, `roles.default` |
| `e2e-selenium` | `paths.artifacts`, `e2e.*`, `roles.default` |
| `acceptance-criteria` | `project.glossary`, `paths.artifacts`, `paths.requirements`, `roles.default` |
| `business-rule-slide` | `project.glossary`, `paths.artifacts`, `paths.reports`, `slides.*` |
| `api-cypress` | `paths.artifacts`, `api.*`, `environments[].api_url`, `default_environment`, `roles` |
| `api-playwright` | `paths.artifacts`, `api.*`, `environments[].api_url`, `default_environment`, `roles` |
| `coverage-report` | `project.name`, `project.glossary`, `paths.reports`, `coverage.*` |
| `risk-prioritization` | `paths.reports`, `risk.*`, `tracker.*` |
| `test-pyramid` | `project.name`, `project.glossary`, `paths.reports`, `pyramid.*` |
| `test-failure-triage` | `project.name`, `project.glossary`, `paths.requirements`, `paths.reports`, `test_results.*`, `triage.*`, `e2e.run_command`, `api.run_command`, `environments[]` |
| `release-readiness` | `project.name`, `project.glossary`, `paths.artifacts`, `paths.reports`, `test_results.*`, `readiness.*`, `tracker.*`, `bug_report.severity`, `test_management.*` |
| `perf-ui` | `paths.reports`, `environments[]`, `default_environment`, `perf_ui.*` |
| `a11y-audit` | `paths.reports`, `environments[]`, `default_environment`, `a11y.*` |
| `perf-locust` | `paths.reports`, `environments[]` (`name`, `api_url`, `allow_load_tests`), `default_environment`, `load.*` |
| `perf-k6` | `paths.reports`, `environments[]` (`name`, `api_url`, `allow_load_tests`), `default_environment`, `load.*` |
| `bug-report` | `tracker.*`, `bug_report.*`, `environments[]`, `default_environment`, `roles`, `paths.requirements`, `paths.artifacts`, `project.glossary` |
| `skill-security-auditor` | `paths.reports`, `security_audit.*` |
| `test-suite-export` | `test_management.*`, `paths.artifacts`, `environments[]`, `roles.default`, `project.glossary` |

## From discovery to keys

What to write for each fact `discover_stack.py` reports. Write a key only when it pins something a
skill would otherwise ask for or could get wrong.

| Fact in the JSON | Write | Leave out |
|---|---|---|
| `project.name` from a manifest | `project.name` | The folder-name fallback, unless the user confirms it |
| `frameworks.cypress` / `playwright` / `selenium` (one of them) | `e2e.framework`; `e2e.language` for Selenium | `specs_dir`, `data_dir`, `support_dir` when they match the framework's defaults (Cypress `cypress/e2e`, `cypress/fixtures`, `cypress/support`; Playwright the config's `testDir`) |
| Two or more UI frameworks | `e2e.framework` = the one the user calls main | — |
| A Playwright project or folder for API tests, or Cypress API specs | `api.framework`, `api.specs_dir` | — |
| `openapi` files | `api.openapi` (the one the user confirms) | — |
| `frameworks.locust` or `frameworks.k6` | `load.tool`, `load.scripts_dir` | Versions |
| `coverage_tools` plus workspaces | `coverage.packages[]` with each package's own coverage script, if `package.json` / the build file has one | Thresholds, unless the repo already enforces some (copy those) |
| `base_url` literals in framework configs | Offer them as `environments[].url` | Loopback URLs as a shared environment's URL |
| `tracker_hint` | `tracker.name`, `tracker.project`; `tracker.how` from what is installed or connected | — |
| `test_results.files` | `test_results.paths`: the custom locations (an `outputFile`, a `mochaFile`, a `--junitxml` path), or every location when several runners write results | A build tool's default folder (`target/surefire-reports/`, `build/test-results/`) when it is the only one: the skills find it |
| `test_results.ci_artifacts`: entries with `holds_results: true`, all in one workflow | `test_results.ci_workflow` (the file name) and `test_results.ci_artifact`: the artifact name, or a list of the names. A name built with `${{ }}` (one artifact per shard): its `pattern`, a glob the skills match at run time | Entries in several workflows: list them in the report and let the skills ask at run time |
| `docs_dirs` containing requirements | `paths.requirements` | `paths.artifacts` and `paths.reports` when the defaults `docs/qa` and `docs/qa/reports` are fine |
| `env_files` | Nothing. Mention them in the report as the place secrets belong, if git-ignored | Their contents, always |
| Browser MCP tools in the session | `perf_ui.adapter` and `a11y.adapter`, only if several are available and the user picks one | — |

Defaults the skills apply on their own, so there is no need to write them: `paths.artifacts:
docs/qa`, `paths.reports: docs/qa/reports`, framework default folders, `perf_ui.runs: 5`, the
neutral `slides` theme, every tag except `UNIT` in `test_management.include`, `triage.history: 10`,
the default `readiness.dod` checklist, `readiness.max_evidence_age_days: 14`, `a11y.level: AA`,
`a11y.keyboard: false`.
