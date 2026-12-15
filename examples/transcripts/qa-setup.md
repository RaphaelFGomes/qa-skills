# Transcript: qa-setup

What running the skill looks like inside the Demo Library project (`examples/demo-app/` is the
project root, so paths below are relative to it). The skill ran its discovery script and checked
the output against the files. It asked four questions in one round, showed the file it would write,
took one edit (the project name), and wrote [.qa-skills.yml](../demo-app/.qa-skills.yml) at the
project root. The skill examples before this one ran without that file and asked for what they
needed. From now on, the skills read it.

The project is a folder of the qa-skills repository, not a repository of its own. Two things the
skill looks for are at the top of the qa-skills repository, not in the project folder: the git
remote and the CI workflow (`.github/workflows/examples.yml`). Where the skill read them there,
this transcript says so.

## Prompt

```
/qa:qa-setup
```

## Step 0: settings

- Repo root: the project folder. The prompt gives no path.
- There is no `.qa-skills.yml` in it, so this run writes a new file. There is nothing to update.

## Step 1: discovery

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/discover_stack.py" .
```

Exit code 0, on commit afe98ff (branch phase-2-examples). The output follows. `root` is an
absolute path on this machine, so it is shortened here:

```json
{
  "root": ".../examples/demo-app",
  "truncated": false,
  "project": {
    "name": "demo-library",
    "source": "package.json"
  },
  "existing_config": null,
  "languages": [
    "java",
    "javascript",
    "python",
    "typescript"
  ],
  "package_managers": [
    "maven"
  ],
  "frameworks": {
    "cypress": {
      "configs": [
        "cypress.config.ts"
      ],
      "specs": 13,
      "version": "16.5.1",
      "version_source": "package.json (range)"
    },
    "playwright": {
      "configs": [
        "playwright.config.ts"
      ],
      "specs": 17,
      "version": "1.66.0",
      "version_source": "package.json (range)"
    },
    "selenium": {
      "bindings": {
        "java": {
          "version": "4.54.0",
          "version_source": "selenium-java/pom.xml"
        }
      }
    },
    "locust": {
      "scripts": [
        "tests/load/locustfile.py"
      ]
    },
    "k6": {
      "scripts": [
        "tests/load/k6/api-load.ts",
        "tests/load/k6/profiles.ts"
      ],
      "version": "run `k6 version` (k6 is a binary)",
      "types_version": "2.4.1"
    }
  },
  "unit_runners": {
    "pytest": "present",
    "junit-jupiter": "managed",
    "junit-bom": "6.1.3"
  },
  "coverage_tools": {},
  "extras": {
    "@axe-core/playwright": "4.14.1"
  },
  "ci": [],
  "tracker_hint": null,
  "env_files": [
    ".env.example",
    "cypress.env.example.json"
  ],
  "docs_dirs": [
    "docs/requirements",
    "docs/qa",
    "docs"
  ],
  "openapi": [
    "openapi.json"
  ]
}
```

`truncated` is false, so the whole project was scanned. The skill checked each item against the
files:

| Framework | Version | Config and folders | Tests |
|---|---|---|---|
| Playwright | 1.66.0, an exact pin in `package.json`. The project has no lockfile and no `node_modules` | `playwright.config.ts`: projects `setup`, `chromium` (`testDir: test/e2e`) and `api` (`testDir: test/api`, `default: false`) | 7 E2E specs, 7 API specs |
| Cypress | 16.5.1, an exact pin in `package.json` | `cypress.config.ts` (E2E, `cypress/e2e`), `cypress.api.config.ts` (API, `cypress/api`) | 6 E2E specs, 7 API specs |
| Selenium, Java | 4.54.0 (`selenium-java/pom.xml`) | Maven, JUnit Jupiter from the JUnit BOM 6.1.3 | 7 test classes |
| Selenium, Python | `>=4.54`, a declared range (no lockfile) | `selenium-python/pyproject.toml`, dependency group `e2e`, with pytest `>=9.2` and requests `>=2.34` | 6 test files |
| k6 | Not resolved: k6 is a binary, and qa-setup doesn't need its version, so `k6 version` wasn't run. CI installs 2.4.0. `@types/k6` is 2.4.1 | `tests/load/k6/api-load.ts` and `profiles.ts`, type-checked by `npm run typecheck:k6` | 1 script |
| Locust | Not declared in the project. CI installs 2.48.0 | `tests/load/locustfile.py`, `tests/load/locust.conf` | 1 locustfile |

Where the output and the files disagree, the files win:

- **Selenium Python is missing from `frameworks.selenium`.** `pyproject.toml` lists the group's
  packages on one line (`e2e = ["selenium>=4.54", "pytest>=9.2", "requests>=2.34"]`), and the
  script reads one package per line. The same gap explains `pytest: "present"`, which comes from
  `conftest.py`, and the missing `requests` in `extras`.
- **`cypress.api.config.ts` is missing from Cypress's `configs`.** The script's pattern only matches
  `cypress.config.*`. Its 13 Cypress specs are both suites: 6 E2E and 7 API.
- **Playwright's 17 specs include the 3 unit-test files** in `test/unit/` (`*.test.js`, run by
  Node's test runner). Playwright has 14: 7 E2E and 7 API.
- **The unit tests and their coverage are not in the output.** The unit tests use Node's built-in
  test runner (`npm run test:unit`), and `npm run test:coverage` adds Node's own coverage, which
  writes `coverage/lcov.info` (git-ignored). Neither is a package, so `coverage_tools` is empty and
  `unit_runners` holds only the Selenium suites' runners (pytest, JUnit).
- **`package_managers` shows only Maven.** npm has no lockfile in the project: CI runs
  `npm install`. The Python suite installs its dependency group with `pip install --group e2e`.
- **`ci` is empty and `tracker_hint` is null**, because the project folder has no `.github/` and no
  `.git` of its own. See CI and the tracker hint below.

The rest:

- **Languages**: TypeScript (the Playwright and Cypress suites, the k6 scripts), JavaScript (the
  app and its unit tests), Java and Python (the Selenium suites).
- **Base URLs**: no literal URL in any framework config. Playwright and both Cypress configs read
  `BASE_URL` and `API_URL` from the environment. `README.md` and `server.js` give
  `http://127.0.0.1:3000` as the app's default address. `openapi.json` lists
  `http://localhost:3000` under `servers`.
