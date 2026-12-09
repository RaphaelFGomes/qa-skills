# Slide spec

The spec is one JSON file, `<slug>-rule-slide.json`. It is the source of truth: the HTML is
always regenerated from it with `scripts/render_slide.py`. Unknown keys are ignored with a
warning.

## Example

```json
{
  "kicker": "Library loans · Borrowing",
  "title": "Loan limit per member",
  "subtitle": "A member can **borrow up to 5 items** at once, and only with no overdue fines.",
  "note": "Rule LB-12",
  "order_hint": "Evaluated in order",
  "entry": [
    {"badge": "DESK", "kind": "actor", "name": "Librarian at the desk", "detail": "Scans the member card", "code": "LoanService.checkout()"},
    {"badge": "SYNC", "kind": "integration", "name": "Partner library import", "detail": "Nightly job"}
  ],
  "conditions": [
    {"tag": "Limit", "name": "Active loans", "text": "Active loans plus new items must be **at most 5**.",
     "pills_label": "Skipped when", "pills": [{"text": "Staff card", "state": "skip"}]},
    {"tag": "Fines", "name": "Overdue fines", "text": "The member must have **no unpaid overdue fine**."}
  ],
  "outcomes": [
    {"state": "pass", "name": "Loan recorded", "detail": "Due date set to 21 days", "badges": ["DESK", "SYNC"]},
    {"separator": "Any condition fails"},
    {"state": "block", "name": "Loan refused", "detail": "Reason shown to the member", "badges": ["DESK"]},
    {"state": "warn", "name": "Partial import", "detail": "Rejected rows listed in the log", "badges": ["SYNC"]}
  ],
  "footer": "Fines are checked **before** the limit when both fail.",
  "legend": {"pass": "Loan allowed", "block": "Refused", "warn": "Partial"},
  "theme": {"preset": "light"}
}
```

## Fields

| Field | Required | Limit | Notes |
|---|---|---|---|
| `title` | yes | 60 chars | The rule, in a few words |
| `kicker` | no | 60 chars | Context breadcrumb, drawn in capitals |
| `subtitle` | no | 110 chars | One line; `**phrase**` is highlighted |
| `note` | no | 40 chars | Top right, for example a rule or release label |
| `lanes` | no | 24 chars each | Rename `entry`, `conditions`, `outcomes` (defaults: Entry points, Conditions, Outcome) |
| `order_hint` | no | 32 chars | Pill on the conditions lane, for example "Evaluated in order" |
| `entry` | no | 4 cards | Omit it for a single actor: the lane disappears |
| `conditions` | yes | 4 cards | Numbered in the order given |
| `outcomes` | yes | 4 cards, 2 separators | At least one card |
| `footer` | no | 120 chars | The one nuance that did not fit a card; `**` highlight allowed |
| `legend` | no | 24 chars each | Rename legend labels by state; only states in use are shown |
| `theme` | no | | See [themes.md](themes.md) |

Every string is one line. `**...**` highlighting is drawn only in `subtitle`, `conditions[].text`
and `footer`; the markers must be balanced.

### `entry[]`

`badge` (required, capitals, digits, hyphens, at most 8 chars, unique), `kind` (`actor`, `batch`
or `integration`; default `actor`), `name` (required, 5 words), `detail` (8 words), `code` (40
chars, drawn in monospace; use it for a function or endpoint the user pointed to, never a guess).

### `conditions[]`

`name` (required, 5 words), `text` (required, one sentence, 16 words, with one decisive
`**phrase**`), `tag` (10 chars, short label such as "Limit"), `pills_label` (3 words) and `pills`
(at most 3, each `{"text": "...", "state": "pass|block|warn|skip|info"}`). Use pills for
exceptions ("Skipped when"), alternatives for an OR, and fallbacks.

### `outcomes[]`

A card: `state` (`pass`, `block`, `warn`, `skip`), `name` (required), `detail`, `badges` (entry
badges that produce this outcome; repeat them so both ends connect without arrows). Or a
separator: `{"separator": "Any condition fails"}`, which divides the happy outcome from the
failure ones.

## States and colours

| State | Meaning | When |
|---|---|---|
| `pass` | Allowed, saved | The positive terminal |
| `block` | Blocked, rejected | The negative terminal |
| `warn` | Partial, pending, needs review | Manual review, partial success |
| `skip` | Not applied, exempt | A check that does not apply |
| `info` | Neutral pill | An alternative or a remark |

Standard meaning is green for good and red for bad. Where a domain inverts it (for example a
rise in load is the alert), keep the state names and say so in the analysis and the legend labels.

## Layout shapes

- **Several surfaces, shared checks**: three lanes; repeat each badge on its outcomes.
- **One actor, chained AND conditions**: omit `entry`; number the conditions in evaluation order;
  one `pass` and one `block` outcome.
- **OR conditions**: keep them in one condition and show the alternatives as `info` pills.
- **Otherwise, manual review**: a `warn` outcome as the fallback.
- **Exceptions that disable a check**: `skip` pills under a "Skipped when" label, or a `skip`
  outcome when it is a terminal state.

Never put a person's name, personal data or a secret in a slide. Actors are a badge plus a name.
