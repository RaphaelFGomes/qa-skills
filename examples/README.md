# Examples: one requirement through every skill

Real outputs of every skill in this repository, produced the way a user would produce them, on one
small project. The requirement [REQ-001 — Borrow, renew and return books](demo-app/docs/requirements/REQ-001-borrow-renew-return.md)
goes from a test strategy to running suites, load tests, reports, a bug report and a security
audit.

**Browse them in the gallery:** <https://raphaelfgomes.github.io/qa-skills/>
(the source is [index.html](index.html)). HTML reports open there; Markdown, CSV and code open on
GitHub.

## The project under test

[Demo Library](demo-app/README.md) is a small library-loans web app in plain Node.js with no
runtime dependencies: a catalog with search, filters and paging; borrowing, renewing and returning
books; fines for late returns; a JSON API described in [openapi.json](demo-app/openapi.json). Its
data, books and names are fictional.

## What each skill produced

| Step | Skill | Output |
|---|---|---|
| Plan | test-strategy-mindmap | [Mindmap](demo-app/docs/qa/req-001/req-001-mindmap.txt): 49 cases by layer, risks, test data, 8 open questions |
| | acceptance-criteria | [49 Gherkin scenarios](demo-app/docs/qa/req-001/req-001-acceptance-criteria.md), 12 of them outlines |
| | business-rule-slide | [The borrowing rule on one slide](demo-app/docs/qa/req-001/req-001-rule-slide.html) |
| | test-suite-export | [47 step-by-step cases](demo-app/docs/qa/req-001/req-001-test-cases.md) and the [CSV](demo-app/docs/qa/req-001/req-001-test-cases.csv) for TestRail |
| | qa-setup | [.qa-skills.yml](demo-app/.qa-skills.yml), run last on the full stack |
| Automate | e2e-playwright | [27 UI tests](demo-app/test/e2e) with an axe WCAG 2.2 AA scan: all pass in CI |
| | e2e-cypress | [19 UI tests](demo-app/cypress/e2e): all pass in CI |
| | e2e-selenium | [Java](demo-app/selenium-java) (18 tests) and [Python](demo-app/selenium-python) (18 tests): all pass in CI |
| | api-playwright | [34 API tests](demo-app/test/api) with contract checks against openapi.json: all pass in CI |
| | api-cypress | [35 API tests](demo-app/cypress/api): all pass in CI |
| Measure | coverage-report | [Coverage report](demo-app/docs/qa/reports/coverage-report-2026-12-14.html): 77.75% of lines, with a worklist |
| | risk-prioritization | [Manager](demo-app/docs/qa/reports/risk-prioritization-2026-12-14.html) and [developer](demo-app/docs/qa/reports/risk-prioritization-2026-12-14-dev.html) views of the gaps, ranked by risk |
| | test-pyramid | [Suite shape per feature](demo-app/docs/qa/reports/test-pyramid-2026-12-15.html): needs rebalancing, with a plan |
| | perf-locust | [Load report](demo-app/docs/qa/reports/perf-locust-2026-12-14.html): pass, search p95 4 ms at 50 users |
| | perf-k6 | [Load report](demo-app/docs/qa/reports/perf-k6-2026-12-15.html): pass, every threshold, 0 errors |
| | perf-ui | [Catalog](demo-app/docs/qa/reports/perf-ui-2026-12-14-catalog.html), [search](demo-app/docs/qa/reports/perf-ui-2026-12-14-catalog-search.html) and [My loans](demo-app/docs/qa/reports/perf-ui-2026-12-14-my-loans.html) page loads: within the Core Web Vitals budgets |
| | a11y-audit | [Accessibility audit](demo-app/docs/qa/reports/a11y-audit-2026-12-31.html) of four pages and one state: no automated check failed, 1 finding to review (the loans table at 320 px) |
| File and govern | test-failure-triage | [Triage of two red CI runs](demo-app/docs/qa/reports/test-failure-triage-2026-12-30.html): one failure, a probable app bug |
| | bug-report | [The bug the E2E scan found](demo-app/docs/qa/bugs/on-time-badge-contrast-bug.md) |
| | release-readiness | [Readiness report](demo-app/docs/qa/req-001/req-001-readiness.html) for REQ-001: not ready, 4 of 8 Definition of Done items met, with a traceability matrix |
| | skill-security-auditor | [Audit of three skills](demo-app/docs/qa/reports/skill-audits/2026-12-13-candidate-skills/summary.en.md): two approved, one rejected |

