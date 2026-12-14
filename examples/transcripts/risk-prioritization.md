# Transcript: risk-prioritization

What running the skill looks like inside the Demo Library project (`examples/demo-app/` is the
project root, so paths below are relative to it). The skill took the four coverage gaps from the
latest coverage report, scored each one on criticality, churn, blast radius and defect history, and
wrote two reports:
[docs/qa/reports/risk-prioritization-2026-12-14.html](../demo-app/docs/qa/reports/risk-prioritization-2026-12-14.html)
(the manager view) and
[docs/qa/reports/risk-prioritization-2026-12-14-dev.html](../demo-app/docs/qa/reports/risk-prioritization-2026-12-14-dev.html)
(the developer view). It ran no tests and computed no coverage. Code and history were read at commit
9cf91de; the four gap files haven't changed since d6ddb3f.

## Prompt

```
/qa:risk-prioritization rank the coverage gaps from the latest coverage report by risk
```

## Step 0: settings and the gap list

- The skill read `references/risk-model.md` (the signals file and the rubrics), and from it
  `references/coverage-data.md` (what a gap list is). `references/manual-fallback.md` wasn't needed:
  Python 3.13 and git were there.
- No `.qa-skills.yml`, so no weights, globs, danger words, window or tracker settings: the defaults
  apply, and the rest comes from the repo and from questions.
- Scope: the message names no package, feature or diff, so `repo` (the default), with no `--include`
  filter.
- Gap list, first match wins:
  1. A `qa-coverage/1` JSON: none. The coverage-report run wrote it to a temp folder and deleted it,
     and none is named in the message.
  2. A gap list the user points to: "the latest coverage report" is
     `docs/qa/reports/coverage-report-2026-12-14.html`, the only coverage report in
     `docs/qa/reports/`. Its JSON block holds chart data only, so the skill copied the developer
     worklist table, "Biggest wins, by uncovered lines". That table lists every file with uncovered
     lines (the appendix table lists only the two below 80%):

| File | Covered | Uncovered lines |
|---|---|---|
| `src/app.js` | 72.07% | 124 |
| `src/views.js` | 60.5% | 79 |
| `src/store.js` | 91.34% | 9 |
| `src/auth.js` | 92.3% | 4 |

- Cross-check: the lcov file behind that report (`coverage/lcov.info`, from CI run
  [49189750825](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825), unit tests
  only) gives the same counts for every file (`LF` minus `LH`: 124, 79, 9, 4; 755 of 971 lines in
  all). `src/loans.js` and `src/catalog.js` have no uncovered lines, so they aren't gaps.
  `server.js` and `public/app.js` are outside the measurement (the unit tests never load them), so
  the report gives them no figure, and the skill didn't invent one.

<details>
<summary>gaps.json, as written in the temp folder</summary>

```json
{
  "generated_at": "2026-12-14",
  "copied_from": "docs/qa/reports/coverage-report-2026-12-14.html, developer worklist 'Biggest wins, by uncovered lines' (package demo-library, lines; figures cached from CI run 49189750825, unit tests only)",
  "gaps": [
    {"path": "src/app.js", "package": "demo-library", "metric": "lines", "uncovered": 124, "pct": 72.07},
    {"path": "src/views.js", "package": "demo-library", "metric": "lines", "uncovered": 79, "pct": 60.5},
    {"path": "src/store.js", "package": "demo-library", "metric": "lines", "uncovered": 9, "pct": 91.34},
    {"path": "src/auth.js", "package": "demo-library", "metric": "lines", "uncovered": 4, "pct": 92.3}
  ]
}
```

</details>

## Step 1: collect what the script can't

### What the repo says

The skill read the uncovered lines (from the lcov) against the code to see what each gap holds:

- `src/app.js`, 124 lines. It holds every route, so the gap spans areas: the librarian's book and
  member tools, 56 lines (`POST`, `GET` and `DELETE /api/members`, `PATCH` and `DELETE /api/books`,
  adding a book that passes validation); the loan and fines routes, 28 (`GET /api/loans` with its
  "only your own loans" check, another member's loan answering 404, staff renewing a member's loan,
  `GET /api/members/me/fines`); sign-out and the post-sign-in redirect guard, 6; the book, sign-in,
  My loans and static-file routes and the HTML 404 and error responses, 21; bad JSON, bad URL
  encoding and the 500 response, 9; the two test hooks, 4.
- `src/auth.js`, 4 lines: `Sessions.delete` (sign-out) and `Sessions.deleteFor` (ending a deleted
  member's sessions).
- `src/views.js`, 79 lines: every page but the catalog (book, sign-in, My loans with its fines and
  overdue badges, not found, error), plus the signed-in header and the Borrow button.
- `src/store.js`, 9 lines: `addBook` and `updateBook` (6), and the 50 load-test members created in
  test mode (3).

It also checked what the other suites check, so the reasons would be true. They run in CI against
the live app and collect no coverage:

- No suite signs out (the browser suites sign in through the API).
- No suite checks `MEMBER_HAS_LOANS`, `BOOK_ON_LOAN`, `COPIES_ON_LOAN`, `DUPLICATE_EMAIL`,
  `DUPLICATE_ISBN`, the "only your own loans" 403, or staff renewing a member's loan. The browser
  and API suites call the librarian endpoints only to set up and clean up their data.
- The API suite (`test/api/loans/07-loan-access.spec.ts`) does check that another member's loan
  answers 404 when a member opens, renews or returns it.
- No suite changes a book (`PATCH /api/books`). The browser suites open My loans and the book page;
  none opens the sign-in or error pages.

The path rules would rate only `src/auth.js` (a security word). The other three files would get the
default criticality, 0.5, marked "assumed".

### Tracker

- No tracker settings. The only tracker named in the repo is GitHub Issues, in
  `docs/qa/bugs/on-time-badge-contrast-bug.md`, and that report says it was never filed.
- `gh` isn't installed and no GitHub MCP server is connected, so the tracker can't be queried. The
  skill didn't ask for a token.
- Fix commits in git, last 365 days: one, `58a4862 Demo app: fix the colour contrast of the "On time"
  badge and messages`. It changed `public/styles.css` only.

### Questions

Both questions were asked together:

```
Criticality
Nothing in the settings says which areas matter most, and only src/auth.js has a file name that tells the script anything (a security word). src/app.js, src/views.js and src/store.js would get the default criticality, 0.5, marked "assumed". src/app.js holds every route: the loan and fines API, sign-in and sign-out, the librarian's book and member tools, the pages and the test hooks. How critical is each area if it breaks?

1. Keep the defaults (3 of the 4 gaps assumed)
2. Other: rate the areas in your own words
```

```
Defect history
No tracker is set up for this project: there is no .qa-skills.yml, and the one bug report in docs/qa/bugs/ names GitHub Issues but was never filed there. I can't query it from here (gh isn't installed and no GitHub MCP server is connected), and I won't ask for a token. I can count fix commits in git instead: in the last 365 days there is one, 58a4862 "Demo app: fix the colour contrast of the "On time" badge and messages", which changed public/styles.css only. Or I can leave defect history out and re-normalise the other three signals.

1. Count fix commits from git (Recommended)
2. Leave defect history out
```

Answers used:

- Criticality (typed): "The loan rules and the loans/fines API (src/loans.js, the loan and fines
  routes in src/app.js) are critical: they decide who gets a book and how much a member owes.
  Accounts and sign-in (src/auth.js, the auth routes) are critical for security. Catalog search
  (src/catalog.js, GET /api/books) is high: every visitor uses it. The librarian's book and member
  management is high: it protects data (copies on loan, members with loans). The pages
  (src/views.js, public/app.js) are medium. The test hooks (/api/test/*) are low: they only exist in
  test mode."
- Defect history: `Count fix commits from git`, adding: "The colour-contrast bug
  (docs/qa/bugs/on-time-badge-contrast-bug.md: colour contrast in public/styles.css, found by the
  E2E accessibility scan, fixed in 58a4862) is our only defect so far."

### Decisions

- **Ratings to numbers**: critical 1.0 (what a critical glob gives), high 0.7 (the rubric's value
  for core business logic), medium 0.5, low 0.1 (what a low glob gives). Marked for review.
- **A file that mixes areas takes its most critical untested part.** `src/app.js`: 34 of its 124
  untested lines are in the loan, fines and sign-in routes, rated critical, so C is 1.0. Marked for
  review, with the alternative shown (rated high, 0.69, still HIGH).
- **Blast radius from the code** where the import scan can't see enough:
  - `src/app.js` 0.9. Every request goes through it, and its untested code deletes books and
    members and decides who may see or list a loan: the privileged, irreversible operations the
    rubric gives 0.9. The scan finds one importer (`server.js`) and no danger word in the path.
  - `src/views.js` 0.5. It renders the sign-in, book and My loans pages; a failure stops members
    using them but changes no data.
  - `src/store.js` 0.5. Every route reads this data, but `createApp` receives it as a parameter, so
    the scan sees only `server.js`.
  - `src/auth.js` stays with the script: its path names a privileged operation (0.9), which fits its
    untested session-ending code.
- **Defects**: `--git-defects`, no `defects_queried`. The tracker wasn't queried, so the report
  mustn't say it was. The one fix commit is the defect you named, and it touched no gap file.
- **Churn base**: `--diff-base HEAD`. The Demo Library sits in `examples/demo-app/` of a larger
  repository, on a branch whose `main` doesn't contain it yet. Against the script's default base
  (`origin/main`), every file would count as "in the current diff" and get churn 1.0. As its own
  repository, as the example treats it, the history is its main line and no branch diff exists.
  With `HEAD` as base, only uncommitted work counts as in the diff, and churn comes from the commit
  history. Either way churn is the same for all four gaps: with `main` every score would be 0.04
  higher, with the same bands and order.
- Names, reasons and two "test first" lines (for the HIGH items, where the developer view shows
  them) went into the signals file, without REVIEW markers: the renderer strips markers only from
  the narrative, and `score_risk.py` copies labels into the scored JSON.

<details>
<summary>signals.json, final version (before the rename in Step 4, the names of src/app.js, src/views.js and src/store.js were longer)</summary>

```json
{
  "files": {
    "src/app.js": {
      "label": "Librarian tools, loan access checks",
      "why": "Nothing tests the rules that stop a librarian deleting a member who still has books or a book that is on loan, nor the check that stops members listing each other's loans.",
      "criticality": 1.0,
      "criticality_reason": "untested lines include the loan, fines and sign-out routes (rated critical) and the librarian's tools (rated high); the file takes its most critical part",
      "blast": 0.9,
      "blast_reason": "every request goes through it, and its untested code deletes books and members and decides who may see or list a loan (the import scan sees 1 importer)",
      "test_first": "As the librarian, delete a member who still has a book on loan (expect 409 MEMBER_HAS_LOANS) and a book with a copy on loan (409 BOOK_ON_LOAN); as a member, list loans with another member's memberId (expect 403)."
    },
    "src/auth.js": {
      "label": "Signing out and ending sessions",
      "why": "No test in any suite signs out, so if signing out stopped ending the session, a member's token would keep working after they leave.",
      "criticality": 1.0,
      "criticality_reason": "accounts and sign-in, rated critical for security by the team",
      "test_first": "Sign in, sign out with the same token (expect 204), then call GET /api/me with that token and expect 401."
    },
    "src/views.js": {
      "label": "Book, sign-in, My loans, error pages",
      "why": "Only the catalog page renders in a unit test; the browser suites open My loans and the book page, but nothing opens the sign-in or error pages, and a broken page would change no data.",
      "criticality": 0.5,
      "criticality_reason": "the pages, rated medium by the team",
      "blast": 0.5,
      "blast_reason": "renders the sign-in, book and My loans pages; a failure would stop members using them but change no data (the import scan sees 1 importer)"
    },
    "src/store.js": {
      "label": "Saving new and changed books",
      "why": "Saving a book a librarian adds or changes has no unit test, and no suite changes a book at all; a mistake would put wrong details or copy counts in the catalog.",
      "criticality": 0.7,
      "criticality_reason": "saves the books librarians add or change (librarian tools, rated high); the other 3 lines seed load-test members (test mode, rated low)",
      "blast": 0.5,
      "blast_reason": "the data every route reads, passed in rather than imported (the import scan sees 1 importer); a bad book record written here shows in the catalog"
    }
  }
}
```

</details>

## Step 2: score

`<tmp>` is a fresh folder outside the repo, deleted at the end. Default weights (none configured).

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/score_risk.py" --gaps "<tmp>/gaps.json" --root . --signals "<tmp>/signals.json" --out "<tmp>/scored.json" --diff-base HEAD --git-defects
```

Exit code 0, no warnings:

```json
{
  "ok": true,
  "schema": "qa-risk/1",
  "counts": {"HIGH": 2, "MEDIUM": 2, "LOW": 0},
  "scored": 4,
  "signals_dropped": [],
  "floor_promotions": 0,
  "assumed_criticality": 0,
  "top": [
    {"rank": 1, "path": "src/app.js", "band": "HIGH", "risk": 0.775},
    {"rank": 2, "path": "src/auth.js", "band": "HIGH", "risk": 0.775},
    {"rank": 3, "path": "src/views.js", "band": "MEDIUM", "risk": 0.485},
    {"rank": 4, "path": "src/store.js", "band": "MEDIUM", "risk": 0.545}
  ],
  "warnings": [],
  "written": "<tmp>/scored.json"
}
```

`src/store.js` scores higher than `src/views.js` but ranks after it: within a band, the larger gap
comes first (79 lines against 9).

From the scored JSON, every gap: last changed 1 day ago (the script counts whole days since
d6ddb3f), 1 commit in 90 days, not in the diff, so churn 0.8; 0 fix commits in 365 days, so D 0.
Commands it ran: `git log --since=<365 days ago> --no-renames --relative --format=%x01%ct%x02%s
--name-only`, `git diff --name-only --relative HEAD...HEAD`, and `git status --porcelain
--untracked-files=all`.

Two checks before the preview:

- **Fan-in.** `src/auth.js` showed 4 importers, not the 3 real ones (`src/app.js`, `src/store.js`,
  `server.js`). The fourth is `playwright.config.ts`: the scan reads its `use: { ... storageState:
  'playwright/.auth/member.json' }` line as an import line (`use` is an import keyword in some
  languages) and `.auth/` as the module name. No effect on the score (3 and 4 both give 0.5, and the
  danger rule's 0.9 wins), but the developer view prints "Fan-in: 4", so the reports say so.
- **Reasons against the suites.** The first wording for the pages said the browser suites open
  them all. They open only My loans and the book page, so the sentence was corrected and the script
  ran again: same scores.

## Step 3: preview and confirm

The breakdowns are the values in the scored JSON. The scores are rounded the way the reports round
them.

````
2 HIGH gaps out of 4. Start with the librarian's tools and loan access checks, then signing out: both protect members' data or accounts. The untested pages and the code that saves books can be planned for after them.

Ranked list · Demo Library · whole repository · 4 gaps, 216 uncovered lines (within a band, larger gaps first)

1. HIGH · Librarian tools and loan access checks <!-- REVIEW --> (src/app.js)
   C 1.0 · H .8 · B .9 · D 0 -> 0.78 · 124 uncovered lines (72.07% covered)
   Nothing tests the rules that stop a librarian deleting a member who still has books or a book that is on loan, nor the check that stops members listing each other's loans.
   Test first: As the librarian, delete a member who still has a book on loan (expect 409 MEMBER_HAS_LOANS) and a book with a copy on loan (409 BOOK_ON_LOAN); as a member, list loans with another member's memberId (expect 403).

2. HIGH · Signing out and ending sessions <!-- REVIEW --> (src/auth.js)
   C 1.0 · H .8 · B .9 · D 0 -> 0.78 · 4 uncovered lines (92.3% covered)
   No test in any suite signs out, so if signing out stopped ending the session, a member's token would keep working after they leave.
   Test first: Sign in, sign out with the same token (expect 204), then call GET /api/me with that token and expect 401.

3. MEDIUM · Book, sign-in, My loans and error pages <!-- REVIEW --> (src/views.js)
   C .5 · H .8 · B .5 · D 0 -> 0.48 · 79 uncovered lines (60.5% covered)
   Only the catalog page renders in a unit test; the browser suites open My loans and the book page, but nothing opens the sign-in or error pages, and a broken page would change no data.

4. MEDIUM · Saving books librarians add or change <!-- REVIEW --> (src/store.js)
   C .7 · H .8 · B .5 · D 0 -> 0.55 · 9 uncovered lines (91.34% covered)
   Saving a book a librarian adds or changes has no unit test, and no suite changes a book at all; a mistake would put wrong details or copy counts in the catalog.

LOW: none.

How the score was built
- Gap list: copied from the developer worklist of the latest coverage report, docs/qa/reports/coverage-report-2026-12-14.html (unit tests only, figures from CI run 49189750825). The counts match coverage/lcov.info file for file. Not ranked: src/loans.js and src/catalog.js have no uncovered lines; server.js and public/app.js are outside the measurement, so the report gives them no figure.
- Scope: whole repository (no scope argument), all 4 gaps.
- Signals used: C, H, B and D, for all 4 gaps. None dropped, no criticality assumed.
- C Criticality: your rating by area, as critical 1.0, high 0.7, medium 0.5, low 0.1 <!-- REVIEW -->. src/app.js mixes areas and takes its most critical untested part <!-- REVIEW -->.
- H Churn: git history over 90 days, compared with HEAD, so only uncommitted work counts as "in the diff" (there is none in the gap files). The history is short: the app was written on 2026-12-12 and each gap file has that one commit, so churn is 0.8 for all four and doesn't change the order.
- B Blast radius: src/auth.js from the script, 0.9 (the path names a privileged operation). src/app.js 0.9, src/views.js 0.5 and src/store.js 0.5 set from the code, because the import scan sees one importer for each <!-- REVIEW -->. The scan counts 4 importers for src/auth.js, but one is a false match (a "use:" line in playwright.config.ts names the playwright/.auth/ folder); the real count is 3, and the score doesn't change.
- D Defect history: fix commits in git over 365 days (--git-defects), as the tracker can't be queried. There is one, 58a4862, the colour-contrast fix in public/styles.css (your only defect so far); it touches no gap file, so D is 0 for all four.
- Weights: default, not a project rule: B 0.35 · C 0.30 · H 0.20 · D 0.15.
- Critical floor: no promotions (no gap is LOW).

Needs your review
1. Blast radius 0.9 for src/app.js: its untested code deletes books and members and decides who may see or list a loan, which the rubric treats as a privileged or irreversible operation. This value decides its band: with the import scan's 0.3 it would be MEDIUM (0.56).
2. Criticality 1.0 for src/app.js, its most critical untested part (the loan, fines and sign-out routes). Rated high (0.7), like the librarian's tools that are the largest part of its gap, it would score 0.69 and stay HIGH.
3. The numbers for your ratings: critical 1.0, high 0.7, medium 0.5, low 0.1.
4. Blast radius 0.5 for the pages and for the data store. The scan's 0.3 would give 0.41 and 0.47: both stay MEDIUM.
5. The one defect was fixed in the stylesheet, which has no coverage figure, so it counts for no gap. Counted against the pages, they would score 0.55 and stay MEDIUM.
6. The names and reasons of the four items.
````

```
Risk prioritization
Is this ranking right? Looks good writes both reports to docs/qa/reports/: risk-prioritization-2026-12-14.html (manager view) and risk-prioritization-2026-12-14-dev.html (developer view).

1. Looks good
2. Edit something
```

Answer used: `Looks good`.

## Step 4: write both reports

No `paths.reports` is configured, so the reports go to the default folder, `docs/qa/reports`. It
had no risk-prioritization reports yet. The narrative holds words only. Its notes avoid file paths
because both reports print them in the footer:

<details>
<summary>narrative.json, as written</summary>

```json
{
  "title": "Risk-Based Test Priorities",
  "project": "Demo Library",
  "scope": "whole repository",
  "summary_sentence": "Start with the librarian's tools and loan access checks, then signing out: both protect members' data or accounts. The untested pages and the code that saves books can be planned for after them.",
  "recommendation": "Add tests for the two HIGH gaps first: the librarian's refusals (deleting a member with books on loan, deleting a book on loan, lowering copies below those on loan) and the loan access checks, then signing out. Plan unit tests for the pages and for saving books next; the browser suites already open My loans and the book page.",
  "notes": [
    "Gaps: copied from the developer worklist of the coverage report dated 2026-12-14 (unit tests only, figures from CI run 49189750825); the counts match the lcov file behind it. The loan rules and catalog search have no uncovered lines, and the start-up and browser scripts are outside that measurement, so none of them is ranked.",
    "Criticality: the team's rating by area, as critical 1.0, high 0.7, medium 0.5, low 0.1. A file that mixes areas takes its most critical untested part.",
    "Churn: the history is short (the app was written on 2026-12-12). Each gap file has that one commit, so churn is the same for all four (0.8) and doesn't change the order. No branch diff: churn is compared with HEAD.",
    "Defect history: fix commits in git over 365 days, as the tracker could not be queried. The one fix, for the only defect so far (a colour-contrast failure in the page styles, fixed on 2026-12-14), touched no gap file, so D is 0 for all four.",
    "Blast radius: set from the code for the server routes (0.9), the pages (0.5) and the data store (0.5), because the import scan sees one importer for each. For the sign-in module the scan counts 4 importers; one is a false match in the browser-test settings, so the real count is 3, with no effect on the score (the danger rule sets 0.9)."
  ]
}
```

</details>

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_risk.py" --scored "<tmp>/scored.json" --narrative "<tmp>/narrative.json" --reports-dir "docs/qa/reports"
```

Exit code 0, both files written, `unnamed_gaps: 0`, no warnings.

### The chart cut three names

Checking the files showed a problem the text preview couldn't show. The chart in both reports
prints at most 36 characters of a name, with no ellipsis, so three labels ended mid-word: "Librarian
tools and loan access chec", "Book, sign-in, My loans and error pa", "Saving books librarians add or
chang". The names were the skill's own, marked for review, so it shortened them. That is an edit:
the script ran again (same scores, bands and order), then the preview was shown again and the
question asked again:

````
Edit: three names were longer than the chart's 36 characters and showed cut off (e.g. "Librarian tools and loan access chec"). Shortened; the script ran again with no other change: same scores, bands and order.

1. HIGH · Librarian tools, loan access checks <!-- REVIEW --> (src/app.js) · C 1.0 · H .8 · B .9 · D 0 -> 0.78 · 124 uncovered lines
2. HIGH · Signing out and ending sessions <!-- REVIEW --> (src/auth.js) · C 1.0 · H .8 · B .9 · D 0 -> 0.78 · 4 uncovered lines (unchanged)
3. MEDIUM · Book, sign-in, My loans, error pages <!-- REVIEW --> (src/views.js) · C .5 · H .8 · B .5 · D 0 -> 0.48 · 79 uncovered lines
4. MEDIUM · Saving new and changed books <!-- REVIEW --> (src/store.js) · C .7 · H .8 · B .5 · D 0 -> 0.55 · 9 uncovered lines

Reasons, signals and the "Needs your review" list are as before.
````

```
Risk prioritization
Are the new names right? Looks good writes both reports again.

1. Looks good
2. Edit something
```

Answer used: `Looks good`.

The same render command, without `--force`, exited with code 2:

```
error: already exists: docs/qa/reports/risk-prioritization-2026-12-14.html, docs/qa/reports/risk-prioritization-2026-12-14-dev.html; pass --force to overwrite
```

```
Reports already exist
docs/qa/reports/ already has risk-prioritization-2026-12-14.html and risk-prioritization-2026-12-14-dev.html: the two files written a moment ago in this run, with the cut-off names. Overwrite them, or write the new ones to another folder?

1. Overwrite (Recommended)
2. Use another folder
```

Answer used: `Overwrite`.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_risk.py" --scored "<tmp>/scored.json" --narrative "<tmp>/narrative.json" --reports-dir "docs/qa/reports" --force
```

```json
{
  "ok": true,
  "manager": "docs/qa/reports/risk-prioritization-2026-12-14.html",
  "developer": "docs/qa/reports/risk-prioritization-2026-12-14-dev.html",
  "counts": {"HIGH": 2, "MEDIUM": 2, "LOW": 0},
  "unnamed_gaps": 0,
  "warnings": []
}
```

Checks on both files:

- The four chart labels are whole.
- No REVIEW marker, no template placeholder, no local path.
- The manager view's cards and its "Plan for these" table name areas, with no file paths. Paths
  appear only in the collapsed "For engineers: full score detail" table.
- The developer view has the paths, the raw signals, the master table, the method and the three git
  commands.
- No external reference (the only URL is the SVG namespace), so both open offline.
- The text matches the confirmed preview.

The skill deleted the temp folder, then reported:

```
Wrote both reports to docs/qa/reports/:
- risk-prioritization-2026-12-14.html, the manager view: the verdict, a plain explanation, one card per HIGH gap with no file paths, the MEDIUM items to plan for, a chart with Download PNG and Download SVG, and the score detail collapsed. To share it, email the file as an attachment; it opens offline.
- risk-prioritization-2026-12-14-dev.html, the developer view: the attack cards with paths and raw signals, the table of all four gaps, the method and the git commands.

Ranking, whole repository, from the coverage report of 2026-12-14 (unit tests only):
1. HIGH 0.78  Librarian tools, loan access checks   src/app.js    124 uncovered lines
2. HIGH 0.78  Signing out and ending sessions       src/auth.js     4
3. MEDIUM 0.48  Book, sign-in, My loans, error pages  src/views.js   79
4. MEDIUM 0.55  Saving new and changed books          src/store.js    9

- Signals dropped: none. Criticality assumed: none (all four from your ratings). Critical floor: no promotions.
- Defect history comes from git fix commits, because the tracker can't be queried here: 0 for every gap. Churn is 0.8 for all four (one commit each, a two-day history), so it doesn't change the order.
- Set from the code and confirmed: blast radius 0.9 for src/app.js (it decides that gap's band), 0.5 for src/views.js and src/store.js; criticality 1.0 for src/app.js, its most critical untested part.
- The import scan counts 4 importers for src/auth.js; one is a false match in playwright.config.ts. No effect on the score, and the reports say so.

Next: the two HIGH gaps are API behaviour. /qa:api-playwright can add the librarian's refusals, the "only your own loans" check and sign-out to the API suite in test/api/ (/qa:api-cypress if you prefer Cypress). For the pages, /qa:e2e-playwright or /qa:e2e-cypress.
```
