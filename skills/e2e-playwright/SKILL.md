---
name: e2e-playwright
description: Writes Playwright Test UI end-to-end specs (TypeScript or JavaScript) that read as native to the target repo, using the newest stable Playwright APIs the repo's installed version supports. Automates every [E2E] case of a QA mindmap, the scenarios of Gherkin acceptance criteria, or a single scenario described in plain words. Learns the house style from existing specs, keeps data in data files, sets up state through the API with fixtures, authenticates once with storage state, cleans up, never sleeps, uses only selectors and endpoints it has actually seen, and asserts on real content. Sets up a modern Playwright architecture when the repo has none. Use when the repo uses Playwright or the user asks for Playwright tests - to automate test cases, write or extend E2E or UI tests, or create a Playwright spec.
argument-hint: "<mindmap | acceptance criteria | requirement ID | scenario description>"
allowed-tools: Read, Glob, Grep
---

# E2E Tests — Playwright

Produces Playwright Test UI specs, plus their data files and any missing fixtures, page objects or
helpers. Specs follow the target repo's conventions **and** the non-negotiable principles in
[references/principles.md](references/principles.md). Framework idioms, the default architecture
and the version notes are in [references/playwright.md](references/playwright.md). Read both
before planning.

## Ground rules

1. **Preview before writing.** No file is created or edited, and nothing is installed, until the
   user confirms the plan.
2. **Never fabricate.** No test case outside the scope source. No selector, endpoint, env key or
   command you have not seen in the repo or the sources. Unknowns are flagged, not guessed.
3. **Flag guesses** with `<!-- REVIEW -->` in the preview.
4. **English output**: titles, comments, data values meant for humans.
5. **Settings come from**, in order: the user's message → `.qa-skills.yml` → discovery in the
   repo → asking the user.
6. **Precedence**: the user's explicit instruction > the repo's conventions > this skill's
   defaults. The principles file sits above repo conventions: never copy a violation from
   existing specs.
7. **Newest stable APIs, within the installed version.** Prefer the modern API over its older
   equivalent, but only if the repo's installed Playwright has it. Never use experimental or
   preview APIs in generated specs. Never upgrade a dependency without asking.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `e2e` keys only when
`e2e.framework` is `playwright` or unset:

```yaml
paths:
  artifacts: docs/qa              # where mindmaps and ACs live: <artifacts>/<slug>/
e2e:
  framework: playwright
  language: typescript            # typescript | javascript
  specs_dir: tests/e2e
  data_dir: tests/e2e/data
  support_dir: tests/e2e/support
  run_command: npx --no-install playwright test
  typecheck_command: npx --no-install tsc --noEmit
  lint_command: npx --no-install eslint tests/e2e
roles:
  default: shopper                # role used when a case does not name one
```

Run Node tools with `npx --no-install`: it uses the version the repo installed and fails instead
of downloading a missing tool. Add the flag when a configured command uses plain `npx`.

Discover anything missing:

- **Is this a Playwright repo?** `playwright.config.*` and `@playwright/test` in `package.json`,
  with specs that drive `page`. A Playwright config used only for API tests or component tests
  does not count as UI E2E: say so.
- **Another UI framework instead** (`cypress.config.*`, Selenium, WebdriverIO…): tell the user
  and suggest the matching skill (`e2e-cypress`, `e2e-selenium`). Continue only if they want
  Playwright added next to it.
- **No UI framework at all**: this is a greenfield setup. Confirm with the user, then plan the
  default architecture from [references/playwright.md](references/playwright.md), including the
  setup files and the install command, in the preview.
- **Installed version**: read it from the lockfile (`package-lock.json`, `pnpm-lock.yaml`,
  `yarn.lock`, `bun.lock`) or `node_modules/@playwright/test/package.json`, not only from the
  range in `package.json`. Compare it with the version notes in the reference: use only APIs
  available in that version, and list the newer APIs an upgrade would unlock in the report.
- **Paths, language, scripts**: from `playwright.config.*` (`testDir`, `projects`, `use`),
  existing specs (Glob `**/*.spec.{ts,js}`, `**/*.test.{ts,js}`, excluding `node_modules`),
  `tsconfig*.json`, `package.json` scripts and the CI config.

## Step 1 — Conventions profile

Read the 2–3 specs nearest to the area you will touch, the fixtures and page objects they use,
`playwright.config.*`, and any testing guide (`CONTRIBUTING*`, `docs/**/test*`,
`**/e2e/**/README*`, `CLAUDE.md`, `AGENTS.md`). Record:

| Aspect | What to capture |
|---|---|
| Layout and naming | Folders, numeric prefixes, file suffixes, how a spec pairs with its data |
| Titles | Numbered (`1 - …`)? Plain sentences? `should …`? Tags (`@smoke`) in titles or in `tag`? |
| Test data | JSON data files, factories, inline data; file shape |
| Setup and cleanup | Fixtures with API helpers, `beforeAll` hooks, global setup, seed scripts |
| Auth | Setup project + `storageState`, per-role projects, a login fixture; which roles exist |
| Selectors | `testIdAttribute` in config; role/label usage |
| Abstractions | `test.extend` fixtures (test- or worker-scoped), page objects, `test.step` usage |
| Network | `waitForResponse` style, `page.route` usage |
| Assertions | Web-first `expect`, soft assertions, aria snapshots, visual comparisons |
| BDD layer | `playwright-bdd` or similar: Gherkin scenarios map to feature files and steps |
| Verification | Type-check, lint and run commands; projects used in CI |

If there are no specs yet, say so: the profile becomes the default from the reference.

## Step 2 — Scope

