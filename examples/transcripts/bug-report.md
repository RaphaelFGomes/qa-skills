# Transcript: bug-report

What running the skill on a failing CI test looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The E2E suite that
e2e-playwright wrote ran in GitHub Actions, in run
[49188964641](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641) (commit
a0f4fa1, branch phase-2-examples). 26 of 27 tests passed. The WCAG 2.2 AA scan of My loans failed on
every attempt. The skill checked that the app was at fault and not the test, then wrote the report.
No tracker integration was available, so it handed over the text to paste and saved it to
`docs/qa/bugs/on-time-badge-contrast-bug.md`. Nothing was created in any tracker.

## Prompt

```
/qa:bug-report the WCAG scan of My loans fails in CI: color-contrast on the "On time" badge — failing test test/e2e/accessibility/02-wcag-scan.spec.ts, run https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641
```

## Step 0: settings

- No `.qa-skills.yml` in the project.
- Tracker: `git remote get-url origin` gives `https://github.com/RaphaelFGomes/qa-skills.git`, which
  means GitHub Issues, project `RaphaelFGomes/qa-skills`.
- Path: no `tracker.how` is set. No GitHub MCP server's tools are visible in the session, and
  `command -v gh` finds nothing, so there is no CLI to authenticate. The path is **manual**, which
  means no duplicate search and no label check.
- Title tags: the template's defaults (`[BUG]`, layers `FRONT`, `BACK` and `INFRA`). There is no
  module list, so the skill asked (below).
- Environment: "CI", from the message. Its URL is http://127.0.0.1:3000, the address the run used:
  `BASE_URL` in the CI job, which `playwright.config.ts` reads, and
  `Demo Library on http://127.0.0.1:3000 (test mode)` in the app's log. No `environments[]` exists to
  match it against, and nothing was left to ask.
- Role: member. It comes from the test: its `member` fixture signs the browser in as a member
  account it creates. `README.md` lists `member` as a role.
- Severity and priority: the message doesn't give them, so the skill proposes them from its default
  scales and flags them for review.
- Sprint and epic: not configured and not asked for, so they are not requested.

The one question:

```
Module tag
No module list is configured. Which area tag goes after [BUG][FRONT]? The repo shows two areas: Loans (REQ-001's area, and the specs in test/e2e/loans/) and Catalog (src/catalog.js, the Catalog page). The page that fails is "My loans" (page object test/e2e/support/pages/loans-page.ts).

1. LOANS (Recommended): REQ-001's area, which My loans belongs to. Title: [BUG][FRONT][LOANS] …
2. LOANS, sub-module MY-LOANS: adds the page. Title: [BUG][FRONT][LOANS][MY-LOANS] …
3. No module tag. Title: [BUG][FRONT] …
4. Type something else
```

Answer used: `LOANS`.

## Step 1: the facts

### The failing test: an app bug, not a broken test

The skill read the run's `e2e-playwright` artifact: `run.log`, `test-results/results.json`, the
`error-context.md` page snapshot of each attempt, and the axe result stored in each attempt's
`trace.zip`. From the repo it read the spec, its data file, the axe helper
(`test/e2e/support/accessibility.ts`), the fixtures and `playwright.config.ts`.

- **Backed by a requirement.** The test expects no WCAG 2.2 A or AA violations on My loans. REQ-001's
  non-functional section says "Every page works with a keyboard and a screen reader (WCAG 2.2 AA)."
  AC 46 in `docs/qa/req-001/req-001-acceptance-criteria.md` says "Then the scan reports no WCAG 2.2 A
  or AA violations on any of the four pages".
- **Scoped to the requirement.** The scan runs only the rules tagged `wcag2a`, `wcag2aa`, `wcag21a`,
  `wcag21aa` and `wcag22aa`. No best-practice rules are included.
