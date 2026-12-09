# business-rule-slide

Turn one business rule into a slide you can drop into a deck, a ticket or a document.

```
/qa:business-rule-slide A member can borrow up to 5 items, and only with no overdue fines.
```

(Installed by copying the folder instead of using the plugin? The command is `/business-rule-slide`.)

## What it does

You give it a rule in any language, or a requirement file. It writes:

| File | Use it to |
|---|---|
| `docs/qa/<slug>/<slug>-rule-slide.html` | Open in a browser, offline. Download PNG (2x, 2560 x 1440) or SVG |
| `docs/qa/<slug>/<slug>-rule-slide.json` | The editable source. The HTML is always generated from it |

A rule not tied to a requirement goes to `<paths.reports>/` instead. The slide has up to three
lanes, read left to right: entry points, numbered conditions, outcomes. Outcomes carry the badge
of the entry point that produces them, and are coloured by state (allowed, blocked, needs review,
not applied). The slide is always in English.

## How it works

1. **Reads the rule**, and the code that enforces it only when you point to it.
2. **Checks for ambiguity**: unclear AND/OR, an "otherwise" with no outcome, a threshold with no
   comparator. It asks only what changes the slide.
3. **Shows an analysis** (entry points, conditions, flows, outcomes, colour meaning), with guesses
   marked for your review. You confirm or ask for edits. It can add a plain-words prompt for an
   image generator if you ask.
4. **Writes the spec and renders the HTML** with a bundled script that validates text length,
   card counts, badges and colour contrast.

## Configuration (optional)

Add a `slides:` block to `.qa-skills.yml` for your colours. Anything missing uses the neutral
built-in theme. See the [configuration reference](../../docs/configuration.md).

```yaml
paths:
  artifacts: docs/qa
  reports: docs/qa/reports
slides:
  preset: light            # light | dark
  logo_text: Acme QA
  font: "Inter, 'Segoe UI', sans-serif"
  colors:
    accent: "#4338CA"
```

All colour keys and the presets are listed in [references/themes.md](references/themes.md); the
spec format is in [references/slide-spec.md](references/slide-spec.md).

## Requirements

- Python 3.9+ (standard library only) to render. Without it the skill follows
  [references/manual-fallback.md](references/manual-fallback.md) and tells you.
- A browser to view and export. Nothing is downloaded: the file works from an email attachment.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "has N cards; at most 4 fit a lane" | Split the rule into two slides, or move a nuance to a pill or the footer |
| A text-length warning | Shorten the text; the slide never shrinks fonts to fit |
| A contrast warning | Change the named colour in `slides.colors` |
| Fonts look different from your brand | Use a stack of fonts installed on the viewer's machine; nothing is embedded |
| You edited the HTML by hand | Edit the `.json` and run `python3 scripts/render_slide.py <file>.json` again |
| The PNG looks blurry in a deck | It is exported at 2x; use Download SVG for vector output |