- **CI**: `.github/workflows/examples.yml`, at the top of the qa-skills repository. Each test job
  starts the app on its own runner. The workflow sets `BASE_URL=http://127.0.0.1:3000` and
  `API_URL=http://127.0.0.1:3000/` for every job (the trailing slash is for Playwright's `api`
  project). The jobs are `app` (unit tests with coverage, then a smoke test), `e2e-playwright`,
  `api-playwright`, `e2e-cypress`, `api-cypress`, `e2e-selenium-python`, `e2e-selenium-java`,
  `perf-locust`, `perf-k6` and `perf-ui`, plus the jobs that publish the results. The Playwright and
  Cypress jobs run the commands of `package.json`'s scripts through `npx --no-install` (the Cypress
  jobs add `--browser chrome`). Credentials are four workflow variables: `DEMO_MEMBER_PASSWORD`,
  `DEMO_LIBRARIAN_PASSWORD`, `API_TOKEN_LIBRARIAN` and `API_TOKEN_MEMBER`. The Cypress jobs pass
  the ones they need on as `CYPRESS_*` variables. Only the names are recorded here.
- **Tracker hint**: `remote "origin"` in the qa-skills repository's `.git/config` is
  `https://github.com/RaphaelFGomes/qa-skills.git`. The script's own `tracker_hint` turns it into
  GitHub Issues, project `RaphaelFGomes/qa-skills`.
- **Session**: no MCP tools for a tracker, a test-management tool or a browser. The session's only
  MCP tools are a memory server and the IDE's diagnostics. `command -v gh` finds nothing.
- **Env files**, by name only, never opened: `.env.example` and `cypress.env.example.json`.
  `.gitignore` ignores the copies that hold real values, `.env` and `cypress.env.json`.
- **Docs**: `docs/requirements/` (REQ-001), and `docs/qa/` with `req-001/`, `bugs/` and `reports/`.
- **OpenAPI**: `openapi.json`, OpenAPI 3.1.0.
- **Roles**: none in any config. The Accounts table in `README.md` lists `member`
  (`member-1` to `member-3@library.test`) and `librarian` (`librarian@library.test`).

## Step 2: facts to keys