- **A measurement, not a test fault.** There is no timeout, no missing selector and no changed label.
  axe found the badge and measured its computed colours. Its result in the trace says: `Element has
  insufficient color contrast of 4.47 (foreground color: #1a7f37, background color: #e6f4ea, font
  size: 10.2pt (13.6px), font weight: normal). Expected contrast ratio of 4.5:1`.
- **Reproduced.** The first attempt and both retries failed with the same violation. All the other
  scans passed, including My loans with a refusal message on screen. That page has only an overdue
  loan, so it shows no "On time" badge.
- **Confirmed by hand.** The skill recomputed the ratio itself from the CSS colours
  (`.badge` in `public/styles.css` line 51, `--ok` on line 3) with the WCAG relative luminance
  formula. `#1a7f37` has L = 0.1567 and `#e6f4ea` has L = 0.8747, so the ratio is
  (0.8747 + 0.05) / (0.1567 + 0.05) = 4.47:1. Text at 13.6px and normal weight needs 4.5:1. The
  "Overdue by 1 day" badge (`#b42318` on `#ffebe9`) comes out at 5.73:1, the value axe reported for
  it.

Verdict: a probable app bug. The test stays as it is.

### Requirement, duplicates, gaps

- Requirement: `docs/requirements/REQ-001-borrow-renew-return.md` (Non-functional), plus AC 46 and
  test case 44 in `docs/qa/req-001/`. They are the source of the expected result.
- Duplicates: not checked, because this is the manual path.
- Gaps: none. The steps, the expected and actual results and the environment come from the test, the
  run and the requirement. Nothing else was asked.

### Redaction

The `error-context.md` snapshots and the run log hold no token, cookie or password. The traces do:
`Authorization: Bearer` headers, `sid` cookies, the sign-in response with its token, and the
payload that created the test member, password included. Traces can't be edited. The body names
them but leaves them out, and the preview flags this.

## Step 3: preview

````
## Bug report preview

Path: manual (no GitHub MCP server connected, gh not installed)
Tracker: GitHub Issues (RaphaelFGomes/qa-skills)
Environment: CI · Role: member
Labels: none · Sprint: not requested · Parent: none
Possible duplicates: not checked (manual path)

Needs your review:
- Layer `FRONT` (title): the colours come from the page's stylesheet, and no API is involved.
- Severity `Minor`: proposed from the default scale. A secondary element fails for members with low vision, the due date in the same row stays readable (15.79:1 in the same scan), and the ratio is just under the minimum. Not `Trivial`, because it breaks a stated requirement (WCAG 2.2 AA).
- Priority `P2`: proposed. REQ-001 requires WCAG 2.2 AA, so it should be fixed before the release, and until then the E2E job in CI fails.
- NOTES 4: a suspicion about the confirmation message, not checked by any scan. Keep it as a note, or remove it.
- EVIDENCE 5: the traces and the HTML report hold session cookies, bearer tokens and the test member's sign-in request, and can't be redacted, so they are left out. Attach them by hand only if you accept that.

Title:
```
[BUG][FRONT][LOANS] "On time" badge on My loans fails WCAG 2.2 AA colour contrast (4.47:1) <!-- REVIEW -->
```

Body:
```
STEPS TO REPRODUCE:
1. Sign in as a "member" with no books on loan and no unpaid fines.
2. On the Catalog, click [Borrow] on any book that has a copy on the shelf.
3. Open "My loans" from the main navigation.
4. Look at the Status column of the borrowed book's row: it shows the badge "On time".
5. Run an automated WCAG 2.2 A and AA scan of the page: axe-core with the tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` and `wcag22aa`, as the failing test does.

EXPECTED RESULT:
1. The scan reports no WCAG 2.2 A or AA violations on My loans.
2. The "On time" badge text has a contrast ratio of at least 4.5:1 against the badge background (WCAG 2.2 success criterion 1.4.3 Contrast (Minimum), Level AA, for text under 18pt, or under 14pt bold).

