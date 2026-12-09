---
name: e2e-selenium
description: Writes Selenium WebDriver UI end-to-end tests that read as native to the target repo, using the newest stable Selenium APIs the repo's installed version supports. Ships modern default architectures for Java (JUnit) and Python (pytest), and mirrors existing tests in any other binding (JavaScript, TypeScript, C#, Ruby, Kotlin). Automates every [E2E] case of a QA mindmap, the scenarios of Gherkin acceptance criteria, or a single scenario described in plain words. Learns the house style from existing tests, keeps data in data files, sets up state through the API, cleans up, uses explicit waits only, uses only locators and endpoints it has actually seen, and asserts on real content. Use when the repo uses Selenium or the user asks for Selenium or WebDriver tests - to automate test cases, write or extend E2E or UI tests, or create page objects and Selenium tests.
argument-hint: "<mindmap | acceptance criteria | requirement ID | scenario description>"
allowed-tools: Read, Glob, Grep
---

# E2E Tests — Selenium

Produces Selenium WebDriver UI tests, plus their data files and any missing page objects, API
helpers or test fixtures. Tests follow the target repo's conventions **and** the non-negotiable
principles in [references/principles.md](references/principles.md). Selenium idioms common to
every binding, and the version notes, are in [references/selenium.md](references/selenium.md).
The default architecture per language is in [references/java.md](references/java.md) and
[references/python.md](references/python.md). Read the principles, `selenium.md` and the file for
the repo's language before planning.

## Ground rules

1. **Preview before writing.** No file is created or edited, and nothing is installed, until the
   user confirms the plan.
2. **Never fabricate.** No test case outside the scope source. No locator, endpoint, env key or
   command you have not seen in the repo or the sources. Unknowns are flagged, not guessed.
3. **Flag guesses** with `<!-- REVIEW -->` in the preview.
4. **English output**: test names, comments, data values meant for humans.
5. **Settings come from**, in order: the user's message → `.qa-skills.yml` → discovery in the
   repo → asking the user.
6. **Precedence**: the user's explicit instruction > the repo's conventions > this skill's
   defaults. The principles file sits above repo conventions: never copy a violation from
   existing tests.
7. **Newest stable APIs, within the installed version.** Prefer the modern API over its older
   equivalent, but only if the repo's installed Selenium binding has it. Never use APIs the
   Selenium docs mark as beta or experimental in generated tests. Never upgrade a dependency
   without asking.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `e2e` keys only when
`e2e.framework` is `selenium` or unset:

```yaml
paths:
  artifacts: docs/qa              # where mindmaps and ACs live: <artifacts>/<slug>/
e2e:
  framework: selenium
  language: java                  # java | python | javascript | typescript | csharp | ruby | kotlin
  specs_dir: src/test/java/com/example/e2e
  data_dir: src/test/resources/e2e
  support_dir: src/test/java/com/example/e2e/support
  run_command: mvn test -Dgroups=e2e
  typecheck_command: mvn -q test-compile
  lint_command: mvn -q spotless:check
roles:
  default: shopper                # role used when a case does not name one
```

Discover anything missing:

- **Binding and language**: `selenium-java` in `pom.xml` or `build.gradle(.kts)` → Java (or
  Kotlin, if the tests are `.kt`); `selenium` in `pyproject.toml`, `requirements*.txt`,
  `setup.cfg` or `Pipfile` → Python; `selenium-webdriver` in `package.json` → JavaScript or
  TypeScript; `Selenium.WebDriver` in a `*.csproj` → C#; `selenium-webdriver` in a `Gemfile` →
  Ruby.
- **Test runner**: JUnit (`junit-jupiter`) or TestNG; pytest or unittest; Mocha, Jest or Vitest;
  NUnit, xUnit or MSTest; RSpec. Also note a BDD layer (Cucumber, pytest-bdd, behave, SpecFlow
  or Reqnroll).
- **Java or Python with no existing UI tests**: greenfield. Confirm with the user, then plan the
  default architecture from the language reference, including setup files and dependencies, in
  the preview.
- **Other bindings**: mirror the existing tests, applying the principles and the binding-neutral
  idioms in [references/selenium.md](references/selenium.md). With no existing tests in that
  binding, tell the user this skill has no default architecture for it, and offer Java or
  Python, or mirroring the closest pattern they point you to.
- **Another UI framework instead** (`cypress.config.*`, `playwright.config.*`): tell the user and
  suggest `e2e-cypress` or `e2e-playwright`. Continue only if they want Selenium added.
