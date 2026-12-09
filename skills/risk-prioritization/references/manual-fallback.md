# Manual fallback (no Python 3)

Use it only when `python3` is missing or the scripts cannot be found, and tell the user you did.
The result is less reliable than script output, so say that too.

## Scoring by hand

1. Take each gap from the gap list. Do not add any.
2. Collect the signals with the rubrics in [risk-model.md](risk-model.md): `git log` for churn and
   fix commits, a search for imports of the module for fan-in, the tracker for defects, the path
   for criticality. Write down which signals you could not collect.
3. For each gap compute the weighted sum of the available signals divided by the sum of their
   weights. Work with exact fractions and keep two decimals.
4. Assign the band, apply the critical floor, sort by band and then by uncovered lines.

## Reports by hand

Fill `assets/template.html` twice, once for the manager file and once for the developer file:
replace every `{{PLACEHOLDER}}`, keep all CSS and JS inline, and escape `<`, `>` and `&` in the JSON
for `{{DATA_JSON}}` as `<`, `>`, `&`. The manager file shows named cards for HIGH gaps
and no file paths. The developer file shows paths, raw signal values and the commands you ran. Both
end with the footer: scope, source and date, signals used or dropped, weights marked as default,
and the floor promotions. Save as `<paths.reports>/risk-prioritization-<YYYY-MM-DD>.html` and
`...-dev.html`.