ACTUAL RESULT:
1. The scan reports one violation: `color-contrast (serious): Elements must meet minimum color contrast ratio thresholds. Elements: span[data-testid="on-time-badge"]`.
2. The "On time" badge text has a contrast ratio of 4.47:1 against the badge background (text `#1a7f37` on `#e6f4ea`, 10.2pt (13.6px), normal weight).

ENVIRONMENT:
- Environment: CI
- URL: http://127.0.0.1:3000
- Role: member
- Build or version: commit a0f4fa1 (branch phase-2-examples)
- Browser, OS or device: Chromium from Playwright 1.66.0 (Desktop Chrome settings) on a GitHub Actions ubuntu-latest runner
- Test data: a member account the test creates for itself, with three loans set up through the API: "Notes from the Last Kitchen" (bk-0109, borrowed 15 days earlier, overdue by 1 day), "Under the Borrowed Workshop" (bk-0111, borrowed on the day of the run, on time) and "The Last Island" (bk-0119, borrowed 15 days earlier and returned, fine 0.50); from `test/e2e/data/accessibility/02-wcag-scan.json`

EVIDENCE:
1. Failing test: `test/e2e/accessibility/02-wcag-scan.spec.ts` > Accessibility - WCAG 2.2 AA scan > 1 - finds no WCAG 2.2 A or AA violations on My loans; run with: `npx --no-install playwright test` (CI job `e2e-playwright`, `BASE_URL=http://127.0.0.1:3000`); fails with: `expect(received).toEqual(expected)` at line 15: expected `[]`, received the violation quoted in ACTUAL RESULT 1.
2. CI run: https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641. 26 of 27 tests passed; this one failed on the first attempt and on both retries, with the same violation each time.
3. axe-core 4.14.1's result for the badge, recorded in the trace of each attempt: `Element has insufficient color contrast of 4.47 (foreground color: #1a7f37, background color: #e6f4ea, font size: 10.2pt (13.6px), font weight: normal). Expected contrast ratio of 4.5:1`
4. Page snapshot of My loans at the failure, to attach: `test-results/accessibility-02-wcag-scan-5a828-r-AA-violations-on-My-loans-chromium/error-context.md` in the run's `e2e-playwright` artifact. The two retries saved the same snapshot.
5. Not attached: the Playwright traces (`trace.zip` in the same folders) and the HTML report (`playwright-report/`) in the same artifact. They hold session cookies and bearer tokens, which can't be redacted. <!-- REVIEW -->

SEVERITY: Minor <!-- REVIEW -->
PRIORITY: P2 <!-- REVIEW -->
REPRODUCIBILITY: Always (failed on 3 of 3 attempts in the CI run: the first run and both retries)

NOTES:
1. Requirement: REQ-001, Non-functional: "Every page works with a keyboard and a screen reader (WCAG 2.2 AA)." (`docs/requirements/REQ-001-borrow-renew-return.md`). Acceptance criterion AC 46 in `docs/qa/req-001/req-001-acceptance-criteria.md`: "Then the scan reports no WCAG 2.2 A or AA violations on any of the four pages"; test case 44 in `docs/qa/req-001/req-001-test-cases.md`.
2. The badge is rendered by `src/views.js` (line 153) and takes its colours from the `.badge` rule in `public/styles.css` (line 51: `background: #e6f4ea`, `color: var(--ok)`, `font-size: .85rem`), with `--ok: #1a7f37` (line 3). The "Overdue by 1 day" badge in the same table (`.badge.overdue`, `#b42318` on `#ffebe9`) passed the same scan at 5.73:1.
3. The ratio was recomputed by hand from the two colours with the WCAG relative luminance formula: (0.8747 + 0.05) / (0.1567 + 0.05) = 4.47:1, the same as axe's.
4. Suspected: the confirmation message shown after a borrow, renewal, return or payment (`.toast`, `public/styles.css` line 19) uses the same two colours at 16px, so it would fail the same rule while it is on screen. No scan in this run had it on screen. Not verified. <!-- REVIEW -->
```
````

```
Bug report
Is the report right? There is no tracker integration here, so the next step gives you the text to paste.

