---
name: business-rule-slide
description: Turns one business rule or functional requirement, written in any language, into a presentation-ready slide - entry points, numbered conditions and colour-coded outcomes - as a self-contained 1280x720 HTML file with PNG (2x) and SVG download. Checks the rule for ambiguity first and shows an analysis for approval. Colours, fonts and logo text come from the slides block of .qa-skills.yml, with a neutral default theme. Use when the user wants to illustrate a rule, make a slide or image for a requirement, or visualise a business rule for a deck or a document.
argument-hint: "<business rule text, requirement file, or ID>"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_slide.py *)
---

# Business Rule Slide

Turns one business rule into one slide that people understand at a glance. The slide reads left to
right: who triggers the rule, what is checked, what happens. It is a single HTML file that opens
offline and exports a PNG (2x) or SVG for decks, tickets and documents.

The rule is saved as a JSON spec; a bundled script validates it and renders the HTML from a
template. The spec format is in [references/slide-spec.md](references/slide-spec.md), the theme in
[references/themes.md](references/themes.md). Read the spec reference before writing the spec.

## Ground rules

1. **Preview before writing.** Show the rule analysis and the slide content; nothing is written
   until the user confirms.
2. **Never fabricate.** Every actor, condition, threshold and outcome comes from the rule, an
   attached document, or code the user pointed to. An unclear point becomes a question.
3. **Flag guesses.** A detail you inferred gets `<!-- REVIEW -->` in the preview and is listed
   under "Needs your review". Markers never reach the saved spec.
4. **English output**, whatever language the rule is written in. Glossary terms
   (`project.glossary`) stay verbatim.
5. **No secrets.** Never put credentials, tokens or personal data in a slide.
6. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   asking. Never invent a value.
7. **Report honestly**: warnings, skipped steps and fallbacks are said out loud.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
project:
  glossary: [SKU]           # terms kept verbatim
paths:
  artifacts: docs/qa        # per-requirement output: <artifacts>/<slug>/
  reports: docs/qa/reports  # output for a slide not tied to a requirement
slides:
  preset: light             # light | dark
  logo_text: Acme QA        # top-right label, at most 40 characters
  font: "Inter, 'Segoe UI', sans-serif"
  colors:
    accent: "#4338CA"       # any key listed in references/themes.md
```

Missing keys: use the neutral `light` preset. Do not ask about the theme unless the user mentioned
branding; offer to save the answer afterwards if they gave one. The default output folder is
`docs/qa` (or `docs/qa/reports`).

## Step 1 — Read the rule

Accept pasted text, a file path, or a requirement ID or URL (use the tracker integration if one is
available, otherwise ask for the text). Read attachments in full. Never build a slide from a title
alone.

When the rule is tied to code the user points to (a validator, a form rule, a handler), read it:
the slide must reflect what is enforced, including the evaluation order and the real exceptions.
Do not go searching the whole repo for code the user did not mention.

Take the requirement ID or short title for the slug (lowercase ID, or kebab-case title).

## Step 2 — Decompose the rule and check for ambiguity

Break the rule into:

- **Entry points**: every surface that can trigger it (form, bulk action, API, scheduled job).
  Each gets a short capitals badge (`FORM`, `BULK`, `API`). Skip this lane when there is one
  actor.
- **Conditions**: every testable clause, one per card, in evaluation order. Note AND or OR, and
  first-failure or all-collected.
- **Flows**: which combination leads where, including exceptions that skip a check.
- **Outcomes**: every terminal state and the entry point that produces it. The same failure can
  behave differently per surface (hard block, partial success, a rejected message).

**If the rule is ambiguous, stop and ask first** with `AskUserQuestion`. Ambiguity includes:
unclear AND or OR; an "otherwise" branch with no outcome; a threshold with no comparator
(more than versus at least); an unnamed actor; a unit missing; two plausible readings. Ask only
what changes the slide. Default the rest and mark it `<!-- REVIEW -->`.

Capacity: at most 4 cards per lane. If the rule needs more, move the least important nuance into a
pill or the footer, or offer to split into two slides. Never shrink text to fit.

## Step 3 — Preview and confirm

Show:

````
## Rule analysis — <slug>

Needs your review:
- <each REVIEW item, one line each>

- Entry points: <badge, name, kind>
- Conditions: <numbered, with comparator, AND/OR, order>
- Flows: <branching, including what skips a check>
- Outcomes: <state, name, which badges>
- Colour meaning: standard (green allowed, red blocked, amber review, grey not applied), or the
  inverted meaning if the domain demands it, stated here and in the legend

## Slide content
<title, kicker, subtitle, then one line per card as it will appear>

## Image-generation prompt (optional)
<one paragraph that describes the slide in plain words: layout, lanes, labels and the colour
meaning, with no tool-specific syntax>
````

Include the image-generation prompt only when the user asked for it. Then ask with
`AskUserQuestion`:

- **Looks good**: go to Step 4 straight away. Confirming means "write the files".
- **Edit something**: ask what to change, apply it, show the preview again, ask again.

## Step 4 — Write the spec and render

1. **Folder**: `<paths.artifacts>/<slug>/` for a rule tied to a requirement, otherwise
   `<paths.reports>/`. Files: `<slug>-rule-slide.json` and `<slug>-rule-slide.html`. If either
   exists, ask whether to overwrite or write `-v2` (use `<slug>-v2-rule-slide.*`).
2. **Spec**: write the confirmed content as JSON following
   [references/slide-spec.md](references/slide-spec.md), with the `theme` object built from the
   `slides:` settings. No REVIEW markers, one line per field, English.
3. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_slide.py" "<folder>/<slug>-rule-slide.json"
   ```

   - If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
     `**/business-rule-slide/scripts/render_slide.py`.
   - **Exit 1** (validation errors): fix the spec and run again. Never hand-edit the `.html`.
   - **Warnings** (text too long, low contrast): fix them when cheap; otherwise report them.
   - **No Python 3, or no script**: follow [references/manual-fallback.md](references/manual-fallback.md)
     and tell the user.
4. **Check the result** when a browser tool is available: open the HTML and look for clipped or
   wrapped text. If none is available, say the visual check was not done.
5. **Report**: both paths, the counts from the summary, any warnings, how to export (open the
   HTML, press Download PNG or Download SVG), and a suggested documentation title. Suggest next
   steps: `test-strategy-mindmap` for a test plan of the same rule, then `acceptance-criteria` to
   turn that plan into Gherkin.

## Checklist

- [ ] Rule decomposed; ambiguities asked or defaulted with REVIEW markers
- [ ] Code read only when the user pointed to it
- [ ] Preview confirmed before anything was written
- [ ] Every label is English, inside the text budget; glossary terms verbatim
- [ ] Each outcome carries the badge of the entry point that produces it
- [ ] Legend shows only the states used; colour meaning stated when inverted
- [ ] Spec has no REVIEW markers; HTML generated by the script, or by hand with a note
- [ ] Theme comes from `slides:` or the default; nothing hard-coded
- [ ] Nothing overwritten silently; warnings and unverified visuals reported