| Fact | Key | Decision |
|---|---|---|
| `package.json` name `demo-library` | `project.name` | Proposed. The user changed it in the preview |
| `docs/requirements/` holds REQ-001 | `paths.requirements` | Written |
| `docs/qa/` and `docs/qa/reports/` hold the outputs | `paths.artifacts`, `paths.reports` | Left out: the defaults |
| Playwright, Cypress and Selenium | `e2e.framework` | Asked (question 4) |
| Playwright's `testDir: test/e2e`, with `data/` and `support/` in it | `e2e.specs_dir`, `data_dir`, `support_dir` | Left out: the config and the specs give them |
| Playwright's `api` project and Cypress's API config | `api.framework`, `api.specs_dir` | Framework asked (question 4). `test/api` comes from the config |
| `openapi.json`, the only API description | `api.openapi` | Written |
| k6 and Locust scripts | `load.tool`, `load.scripts_dir` | Tool asked (question 4). `tests/load/k6` is where the k6 scripts are |
| One package, with Node's coverage behind `npm run test:coverage` | `coverage.packages` | Left out: coverage-report finds it, and no threshold is enforced to copy |
| No `base_url` literal. CI's `BASE_URL` and `API_URL` | `environments[]`, `default_environment` | Asked (question 1), with CI's addresses offered first |
| The roles in `README.md` | `roles` | Asked (question 2), with README's roles offered first |
| Git remote on GitHub | `tracker.name`, `tracker.project` | Asked to confirm, with `tracker.how` (question 3) |
| No tracker MCP tools, no `gh` | `tracker.how` | `manual` offered first |
| Env files | none | Named in the report only |
| No browser MCP tools | `perf_ui.adapter` | Left out |
| Versions | none | Left out: discovered on every run |

The CI addresses are loopback URLs. The key reference says a loopback URL is not offered as the URL
of a *shared* environment. CI isn't shared: each job starts its own copy of the app on the runner,
and the tests run next to it, so `127.0.0.1` is the right address there. The skill offered it, and
the answer settled it.

## Step 3: questions

The folders question wasn't needed. `docs/qa` and `docs/qa/reports` are the defaults, and they
already hold the outputs. Its slot went to the framework choice that Step 2 asks for. One round,
four questions:

```
Environments
No environment is configured, and no framework config has a literal URL: Playwright and Cypress read BASE_URL and API_URL. The CI workflow (.github/workflows/examples.yml) starts the app on each job's runner and sets BASE_URL=http://127.0.0.1:3000 and API_URL=http://127.0.0.1:3000/. Which environments do the tests run against, which one is the default, and must any of them never receive load tests or data-writing flows?

1. CI only, load tests allowed (Recommended): one environment, CI, with URL http://127.0.0.1:3000 and API URL http://127.0.0.1:3000/, and it's the default. The app runs in memory on the runner and is thrown away after the job, so load tests and data-writing flows can run there.
2. CI only, no load tests: the same environment with allow_load_tests: false, so perf-k6 and perf-locust never run against it.
3. Not now: leave environments out. Each skill asks for its target when it runs.
4. Type something else
```

```
Roles
No roles are configured. README.md's Accounts table lists two: member (member-1, member-2 and member-3@library.test) and librarian (librarian@library.test: adds, changes and deletes books and members through the API, and doesn't borrow books). Which role does a test case use when it names none, and is that the full list?

1. member by default, of member and librarian (Recommended): REQ-001's borrowing, renewing and returning are a member's actions.
2. librarian by default, of member and librarian
3. Not now: leave roles out. The skills take the role from each requirement, or ask.
4. Type something else
```

```
Tracker
The git remote origin is https://github.com/RaphaelFGomes/qa-skills.git, which means GitHub Issues, project RaphaelFGomes/qa-skills. This session has no MCP tools for a tracker, and the gh CLI isn't installed. Is that where bugs go, and how should the skills reach it?

1. GitHub Issues, RaphaelFGomes/qa-skills, by hand (Recommended): manual. bug-report gives you the title and body to paste and creates nothing. It's the only path open here.
2. GitHub Issues, RaphaelFGomes/qa-skills, through gh: cli. gh must be installed and signed in wherever the skills run.
3. Another tracker: Jira, Linear, Azure DevOps or other. Type its name, the project and how to reach it (MCP, CLI or by hand).
4. Type something else
```

