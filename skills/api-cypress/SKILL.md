---
name: api-cypress
description: Writes Cypress API specs (TypeScript or JavaScript, no UI) that read as native to the target repo, using the newest stable Cypress APIs the repo's installed version supports. Automates every [API] case of a QA mindmap, the scenarios of acceptance criteria, the endpoints of an OpenAPI file, or an API behaviour described in plain words. Covers contract and status codes, CRUD, validation errors, auth and permissions, filters, sorting and pagination. Researches the route or schema before writing filter and sort tests, keeps data in fixtures, sends every call through one set of API commands, seeds idempotently, cleans up, validates the contract with the validator the repo already has, and asserts on bodies, never on status alone. Use when the repo uses Cypress or the user asks for Cypress API tests - to automate API test cases, test REST endpoints with cy.request, or write API tests from a mindmap, acceptance criteria or an OpenAPI file.
argument-hint: "<mindmap | acceptance criteria | OpenAPI file | requirement ID | API behaviour description>"
allowed-tools: Read, Glob, Grep
---

# API Tests — Cypress

Produces Cypress API specs, plus their fixtures and any missing API commands or setup helpers.
Specs follow the target repo's conventions **and** the non-negotiable principles in
[references/principles.md](references/principles.md). Framework idioms, the default architecture
and the version notes are in [references/cypress.md](references/cypress.md). Read both before
planning.

## Ground rules

1. **Preview before writing.** No file is created or edited, and nothing is installed, until the
   user confirms the plan.
2. **Never fabricate.** No test case outside the scope source. No endpoint, parameter, field,
   status code, env key or command you have not seen in the repo or the sources. Unknowns are
   flagged, not guessed.
3. **Flag guesses** with `<!-- REVIEW -->` in the preview.
4. **English output**: titles, comments, data values meant for humans.
5. **Settings come from**, in order: the user's message → `.qa-skills.yml` → discovery in the
   repo → asking the user.
6. **Precedence**: the user's explicit instruction > the repo's conventions > this skill's
   defaults. The principles file sits above repo conventions: never copy a violation from
   existing specs.
7. **Newest stable APIs, within the installed version.** Prefer the modern API over its older
   equivalent, but only if the repo's installed Cypress has it. Never use experimental or
   preview APIs in generated specs. Never upgrade or add a dependency without asking.
8. **No secrets, no production.** Tokens and passwords come from environment variables, never
   from the chat, a data file or a spec. Never aim a run that creates data at production unless
   the user says so explicitly.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `api` keys only when
`api.framework` is `cypress` or unset:

```yaml
paths:
  artifacts: docs/qa              # where mindmaps and ACs live: <artifacts>/<slug>/
environments:
  - name: STAGING
    api_url: https://api.staging.example.com
default_environment: STAGING
roles:
  default: librarian              # role used when a case does not name one
  all: [librarian, member]
api:
  framework: cypress
  language: typescript            # typescript | javascript
  specs_dir: cypress/api
  data_dir: cypress/fixtures/api  # Cypress calls this folder "fixtures"
  support_dir: cypress/support/api
  run_command: npx --no-install cypress run --config-file cypress.api.config.ts
  typecheck_command: npx --no-install tsc --noEmit -p cypress/tsconfig.json
  lint_command: npx --no-install eslint cypress/api
  openapi: docs/openapi.json      # the API description, if the repo has one
```

Run Node tools with `npx --no-install`: it uses the version the repo installed and fails instead
of downloading a missing tool. Add the flag when a configured command uses plain `npx`.

Discover anything missing:

- **Is this a Cypress repo?** `cypress.config.*` and `cypress` in `package.json`. Look for an
  existing API layout: a separate config (`cypress.api.config.*`), a spec pattern or folder such as
  `cypress/api`, specs that call `cy.request` or `cy.api`, and custom commands that wrap them.
  Reuse it. A repo's API specs often live beside its UI specs: follow its convention.
- **Another framework instead** (`playwright.config.*`, Postman, REST Assured, pytest…): tell the
  user and suggest the matching skill (`api-playwright`). Continue only if they want Cypress
  added next to it.
- **No test framework at all**: this is a greenfield setup. Confirm with the user, then plan the
  default architecture from [references/cypress.md](references/cypress.md), including the
  setup files and the install command, in the preview.
- **Installed version**: read it from the lockfile (`package-lock.json`, `pnpm-lock.yaml`,
  `yarn.lock`, `bun.lock`) or `node_modules/cypress/package.json`, not only from the
  range in `package.json`. Compare it with the version notes in the reference: use only APIs
  available in that version, and list the newer APIs an upgrade would unlock in the report.
- **API base URL**: the user's message, then `environments[].api_url` for the chosen environment
  (`default_environment` when none is named), then `baseUrl` or `expose` in the Cypress config, or an env file. Never
  invent one. If several environments exist and none is named, ask.
