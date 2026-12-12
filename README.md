# QA Skills

**Project-agnostic skills that help QA engineers plan, automate, measure and report testing with AI
coding agents.**

Each skill is a folder of instructions (plus templates and scripts where they help) that teaches
the agent one QA task end to end. The skills read your repo to learn its stack and conventions, ask
when they can't find something, and show you a preview before they write anything.

They're built for [Claude Code](https://claude.com/claude-code) and follow the open
[Agent Skills](https://agentskills.io) format, so other agents that support it can use them too.

---

## Skills

| | Skill | What it does | Status |
|---|---|---|---|
| **Plan** | [`test-strategy-mindmap`](skills/test-strategy-mindmap) | Requirement → test-strategy mindmap with every case tagged by the layer that should prove it. Writes `.txt` (Miro), `.html` (PNG/SVG export) and `.mm` (Freeplane/XMind). | ✅ |
| | [`acceptance-criteria`](skills/acceptance-criteria) | Mindmap → Gherkin acceptance criteria, as Markdown and as wiki-safe plain text, with each case's test layer kept as a tag. | ✅ |
| | [`business-rule-slide`](skills/business-rule-slide) | Business rule → a presentation-ready slide (entry points, conditions, outcomes) as HTML with PNG/SVG export, after an ambiguity check. | ✅ |
| **Build** | [`e2e-cypress`](skills/e2e-cypress) | Mindmap, ACs or a description → Cypress specs that follow your repo's conventions. | ✅ |
| | [`e2e-playwright`](skills/e2e-playwright) | The same, for Playwright Test (TypeScript). | ✅ |
| | [`e2e-selenium`](skills/e2e-selenium) | The same, for Selenium WebDriver: Java and Python from zero, any binding when tests already exist. | ✅ |
| | [`api-cypress`](skills/api-cypress) | `[API]` cases, ACs, an OpenAPI file or a description → Cypress API tests: contract, CRUD, validation, auth, filters, sorting, pagination. | ✅ |
| | [`api-playwright`](skills/api-playwright) | The same, for Playwright Test (no browser). | ✅ |
| **Report** | [`coverage-report`](skills/coverage-report) | Runs or reads coverage for any stack; manager summary, developer worklist and technical appendix in one HTML report. | ✅ |
| | [`risk-prioritization`](skills/risk-prioritization) | Re-ranks coverage gaps by risk (criticality, churn, blast radius, defect history) into manager and developer HTML reports. | ✅ |
| | [`test-pyramid`](skills/test-pyramid) | The shape of your suite, per feature: healthy, inverted, hollow, redundant. Flags rules tested only through the UI. | ✅ |
| **Measure** | [`perf-ui`](skills/perf-ui) | Page-load and flow performance in a real browser (Chrome DevTools, Playwright or Safari MCP) against Core Web Vitals budgets. | ✅ |
| | [`perf-locust`](skills/perf-locust) | Load, stress, spike, soak and scalability tests with Locust, and an HTML report with a plain-language diagnosis. | ✅ |
| | [`perf-k6`](skills/perf-k6) | The same, with k6. | ✅ |
| **File** | [`bug-report`](skills/bug-report) | A strict, greppable bug report, filed in your tracker (MCP, CLI or copy-paste) after you confirm. | ✅ |
| | [`test-suite-export`](skills/test-suite-export) | Mindmap → step-by-step test cases as CSV and Markdown, or a suite created in your test-management tool. | ✅ |
| **Setup** | [`qa-setup`](skills/qa-setup) | Discovers your stack and writes `.qa-skills.yml` for every other skill. | ✅ |
| **Secure** | [`skill-security-auditor`](skills/skill-security-auditor) | Audits any Agent Skill (folder, archive, Git repo or pasted text) and returns APPROVED or REJECTED, fail-closed: 66 checks mapped to CWE, MITRE ATT&CK and ATLAS, OWASP LLM and Agentic Top 10, NIST and CIS, plus known-CVE checks of its dependencies. Never runs the audited code. Reports in English and Portuguese. | ✅ |

The skills chain together but each one also works alone:

```
requirement ─► test-strategy-mindmap ─┬─► acceptance-criteria
                                      ├─► e2e-cypress | e2e-playwright | e2e-selenium   ([E2E] cases)
                                      ├─► api-cypress | api-playwright                  ([API] cases)
                                      └─► test-suite-export

coverage-report ─► risk-prioritization     test-pyramid · perf-ui · perf-locust · perf-k6

failing test ─► bug-report                 business-rule-slide · qa-setup

any third-party skill ─► skill-security-auditor ─► APPROVED / REJECTED
```

---

## Install

### As a Claude Code plugin (recommended)

```
/plugin marketplace add RaphaelFGomes/qa-skills
/plugin install qa@qa-skills
```

Skills are then available as `/qa:<skill>`, for example `/qa:test-strategy-mindmap`. You can also
describe what you want in plain words: each skill's description tells the agent when to use it.

### By copying folders

```bash
git clone https://github.com/RaphaelFGomes/qa-skills.git

# for one project (commit it so the whole team gets it)
mkdir -p .claude/skills && cp -R qa-skills/skills/* .claude/skills/

# or for every project on your machine
mkdir -p ~/.claude/skills && cp -R qa-skills/skills/* ~/.claude/skills/
```

Copied skills are invoked without the prefix: `/test-strategy-mindmap`. Copy only the folders you
want; each skill is self-contained.

---

## Quick start

```
/qa:test-strategy-mindmap @docs/requirements/checkout-coupons.md
```

Review the preview, answer its open questions, confirm. You get the mindmap in three formats under
`docs/qa/<id>/`. Then:

```
/qa:e2e-playwright docs/qa/proj-123/proj-123-mindmap.txt
```

Use the E2E skill for your framework (`e2e-cypress`, `e2e-playwright` or `e2e-selenium`). It reads
your existing specs to learn the house style, shows a plan, and writes the specs once you confirm.

---

## Configuration

None is required. Skills discover what they need from the repo and ask for the rest. To skip the
questions, add a `.qa-skills.yml` at your repo root:

```yaml
project:
  glossary: [SKU, PDP]
paths:
  artifacts: docs/qa
environments:
  - name: DEV
    url: https://dev.example.com
  - name: STAGING
    url: https://staging.example.com
e2e:
  framework: playwright
```

Full reference: [docs/configuration.md](docs/configuration.md).

---

## What every skill guarantees

1. **Preview before writing.** Nothing is written to disk or sent to a tracker until you confirm.
2. **No fabrication.** No invented test cases, IDs, selectors, endpoints or metrics. If a skill
   can't read or discover a value, it asks.
3. **Guesses are flagged** with `<!-- REVIEW -->` in the preview, never hidden.
4. **No secrets.** Credentials come from your environment, never from the chat or committed files.
5. **English output**, whatever language you prompt in, so artifacts can be shared across teams.
6. **Self-contained HTML.** Every report or visual is a single file with inline CSS/JS: it works
   offline and can be sent as an attachment.

More detail: [docs/conventions.md](docs/conventions.md).

---

## Repository layout

```
skills/<name>/
├── SKILL.md        instructions the agent follows (kept short)
├── README.md       the guide for humans
├── references/     detail the agent loads only when needed
├── assets/         templates the skill fills in
└── scripts/        deterministic helpers (Python standard library only)
docs/               configuration and shared conventions
scripts/            repo tooling (skill validator)
tests/              tests for bundled scripts
```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the skill checklist, then
run `python3 scripts/validate_skills.py` and `python3 -m unittest discover -s tests` before opening a
pull request.

## License

[MIT](LICENSE)
