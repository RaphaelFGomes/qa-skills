# Transcript: business-rule-slide

What running the skill on the borrowing rule of REQ-001 looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The outputs are in
[docs/qa/req-001/](../demo-app/docs/qa/req-001/): the slide
[req-001-rule-slide.html](../demo-app/docs/qa/req-001/req-001-rule-slide.html) and its source
[req-001-rule-slide.json](../demo-app/docs/qa/req-001/req-001-rule-slide.json).

## Prompt

```
/qa:business-rule-slide @docs/requirements/REQ-001-borrow-renew-return.md — the rule that decides whether a member can borrow a book
```

## Step 0: settings

- No `.qa-skills.yml` in the project, so the defaults apply: no glossary, artifacts under `docs/qa`,
  the neutral `light` theme, no logo text.
- The message says nothing about branding, so the skill did not ask about the theme.

## Step 1: the rule

- `docs/requirements/REQ-001-borrow-renew-return.md`, read in full. ID `REQ-001`, slug `req-001`.
- The message limits the slide to borrowing: rules 1 (borrow), 2 (loan limit), 3 (one copy each),
  4 (availability), 7 (fines block) and 9 (staff), with the Messages table. Rule 6 counts only
  because it says when fines are added. Renewing, returning and My loans are left out.
- No code was read: the message points to the requirement only.

## Step 2: ambiguity check