- **Roles and credentials**: `roles` in `.qa-skills.yml`, the requirement, and the names of the
  keys the repo's existing tests read with `cy.env`. Never ask for a secret value in the chat.
- **API description**: `api.openapi`, else Glob `**/openapi*.{json,yaml,yml}`,
  `**/swagger*.{json,yaml,yml}`, excluding `node_modules`. Note its version (3.0 or 3.1).
- **Schema validator**: `ajv`, `zod`, `joi` or similar in `package.json`, and how existing tests
  use it. Spec code is bundled for the browser, so a validator must work there. None found: see Step 3.
- **Paths, language, scripts**: from `cypress.config.*` (`specPattern`, `supportFile`, `baseUrl`,
  `expose`), existing specs (Glob `**/*.cy.{ts,js}`, `**/*.spec.{ts,js}`, excluding
  `node_modules`), `tsconfig*.json`, `package.json` scripts and the CI config.

## Step 1 — Conventions profile

Read the 2–3 API specs nearest to the area you will touch, the commands or helper layer they use, the
support file, `cypress.config.*`, and any testing guide (`CONTRIBUTING*`, `docs/**/test*`,
`CLAUDE.md`, `AGENTS.md`). Record:

| Aspect | What to capture |
|---|---|
| Layout and naming | Folders, numeric prefixes, file suffixes, how a spec pairs with its data |
| Titles | Numbered (`1 - …`)? Plain sentences? Tags in titles? |
| Test data | JSON fixtures, factories, inline data; file shape; `import` or `cy.fixture` |
| HTTP layer | The custom commands or helper module, one command per endpoint?, naming, where headers and base URL are set |
| Setup and cleanup | `before` and `after` hooks, `cy.task` seeds, seed scripts, identifier conventions |
| Auth | Token or cookie, how roles are chosen, `cy.env` keys, `cy.session` use |
| Assertions | Status only, or bodies too; chai `expect` or `.should()` chains, schema checks |
| Contract | The validator in use and where the schemas come from |
| Config | A dedicated API config or spec pattern? Its `specPattern`, `supportFile`, `expose` keys |
| Verification | Type-check, lint and run commands; projects used in CI |

If there are no API specs yet, say so: the profile becomes the default from the reference.

## Step 2 — Scope

Work out **which** behaviours to automate. The scope source decides; never add cases on your own.

- **QA mindmap** (from `test-strategy-mindmap`): look in `<paths.artifacts>/<slug>/` or the path
  given. Prefer `.txt`, then `.mm` (XML), then `.html` (the `const DATA = {...}` JSON), then an
  image or PDF. In the text format, each level is one tab deeper, and a case is a line under
  `Happy path`, `Edge cases` or `Non-functional` that ends with a tag in brackets:
  - take every `[API]` case;
  - list `[E2E]` cases as out of scope and suggest `e2e-cypress`. List `[UNIT]`, `[MANUAL]` and
    `[E2E-COSTLY]` as not automated here;
  - each case's `Expected results:` children are what the test must assert;
  - accept older branch names: `Outlines` = Edge cases, `Data mass` = Test data, and an untagged
    mindmap (ask the user to confirm which cases are API).
- **Acceptance criteria** (Gherkin): one test per Scenario that exercises the API below the UI; a
  Scenario Outline becomes one data-driven test over its Examples. Ask about scenarios that are
  about the screen.
- **An OpenAPI file**: the scope is the operations the user names, or every operation of a tag or
  path they pick. Ask before covering a whole large description. For each operation, cover: the
  success response and its schema, each documented error status, the documented auth, and, for
  list operations, the documented filters, sorting and pagination.
- **A plain description**: that description is the scope. Ask about anything it leaves open (role,
  endpoint, expected status or body).

Then read the requirement for **how** each behaviour must work. The requirement wins on behaviour,
the scope source wins on scope. Flag every mismatch, including a mismatch between the requirement
and the API description or the route source.

## Step 3 — Research and plan

1. **Research the endpoints.** For every endpoint in scope, read the API description and the route,
   controller or handler source. Write down: method and path; request body and required fields;
   response status codes and body shape; auth and the roles allowed. For every **list** endpoint,
   also write down what [principles](references/principles.md) §1 asks for: filterable fields and
   their operators, query syntax, sortable fields and sort syntax, default order, null placement,
   paging parameters, limits and metadata. Show this table in the preview. Anything you could not
   find is flagged `<!-- REVIEW -->`, and no test is written on a guess.
2. **Map cases to specs.** For each area, in this order: extend an existing spec for the same
   resource and theme → add to a spec with a matching theme → create a new spec (next free number,
   named after the theme: CRUD and validation, search, auth). Keep read-only search tests in a
   different spec from tests that create and delete records.
