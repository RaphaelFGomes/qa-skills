---
name: e2e-cypress
description: Writes Cypress UI end-to-end specs (TypeScript or JavaScript) that read as native to the target repo, using the newest stable Cypress APIs the repo's installed version supports. Automates every [E2E] case of a QA mindmap, the scenarios of Gherkin acceptance criteria, or a single scenario described in plain words. Learns the house style from existing specs, keeps data in fixtures, sets up state through the API with custom commands, caches login with cy.session, cleans up, never sleeps, uses only selectors and endpoints it has actually seen, and asserts on real content. Sets up a modern Cypress architecture when the repo has none. Use when the repo uses Cypress or the user asks for Cypress tests - to automate test cases, write or extend E2E or UI tests, or create a Cypress spec.
argument-hint: "<mindmap | acceptance criteria | requirement ID | scenario description>"
allowed-tools: Read, Glob, Grep
---

# E2E Tests — Cypress

Produces Cypress UI specs, plus their fixtures and any missing custom commands or support files.
Specs follow the target repo's conventions **and** the non-negotiable principles in
[references/principles.md](references/principles.md). Framework idioms, the default architecture
and the version notes are in [references/cypress.md](references/cypress.md). Read both before
planning.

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
   equivalent, but only if the repo's installed Cypress has it. Never use experimental or
   preview features in generated specs. Never upgrade a dependency without asking.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `e2e` keys only when
`e2e.framework` is `cypress` or unset:

```yaml
paths:
  artifacts: docs/qa              # where mindmaps and ACs live: <artifacts>/<slug>/
e2e:
  framework: cypress
  language: typescript            # typescript | javascript
  specs_dir: cypress/e2e
  data_dir: cypress/fixtures/e2e
  support_dir: cypress/support
  run_command: npx --no-install cypress run
  typecheck_command: npx --no-install tsc --noEmit -p cypress/tsconfig.json
  lint_command: npx --no-install eslint cypress
roles:
  default: shopper                # role used when a case does not name one
```

Run Node tools with `npx --no-install`: it uses the version the repo installed and fails instead
of downloading a missing tool. Add the flag when a configured command uses plain `npx`.

Discover anything missing:

- **Is this a Cypress repo?** `cypress.config.*` and `cypress` in `package.json`, with an `e2e`
  block in the config. A config with only `component` testing does not count as UI E2E: say so.
- **Another UI framework instead** (`playwright.config.*`, Selenium, WebdriverIO…): tell the user
  and suggest the matching skill (`e2e-playwright`, `e2e-selenium`). Continue only if they want
  Cypress added next to it.
- **No UI framework at all**: this is a greenfield setup. Confirm with the user, then plan the
  default architecture from [references/cypress.md](references/cypress.md), including the setup
  files and the install command, in the preview.
- **Installed version**: read it from the lockfile (`package-lock.json`, `pnpm-lock.yaml`,
  `yarn.lock`, `bun.lock`) or `node_modules/cypress/package.json`, not only from the range in
  `package.json`. Compare it with the version notes in the reference: use only APIs available in
  that version, and list the newer APIs an upgrade would unlock in the report.
- **Paths, language, scripts**: from `cypress.config.*` (`specPattern`, `fixturesFolder`,
  `supportFile`, `downloadsFolder`), existing specs (Glob `**/*.cy.{ts,js}`, excluding
  `node_modules`), `tsconfig*.json`, `package.json` scripts and the CI config.

## Step 1 — Conventions profile

Read the 2–3 specs nearest to the area you will touch, the support files they use,
`cypress.config.*`, and any testing guide (`CONTRIBUTING*`, `docs/**/test*`,
`**/e2e/**/README*`, `CLAUDE.md`, `AGENTS.md`). Record:

| Aspect | What to capture |
|---|---|
| Layout and naming | Folders, numeric prefixes, file suffixes, how a spec pairs with its fixture |
| Titles | Numbered (`1 - …`)? Plain sentences? `should …`? Tags? |
| Test data | Fixtures, factories, inline data; file shape |
| Setup and cleanup | API commands, `cy.task` seeds, test-only endpoints; where cleanup runs |
| Auth | `cy.session` login command, `cy.origin` for an external identity provider; which roles exist |
| Selectors | Test-id attribute name (`data-cy`, `data-testid`…); role/label usage |
| Abstractions | Custom commands, page objects, app actions; naming patterns; `index.d.ts` typings |
| Network | `cy.intercept` style and alias naming |
| Env and config values | `Cypress.env()` keys, `cypress.env.json`, `CYPRESS_*` variables, or the newer API the reference describes |
| BDD layer | Cucumber preprocessor or similar: Gherkin scenarios map to feature files and step definitions |
| Verification | Type-check, lint and run commands; browsers used in CI |

