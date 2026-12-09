# Themes

The slide has a neutral built-in theme. Branding is optional and comes from the `slides:` block
of `.qa-skills.yml`; the skill copies it into the spec's `theme` object. A user's message wins over
the file.

```yaml
slides:
  preset: light            # light | dark
  logo_text: Acme QA       # top-right label, one line, at most 40 characters
  font: "Inter, 'Segoe UI', sans-serif"
  font_mono: "Menlo, monospace"
  colors:
    accent: "#4338CA"
    background: "#FFFFFF"
```

Rules: the font stack must use fonts installed on the viewer's machine (nothing is downloaded);
colours are `#RGB`, `#RRGGBB` or `#RRGGBBAA`; `background_end` set to an empty string removes the
gradient. A logo is text only: the file stays self-contained.

## Colour keys

| Key | Used for |
|---|---|
| `background`, `background_end` | Slide background (diagonal gradient between the two) |
| `surface` | Card fill |
| `border` | Card and divider lines |
| `text`, `muted` | Primary and secondary text |
| `accent` | Kicker, condition numbers, highlighted phrases |
| `pass`, `block`, `warn`, `skip` | Outcome states |
| `actor`, `batch`, `integration` | Entry-point badges by kind |

## Presets

| Key | `light` | `dark` |
|---|---|---|
| `background` | `#FFFFFF` | `#0F172A` |
| `background_end` | `#EEF2FF` | `#312E81` |
| `surface` | `#F8FAFC` | `#FFFFFF14` |
| `border` | `#E2E8F0` | `#FFFFFF33` |
| `text` | `#0F172A` | `#F8FAFC` |
| `muted` | `#475569` | `#CBD5E1` |
| `accent` | `#4338CA` | `#FACC15` |
| `pass` | `#15803D` | `#4ADE80` |
| `block` | `#B91C1C` | `#F87171` |
| `warn` | `#B45309` | `#FBBF24` |
| `skip` | `#64748B` | `#94A3B8` |
| `actor` | `#2563EB` | `#60A5FA` |
| `batch` | `#7C3AED` | `#C084FC` |
| `integration` | `#0E7490` | `#22D3EE` |

The script checks contrast and warns when text, muted text or the accent is hard to read on the
background or the card (below 4.5:1 for text, 3:1 for the accent). Fix the colour rather than
ignore the warning.
