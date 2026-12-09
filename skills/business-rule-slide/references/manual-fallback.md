# Manual fallback (no Python)

Use this only when Python 3 is not available. Tell the user you did.

1. Write the spec JSON as usual (`<slug>-rule-slide.json`), keeping every limit in
   [slide-spec.md](slide-spec.md): check the card counts, text lengths and badges yourself,
   because nothing validates them.
2. Read `assets/template.html` from this skill.
3. Make a copy at `<folder>/<slug>-rule-slide.html` with these four placeholders replaced:

   | Placeholder | Replace with |
   |---|---|
   | `{{TITLE_TEXT}}` | The title, HTML-escaped, without `**` |
   | `{{SPEC_JSON}}` | The normalised spec: all keys of the example in slide-spec.md present (empty strings and lists for missing ones), `entry` as a list, `legend` as a list of `{"state", "label"}` for the states used, `lanes` with the three names |
   | `{{THEME_JSON}}` | `{"font", "font_mono", "logo_text", "colors": {...}}` with every colour key filled from the preset table in [themes.md](themes.md) plus the user's overrides |
   | `{{FILE_STEM_JSON}}` | The file name without extension, as a JSON string |

4. In the injected JSON, replace `<`, `>` and `&` with `\u003c`, `\u003e` and `\u0026` so no text can
   close the script element.
5. Do not change anything else in the template.
6. State that the HTML was built by hand and unvalidated, and open it in a browser if you can.
