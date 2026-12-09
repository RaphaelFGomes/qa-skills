# Evidence from a failing test

A failing automated test from `e2e-cypress`, `e2e-playwright`, `e2e-selenium`, `api-cypress` or
`api-playwright` is good evidence, but only once the failure is a **probable application bug** and
not a broken test. Those skills stop and suggest `bug-report` in exactly that case. Check it again
before you file.

## Is it an app bug?

File a bug when the test's expectation matches the requirement and the app disagrees, and the
failure reproduces. Do **not** file one when:

- the failure is a timeout, a missing selector, or a changed label with no behaviour change: that
  is the test (or the page structure), so fix the test;
- the test never reproduced it (`flaky`): say `Intermittent` and how many runs failed, or ask for
  a re-run;
- the expectation itself is not backed by a requirement or acceptance criterion: ask the user.

## What to collect

Read it from the test run. Never reconstruct it.

| Item | Where it comes from |
|---|---|
| Test file and name | The failing report, or the user's message |
| Run command | The command the user ran, or `e2e.run_command` / `api.run_command` in `.qa-skills.yml` |
| Error message and the failing assertion | The runner's output, trimmed to the relevant lines |
| Environment | The base URL the run used (the framework's config or env file) matched to `environments[]` by URL; if none matches, ask |
| Role | The login or token the test used, matched to `roles.all` |
| Test data | The data files or API helpers the test used |
| Artifacts | See below |

Typical artifact locations, to **confirm in the project's own config** before relying on them:
Playwright writes screenshots, videos and traces to `test-results/` by default; Cypress writes
`cypress/screenshots/` and `cypress/videos/`. Selenium has none by default; ask. Use Glob to find
the real files; list only files that exist.

## Turning it into the report

- **STEPS TO REPRODUCE**: the user-level steps the test performs, in plain language, not code. For
  an API test: the request (method, path, relevant body fields), without credentials.
- **EXPECTED RESULT**: the assertion's intent, with the requirement or AC it traces to.
- **ACTUAL RESULT**: what the runner recorded.
- **EVIDENCE**, one line each:
  - `Failing test: <file> > <test name>; run with: <command>; fails with: <message>`;
  - the artifact files, attached when the tracker path supports it, otherwise named for the user
    to attach;
  - for API tests, a trimmed response (status, error code, the relevant fields).
- **Layer tag**: a failing API test points to `BACK`; a UI test whose API twin passes points to
  `FRONT`. Flag the choice for review.

## Redaction

Run output and traces can hold tokens, cookies, session IDs, `Authorization` headers, emails and
other personal data. Remove or replace them with `<redacted>` in anything that goes into the
report. Trace and video files cannot be edited: warn the user that they may contain such data
before attaching them, and attach only after they agree.
