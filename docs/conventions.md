# Shared conventions

These rules apply to every skill in this repo. They're what makes the collection feel like one
tool. Each `SKILL.md` restates the short version in its **Ground rules** section, because a skill
must work even when copied on its own.

## 1. The guarantees

| Guarantee | How a skill implements it |
|---|---|
| Preview before writing | Build the full result in the conversation, show it, ask with `AskUserQuestion`: **Looks good** / **Edit something**. Confirming means "write it now": never ask for a separate save. Same rule before creating anything in an external tool (tracker, test-management tool). |
| No fabrication | Every output item traces to a source: the requirement, the repo, a tool's output. IDs, selectors, endpoints, metrics and file paths are read or discovered, never made up. A gap becomes a question. |
| Flag guesses | Anything inferred gets `<!-- REVIEW -->` next to it in the preview, plus a "Needs your review" list above the result. Markers never reach saved files. |
| No secrets | Credentials come from environment variables or the framework's env files. Never ask the user to paste a secret into the chat. Never write one to disk. |
| English output | Deliverables are in English whatever the input language. Glossary terms (`project.glossary`) stay verbatim. Two deliberate exceptions: `skill-security-auditor` writes its reports in English **and** Brazilian Portuguese, and ships a Portuguese README and guide, because its readers include non-specialists who must understand why a skill was rejected; and the `e2e-playwright` scaffold ships its README in both languages (`assets/scaffold/README.pt-BR.md`) for teams that read Portuguese. |
| Honest reporting | Failures are reported as failures, with the output. Skipped steps are said to be skipped. |

## 2. Settings resolution

User's message → `.qa-skills.yml` → discovery in the repo → ask. See
[configuration.md](configuration.md). When a skill had to ask, it offers to save the answer.

## 3. Artifacts

- Per-requirement outputs: `<paths.artifacts>/<slug>/<slug>-<artifact>.<ext>`, for example
  `docs/qa/proj-123/proj-123-mindmap.txt`. The slug is the lowercase requirement ID, or a short
  kebab-case title when there is no ID. The prefix keeps a file identifiable once it's attached to
  an email or a ticket.
- Repo-wide reports: `<paths.reports>/<report>-<YYYY-MM-DD>.html`.
- Never overwrite silently: ask whether to overwrite or write a `-v2`.

## 4. Classification tags

One taxonomy across all skills, defined in
[test-strategy-mindmap/references/mindmap-format.md](../skills/test-strategy-mindmap/references/mindmap-format.md):

| Tag | Layer |
|---|---|
| `[E2E]` | Through the UI |
| `[API]` | Below the UI: API, service, integration |
| `[E2E-COSTLY]` | Through the UI, but not worth it |
| `[UNIT]` | Unit / component |
| `[MANUAL]` | Human verification |

Skills that parse mindmaps also accept the older branch names (`Data mass`, `Outlines`,
`Non function requirements`, `Environment`).

## 5. HTML deliverables

- One file, inline CSS and JS, no CDN, no web fonts, no network calls. It must open offline from
  an email attachment.
- System font stack. Light background by default.
- Visuals offer **Download PNG** (2×) and, where it makes sense, **Download SVG**. Anything that
  must appear in the export is drawn inside the SVG/canvas, not as an HTML overlay.
- Data is injected into `<script>` as JSON with `<`, `>` and `&` escaped as `\u003c`, `\u003e`,
  `\u0026`.
- Templates live in the skill's `assets/` and are generic: a skill fills placeholders, never
  rewrites the template per run.

## 6. Bundled scripts

- Python 3.9+ standard library only. No `pip install`.
- Invoked as `python3 "${CLAUDE_SKILL_DIR}/scripts/<name>.py"`. If the variable was not
  substituted, find the script with Glob `**/<skill>/scripts/<name>.py`.
- A script prints a JSON summary on stdout and human-readable errors on stderr. Exit codes:
  `0` ok, `1` validation errors, `2` usage or IO error.
- Generated files are never hand-edited. Fix the input and run the script again.
- Every skill with a script documents a manual fallback in `references/` for when Python is not
  available, and tells the user when it used it.
- Scripts have tests in `tests/`.

## 7. Writing a SKILL.md

- **Frontmatter**: `name` (equal to the folder name; lowercase, digits, hyphens), `description`,
  `argument-hint`, `allowed-tools`. Nothing else unless needed.
- **`description`**: at most 1024 characters. Say what the skill does and when to use it, in
  plain words, with the phrases a user would actually type. No implementation detail: that goes in
  the body.
- **`allowed-tools`** *pre-approves* tools, so they run without a permission prompt. Pre-approve
  only read-only tools (`Read`, `Glob`, `Grep`) and the skill's own scripts. Writes, edits and
  arbitrary shell commands go through the user's normal permission flow.
- **Body**: at most 500 lines. Put long detail (format specs, framework idioms, fallbacks) in
  `references/`, one level deep, linked from the body with relative paths.
- **Structure**: purpose → Ground rules → Step 0 (settings) → numbered steps → Checklist.
- **Neutral examples only**: generic domains (checkout, password reset, library loans). Never a
  real company, product, customer, person or internal system name.

## 8. Material shared between skills

A skill must work when copied on its own, so it never links to files outside its folder. When
several skills need the same text, for example the E2E principles used by `e2e-cypress`,
`e2e-playwright` and `e2e-selenium`, each skill ships its own copy. `SHARED_FILES` in
`scripts/validate_skills.py` lists those copies, and the validator fails when they differ: edit
one, then copy it over the others.