Work out **which** behaviours to automate. The scope source decides; never add cases on your own.

- **QA mindmap** (from `test-strategy-mindmap`): look in `<paths.artifacts>/<slug>/` or the path
  given. Prefer `.txt`, then `.mm` (XML), then `.html` (the `const DATA = {...}` JSON), then an
  image or PDF. In the text format, each level is one tab deeper, and a case is a line under
  `Happy path`, `Edge cases` or `Non-functional` that ends with a tag in brackets:
  - take every `[E2E]` case;
  - ask before including `[E2E-COSTLY]` cases;
  - list `[API]` cases as out of scope and suggest `api-playwright`. List `[UNIT]` and `[MANUAL]` as
    not automated here;
  - each case's `Expected results:` children are what the test must assert;
  - accept older branch names: `Outlines` = Edge cases, `Data mass` = Test data, and an
    untagged mindmap (ask the user to confirm which cases are E2E).
- **Acceptance criteria** (Gherkin): one test per Scenario; a Scenario Outline becomes one
  data-driven test over its Examples.
- **A plain description**: that description is the scope. Ask about anything it leaves open
  (role, starting page, expected result).

Then read the requirement and any prototype for **how** each behaviour looks on screen. The
requirement wins on behaviour, the scope source wins on scope. Flag every mismatch.

## Step 3 — Plan

1. **Map cases to specs.** For each area, in this order: extend an existing spec that covers the
   same page and theme → add to a spec with a matching theme → create a new spec (next free
   number, named after the theme, not after one case).
2. **Shape the tests.** One user-observable behaviour per test. Collapse cases that differ only
   in data into one data-driven test (a loop over the data file's scenarios that declares one
   `test` per row). Reuse and adapt existing tests before adding new ones.
3. **Plan the data file.** The shared scope, the fully-assembled seed (the union of what all
   tests need), and per-test scenario values.
4. **Find the hooks you need:**
   - **Selectors**: grep the app source for the test-id attribute, roles and labels of every
     element you will touch. Not in the repo? Use role/label/text locators and mark each with
     `<!-- REVIEW -->`. Element without any stable hook? Add it to a "test ids the app should
     expose" list.
   - **Setup endpoints**: from existing fixtures and helpers, the app's routes, or API docs.
     Nothing found? Mark the seed step `<!-- REVIEW -->` and ask.
   - **Helpers**: reuse existing fixtures, page objects and helpers. Add new ones only when
     nothing fits, named in the repo's pattern.
5. **Pick the APIs.** For each idiom, use the modern form from the reference that the installed
   version supports. Note any place where the repo's older pattern and the modern API differ: in
   an existing spec, follow the repo; in a new file, use the modern API and say so in the preview.

## Step 4 — Preview and confirm

````
## E2E plan — <ID> - <Title>   (Playwright <installed version>)

### Conventions detected
<the profile, as a short table; note "default" where the repo had nothing>

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |

### Files
| File | New / Edit | What changes |

### Helpers to add
| Name | Kind (fixture, page object, helper) | Purpose | File |

### Not automated here
| Case | Tag | Reason / where it belongs |

### Needs your review
- <unknown selectors, assumed endpoints, scope mismatches, each with <!-- REVIEW -->>

### Test titles
<per spec: describe + every test title with a one-line summary>
````

For a greenfield setup, add a **Setup** section: the files to create (config, auth setup, fixtures
index, `.gitignore` entries, `package.json` scripts) and the install commands.

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply the
change, show the preview again).

## Step 5 — Write

In this order, so every reference exists before it is used:

1. Setup files and dependencies (greenfield only; run the install commands from the preview).
2. Data files.
3. Fixtures, page objects and helpers, registered where the repo registers them (for example,
   added to the `test.extend` call in the fixtures index).
4. Specs.

Edit existing files in place (`Edit`) so diffs stay small. Never reformat code you did not need to
touch.

## Step 6 — Verify

1. Run the type-check and lint commands from Step 0, and `npx --no-install playwright test --list` on the new
   specs to prove they load. Fix what you introduced. Never silence an error with `@ts-ignore` or
   `eslint-disable`.
2. Ask before running the specs: they need a running app, an environment and credentials, and can
   be slow. If the user agrees, run only the new or changed specs, in one project. Once they pass,
   offer `--repeat-each=3`: a test that passed once has not been shown to be free of races.
3. On failure, read the error and the trace, and decide: **test bug** (wrong locator, wrong wait,
   wrong data) → fix and run again, up to three rounds; **probable app bug** (the app contradicts
   the requirement) → stop, show the evidence, and suggest filing it with `bug-report`. Never
   weaken an assertion to make a test pass.

## Step 7 — Report

- Files created or changed, with one line each.
- Results of the type-check, lint, list and test runs. Report failures as failures.
- Cases not automated, and why.
- Test ids the app should expose, if any.
- Newer Playwright APIs an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`.

## Checklist

- [ ] Every test traces to a case in the scope source; nothing added
- [ ] Repo conventions mirrored; no principle broken, even where existing specs break it
- [ ] Data in data files; seed fully assembled; setup idempotent; everything cleaned up
- [ ] No `waitForTimeout`; `waitForResponse` started before the action; routes before navigation
- [ ] Locators by test id, role, label or text; every one seen in the repo or flagged `<!-- REVIEW -->`
- [ ] Web-first assertions on real content; downloads parsed and asserted on content
- [ ] Only stable APIs available in the installed version
- [ ] No `.only` / `.skip` / `test.fixme`, no secrets, no debug logging
- [ ] Type-check and lint clean; runs reported honestly
