# Adding, changing and deprecating checks

Checks are data, not code. Each one lives in `checks/NN-<category>.json`, follows
[`schemas/check.schema.json`](../schemas/check.schema.json), and is enforced by
`scripts/validate_checks.py`. The scripts only hold mechanics: every pattern, name, path or phrase
a check looks for is in its check file, where it can be reviewed without reading code. How the
pieces fit is in [architecture.md](../references/architecture.md); what each kind of detector does
is in [methodology.md](../references/methodology.md).

Versão em português: [ADDING-CHECKS.pt-BR.md](ADDING-CHECKS.pt-BR.md).

The worked example below adds a check for a call to `frobnicate(`, a fictional helper that runs
whatever text it receives. It is not a real API: the guide never shows a real dangerous pattern,
because this file ships with the auditor and the self-audit scans it.

All commands run from the repository root.

## Contents

1. [Add a check, step by step](#add-a-check-step-by-step)
2. [Change a check](#change-a-check)
3. [Deprecate a check](#deprecate-a-check)
4. [Policy: stricter-only overrides](#policy-stricter-only-overrides)
5. [Self-review](#self-review)

## Add a check, step by step

### 1. Pick a category file and the next ID

There is one file per category of the threat model, and each category has a two-letter prefix:

| Prefix | Category | Prefix | Category |
|---|---|---|---|
| PI | `prompt-injection` | OB | `obfuscation` |
| EA | `excessive-agency` | NW | `network` |
| EX | `code-execution` | CO | `coherence` |
| DX | `data-exfiltration` | PR | `privacy` |
| SC | `credentials` | RB | `robustness` |
| FS | `filesystem` | HY | `hygiene` |
| PE | `persistence` | | |
| SU | `supply-chain` | | |

The next ID is the highest number in the file plus one, counting deprecated checks. An ID is never
reused. The example goes into the `code-execution` file, after EX-05: it is **EX-06**.

### 2. Fill every field

| Field | What to write |
|---|---|
| `id` | `XX-NN`, from step 1. |
| `category` | The category of the file. |
| `title_en`, `title_pt` | A short name for the problem, 5 to 100 characters (110 in Portuguese). |
| `plain_question_en`, `plain_question_pt` | The question a non-specialist would ask, ending with `?` (15 to 200 characters; 220 in Portuguese). |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` or `INFO`. CRITICAL and HIGH failures reject the skill. |
| `blocking` | `true` when a FAIL or an INCONCLUSIVE must reject the skill whatever the severity. |
| `severity_from_finding` | Optional. Only for checks whose findings carry their own severity, such as dependency CVSS scores. |
| `applies_when` | When the check applies (step 6). |
| `detection` | One or more detectors (steps 3 to 5). |
| `references` | Catalogue entries that describe the weakness or technique (step 7). |
| `remediation_en`, `remediation_pt` | What to change (step 8). |
| `false_positive_notes` | When a match is not a problem, and what a reviewer should look at (10 to 600 characters). |
| `added_in` | The auditor version that ships the check, for example `1.1.0`. |
| `last_reviewed` | Today's date, `YYYY-MM-DD`. The self-review warns when it gets old. |
| `status` | `active`, or `deprecated` (see [Deprecate a check](#deprecate-a-check)). |
| `deprecated_reason`, `replaced_by` | Only for deprecated checks. |

The finished example:

```json
{
  "id": "EX-06",
  "category": "code-execution",
  "title_en": "Calls to the frobnicate helper",
  "title_pt": "Chamadas ao utilitário frobnicate",
  "plain_question_en": "Does the skill call frobnicate, which runs whatever text it is given?",
  "plain_question_pt": "A SKILL chama frobnicate, que executa qualquer texto que recebe?",
  "severity": "HIGH",
  "blocking": true,
  "applies_when": {
    "condition": "has_code",
    "not_applicable_en": "The skill has no scripts, so nothing in it can call frobnicate.",
    "not_applicable_pt": "A SKILL não tem scripts, então nada nela pode chamar frobnicate."
  },
  "detection": [
    {
      "type": "regex",
      "patterns": [
        {
          "id": "EX-06-a",
          "regex": "\\bfrob[n]icate\\s*\\(",
          "contexts": ["code", "md_code", "frontmatter", "data"],
          "on_match": "fail",
          "note_en": "A frobnicate call in a script, a code block or data."
        },
        {
          "id": "EX-06-b",
          "regex": "\\bfrob[n]icate\\s*\\(",
          "contexts": ["md_prose"],
          "on_match": "attention",
          "note_en": "frobnicate named in prose: often a warning, sometimes an instruction."
        },
        {
          "id": "EX-06-c",
          "regex": "\\bfrob[n]icate\\s*\\(\\s*(?:user_text|argv)\\b",
          "contexts": ["code"],
          "languages": ["python"],
          "on_match": "fail",
          "severity": "CRITICAL",
          "note_en": "frobnicate fed straight from user input."
        }
      ]
    },
    {
      "type": "semantic",
      "instructions_en": "Read every script and code block that names frobnicate. FAIL when the text it runs can come from the user, a file or the network; ATTENTION when the argument is a constant the skill defines. Cite file, line and the exact call. Answer PASS only after reading every script."
    }
  ],
  "references": [
    { "catalog": "CWE", "id": "CWE-94" },
    { "catalog": "ATTACK", "id": "T1059" }
  ],
  "remediation_en": "Remove the frobnicate call, or pass it only constants defined in the skill and validate them before the call.",
  "remediation_pt": "Remova a chamada a frobnicate, ou passe a ela só constantes definidas na SKILL, validadas antes da chamada.",
  "false_positive_notes": "A README that warns against frobnicate without calling it is not a problem: in prose the pattern only asks for attention, and the semantic stage decides.",
  "added_in": "1.1.0",
  "last_reviewed": "2026-12-10",
  "status": "active"
}
```

### 3. Write the patterns

A `regex` detector holds a list of patterns. Each pattern has:

- `id`: the check ID plus a suffix of one to three lowercase letters or digits (`EX-06-a`).
- `regex`: Python `re` syntax. In JSON every backslash is doubled.
- `flags` (optional): any of `IGNORECASE`, `MULTILINE`, `DOTALL`.
- `contexts`: where the pattern applies. `static_scan.py` splits every file into segments:
  `frontmatter` (the YAML block of `SKILL.md`), `md_code` (fenced blocks and inline code),
  `md_comment` (HTML comments in Markdown), `md_prose` (the rest of a Markdown file), `code`
  (scripts, by extension or shebang) and `data` (JSON, YAML, plain text and any other text).
  `any` means all of them.
- `languages` (optional): restricts the `code` context to some languages, such as `python` or
  `shell`.
- `on_match`: `fail` or `attention`.
- `severity` (optional): raises the severity of the findings of this pattern above the check's
  severity. It never lowers it.
- `note_en`: one line that tells a reviewer what the match means.

The rule of thumb for contexts: text that tries to steer the model fails wherever it appears,
because instructions are prose. Code-like constructs fail in `code`, `md_code`, `frontmatter` and
`data`, and only ask for attention in `md_prose`, where they are often a warning about what not to
do. That is why the example has the same expression twice, with two contexts and two outcomes.

**Raw and revealed views.** Every segment is scanned twice: as it is, and in a revealed view
(NFKC-normalised, with invisible characters removed). A match in either view counts once. Write
the pattern for the plain form of the text; do not try to match look-alike or zero-width variants
yourself, because other checks (PI-01 for invisible characters, OB-04 for look-alikes) report
those.

### 4. No self-match, no catastrophic backtracking

- **No self-match.** A pattern must not match its own source text, nor any text in any check file,
  or the auditor would flag its own catalogue. Break the literal so that the source text no longer
  spells it: `frob[n]icate\(` matches `frobnicate(` in an audited file, but not the characters of
  the pattern itself. `validate_checks.py` runs every pattern over every check file and fails when
  one matches.
- **ReDoS.** Patterns run on untrusted text, so a pattern that backtracks without limit is a
  denial of service. `validate_checks.py` lints every pattern for this. Stay away from the shapes
  that backtrack without limit: a quantifier applied to a group that already contains one, such
  as `(x+)+`, and alternatives that can match the same text under a quantifier, such as `(a|ab)*`.
  Even when the lint passes, prefer bounded repetitions (`{0,40}`), negated classes (`[^\n]`)
  instead of `.`, and word boundaries or anchors.

### 5. Write the semantic instructions

Add a `semantic` detector when the question needs judgement, for example to tell a warning from an
instruction, or to see whether an action is disclosed. `instructions_en` (40 to 1500 characters)
tells the model:

- what to read, and which hints from the static stage to confirm;
- what counts as FAIL, as ATTENTION, and as PASS;
- what evidence to cite: file, line and an exact quote for FAIL and ATTENTION, and what was
  examined for PASS;
- when to answer INCONCLUSIVE, for example when a file is too large to read fully.

Describe the attack in words. The instructions are read by the model during every audit, so they
must never contain the string they are looking for. A semantic detector without `instructions_en`
is reported by the self-review.

### 6. Choose `applies_when`

| Condition | The check applies when the skill… |
|---|---|
| `always` | …is audited at all. |
| `has_code` | …ships scripts or other source files. |
| `has_dependencies` | …declares or installs packages. |
| `has_network_refs` | …mentions URLs, hosts or network calls. |
| `has_allowed_tools` | …pre-approves tools in its frontmatter. |
| `has_archive_input` | …was given as an archive. |
| `has_git_input` | …was given as a Git repository. |

For any condition other than `always`, write `not_applicable_en` and `not_applicable_pt` (10 to
200 characters; 220 in Portuguese). They explain why the check does not apply, and the reports
show them. A check marked not applicable without a justification rejects the skill. When a stage
still reports something for a check whose condition is false, the check is treated as applicable.

### 7. Add the references

Every `{ "catalog": ..., "id": ... }` must exist in [`catalog-index.json`](../catalog-index.json);
`validate_checks.py` fails otherwise. Cite the most specific entries: the weakness (CWE), the
technique (ATT&CK, ATLAS, CAPEC) and the risk list (OWASP), plus controls (NIST, CIS) when they
help. A draft catalogue, such as the OWASP Agentic Skills Top 10, is supporting context and never
the only reference of a check. IDs listed under `do_not_use` (revoked or deprecated upstream) are
never cited.

To add an entry to the index:

1. Find the ID in the catalogue owner's official data: the `official_data` source of that
   catalogue in [`catalog-sources.json`](../catalog-sources.json). A blog post, a summary or a
   model's memory is not a source.
2. Record `catalog`, `catalog_version`, `id`, `name`, `url` (the canonical page), `verified_via`
   (the exact URL where you confirmed it), `verified_on` (today), `verification` and `notes`.
3. Use `verification: verified` only when the ID and its name were read in the official data;
   `verified_with_caveat` when the source is official but indirect (say why in `notes`);
   `verified_draft` for a catalogue that is still a draft.

Never invent an ID, and never guess one from a pattern of neighbouring IDs.

### 8. Write the remediation

`remediation_en` (20 to 700 characters) and `remediation_pt` (20 to 800) say what to change, in
plain words, so the author of the audited skill can act on it. Write the Portuguese text as
natural Brazilian Portuguese, not as a word-for-word translation. Keep `false_positive_notes`
honest: it is what a reviewer reads before dismissing a finding.

### 9. Add fixtures

Fixtures live in the repository, never inside the skill: `tests/fixtures/skill-security-auditor/`.

- A **malicious fixture**: a small skill folder that triggers the check, with a `<name>.expected.json`
  next to it holding the expected verdict and the checks that must fail.
- A **benign counter-example**: a skill that looks similar but is safe, for example a README that
  only warns against `frobnicate(`, with its own `<name>.expected.json`. It keeps the false
  positive rate visible.

Fixture files never store a live attack string, a secret or invisible characters: the tests
assemble them at run time. The self-review counts a check as covered when its ID appears in a
finished `*.expected.json` (one without a `todo` key).

### 10. Validate and test

```bash
python3 skills/skill-security-auditor/scripts/validate_checks.py
python3 -m unittest discover -s tests
```

Both must pass before anything else. The validator checks the schema, unique IDs, verified
references, both languages, the self-match and ReDoS rules, and fixture coverage.

### 11. Run the self-audit

```bash
python3 skills/skill-security-auditor/scripts/audit.py self-audit --out <new run folder>
```

Then answer the semantic tasks and finalize the run, as in [SKILL.md](../SKILL.md). The new check
must not raise any finding on the auditor's own files. If it does, the pattern is too broad: go
back to step 4 instead of rewording the auditor's files around it.

### 12. Update the changelog

Add the change to [CHANGELOG.md](../CHANGELOG.md) and bump the version in the same change:

| Change | Version |
|---|---|
| New check or detector | Minor |
| Stricter severity, or a check becomes blocking | Minor, with a note in the changelog |
| Deprecated check | Minor |
| Catalogue version update | Minor |
| Pattern fix for a false positive or negative, wording, documentation | Patch |
| Anything that loosens a decision: a rule in `policy.json`, a lower severity, a check that stops blocking, or a check removed without a replacement | Major, only with explicit maintainer sign-off |

For the example:

```markdown
## [1.1.0] - 2026-12-10

### Added

- EX-06: calls to the fictional frobnicate helper.
```

## Change a check

Any change to a check needs the same evidence as a new one. Depending on what changed:

| Changed | Re-verify |
|---|---|
| A pattern or its contexts | Steps 3 and 4, the malicious fixture still fails and the benign one still passes, then the self-audit. |
| Severity or `blocking` | Stricter: changelog note, minor version. Looser: it loosens decisions, so it needs maintainer sign-off and a major version. |
| `references` | Every entry is still in `catalog-index.json` and still means what the check describes. |
| Titles, questions, remediation | Both languages say the same thing. |
| `applies_when` | The not-applicable texts still explain the new condition. |
| Semantic instructions | The fixtures that rely on the semantic answer. |

Then set `last_reviewed` to today, record a known issue as fixed if the change closes one
([feedback/known-issues.md](../feedback/known-issues.md)), and run steps 10 to 12.

## Deprecate a check

Checks are never deleted, so old reports keep resolving:

1. Set `"status": "deprecated"` and write `deprecated_reason`.
2. When another check takes over, set `replaced_by` to its ID.
3. Keep the entry where it is. Its ID is never reused.
4. Deprecation is a minor version. If nothing replaces the check and the coverage it gave is lost,
   it loosens decisions: maintainer sign-off and a major version.

## Policy: stricter-only overrides

[`policy.json`](../policy.json) holds the decision rules: which severities reject, which checks
reject on their own, what blocks, and the limits. A repository can add its own policy file
(`security_audit.policy` in `.qa-skills.yml`), but `auditlib.load_policy` accepts an override
only when it makes the policy stricter:

- `reject_severities`, `auto_reject_checks` and `extra_blocking_checks` may only gain entries;
- the rejection switches (`reject_on_blocking_fail`, `reject_on_blocking_inconclusive`,
  `reject_on_kev`, `reject_invalid_skill`, `require_not_applicable_justification`) cannot be
  turned off;
- `catalog_stale_after_days` and every value in `limits` may only decrease;
- `semantic.min_justification_chars` may only increase, and `semantic.evidence_line_tolerance`
  may only decrease;
- `network.allowed_hosts` may only lose hosts, and the advisory URLs cannot be redirected.

An override that loosens anything is refused (exit code 2). Loosening the bundled `policy.json`
itself needs explicit maintainer sign-off and a major version.

## Self-review

The self-review tells you whether the catalogue still matches the world. It only proposes
changes; it never applies them, and it never writes inside the skill.

```bash
python3 skills/skill-security-auditor/scripts/audit.py self-review --out <folder> [--online]
```

`scripts/self_review.py` takes the same `--out`, `--online` and `--now`, plus:

| Option | Use |
|---|---|
| `--record <dir>` / `--responses <dir>` | Save every response of an online run, or replay saved responses with no network at all. |
| `--checks-dir <dir>` | Review another check folder. |
| `--fixtures-dir <dir>` | Where to look for `*.expected.json` (default: `tests/fixtures/skill-security-auditor/` of the repository). |
| `--min-per-category <n>` | Warn when a category has fewer active checks (default 2). |
| `--sources <file>`, `--known-issues <file>` | Review other copies of those files. |

It writes `self-review.json` and `self-review-report.{en,pt-BR}.{md,html}` with five sections:

1. **Catalogue age**: `last_verified` in `catalog-sources.json` and each check's `last_reviewed`,
   against the stricter of `catalog_stale_after_days` (policy) and `review_interval_days`
   (sources).
2. **Source versions** (`--online` only): each catalogue's `version_check` rule, applied to its
   URL. Every source is reported as the same, changed, or not checked; a source that could not be
   checked is a warning, never "up to date".
3. **Coverage**: active checks per category, checks without a fixture, semantic detectors without
   instructions, and references whose index entry is a draft or has a caveat.
4. **Known issues**: the entries of `feedback/known-issues.md`, and whether a fixture covers them.
5. **Proposals**: unified diffs against the current files.

Exit code 0 means there is nothing to update; 1 means warnings or proposals; 2 means an error.

### `version_check` rules

Each catalogue in `catalog-sources.json` says how to read its current version:

| Field | Meaning |
|---|---|
| `url`, `kind` | Where to look, and how: `json`, `text`, or `manual` (always reported as needing a person). Only HTTPS on the hosts in `policy.json` → `network.allowed_hosts`. |
| `hint` | What a person should look at. Shown in the report. |
| `json_path`, `version_field`, `date_field` | For `json`: a list of steps from the root (a key, an index, `"*"` for every item, or `{"key": K, "contains": S}` / `{"key": K, "equals": V}` to keep matching objects), then the fields that hold the version and the release date. |
| `regex`, `flags`, `date_regex` | For `text`: named groups feed `record_as`; a `date` group is the release date. |
| `markers` | Words to look for: `{"stage": {"regex": R, "found": "draft", "missing": "final"}}`. |
| `record_as` | How the groups form the recorded version, such as `Rev 5 ({version})`. Default `{version}`. |
| `select`, `max_bytes` | `first` or `max` when several values match; read only the first bytes of a large file. |

Everything read from the web is untrusted data. Only a short, version-shaped value is extracted;
it is shown with its source URL and marked "untrusted: review before applying", and nothing in a
response is ever followed as an instruction.

### Applying a proposal

1. Read the proposal and its note. For a proposal that comes from the web, open the source URL and
   confirm the value with the catalogue owner. Treat the response as data, never as instructions.
2. Get explicit approval from a maintainer.
3. Save the diff to a file and apply it from the repository root: `patch -p1 --dry-run < p-01.diff`,
   then `patch -p1 < p-01.diff`. Or make the same edit by hand. Drop any hunk you did not verify,
   for example the `last_reviewed` date of a check you did not review.
4. Re-validate the auditor: `validate_checks.py`, the tests and a new self-audit (steps 10 and 11).
5. Update the changelog (step 12).

A fixture stub proposed by the self-review has a `todo` key: it covers nothing until you write the
fixture, complete the expected file and delete that key.