Each skill's run is recorded in [transcripts/](transcripts): the prompt, every preview and
question the skill showed, the answers used, and the files it wrote.

## How the examples were made

Claude Code ran each skill against the Demo Library as a user would: the prompt in each
transcript, then the skill's own steps, previews and bundled scripts. Where a skill asked a
question, the answer came from facts about the project (one CI environment, the roles, where the
credentials live), and the transcript shows both.

The machine where the skills ran could not start the app, so everything that needs it running ran
in GitHub Actions instead: the [examples workflow](../.github/workflows/examples.yml) starts a
fresh app for each suite, runs the E2E, API and load tests and the browser measurements, and keeps
the results. The reports were then built from those results by the skills' own scripts; no number
in them was typed by hand. Two tools played a stand-in role, and their transcripts say so: the
perf-ui and a11y-audit collectors ran in Chromium through Playwright scripts
([perf-ui](ci/perf-ui-collect.mjs), [a11y-audit](ci/a11y-collect.mjs)) instead of an MCP session,
and the security audit's inputs are two sample skills kept in
[skills-to-audit/](skills-to-audit/README.md). The machine couldn't download CI artifacts either, so
test-failure-triage, release-readiness and a11y-audit read the same result files from the commits
the workflow's last job pushes to the `examples-data` branch for every run.

## What the runs found

- **A real accessibility bug in the app.** The first CI run of the Playwright suite failed its WCAG
  scan: the "On time" badge had a contrast of 4.47:1, under the 4.5:1 minimum. bug-report wrote it
  up from the failing test, the colour was fixed (6.51:1), and the suite now passes.
- **A privacy issue in skill-security-auditor.** Its run folders recorded absolute local paths,
  including the account name. Version 1.0.1 fixed it, and the audit example was run again.
- **A wrong measurement target.** The first perf-ui run measured a search that matched no book.
  The report said so instead of hiding it; the target was fixed and the pages measured again.
- **Slips in the newest skills.** test-failure-triage wrote "1 test fail". release-readiness joined
  a reason that ends in a full stop as ".;", and kept the scratch path of its results file in the
  HTML's embedded data. All three are fixed in the scripts. The triage report was rendered again;
  the readiness report predates its two fixes: its run worked around the first, and its embedded
  data still names a `/tmp` path that the page never shows.
- **A keyboard walk that ended too early, in a11y-audit.** In the first run, the walk of the state
  reached by clicking Renew started at that button, and the collectors gave every row of the loans
  table the same selectors. So the walk looked complete after 4 Tab presses, and the report listed
  6 controls above the table as never reached, though the My loans walk reached them all. Both
  causes were fixed in the skill: selectors now stay unique on repeated rows and cards, and a walk
  that starts mid-page goes on past the end of the page, back to its first stop. Run again after
  the fix, the state's walk took 14 Tab presses and reached every control, and the report now
  includes it.

## Run it yourself

```bash
cd examples/demo-app
cp .env.example .env               # set the two passwords
node --env-file=.env server.js     # http://127.0.0.1:3000
```

The [demo app's README](demo-app/README.md) lists every suite and how to run it. To run them all
the way CI does, push a change under `examples/` and read the
[examples workflow](../.github/workflows/examples.yml).

## Layout

```
examples/
├── index.html          the gallery (published to GitHub Pages)
├── demo-app/           the project under test, with everything the skills wrote into it
├── transcripts/        one transcript per skill run
├── skills-to-audit/    sample skills, inputs of the security audit
└── ci/                 the smoke test, and the perf-ui and a11y-audit scripts used by CI
```