- **Installed version**: read the resolved Selenium version (the version in the build file or
  lockfile: `pom.xml` properties, `gradle/libs.versions.toml`, `poetry.lock`, `uv.lock`,
  `requirements*.txt`, `package-lock.json`, `packages.lock.json`). Compare it with the version
  notes in [references/selenium.md](references/selenium.md): use only APIs available in that
  version, and list the newer APIs an upgrade would unlock in the report.
- **Where the browser runs**: local, Selenium Grid or a cloud provider. Look for a remote URL in
  config, env files or CI (`RemoteWebDriver`, `webdriver.Remote`, `SELENIUM_REMOTE_URL`, a Grid
  service in `docker-compose*.yml`). Never hard-code a Grid URL.
- **Paths and scripts**: from existing tests (Glob `**/*Test.java`, `**/*IT.java`,
  `**/test_*.py`, `**/*_test.py`, `**/*.spec.{ts,js}`, `**/*Tests.cs`, `**/*_spec.rb`),
  `conftest.py`, the build file, and the CI config.

## Step 1 — Conventions profile

Read the 2–3 tests nearest to the area you will touch, the page objects and helpers they use, the
driver setup (base class, JUnit extension, pytest fixture), and any testing guide
(`CONTRIBUTING*`, `docs/**/test*`, `**/e2e/**/README*`, `CLAUDE.md`, `AGENTS.md`). Record:

| Aspect | What to capture |
|---|---|
| Layout and naming | Packages or folders, class and file suffixes, how a test pairs with its data |
| Names | Method names, `@DisplayName`, docstrings, numbered titles; tags (`@Tag`, `pytest.mark`) |
| Driver lifecycle | Who creates and quits the driver (base class, extension, fixture), scope, browser options, local vs remote |
| Test data | JSON or YAML files, factories, builders; file shape |
| Setup and cleanup | API client helpers, seed scripts, test-only endpoints; where cleanup runs |
| Auth | API login + session cookie, UI login once per class, saved profile; which roles exist |
| Locators | Test-id attribute; `By` strategies in use; where locators live (page object fields, constants) |
| Abstractions | Page objects, page components, fluent or plain methods; what methods return |
| Waits | Explicit waits and the helper around them; any implicit wait (a problem to report) |
| Assertions | JUnit/AssertJ/Hamcrest, plain `assert`, Chai…; soft assertions |
| BDD layer | Cucumber, pytest-bdd, behave, Reqnroll: Gherkin scenarios map to feature files and steps |
| Verification | Compile/type-check, lint and run commands; how CI selects UI tests |

If there are no tests yet, say so: the profile becomes the default from the language reference.

## Step 2 — Scope

Work out **which** behaviours to automate. The scope source decides; never add cases on your own.

- **QA mindmap** (from `test-strategy-mindmap`): look in `<paths.artifacts>/<slug>/` or the path
  given. Prefer `.txt`, then `.mm` (XML), then `.html` (the `const DATA = {...}` JSON), then an
  image or PDF. In the text format, each level is one tab deeper, and a case is a line under
  `Happy path`, `Edge cases` or `Non-functional` that ends with a tag in brackets:
  - take every `[E2E]` case;
  - ask before including `[E2E-COSTLY]` cases;
  - list `[API]` cases as out of scope (`api-cypress` or `api-playwright` automate them in JS/TS
    repos). List `[UNIT]` and `[MANUAL]` as
    not automated here;
  - each case's `Expected results:` children are what the test must assert;
  - accept older branch names: `Outlines` = Edge cases, `Data mass` = Test data, and an
    untagged mindmap (ask the user to confirm which cases are E2E).
- **Acceptance criteria** (Gherkin): one test per Scenario; a Scenario Outline becomes one
  parameterized test over its Examples. With a BDD layer, scenarios go into feature files instead.
- **A plain description**: that description is the scope. Ask about anything it leaves open
  (role, starting page, expected result).

Then read the requirement and any prototype for **how** each behaviour looks on screen. The
requirement wins on behaviour, the scope source wins on scope. Flag every mismatch.

## Step 3 — Plan

1. **Map cases to test classes or modules.** For each area, in this order: extend an existing
   test that covers the same page and theme → add to one with a matching theme → create a new one
   (named after the theme, not after one case).