1. Looks good, give me the text to paste (Recommended)
2. Edit something
```

Answer used: `Looks good, give me the text to paste`. Severity and priority were never asked as separate
questions. The skill proposed `Minor` and `P2` from its default scales, and this answer kept them.

## Step 4: the text to paste

The skill removed the review markers and checked the body again for secrets (none). Then it printed
this:

````
Final title and body, without the review markers. Paste them into a new issue in RaphaelFGomes/qa-skills: https://github.com/RaphaelFGomes/qa-skills/issues/new

Title:
```
[BUG][FRONT][LOANS] "On time" badge on My loans fails WCAG 2.2 AA colour contrast (4.47:1)
```

Body:
```
STEPS TO REPRODUCE:
1. Sign in as a "member" with no books on loan and no unpaid fines.
2. On the Catalog, click [Borrow] on any book that has a copy on the shelf.
3. Open "My loans" from the main navigation.
4. Look at the Status column of the borrowed book's row: it shows the badge "On time".
5. Run an automated WCAG 2.2 A and AA scan of the page: axe-core with the tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` and `wcag22aa`, as the failing test does.

EXPECTED RESULT:
1. The scan reports no WCAG 2.2 A or AA violations on My loans.
2. The "On time" badge text has a contrast ratio of at least 4.5:1 against the badge background (WCAG 2.2 success criterion 1.4.3 Contrast (Minimum), Level AA, for text under 18pt, or under 14pt bold).

ACTUAL RESULT:
1. The scan reports one violation: `color-contrast (serious): Elements must meet minimum color contrast ratio thresholds. Elements: span[data-testid="on-time-badge"]`.
2. The "On time" badge text has a contrast ratio of 4.47:1 against the badge background (text `#1a7f37` on `#e6f4ea`, 10.2pt (13.6px), normal weight).

ENVIRONMENT:
- Environment: CI
- URL: http://127.0.0.1:3000
- Role: member
- Build or version: commit a0f4fa1 (branch phase-2-examples)
- Browser, OS or device: Chromium from Playwright 1.66.0 (Desktop Chrome settings) on a GitHub Actions ubuntu-latest runner
- Test data: a member account the test creates for itself, with three loans set up through the API: "Notes from the Last Kitchen" (bk-0109, borrowed 15 days earlier, overdue by 1 day), "Under the Borrowed Workshop" (bk-0111, borrowed on the day of the run, on time) and "The Last Island" (bk-0119, borrowed 15 days earlier and returned, fine 0.50); from `test/e2e/data/accessibility/02-wcag-scan.json`

EVIDENCE:
1. Failing test: `test/e2e/accessibility/02-wcag-scan.spec.ts` > Accessibility - WCAG 2.2 AA scan > 1 - finds no WCAG 2.2 A or AA violations on My loans; run with: `npx --no-install playwright test` (CI job `e2e-playwright`, `BASE_URL=http://127.0.0.1:3000`); fails with: `expect(received).toEqual(expected)` at line 15: expected `[]`, received the violation quoted in ACTUAL RESULT 1.
2. CI run: https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641. 26 of 27 tests passed; this one failed on the first attempt and on both retries, with the same violation each time.
3. axe-core 4.14.1's result for the badge, recorded in the trace of each attempt: `Element has insufficient color contrast of 4.47 (foreground color: #1a7f37, background color: #e6f4ea, font size: 10.2pt (13.6px), font weight: normal). Expected contrast ratio of 4.5:1`
4. Page snapshot of My loans at the failure, to attach: `test-results/accessibility-02-wcag-scan-5a828-r-AA-violations-on-My-loans-chromium/error-context.md` in the run's `e2e-playwright` artifact. The two retries saved the same snapshot.
5. Not attached: the Playwright traces (`trace.zip` in the same folders) and the HTML report (`playwright-report/`) in the same artifact. They hold session cookies and bearer tokens, which can't be redacted.

