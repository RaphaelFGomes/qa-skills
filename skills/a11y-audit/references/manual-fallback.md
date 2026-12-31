# Manual fallback

Use this only when Python 3 is not available or the script cannot be found. You produce a Markdown
report by hand from the same audit, following the same rules as the script, and you tell the user
that it was built without the script (so it has no chart and no HTML).

## Steps

1. **Validate by eye.** Every target has a `name` (unique), a `url` and a `scan` from the scan
   collector. Reject results with `hidden: true` and scan those targets again. A scan whose `url`
   is not the target's (a sign-in page) is a warning: say so and do not count it.
2. **Collect findings per target.** From `scan.results`, keep the `fail` and `review` entries with
   a count above 0. Ignore `pass` entries, except to know which rules ran. Keep the counts exact,
   even when fewer nodes are listed.
3. **Reflow** (if probed at a width between 300 and 340 px): `overflow: false` is nothing. With
   overflow, offenders whose `two_d` is false are a `reflow` fail (one per offender); if all
   offenders are `two_d`, a `reflow` review; with no offender, one review for the page.
4. **Keyboard walk** (if any), over `keyboard.stops` in order:
   - the same `selector` on three or more stops in a row is a `keyboard-trap` fail (review if the
     selector is in `escape_released`), unless the page has a single focusable element;
   - a stop whose `rect.y` is more than one viewport height above the previous stop's is a
     `focus-order` review (the wrap round excepted: back to the first stop, or to the first of
     `install.focusables`);
   - a stop with `indicator: false` is a `focus-visible` review; `obscured: true` a
     `focus-obscured` review;
   - only if the walk went all the way round: each selector of `install.focusables` that no stop
     reached is a `keyboard-unreachable` review.
   An element already listed by the scan for the same rule and target is not counted twice.
5. **Lighthouse**: an audit whose `id` is a rule id adds its nodes to that rule as fails, unless
   the scan already failed that rule on that target (then note Lighthouse's count beside it).
   Other audits go to a separate list, not counted.
6. **Level A**: drop the rules that map only to level AA criteria (see
   [wcag-map.md](wcag-map.md)), and say how many findings that removed.
7. **Exceptions**: skip expired ones (`until` before the audit date) and warn. Move the matching
   findings (same rule, same `page` if given, same `selector` if given) to an "Accepted
   exceptions" list with the reason.
8. **Site-wide**: the same rule, selector and snippet on two or more targets is one issue, listed
   once with its targets.
9. **Count** distinct issues by impact (impact per rule from [wcag-map.md](wcag-map.md)); review
   findings apart.
10. **WCAG table**: for each success criterion of the level, its status, first match wins: Issues
    found; Issues found, accepted as exceptions; Needs review; No issues found by automated checks
    (its rules ran); Not checked in this run (its rules did not run); Not checked automatically (no
    rule).

## Report layout

````
# <title>

WCAG 2.2 level <A | AA> · automated checks · <adapter> · <browser> · <date>
Built by hand: the report script could not run.

## Summary
<headline: "<n> accessibility issues found on <n> pages: <n> critical, <n> serious, ...">
- <the two most serious rules: title, element count, who is affected>
- <issues repeated on several pages, if any>
- <n> of the <n> success criteria cannot be checked automatically or were not checked; this is
  not a conformance claim.

## Issues
### On several pages
#### <Impact> · <rule title> — <n> elements · WCAG <SC numbers>
Who is affected: ... How to fix: ...
| Element | What was found | Pages |

### <page or state name>
(same layout, without the Pages column)

## Needs review
(same layout)

## WCAG 2.2 success criteria
| Success criterion | Level | Result | Checked by |

## Pages and states
| Page or state | Issues | Needs review | Reflow | Keyboard walk | Lighthouse |

## What a person still has to check
- <SC number and name (level)>: <the check from manual-checks.md>

## Accepted exceptions
| Rule | Page or state | Elements | Reason | Until |

## Caveats
- Automated checks cover only part of WCAG 2.2; every criterion still needs a person.
- <browser, adapter, viewport; pages and states not covered; no keyboard walk; truncated scans>
````

Use the rule titles, "who is affected" and "how to fix" texts of the script (`RULES` in
`scripts/render_a11y_report.py`) when you can read the file; otherwise describe the rule from
[wcag-map.md](wcag-map.md). Never add a finding that is not in the audit.
