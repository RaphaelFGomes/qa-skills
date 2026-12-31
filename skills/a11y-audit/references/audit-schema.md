# Audit file

The JSON file `scripts/render_a11y_report.py` reads. The agent writes it; every collector result
in it stays exactly as the browser returned it, either inline or as the path of the file the
adapter saved it to.

## Example (shortened)

```json
{
  "title": "Accessibility audit: checkout",
  "subtitle": "STAGING, signed in as a test customer",
  "generated_at": "2026-12-30 14:03:11",
  "adapter": "chrome-devtools",
  "level": "AA",
  "conditions": { "environment": "STAGING", "viewport": "1280x800" },
  "notes": ["The cookie banner was closed before the scan."],
  "exceptions": [
    { "rule": "color-contrast", "selector": "#promo-banner", "page": "Cart",
      "reason": "Brand colours under review, fix planned", "until": "2027-03-31" }
  ],
  "targets": [
    {
      "name": "Cart",
      "url": "https://staging.example.com/cart",
      "scan": "/tmp/a11y-audit-2026-12-30/cart-scan.json",
      "reflow": { "probe": "reflow", "width": 320, "overflow": false, "offenders": [] },
      "lighthouse": { "mode": "navigation", "score": 0.91, "audits": [
        { "id": "color-contrast", "title": "Background and foreground colors do not have a sufficient contrast ratio.",
          "nodes": [ { "selector": "div.promo > p", "snippet": "<p class=\"promo-text\">", "explanation": "..." } ] }
      ] }
    },
    {
      "name": "Checkout, coupon form open",
      "kind": "state",
      "url": "https://staging.example.com/checkout",
      "steps": [ { "label": "Open the coupon form", "do": "click the button named 'Have a coupon?'",
                   "done": { "selector": "#coupon-code" } } ],
      "scan": { "collector": "a11y-scan", "version": 1, "url": "https://staging.example.com/checkout", "results": [] },
      "keyboard": {
        "install": { "probe": "focus", "installed": true, "focusables": ["#coupon-code", "#apply"] },
        "stops": [ { "is_body": false, "selector": "#coupon-code", "indicator": true } ],
        "completed": false,
        "escape_released": []
      }
    }
  ]
}
```

## Top level

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | Report title |
| `subtitle` | no | One line under the title (environment, role used) |
| `generated_at` | yes | From the browser: `() => new Date().toLocaleString('sv')`. Starts with `YYYY-MM-DD`; that date names the report and decides whether an exception expired |
| `adapter` | yes | `chrome-devtools`, `playwright`, `safari` or `manual` |
| `level` | yes | `A` or `AA` |
| `conditions` | no | Strings shown in the report: `environment`, `viewport`, `color_scheme`, `zoom`, or any other you actually set |
| `notes` | no | List of strings, added to the caveats: overlays closed, a state skipped at 320 px, an adapter limit |
| `exceptions` | no | Known issues accepted for now, below |
| `targets` | yes | Pages and states, below |

## Exceptions

| Field | Required | Meaning |
|---|---|---|
| `rule` | yes | A rule id from [wcag-map.md](wcag-map.md) |
| `reason` | yes | Why it is accepted. Shown in the report |
| `selector` | no | Only this element, as the report lists it. Without it, the whole rule |
| `page` | no | Only this target, by `name`. Without it, every target |
| `until` | no | `YYYY-MM-DD`. After this date the exception is ignored, the issues are reported again, and the script warns |

Accepted findings leave the counts and are listed in their own section. A success criterion whose
only issues are accepted shows "Issues found, accepted as exceptions", never "No issues found". An
exception that matches nothing produces a warning. Exceptions for level AA rules are ignored in a
level A audit.

## Targets

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Unique. Used in the report and by exceptions |
| `url` | yes | The full URL navigated to |
| `kind` | no | `page` (default) or `state` |
| `steps` | no | For a state: the steps as in the settings, `label`, `do`, `done` |
| `scan` | yes | The object `assets/collectors/a11y-scan.js` returned, or the path of the file the adapter saved it to |
| `reflow` | no | The object `assets/collectors/reflow-probe.js` returned at 320 px, or its file path |
| `keyboard` | no | The keyboard walk, below |
| `lighthouse` | no | Lighthouse's accessibility results, below |

A path is absolute, or relative to the folder of the audit file. The script reads the JSON object
in that file (text around the object, such as a heading the tool adds, is ignored).

### `keyboard`