SEVERITY: Minor
PRIORITY: P2
REPRODUCIBILITY: Always (failed on 3 of 3 attempts in the CI run: the first run and both retries)

NOTES:
1. Requirement: REQ-001, Non-functional: "Every page works with a keyboard and a screen reader (WCAG 2.2 AA)." (`docs/requirements/REQ-001-borrow-renew-return.md`). Acceptance criterion AC 46 in `docs/qa/req-001/req-001-acceptance-criteria.md`: "Then the scan reports no WCAG 2.2 A or AA violations on any of the four pages"; test case 44 in `docs/qa/req-001/req-001-test-cases.md`.
2. The badge is rendered by `src/views.js` (line 153) and takes its colours from the `.badge` rule in `public/styles.css` (line 51: `background: #e6f4ea`, `color: var(--ok)`, `font-size: .85rem`), with `--ok: #1a7f37` (line 3). The "Overdue by 1 day" badge in the same table (`.badge.overdue`, `#b42318` on `#ffebe9`) passed the same scan at 5.73:1.
3. The ratio was recomputed by hand from the two colours with the WCAG relative luminance formula: (0.8747 + 0.05) / (0.1567 + 0.05) = 4.47:1, the same as axe's.
4. Suspected: the confirmation message shown after a borrow, renewal, return or payment (`.toast`, `public/styles.css` line 19) uses the same two colours at 16px, so it would fail the same rule while it is on screen. No scan in this run had it on screen. Not verified.
```

Set by hand:
- Labels: none are configured. Add the repository's own labels if you use them; this path could not list them.
- Severity Minor and priority P2 are in the body. Set a tracker field for them only if the repository has one.
- Sprint: not requested. Parent: none.
- Attach test-results/accessibility-02-wcag-scan-5a828-r-AA-violations-on-My-loans-chromium/error-context.md from the run's e2e-playwright artifact. Leave the traces and the HTML report out, as the body says.
````

```
Save the report
Save the title, the body and the "Set by hand" list to docs/qa/bugs/on-time-badge-contrast-bug.md, so the text stays in the repo until someone files it?

1. Yes, save it (Recommended)
2. No
```

Answer used: `Yes, save it`. The file was written. `docs/qa/bugs/` didn't exist yet, so nothing was
overwritten.

The report:

```
Not filed - manual path: no GitHub MCP server is connected and gh is not installed
  Path: manual
  Title: [BUG][FRONT][LOANS] "On time" badge on My loans fails WCAG 2.2 AA colour contrast (4.47:1)
  Labels: none (not applied: no labels are configured, and the repository's labels can't be listed without gh)
  Sprint: not requested
  Parent: none
  Evidence: named for manual attach (error-context.md of the first attempt); traces and HTML report left out (session cookies and tokens)
  Saved: docs/qa/bugs/on-time-badge-contrast-bug.md
```

There was nothing to read back, because no tool created anything, and no temp file was made.

The skill had asked for the module tag, so it offered to save it:

```
Save settings
I had to ask for the module tag. Save it to .qa-skills.yml, so the next report offers it without asking?

bug_report:
  modules:
    - LOANS

1. Save to .qa-skills.yml
2. Not now
```

Answer used: `Not now`. No `.qa-skills.yml` was written.

## Files written

- `docs/qa/bugs/on-time-badge-contrast-bug.md`: the title, the body and the "Set by hand" list, ready
  to paste.

## Not done

- Nothing was filed, edited or commented on in any tracker. On the manual path, filing is up to
  the user.
- No duplicate search and no label check, because both need the MCP or CLI path.
- The app didn't run where this example was generated, and no browser was opened. The measurement
  comes from the run's own axe result, confirmed by the hand computation above. The suspicion about
  the confirmation message (NOTES 4) was not checked with a scan.
- The bug is not fixed here. The fix comes later, separately.
