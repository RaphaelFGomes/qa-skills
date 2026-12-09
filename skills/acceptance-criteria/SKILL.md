---
name: acceptance-criteria
description: Turns a QA test-strategy mindmap into Gherkin acceptance criteria - one declarative scenario per test case, Scenario Outlines for cases that vary only by data, grouped by area and numbered AC 1, AC 2 and so on. Keeps each case's test layer as a Gherkin tag (@e2e, @api, @e2e-costly, @unit, @manual) and carries the open questions over. Writes two synced files - Markdown with gherkin blocks for the repo, pull requests and feature files, and a wiki-safe plain-text copy with zero Markdown syntax that pastes cleanly into any wiki, ticket or document. Use when the user wants acceptance criteria, ACs, Given/When/Then or BDD scenarios for a feature, or wants to turn a mindmap into Gherkin.
argument-hint: "<mindmap file or requirement ID> [requirement file]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_plain_text.py *)
---

# Acceptance Criteria

Turns the reviewed test cases of a QA mindmap into Gherkin acceptance criteria, saved as two files
with the same content:

| File | For |
|---|---|
| `<slug>-acceptance-criteria.md` | The repo, pull requests, Markdown wikis. Each AC is a `gherkin` block you can paste into a `.feature` file |
| `<slug>-acceptance-criteria.txt` | Wikis, tickets and documents that don't render Markdown: zero Markdown syntax, so nothing pastes as stray `**` or `##` |

The `.md` is the source; a bundled script validates it and generates the `.txt`. The mindmap
comes from `test-strategy-mindmap`. Read both references before writing:

- [references/ac-format.md](references/ac-format.md): the file format (a contract other skills
  read), with a complete example;
- [references/writing-gherkin.md](references/writing-gherkin.md): which cases become ACs, and how
  a case becomes a scenario.

## Ground rules

1. **Preview before writing.** Nothing is written until the user confirms the preview.
2. **Never fabricate.** Every AC traces to a mindmap case, and every value to the mindmap, the
   requirement or a prototype. No new cases, no invented values, no extra outcomes.
3. **Flag guesses.** Anything inferred rather than read gets `<!-- REVIEW -->` in the preview.
4. **English output**, whatever the input language. Glossary terms stay verbatim.
5. **Settings come from**, in order: the user's message → `.qa-skills.yml` at the repo root →
   discovery in the repo → asking the user. Never invent a value.
6. **The mindmap decides scope; the requirement sharpens wording.** ACs describe behaviour, not
   test mechanics: no clicks, selectors, URLs or waits.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
project:
  glossary: [SKU, PDP]          # terms never translated, expanded or re-cased
paths:
  artifacts: docs/qa            # mindmaps and outputs live in <artifacts>/<slug>/
  requirements: docs/requirements  # where to find the requirement by ID
roles:
  default: shopper              # the actor in a Given when the requirement names none