```
Frameworks
The repo has three UI frameworks, two API suites and two load tools. Which ones are the main ones? The e2e, api and load keys apply only to the framework they name. The others still work when you ask for them by name.
- E2E: Playwright 1.66.0 (test/e2e, 7 specs), Cypress 16.5.1 (cypress/e2e, 6 specs), Selenium 4.54 in Java (selenium-java/, 7 test classes) and in Python (selenium-python/, 6 test files)
- API: Playwright's api project (test/api, 7 specs), Cypress with cypress.api.config.ts (cypress/api, 7 specs)
- Load: k6 (tests/load/k6/, TypeScript), Locust (tests/load/locustfile.py)

1. Playwright for E2E and API, k6 for load: all TypeScript. package.json's test:e2e and test:api scripts run Playwright, and typecheck:k6 checks the k6 scripts.
2. Playwright for E2E and API, Locust for load: the locustfile and locust.conf in tests/load/.
3. Cypress for E2E and API, k6 for load: cypress.config.ts and cypress.api.config.ts, run by the cy:run and cy:api:run scripts.
4. Selenium for E2E: type the binding (Java or Python), the API framework and the load tool.
5. Type something else
```

Answers used:

1. `CI only, load tests allowed`. No key records data-writing flows. perf-ui still checks each flow
   when it runs.
2. `member by default, of member and librarian`.
3. `GitHub Issues, RaphaelFGomes/qa-skills, by hand`.
4. `Playwright for E2E and API, k6 for load`. All three are TypeScript.

## Step 4: preview

````
## .qa-skills.yml — new

```yaml
version: 1
project:
  name: demo-library              # discovered: package.json
paths:
  requirements: docs/requirements # discovered: holds REQ-001
environments:
  - name: CI                      # you; the app runs on the CI runner
    url: http://127.0.0.1:3000    # you
    api_url: http://127.0.0.1:3000/ # you
    allow_load_tests: true        # you
default_environment: CI           # you
roles:
  default: member                 # you; README.md lists both roles
  all: [member, librarian]        # you
e2e:
  framework: playwright           # you; Cypress and Selenium also found
api:
  framework: playwright           # you; Cypress also found
  specs_dir: test/api             # discovered: playwright.config.ts, project api
  openapi: openapi.json           # discovered: openapi.json (OpenAPI 3.1.0)
load:
  tool: k6                        # you; Locust also found
  scripts_dir: tests/load/k6      # discovered: tests/load/k6/api-load.ts
tracker:
  name: GitHub Issues             # discovered: git remote origin
  how: manual                     # you; no tracker MCP tools, no gh
  project: RaphaelFGomes/qa-skills # discovered: git remote origin
```

