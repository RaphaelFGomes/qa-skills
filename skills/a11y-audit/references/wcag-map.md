# WCAG 2.2 map

What each automated rule checks, which WCAG 2.2 success criteria it maps to, and where it stops. The
tables are kept in sync with `scripts/render_a11y_report.py`, and a test compares them.

**Source.** WCAG 2.2 (W3C Recommendation), levels A and AA: 55 success criteria, 31 at
level A and 24 at level AA. Success criterion 4.1.1 Parsing is obsolete and removed in WCAG 2.2,
so it is not listed. Checked on 2026-12-30 against the `w3c/wcag` repository on GitHub, for the
removal of 4.1.1 and for the six criteria new in 2.2 at these levels (2.4.11, 2.5.7, 2.5.8, 3.2.6,
3.3.7, 3.3.8). The W3C website was not reachable from the verification environment, so the rest
of the list was not re-checked there.

## Outcomes and impact

Each rule returns, per element:

- **fail**: an issue. It counts in the report.
- **review**: the check found something it cannot judge alone (text over an image, a missing
  reference, a pointer cursor on a `div`). A person decides. Never counted as an issue.
- **pass**: checked, nothing found. Only counted.

**Impact** is this skill's rating of the harm, fixed per rule, not part of WCAG:

| Impact | Meaning |
|---|---|
| critical | Blocks some people from completing a task |
| serious | Makes a task very hard for some people |
| moderate | Makes a task harder for some people |
| minor | An annoyance or a best practice |

## Rules

Sources: `scan` is `assets/collectors/a11y-scan.js`, `reflow` is `assets/collectors/reflow-probe.js`
at 320 px, `keyboard` is the Tab walk with `assets/collectors/focus-probe.js`.