```

If a key is missing:

- **Artifacts folder**: default `docs/qa`.
- **Requirements folder**: look for the ID with Glob (`**/*<id>*.md`, excluding `node_modules`).
  Not found: work from the mindmap alone and say so.
- **Default role**: the actor the requirement names. If it names none and `roles.default` is
  unset, write `the user` and flag it (see the writing guide). Do not ask just for this.

At the end of the run, if you asked for any value, offer to save it to `.qa-skills.yml`.

## Step 1 — Find the mindmap and the requirement

Accept a mindmap path or `@` reference, a requirement ID or slug, a requirement file, pasted
mindmap text, or an image or PDF of a mindmap.

1. **Mindmap.** Given an ID or slug, look in `<paths.artifacts>/<slug>/` for
   `<slug>-mindmap.txt`, then `.mm`, then `.html`. Read it in full. How to read each format, and
   the older branch names (`Outlines` = Edge cases, `Data mass` = Test data…), are in the writing
   guide.
2. **No mindmap?** Do not write ACs from the requirement alone. The ACs mirror the mindmap's
   reviewed cases; without them there is nothing to trace each scenario to. Tell the user, and
   suggest running `test-strategy-mindmap` on the requirement first, then this skill.
3. **Requirement** (optional, recommended): the file given, or found by ID. It sharpens the
   `Given` states and supplies exact values: state names, messages, limits. Read it in full.
4. **Prototype or notes** (optional): read them for exact UI texts.
5. **ID, title and slug.** The mindmap root is `<ID> - <Title>`, or the title alone. The slug is
   the mindmap's folder or file prefix (`chk-210`), else the lowercase ID, else a short
   kebab-case title. Never invent an ID.
6. If the user passes another team's ACs as an example, use them as a style hint only. Never copy
   their scenarios.

## Step 2 — Select the cases

Walk `Scenarios` → `Happy path`, `Edge cases`, `Non-functional`, in mindmap order. Each case is
in or out according to the tag table in the writing guide:

- `[E2E]`, `[API]`, `[E2E-COSTLY]` and `[MANUAL]` cases are in, tagged `@e2e`, `@api`,
  `@e2e-costly` and `@manual`. An AC states behaviour whatever layer tests it; the tag lets
  runners and automation skills pick or skip it.
- `[UNIT]` cases are in (`@unit`) only when they state a rule a user or API client can observe.
  Code-only cases (a component, a prop, a function) go under "Left out" with the reason.
- An untagged mindmap: every node with an `Expected results:` child is a case; no layer tags.

`Test data` feeds the `Given` steps. `Open questions` are carried over. `Strategy`, `Risks` and
`Environments` are not ACs.

## Step 3 — Write the ACs

Follow the writing guide; in short:

- **One AC per case.** Title: the case title without the tag and the leading `Verify`, stated as
  behaviour. `Given` = the starting state, `When` = the one action or event, one `Then`/`And` per
  expected result, keeping every value it names.
- **Scenario Outline** when the case is parameterized (its expected results apply one check to
  several inputs, values, roles or states): one Examples row per expected result.
- **Sections**: one per Happy path area in mindmap order; edge cases grouped under the same area
  join it; then `Edge cases`, `Non-functional`, `Open questions`. Numbering `AC 1` … `AC n` is
  continuous across the document.
- **Conflicts**: the mindmap wins on scope, the requirement on wording and values. Flag each one.
- Siblings that differ only in data: keep them separate and suggest an outline in the preview.

## Step 4 — Preview and confirm

Show the preview in this shape. The outer fence has five backticks so the inner `gherkin` blocks
display correctly:

`````
## Acceptance criteria — <ID> - <Title>

Scenarios: <N> (<o> outlines) — @e2e <a> · @api <b> · @e2e-costly <c> · @unit <d> · @manual <e>
Sections: <list>
Sources: <mindmap path> · <requirement path, or "requirement not provided">

Needs your review:
- <each REVIEW item and each source conflict, one line each>

Left out:
- <[TAG] case title — reason>

Suggested merges:
- <AC x and AC y differ only in data; say "merge" to make one Scenario Outline>

Open questions:
- <each question>

````markdown
<the full .md content, REVIEW markers inline>
````
`````

Leave out any list that is empty. Then ask with `AskUserQuestion`:

- **Looks good** → go to Step 5 straight away. Confirming means "write the files". Never stop and
  wait for a separate save request.
- **Edit something** → ask what to change (add or reword a step, move an AC, merge cases into an
  outline, include a left-out case), apply it, renumber, show the preview again, ask again.

If the user answers an open question during review, fold the answer into the ACs and remove the
question.

## Step 5 — Write the files

1. **Folder**: `<paths.artifacts>/<slug>/`, default `docs/qa/<slug>/`. If
   `<slug>-acceptance-criteria.md` already exists there, ask whether to overwrite it or write
   `<slug>-acceptance-criteria-v2.md`.
2. **Markdown**: write the confirmed document. Remove every `<!-- REVIEW -->` marker. A single
   trailing newline.
3. **Plain text**: run

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_plain_text.py" "<folder>/<slug>-acceptance-criteria.md"
   ```

   It validates the Markdown, writes `<slug>-acceptance-criteria.txt` next to it, and prints a
   JSON summary.
   - If `${CLAUDE_SKILL_DIR}` was not substituted (the path does not exist), find the script with
     Glob `**/acceptance-criteria/scripts/render_plain_text.py`.
   - **Exit 1 (validation errors)**: fix the `.md` (the errors give line numbers), then run again.
     Never hand-edit the `.txt`. If a fix changes what an AC says, show the change to the user.
   - **No Python 3, or the script cannot be found**: write the `.txt` by hand following
     [references/plain-text-fallback.md](references/plain-text-fallback.md), run its final check,
     and tell the user you did.
4. **Report**: both paths, with one line each on where to use them (the `.md` in the repo and
   pull requests, the `.txt` to paste into a wiki or ticket); the counts from the summary; any
   warnings the script printed. Then suggest next steps: the E2E skill for the repo's framework
   (`e2e-cypress`, `e2e-playwright` or `e2e-selenium`) for the `@e2e` scenarios, `api-cypress` or
   `api-playwright` for the `@api` ones, and `test-suite-export` to send the ACs to a
   test-management tool.

## Checklist

- [ ] Mindmap read in full; requirement read when available; no ACs from a requirement alone
- [ ] Every kept case is exactly one AC; every other case is listed under "Left out" with a reason
- [ ] `[MANUAL]` kept with `@manual`; `[UNIT]` kept only when observable, with `@unit`
- [ ] Parameterized cases are Scenario Outlines; every placeholder is an Examples column
- [ ] Declarative steps in domain language; one behaviour per scenario; values verbatim
- [ ] Heading titles equal scenario names; numbering continuous; open questions carried over
- [ ] English; glossary terms verbatim
- [ ] Preview shown and confirmed before anything was written
- [ ] `.md` has no REVIEW markers; `.txt` generated by the script, or by hand with a note to the
      user