2. **Shape the tests.** One user-observable behaviour per test. Collapse cases that differ only
   in data into one parameterized test (`@ParameterizedTest`, `pytest.mark.parametrize`, or the
   runner's equivalent) fed from the data file. Reuse and adapt existing tests first.
3. **Plan the data file.** The shared scope, the fully-assembled seed (the union of what all
   tests need), and per-test scenario values.
4. **Find the hooks you need:**
   - **Locators**: grep the app source for the test-id attribute, roles, names and labels of
     every element you will touch. Not in the repo? Use the most stable locator available, mark
     each with `<!-- REVIEW -->`. Element without any stable hook? Add it to a "test ids the app
     should expose" list.
   - **Setup endpoints**: from existing API helpers, the app's routes, or API docs. Nothing
     found? Mark the seed step `<!-- REVIEW -->` and ask.
   - **Page objects and helpers**: reuse existing ones. Add new page objects or components only
     for pages and widgets the tests touch, with only the methods the tests call.
5. **Pick the APIs.** For each idiom, use the modern form from the references that the installed
   version supports. Note any place where the repo's older pattern and the modern API differ: in
   an existing test, follow the repo; in a new file, use the modern API and say so in the preview.
6. **Check for BiDi-only cases.** A case that can only be proven by stubbing the network,
   capturing console errors or answering a basic-auth prompt needs WebDriver BiDi, which is not
   yet stable (see [references/selenium.md](references/selenium.md)). Flag it `<!-- REVIEW -->`
   and use BiDi only if the user agrees; otherwise list it under "Not automated here". Never
   fall back to CDP.

## Step 4 — Preview and confirm

````
## E2E plan — <ID> - <Title>   (Selenium <installed version>, <language> + <runner>)

### Conventions detected
<the profile, as a short table; note "default" where the repo had nothing>

### Cases → tests
| # | Case (from scope source) | Test class / module | Test | New / Extends |

### Files
| File | New / Edit | What changes |

### Page objects and helpers to add
| Name | Kind | Purpose | File |

### Not automated here
| Case | Tag | Reason / where it belongs |

### Needs your review
- <unknown locators, assumed endpoints, scope mismatches, each with <!-- REVIEW -->>

### Test names
<per class or module: every test name with a one-line summary>
````

For a greenfield setup, add a **Setup** section: the files to create (build file changes, driver
fixture or extension, config, `.gitignore` entries) and the dependencies to add.

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply the
change, show the preview again).

## Step 5 — Write

In this order, so every reference exists before it is used:

1. Setup files and dependencies (greenfield only).
2. Data files.
3. API helpers, page objects and components, fixtures or extensions.
4. Tests.

Edit existing files in place (`Edit`) so diffs stay small. Never reformat code you did not need to
touch.

## Step 6 — Verify

1. Compile or type-check, lint, and collect the tests without running them (for example
   `mvn -q test-compile`, `pytest --collect-only -q`). Use the repo's commands from Step 0. Fix
   what you introduced. Never silence an error with `@SuppressWarnings`, `# type: ignore` or
   `noqa` to get past a check.
2. Ask before running the tests: they need a running app, a browser or Grid, an environment and
   credentials, and can be slow. If the user agrees, run only the new or changed tests. Once they
   pass, offer to run them two more times: a test that passed once has not been shown to be free
   of races.
3. On failure, read the error, the screenshot or page source, and decide: **test bug** (wrong
   locator, wrong wait, wrong data) → fix and run again, up to three rounds; **probable app bug**
   (the app contradicts the requirement) → stop, show the evidence, and suggest filing it with
   `bug-report`. Never weaken an assertion to make a test pass.

## Step 7 — Report

- Files created or changed, with one line each.
- Results of the compile, lint, collect and test runs. Report failures as failures.
- Cases not automated, and why.
- Test ids the app should expose, if any.
- Problems found in existing tests (implicit waits, sleeps), if any.
- Newer Selenium APIs an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`.

## Checklist

- [ ] Every test traces to a case in the scope source; nothing added
- [ ] Repo conventions mirrored; no principle broken, even where existing tests break it
- [ ] Data in data files; seed fully assembled; setup idempotent; everything cleaned up
- [ ] Explicit waits only: no sleeps, no implicit wait mixed with explicit waits
- [ ] Locators by test id, accessible name, label or text; each seen in the repo or flagged `<!-- REVIEW -->`
- [ ] Driver created and quit by the fixture or extension, even when a test fails
- [ ] Assertions on real content; downloads parsed and asserted on content
- [ ] Only stable APIs available in the installed version
- [ ] No disabled or skipped tests, no secrets, no debug printing
- [ ] Compile, lint and collection clean; runs reported honestly
