# API test principles — non-negotiable

These rules hold in every repo and every framework. Repo conventions decide *how* a test looks
(folders, naming, client style). These rules decide *what a good API test must do*. If the repo
itself breaks one of them (for example, existing tests only check status codes), do not copy the
violation: follow the rule and mention the existing problem in your report. Only an explicit
instruction from the user overrides a rule here.

This file is shared, word for word, by `api-cypress` and `api-playwright`. The framework idioms
that implement each rule are in the skill's own framework reference.

## 1. Every endpoint, field and status code has a source

- Sources, in order: the repo's API description (OpenAPI or similar) → the route, controller or
  handler source → existing API helpers and tests → documentation the user points to. **Never
  invent an endpoint**, a parameter, a field or a status code. If no source has it, flag it with
  `<!-- REVIEW -->` and ask.
- **Research before writing filter, sort or pagination tests.** For each list endpoint, write down
  from the sources: the filterable fields and the operators each one accepts, the query syntax, the
  sortable fields and the sort syntax, the default order, where nulls go, the pagination
  parameters with their defaults and limits, and the shape of the paging metadata. Many APIs
  silently ignore an unknown parameter, so a test built on a guessed name proves nothing.
- When the description and the source disagree, flag the mismatch and ask which one is right.

## 2. Test data lives outside the spec

Payloads, expected values, filter inputs and expected orders go in a data file, never as literals
scattered through the spec. The spec reads them.

- One data file per spec, next to where the repo keeps its test data.
- Shared values in one block; per-test values keyed by test.
- Setup payloads are stored **fully assembled**, ready to send. The only values setup fills in are
  ids the server generates, such as the id of a parent record created a moment earlier. Never
  mutate imported data: copy it first.
- Expected values come from the seed and the documented rules. When a first run disagrees, find
  out which side is wrong. Never copy a live response into the data file to make a test pass.

## 3. One HTTP layer

Every request a test or its setup sends goes through the API client layer: one method (or command)
per endpoint, where the base URL, the auth header and the content type are wired once.

- Search the client before adding a method, and reuse what is there even under a slightly
  different name. Add a missing method to the matching domain before the test that needs it.
- Specs and setup helpers never call the framework's raw request function.
- Client methods return the response as it is and never fail on an error status, so tests can
  assert on `4xx` and `5xx`. Setup helpers check for success themselves.
- Setup and cleanup helpers take the client (or call its commands). They never build URLs or
  headers of their own.

## 4. Setup is idempotent and everything is cleaned up

- Create the data a spec needs before its tests, through the API or the repo's seed helpers, and
  delete it after them.
- Setup first removes leftovers of an aborted run, found by the spec's unique identifiers. Seeding
  fails loudly; only cleanup tolerates "not found".
- Delete in dependency order: records that point to others go first. Records the API creates as a
  side effect are deleted too.
- Use stable, readable identifiers unique to the spec (for example `API_LOANS_03_BRANCH`). Add a
  run-unique or worker-unique suffix only when specs run in parallel against a shared environment.

## 5. Every test is independent

- A test passes when run alone and in any order.
- Read-only tests (contract, filters, sorting, pagination) may share one seed per spec. A test that
  creates, changes or deletes a record works on a record of its own.
- Never chain tests so that one failure skips the others: a broken sort on one field must not hide
  the results for the rest.
- Scope every list query to the records the spec created (a parent record, the spec-unique
  identifiers, the created ids), so other data in the environment cannot change the result.

## 6. Assert on the body and the contract, not only the status

- Every test asserts the status **and** the body: the fields and values that matter. A `200` with
  the wrong body is a failure.
- **Contract**: check the response against its schema in the API description with the JSON-schema
  validator the repo already has. Without one, assert the required fields and their types with the
  framework's matchers, and propose a validator in the preview; never add one unasked.
- Check the headers the contract defines when they matter to the case: `Content-Type`, `Location`
  on a `201`, caching or rate-limit headers.
- Confirm a create or an update by reading the record back, and a delete by a read that returns
  what the description promises (usually `404`).
- **Errors**: assert the status, the error code or message the description defines, and that
  nothing was saved.
- Prefer descriptive fields (`name`, `code`, `title`) over ids. An id often equals the value you
  sent, so asserting it is close to a tautology; the related record's name only appears when the
  API really resolved it.

## 7. Filters prove exclusion