| Field | Meaning |
|---|---|
| `install` | What `assets/collectors/focus-probe.js` returned before the first Tab (object or file path). Its `focusables` are the elements the walk should reach |
| `stops` | One object per Tab press: what `window.__a11yFocus.info()` returned, in order, untouched |
| `completed` | `true` only when the walk went all the way round: back to its first element, or, for a walk that began at the top of the page (its first element is `install.focusables[0]`), back to the page itself. The script checks it against the stops |
| `escape_released` | Selectors where Tab was stuck but Escape then let focus move on |

### `lighthouse`

| Field | Meaning |
|---|---|
| `mode` | `navigation` or `snapshot`, as passed to the tool |
| `score` | The accessibility category score as the tool gave it: 0 to 1, or 0 to 100. A value of 1 or less is read as a fraction |
| `audits` | The **failing** accessibility audits only: `id`, `title`, and `nodes` with `selector`, `snippet` and `explanation` when the tool gave them |

## What the collectors return

- **Scan**: `collector: "a11y-scan"`, `version`, `url` (where the scan really ran), `title`,
  `lang`, `viewport` (`w`, `h`), `ua`, `hidden`, `truncated` (a size cap was hit), `focus_checked`,
  `elapsed_ms`, `errors` (checks that threw: `rule`, `message`), and `results`: one entry per rule
  and outcome, `rule`, `outcome` (`fail`, `review` or `pass`), `count` (exact), `nodes` (at most 20:
  `selector`, `snippet` of at most 200 characters, optional `data` and a `why` code). Every rule
  that ran has a `pass` entry, even with a count of 0.
- **Reflow probe**: `probe: "reflow"`, `url`, `width` (the page's client width), `viewport_width`,
  `scroll_width`, `overflow`, `hidden`, and up to 15 `offenders` (`selector`, `snippet`, `right`,
  `width`, `two_d`: a table, code block, media or diagram, or something containing one).
- **Focus probe**: the install result is `probe: "focus"`, `installed`, `url`, `hidden`,
  `viewport`, `focusables` (selectors, one radio button per group, at most 300). Each `info()` is
  either `{ "is_body": true }` (nothing in the page has focus) or `selector`, `snippet`, `role`,
  `name`, `rect` (page coordinates), `indicator` (the element or its parent looks different from
  before the walk; `null` when unknown), `focus_visible`, `obscured`, `obscured_by`, `in_viewport`,
  `tabindex`.

## What the script derives

1. **Per target**: scan results, plus `reflow` (fail when ordinary content scrolls sideways;
   review when only tables, code, media or diagrams do, or when the cause was not found), plus the
   keyboard walk (`keyboard-trap`, `focus-order`, `keyboard-unreachable`, and walk-based
   `focus-visible` and `focus-obscured`), plus Lighthouse. A Lighthouse audit whose id is a rule
   id merges into that rule: where the scan already failed the rule on that target, the scan's
   count is kept and Lighthouse's count is shown as a cross-check; elsewhere Lighthouse's nodes are
   added. Other failing audits are listed apart, not counted.
2. **Level**: an A audit drops the rules that map only to level AA criteria, and says how many
   findings that removed.
3. **Exceptions**, as above.
4. **Site-wide issues**: the same rule, selector, snippet and details on two or more targets become
   one issue, listed once with the targets it was seen on (a shared header or component: one fix).
5. **Counts**: distinct issues (a site-wide issue counts once) and occurrences (per target), by
   impact; review findings apart.
6. **WCAG table**: the status of each success criterion of the level, as described in
   [wcag-map.md](wcag-map.md).
7. **Headline and summary points**, built from the counts and the rules' fixed texts.

## Validation

**Errors** (exit 1, nothing written): missing or malformed fields above; duplicate target names; a
`generated_at` that does not start with a date; an unknown `adapter` or `level`; a scan that is not
the scan collector's output; a result produced while the page was hidden; a result file that
cannot be read; an exception without `rule` or `reason`, or with a malformed `until`.

**Warnings** (exit 0, shown in "Needs your review"): a scan that ran on another URL than the
target (sign-in page or redirect); a check that threw an error; a reflow probe that did not see a
viewport about 320 px wide (its result is not used); a walk marked complete that never came back
to the start; an expired exception; an exception that matched nothing; a rule id the script does
not know (collector and script from different versions).

## Summary on stdout

`ok`, `level`, `adapter`, `browser`, `headline`, `issues`, `instances`, `by_impact`, `review`,
`site_wide`, `accepted`, `lighthouse_other`, `hidden_by_level`, `targets` (per target: `issues`,
`review`, `rules_failing`, `reflow`, `keyboard`, `lighthouse_score`), `top_issues` (up to 8: `rule`,
`title`, `impact`, `scope`, `count`, `first`), `sc` (criteria per status), `needs_human` (the
criteria no automated check covered), `warnings`, `written`. On errors: `ok: false` and `errors`.
