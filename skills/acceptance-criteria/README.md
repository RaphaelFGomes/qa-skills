# acceptance-criteria

Turn a QA mindmap into Gherkin acceptance criteria, saved as Markdown for the repo and as plain
text that pastes cleanly into any wiki or ticket.

```
/qa:acceptance-criteria docs/qa/chk-210/chk-210-mindmap.txt
/qa:acceptance-criteria CHK-210 @docs/requirements/chk-210-coupons.md
```

(Installed by copying the folder instead of using the plugin? The command is `/acceptance-criteria`.)

## What you get

| File | Use it to |
|---|---|
| `docs/qa/<slug>/<slug>-acceptance-criteria.md` | Commit it, link it from a pull request, read it on GitHub. Each AC is a `gherkin` block you can paste into a `.feature` file |
| `docs/qa/<slug>/<slug>-acceptance-criteria.txt` | Paste into a wiki page, a ticket or a document. It has zero Markdown syntax, so nothing shows up as stray `**`, `##` or table pipes |

The `.md` is the source of truth. The `.txt` is generated from it by a bundled script, so the two
always say the same thing.

## What an AC looks like

````markdown
## Cart page

### AC 1. A valid coupon reduces the order total

```gherkin
@e2e
Scenario: A valid coupon reduces the order total
  Given a shopper has a cart with a subtotal of "$80.00"
  And the coupon "SAVE10" gives 10% off
  When the shopper applies the coupon "SAVE10"
  Then the order summary shows the line "Coupon SAVE10: -$8.00"
  And the order total is "$72.00"
```
````

And in the `.txt`:

```
CART PAGE

AC 1. A valid coupon reduces the order total
Tags: @e2e

  Given a shopper has a cart with a subtotal of "$80.00"
  And the coupon "SAVE10" gives 10% off
  When the shopper applies the coupon "SAVE10"
  Then the order summary shows the line "Coupon SAVE10: -$8.00"
  And the order total is "$72.00"
```

ACs are grouped by the mindmap's areas and numbered `AC 1`, `AC 2`… across the whole document, so
"AC 7" means the same thing in every conversation. A full example is in
[references/ac-format.md](references/ac-format.md).

## Which test cases become ACs

An acceptance criterion states behaviour that must hold, whatever layer will test it. So almost
every case becomes an AC, and its layer travels with it as a Gherkin tag:

| Mindmap tag | Becomes | Why |
|---|---|---|
| `[E2E]`, `[API]`, `[E2E-COSTLY]` | An AC tagged `@e2e`, `@api`, `@e2e-costly` | Behaviour the product must have |
| `[MANUAL]` | An AC tagged `@manual` | Someone still has to accept it; the tag tells runners and automation to leave it to a person |
| `[UNIT]` | An AC tagged `@unit`, **only** if it states a rule a user or API client can see (a calculation, a validation, a format) | Code-level cases (a component, a prop) aren't acceptance criteria; the preview lists them as "Left out" |

The tags let BDD runners, the E2E and API skills, and test-management tools pick or skip
scenarios by layer. Cases whose expected results apply one check to several inputs become a
**Scenario Outline** with one Examples row per input.

## How it works

1. **Reads the mindmap** (`.txt`, `.mm`, `.html`, or an image or PDF) and, if you have it, the
   requirement and prototypes for exact wording and values. Older mindmaps (`Outlines`,
   `Data mass`, no `[API]` tag) work too.
2. **Writes one declarative scenario per case**: the starting state, one action, and one `Then`
   per expected result, in the product's own terms. No clicks, selectors or URLs.
3. **Shows a preview** with counts per tag, items it inferred (marked `<!-- REVIEW -->`), cases
   it left out and why, possible outline merges, and open questions. You confirm or ask for edits.
4. **Writes both files** as soon as you confirm.

It never adds a case or an outcome the mindmap doesn't have. With no mindmap, it suggests running
[`test-strategy-mindmap`](../test-strategy-mindmap) first instead of guessing the cases from the
requirement.

## Configuration (optional)

Add any of these to `.qa-skills.yml` at your repo root. See the
[configuration reference](../../docs/configuration.md).

```yaml
project:
  glossary: [SKU, PDP]           # terms kept verbatim
paths:
  artifacts: docs/qa             # where mindmaps and ACs live
  requirements: docs/requirements
roles:
  default: shopper               # the actor when the requirement names none
```

## Requirements

- Python 3.9+ to generate the `.txt` (standard library only). Without Python, the skill writes it
  by hand following the same rules and tells you.
- No MCP server needed.

## Troubleshooting

| Symptom | Fix |
|---|---|
| The wiki shows `**` or `##` | You pasted the `.md`. Paste the `.txt` instead. |
| You edited the `.md` by hand | Regenerate the `.txt`: `python3 scripts/render_plain_text.py <file>.md`. It also checks the numbering, the outline placeholders and the Markdown-free output. |
| "heading title and scenario name differ" | Each `### AC n. <title>` must match its `Scenario:` line exactly. Fix one of them and run the script again. |
| "would contain a table pipe" (or backtick) | A step contains a pipe character or a backtick, which would show as Markdown in the `.txt`. Rephrase the step. |
| It refuses to work from the requirement alone | By design: run `test-strategy-mindmap` first, review the cases, then run this skill on the mindmap. |
| Your BDD runner should skip manual scenarios | Filter on the tag, for example exclude `@manual` in your runner's tag expression. |