3. **Shape the tests.** One behaviour per test. Collapse cases that differ only in data into one
   data-driven test (a loop over the fixture's scenarios that declares one `it` per row).
   Numeric filters get every operator plus the boundaries; date filters get wide ranges; sorts get
   both directions over three or more distinct values (principles §7, §8).
4. **Plan the data file.** The shared scope, the fully-assembled seed (the union of what all tests
   need, with at least two distinct values per filterable field and three per sort field), and
   per-test scenario values. Expectations are derived from the seed and the documented rules.
5. **Find the hooks you need:**
   - **API commands**: search the commands for each endpoint; reuse what exists. Add the
     missing ones to the matching domain file, named after the HTTP verb and entity.
   - **Setup endpoints**: from existing helpers, the API description or the routes. Nothing found?
     Mark the seed step `<!-- REVIEW -->` and ask.
   - **Contract check**: use the validator the repo already has. None: assert the required fields
     and types with chai `have.property` and `a('string')`, and **propose** a validator in the preview as an optional
     addition. Never install it unasked.
6. **Pick the APIs.** For each idiom, use the modern form from the reference that the installed
   version supports. In an existing spec follow the repo; in a new file use the modern API and say
   so in the preview.

## Step 4 — Preview and confirm

````
## API plan — <ID> - <Title>   (Cypress <installed version>)

### Conventions detected
<the profile, as a short table; note "default" where the repo had nothing>

### Endpoints researched
| Endpoint | Source | Auth | Filters / sort / paging (list endpoints) | Gaps |

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |

### Files
| File | New / Edit | What changes |

### Commands and helpers to add
| Name | Kind (API command, setup helper) | Endpoint | File |

### Not automated here
| Case | Tag | Reason / where it belongs |

### Needs your review
- <unknown endpoints, assumed status codes, scope mismatches, each with <!-- REVIEW -->>

### Proposed (optional)
- <a schema validator or other dependency, never added without your approval>

### Test titles
<per spec: describe + every test title with a one-line summary>
````

For a greenfield setup, add a **Setup** section: the files to create (API config, support file,
commands, `.gitignore` entries, `package.json` scripts) and the install commands.

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply the
change, show the preview again).

## Step 5 — Write

In this order, so every reference exists before it is used:

1. Setup files and dependencies (greenfield only; run the install commands from the preview).
2. Data files.
3. Types, API commands and setup helpers, registered where the repo registers them (a new
   commands file is imported from the support file).
4. Specs.

Edit existing files in place (`Edit`) so diffs stay small. Never reformat code you did not need to
touch.

## Step 6 — Verify

1. Run the type-check and lint commands from Step 0. Cypress has no "list" mode, so the
   type-check, which includes the new specs and commands, is what proves they compile; say so in
   the report. Fix what you introduced. Never silence an error with `@ts-ignore` or
   `eslint-disable`.
2. Ask before running the specs: they need a reachable API, an environment and credentials, and
   they create and delete data. Name the environment you would hit. If the user agrees, run only
   the new or changed specs, with `--spec`. Once they pass, offer to run them a second time:
   tests that depend on leftover data fail on the rerun.
3. On failure, read the error and decide: **test bug** (wrong parameter, wrong expectation, wrong
   data) → fix and run again, up to three rounds; **probable API bug** (the API contradicts the
   description or the requirement) → stop, show the request, the response and the source, and
   suggest filing it with `bug-report`. Never weaken an assertion, and never copy a live response
   into the data file to make a test pass.

## Step 7 — Report

- Files created or changed, with one line each.
- Endpoints covered, and endpoints in the scope source that no source described.
- Results of the type-check, lint, list and test runs. Report failures as failures.
- Cases not automated, and why.
- Anything the existing tests do that breaks the principles (for example, status-only assertions).
- Newer Cypress APIs an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`.

## Checklist

- [ ] Every test traces to a case in the scope source; nothing added
- [ ] Every endpoint, parameter and status code seen in a source, or flagged `<!-- REVIEW -->`
- [ ] Filter, sort and pagination tests built on researched syntax, not guessed names
- [ ] Repo conventions mirrored; no principle broken, even where existing specs break it
- [ ] One set of API commands for every call; specs and setup never call `cy.request`
- [ ] Data in data files; seed fully assembled, two or more values per filtered field; setup idempotent; everything cleaned up
- [ ] Filters prove exclusion; numeric operators and boundaries covered; sorts compared with an expected array
- [ ] Status, body and contract asserted; names preferred to ids; errors assert nothing was saved
- [ ] Auth tested both ways: no credentials, wrong role, allowed role
- [ ] Only stable APIs available in the installed version; no dependency added unasked
- [ ] No `.only` / `.skip`, no fixed sleeps, no secrets, no debug logging
- [ ] Type-check and lint clean; runs reported honestly
