# E2E principles — non-negotiable

These rules hold in every repo and every framework. Repo conventions decide *how* a spec looks
(folders, naming, helper style). These rules decide *what a good spec must do*. If the repo itself
breaks one of them (for example, existing specs sleep for fixed times), do not copy the violation:
follow the rule and mention the existing problem in your report. Only an explicit instruction from
the user overrides a rule here.

This file is shared, word for word, by `e2e-cypress`, `e2e-playwright` and `e2e-selenium`. The
framework idioms that implement each rule are in the skill's own framework reference.

## 1. Test data lives outside the spec

Business data (names, codes, amounts, expected texts, filter values, row counts) goes in a fixture,
data file, or factory, never as literals scattered through the spec. The spec reads it.

- One data file per spec (or per feature), next to where the repo keeps its test data.
- Shared values in one block; per-test values keyed by test.
- Setup payloads are stored **fully assembled**, ready to send. Setup code reads and sends them; it
  does not build them with loops, maps or helper functions.

Why: a reviewer sees the scenario's data in one place, and changing data never means editing test
logic.

## 2. Set up state through the API, not the UI

Create the records a test needs through API calls (or the repo's seed helpers) before the test,
never by clicking through other screens. Only the UI under test is driven through the UI.

- Use the endpoints the app already exposes, or test-only endpoints the team provides. Find them in
  the app source, existing helpers, or the API docs (OpenAPI). **Never invent an endpoint.** If you
  cannot find one, flag it with `<!-- REVIEW -->` and ask.
- Authenticate once per spec (or once per run) using the repo's mechanism: cached sessions, saved
  storage state, an API login that sets the session cookie. Do not type credentials in every test.

## 3. Every test is independent and cleans up after itself

- A test must pass when run alone and in any order.
- Everything a spec creates is deleted at the end of the spec (or of the test, if created per test),
  including downloaded files.
- Setup is idempotent: delete leftovers from an aborted run (ignoring "not found") before creating
  the seed, so a crashed run never breaks the next one.
- Use stable, readable identifiers unique to the spec (for example `E2E_COUPONS_03_TEN`). Add a
  run-unique or worker-unique suffix only when specs run in parallel against a shared environment.

## 4. Never wait for a fixed time

No `cy.wait(5000)`, `page.waitForTimeout(5000)`, `Thread.sleep(5000)`, `time.sleep(5)`. Wait for
something observable:

- a retrying assertion or explicit wait on the DOM (`should(...)`, `await expect(locator)...`,
  `WebDriverWait.until(...)`);
- a network response the page fires, where the framework can observe it (an intercept alias,
  `waitForResponse`, a network event listener);
- a polling condition with a timeout, when nothing else is available.

## 5. Stable selectors, never invented

Priority: the repo's test-id attribute (`data-testid`, `data-cy`, `data-test`) → accessible role
and name → label → visible text. Never structural CSS (`div > span:nth-child(3)`), XPath on layout,
or styling classes for business elements. Component library classes are acceptable only when there
is no other hook. A repo that consistently puts role locators before test ids follows this rule
too: mirror its order.

- Find selectors in the app source when it is in the repo (grep the component for the test-id
  attribute or aria labels).
- **Never invent a test id you have not seen.** If the app source is not available, use role, label
  or text locators and flag each one with `<!-- REVIEW -->`. If an element has no stable hook at
  all, list the test ids the app should add, as a suggestion in your report.

## 6. One behaviour per test

- Each test proves one user-observable behaviour, with a title that says which:
  `applies a valid coupon and shows the discounted total`.
- Cases that differ only in data become one data-driven test, not copies.
- Keep tests short. When a body grows long, move the repeated steps into the support layer.
- Prefer extending an existing spec that covers the same page and theme over creating a new file.

## 7. Helpers live in the support layer

Reusable steps go where the repo keeps them: custom commands, page objects, page components, app
actions, fixtures. Spec files contain setup, tests and steps, not helper definitions. When the
repo has no support layer yet, use the default architecture in the skill's framework reference.

## 8. Assert on outcomes, not on the absence of a crash

- Check the values the user cares about: totals, statuses, row contents, message texts.
- **Downloads**: parse the file and assert on its content (headers and row values). A filename
  check alone proves nothing.
- Tables: assert on specific cells or rows, not only on the row count.
- Errors: assert on the message and on the fact that nothing was saved.

## 9. Stub the network only on purpose

E2E tests hit the real backend. Stub a response only to force a state that is hard to reach
otherwise (a 500 error, an empty list, a slow response), and keep the stub in the setup of a
dedicated group of tests, not inside a test body.

## 10. Leave nothing behind

No committed focused or skipped tests (`.only`, `.skip`, `xit`, `test.fixme`, `@Disabled`,
`pytest.mark.skip`) unless the repo uses them with an issue link. No commented-out tests, debug
logging or secrets. Credentials and tokens come from environment variables or the framework's env
config.

---

## Common flakiness traps

| Trap | What happens | Do this |
|---|---|---|
| Virtualised lists and dropdowns | Only the first ~5–10 options exist in the DOM, so clicking a later one times out | Pick an option near the top, type to filter if the control supports it, or scroll the list container first |
| Re-opening a virtualised list with a selection | The list scrolls to the selected item; the top items leave the DOM | Scroll the container back to the top before clicking a top item |
| Toasts and snackbars | They disappear before the assertion runs | Assert immediately after the action, or assert on the persistent result instead |
| Animations and transitions | Clicks land on moving elements | Wait for the final state (visible, enabled, stable); disable animations in test config if the app supports it |
| Dates and time zones | Tests pass in one time zone and fail in another or at midnight | Store dates in the data file; set the browser time zone in config; control the clock only when the UI really reads the client clock |
| Download timing | The parser runs before the file is fully written | Wait for the download to complete (download event, or poll until the file exists and its size is stable), then parse once |
| New tabs and windows | The test keeps controlling the old page | Wait for the new tab or window explicitly and switch to it; see the framework reference |
| Stale elements | An element found before a re-render is used after it | Re-locate on every use; prefer lazy locators over stored element handles |
| Shared environment data | Another run or a person changes "your" records | Use spec-unique identifiers; never depend on data you did not create, unless it is reference data guaranteed to exist |
| Listener registered after the request | The wait never matches the initial load | Register intercepts, routes and network listeners before navigating |
