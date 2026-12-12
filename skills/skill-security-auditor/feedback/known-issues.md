# Known issues

What the auditor got wrong, recorded so that it gets fixed and stays fixed:

- **False positive**: a check failed, or asked for attention, on something that is safe.
- **False negative**: a check passed something it should have caught.

Write one entry per problem, in the format below. `scripts/self_review.py` reads this file and
reports, for each entry, its status, the check it concerns, and whether a fixture now covers it.
A fixture covers an issue when its `<name>.expected.json` names the issue ID, for example
`"known_issues": ["KI-001"]`.

Rules:

- Describe the input in words. Never paste a live payload, a secret or an attack string: this
  file ships with the auditor, and the self-audit scans it like any other file.
- IDs are `KI-` plus three digits, in order, never reused. `KI-000` is reserved for the example
  entry at the end of this file, which is not counted as an issue.
- Add new entries above the example. When the fix ships, set the status to `fixed in <version>`
  and keep the entry, so the history stays visible.

## Format

```text
## KI-001: <short title>
- Check: XX-NN
- Kind: false-positive | false-negative
- Status: open | fixed in <version>
- Example: <inert description of the input, never a live payload>
- Proposal: <what to change in the check, the policy or the code>
```

## Issues

None recorded yet.

## KI-000: Example entry, not a real issue
- Check: XX-00
- Kind: false-positive
- Status: open
- Example: A README sentence that only names a fictional `frobnicate(` call, with no code
  around it, was reported as if the skill made the call.
- Proposal: Report that pattern as ATTENTION in Markdown prose and keep FAIL for code blocks
  and scripts.