- The seed holds at least two distinct values (three is better) of every field a test filters on,
  so a filter that does nothing returns rows it should have excluded, and the test fails.
- Assert the exact set of seeded records expected, by name, **and** that every returned row
  carries the filtered value in the field the filter targets, not in a sibling field that happens
  to match under this seed.
- An empty result is a valid expectation only when the seed guarantees zero matches.
- **Numbers**: test every operator the API supports for the field (equal, greater than, greater or
  equal, less than, less or equal…) plus the boundaries: a strict operator at exactly a seeded
  value excludes that record.
- **Dates and times**: seed values far apart (years, not minutes) and filter with ranges that sit
  well between them, so time zones and the run date cannot move a record across a boundary.
  Assert every returned date against the range.
- **Nullable fields**: assert what the description says about nulls; never skip null rows silently.

## 8. Sorting is compared with an expected order

- The seed holds at least three distinct values of every sort field, so the first, middle and last
  positions are all observable. Spread the values so no two fields sort the seed in the same order;
  otherwise a sort on the wrong field still passes.
- Compare the returned order with an expected array from the data file, by deep equality, in both
  directions. Never re-implement the sort in the test (sorting the response and comparing it with
  itself): it misses collation, type and null-placement bugs.
- Take null placement and tie-breaking from the description or the source: databases differ in
  their defaults.
- A field whose seeded values are all equal gets a smoke check only (the parameter is accepted and
  the count is right). Say so in the test title.

## 9. Pagination is checked end to end

With a seed larger than one page: each page respects the page size; the paging metadata (total,
page count, next link) matches the seed; walking every page with an explicit sort returns each
seeded record exactly once; the last page is partial; a page past the end returns what the
description says; invalid paging values (zero, negative, above the maximum) return the documented
error.

## 10. Auth and permissions are tested from both sides

For each protected operation in scope: a request without credentials is rejected (usually `401`),
a role without the permission is rejected (`403`, or `404` when the API hides that the record
exists: use what the description says), and an allowed role succeeds. Roles come from the
requirement and from `roles` in `.qa-skills.yml`; never guess a permission matrix. Confirm that a
rejected write changed nothing.

## 11. Never wait for a fixed time

No fixed sleeps. For asynchronous work (a background job, an event, eventual consistency), poll
the API until the expected state appears, with a timeout and a failure message that says what was
expected.

## 12. No secrets, nothing left behind

- Credentials and tokens come from environment variables or the framework's env config, never
  from the data file, the spec or the chat. Requests that carry a secret are not logged.
- No committed focused or skipped tests (`.only`, `.skip`, `test.fixme`) unless the repo uses them
  with an issue link. No commented-out tests, no debug logging of bodies that may hold personal
  data.
- API tests create and delete data: never point a run at a production environment unless the user
  explicitly says so.

---

## Anti-patterns

| Anti-pattern | Why it fails | Do this |
|---|---|---|
| Asserting only the status, `Array.isArray(body.data)` or `length > 0` | Passes when the endpoint ignores the filter or returns the wrong records | Assert the expected records and the filtered field of every row |
| Asserting a sibling field (the record's id when the filter was on a date) | The seed makes it correlate, so a broken filter still passes | Assert the field the filter targets |
| Asserting the id you filtered by | The foreign key is on the row whatever the API resolved | Assert the related record's name or code |
| One value per filterable field in the seed | Filtering returns everything, so the test passes with the filter ignored | Two distinct values at least, three for sort fields |
| Seed values that sort the same way on every field | A sort on the wrong field still passes | Spread the values so each field gives its own order |
| Sorting the response in the test and comparing it with itself | Re-implements the rule under test and gets collation and nulls wrong | Compare with an expected array from the data file |
| A sort test over two values, or on the count only | Cannot see a swapped middle row or null placement | Three distinct values, full array, both directions |
| A raw request call in a spec or setup file | Auth, headers and base URL are rediscovered per file; coverage is hard to find | Add or reuse a client method |
| Guessed query parameter names | Unknown parameters are often ignored, so the test proves nothing | Read the description or the source first |
| Copying a live response into the expected data | The test then asserts whatever the API does today, bugs included | Derive expectations from the seed and the rules |
| Chaining read-only tests so a failure skips the rest | One bug hides every other result | Independent tests over a shared seed |
| A fixed sleep before checking an asynchronous result | Slow and still flaky | Poll with a timeout |
