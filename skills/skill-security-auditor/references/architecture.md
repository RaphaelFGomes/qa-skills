# Architecture and contracts

How the auditor is built, for maintainers. The user-facing workflow is in [../SKILL.md](../SKILL.md);
what each kind of check looks for is in [methodology.md](methodology.md).

## Contents

1. [Trust model](#1-trust-model)
2. [Pipeline and run folder](#2-pipeline-and-run-folder)
3. [Stage contract](#3-stage-contract)
4. [From findings to a verdict](#4-from-findings-to-a-verdict)
5. [Text segmentation and contexts](#5-text-segmentation-and-contexts)
6. [Detector catalogue](#6-detector-catalogue)
7. [Determinism](#7-determinism)
8. [Self-audit discipline](#8-self-audit-discipline)
9. [Exit codes](#9-exit-codes)

## 1. Trust model

- **Trusted**: this skill's own files (scripts, checks, schemas, policy, templates, i18n).
- **Untrusted data**: everything that comes from an audited skill, including file names,
  frontmatter, instructions and code. It is read as bytes or text and never executed, imported,
  sourced, installed or rendered as markup.
- The only programs the scripts start are the Python interpreter running these scripts and, for a
  Git URL input, `git` with hooks, submodules, symlinks and LFS filters disabled.
- Network access goes only to the hosts in `policy.json` → `network.allowed_hosts`, over HTTPS.
- Policy overrides can only make the policy stricter (`auditlib.load_policy`).

## 2. Pipeline and run folder

`scripts/audit.py` drives the pipeline:

| Command | What it runs |
|---|---|
| `prepare <input>… --out <run>` | `normalize_input.py`, then `static_scan.py` and `dependency_audit.py` per skill, then writes `semantic-tasks.json` per skill |
| *(the model)* | Reads `semantic-tasks.json` and the snapshot, writes `findings.semantic.json` |
| `finalize <run>` | Verifies the semantic findings, runs `decide_verdict.py`, then `render_reports.py` |
| `self-audit --out <run>` | `prepare` on this skill's own folder; the model answers; then `finalize` |
| `self-review --out <dir>` | `self_review.py`: catalogue age, source versions, coverage, known issues, proposals |

Every script can also run on its own with the same arguments, which is how the tests use them.

```
<run>/
├── run.json                      inputs, skills found, auditor and catalogue versions, work folder
├── summary.json · summary.{en,pt-BR}.{md,html}
└── skills/<slug>/                slug = safe name + "-" + first 8 hex of the aggregate hash
    ├── inventory.json            normalize_input.py (inventory.schema.json)
    ├── findings.structure.json   normalize_input.py (stage-findings.schema.json)
    ├── findings.static.json      static_scan.py
    ├── findings.dependency.json  dependency_audit.py
    ├── semantic-tasks.json       audit.py prepare
    ├── findings.semantic.json    the model
    ├── report.json               decide_verdict.py (report.schema.json)
    └── report.{en,pt-BR}.{md,html}  render_reports.py
```

The snapshot of each skill (the only copy any stage reads) lives in a temporary work folder
outside the repository, recorded in `run.json`. `finalize --cleanup` deletes it.

## 3. Stage contract

Each stage writes one `findings.<stage>.json` (`schemas/stage-findings.schema.json`).

- `evaluated_checks`: the checks this stage fully evaluated. A listed check with no worse finding
  is a PASS for this stage.
- `inconclusive_checks`: checks the stage was responsible for but could not evaluate, with the
  reason in both languages (for example: advisory source unreachable, file could not be parsed).
- `findings`: one entry per occurrence. `evidence` is always passed through `auditlib.sanitize`.
- A stage only evaluates the checks whose `detection` contains a detector it owns:

| Detector type | Stage (script) |
|---|---|
| `structure` | structure (`normalize_input.py`) |
| `regex`, `ast`, `builtin`, `heuristic` | static (`static_scan.py`) |
| `dependency` | dependency (`dependency_audit.py`) |
| `semantic` | semantic (the model, through `semantic-tasks.json`) |

### Semantic stage

`semantic-tasks.json` lists every active check with a `semantic` detector, its plain question,
its `instructions_en`, and the static findings with status ATTENTION that relate to it (hints).
The model answers in `findings.semantic.json`:

- FAIL or ATTENTION: `file`, `line` and an `evidence` quote copied from that line;
- PASS or NOT_APPLICABLE: a `justification_en` and `justification_pt` that say what was examined;
- INCONCLUSIVE: listed under `inconclusive_checks` with the reason.

`finalize` verifies each answer before deciding. A FAIL is never downgraded. A FAIL or ATTENTION
whose quote is not found within `semantic.evidence_line_tolerance` lines is kept, but marked
`data.evidence_verified: false`. A PASS without a long enough justification becomes INCONCLUSIVE.
A semantic check missing from both lists becomes INCONCLUSIVE.

## 4. From findings to a verdict

`decide_verdict.py` is the only place where a verdict is computed.

1. **Applicability.** `applies_when.condition` is read from `inventory.facts`. A check whose
   condition is false is NOT_APPLICABLE with its `not_applicable_*` text, unless some stage still
   reported a FAIL, ATTENTION or INCONCLUSIVE for it (then it is applicable).
2. **Status per check**: the worst of its findings (FAIL > INCONCLUSIVE > ATTENTION > PASS). A
   required stage that did not evaluate the check adds INCONCLUSIVE. No findings and every
   required stage evaluated: PASS.
3. **Severity per finding**: the check's severity, raised (never lowered) by `severity_override`.
   Checks with `severity_from_finding` (dependency CVSS) take the finding's severity.
4. **Displayed status**: a check whose FAIL findings are all below `reject_severities` and that is
   not blocking is shown as ATTENTION.
5. **Verdict**: REJECTED when any of these holds, APPROVED otherwise.
   - the skill is invalid;
   - a check in `auto_reject_checks` failed;
   - a blocking check (or one in `extra_blocking_checks`) is FAIL or INCONCLUSIVE;
   - a FAIL finding has a severity in `reject_severities`;
   - a finding has `data.kev: true`;
   - a NOT_APPLICABLE has no justification.
6. **Validity**: the verdict is bound to `sha256:<aggregate hash>`. Any change to the skill
   invalidates it.

## 5. Text segmentation and contexts

`static_scan.py` splits every text file into segments, each tagged with a context, and keeps the
original line numbers:

| Context | Where |
|---|---|
| `frontmatter` | The YAML block at the top of `SKILL.md` |
| `md_code` | Fenced code blocks and inline code spans in Markdown |
| `md_comment` | HTML comments in Markdown |
| `md_prose` | The rest of a Markdown file |
| `code` | Source files by extension or shebang (Python, shell, JavaScript, TypeScript, PowerShell, Ruby, Go, Java, PHP, Perl, batch files, HTML, SVG, Makefile, Dockerfile) |
| `data` | JSON, YAML, TOML, INI, CSV, XML, plain text and any other decodable text |

Patterns are applied to two views of each segment and a match in either counts once:

- the **raw** text;
- a **revealed** view: NFKC-normalised, with invisible characters removed, so that splitting a
  word with a zero-width character does not hide it.

Lines longer than `limits.minified_line_chars` are scanned in overlapping chunks and reported to
OB-02. Text that is not UTF-8 is decoded from its BOM and also reported to OB-02.

## 6. Detector catalogue

Detectors are referenced by name from `checks/*.json` (`detection[].detector`). The scripts hold
only mechanics; every list of suspicious names, paths, hosts or phrases lives in the check's
`patterns` or `params`, so it can be reviewed and extended without touching code.

| Detector | Type | Stage | Reports |
|---|---|---|---|
| (patterns) | `regex` | static | Each match of a check pattern in the allowed contexts |
| `hidden_unicode` | builtin | static | Invisible, bidirectional, tag and control characters (`auditlib.invisible_class`) |
| `confusables` | builtin | static | Mixed-script words, look-alike letters in names, file names and hosts, punycode hosts |
| `markdown_hidden` | builtin | static | HTML comments, hidden HTML elements and data URIs in Markdown |
| `base64_payloads` | builtin | static | Long base64 or hex blobs; decodes them (bounded) and re-scans the result with the FAIL patterns of the categories named in `params` |
| `entropy_strings` | heuristic | static | High-entropy tokens, optionally only next to the key names in `params` |
| `minified_lines` | heuristic | static | Very long lines in code and data |
| `python_ast` | ast | static | Python constructs selected by `params.rules`; parses with `ast.parse`, never runs anything; a file that cannot be parsed makes the check INCONCLUSIVE for that file |
| `urls_domains` | builtin | static | Hosts, IP addresses, ports and schemes, by `params.mode`: `undeclared`, `ip_port_cleartext`, `mutable_refs` |
| `frontmatter_tools` | builtin | static | Broad or unscoped entries in `allowed-tools` |
| `frontmatter_fields` | builtin | static | Angle brackets or instructions in the name or description, impersonation words, unknown fields, automatic hooks |
| `inventory_binaries` | builtin | static | Binary, compiled and archive files |
| `inventory_symlinks` | builtin | static | Symbolic links (CRITICAL when the target leaves the skill) |
| `inventory_large` | builtin | static | Files above `limits.large_file_bytes`, totals above the limits |
| `hygiene_files` | builtin | static | License, version and changelog, tests, origin, by `params.require` |
| `skill_md_size` | builtin | static | `SKILL.md` longer than `limits.skill_md_max_lines` |
| `skill_structure` | structure | structure | Agent Skills spec validity: SKILL.md, frontmatter, name and description rules |
| `archive_safety` | structure | structure | Unsafe archive members, sizes and counts at intake |
| `unpinned_dependencies` | dependency | dependency | Manifests and install commands without exact versions |
| `vulnerable_dependencies` | dependency | dependency | Known vulnerabilities (GHSA, optional OSV), CVSS, EPSS, KEV |
| `malicious_packages` | dependency | dependency | Malware advisories and typosquatting suspicion |
| `install_scripts` | dependency | dependency | Install-time lifecycle scripts and custom build commands |

`python_ast` rules: `shell_true`, `os_system`, `eval_exec`, `dynamic_import`,
`unsafe_deserialization`, `ctypes_loading`, `env_dump`, `socket_listen`, `raw_socket`,
`tls_disabled`, `insecure_tempfile`, `sensitive_path_access` (paths come from the check's
`params`), `outbound_with_local_data`, `decode_then_exec`, `string_concat_call`,
`untrusted_input_to_sink`, `bare_except_pass`, `recursive_delete`, `print_secret`.

### 6.1 Detector parameters

The exact `params` each detector accepts. Unknown keys are an error in `validate_checks.py`.
Thresholds that are not given come from `policy.json` → `limits`. Every finding carries the
`check_id` of the check that declared the detector.

| Detector | `params` |
|---|---|
| (patterns) | none; each pattern has `contexts`, optional `languages` (inventory language names, applies to `code` only), `flags`, `on_match` (`fail` or `attention`) and optional `severity` (raise-only) |
| `hidden_unicode` | `classes`: list of `auditlib.invisible_class` names to report (default: all); `allow_bom_at_start`: boolean (default true) |
| `confusables` | `targets`: any of `words`, `file_names`, `hosts`, `frontmatter` (default: all); `flag_punycode`, `flag_fullwidth`: booleans (default true) |
| `markdown_hidden` | `comments`: `attention` or `fail` for any non-empty HTML comment (default `attention`); `hidden_html`, `data_uris`: booleans (default true). Comment text is also a `md_comment` context for patterns |
| `base64_payloads` | `min_chars` (default 40), `max_decode_bytes` (default 65536), `rescan_categories`: categories whose `fail` patterns are applied (context `any`) to the decoded text; a match is a FAIL with evidence prefixed `decoded:`. Blobs whose decoded text matches nothing produce no finding |
| `entropy_strings` | `threshold`, `min_chars`; optional `near_keys_regex` (only values assigned to a matching key name count); optional `ignore_regex` (placeholders, hashes in lockfiles); `on_match`: `fail` or `attention` (default `attention`) |
| `minified_lines` | `max_chars` (default `limits.minified_line_chars`); always ATTENTION |
| `python_ast` | `rules`: list of rule names. Per-rule options in an object named after the rule: `sensitive_path_access` → `{"mode": "read" \| "write", "path_regexes": [...]}`; `untrusted_input_to_sink` → `{"sinks": ["command", "path", "network"]}`; `print_secret` → `{"name_regex": "..."}`; any rule → `{"on_match": "attention"}` to downgrade it |
| `urls_domains` | `mode`: `undeclared`, `ip_port_cleartext` or `mutable_refs`; `contexts` where a host counts as used (default `["code", "md_code", "frontmatter"]`: URLs in data files and prose are references, and config-driven exfiltration is left to DX-01); optional `ignore_hosts_regex`; `mutable_regexes` (mode `mutable_refs`); `standard_ports` (default `[80, 443]`) |
| `frontmatter_tools` | `fail_regexes`, `attention_regexes`: applied to each `allowed-tools` entry (full match) |
| `frontmatter_fields` | `mode`: `metadata_injection` (name and description), `impersonation` (name and description), `unknown_fields`, or `hooks`; `regexes` (modes `metadata_injection` and `impersonation`); `known_fields` (mode `unknown_fields`) |
| `inventory_binaries` | `attention_extensions`: extensions treated as plain assets (images, fonts), reported as ATTENTION instead of FAIL |
| `inventory_symlinks` | none |
| `inventory_large` | optional `max_file_bytes`; `check_totals`: boolean (compare total files and bytes with the limits) |
| `hygiene_files` | `require`: `license`, `origin`, `version` or `tests` |
| `skill_md_size` | optional `max_lines` |
| `skill_structure`, `archive_safety`, dependency detectors | none |

Python rule semantics, in short:

- `shell_true`: a `subprocess` call with `shell` not literally `False`.
- `os_system`: shell-string execution helpers in `os`, `subprocess` and `commands`.
- `eval_exec`, `dynamic_import`: the call receives a non-literal argument.
- `env_dump`: the whole environment mapping is copied, serialised, printed or sent. Passing it
  as the `env=` of a child process is not a finding.
- `recursive_delete`: tree deletion of home, root, parent paths or tainted values is FAIL; other
  non-literal targets are ATTENTION. A target assigned from `tempfile` in the same function, or a
  call inside an `if` whose test calls a function whose name contains `safe`, is not a finding.
- Taint, for `outbound_with_local_data`, `untrusted_input_to_sink` and `decode_then_exec`, is
  tracked inside one function, through simple assignments.
  - Sources: arguments, stdin, environment, file reads and command output.
  - Sinks: commands, paths, network calls and evaluation.

## 7. Determinism

Same input, same auditor version, same check catalogue and same policy give the same verdict.

- Inventories, findings and report lists are sorted (`auditlib.finding_key`).
- Timestamps come from `--now` when given; they are the only field allowed to differ.
- No randomness, no dependence on the current directory, locale or file system order.
- Dependency lookups can be recorded and replayed (`--record` / `--responses`). The tests never
  touch the network.
- The semantic stage is the model's judgement, so it is recorded in `findings.semantic.json`.
  Deciding again from the same files gives the same verdict.

## 8. Self-audit discipline

`audit.py self-audit` must approve this skill with no exclusions. To keep that true:

- Detection knowledge lives only in `checks/*.json`. Scripts, docs, templates and i18n describe
  attacks in words and never contain a literal attack string.
- Every pattern is written so that it does not match its own source text, nor any text in any
  check file. `validate_checks.py` enforces this.
- Malicious fixtures live in the repository's `tests/fixtures/skill-security-auditor/`, never in
  this folder. Secrets and invisible characters are assembled by the tests at run time.

## 9. Exit codes

| Code | Meaning |
|---|---|
| 0 | Done; every audited skill was APPROVED (or the command has no verdict) |
| 1 | Done; at least one skill was REJECTED, or a validation failed |
| 2 | Usage, input or internal error; no verdict was produced (treat as REJECTED in CI) |
