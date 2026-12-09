---
name: test-strategy-mindmap
description: Turns a requirement (Markdown, PDF, pasted text, issue, or prototype images) into a QA test-strategy mindmap - strategy, risks, test data, environments, scenarios and open questions - with every test case tagged by the layer that should prove it (E2E, API, E2E-COSTLY, UNIT, MANUAL). Writes three synced files - tab-indented text for Miro or any mind-map tool, a visual HTML with PNG/SVG export, and a Freeplane/XMind .mm. Use when the user wants to plan tests for a feature, break a requirement into test cases, or build a test mindmap.
argument-hint: "<requirement file, ID, URL, or pasted text>"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_mindmap.py *)
---

# Test Strategy Mindmap

Turns one requirement into a reviewed test strategy, saved as three files built from the same
tree:

| File | For |
|---|---|
| `<slug>-mindmap.txt` | Paste into Miro, Whimsical, XMind, or any tool that reads indented text |
| `<slug>-mindmap.html` | Open in a browser; Download PNG / SVG; copy any line |
| `<slug>-mindmap.mm` | Open in Freeplane or FreeMind; import into XMind |

The mindmap is the input for `acceptance-criteria`, the E2E skills (`e2e-cypress`,
`e2e-playwright`, `e2e-selenium`), the API skills (`api-cypress`, `api-playwright`) and
`test-suite-export`, so its format is a contract:
[references/mindmap-format.md](references/mindmap-format.md). Read that file before building the
tree.

## Ground rules

1. **Preview before writing.** Nothing is written until the user confirms the preview.
2. **Never fabricate.** Every test case traces back to something in the sources. A gap becomes an
   open question, not an assumption.
3. **Flag guesses.** Anything inferred rather than read gets `<!-- REVIEW -->` in the preview.
4. **English output**, whatever the input language. Glossary terms stay verbatim.
5. **Settings come from**, in order: the user's message → `.qa-skills.yml` at the repo root →
   discovery in the repo → asking the user. Never invent a value.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
project:
  glossary: [SKU, PDP]        # terms never translated or expanded
paths:
  artifacts: docs/qa          # outputs go to <artifacts>/<slug>/
environments:                 # names become the Environments branch
  - name: DEV
  - name: STAGING
e2e:
  framework: playwright       # named in the Strategy branch
api:
  framework: playwright
```

If a key is missing:

- **Test frameworks** — discover them (`cypress.config.*`, `playwright.config.*`,
  `package.json` dependencies, `pytest.ini`, `pom.xml`, …). If nothing is found, write the
  Strategy without framework names ("E2E tests", "API tests").
- **Environments** — ask once via `AskUserQuestion`, offering what you found in the repo (env
  files, CI config) plus "Not applicable". `N/A` is a valid branch value.
- **Artifacts folder** — default `docs/qa`.

At the end of the run, if you asked for any value, offer to save it to `.qa-skills.yml`.

## Step 1 — Collect the sources

Accept any of: a file path or `@` reference (Markdown, text, PDF, images), pasted text, or an
issue key or URL. For an issue, use the tracker integration if one is available (an MCP server, or
the `gh` / `jira` / `az` CLI). Otherwise ask the user to paste the content. Prototypes, designs
and extra notes are optional. Read every source in full.

- **Never build a mindmap from an ID or a title alone.** If there is no readable requirement, ask
  for it.
- **ID and title.** Take the identifier the team uses (`REQ-011`, `PROJ-123`, `#482`) and the
  requirement's own title. Root node: `<ID> - <Title>`. If there is no ID, ask. If there is none,
  use the title alone.
- **Slug.** The lowercase ID (`proj-123`), or a short kebab-case title when there is no ID.
- If the user passes an old mindmap as an example, use it as a layout hint only. Never copy its
  cases.

## Step 2 — Analyse the requirement

Before writing any node, extract from the sources (do not print this unless asked):

- **Actors and permissions**: who does what; what each role must not be able to do.
- **Entry points**: pages, screens, endpoints, jobs, commands, integrations.
- **Business rules**: every rule and every condition inside it. Each rule yields at least one case.
  Each condition yields its true and false outcomes.
- **States and transitions**: any status field or state table yields its valid transitions and at
  least one invalid one.
- **Data**: entities, fields, formats, limits, required vs optional, defaults.
- **Side effects**: emails, notifications, exports, events, audit logs, calls to other systems.
- **Non-functional statements**: performance, security, accessibility, compatibility, i18n.
- **Change surface**: what existing behaviour shares code, data or screens with the change. This
  is where regression risks come from.
- **Conflicts**: when the written requirement and the prototype disagree, the written requirement
  wins. Flag the conflict.