If there are no specs yet, say so: the profile becomes the default from the reference.

## Step 2 — Scope

Work out **which** behaviours to automate. The scope source decides; never add cases on your own.

- **QA mindmap** (from `test-strategy-mindmap`): look in `<paths.artifacts>/<slug>/` or the path
  given. Prefer `.txt`, then `.mm` (XML), then `.html` (the `const DATA = {...}` JSON), then an
  image or PDF. In the text format, each level is one tab deeper, and a case is a line under
  `Happy path`, `Edge cases` or `Non-functional` that ends with a tag in brackets:
  - take every `[E2E]` case;
  - ask before including `[E2E-COSTLY]` cases;
  - list `[API]` cases as out of scope and suggest `api-cypress`. List `[UNIT]` and `[MANUAL]` as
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
   in data into one data-driven test (a loop over the fixture's scenarios that declares one `it`
   per row). Reuse and adapt existing tests before adding new ones.
3. **Plan the fixture.** The shared scope, the fully-assembled seed (the union of what all tests
   need), and per-test scenario values.
4. **Find the hooks you need:**
   - **Selectors**: grep the app source for the test-id attribute, roles and labels of every
     element you will touch. Not in the repo? Use role/label/text selectors and mark each with
     `<!-- REVIEW -->`. Element without any stable hook? Add it to a "test ids the app should
     expose" list.
   - **Setup endpoints**: from existing commands, the app's routes, or API docs. Nothing found?
     Mark the seed step `<!-- REVIEW -->` and ask.
   - **Helpers**: reuse existing commands and page objects. Add new ones only when nothing fits,
     named in the repo's pattern.
5. **Pick the APIs.** For each idiom, use the modern form from the reference that the installed
   version supports. Note any place where the repo's older pattern and the modern API differ: in
   an existing spec, follow the repo; in a new file, use the modern API and say so in the preview.

## Step 4 — Preview and confirm

````
## E2E plan — <ID> - <Title>   (Cypress <installed version>)

### Conventions detected
<the profile, as a short table; note "default" where the repo had nothing>

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |

### Files
| File | New / Edit | What changes |

### Commands to add
| Name | Purpose | File |

### Not automated here
| Case | Tag | Reason / where it belongs |

### Needs your review
- <unknown selectors, assumed endpoints, scope mismatches, each with <!-- REVIEW -->>

### Test titles
<per spec: describe + every test title with a one-line summary>
````

For a greenfield setup, add a **Setup** section: the files to create (config, tsconfig, support
files, typings, `.gitignore` entries, `package.json` scripts) and the install command.

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply the
change, show the preview again).

## Step 5 — Write

In this order, so every reference exists before it is used:

1. Setup files and dependencies (greenfield only; run the install command from the preview).
2. Fixtures.
3. Commands and page objects, plus their type declarations and registration (a new commands file
   is imported from the support file in the same change).
4. Specs.

Edit existing files in place (`Edit`) so diffs stay small. Never reformat code you did not need to
touch.

## Step 6 — Verify

1. Run the type-check and lint commands from Step 0. Fix what you introduced. Never silence an
   error with `@ts-ignore` or `eslint-disable`.
2. Ask before running the specs: they need a running app, an environment and credentials, and can
   be slow. If the user agrees, run only the new or changed specs (`--spec`). Once they pass,
   offer to run them two more times: a test that passed once has not been shown to be free of
   races.
3. On failure, read the error, the screenshot and the command log, and decide: **test bug** (wrong
   selector, wrong wait, wrong data) → fix and run again, up to three rounds; **probable app bug**
   (the app contradicts the requirement) → stop, show the evidence, and suggest filing it with
   `bug-report`. Never weaken an assertion to make a test pass.

## Step 7 — Report

- Files created or changed, with one line each.
- Results of the type-check, lint and test runs. Report failures as failures.
- Cases not automated, and why.
- Test ids the app should expose, if any.
- Newer Cypress APIs an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`.

## Checklist

- [ ] Every test traces to a case in the scope source; nothing added
- [ ] Repo conventions mirrored; no principle broken, even where existing specs break it
- [ ] Data in fixtures; seed fully assembled; setup idempotent; everything cleaned up
- [ ] No `cy.wait(<ms>)`; intercepts registered before `cy.visit`
- [ ] Every selector and endpoint seen in the repo, or flagged `<!-- REVIEW -->`
- [ ] Assertions on real content; downloads parsed and asserted on content
- [ ] Only stable APIs available in the installed version
- [ ] No `.only` / `.skip`, no secrets, no debug logging
- [ ] Type-check and lint clean; runs reported honestly
