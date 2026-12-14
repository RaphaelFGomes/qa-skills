# Bug report: "On time" badge on My loans fails WCAG 2.2 AA colour contrast

Not filed yet. Tracker: GitHub Issues (RaphaelFGomes/qa-skills). This went through the manual path:
no GitHub MCP server was connected and `gh` was not installed. To file it, paste the title and the
body below into a new issue, then do what "Set by hand" lists.

## Title

```
[BUG][FRONT][LOANS] "On time" badge on My loans fails WCAG 2.2 AA colour contrast (4.47:1)
```

## Body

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

## Set by hand

- Labels: none are configured. Add the repository's own labels if you use them; this path could not
  list them.
- Severity `Minor` and priority `P2` are in the body. Set a tracker field for them only if the
  repository has one.
- Sprint: not requested. Parent: none.
- Attach `test-results/accessibility-02-wcag-scan-5a828-r-AA-violations-on-My-loans-chromium/error-context.md`
  from the run's `e2e-playwright` artifact. Leave the traces and the HTML report out, as the body
  says: they hold session cookies and bearer tokens.
