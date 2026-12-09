# Plain-text copy — manual fallback

Use this file **only** when `scripts/render_plain_text.py` cannot run (no Python 3, or the script is
missing). The script is the preferred path: it validates the `.md` and guarantees the `.txt` says
exactly the same thing. When you fall back, tell the user the `.txt` was written by hand.

The `.txt` has the same stem as the `.md` (`<slug>-acceptance-criteria.txt`) and sits next to it.

## Transformation, part by part

| In the `.md` | In the `.txt` |
|---|---|
| `# <title>` | The title in UPPERCASE, then one blank line |
| `- <Label>: <value>` metadata lines | `<Label>: <value>`, backticks removed |
| `## <Section>` | Two blank lines, the section name in UPPERCASE, one blank line |
| `### AC <n>. <title>` | `AC <n>. <title>`. Between two ACs of the same section: two blank lines |
| The tag line (`@e2e @smoke`) | `Tags: @e2e @smoke` on the line after the AC title; no line when there are no tags |
| `Scenario:` / `Scenario Outline:` line | Dropped: the AC title above says the same. In its place, one blank line before the steps |
| Steps | `  <Keyword> <text>`: two spaces, then the step exactly as written |
| Data table under a step | One line per row, four spaces, cells joined by `; ` (`    Notebook; 2`) |
| Doc string under a step | The `"""` lines and the content, four spaces in |
| `Examples:` and its table | A blank line, `  Examples:`, then one line per data row, four spaces in, as `<column>: <value>` pairs joined by `; ` (`    coupon state: expired; error code: COUPON_EXPIRED`). The header row itself is not written |
| `## Open questions` items `1. <text>` | `Q1. <text>`, one per line |

End the file with a single newline.

## Final check

Search the `.txt` before writing it. None of these may appear; if one does, rephrase the `.md`
and transform again:

- a backtick, `**`, `__`, `~~`, `|`, `<!--`, or `](`;
- a line that starts (after spaces) with `# `, `> `, `- `, `* `, `+ `, or a number followed by
  `. ` or `) `;
- a line made only of `-`, `=`, `_` or `*`;
- a line indented four or more spaces right after a blank line (it would render as a code block).

`<placeholders>` from Scenario Outlines are allowed: they are Gherkin, not Markdown.

## Example

```gherkin
@api
Scenario Outline: A coupon that cannot be used is rejected with the reason
  Given a shopper has a cart with a subtotal of "$80.00"
  When the shopper applies a coupon that is <coupon state>
  Then the coupon is rejected with error code "<error code>"

  Examples:
    | coupon state | error code     |
    | expired      | COUPON_EXPIRED |
```

under `### AC 4. A coupon that cannot be used is rejected with the reason` becomes:

```
AC 4. A coupon that cannot be used is rejected with the reason
Tags: @api

  Given a shopper has a cart with a subtotal of "$80.00"
  When the shopper applies a coupon that is <coupon state>
  Then the coupon is rejected with error code "<error code>"

  Examples:
    coupon state: expired; error code: COUPON_EXPIRED
```
