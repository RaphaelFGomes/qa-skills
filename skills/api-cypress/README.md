# api-cypress

Write Cypress API tests (no UI) that look like your team wrote them, using the newest stable
Cypress APIs your installed version supports.

```
/qa:api-cypress docs/qa/proj-123/proj-123-mindmap.txt
/qa:api-cypress docs/openapi.json
/qa:api-cypress "a librarian can create, update and delete a book; a member cannot create one"
```

(Installed by copying the folder instead of using the plugin? The command is `/api-cypress`.)

Using Playwright? See [`api-playwright`](../api-playwright). For tests through the UI, see
[`e2e-cypress`](../e2e-cypress).

## What it does

1. **Detects your stack and house style.** It checks the Cypress version you have installed, then
   reads the API specs nearest to the feature, your custom commands and your config, including
   whether API specs have their own config, spec pattern or folder. It builds a "conventions
   profile" and shows it to you.
2. **Works out the scope** from one of:
   - a QA mindmap from `test-strategy-mindmap`: every `[API]` case;
   - acceptance criteria (Gherkin): one test per Scenario that hits the API;
   - an OpenAPI file: the operations you pick;
   - an API behaviour described in plain words.
3. **Researches the endpoints.** Before it writes a filter, sort or pagination test, it reads the
   API description and the route or controller source: filterable fields and operators, query
   syntax, sortable fields, default order, paging limits. Anything it can't find is flagged, and
   no test is written on a guess.
4. **Plans** which specs to extend or create, the fixture, and the API commands and setup helpers
   to reuse or add. Then it shows you a preview.
5. **Writes** fixtures → commands and helpers → specs, after you confirm.
6. **Verifies** with your type-check and lint commands, and runs the new specs if you agree. It
   reports failures as failures and tells a test bug apart from a probable API bug. Cypress has no
   "list" mode, so the type-check is what proves the specs compile.

## What it covers

Contract and status codes, CRUD, validation errors, auth and permissions (no credentials, wrong
role, allowed role), filters, sorting and pagination.

## What every generated spec guarantees

Whatever your conventions look like, these always hold. Full list and reasons in
[references/principles.md](references/principles.md).

- Test data lives in a fixture file, not in the spec.
- Every HTTP call goes through one set of API commands. Specs never call `cy.request` directly.
- Setup is idempotent: leftovers of an aborted run are removed first, and everything created is
  cleaned up.
- Responses are checked on the body and the contract, not on the status alone. The contract check
  uses a validator your repo already has. If it has none, the preview proposes one and **never
  adds it unasked**.
- Filters prove exclusion: the seed has at least two distinct values per filtered field. Numeric
  filters test every operator and the boundaries. Date filters use wide ranges.
- Sorts are compared with an expected array in both directions, never re-sorted in the test.
- Assertions prefer names to ids.
- Endpoints, parameters and status codes are only ones found in your code or API description.
  Anything else is flagged for review, never invented.
- No fixed sleeps, no `.only` or `.skip`, no secrets, no debug logs.

If your existing tests break one of these (for example, they only check status codes), the skill
does not copy that. It tells you instead.

## Modern Cypress, matched to your version

The skill targets **Cypress 16.5** and uses the modern API when your installed version has it, and
the older equivalent when it doesn't. A few examples:

| It uses | Instead of | Needs |
|---|---|---|
| `cy.env(['apiTokens'])` for secrets | `Cypress.env('apiTokens')` | 15.10 |
| `Cypress.expose('apiUrl')` for public values | `Cypress.env('apiUrl')` | 15.10 |
| `cy.request({ method: 'QUERY', … })` | Not supported: those cases are left out | 15.20 |
| `failOnStatusCode: false` to assert on error responses | The default, which fails the command | any |

It never generates what Cypress 16 removed (`Cypress.env()`, `cy.exec()`; use `cy.task()`), and
never writes experimental APIs. It uses `cypress-plugin-api` (`cy.api`) only if your repo already
has it. If your version is behind, the report lists what an upgrade would unlock. It never upgrades
anything on its own. Details: [references/cypress.md](references/cypress.md).

## New to Cypress API tests in this repo?

When there are no API specs yet, the skill offers a default architecture: a separate
`cypress.api.config.ts`, a bearer token per role read with `cy.env`, one `cy.apiRequest` command
that every endpoint command calls, setup helpers built on those commands, fixtures next to the
specs, and an optional contract helper. Setup files and the install command are part of the
preview, so nothing is installed before you confirm.

## Configuration (optional)

Everything is discovered from the repo. Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md).

```yaml
api:
  framework: cypress
  language: typescript
  specs_dir: cypress/api
  data_dir: cypress/fixtures/api
  support_dir: cypress/support/api
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install cypress run --config-file cypress.api.config.ts
  typecheck_command: npx --no-install tsc --noEmit -p cypress/tsconfig.json
  lint_command: npx --no-install eslint cypress/api
  openapi: docs/openapi.json
environments:
  - name: STAGING
    api_url: https://api.staging.example.com
roles:
  default: librarian
  all: [librarian, member]
```

The skill reads the `api` keys only when `api.framework` is `cypress` or unset.

## Requirements

- Cypress in the repo, or the willingness to add it (the skill asks first). Cypress 16.5 needs
  Node 22, 24 or 26+.
- To run the specs: a reachable API, an environment you are allowed to create and delete data in,
  and the credentials your setup expects (`cypress.env.json` or `CYPRESS_*` variables, git-ignored).
  The skill never asks you to paste secrets into the chat, and never points a data-creating run at
  production on its own.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Lots of `<!-- REVIEW -->` on filters or status codes | There is no API description and the route source isn't in this repo. Point the skill at the backend repo or an OpenAPI file, or confirm the values in the preview. |
| It suggests `api-playwright` instead | The repo has Playwright and no Cypress. Say you want Cypress added, or use the other skill. |
| `Cypress.env is not a function` or similar after upgrading to 16 | `Cypress.env()` was removed. Use `cy.env([...])` for secrets and `Cypress.expose()` for public values. |
| `cy.exec` no longer works | It was removed in 16.0. Run Node-side work in a `cy.task()`. |
| A spec can't import `fs` or a Node-only library | Specs run in the browser. Move that work into a `cy.task()` in `setupNodeEvents`. |
| It wants to add a dependency (for example, `ajv`) | It always asks first. Say no and it asserts required fields and types with chai matchers. |
