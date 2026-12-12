# api-playwright

Write Playwright Test API tests (no browser) that look like your team wrote them, using the newest
stable Playwright APIs your installed version supports.

```
/qa:api-playwright docs/qa/proj-123/proj-123-mindmap.txt
/qa:api-playwright docs/openapi.json
/qa:api-playwright "a librarian can create, update and delete a book; a member cannot create one"
```

(Installed by copying the folder instead of using the plugin? The command is `/api-playwright`.)

Using Cypress? See [`api-cypress`](../api-cypress). For tests through the UI, see
[`e2e-playwright`](../e2e-playwright).

## What it does

1. **Detects your stack and house style.** It checks the Playwright version you have installed,
   then reads the API specs nearest to the feature, your API client or helpers, and your config.
   It builds a "conventions profile" and shows it to you.
2. **Works out the scope** from one of:
   - a QA mindmap from `test-strategy-mindmap`: every `[API]` case;
   - acceptance criteria (Gherkin): one test per Scenario that hits the API;
   - an OpenAPI file: the operations you pick;
   - an API behaviour described in plain words.
3. **Researches the endpoints.** Before it writes a filter, sort or pagination test, it reads the
   API description and the route or controller source: filterable fields and operators, query
   syntax, sortable fields, default order, paging limits. Anything it can't find is flagged, and
   no test is written on a guess.
4. **Plans** which specs to extend or create, the data file, and the client methods and setup
   helpers to reuse or add. Then it shows you a preview.
5. **Writes** data → client and helpers → specs, after you confirm.
6. **Verifies** with your type-check and lint commands and `playwright test --list`, and runs the
   new specs if you agree. It reports failures as failures and tells a test bug apart from a
   probable API bug.

## What it covers

Contract and status codes, CRUD, validation errors, auth and permissions (no credentials, wrong
role, allowed role), filters, sorting and pagination.

## What every generated spec guarantees

Whatever your conventions look like, these always hold. Full list and reasons in
[references/principles.md](references/principles.md).

- Test data lives in a data file, not in the spec.
- Every HTTP call goes through one API client. Specs never call the raw request function.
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
- No fixed sleeps, no `.only`, `.skip` or `test.fixme`, no secrets, no debug logs.

If your existing tests break one of these (for example, they only check status codes), the skill
does not copy that. It tells you instead.

## Modern Playwright, matched to your version

The skill targets **Playwright 1.66** and uses the modern API when your installed version has it,
and the older equivalent when it doesn't. A few examples:

| It uses | Instead of | Needs |
|---|---|---|
| `request.get<Book>(…)` to type `res.json()` | A cast on every read | 1.63 |
| `failOnStatusCode` and `maxRedirects` on `request.newContext()` | Per-request options | 1.51 · 1.52 |
| `addCookies()` and `cookies()` on the request context | Storage state files only | 1.64 |
| `{ lock: 'name' }` for tests that change a shared record | Serial mode | 1.63 |
| `webServer` on the `api` project, when the API runs from the repo | A server that starts for every run | 1.66 |

It never writes experimental or undocumented APIs. If your version is behind, the report lists what
an upgrade would unlock. It never upgrades anything on its own. Details:
[references/playwright.md](references/playwright.md).

## New to Playwright API tests in this repo?

When there are no API specs yet, the skill offers a default architecture: a dedicated `api`
project, a bearer token per role from environment variables, an `ApiClient` with one class per
domain, setup helpers that take the client, data files next to the specs, and an optional
contract helper. Setup files and the install command are part of the preview, so nothing is
installed before you confirm.

## Configuration (optional)

Everything is discovered from the repo. Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md).

```yaml
api:
  framework: playwright
  language: typescript
  specs_dir: tests/api
  data_dir: tests/api/data
  support_dir: tests/api/support
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install playwright test --project=api
  typecheck_command: npx --no-install tsc --noEmit
  lint_command: npx --no-install eslint tests/api
  openapi: docs/openapi.json
environments:
  - name: STAGING
    api_url: https://api.staging.example.com
roles:
  default: librarian
  all: [librarian, member]
```

The skill reads the `api` keys only when `api.framework` is `playwright` or unset.

## Requirements

- Playwright Test in the repo, or the willingness to add it (the skill asks first). Playwright
  1.66 is tested on Node 22, 24 and 26. API tests need no browser download.
- To run the specs: a reachable API, an environment you are allowed to create and delete data in,
  and the credentials your setup expects (environment variables). The skill never asks you to paste
  secrets into the chat, and never points a data-creating run at production on its own.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Lots of `<!-- REVIEW -->` on filters or status codes | There is no API description and the route source isn't in this repo. Point the skill at the backend repo or an OpenAPI file, or confirm the values in the preview. |
| It suggests `api-cypress` instead | The repo has Cypress and no Playwright. Say you want Playwright added, or use the other skill. |
| Requests go to the wrong path | `baseURL` needs a trailing slash when the API has a base path, and request paths need no leading slash. The reference explains it. |
| A query parameter seems to be added twice on Playwright 1.65 | From 1.65, a string `params` is appended to the URL's query instead of replacing it. Keep the whole query in `params`. |
| A cookie's path lost its final slash after upgrading to 1.66 | Cookies added with a `url` now get the RFC 6265 default path (`/v2`, not `/v2/`). Set `path` explicitly when a test depends on it. |
| Seeded data clashes between parallel workers | Ask it to use a test lock or make identifiers unique per worker. |
| It wants to add a dependency (for example, `ajv`) | It always asks first. Say no and it asserts required fields and types with built-in matchers. |
