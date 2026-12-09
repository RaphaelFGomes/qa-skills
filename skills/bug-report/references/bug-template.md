# Bug report format

The title and the body are strict on purpose: fixed tags and fixed uppercase headers make bugs
greppable in any tracker (`grep "^SEVERITY: Critical"`, a search for `[BUG][BACK]`).

## Contents

- [Title](#title)
- [Body](#body)
- [Severity and priority](#severity-and-priority)
- [Writing rules](#writing-rules)
- [Example](#example)

## Title

```
<prefix><LAYER><MODULE><SUB-MODULE> Short summary
```

Each tag is upper case, in square brackets, with no space between tags, followed by one space and
the summary. Example: `[BUG][FRONT][CHECKOUT][PAYMENT] Coupon field rejects valid codes`.

| Part | Source | Rule |
|---|---|---|
| `<prefix>` | `bug_report.title_prefix`, default `[BUG]` | `""` means no prefix |
| `<LAYER>` | `bug_report.layers`, default `FRONT`, `BACK`, `INFRA` | Where the defect lives: `FRONT` is the UI or client, `BACK` the server or API, `INFRA` environment, deploy or CI. `layers: []` drops this tag. |
| `<MODULE>` | `bug_report.modules` | Optional. The product's own area name. Never invent one: use the list, the requirement, or the repo's own structure, and flag a guess with `<!-- REVIEW -->`. |
| `<SUB-MODULE>` | `modules[].sub` | Optional, only under a module. |
| Summary | The symptom | Present tense, at most about 80 characters, no trailing period, names the symptom and not the guessed cause: `Coupon field rejects valid codes`, not `Regex bug in coupon validator`. |

If the bug spans several modules, tag the most specific one. A configured list is a whitelist: a
value outside it is flagged for review rather than silently accepted.

## Body

Section headers are on their own line, upper case, ending with a colon. Lists are numbered
`1.`, `2.`. Keep the order and the names. Omit a section only where noted.

```
STEPS TO REPRODUCE:
1. <one concrete action per step, starting from a known state>
2. ...

EXPECTED RESULT:
1. <what should happen, from the requirement or the documented behaviour>

ACTUAL RESULT:
1. <what happens instead: exact message, status code, value>

ENVIRONMENT:
- Environment: <name from environments[]>
- URL: <url or api_url from environments[], when known>
- Role: <role from roles.all>
- Build or version: <only when known>
- Browser, OS or device: <only when known; omit the line otherwise>
- Test data: <accounts, records, payloads, without secrets>

EVIDENCE:
1. <screenshot, video, trace, log excerpt, failing test with its command>

SEVERITY: <value from bug_report.severity>
PRIORITY: <value from bug_report.priority>
REPRODUCIBILITY: <Always | Intermittent | Once | Not tried>

NOTES:
1. <links to the requirement or spec, suspected cause labelled as a suspicion, workaround>
```

Rules for each section:

- **STEPS TO REPRODUCE**: a stranger can follow them. Name pages, buttons and fields as the
  product names them, write buttons in square brackets (`[Apply]`), roles in quotes
  (`"admin"`). One action per step. Start from a state that exists (logged in as which role, on
  which page, with which data).
- **EXPECTED RESULT** / **ACTUAL RESULT**: same length, same subject, so they can be compared line
  by line. Quote exact texts and values. Expected comes from a source (requirement, acceptance
  criterion, documented behaviour, an earlier version); if there is none, say
  `Not specified in any requirement found` in NOTES and flag it.
- **ENVIRONMENT**: `environments[]` supplies the names and URLs. Never write a URL that is not
  in the user's message, the config or the failing test's own configuration.
- **EVIDENCE**: only what exists. Never describe a screenshot that was not provided. A line that
  says `none yet` is honest and valid. See
  [evidence-from-tests.md](evidence-from-tests.md) for failing tests.
- **REPRODUCIBILITY**: `Always` only if it was reproduced more than once in the information given;
  otherwise `Not tried` or what the reporter said. Do not claim `3/3` unless it was run.
- Redact secrets: tokens, passwords, cookies, `Authorization` headers and personal data never go
  into the report. Write `<redacted>`.

## Severity and priority

Two different questions. **Severity** is how bad the defect is. **Priority** is how soon it
should be fixed, and is usually the team's call. The reporter proposes both; the preview flags
them for review unless the user stated them.

Default severity scale (replace it with `bug_report.severity`):

| Severity | Meaning |
|---|---|
| Critical | Data loss or corruption, a security hole, a payment or legal failure, or a core flow blocked for everyone with no workaround |
| Major | A main feature fails or gives wrong results for many users; a workaround exists but is costly |
| Minor | A secondary feature or an edge case fails; an easy workaround exists |
| Trivial | Cosmetic: wording, alignment, a typo, with no functional effect |

Default priority scale (replace it with `bug_report.priority`): `P1` fix now, `P2` this sprint
or release, `P3` soon, `P4` when convenient. If the user gives a scale with more or fewer levels,
use theirs.

The two lines always appear in the body, so the information survives in any tracker. Set the
tracker's own severity or priority field **only** when its allowed values were read from the
tracker (see [trackers.md](trackers.md)); never guess a value.

## Writing rules

- English, whatever language the report came in. Glossary terms (`project.glossary`) stay
  verbatim; so do exact UI texts, even if they are in another language.
- State facts, mark suspicion. A guess about the cause goes in NOTES, prefixed `Suspected:`.
- One bug per report. If the description holds two defects, propose two reports.
- Preview-only markers: `<!-- REVIEW -->` is shown in the preview and removed before anything is
  created.

## Example

```
[BUG][FRONT][CHECKOUT][COUPONS] Valid coupon code is rejected as invalid

STEPS TO REPRODUCE:
1. Log in as "shopper" and add any item to the cart.
2. Open the cart page.
3. Type SAVE10 in the coupon field and click [Apply].

EXPECTED RESULT:
1. The order summary shows the line "Coupon SAVE10: -10%".

ACTUAL RESULT:
1. The message "This coupon is not valid" appears and the total does not change.

ENVIRONMENT:
- Environment: STAGING
- URL: https://staging.example.com
- Role: shopper
- Test data: coupon SAVE10 (active, 10% off, no minimum)

EVIDENCE:
1. Screenshot of the cart page after step 3 (attached).

SEVERITY: Major
PRIORITY: P2
REPRODUCIBILITY: Always

NOTES:
1. Acceptance criterion AC 1 in docs/qa/chk-210/chk-210-acceptance-criteria.md.
2. Suspected: the coupon lookup is case sensitive. Not confirmed.
```
