# test-strategy-mindmap

Turn a requirement into a reviewed QA test strategy, saved as a mindmap in three synced formats.

```
/qa:test-strategy-mindmap @docs/requirements/checkout-coupons.md
```

(Installed by copying the folder instead of using the plugin? The command is `/test-strategy-mindmap`.)

## What you get

| File | Use it to |
|---|---|
| `docs/qa/<slug>/<slug>-mindmap.txt` | Paste into Miro (or Whimsical, XMind…): each tab becomes a level |
| `docs/qa/<slug>/<slug>-mindmap.html` | Open in any browser, offline. Download PNG/SVG, copy any line |
| `docs/qa/<slug>/<slug>-mindmap.mm` | Open in [Freeplane](https://www.freeplane.org/) or FreeMind, or import into XMind |

The `.txt` is the source of truth. The `.html` and `.mm` are generated from it by a bundled script,
so the three files always match.

## What's in the mindmap

```
PROJ-123 - Apply discount coupons at checkout
	Strategy        which test layer covers what
	Risks           what could break, and where
	Test data       the data states the cases need
	Environments    where the tests run
	Scenarios
		Happy path      grouped by page / screen / endpoint
		Edge cases      negative paths, limits, errors, permissions
		Non-functional  performance, security, accessibility (only when relevant)
	Open questions  gaps in the requirement (only when there are any)
```

Every test case is tagged with the layer that should prove it:

| Tag | Meaning |
|---|---|
| `[E2E]` | Automate through the UI |
| `[API]` | Automate below the UI: API, service, integration |
| `[E2E-COSTLY]` | Automatable, but costs more than it's worth |
| `[UNIT]` | Unit or component level |
| `[MANUAL]` | Needs a human |

These tags drive the next skills: `e2e-cypress`, `e2e-playwright` or `e2e-selenium` automates the
`[E2E]` cases, `api-cypress` or `api-playwright` the `[API]` ones. The full format is in [references/mindmap-format.md](references/mindmap-format.md).

## How it works

1. **Reads every source you give it**: a requirement file, pasted text, an issue (through your
   tracker's MCP server or CLI, if available), prototypes, notes.
2. **Analyses the requirement**: actors, rules, states, data, side effects, and what existing
   behaviour the change touches. It applies boundary values, decision tables and state
   transitions where they're relevant.
3. **Shows a preview** with counts, items it inferred rather than read (marked
   `<!-- REVIEW -->`), and open questions. You confirm or ask for edits.
4. **Writes the three files** as soon as you confirm.

It never invents an ID, a rule or a test case. Anything it can't find in the sources becomes an
open question.

## Configuration (optional)

Add any of these to `.qa-skills.yml` at your repo root. Anything missing is discovered or asked
once. See the [configuration reference](../../docs/configuration.md).

```yaml
project:
  glossary: [SKU, PDP]      # terms kept verbatim
paths:
  artifacts: docs/qa
environments:
  - name: DEV
  - name: STAGING
```

## Requirements

- Python 3.9+ to render the `.html` and `.mm` (standard library only). Without Python, the skill
  generates them by hand and tells you.
- No MCP server needed. A tracker integration is only used if you pass an issue instead of a file.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Miro pastes everything at one level | The text must use tabs. Paste the `.txt` content, not the preview from a chat window that converted tabs to spaces. |
| Validation error "indentation contains spaces" | Someone edited the `.txt` with an editor that inserts spaces. Convert them to tabs and run `python3 scripts/render_mindmap.py <file>.txt` again. |
| You edited the `.txt` by hand | Regenerate the other two: `python3 scripts/render_mindmap.py <file>.txt`. |
| Old mindmaps use `Data mass` / `Outlines` | They are still accepted by every skill. New mindmaps use `Test data` / `Edge cases`. |