- **Gaps**: missing rules, undefined error behaviour, unclear limits. These become open questions.

Design the cases with standard techniques, applied only where the requirement makes them relevant:

- equivalence partitioning and boundary values for inputs and limits;
- decision tables for rules with several conditions;
- state transitions for status fields;
- error guessing for failures typical of the change: empty, null, duplicate, too long, special
  characters, no permission, concurrent edits, expired session.

Do not pad the mindmap with generic checks the requirement gives no reason to test.

## Step 3 — Build the tree

Follow [references/mindmap-format.md](references/mindmap-format.md) exactly. Branch by branch:

- **Strategy**: 2–4 items saying which layer covers what (for example: rules via API tests, user
  flow via Playwright E2E, regression suites to re-run). Name the frameworks only when Step 0
  found them.
- **Risks**: what could break and where, taken from the requirement and the change surface. A
  risk you inferred rather than read gets `<!-- REVIEW -->`.
- **Test data**: the data states the cases need (one per rule state), special values (limits,
  invalid inputs, roles), and whether data already exists or must be created.
- **Environments**: from Step 0.
- **Scenarios → Happy path**: grouped by area, one case per distinct behaviour.
- **Scenarios → Edge cases**: negative paths, limits, empty/null, errors, permissions, behaviour
  that crosses areas.
- **Scenarios → Non-functional**: only what the sources state, plus anything the change clearly
  implies (for example, a new public endpoint implies rate limiting and auth checks), flagged
  with `<!-- REVIEW -->`. Otherwise `N/A`.
- **Open questions**: only questions still open after the user's review. Omit the branch when
  there are none.

Tag every test case following the tag table in the format reference: the cheapest layer that can
prove the behaviour with confidence.

## Step 4 — Preview and confirm

Show the preview in this shape:

````
## Test strategy mindmap — <ID> - <Title>

Test cases: <N> — [E2E] <a> · [API] <b> · [E2E-COSTLY] <c> · [UNIT] <d> · [MANUAL] <e>
Areas: <list>

Needs your review:
- <each REVIEW item and each source conflict, one line each>

Open questions:
- <each question>

```
<the full tab-indented mindmap, REVIEW markers inline>
```
````

Then ask with `AskUserQuestion`:

- **Looks good** → go to Step 5 straight away. Confirming means "write the files". Never stop
  and wait for a separate save request.
- **Edit something** → ask what to change, apply it, show the preview again, ask again.

If the user answers an open question during review, fold the answer into the cases and remove
the question.

## Step 5 — Write the files

1. **Folder**: `<paths.artifacts>/<slug>/`, default `docs/qa/<slug>/`. If
   `<slug>-mindmap.txt` already exists there, ask whether to overwrite it or write `-v2`.
2. **Text**: write `<slug>-mindmap.txt` with the confirmed tree only. Remove every
   `<!-- REVIEW -->` marker. No code fences, no legend, a trailing newline.
3. **Render**: run

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_mindmap.py" "<folder>/<slug>-mindmap.txt"
   ```

   It validates the text, writes `<slug>-mindmap.html` and `<slug>-mindmap.mm` next to it, and
   prints a JSON summary.
   - If `${CLAUDE_SKILL_DIR}` was not substituted (the path does not exist), find the script with
     Glob `**/test-strategy-mindmap/scripts/render_mindmap.py`.
   - **Exit 1 (validation errors)**: fix the `.txt`, then run again. Never hand-edit the
     generated `.html` or `.mm`.
   - **No Python 3, or the script cannot be found**: generate both files by hand following
     [references/output-formats.md](references/output-formats.md), and tell the user you did.
4. **Report**: list the three paths with one line each on how to use them, the counts from the
   summary, and any warnings the script printed. Then suggest next steps:
   `acceptance-criteria` for Gherkin, the E2E skill for the repo's framework (`e2e-cypress`,
   `e2e-playwright` or `e2e-selenium`) for the `[E2E]` cases, `api-cypress` or `api-playwright`
   for the `[API]` cases, and `test-suite-export` to send the cases to a test-management tool.

## Checklist

- [ ] Every source read; written requirement wins over the prototype; conflicts flagged
- [ ] Root is `<ID> - <Title>` with a real ID (or the title alone); nothing invented
- [ ] Every business rule and condition covered by at least one case
- [ ] Every case has one tag and one `Expected results:` with specific, observable items
- [ ] Tabs only, one line per node, no blank lines, English, glossary terms verbatim
- [ ] Preview shown and confirmed before anything was written
- [ ] `.txt` has no REVIEW markers; `.html` and `.mm` generated by the script, or by hand with a
      note to the user
