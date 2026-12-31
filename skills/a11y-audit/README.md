# a11y-audit

Check pages and UI states against WCAG 2.2 in a real browser, and get one HTML report that says
what is wrong, who it affects and how to fix it.

```
/qa:a11y-audit the checkout page on STAGING
/qa:a11y-audit https://staging.example.com/loans --keyboard
/qa:a11y-audit the password reset flow, level A
```

(Installed by copying the folder instead of using the plugin? The command is `/a11y-audit`.)

## What you get

One self-contained HTML file, `docs/qa/reports/a11y-audit-<YYYY-MM-DD>.html`. It opens offline from
an email attachment.

- A **summary** in plain language: how many issues, how serious, who they block.
- **Issues ranked by impact** (critical, serious, moderate, minor), each with the elements, the
  WCAG 2.2 success criteria it breaks, who is affected and how to fix it. An issue seen on several
  pages (a shared header or component) is listed once, with its pages: one fix.
- **Needs review**: what the checks found but cannot judge alone, such as text over an image.
- The **WCAG 2.2 table** for level A or AA: per success criterion, issues found, needs review, no
  issues found by the automated checks, or not checked automatically.
- **What a person still has to check**, with the check for each criterion.
- Per page: reflow at 320 px, the keyboard walk result and, with Chrome, the Lighthouse score.
- Accepted exceptions, listed apart and never shown as clean.
- A chart of issues by impact per page, as SVG with Download PNG and Download SVG, plus its table.

## Honest by design

- Automated checks find only part of the accessibility problems. The report never says a page is
  "accessible" or "conformant", and lists the criteria a person must check.
- Every finding comes from the browser. Nothing is added from memory, and a criterion no rule
  covers is "not checked automatically", never "passed".
- What the checks cannot judge goes to "needs review", not to the issue count.
- The keyboard walk uses real Tab presses. Script-generated key events are never used.
- Credentials are never typed or stored: you sign in to the browser yourself.

## Which browser tool does it use

| Adapter | Lighthouse | Keyboard walk | Notes |
|---|---|---|---|
| Chrome DevTools MCP | Yes | Yes | The most complete. Needs Node.js and Chrome |
| Playwright MCP | No | Yes | Pre-1.0. Chrome, Firefox, WebKit or Edge |
| Safari MCP | No | Only with a key-press tool and Safari's "Press Tab to highlight each item" setting | Safari window must be in front |
| Manual | No | No | You paste the scan into your own browser console and paste the result back |

## How it works

1. Finds the browser tool the session has, and the pages and states to audit.
2. Per page or state: runs the scan in the page, runs Lighthouse (Chrome only), and checks reflow
   at 320 px wide.
3. Optionally walks each page with the Tab key and records where focus lands.
4. A bundled script merges the results, counts issues, builds the WCAG table and shows you a
   preview.
5. After you confirm, it writes the HTML report.

## Configuration (optional)

In `.qa-skills.yml`:

```yaml
paths:
  reports: docs/qa/reports
environments:
  - name: STAGING
    url: https://staging.example.com
default_environment: STAGING
a11y:
  adapter: chrome-devtools
  level: AA
  viewport: 1280x800
  pages:
    - name: Checkout
      path: /checkout
  states:
    - name: Checkout, coupon form open
      path: /checkout
      steps:
        - label: Open the coupon form
          do: "click the button named 'Have a coupon?'"
          done: { selector: "#coupon-code" }
  keyboard: false
  max_tab_stops: 50
  exceptions:
    - rule: color-contrast
      selector: "#promo-banner"
      reason: Brand colours under review, fix planned
      until: 2027-03-31
```

## Requirements

- One browser MCP server connected to the session (see the table), or a browser you can open the
  developer console in.
- Python 3.9 or later for the report script (standard library only). Without it, the skill writes a
  Markdown report by hand and says so.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "scanned while the page was hidden" | The browser window was in the background. Bring it to the front and run again |
| "the scan ran on .../login" | Not signed in. Sign in in the driven browser and run again |
| "the reflow probe saw a 500 px wide viewport" | The browser refused a 320 px window. With Chrome DevTools MCP use viewport emulation; the result was not used |
| Every link "never reached with the Tab key" | Safari without "Press Tab to highlight each item on a webpage". Turn it on and walk again |
| A rule shows "Not checked in this run" | Its check did not run: no keyboard walk, no reflow, or the check failed (see the caveats) |
| "the exception ... expired" | The `until` date passed: the issues are reported again. Fix them or renew the exception |

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/adapters.md` | Capability matrix and steps per browser tool |
| `references/wcag-map.md` | Every rule, the success criteria it maps to, and its limits |
| `references/audit-schema.md` | The JSON the script reads |
| `references/manual-checks.md` | How a person checks what automation cannot |
| `references/manual-fallback.md` | How to build the report without Python |
| `assets/collectors/a11y-scan.js` | Automated checks evaluated in the page |
| `assets/collectors/reflow-probe.js` | Sideways-scrolling check at 320 px |
| `assets/collectors/focus-probe.js` | Reads where focus lands during the keyboard walk |
| `scripts/render_a11y_report.py` | Validates the audit, computes, renders the HTML |
| `assets/template.html` | The report template |
