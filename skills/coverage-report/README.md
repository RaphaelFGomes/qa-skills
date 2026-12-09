# coverage-report

Find out how well the code is tested, in words a manager can use and with a worklist a developer
can act on. Works for any stack.

```
/qa:coverage-report
/qa:coverage-report web
/qa:coverage-report feature checkout-coupons
/qa:coverage-report diff --static
```

(Installed by copying the folder instead of using the plugin? The command is `/coverage-report`.)

## What you get

One HTML file, `docs/qa/reports/coverage-report-<date>.html`. It opens offline from an email
attachment.

1. **Verdict banner** and one sentence: are we safe to ship?
2. **At a glance**: one row per area with a traffic light, a bar labelled with its metric and
   counts (for example "69.11% of lines (3911/5659)"), and what it means.
3. A chart of coverage by area, with **Download PNG** and **Download SVG**.
4. What is working, where the risk is, ranked next steps, a short glossary.
5. **Developer worklist**: the gap to the target, the hot-spot folder, files at 0%, and the files
   whose tests would move the number most, each with the concrete test to add.
6. **Technical appendix**: numbers against thresholds, files under threshold with their
   uncovered lines, the E2E inventory, and expected-but-missing E2E scenarios.

## How it works

1. Discovers your packages, test runners, coverage commands, artifact paths and thresholds from
   the repo (or from `.qa-skills.yml`).
2. Runs the suite, reads a cached artifact, or asks you or CI to run it once and reads the
   result. Static mode maps "has at least one test" by reading code, with no run at all.
3. A bundled script parses the artifact and does the arithmetic. Nothing is typed by hand.
4. Shows the report as a preview. You pick **Looks good** or **Edit something**; confirming writes
   the file.

Supported artifacts: lcov, Cobertura, JaCoCo, Istanbul (`coverage-summary.json` and
`coverage-final.json`), coverage.py JSON, Go coverprofile.

## Lights

| Light | Meaning |
|---|---|
| Green | every gated metric is at least 10 points above its threshold |
| Amber | passes, with less than 10 points of margin |
| Red | a gated metric is below its threshold |
| Grey | could not be measured, with the reason |

A package with no configured threshold is judged against 80% of lines, and the report says that
is a default, not a project rule. E2E suites have no percentage; they are counted as scenarios.

## Configuration (optional)

```yaml
paths:
  reports: docs/qa/reports
coverage:
  thresholds:
    default: {lines: 80}
    packages:
      web: {lines: 75, branches: 55}
  packages:
    - name: web
      command: npm run test:coverage
      artifact: web/coverage/lcov.info
  e2e_dirs: [tests/e2e]
```

See the [configuration reference](../../docs/configuration.md).

## Requirements

- Python 3.9+ (standard library only). Without it the skill follows a manual fallback and says so.
- The project's own test runner, when you want a fresh run.

## Troubleshooting

| Symptom | Fix |
|---|---|
| The suite cannot run from the agent's shell (database, Docker) | Run it yourself with an lcov or JSON reporter and tell the skill where the file is |
| "unresolved paths" warning | The artifact lists files that are not under the repo root. Check `--root` or re-run coverage from the repo root |
| The percentage looks too high | The runner only reports files the tests loaded. Configure its coverage include so untested files count, for example `coverage.include` in Vitest |
| Report already exists | Choose overwrite or a `-v2` file |