| Rule | Success criteria | Impact | Source | What it checks |
|---|---|---|---|---|
| `image-alt` | 1.1.1 | critical | scan | `img`, `input type=image`, `area` and `role=img` with no text alternative. `alt=""` on an `img` counts as decorative. Cannot tell whether the text is right |
| `label` | 4.1.2, 1.3.1, 3.3.2 | critical | scan | Form fields with no accessible name. A field named only by its placeholder: review |
| `button-name` | 4.1.2 | critical | scan | Buttons with no accessible name |
| `link-name` | 2.4.4, 4.1.2 | serious | scan | Links with no accessible name. Cannot tell whether the text is meaningful |
| `frame-title` | 4.1.2 | serious | scan | `iframe` and `frame` with no accessible name |
| `color-contrast` | 1.4.3 | serious | scan | Text below 4.5:1, or 3:1 for large text (24 px, or 18.66 px bold). Text over an image or gradient, partly transparent text and text with a shadow: review |
| `document-title` | 2.4.2 | serious | scan | No `title`, or an empty one |
| `html-has-lang` | 3.1.1 | serious | scan | No `lang` on the `html` element |
| `html-lang-valid` | 3.1.1 | serious | scan | A `lang` value not shaped like a language tag |
| `meta-viewport` | 1.4.4 | critical | scan | `user-scalable=no`, or a `maximum-scale` below 2 |
| `aria-hidden-focus` | 4.1.2 | serious | scan | Focusable elements inside `aria-hidden="true"` |
| `aria-roles` | 4.1.2 | critical | scan | `role` values that are not WAI-ARIA 1.2 roles (DPUB and Graphics roles allowed), and abstract roles |
| `aria-valid-attr` | 4.1.2 | critical | scan | `aria-*` attributes that do not exist, usually typos |
| `aria-reference` | 1.3.1, 4.1.2 | serious | scan | `aria-labelledby`, `aria-describedby`, `aria-controls` or `label for` pointing at a missing or duplicated id: review |
| `label-content-name-mismatch` | 2.5.3 | serious | scan | Controls named by `aria-label` or `aria-labelledby` whose name does not contain their visible text |
| `bypass` | 2.4.1 | serious | scan | No `main` landmark, no heading and no same-page link |
| `target-size` | 2.5.8 | serious | scan | Targets under 24 by 24 px that also fail the spacing exception. Native controls with their default look, and links inside a sentence, are exempt |
| `tabindex` | 2.4.3 | moderate | scan | Positive `tabindex` values: review |
| `heading-order` | best practice | minor | scan | No level-1 heading, or a skipped heading level: review |
| `autoplay-media` | 1.4.2 | serious | scan | `video` or `audio` that autoplays, is not muted and is longer than 3 seconds (or of unknown length): review |
| `pointer-only` | 2.1.1 | serious | scan | Elements with a pointer cursor that are not links, buttons, fields or focusable: review |
| `focus-visible` | 2.4.7 | serious | scan, keyboard | Focusable elements whose outline, shadow, border, colour, background and underline (their own and their parent's) do not change on focus: review |
| `focus-obscured` | 2.4.11 | serious | scan, keyboard | A focused element entirely covered by a fixed or sticky element, or outside the viewport: review |
| `reflow` | 1.4.10 | serious | reflow | Sideways scrolling at 320 CSS px wide. Fail when ordinary content causes it; review when only tables, code, media or diagrams do |
| `keyboard-trap` | 2.1.2 | critical | keyboard | Focus stays on the same element for three Tab presses. Review instead when Esc then releases it |
| `focus-order` | 2.4.3 | moderate | keyboard | Focus jumps back up the page by more than one viewport height: review |
| `keyboard-unreachable` | 2.1.1 | serious | keyboard | Focusable elements a complete walk never reached: review |

Rule ids follow axe-core's names where axe-core has a matching rule, so a Lighthouse audit with the
same id merges into the rule (see [audit-schema.md](audit-schema.md)). Other failing Lighthouse
audits are listed apart, unrated.

## Success criteria

19 of the 55 criteria have at least one rule. "none" means no automated check
covers it: the report lists it under "What a person still has to check", with the human check from
[manual-checks.md](manual-checks.md). A criterion whose rules all ran and found nothing is shown
as "No issues found by automated checks", never as passed: a person still confirms it.

| SC | Name | Level | Checked by |
|---|---|---|---|
| 1.1.1 | Non-text Content | A | `image-alt` |
| 1.2.1 | Audio-only and Video-only (Prerecorded) | A | none: a person checks it |
| 1.2.2 | Captions (Prerecorded) | A | none: a person checks it |
| 1.2.3 | Audio Description or Media Alternative (Prerecorded) | A | none: a person checks it |
| 1.2.4 | Captions (Live) | AA | none: a person checks it |
| 1.2.5 | Audio Description (Prerecorded) | AA | none: a person checks it |
| 1.3.1 | Info and Relationships | A | `label`, `aria-reference` |
| 1.3.2 | Meaningful Sequence | A | none: a person checks it |
| 1.3.3 | Sensory Characteristics | A | none: a person checks it |
| 1.3.4 | Orientation | AA | none: a person checks it |
| 1.3.5 | Identify Input Purpose | AA | none: a person checks it |
| 1.4.1 | Use of Color | A | none: a person checks it |
| 1.4.2 | Audio Control | A | `autoplay-media` |
| 1.4.3 | Contrast (Minimum) | AA | `color-contrast` |
| 1.4.4 | Resize Text | AA | `meta-viewport` |
| 1.4.5 | Images of Text | AA | none: a person checks it |
| 1.4.10 | Reflow | AA | `reflow` |
| 1.4.11 | Non-text Contrast | AA | none: a person checks it |
| 1.4.12 | Text Spacing | AA | none: a person checks it |
| 1.4.13 | Content on Hover or Focus | AA | none: a person checks it |
| 2.1.1 | Keyboard | A | `pointer-only`, `keyboard-unreachable` |
| 2.1.2 | No Keyboard Trap | A | `keyboard-trap` |
| 2.1.4 | Character Key Shortcuts | A | none: a person checks it |
| 2.2.1 | Timing Adjustable | A | none: a person checks it |
| 2.2.2 | Pause, Stop, Hide | A | none: a person checks it |
| 2.3.1 | Three Flashes or Below Threshold | A | none: a person checks it |
| 2.4.1 | Bypass Blocks | A | `bypass` |
| 2.4.2 | Page Titled | A | `document-title` |
| 2.4.3 | Focus Order | A | `tabindex`, `focus-order` |
| 2.4.4 | Link Purpose (In Context) | A | `link-name` |
| 2.4.5 | Multiple Ways | AA | none: a person checks it |
| 2.4.6 | Headings and Labels | AA | none: a person checks it |
| 2.4.7 | Focus Visible | AA | `focus-visible` |
| 2.4.11 | Focus Not Obscured (Minimum) | AA | `focus-obscured` |
| 2.5.1 | Pointer Gestures | A | none: a person checks it |
| 2.5.2 | Pointer Cancellation | A | none: a person checks it |
| 2.5.3 | Label in Name | A | `label-content-name-mismatch` |
| 2.5.4 | Motion Actuation | A | none: a person checks it |
| 2.5.7 | Dragging Movements | AA | none: a person checks it |
| 2.5.8 | Target Size (Minimum) | AA | `target-size` |
| 3.1.1 | Language of Page | A | `html-has-lang`, `html-lang-valid` |
| 3.1.2 | Language of Parts | AA | none: a person checks it |
| 3.2.1 | On Focus | A | none: a person checks it |
| 3.2.2 | On Input | A | none: a person checks it |
| 3.2.3 | Consistent Navigation | AA | none: a person checks it |
| 3.2.4 | Consistent Identification | AA | none: a person checks it |
| 3.2.6 | Consistent Help | A | none: a person checks it |
| 3.3.1 | Error Identification | A | none: a person checks it |
| 3.3.2 | Labels or Instructions | A | `label` |
| 3.3.3 | Error Suggestion | AA | none: a person checks it |
| 3.3.4 | Error Prevention (Legal, Financial, Data) | AA | none: a person checks it |
| 3.3.7 | Redundant Entry | A | none: a person checks it |
| 3.3.8 | Accessible Authentication (Minimum) | AA | none: a person checks it |
| 4.1.2 | Name, Role, Value | A | `label`, `button-name`, `link-name`, `frame-title`, `aria-hidden-focus`, `aria-roles`, `aria-valid-attr`, `aria-reference` |
| 4.1.3 | Status Messages | AA | none: a person checks it |

Status of a criterion in the report, first match wins: an issue in one of its rules (**Issues
found**), only accepted exceptions (**Issues found, accepted as exceptions**), a review finding
(**Needs review**), its rules ran and found nothing (**No issues found by automated checks**), its
rules did not run, for example no keyboard walk (**Not checked in this run**), no rule at all (**Not
checked automatically**). An audit at level A shows only the level A criteria and drops the rules
that map only to level AA criteria (`color-contrast`, `meta-viewport`, `reflow`, `target-size`,
`focus-visible`, `focus-obscured`).

## The accessible name, simplified

The scan computes a simplified accessible name, in this order, and stops at the first non-empty one:

1. `aria-labelledby`: the text of the referenced elements (their `aria-label` if they have one).
2. `aria-label`.
3. One source that depends on the element:
   - `img`, `area`, `input type=image`: `alt`. An `img` with `alt=""` is decorative.
   - `input` buttons: `value`, else "Submit" or "Reset" for those two types.
   - form fields: the text of their associated `label` elements.
   - `svg`: its `title` child.
   - buttons, links, `summary` and roles named from content: their content, meaning text, a
     child's `aria-label`, `img` `alt`, `svg` `title`, and CSS `::before` and `::after` text
     (icon-font glyphs ignored). Hidden children (`aria-hidden`, `hidden`, `display: none`,
     `visibility: hidden`) are skipped.
4. `title`, then `placeholder` (flagged: a placeholder alone is not a label).

It is not the full W3C algorithm: no recursion through referenced elements' own references, no
embedded control values, no `aria-describedby`. A screen reader is the reference; when the scan and
a screen reader disagree, trust the screen reader and say so.

## Limits

- **One document.** The checks read the main document only, not the inside of iframes or shadow
  roots.
- **Size caps.** 2,000 text elements for contrast, 6,000 elements for ARIA attributes, 400
  targets for target size, 4,000 elements for pointer-only, 60 focus checks. A capped scan returns
  `truncated: true` and the report says so. At most 20 elements are listed per rule; counts stay
  exact.
- **Contrast.** The background is what is painted under the element's centre when it is in the
  viewport (positioned layers included), else the ancestors' backgrounds, over a white canvas. Text
  over images or gradients, partly transparent text and text with shadows go to review. Disabled
  controls and visually hidden text (1 px or less) are skipped. Ratios are truncated, never
  rounded up: 4.499 is 4.49, a fail.
- **Focus.** The scan focuses elements from script; browsers apply `:focus-visible` styles to
  script focus only in some cases, so the scan judges an indicator only when `:focus-visible`
  matches. The keyboard walk uses real Tab presses and is the stronger evidence.
- **One state, one viewport.** Hover, error messages, open menus, other roles and other screen
  sizes are not covered unless they are listed as states.