The decomposition found two entry points in REQ-001 (the catalog and a book's page) and six checks:
signed in, a member account rather than staff, fines, the loan limit, the same book, and a copy on
the shelf. REQ-001 does not say which check wins when several fail, what the pages do when no copy
is on the shelf, what visitors and staff see, or whether a book still out after its due date
counts toward the fines block. Each of those changes the slide, so the skill asked about all four
at once:

```
Check order
When several borrowing rules refuse at once (for example 5.00 in fines and 3 books on loan), which one decides what the member sees? REQ-001 doesn't say, and the answer sets the order of the condition cards.

1. First failure, REQ-001 order: the first rule that fails decides, checked as REQ-001 lists them (copy on the shelf, loan limit, same book, fines, staff)
2. All reasons at once: every rule that fails is reported together
3. Type something else
```

Answer used (typed):

```
When several borrowing rules refuse at once, the app checks them in the order openapi.json documents for POST /api/loans: staff account (403 MEMBERS_ONLY), unpaid fines of 5.00 or more (403 FINES_UNPAID), 3 active loans (409 LOAN_LIMIT_REACHED), same book already on loan (409 ALREADY_BORROWED), no copy on the shelf (409 NO_COPIES_AVAILABLE). The first failing check decides the message.
```

```
No copy
When no copy of a book is on the shelf, what does a member get on the catalog and on the book's page? REQ-001 has the message 'No copies of this book are available right now.' but doesn't say when it shows.

1. Borrow disabled: the button is there but can't be pressed
2. Message on press: Borrow stays active and shows the message when pressed
3. Type something else
```

Answer used: `1. Borrow disabled`.

```
Non-members
Only signed-in members borrow (rules 1 and 9), and the Messages table has nothing for anyone else. What do signed-out visitors and staff accounts see where a member sees Borrow?

1. Nothing: no Borrow control for either
2. Borrow, then a refusal: a message when they press it
3. Type something else
```

Answer used (typed):

```
Visitors see "Sign in to borrow" instead of the button; librarians see no button.
```

```
Overdue book
Fines are added when a late book is returned (rule 6), so a member who keeps an overdue book owes nothing yet. Does an overdue book still out block borrowing, or count toward the 5.00?

1. No: only fines from late returns count; an overdue book still out doesn't block
2. Yes: an overdue book still out also blocks borrowing
3. Type something else
```

Answer used: `1. No`. This is the current behaviour of the app.

The first answer points to `openapi.json`, so the skill read that one operation, `POST /api/loans`.
It gives the same order and codes, `201` for a created loan, and `401` for a request without a
token or session. Its `404` (no such book) and `422` (invalid request) are request errors, not part
of the rule, so they stay off the slide.

Capacity: six checks do not fit a lane of four cards. The account check never refuses a member, so
it became the footer (the skill's "move the least important nuance into a pill or the footer"),
and the preview offered a split into two slides instead. The overdue answer became a pill on the
fines card.

## Step 3: preview

````
## Rule analysis — req-001

Needs your review:
- API entry point: added from your answer, which points to POST /api/loans in openapi.json; REQ-001 itself names only the catalog and the book's page.
- One WEB entry for both the catalog and the book's page: your answer gives one Borrow behaviour for the pages.
- On the web, no copy on the shelf disables Borrow, so checks 1 to 3 never run there: inferred from your answers.
- Six checks don't fit a lane of four cards: the account check (signed in, member account), which never refuses a member, moved to the footer. Say if you would rather have two slides: who can borrow, and when a member can.

- Entry points: WEB, "Borrow button", on the catalog and on each book's page, actor <!-- REVIEW -->; API, "Loans API", POST /api/loans, integration <!-- REVIEW -->
- Conditions: all must pass (AND), checked in this order, the first failure stops: 1 unpaid fines less than 5.00 (5.00 or more is refused; an overdue book still out adds nothing); 2 fewer than 3 books on loan (a member with 3 is refused); 3 this book not already on loan to the member; 4 at least one copy on the shelf. Checked before 1: signed in, and a member account rather than staff <!-- REVIEW -->
- Flows: a signed-out visitor or a staff account stops before check 1; for a member each check runs only when the one before passed, and the first failure decides the message. On the web, no copy on the shelf disables Borrow first, so checks 1 to 3 never run <!-- REVIEW -->; the API runs all four in order.
- Outcomes: pass "Loan created" (WEB, API): due in 14 days, one copy off the shelf; block "Refused with the check's message" (WEB for checks 1 to 3; API 403 FINES_UNPAID, or 409 LOAN_LIMIT_REACHED, ALREADY_BORROWED, NO_COPIES_AVAILABLE); block "Borrow button disabled" (WEB, check 4); visitors and staff in the footer: "Sign in to borrow" or no button on the web, 401 or 403 MEMBERS_ONLY on the API <!-- REVIEW -->. Left off: 404 and 422 (no such book, invalid request), which are request errors, not part of the rule.
- Colour meaning: standard: green can borrow, red can't borrow; the "Not counted" pill is neutral grey.

## Slide content
Kicker: DEMO LIBRARY · LOANS · BORROWING                     Note: REQ-001 · rules 1-4, 6, 7, 9
Title: When a member can borrow a book
Subtitle: A signed-in member can borrow a book only when **all four checks pass**.

ENTRY POINTS
[WEB] Borrow button · On the catalog and on each book's page <!-- REVIEW -->
[API] Loans API · Any client signed in as a member · POST /api/loans <!-- REVIEW -->

CHECKS                                                       (In this order)
1 Unpaid fines [FINES] · The member owes **less than 5.00** in fines; paying them lifts the block at once. · Not counted: Overdue books still out
2 Loan limit [LIMIT] · The member has **fewer than 3 books** on loan right now.
3 One copy each [SAME BOOK] · The member doesn't **already have this book** on loan.
4 Copy on the shelf [SHELF] · At least one copy of the book is **on the shelf**.

OUTCOME
pass  Loan created [WEB] [API] · Due in 14 days; copy leaves the shelf
----- First failing check decides -----
block Refused with the check's message [WEB] [API] · API: 403 for fines, 409 for the others
block Borrow button disabled [WEB] · No copy on the shelf: nothing to press <!-- REVIEW -->

Footer: **Before check 1**, visitors see "Sign in to borrow" (API: 401) and staff see no button (API: 403 MEMBERS_ONLY). <!-- REVIEW -->
Legend: Can borrow · Can't borrow
````

The user did not ask for an image-generation prompt, so the preview has none. Then:

```
Slide
Does the slide look right? Confirming writes docs/qa/req-001/req-001-rule-slide.json and .html.

1. Looks good: write the files
2. Edit something: tell me what to change
3. Type something else
```

Answer used: `1. Looks good`.

## Step 4: files written

`docs/qa/req-001/` held only the mindmap files, so nothing was overwritten and no `-v2` name was
needed. The skill wrote the confirmed content, without the REVIEW markers, to
`docs/qa/req-001/req-001-rule-slide.json` with `"theme": {"preset": "light"}`, and ran the bundled
script on it. `${CLAUDE_SKILL_DIR}` is the installed skill folder; this example used the
repository's copy, `skills/business-rule-slide`.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_slide.py" "docs/qa/req-001/req-001-rule-slide.json"
{
  "ok": true,
  "title": "When a member can borrow a book",
  "lanes": 3,
  "entry_points": 2,
  "conditions": 4,
  "outcomes": 3,
  "states": [
    "pass",
    "block"
  ],
  "theme": "light",
  "theme_overrides": [],
  "warnings": [],
  "written": [
    "docs/qa/req-001/req-001-rule-slide.html"
  ]
}
```

Exit code 0. No browser tool was available, so the slide was not opened to look for clipped or
wrapped text.

Its report:

```
Wrote the slide for REQ-001, "When a member can borrow a book":

- docs/qa/req-001/req-001-rule-slide.html: open it in any browser, offline, and press Download PNG (2x, 2560 x 1440) or Download SVG.
- docs/qa/req-001/req-001-rule-slide.json: the source. To change the slide, edit it and run the script again; don't edit the HTML by hand.

3 lanes: 2 entry points, 4 checks, 3 outcomes (can borrow, can't borrow), the light theme with no overrides. The script printed no warnings.
Not checked visually: no browser was available here, so open the HTML once and look for clipped or wrapped text before you use it.

Suggested title in your documentation: "REQ-001: when a member can borrow a book".

Next steps:
- test-strategy-mindmap: a test plan for the same rule. REQ-001 already has one: docs/qa/req-001/req-001-mindmap.txt.
- acceptance-criteria: turn that plan into Gherkin acceptance criteria.
```

Files written:

- `docs/qa/req-001/req-001-rule-slide.json`
- `docs/qa/req-001/req-001-rule-slide.html`