What each skill now knows:
| Skill | Uses |
|---|---|
| test-strategy-mindmap | CI in the Environments branch; Playwright for E2E and API in the Strategy branch |
| acceptance-criteria | Requirements by ID in docs/requirements; member as the actor when a requirement names none |
| e2e-playwright | Playwright as the main UI framework, member as the default role. Folders and commands still come from playwright.config.ts and package.json |
| api-playwright | Playwright for API tests, specs in test/api, openapi.json, CI's API URL as the target, roles member and librarian |
| perf-k6 | k6 as the load tool, scripts in tests/load/k6, target CI (http://127.0.0.1:3000/), load tests allowed |
| perf-ui | CI (http://127.0.0.1:3000) as the default target |
| bug-report | GitHub Issues, RaphaelFGomes/qa-skills, filed by hand; environment CI and its URL; role member, with a flag for any role other than member or librarian; requirements in docs/requirements |
| test-suite-export | CI's URL for the mindmap's CI branch; member in steps that need a role |
| risk-prioritization | The tracker is filed by hand, so it can't be queried: defect history comes from git fix commits, or is left out |
| coverage-report, test-pyramid | demo-library as the project name in their reports |
| e2e-cypress, e2e-selenium | Used when you ask for them. They skip the e2e keys, which name Playwright, and find their own folders. member as the default role |
| api-cypress | Used when you ask for it. It skips the api keys, and uses CI's API URL and the roles |
| perf-locust | Used when you ask for it. It skips the load keys, which name k6; target CI, load tests allowed |
| business-rule-slide, skill-security-auditor | Nothing new: their defaults apply |

Still asked at run time:
- test_management.*: test-suite-export asks which test-management tool to use. Nothing in the repo names one.
- bug_report.modules: bug-report offers the repo's areas as module tags (LOANS, for example), or none. It proposes severity and priority for each report.
- load.profiles, load.thresholds: perf-k6 takes the rate, duration and SLOs from your message (REQ-001's, for example), or offers its defaults for you to confirm.
- perf_ui.adapter: perf-ui looks for a browser MCP server on every run. This session has none, so there is nothing to pin.

Left out on purpose (the skills find these themselves):
- paths.artifacts, paths.reports: the defaults docs/qa and docs/qa/reports, which already hold the outputs.
- The E2E folders, the run and type-check commands, and the language (TypeScript): from playwright.config.ts (testDir test/e2e), the specs, tsconfig.json, package.json and CI.
- coverage.*: one package, whose own npm run test:coverage writes coverage/lcov.info. The repo enforces no threshold to copy.
- Installed versions: discovered again on every run.
- project.glossary: nothing in the repo lists one, and no skill asks for it.
````

```
Settings
Write .qa-skills.yml at the project root as shown?

1. Looks good (Recommended): write it
2. Edit something: say what to change, and the preview comes back with the change
3. Type something else
```

Answer used (typed):

```
Edit something: the project name is Demo Library.
```

The skill set `project.name` to `Demo Library`, with the comment `# you (package.json:
demo-library)`, and updated the row that shows the name. Then it showed the preview again:

````
## .qa-skills.yml — new

```yaml
version: 1
project:
  name: Demo Library              # you (package.json: demo-library)
paths:
  requirements: docs/requirements # discovered: holds REQ-001
environments:
  - name: CI                      # you; the app runs on the CI runner
    url: http://127.0.0.1:3000    # you
    api_url: http://127.0.0.1:3000/ # you
    allow_load_tests: true        # you
default_environment: CI           # you
roles:
  default: member                 # you; README.md lists both roles
  all: [member, librarian]        # you
e2e:
  framework: playwright           # you; Cypress and Selenium also found
api:
  framework: playwright           # you; Cypress also found
  specs_dir: test/api             # discovered: playwright.config.ts, project api
  openapi: openapi.json           # discovered: openapi.json (OpenAPI 3.1.0)
load:
  tool: k6                        # you; Locust also found
  scripts_dir: tests/load/k6      # discovered: tests/load/k6/api-load.ts
tracker:
  name: GitHub Issues             # discovered: git remote origin
  how: manual                     # you; no tracker MCP tools, no gh
  project: RaphaelFGomes/qa-skills # discovered: git remote origin
```

What each skill now knows:
| Skill | Uses |
|---|---|
| test-strategy-mindmap | CI in the Environments branch; Playwright for E2E and API in the Strategy branch |
| acceptance-criteria | Requirements by ID in docs/requirements; member as the actor when a requirement names none |
| e2e-playwright | Playwright as the main UI framework, member as the default role. Folders and commands still come from playwright.config.ts and package.json |
| api-playwright | Playwright for API tests, specs in test/api, openapi.json, CI's API URL as the target, roles member and librarian |
| perf-k6 | k6 as the load tool, scripts in tests/load/k6, target CI (http://127.0.0.1:3000/), load tests allowed |
| perf-ui | CI (http://127.0.0.1:3000) as the default target |
| bug-report | GitHub Issues, RaphaelFGomes/qa-skills, filed by hand; environment CI and its URL; role member, with a flag for any role other than member or librarian; requirements in docs/requirements |
| test-suite-export | CI's URL for the mindmap's CI branch; member in steps that need a role |
| risk-prioritization | The tracker is filed by hand, so it can't be queried: defect history comes from git fix commits, or is left out |
| coverage-report, test-pyramid | Demo Library as the project name in their reports |
| e2e-cypress, e2e-selenium | Used when you ask for them. They skip the e2e keys, which name Playwright, and find their own folders. member as the default role |
| api-cypress | Used when you ask for it. It skips the api keys, and uses CI's API URL and the roles |
| perf-locust | Used when you ask for it. It skips the load keys, which name k6; target CI, load tests allowed |
| business-rule-slide, skill-security-auditor | Nothing new: their defaults apply |

Still asked at run time:
- test_management.*: test-suite-export asks which test-management tool to use. Nothing in the repo names one.
- bug_report.modules: bug-report offers the repo's areas as module tags (LOANS, for example), or none. It proposes severity and priority for each report.
- load.profiles, load.thresholds: perf-k6 takes the rate, duration and SLOs from your message (REQ-001's, for example), or offers its defaults for you to confirm.
- perf_ui.adapter: perf-ui looks for a browser MCP server on every run. This session has none, so there is nothing to pin.

Left out on purpose (the skills find these themselves):
- paths.artifacts, paths.reports: the defaults docs/qa and docs/qa/reports, which already hold the outputs.
- The E2E folders, the run and type-check commands, and the language (TypeScript): from playwright.config.ts (testDir test/e2e), the specs, tsconfig.json, package.json and CI.
- coverage.*: one package, whose own npm run test:coverage writes coverage/lcov.info. The repo enforces no threshold to copy.
- Installed versions: discovered again on every run.
- project.glossary: nothing in the repo lists one, and no skill asks for it.
````

```
Settings
Write .qa-skills.yml at the project root as shown?

1. Looks good (Recommended): write it
2. Edit something: say what to change, and the preview comes back with the change
3. Type something else
```

Answer used: `Looks good`.

## Step 5: write

- The skill wrote the YAML of the second preview to `.qa-skills.yml`, comments included: 27
  lines. It is a new file, so there was nothing to keep or merge.
- A YAML parser reads it back as written: `allow_load_tests` is the boolean `true`, `version` is
  the number 1, and the URLs are plain strings.
- It is not git-ignored: no rule in either `.gitignore` matches it (`git check-ignore` finds
  none), so it can be committed.
- It holds no secret. It doesn't name a variable either, because none of its keys needs one.

## Step 6: report

```
Wrote .qa-skills.yml at the project root (new file, not git-ignored, so it can be committed).

18 values: 6 discovered (paths.requirements, api.specs_dir, api.openapi, load.scripts_dir, tracker.name, tracker.project), 12 from your answers (project.name; the CI environment's name, url, api_url and allow_load_tests; default_environment; roles.default and roles.all; e2e.framework, api.framework and load.tool; tracker.how), none defaulted. Plus version: 1.

No longer asked:
- Which environment to target, its URLs, and whether load tests may run there: perf-k6, perf-locust, perf-ui, api-playwright, api-cypress, bug-report and test-strategy-mindmap.
- The default role: bug-report. acceptance-criteria and test-suite-export write "member" instead of a flagged "the user".
- Where bugs go: bug-report goes straight to the manual path for GitHub Issues, RaphaelFGomes/qa-skills.
- Which suite is the main one: Playwright for E2E and API, k6 for load.

Still open: the test-management tool (test-suite-export), bug-report's module tags, perf-k6's load profiles and thresholds, and perf-ui's browser (no browser MCP server in this session).

Secrets: none in the file. The app reads DEMO_MEMBER_PASSWORD, DEMO_LIBRARIAN_PASSWORD, API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER from the environment, and the test suites read the first three. In CI, the workflow sets them. On a machine, they go in .env (a copy of .env.example) and cypress.env.json (a copy of cypress.env.example.json), both already git-ignored.

A first skill to try: /qa:test-strategy-mindmap on a requirement, or /qa:e2e-playwright for the main UI suite.
```

## Files written

- `.qa-skills.yml`: the settings above, at the project root.

## Not done

- Nothing ran besides the discovery script, `command -v gh` and `git check-ignore`. No test ran,
  nothing was installed, and `k6 version` wasn't run. The versions come from the manifests,
  because the project has no lockfile and no `node_modules`.
- The CI workflow and the git remote were read from the qa-skills repository, because the project
  folder has neither.
- The script's gaps were filled by hand. The script itself is unchanged. The gaps: a dependency
  list on one line (a `[dependency-groups]` entry) isn't read, so the Python Selenium binding was
  missed. `cypress.api.config.ts` doesn't match the config pattern. Node's `*.test.js` files are
  counted as Playwright specs. Node's built-in test runner and coverage aren't reported. Without a
  lockfile, npm isn't listed as a package manager.
- No MCP server was configured, and nothing was created in any tracker.
