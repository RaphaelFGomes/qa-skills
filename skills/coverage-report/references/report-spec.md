# Report spec (input to `render_report.py`)

The renderer computes every number from the coverage JSON. The spec carries only what a script
cannot know: settings pinned by the team and the plain-language words the skill wrote after
reading the repo. Every key is optional; a section without input is left out and listed under
`missing_narrative` in the script's summary.

```json
{
  "title": "Test Coverage Report",
  "project": "Library Lending",
  "scope": "whole repository",
  "source": {"kind": "fresh"},
  "thresholds": {
    "default": {"lines": 80, "source": ".qa-skills.yml"},
    "web": {"lines": 75, "branches": 55, "source": "web/vitest.config.ts"}
  },
  "areas": {"web": {"label": "Storefront", "meaning": "Late fees are the weakest part."}},
  "verdict_sentence": "Two of three areas miss their bar; late fees are the main exposure.",
  "working_well": ["Catalog search is well exercised."],
  "risks": [{"area": "Billing", "text": "Invoice totals are mostly untested."}],
  "next_steps": [{"action": "Test invoice totals", "why": "Largest gap", "effort": "Medium"}],
  "worklist": {
    "min_zero_lines": 10,
    "tests": {"billing/src/.../InvoiceService.java": {"test": "Unit tests for totals, modelled on the FeeCalculator tests", "effort": "M"}}
  },
  "e2e_inventory": [{"suite": "Browser flows", "framework": "Playwright", "specs": 12, "scenarios": 31, "areas": "checkout, loans", "status": "partial"}],
  "e2e_missing": [{"feature": "Hold expiry", "scenario": "Hold expires after the pickup window", "note": "No spec mentions it"}],
  "unmeasured": [{"area": "Barcode scanner", "reason": "Needs a device simulator"}],
  "static": {"layers": [{"layer": "Unit presence, web", "unit": "modules", "denominator": ["..."], "covered": ["..."], "confidence": "low", "note": ""}]},
  "notes": ["Figures come from the full suite, not the smoke script."]
}
```

| Key | Notes |
|---|---|
| `source.kind` | `fresh` (you ran it), `cached` or `ci` (read from disk). `source.note` overrides the subtitle text |
| `thresholds.<package>` | Metric name to percentage. `source` says where it was read. A package without an entry uses `thresholds.default`, else 80% on its primary metric, shown as "a stated default, not a project rule" |
| `areas.<package>.label` | Business name for the manager half. The technical name stays in the appendix |
| `worklist.tests` | Keyed by repo-relative file path. The test to add is found by reading a neighbouring existing test, never invented |
| `e2e_inventory[].status` | `covered`, `partial`, `none`, or omit for "inventory only". Counts are never turned into a percentage |
| `static.layers` | `denominator` and `covered` are lists of names. The script computes the counts and the untested list (denominator minus covered). A layer with `confidence: "low"` is flagged as heuristic |
| `<!-- REVIEW -->` | Markers inside any string are removed and counted in `review_markers_removed` |

## Lights

| Light | Rule |
|---|---|
| green, well tested | every gated metric at least 10 points above its threshold |
| amber, thin margin | passes, but some gated metric is within 10 points of its threshold |
| red, at risk | some gated metric is below its threshold |
| grey | nothing measurable |

A threshold of 100 has no amber band. The overall verdict is the worst light of the measured areas.
Static presence maps use green at 90% or more, amber at 60% or more, red below, as stated defaults.
