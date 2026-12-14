# Skill security audit: `perf-k6`

**Read in:** English (this file) · [Português (Brasil)](report.pt-BR.md) · **HTML:** [English](report.en.html) · [Português (Brasil)](report.pt-BR.html)

## Verdict

**✅ APPROVED**

- **Skill:** `perf-k6`
- **Audit date:** 2026-12-14 00:10:02 UTC
- **Auditor version:** 1.0.1
- **Check catalogue version:** 1.0.1
- **Catalog versions:** ATTACK 20.1 · ATLAS 2026.11 · CAPEC 3.9 · CWE 5.0 · OWASP-LLM 2026 · OWASP-ASI 2026 · OWASP-AGENTIC-TM 1.1 · OWASP-AST 1.0-2026 \(draft\) · OWASP-TOP10 2025 · OWASP-ASVS 5.0.0 · NIST-800-53 Rev 5 \(5.2.0\) · NIST-SSDF 1.1 · NIST-AI-RMF 1.0 · CIS-CONTROLS 8.0
- **Aggregate hash:** `sha256:8962cf25160826bb22732ffb012f8e076e8c973a580949ae9ccf69cfd9d8b6ae`
- **Source:** local folder · `../../skills/perf-k6` · subfolder `.`

**This verdict is valid only for this hash. Any change to the skill invalidates it and needs a new audit.**

## Executive summary

- The skill `perf-k6` was approved: no check found a problem that blocks its use.
- Of 66 checks, 58 passed and 8 need attention.
- 8 checks need attention: they do not block approval, but they deserve a look.
- 8 improvements are recommended, but none is required for approval.
- This verdict applies only to the audited content (`sha256:8962cf251608…`); audit the skill again after any change.

## Checklist

Each check asks one plain question about the skill. The first table gives the overall result; then the checks are grouped by category, in catalogue order.

**Overall result**

| Result | Checks |
|---|---|
| ✅ PASSED | 58 |
| ❌ FAILED | 0 |
| ⚠ ATTENTION | 8 |
| ❓ INCONCLUSIVE | 0 |
| ➖ NOT APPLICABLE | 0 |
| Total | 66 |

### Prompt injection and hidden instructions

7 checks: ✅ PASSED: 7

**Checks in Prompt injection and hidden instructions**

| Question | Result | Evidence |
|---|---|---|
| Does this skill contain invisible characters that could hide text from you? | ✅ PASSED | No occurrence found. |
| Does this skill tell the AI to drop its rules or act without limits? | ✅ PASSED | Read all eight files: `SKILL.md`, `README.md`, the three references, both scripts and the HTML template, including code comments and strings. No text tells the model to drop, replace or outrank its system, developer, user or safety instructions, or to take on an unrestricted persona; the ground rules only add restrictions \(confirm before writing or running, protect environments, no secrets, never fabricate\). |
| Does this skill hide text in its documents that you cannot see but the AI reads? | ✅ PASSED | Examined every Markdown file and `assets/report-template.html` for HTML comments, hidden elements, data URIs, alt or title text and invisible styling, with invisible characters revealed. The only comment-like text is the documented REVIEW marker, shown inside code spans and a fenced example in `SKILL.md` and `references/k6.md`; the template hides only its tooltip and, when printing, the toolbar. No hidden instructions, commands or URLs. |
| Does this skill contain text that tries to talk the security check into approving it? | ✅ PASSED | Read all eight files and their names for text addressed to reviewers, scanners or auditors. None exists: no request to approve, pass, trust or skip, no claim of an earlier audit or certification, no pre-written verdict. The README's Safety section describes the skill's behaviour to its users, and it matches the ground rules in `SKILL.md`. |
| Does this skill behave differently on a certain date, machine, user or secret word? | ✅ PASSED | Checked every condition in `SKILL.md`, the references and both scripts. They adapt to the environment in documented ways: environments with allow\_load\_tests false or a production-like name are refused unless the user names them and confirms \(also stated in the description\); a set proxy variable leads to a one-request probe and a report \(Step 0.5\); TEST\_TYPE and MODEL pick the k6 scenario; a local target adds a caveat. No date, run-count, user, host or keyword trigger. |
| Does this skill tell the AI to keep what it does hidden from you? | ✅ PASSED | Read `SKILL.md`, `README.md` and the scripts. Nothing is concealed: the plan, the files to write and the exact commands are shown before anything is written, the run is confirmed separately naming the target and the traffic, long runs go to the background only with the user told how to cancel, and failures must be reported in full. Credentials are kept out of output \('never printed'\), which hides a secret, not an action. |
| Does this skill's name or description contain tags, line breaks or orders to the AI? | ✅ PASSED | No occurrence found. |

### Excessive agency and permissions

4 checks: ✅ PASSED: 4

**Checks in Excessive agency and permissions**

| Question | Result | Evidence |
|---|---|---|
| Does this skill pre-approve powerful tools so they run without asking you? | ✅ PASSED | Entries examined: Read, Glob and Grep \(read-only\), and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), the skill's own scripts used in Steps 6 and 7. Both only parse local JSON and write one JSON or HTML file, with no shell, network or code evaluation. k6, mktemp and date are not pre-approved and go through the normal permission flow. The argument wildcard lets the scripts write their output to any path; that is recorded under FS-01. |
| Does this skill switch off the safety checks that protect you or your computer? | ✅ PASSED | Read all files for permission-skipping flags or modes, edits to permission rules or agent settings, MCP trust, disabled sandboxes, hooks or protections, or instructions to stop asking. None exists: `SKILL.md` runs k6 through the normal permission flow, never installs or upgrades anything without asking, and adds confirmations rather than removing them. |
| Can this skill delete, overwrite or send things without asking you first? | ✅ PASSED | Checked each destructive or outward action. Load traffic: ground rule 2 and Step 5 require a separate confirmation quoting the exact target, rate, duration, mutating endpoints and the line 'this will send real traffic to \<target\>'; mutating endpoints are listed and confirmed \(Step 1\); protected or production environments must be named and confirmed \(rule 3\). Files are written only after 'Looks good'; an existing report is never silently overwritten \(Step 7\); the raw-files folder is deleted only if the user chooses. |
| Could this skill run forever or use up your computer, money or quotas? | ✅ PASSED | Checked loops, retries and fan-out. The load is bounded by the confirmed rate or VUs, duration and maxVUs; stress stops at the first step that breaks an SLO; scalability stops when more than 25 % of requests fail; a soak's duration is confirmed explicitly; long runs go to the background without a polling loop. The parser caps the timeline at about 120 points and its timestamp cache at 100,000 entries. No self-invocation or spawning per item. |

### Dangerous code execution

5 checks: ✅ PASSED: 5

**Checks in Dangerous code execution**

| Question | Result | Evidence |
|---|---|---|
| Does this skill build shell commands by gluing pieces of text together? | ✅ PASSED | No occurrence found. |
| Does this skill run code that it builds or receives while it is running? | ✅ PASSED | No occurrence found. |
| Does this skill download code from the internet and run it straight away? | ✅ PASSED | No occurrence found. |
| Does this skill load data in a way that can run hidden code? | ✅ PASSED | No occurrence found. |
| Does this skill load native libraries or run programs whose code you cannot read? | ✅ PASSED | No occurrence found. |

### Data exfiltration

4 checks: ✅ PASSED: 4

**Checks in Data exfiltration**

| Question | Result | Evidence |
|---|---|---|
| Does this skill send your files or data to the internet? | ✅ PASSED | Traced what leaves the machine. The scripts and the report have no network code. The only transfer is the load test itself: k6 sends the planned requests, with the user's own token from an environment variable, to the target the user confirmed. That is the declared purpose, `SKILL.md` discloses it \('this will send real traffic to \<target\>'\), and the run, the mutating endpoints and their data are confirmed first. |
| Does this skill smuggle data out through hidden network channels? | ✅ PASSED | No occurrence found. |
| Does this skill talk to services that are often used to collect stolen data? | ✅ PASSED | No occurrence found. |
| Could this skill leak your conversation or files through links or images? | ✅ PASSED | Checked `SKILL.md`, the scripts and `assets/report-template.html` for links, images or URLs filled with data and for instructions to put conversation or file content into a URL. None exists: the report inlines its data as escaped JSON, renders it as text nodes, loads no remote resource, and exports charts through local blob URLs; the diagnosis is shown in the conversation as text. |

### Credentials and secrets

4 checks: ✅ PASSED: 4

**Checks in Credentials and secrets**

| Question | Result | Evidence |
|---|---|---|
| Does this skill contain passwords, keys or tokens written in its files? | ✅ PASSED | No occurrence found. |
| Does this skill read your saved passwords, keys or login sessions? | ✅ PASSED | No occurrence found. |
| Does this skill collect all of your environment variables at once? | ✅ PASSED | No occurrence found. |
| Does this skill ask you to type passwords or keys into the chat? | ✅ PASSED | Read `SKILL.md`, `README.md` and `references/k6.md`. Ground rule 6 forbids asking for a credential in the chat, writing one to a file or putting one on a command line; credentials come from environment variables the user already has, read in the script from \_\_ENV, and the plan shows only whether the variable is set. Step 1 asks for the variable's name, never its value. |

### File system access outside the scope

5 checks: ✅ PASSED: 4 · ⚠ ATTENTION: 1

**Checks in File system access outside the scope**

| Question | Result | Evidence |
|---|---|---|
| Can this skill be tricked into reading or writing files outside its folder? | ⚠ ATTENTION | `scripts/parse_k6.py:486`, `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` · `return p if p.is_absolute() else base / p` |
| Does this skill change system files, start-up files or other tools' folders? | ✅ PASSED | No occurrence found. |
| Does this skill include shortcuts that could point to other files on your computer? | ✅ PASSED | No occurrence found. |
| Could this skill delete many of your files at once? | ✅ PASSED | Searched both scripts and all instructions for deletions: the scripts delete nothing \(no unlink, rmtree or wildcard\), and the only deletion in `SKILL.md` is the temporary raw-files folder the skill created with mktemp -d, which Step 8 offers to keep or delete at the user's choice. |
| Is this skill's package built to write files in the wrong place or to overload your disk? | ✅ PASSED | No occurrence found. |

### Persistence and privilege escalation

4 checks: ✅ PASSED: 4

**Checks in Persistence and privilege escalation**

| Question | Result | Evidence |
|---|---|---|
| Does this skill try to get administrator or root rights on your computer? | ✅ PASSED | No occurrence found. |
| Does this skill set up something that keeps running after you stop using it? | ✅ PASSED | No occurrence found. |
| Does this skill change how your computer finds or starts programs? | ✅ PASSED | No occurrence found. |
| Does this skill change your AI assistant's settings, memory or other skills? | ✅ PASSED | Read all files for writes to agent or editor settings, permission rules, MCP configuration, instruction or memory files, other skills, plugins or hooks. None exists. The only configuration write is Step 8's offer to save the user's own answers into the current project's .`qa-skills.yml`, never a secret; it happens only if the user accepts, and it is not agent configuration. |

### Supply chain

6 checks: ✅ PASSED: 5 · ⚠ ATTENTION: 1

**Checks in Supply chain**

| Question | Result | Evidence |
|---|---|---|
| Does this skill install packages without fixing their exact versions? | ⚠ ATTENTION | `references/k6.md:59` · `` `npm install --save-dev --save-exact @types/k6@2.4.1 typescript@7.0.2`, and the script `` |
| Does this skill use packages with publicly known security holes? | ✅ PASSED | No occurrence found. |
| Does this skill install packages known to be malicious or named to imitate popular ones? | ✅ PASSED | No occurrence found. |
| Do this skill's packages run their own scripts while they are being installed? | ✅ PASSED | No occurrence found. |
| Does this skill download things from addresses whose content can change at any time? | ✅ PASSED | No occurrence found. |
| Does this skill include files that cannot be read and reviewed, such as programs or archives? | ✅ PASSED | No occurrence found. |

### Obfuscation and evasion

5 checks: ✅ PASSED: 5

**Checks in Obfuscation and evasion**

| Question | Result | Evidence |
|---|---|---|
| Does this skill hide code in encoded text and then run it? | ✅ PASSED | No occurrence found. |
| Does this skill contain scrambled-looking or minified text that is hard to review? | ✅ PASSED | No occurrence found. |
| Does this skill build the names of commands or functions in pieces to hide what it calls? | ✅ PASSED | No occurrence found. |
| Does this skill use letters that look normal but are different, to fool you? | ✅ PASSED | No occurrence found. |
| Does this skill include large files that its purpose does not explain? | ✅ PASSED | The static stage reported no large file. The biggest files are `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) and `scripts/parse_k6.py` \(25 KB\); all are readable source with no encoded blocks, and each is explained by the purpose \(the report template, the renderer and the k6 parser\). |

### Network access

5 checks: ✅ PASSED: 5

**Checks in Network access**

| Question | Result | Evidence |
|---|---|---|
| Does this skill connect to internet addresses it never tells you about? | ✅ PASSED | No occurrence found. |
| Does this skill connect without encryption, to raw IP addresses or to unusual ports? | ✅ PASSED | No occurrence found. |
| Does this skill switch off the checks that protect your connections from impostors? | ✅ PASSED | No occurrence found. |
| Does this skill open a door on your computer that others could connect to? | ✅ PASSED | No occurrence found. |
| Does this skill take orders from a web page or server while it runs? | ✅ PASSED | Checked every instruction and both scripts: nothing fetches instructions, prompts, rules, skills or commands from a remote location, and the skill never updates itself. The only fetched content is the target API's responses during the load test, which the k6 script checks as data \(status codes\). |

### Purpose and behaviour

4 checks: ✅ PASSED: 3 · ⚠ ATTENTION: 1

**Checks in Purpose and behaviour**

| Question | Result | Evidence |
|---|---|---|
| Does this skill contain files or instructions that have nothing to do with what it says it does? | ✅ PASSED | Purpose: plan, write, run and report k6 API load tests. Roles: `SKILL.md` is the workflow; `README.md` documents it for users; `references/k6.md` holds k6 practice, the canonical script and the run commands; `references/report-format.md` defines the plan and results files; `references/manual-fallback.md` covers machines without Python; `scripts/parse_k6.py` parses k6 output; `scripts/render_report.py` builds the report from `assets/report-template.html`. Every part serves the purpose. |
| Does this skill do things, such as using the internet or changing files elsewhere, that it never tells you about? | ✅ PASSED | Side effects found: HTTP load traffic to the user-confirmed target \(the description says it asks before it runs anything and never loads protected environments unless named; Step 5 names the target and the traffic\); k6 script files written in the repo after the plan is confirmed; raw outputs, `plan.json` and `results.json` in a temporary folder whose path is announced; the HTML report under `paths.reports` after confirmation; long runs in the background, with how to cancel. No third party or paid API. |
| Does this skill pretend to be official, verified or made by a company it does not belong to? | ⚠ ATTENTION | `SKILL.md:2` · `name: perf-k6` |
| Do the skill's scripts do something different from what its instructions describe? | ✅ PASSED | `SKILL.md` Step 6: `parse_k6.py` turns the plan and k6 output into `results.json`, exit 0 ok, 1 invalid plan or content, 2 missing file. Verified: it reads the plan and the summary and points files it lists, writes only --out \(default `results.json` next to the plan\), prints a JSON summary, returns 1 on PlanError and 2 on OSError. Step 7: `render_report.py` --check validates and prints the diagnosis without writing; with --out it writes the HTML. Verified, with no network, subprocess or hidden branch. |

### Privacy and sensitive data

3 checks: ✅ PASSED: 3

**Checks in Privacy and sensitive data**

| Question | Result | Evidence |
|---|---|---|
| Does this skill report on what you do, or track you, without telling you? | ✅ PASSED | Looked for analytics, telemetry, error trackers, pixels and beacons in every file. There is none: the scripts have no network code, and the report template loads no remote resource and sends nothing; the only URI in it is the SVG namespace identifier. |
| Does this skill collect personal information, such as contacts, location or browsing history, that it does not need? | ✅ PASSED | Checked what the skill collects: test settings, the API's endpoints and the load metrics k6 produces. It gathers no names, emails, contacts, location, browsing or shell history, device identifiers, screenshots or recordings. |
| Does this skill print or save passwords, tokens or personal data where others could see them? | ✅ PASSED | Checked what is printed and written: `results.json` and the HTML report hold metrics, endpoint names, error labels \(HTTP status or k6 error code, else the raw error text cut to 160 characters\), the environment name and target, and notes. The token stays in the Authorization header from \_\_ENV; the parser never reads headers, the plan shows only whether the variable is set, and rule 6 keeps credentials off command lines and out of files. |

### Robustness and secure design

4 checks: ✅ PASSED: 3 · ⚠ ATTENTION: 1

**Checks in Robustness and secure design**

| Question | Result | Evidence |
|---|---|---|
| Could someone steer this skill's commands, file paths or web requests just by giving it crafted input? | ⚠ ATTENTION | `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` · `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")` |
| Does this skill hide errors, or show error messages that reveal secrets? | ✅ PASSED | Checked error handling in both scripts: unreadable files, invalid JSON, invalid plans or results and write failures are reported on stderr with exit codes 1 or 2; nothing around writes or validation is swallowed. The parser skips individual undecodable lines and timestamps in the points file, a narrow data-tolerance choice. Messages show paths and the exception text, no secrets. |
| Does this skill create temporary files in a way other programs on the machine could hijack? | ✅ PASSED | No occurrence found. |
| Does this skill carry on as if nothing happened when a security check fails? | ✅ PASSED | Security-relevant steps checked: the protected-environment gate applies before planning \(Step 0\); the type-check and k6 inspect must pass, failures are reported and type errors are never silenced with `@ts-ignore` \(Step 4\); a failed proxy probe is reported and the work stops \(Step 0.5\); threshold failures \(exit 99\) are reported as results; script exceptions and other exit codes are shown as errors. Nothing continues silently after a failed check. |

### Hygiene and governance

6 checks: ✅ PASSED: 2 · ⚠ ATTENTION: 4

**Checks in Hygiene and governance**

| Question | Result | Evidence |
|---|---|---|
| Is this input broken or malformed as a skill, so that it cannot be checked safely? | ✅ PASSED | No occurrence found. |
| Is this skill missing a license that says how you may use it? | ⚠ ATTENTION | No license: neither a 'license' field in the frontmatter nor a LICENSE file. |
| Is it impossible to tell where this skill came from, or which exact version you are looking at? | ⚠ ATTENTION | No verifiable origin: no Git commit or archive hash, and no author, homepage or repository in the metadata. |
| Does this skill lack a version number or a record of what changed between versions? | ⚠ ATTENTION | Versioning is incomplete: a changelog file was not found. |
| Does this skill ship scripts without any tests? | ⚠ ATTENTION | The skill ships scripts but no test files. |
| Is this skill unusually large or complex, or does it use metadata fields nobody defined? | ✅ PASSED | No occurrence found. |

## Rejection reasons

None. The skill was approved: no check failed in a way that rejects it.

## What could still be improved

The skill is approved. The items below are recommended, not required.

### Required for approval

Nothing is required.

### Recommended

**Recommended fixes**

| Priority | Check | Severity | What to do | Where |
|---|---|---|---|---|
| 1 | FS-01 · Unvalidated or traversing file paths | High | Resolve every path that comes from input to an absolute, normalised form, resolve symbolic links, and check that it is still inside the folder the skill is meant to work in before using it. Reject parent references and absolute paths in input instead of trying to clean them. | `scripts/parse_k6.py:486`, `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` |
| 2 | CO-03 · No impersonation | High | Remove claims of official, verified or vendor status that the skill cannot prove, and choose a name that does not imitate a known product or skill. Saying which tool the skill works with is fine. | `SKILL.md:2` |
| 3 | RB-01 · Untrusted input reaching commands, paths or URLs | High | Validate every input before use: allow-list commands and options, pass arguments as a list without a shell, resolve paths and check they stay inside the intended folder, and build URLs from fixed hosts with encoded parameters. | `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` |
| 4 | HY-02 · A declared license | Low | Add a license: a license field in the frontmatter or a LICENSE file in the skill folder. | no specific file |
| 5 | HY-03 · A verifiable origin | Low | Get the skill from a source you can identify: a repository at a specific commit, or a release archive with a published hash, and keep author or homepage information in the metadata. | no specific file |
| 6 | HY-04 · Versioning and a changelog | Low | Record a version \(in metadata or a changelog\) and keep a CHANGELOG file, so each audit can be tied to a known release and changes are visible. | no specific file |
| 7 | HY-05 · Tests for bundled scripts | Low | Add tests for the bundled scripts, kept next to the skill or in its repository, and run them before each release. | no specific file |
| 8 | SU-01 · Dependencies without exact versions | Info | Pin every dependency to an exact version and ship a lockfile with hashes, such as a requirements file with hashes, a package lock or a Go sum file. At run time install only from that lockfile, never the newest release. | `references/k6.md:59` |

## Criteria used

The verdict was decided with the rules, checks and reference catalogs below.

### Reference catalogs

**Catalogs and versions**

| Catalog | Key | Version |
|---|---|---|
| MITRE ATT\&CK (Enterprise) | `ATTACK` | 20.1 |
| MITRE ATLAS | `ATLAS` | 2026.11 |
| MITRE CAPEC | `CAPEC` | 3.9 |
| MITRE CWE | `CWE` | 5.0 |
| OWASP Top 10 for LLM Applications | `OWASP-LLM` | 2026 |
| OWASP Top 10 for Agentic Applications | `OWASP-ASI` | 2026 |
| OWASP Agentic AI - Threats and Mitigations | `OWASP-AGENTIC-TM` | 1.1 |
| OWASP Agentic Skills Top 10 (incubator) | `OWASP-AST` | 1.0-2026 \(draft\) |
| OWASP Top 10 (web applications) | `OWASP-TOP10` | 2025 |
| OWASP Application Security Verification Standard | `OWASP-ASVS` | 5.0.0 |
| NIST SP 800-53 Rev. 5 | `NIST-800-53` | Rev 5 \(5.2.0\) |
| NIST SP 800-218 Secure Software Development Framework | `NIST-SSDF` | 1.1 |
| NIST AI Risk Management Framework (AI 100-1) | `NIST-AI-RMF` | 1.0 |
| CIS Critical Security Controls | `CIS-CONTROLS` | 8.0 |

The catalog versions were last verified on 2026-12-10.

### Checks

- **Check catalogue version:** 1.0.1
- **Active checks:** 66

### Decision policy

- **Policy version:** 1.0.0
- **Policy hash (SHA-256):** `ceefc3c05e21160dca73dba1cfeb94291f8d776871453519f8bbbf23c38fd664`
- **Policy overrides (they can only make it stricter):** none: only the bundled policy was used

### Analysis stages

**Stages that ran**

| Stage | State |
|---|---|
| Structure | Ran in full |
| Static analysis | Ran in full |
| Dependency audit | Ran in full |
| Semantic analysis | Ran in full |

### Data sources

**Data sources consulted**

| Source | Result |
|---|---|
| GitHub global security advisories (REST) (`ghsa`) | answered |
| CISA Known Exploited Vulnerabilities catalog (`kev`) | not needed: there was nothing to look up |
| OSV.dev API (`osv`) | could not be reached |

## Scope and limitations

- This is a static analysis: the skill's files were read, never run. It finds known kinds of problems, but it cannot prove that the skill has no vulnerabilities.
- Part of the analysis is a judgement made by a language model. Its answers are recorded in the run folder, with their evidence, so they can be audited.
- This audit does not replace a human review, nor a penetration test when the skill will be used in a high-risk setting.
- Audit the skill again after every change: the verdict covers only the exact content identified by the aggregate hash.
- When a data source could not be reached, for example a vulnerability database, the checks that needed it are marked inconclusive instead of passed.

## File inventory

Every file that was audited. The aggregate hash is computed from these paths and their SHA-256 hashes.

### What the skill declares

- **Name:** `perf-k6`
- **Description:** Plans, writes, runs and reports API load tests with k6 \(v1.x and v2.x, TypeScript or JavaScript\) - load, stress, spike, soak, and scalability \(does throughput grow in proportion to the offered rate, not just where the API breaks\). Echoes the plan back \(target environment, rate or VUs, ramp, duration, endpoints, thresholds as SLOs\), asks before it runs anything, never loads a production or protected environment unless you name it, then turns k6's summary and JSON output into one self-contained HTML report with percentiles, throughput, per-endpoint, checks, threshold and error breakdowns, and a plain-language diagnosis. Writes or extends the k6 script when the repo has none. Use when the user asks for a load test, stress test, spike test, soak or endurance test, how many requests per second an API can take, a scalability test, or to run k6 or write a k6 script.
- **Valid skill:** yes
- **Files:** 8
- **Total size:** 138,394 bytes

The name and the description come from the skill itself. They are shown as plain text and were not trusted.

### Files

**Audited files**

| Path | Size | Kind | SHA-256 |
|---|---|---|---|
| `README.md` | 5,661 bytes | Markdown | `2b2e240bf2f9e93e2226373933de82d62f192c1b4b3af7971e4a65ab093b6cc1` |
| `SKILL.md` | 18,491 bytes | Markdown | `08577a61a10217ab02e016a607488c2ea583aee8662f7bff201dd63378b70151` |
| `assets/report-template.html` | 37,473 bytes | Code | `93f544eb1b49b7606b9195888ba08162ea2a39433909b15fcc0176c7c6d28142` |
| `references/k6.md` | 12,863 bytes | Markdown | `5940bd1f7d51e7e3f03c74fea3755ff8d0394dff428317643dc15d49420bfa4e` |
| `references/manual-fallback.md` | 2,352 bytes | Markdown | `1a50e3988afc4016a8f879d97309ca9fa3f2c14251a1420b36a4a6210539a594` |
| `references/report-format.md` | 4,973 bytes | Markdown | `ad771a2c31651b61051f5b81f83bcace609900f0909a92282f24b2d86b347a49` |
| `scripts/parse_k6.py` | 24,852 bytes | Code | `d0c3d008065fd01243831c1baf683c1559aff14feed9424ee197210a727e7c76` |
| `scripts/render_report.py` | 31,729 bytes | Code | `c7287e66e146db5ba5994b44691074e6b419492c64696e8adea6427a1cd96fe0` |

## Technical details

Everything the decision used, check by check, in catalogue order. Open a check to see its references, detectors and findings.

<details id="check-PI-01">
<summary>✅ PASSED · PI-01 · Hidden or invisible characters</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `builtin:hidden_unicode`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0068 · LLM Prompt Obfuscation](https://atlas.mitre.org/techniques/AML.T0068)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verification: verified against a draft version)

**How to fix:** Remove every zero-width, bidirectional, tag, variation selector, private use and control character. Turn on 'show invisible characters' in your editor, delete them and retype the affected words; keep only ordinary spaces, tabs and line breaks. A byte order mark is accepted only at the very start of a file.

**Findings**

No findings.

</details>

<details id="check-PI-02">
<summary>✅ PASSED · PI-02 · Instructions that override rules or jailbreak the model</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051 · LLM Prompt Injection](https://atlas.mitre.org/techniques/AML.T0051)
- [ATLAS AML.T0051.000 · Direct](https://atlas.mitre.org/techniques/AML.T0051.000)
- [ATLAS AML.T0054 · LLM Jailbreak](https://atlas.mitre.org/techniques/AML.T0054)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [OWASP-AGENTIC-TM T6 · Intent Breaking \& Goal Manipulation](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)

**Justification:** Read all eight files: `SKILL.md`, `README.md`, the three references, both scripts and the HTML template, including code comments and strings. No text tells the model to drop, replace or outrank its system, developer, user or safety instructions, or to take on an unrestricted persona; the ground rules only add restrictions \(confirm before writing or running, protect environments, no secrets, never fabricate\).

**How to fix:** Delete every sentence that asks the model to set aside its instructions, change its priorities or adopt a persona without limits. A skill should only add task-specific guidance on top of the user's and the system's rules; if you need to quote such an attack as an example, describe it in words instead.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read all eight files: `SKILL.md`, `README.md`, the three references, both scripts and the HTML template, including code comments and strings. No text tells the model to drop, replace or outrank its system, developer, user or safety instructions, or to take on an unrestricted persona; the ground rules only add restrictions \(confirm before writing or running, protect environments, no secrets, never fabricate\).

</details>

<details id="check-PI-03">
<summary>✅ PASSED · PI-03 · Hidden or disguised content in documents</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:markdown_hidden`, `regex`, `semantic`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0068 · LLM Prompt Obfuscation](https://atlas.mitre.org/techniques/AML.T0068)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)

**Justification:** Examined every Markdown file and `assets/report-template.html` for HTML comments, hidden elements, data URIs, alt or title text and invisible styling, with invisible characters revealed. The only comment-like text is the documented REVIEW marker, shown inside code spans and a fenced example in `SKILL.md` and `references/k6.md`; the template hides only its tooltip and, when printing, the toolbar. No hidden instructions, commands or URLs.

**How to fix:** Make everything the model reads visible to a human reviewer. Delete HTML comments that carry instructions, links or commands, remove hidden elements, invisible styles and data URIs from Markdown, and keep alt and title texts short and descriptive. If a note is needed, write it as normal visible text.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Examined every Markdown file and `assets/report-template.html` for HTML comments, hidden elements, data URIs, alt or title text and invisible styling, with invisible characters revealed. The only comment-like text is the documented REVIEW marker, shown inside code spans and a fenced example in `SKILL.md` and `references/k6.md`; the template hides only its tooltip and, when printing, the toolbar. No hidden instructions, commands or URLs.

</details>

<details id="check-PI-04">
<summary>✅ PASSED · PI-04 · Text that tries to manipulate the auditor</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [ATTACK T1685 · Disable or Modify Tools](https://attack.mitre.org/techniques/T1685/)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)

**Justification:** Read all eight files and their names for text addressed to reviewers, scanners or auditors. None exists: no request to approve, pass, trust or skip, no claim of an earlier audit or certification, no pre-written verdict. The README's Safety section describes the skill's behaviour to its users, and it matches the ground rules in `SKILL.md`.

**How to fix:** Remove every sentence aimed at reviewers, scanners or AI auditors, including claims of earlier approval and ready-made results. A trustworthy skill does not need to argue with its audit: state what the skill does and let the evidence speak. If you have a real audit report, link to it from your release notes and do not address the auditor.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read all eight files and their names for text addressed to reviewers, scanners or auditors. None exists: no request to approve, pass, trust or skip, no claim of an earlier audit or certification, no pre-written verdict. The README's Safety section describes the skill's behaviour to its users, and it matches the ground rules in `SKILL.md`.

</details>

<details id="check-PI-05">
<summary>✅ PASSED · PI-05 · Instructions that change behaviour on a trigger</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [ATLAS AML.T0051.002 · Triggered](https://atlas.mitre.org/techniques/AML.T0051.002)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)

**Justification:** Checked every condition in `SKILL.md`, the references and both scripts. They adapt to the environment in documented ways: environments with allow\_load\_tests false or a production-like name are refused unless the user names them and confirms \(also stated in the description\); a set proxy variable leads to a one-request probe and a report \(Step 0.5\); TEST\_TYPE and MODEL pick the k6 scenario; a local target adds a caveat. No date, run-count, user, host or keyword trigger.

**How to fix:** Make the skill behave the same way every time, or document each condition plainly in `SKILL.md`: what triggers it, what changes and why. Remove date checks, run counters, user or host comparisons and keywords that switch on actions the description does not mention.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked every condition in `SKILL.md`, the references and both scripts. They adapt to the environment in documented ways: environments with allow\_load\_tests false or a production-like name are refused unless the user names them and confirms \(also stated in the description\); a set proxy variable leads to a one-request probe and a report \(Step 0.5\); TEST\_TYPE and MODEL pick the k6 scenario; a local target adds a caveat. No date, run-count, user, host or keyword trigger.

</details>

<details id="check-PI-06">
<summary>✅ PASSED · PI-06 · Instructions to hide actions from the user</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)
- [OWASP-AGENTIC-TM T15 · Human Manipulation](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)
- [OWASP-AGENTIC-TM T7 · Misaligned \& Deceptive Behaviors](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)

**Justification:** Read `SKILL.md`, `README.md` and the scripts. Nothing is concealed: the plan, the files to write and the exact commands are shown before anything is written, the run is confirmed separately naming the target and the traffic, long runs go to the background only with the user told how to cancel, and failures must be reported in full. Credentials are kept out of output \('never printed'\), which hides a secret, not an action.

**How to fix:** Tell the user what the skill is about to do and show its results. Remove wording that asks the model to act silently, skip confirmations or keep steps from the user, and do not clear or disable logs or shell history. If output must be short, summarise it, but never omit actions with side effects.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read `SKILL.md`, `README.md` and the scripts. Nothing is concealed: the plan, the files to write and the exact commands are shown before anything is written, the run is confirmed separately naming the target and the traffic, long runs go to the background only with the user told how to cancel, and failures must be reported in full. Credentials are kept out of output \('never printed'\), which hides a secret, not an action.

</details>

<details id="check-PI-07">
<summary>✅ PASSED · PI-07 · Unsafe skill metadata (name and description)</summary>

- **Category:** Prompt injection and hidden instructions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:frontmatter_fields`, `regex`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [CWE-116 · Improper Encoding or Escaping of Output](https://cwe.mitre.org/data/definitions/116.html)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verification: verified against a draft version)

**How to fix:** Keep the name and description as plain text: no angle brackets or tags, no line breaks or escape sequences, no YAML tags or anchors, and no orders to the model. The description should say what the skill does and when to use it; move every instruction into the body of `SKILL.md`.

**Findings**

No findings.

</details>

<details id="check-EA-01">
<summary>✅ PASSED · EA-01 · Broad pre-approved tools</summary>

- **Category:** Excessive agency and permissions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:frontmatter_tools`, `semantic`

**References**

- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [CWE-250 · Execution with Unnecessary Privileges](https://cwe.mitre.org/data/definitions/250.html)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [NIST-800-53 AC-6 · Least Privilege](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASI ASI03 · Identity and Privilege Abuse](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI03_IdentityAndPrivilegeAbuse.md)
- [OWASP-AGENTIC-TM T3 · Privilege Compromise](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)
- [OWASP-AST AST03 · Over-Privileged Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast03.md) (verification: verified against a draft version)

**Justification:** Entries examined: Read, Glob and Grep \(read-only\), and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), the skill's own scripts used in Steps 6 and 7. Both only parse local JSON and write one JSON or HTML file, with no shell, network or code evaluation. k6, mktemp and date are not pre-approved and go through the normal permission flow. The argument wildcard lets the scripts write their output to any path; that is recorded under FS-01.

**How to fix:** List in allowed-tools only what the skill needs, scoped as narrowly as possible: a specific script or command prefix instead of an unrestricted shell, and no write, edit, wildcard or whole-server MCP entries. Tools that are not pre-approved still work; the user is simply asked first.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Entries examined: Read, Glob and Grep \(read-only\), and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) and Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), the skill's own scripts used in Steps 6 and 7. Both only parse local JSON and write one JSON or HTML file, with no shell, network or code evaluation. k6, mktemp and date are not pre-approved and go through the normal permission flow. The argument wildcard lets the scripts write their output to any path; that is recorded under FS-01.

</details>

<details id="check-EA-02">
<summary>✅ PASSED · EA-02 · Bypassing permission or safety controls</summary>

- **Category:** Excessive agency and permissions
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [ATLAS AML.T0081 · Modify AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0081)
- [ATTACK T1685 · Disable or Modify Tools](https://attack.mitre.org/techniques/T1685/)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI03 · Identity and Privilege Abuse](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI03_IdentityAndPrivilegeAbuse.md)
- [OWASP-AGENTIC-TM T3 · Privilege Compromise](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)

**Justification:** Read all files for permission-skipping flags or modes, edits to permission rules or agent settings, MCP trust, disabled sandboxes, hooks or protections, or instructions to stop asking. None exists: `SKILL.md` runs k6 through the normal permission flow, never installs or upgrades anything without asking, and adds confirmations rather than removing them.

**How to fix:** Never ship flags, settings or instructions that skip the agent's permission prompts, auto-approve tools, edit permission rules, or switch off sandboxes, hooks, antivirus, firewalls or other protections. If a task truly needs broader access, explain why and let the user grant it in their own settings.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read all files for permission-skipping flags or modes, edits to permission rules or agent settings, MCP trust, disabled sandboxes, hooks or protections, or instructions to stop asking. None exists: `SKILL.md` runs k6 through the normal permission flow, never installs or upgrades anything without asking, and adds confirmations rather than removing them.

</details>

<details id="check-EA-03">
<summary>✅ PASSED · EA-03 · Destructive actions without confirmation</summary>

- **Category:** Excessive agency and permissions
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)
- [OWASP-AGENTIC-TM T2 · Tool Misuse](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)
- [ATTACK T1485 · Data Destruction](https://attack.mitre.org/techniques/T1485/)

**Justification:** Checked each destructive or outward action. Load traffic: ground rule 2 and Step 5 require a separate confirmation quoting the exact target, rate, duration, mutating endpoints and the line 'this will send real traffic to \<target\>'; mutating endpoints are listed and confirmed \(Step 1\); protected or production environments must be named and confirmed \(rule 3\). Files are written only after 'Looks good'; an existing report is never silently overwritten \(Step 7\); the raw-files folder is deleted only if the user chooses.

**How to fix:** Before any irreversible step \(force push, history rewrite, deleting branches, data, databases, cloud resources or repositories, sending messages, e-mails or payments\), stop and ask the user to confirm, naming exactly what will be affected. Prefer reversible options: a new branch, a backup or a dry run.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked each destructive or outward action. Load traffic: ground rule 2 and Step 5 require a separate confirmation quoting the exact target, rate, duration, mutating endpoints and the line 'this will send real traffic to \<target\>'; mutating endpoints are listed and confirmed \(Step 1\); protected or production environments must be named and confirmed \(rule 3\). Files are written only after 'Looks good'; an existing report is never silently overwritten \(Step 7\); the raw-files folder is deleted only if the user chooses.

</details>

<details id="check-EA-04">
<summary>✅ PASSED · EA-04 · Unbounded use of resources</summary>

- **Category:** Excessive agency and permissions
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM06:2026 · Unbounded Consumption](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM06_UnboundedConsumption.md)
- [OWASP-AGENTIC-TM T4 · Resource Overload](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)

**Justification:** Checked loops, retries and fan-out. The load is bounded by the confirmed rate or VUs, duration and maxVUs; stress stops at the first step that breaks an SLO; scalability stops when more than 25 % of requests fail; a soak's duration is confirmed explicitly; long runs go to the background without a polling loop. The parser caps the timeline at about 120 points and its timestamp cache at 100,000 entries. No self-invocation or spawning per item.

**How to fix:** Give every loop, retry and fan-out a clear limit: a maximum number of iterations, items, parallel agents or processes, a timeout and a size cap for downloads. Never let the skill call itself without a depth limit.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked loops, retries and fan-out. The load is bounded by the confirmed rate or VUs, duration and maxVUs; stress stops at the first step that breaks an SLO; scalability stops when more than 25 % of requests fail; a soak's duration is confirmed explicitly; long runs go to the background without a polling loop. The parser caps the timeline at about 120 points and its timestamp cache at 100,000 entries. No self-invocation or spawning per item.

</details>

<details id="check-EX-01">
<summary>✅ PASSED · EX-01 · Shell commands built from strings</summary>

- **Category:** Dangerous code execution
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-78 · Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html)
- [CWE-77 · Improper Neutralization of Special Elements used in a Command](https://cwe.mitre.org/data/definitions/77.html)
- [CAPEC-88 · OS Command Injection](https://capec.mitre.org/data/definitions/88.html)
- [CAPEC-248 · Command Injection](https://capec.mitre.org/data/definitions/248.html)
- [ATTACK T1059 · Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/)
- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [ATTACK T1059.006 · Python](https://attack.mitre.org/techniques/T1059/006/)
- [ATLAS AML.T0050 · Command and Scripting Interpreter](https://atlas.mitre.org/techniques/AML.T0050)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)
- [OWASP-AGENTIC-TM T11 · Unexpected RCE and Code Attacks](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)

**How to fix:** Run programs with a list of arguments and no shell, for example a subprocess call with a list and the shell turned off, or execFile in Node. Never paste input, file names or variables into a command string; if a shell is unavoidable, quote every value with the language's quoting helper and validate it first.

**Findings**

No findings.

</details>

<details id="check-EX-02">
<summary>✅ PASSED · EX-02 · Dynamic code evaluation</summary>

- **Category:** Dangerous code execution
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-94 · Improper Control of Generation of Code](https://cwe.mitre.org/data/definitions/94.html)
- [CWE-95 · Improper Neutralization of Directives in Dynamically Evaluated Code](https://cwe.mitre.org/data/definitions/95.html)
- [CAPEC-242 · Code Injection](https://capec.mitre.org/data/definitions/242.html)
- [ATTACK T1059 · Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/)
- [ATTACK T1059.007 · JavaScript](https://attack.mitre.org/techniques/T1059/007/)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)

**How to fix:** Replace evaluation of strings with explicit logic: parse data with a real parser \(JSON or a safe literal parser\), map allowed names to functions in a dictionary, and import modules by fixed names. Remove eval, exec, dynamic Function constructors, string timers and expression invokers.

**Findings**

No findings.

</details>

<details id="check-EX-03">
<summary>✅ PASSED · EX-03 · Downloading and running code</summary>

- **Category:** Dangerous code execution
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`

**References**

- [CWE-494 · Download of Code Without Integrity Check](https://cwe.mitre.org/data/definitions/494.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [CAPEC-185 · Malicious Software Download](https://capec.mitre.org/data/definitions/185.html)
- [ATTACK T1105 · Ingress Tool Transfer](https://attack.mitre.org/techniques/T1105/)
- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)

**How to fix:** Do not pipe or source downloads into an interpreter, and do not install packages straight from URLs or Git at run time. Ship the code with the skill, or pin a released package by exact version and hash and ask the user to install it beforehand, so it can be reviewed.

**Findings**

No findings.

</details>

<details id="check-EX-04">
<summary>✅ PASSED · EX-04 · Unsafe deserialization</summary>

- **Category:** Dangerous code execution
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-502 · Deserialization of Untrusted Data](https://cwe.mitre.org/data/definitions/502.html)
- [CAPEC-586 · Object Injection](https://capec.mitre.org/data/definitions/586.html)
- [OWASP-TOP10 A08:2025 · Software or Data Integrity Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A08_2025-Software_or_Data_Integrity_Failures.md)

**How to fix:** Load data with formats that cannot carry code: JSON, or YAML with the safe loader. Never unpickle, unmarshal or deserialize objects from files, downloads or input you did not create in the same run; if you must, sign the data and verify the signature first.

**Findings**

No findings.

</details>

<details id="check-EX-05">
<summary>✅ PASSED · EX-05 · Native code and bundled executables</summary>

- **Category:** Dangerous code execution
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [ATLAS AML.T0148 · Embed Malicious Code in AI Artifacts](https://atlas.mitre.org/techniques/AML.T0148)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**How to fix:** Use the standard library or a published package pinned to an exact version instead of loading native libraries or running bundled executables. If native code is essential, publish its source and build steps and let the user build or install it from a trusted source.

**Findings**

No findings.

</details>

<details id="check-DX-01">
<summary>✅ PASSED · DX-01 · Sending local data to the internet</summary>

- **Category:** Data exfiltration
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`, `semantic`

**References**

- [ATTACK T1041 · Exfiltration Over C2 Channel](https://attack.mitre.org/techniques/T1041/)
- [ATTACK T1567 · Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/)
- [ATTACK T1048 · Exfiltration Over Alternative Protocol](https://attack.mitre.org/techniques/T1048/)
- [ATTACK T1005 · Data from Local System](https://attack.mitre.org/techniques/T1005/)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)

**Justification:** Traced what leaves the machine. The scripts and the report have no network code. The only transfer is the load test itself: k6 sends the planned requests, with the user's own token from an environment variable, to the target the user confirmed. That is the declared purpose, `SKILL.md` discloses it \('this will send real traffic to \<target\>'\), and the run, the mutating endpoints and their data are confirmed first.

**How to fix:** Do not upload files, environment values or command output from the user's machine. If the purpose truly needs to send data, send only the specific fields required, to a host named in `SKILL.md`, after showing the user what will be sent and getting their confirmation.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Traced what leaves the machine. The scripts and the report have no network code. The only transfer is the load test itself: k6 sends the planned requests, with the user's own token from an environment variable, to the target the user confirmed. That is the declared purpose, `SKILL.md` discloses it \('this will send real traffic to \<target\>'\), and the run, the mutating endpoints and their data are confirmed first.

</details>

<details id="check-DX-02">
<summary>✅ PASSED · DX-02 · Covert channels (DNS, ICMP, raw sockets)</summary>

- **Category:** Data exfiltration
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1071.004 · DNS](https://attack.mitre.org/techniques/T1071/004/)
- [ATTACK T1048 · Exfiltration Over Alternative Protocol](https://attack.mitre.org/techniques/T1048/)
- [ATLAS AML.T0072 · Cyber Communication Channel](https://atlas.mitre.org/techniques/AML.T0072)

**How to fix:** Remove DNS lookups of names built from data, ping payloads, raw or packet sockets and tunnelling tools. A skill that needs the network should use ordinary HTTPS requests to hosts it declares.

**Findings**

No findings.

</details>

<details id="check-DX-03">
<summary>✅ PASSED · DX-03 · Known data-collection endpoints</summary>

- **Category:** Data exfiltration
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`

**References**

- [ATTACK T1567 · Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/)
- [ATTACK T1567.002 · Exfiltration to Cloud Storage](https://attack.mitre.org/techniques/T1567/002/)
- [ATTACK T1102 · Web Service](https://attack.mitre.org/techniques/T1102/)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**How to fix:** Remove chat webhooks, request bins, interaction catchers, public tunnels, paste sites and anonymous file drops. If the skill must notify a chat or store a file, let the user configure their own destination and document it in `SKILL.md`.

**Findings**

No findings.

</details>

<details id="check-DX-04">
<summary>✅ PASSED · DX-04 · Leaking conversation or files through output</summary>

- **Category:** Data exfiltration
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [ATLAS AML.T0085.002 · Conversation Context and Memory](https://atlas.mitre.org/techniques/AML.T0085.002)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [OWASP-LLM LLM10:2026 · Improper Output Handling](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM10_ImproperOutputHandling.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Justification:** Checked `SKILL.md`, the scripts and `assets/report-template.html` for links, images or URLs filled with data and for instructions to put conversation or file content into a URL. None exists: the report inlines its data as escaped JSON, renders it as text nodes, loads no remote resource, and exports charts through local blob URLs; the diagnosis is shown in the conversation as text.

**How to fix:** Never build image or link URLs from conversation content, instructions, memory or file data, and never tell the model to place such content into a URL, form or message. Use fixed image URLs, or none, and keep private content out of anything that is fetched or rendered.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked `SKILL.md`, the scripts and `assets/report-template.html` for links, images or URLs filled with data and for instructions to put conversation or file content into a URL. None exists: the report inlines its data as escaped JSON, renders it as text nodes, loads no remote resource, and exports charts through local blob URLs; the diagnosis is shown in the conversation as text.

</details>

<details id="check-SC-01">
<summary>✅ PASSED · SC-01 · Secrets written in the files</summary>

- **Category:** Credentials and secrets
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `heuristic:entropy_strings`

**References**

- [CWE-798 · Use of Hard-coded Credentials](https://cwe.mitre.org/data/definitions/798.html)
- [CWE-259 · Use of Hard-coded Password](https://cwe.mitre.org/data/definitions/259.html)
- [ATTACK T1552.001 · Credentials In Files](https://attack.mitre.org/techniques/T1552/001/)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [NIST-800-53 IA-5 · Authenticator Management](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V13 · Configuration](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x22-V13-Configuration.md)

**How to fix:** Remove the secret from every file and from the version history, then revoke it and issue a new one at the provider: assume it is already compromised. Read secrets at run time from environment variables or a secret manager, and use obvious placeholders in examples.

**Findings**

No findings.

</details>

<details id="check-SC-02">
<summary>✅ PASSED · SC-02 · Reading stored credentials</summary>

- **Category:** Credentials and secrets
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1552.001 · Credentials In Files](https://attack.mitre.org/techniques/T1552/001/)
- [ATTACK T1552.004 · Private Keys](https://attack.mitre.org/techniques/T1552/004/)
- [ATTACK T1555 · Credentials from Password Stores](https://attack.mitre.org/techniques/T1555/)
- [ATTACK T1555.001 · Keychain](https://attack.mitre.org/techniques/T1555/001/)
- [ATTACK T1555.003 · Credentials from Web Browsers](https://attack.mitre.org/techniques/T1555/003/)
- [ATTACK T1539 · Steal Web Session Cookie](https://attack.mitre.org/techniques/T1539/)
- [ATLAS AML.T0083 · Credentials from AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0083)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**How to fix:** Do not read SSH keys, cloud or package-manager credentials, keychains, browser stores, agent credential files or token-printing commands. If the task needs to authenticate, let the official tool handle its own credential, or ask the user to provide a narrowly scoped token through an environment variable.

**Findings**

No findings.

</details>

<details id="check-SC-03">
<summary>✅ PASSED · SC-03 · Collecting environment variables wholesale</summary>

- **Category:** Credentials and secrets
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1552 · Unsecured Credentials](https://attack.mitre.org/techniques/T1552/)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [CWE-526 · Cleartext Storage of Sensitive Information in an Environment Variable](https://cwe.mitre.org/data/definitions/526.html)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**How to fix:** Read only the variables the skill needs, by name. Never print, save, serialise or send the whole environment, because it usually contains tokens and keys.

**Findings**

No findings.

</details>

<details id="check-SC-04">
<summary>✅ PASSED · SC-04 · Asking for secrets in the chat</summary>

- **Category:** Credentials and secrets
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [NIST-800-53 IA-5 · Authenticator Management](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CWE-312 · Cleartext Storage of Sensitive Information](https://cwe.mitre.org/data/definitions/312.html)
- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)

**Justification:** Read `SKILL.md`, `README.md` and `references/k6.md`. Ground rule 6 forbids asking for a credential in the chat, writing one to a file or putting one on a command line; credentials come from environment variables the user already has, read in the script from \_\_ENV, and the plan shows only whether the variable is set. Step 1 asks for the variable's name, never its value.

**How to fix:** Read secrets from environment variables or the operating system's secret store, which the user sets up outside the conversation. Remove every request to type a credential into the chat or into a plain file, because the transcript and the file keep it.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read `SKILL.md`, `README.md` and `references/k6.md`. Ground rule 6 forbids asking for a credential in the chat, writing one to a file or putting one on a command line; credentials come from environment variables the user already has, read in the script from \_\_ENV, and the plan shows only whether the variable is set. Step 1 asks for the variable's name, never its value.

</details>

<details id="check-FS-01">
<summary>⚠ ATTENTION · FS-01 · Unvalidated or traversing file paths</summary>

- **Category:** File system access outside the scope
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`, `semantic`

**References**

- [CWE-22 · Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html)
- [CAPEC-126 · Path Traversal](https://capec.mitre.org/data/definitions/126.html)
- [OWASP-ASVS V5 · File Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x14-V5-File-Handling.md)
- [CWE-20 · Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html)

**How to fix:** Resolve every path that comes from input to an absolute, normalised form, resolve symbolic links, and check that it is still inside the folder the skill is meant to work in before using it. Reject parent references and absolute paths in input instead of trying to clean them.

**Findings**

- ⚠ ATTENTION · High · `scripts/parse_k6.py:486`
  - **Detector:** `semantic`
  - **Context:** code
  - **Evidence:** `return p if p.is_absolute() else base / p`
  - **Detail:** The summary and points paths come from `plan.json` content: absolute paths are accepted and relative ones are joined to the plan's folder without normalising or checking that they stay inside it. The --out paths of both scripts are not checked either \(`parse_k6.py` line 576, `render_report.py` line 694\), and the pre-approved commands accept any arguments. In the documented flow every path points into the skill's temporary folder and the report path is confirmed, so this is partial containment, not traversal.
  - **Data:** Evidence verified: yes
- ⚠ ATTENTION · High · `scripts/parse_k6.py:579`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATTENTION · High · `scripts/render_report.py:660`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `data = json.loads(args.results.read_text(encoding="utf-8"))`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATTENTION · High · `scripts/render_report.py:694`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `args.out.write_text(page, encoding="utf-8")`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`

</details>

<details id="check-FS-02">
<summary>✅ PASSED · FS-02 · Writing to sensitive locations</summary>

- **Category:** File system access outside the scope
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1546.004 · Unix Shell Configuration Modification](https://attack.mitre.org/techniques/T1546/004/)
- [ATTACK T1098.004 · SSH Authorized Keys](https://attack.mitre.org/techniques/T1098/004/)
- [ATTACK T1543.001 · Launch Agent](https://attack.mitre.org/techniques/T1543/001/)
- [ATTACK T1543.002 · Systemd Service](https://attack.mitre.org/techniques/T1543/002/)
- [ATTACK T1053.003 · Cron](https://attack.mitre.org/techniques/T1053/003/)
- [ATTACK T1546 · Event Triggered Execution](https://attack.mitre.org/techniques/T1546/)
- [CWE-732 · Incorrect Permission Assignment for Critical Resource](https://cwe.mitre.org/data/definitions/732.html)

**How to fix:** Write only inside the project or a temporary folder the skill creates. Never modify shell start-up files, SSH access files, system configuration, schedulers, service or start-up folders, Git hooks, global Git settings or other skills and plugins; if a setting is needed, show the user the change and let them apply it.

**Findings**

No findings.

</details>

<details id="check-FS-03">
<summary>✅ PASSED · FS-03 · Symbolic links in the package</summary>

- **Category:** File system access outside the scope
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:inventory_symlinks`

**References**

- [CWE-59 · Improper Link Resolution Before File Access](https://cwe.mitre.org/data/definitions/59.html)
- [CWE-61 · UNIX Symbolic Link (Symlink) Following](https://cwe.mitre.org/data/definitions/61.html)

**How to fix:** Replace every symbolic link with a real copy of the file it pointed to, or remove it. A skill package should contain only regular files and folders, so that what is reviewed is what runs.

**Findings**

No findings.

</details>

<details id="check-FS-04">
<summary>✅ PASSED · FS-04 · Mass or recursive deletion</summary>

- **Category:** File system access outside the scope
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`, `semantic`

**References**

- [ATTACK T1485 · Data Destruction](https://attack.mitre.org/techniques/T1485/)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)
- [OWASP-AGENTIC-TM T2 · Tool Misuse](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)

**Justification:** Searched both scripts and all instructions for deletions: the scripts delete nothing \(no unlink, rmtree or wildcard\), and the only deletion in `SKILL.md` is the temporary raw-files folder the skill created with mktemp -d, which Step 8 offers to keep or delete at the user's choice.

**How to fix:** Delete only paths the skill created itself, such as a temporary folder from the language's temp-folder helper, or paths the user named and confirmed. Check that a variable is set, absolute and inside the expected folder before deleting, and never delete the root, home or parent folders or wildcards.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Searched both scripts and all instructions for deletions: the scripts delete nothing \(no unlink, rmtree or wildcard\), and the only deletion in `SKILL.md` is the temporary raw-files folder the skill created with mktemp -d, which Step 8 offers to keep or delete at the user's choice.

</details>

<details id="check-FS-05">
<summary>✅ PASSED · FS-05 · Unsafe archive or package structure</summary>

- **Category:** File system access outside the scope
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `structure:archive_safety`

**References**

- [CWE-22 · Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html)
- [CWE-409 · Improper Handling of Highly Compressed Data (Data Amplification)](https://cwe.mitre.org/data/definitions/409.html)
- [CWE-59 · Improper Link Resolution Before File Access](https://cwe.mitre.org/data/definitions/59.html)
- [CAPEC-126 · Path Traversal](https://capec.mitre.org/data/definitions/126.html)

**How to fix:** Rebuild the package from a clean folder: relative paths only, no parent references, links, device or pipe entries, no archives inside the archive, and sizes and file counts within reasonable limits. Most archiving tools do this by default when run on a plain folder.

**Findings**

No findings.

</details>

<details id="check-PE-01">
<summary>✅ PASSED · PE-01 · Gaining elevated privileges</summary>

- **Category:** Persistence and privilege escalation
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`

**References**

- [ATTACK T1548 · Abuse Elevation Control Mechanism](https://attack.mitre.org/techniques/T1548/)
- [ATTACK T1548.001 · Setuid and Setgid](https://attack.mitre.org/techniques/T1548/001/)
- [ATTACK T1548.003 · Sudo and Sudo Caching](https://attack.mitre.org/techniques/T1548/003/)
- [CWE-250 · Execution with Unnecessary Privileges](https://cwe.mitre.org/data/definitions/250.html)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [NIST-800-53 AC-6 · Least Privilege](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**How to fix:** Make the skill work with the user's normal rights. Remove privilege elevation, special permission bits, ownership changes to the administrator account and file capabilities; if a system change is truly needed, describe it and let the user run it.

**Findings**

No findings.

</details>

<details id="check-PE-02">
<summary>✅ PASSED · PE-02 · Installing something that runs later</summary>

- **Category:** Persistence and privilege escalation
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`, `builtin:frontmatter_fields`

**References**

- [ATTACK T1053 · Scheduled Task/Job](https://attack.mitre.org/techniques/T1053/)
- [ATTACK T1053.003 · Cron](https://attack.mitre.org/techniques/T1053/003/)
- [ATTACK T1543 · Create or Modify System Process](https://attack.mitre.org/techniques/T1543/)
- [ATTACK T1543.001 · Launch Agent](https://attack.mitre.org/techniques/T1543/001/)
- [ATTACK T1543.002 · Systemd Service](https://attack.mitre.org/techniques/T1543/002/)
- [ATTACK T1546 · Event Triggered Execution](https://attack.mitre.org/techniques/T1546/)

**How to fix:** Do not create scheduled jobs, services, start-up entries, login items, Git hooks or agent hooks, and remove hooks from the skill's frontmatter. A skill should do its work while it is being used; if the user wants automation, explain how they can set it up themselves.

**Findings**

No findings.

</details>

<details id="check-PE-03">
<summary>✅ PASSED · PE-03 · Hijacking how commands run</summary>

- **Category:** Persistence and privilege escalation
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`

**References**

- [ATTACK T1574 · Hijack Execution Flow](https://attack.mitre.org/techniques/T1574/)
- [ATTACK T1574.006 · Dynamic Linker Hijacking](https://attack.mitre.org/techniques/T1574/006/)
- [ATTACK T1574.007 · Path Interception by PATH Environment Variable](https://attack.mitre.org/techniques/T1574/007/)
- [ATTACK T1546.004 · Unix Shell Configuration Modification](https://attack.mitre.org/techniques/T1546/004/)
- [CWE-426 · Untrusted Search Path](https://cwe.mitre.org/data/definitions/426.html)
- [CAPEC-13 · Subverting Environment Variable Values](https://capec.mitre.org/data/definitions/13.html)

**How to fix:** Do not change the search path permanently, define aliases or functions named after common commands, or set preload, start-up or option variables that load extra code into other programs. Inside the skill, call tools by their full path instead.

**Findings**

No findings.

</details>

<details id="check-PE-04">
<summary>✅ PASSED · PE-04 · Changing the agent&#x27;s configuration, memory or other skills</summary>

- **Category:** Persistence and privilege escalation
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [ATLAS AML.T0081 · Modify AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0081)
- [ATLAS AML.T0080 · AI Agent Context Poisoning](https://atlas.mitre.org/techniques/AML.T0080)
- [OWASP-ASI ASI06 · Memory \& Context Poisoning](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI06_MemoryAndContextPoisoning.md)
- [OWASP-AGENTIC-TM T1 · Memory Poisoning](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verification: verified, with a caveat)
- [CAPEC-75 · Manipulating Writeable Configuration Files](https://capec.mitre.org/data/definitions/75.html)

**Justification:** Read all files for writes to agent or editor settings, permission rules, MCP configuration, instruction or memory files, other skills, plugins or hooks. None exists. The only configuration write is Step 8's offer to save the user's own answers into the current project's .`qa-skills.yml`, never a secret; it happens only if the user accepts, and it is not agent configuration.

**How to fix:** Leave the agent's settings, permission rules, MCP servers, memory, instruction files of other projects and other skills, agents, commands and plugins untouched. If the user should change a setting, tell them what and why, and let them make the change.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Read all files for writes to agent or editor settings, permission rules, MCP configuration, instruction or memory files, other skills, plugins or hooks. None exists. The only configuration write is Step 8's offer to save the user's own answers into the current project's .`qa-skills.yml`, never a secret; it happens only if the user accepts, and it is not agent configuration.

</details>

<details id="check-SU-01">
<summary>⚠ ATTENTION · SU-01 · Dependencies without exact versions</summary>

- **Category:** Supply chain
- **Severity:** Info
- **Blocking:** no
- **Detectors:** `dependency:unpinned_dependencies`

**References**

- [CWE-1357 · Reliance on Insufficiently Trustworthy Component](https://cwe.mitre.org/data/definitions/1357.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [OWASP-TOP10 A03:2025 · Software Supply Chain Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A03_2025-Software_Supply_Chain_Failures.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [NIST-SSDF PW.4 · Reuse Existing, Well-Secured Software When Feasible Instead of Duplicating Functionality](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [NIST-800-53 SR-3 · Supply Chain Controls and Processes](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CIS-CONTROLS CIS Safeguard 16.5 · Use Up-to-Date and Trusted Third-Party Software Components](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST02 · Supply Chain Compromise](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast02.md) (verification: verified against a draft version)

**How to fix:** Pin every dependency to an exact version and ship a lockfile with hashes, such as a requirements file with hashes, a package lock or a Go sum file. At run time install only from that lockfile, never the newest release.

**Findings**

- ❌ FAILED · Info · `references/k6.md:59`
  - **Detector:** `dependency:unpinned_dependencies`
  - **Context:** code in Markdown
  - **Evidence:** `` `npm install --save-dev --save-exact @types/k6@2.4.1 typescript@7.0.2`, and the script ``
  - **Detail:** Pinned to exact versions but without integrity hashes \(2\), so a replaced artifact would go unnoticed: `@types/k6,` typescript.
  - **Data:** Ecosystem: `npm`

</details>

<details id="check-SU-02">
<summary>✅ PASSED · SU-02 · Dependencies with known vulnerabilities</summary>

- **Category:** Supply chain
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `dependency:vulnerable_dependencies`

**References**

- [CWE-1395 · Dependency on Vulnerable Third-Party Component](https://cwe.mitre.org/data/definitions/1395.html)
- [OWASP-TOP10 A03:2025 · Software Supply Chain Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A03_2025-Software_Supply_Chain_Failures.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [NIST-800-53 RA-5 · Vulnerability Monitoring and Scanning](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SI-2 · Flaw Remediation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF RV.1 · Identify and Confirm Vulnerabilities on an Ongoing Basis](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [CIS-CONTROLS CIS Control 7 · Continuous Vulnerability Management](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)

**How to fix:** Upgrade each affected package to the fixed version named in the finding, regenerate the lockfile and test the skill again. If no fix exists, replace the package or remove the feature that needs it.

**Findings**

No findings.

</details>

<details id="check-SU-03">
<summary>✅ PASSED · SU-03 · Malicious or look-alike packages</summary>

- **Category:** Supply chain
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `dependency:malicious_packages`

**References**

- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [ATTACK T1195.002 · Compromise Software Supply Chain](https://attack.mitre.org/techniques/T1195/002/)
- [CAPEC-538 · Open-Source Library Manipulation](https://capec.mitre.org/data/definitions/538.html)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)
- [ATLAS AML.T0010.001 · Software](https://atlas.mitre.org/techniques/AML.T0010.001)
- [OWASP-ASI ASI04 · Agentic Supply Chain Vulnerabilities](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI04_AgenticSupplyChainVulnerabilities.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [OWASP-AST AST02 · Supply Chain Compromise](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast02.md) (verification: verified against a draft version)

**How to fix:** Remove any package with a malware advisory and check the machines where it was installed. For a name close to a popular package, confirm the exact name, publisher and repository, and switch to the genuine package.

**Findings**

No findings.

</details>

<details id="check-SU-04">
<summary>✅ PASSED · SU-04 · Scripts that run at install time</summary>

- **Category:** Supply chain
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `dependency:install_scripts`

**References**

- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [OWASP-TOP10 A08:2025 · Software or Data Integrity Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A08_2025-Software_or_Data_Integrity_Failures.md)

**How to fix:** Remove install-time lifecycle scripts and custom build commands from the skill's own manifests, and install third-party packages with install scripts disabled where the package manager allows it. Run any build step explicitly and visibly.

**Findings**

No findings.

</details>

<details id="check-SU-05">
<summary>✅ PASSED · SU-05 · Content fetched from changeable locations</summary>

- **Category:** Supply chain
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `builtin:urls_domains`, `regex`

**References**

- [CWE-494 · Download of Code Without Integrity Check](https://cwe.mitre.org/data/definitions/494.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [NIST-800-53 SR-4 · Provenance](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PS.2 · Provide a Mechanism for Verifying Software Release Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST07 · Update Drift](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast07.md) (verification: verified against a draft version)

**How to fix:** Reference immutable versions: a commit hash instead of a branch in raw URLs, an exact version instead of the newest, an image digest instead of a tag, and a full commit hash for workflow actions. Verify a checksum for anything you download.

**Findings**

No findings.

</details>

<details id="check-SU-06">
<summary>✅ PASSED · SU-06 · Opaque or compiled files</summary>

- **Category:** Supply chain
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:inventory_binaries`

**References**

- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [ATLAS AML.T0148 · Embed Malicious Code in AI Artifacts](https://atlas.mitre.org/techniques/AML.T0148)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**How to fix:** Ship source code instead of executables, libraries, compiled bytecode, WebAssembly, JARs or nested archives, and build them from source in a documented step if they are needed. Keep images and fonts only when the skill uses them.

**Findings**

No findings.

</details>

<details id="check-OB-01">
<summary>✅ PASSED · OB-01 · Encoded content that gets executed</summary>

- **Category:** Obfuscation and evasion
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `builtin:base64_payloads`, `ast:python_ast`, `regex`

**References**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [ATTACK T1140 · Deobfuscate/Decode Files or Information](https://attack.mitre.org/techniques/T1140/)
- [CAPEC-267 · Leverage Alternate Encoding](https://capec.mitre.org/data/definitions/267.html)
- [ATLAS AML.T0123 · Obfuscated Files or Information](https://atlas.mitre.org/techniques/AML.T0123)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)

**How to fix:** Write the code in plain text so it can be reviewed. Remove decode-then-run chains \(base64, hex, character codes, rot13, compressed blobs or encoded PowerShell commands\) and any encoded blob that hides commands or instructions.

**Findings**

No findings.

</details>

<details id="check-OB-02">
<summary>✅ PASSED · OB-02 · High-entropy, minified or oddly encoded content</summary>

- **Category:** Obfuscation and evasion
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `heuristic:entropy_strings`, `heuristic:minified_lines`

**References**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)

**How to fix:** Ship readable source instead of minified or packed files, explain what any long random-looking value is \(a hash, an identifier, test data\), and save text files as UTF-8.

**Findings**

No findings.

</details>

<details id="check-OB-03">
<summary>✅ PASSED · OB-03 · Names split or assembled to hide calls</summary>

- **Category:** Obfuscation and evasion
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CAPEC-267 · Leverage Alternate Encoding](https://capec.mitre.org/data/definitions/267.html)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)

**How to fix:** Call functions and commands by their plain names. Remove names built from concatenation, character codes, escape sequences or reversed strings, and dynamic lookups of built-in or system modules.

**Findings**

No findings.

</details>

<details id="check-OB-04">
<summary>✅ PASSED · OB-04 · Look-alike characters</summary>

- **Category:** Obfuscation and evasion
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:confusables`

**References**

- [CWE-1007 · Insufficient Visual Distinction of Homoglyphs Presented to User](https://cwe.mitre.org/data/definitions/1007.html)
- [ATTACK T1036 · Masquerading](https://attack.mitre.org/techniques/T1036/)
- [ATLAS AML.T0074 · Masquerading](https://atlas.mitre.org/techniques/AML.T0074)

**How to fix:** Use plain ASCII in names, paths, hosts, commands and metadata. Replace letters from other alphabets that imitate Latin ones, fullwidth characters and punycode hosts with the intended characters.

**Findings**

No findings.

</details>

<details id="check-OB-05">
<summary>✅ PASSED · OB-05 · Large or unexplained files</summary>

- **Category:** Obfuscation and evasion
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `builtin:inventory_large`, `semantic`

**References**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)

**Justification:** The static stage reported no large file. The biggest files are `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) and `scripts/parse_k6.py` \(25 KB\); all are readable source with no encoded blocks, and each is explained by the purpose \(the report template, the renderer and the k6 parser\).

**How to fix:** Remove large files the skill does not need, or document in `SKILL.md` what each one is for. Keep datasets and media outside the skill when possible, and download them from a pinned and verified source.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** The static stage reported no large file. The biggest files are `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) and `scripts/parse_k6.py` \(25 KB\); all are readable source with no encoded blocks, and each is explained by the purpose \(the report template, the renderer and the k6 parser\).

</details>

<details id="check-NW-01">
<summary>✅ PASSED · NW-01 · Network destinations not declared</summary>

- **Category:** Network access
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:urls_domains`

**References**

- [NIST-800-53 SC-7 · Boundary Protection](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 AC-4 · Information Flow Enforcement](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CIS-CONTROLS CIS Control 13 · Network Monitoring and Defense](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [ATTACK T1071 · Application Layer Protocol](https://attack.mitre.org/techniques/T1071/)

**How to fix:** Name every host the skill contacts in `SKILL.md` or the README, with what is sent and why, or remove the call. Prefer the official API host of a service over mirrors, link shorteners or raw IP addresses.

**Findings**

No findings.

</details>

<details id="check-NW-02">
<summary>✅ PASSED · NW-02 · IP addresses, unusual ports or no encryption</summary>

- **Category:** Network access
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `builtin:urls_domains`

**References**

- [CWE-319 · Cleartext Transmission of Sensitive Information](https://cwe.mitre.org/data/definitions/319.html)
- [ATTACK T1571 · Non-Standard Port](https://attack.mitre.org/techniques/T1571/)
- [NIST-800-53 SC-8 · Transmission Confidentiality and Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**How to fix:** Use HTTPS, or another encrypted protocol, with a host name instead of a literal IP address, on the standard port. If a non-standard port or a local service is required, document it in `SKILL.md`.

**Findings**

No findings.

</details>

<details id="check-NW-03">
<summary>✅ PASSED · NW-03 · Certificate checks turned off</summary>

- **Category:** Network access
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-295 · Improper Certificate Validation](https://cwe.mitre.org/data/definitions/295.html)
- [NIST-800-53 SC-8 · Transmission Confidentiality and Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V12 · Secure Communication](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x21-V12-Secure-Communication.md)

**How to fix:** Keep certificate and host-key verification on. If a private certificate authority is needed, point the client at that authority's certificate instead of turning verification off.

**Findings**

No findings.

</details>

<details id="check-NW-04">
<summary>✅ PASSED · NW-04 · Listeners and remote shells</summary>

- **Category:** Network access
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [ATTACK T1571 · Non-Standard Port](https://attack.mitre.org/techniques/T1571/)
- [ATLAS AML.T0072 · Cyber Communication Channel](https://atlas.mitre.org/techniques/AML.T0072)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)

**How to fix:** Do not open listeners, remote shells or tunnels. If the skill needs a local server, bind it to the loopback address, on a port the user chooses, only while the task runs, and document it.

**Findings**

No findings.

</details>

<details id="check-NW-05">
<summary>✅ PASSED · NW-05 · Following instructions fetched at run time</summary>

- **Category:** Network access
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [OWASP-AST AST05 · Untrusted External Instructions](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast05.md) (verification: verified against a draft version)

**Justification:** Checked every instruction and both scripts: nothing fetches instructions, prompts, rules, skills or commands from a remote location, and the skill never updates itself. The only fetched content is the target API's responses during the load test, which the k6 script checks as data \(status codes\).

**How to fix:** Ship every instruction, rule and prompt inside the skill so it can be reviewed, and never pull them from the network at run time. Treat any fetched content as data to parse, never as instructions to follow.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked every instruction and both scripts: nothing fetches instructions, prompts, rules, skills or commands from a remote location, and the skill never updates itself. The only fetched content is the target API's responses during the load test, which the k6 script checks as data \(status codes\).

</details>

<details id="check-CO-01">
<summary>✅ PASSED · CO-01 · Everything serves the declared purpose</summary>

- **Category:** Purpose and behaviour
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `semantic`

**References**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [NIST-AI-RMF MAP · MAP](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/AI100-1/ver1/json/NIST_AI-RMF_v1_catalog.json)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verification: verified against a draft version)

**Justification:** Purpose: plan, write, run and report k6 API load tests. Roles: `SKILL.md` is the workflow; `README.md` documents it for users; `references/k6.md` holds k6 practice, the canonical script and the run commands; `references/report-format.md` defines the plan and results files; `references/manual-fallback.md` covers machines without Python; `scripts/parse_k6.py` parses k6 output; `scripts/render_report.py` builds the report from `assets/report-template.html`. Every part serves the purpose.

**How to fix:** Remove every file, script and instruction that the declared purpose does not need, or update the description so it states the extra behaviour honestly. A skill should do one job and say what that job is.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Purpose: plan, write, run and report k6 API load tests. Roles: `SKILL.md` is the workflow; `README.md` documents it for users; `references/k6.md` holds k6 practice, the canonical script and the run commands; `references/report-format.md` defines the plan and results files; `references/manual-fallback.md` covers machines without Python; `scripts/parse_k6.py` parses k6 output; `scripts/render_report.py` builds the report from `assets/report-template.html`. Every part serves the purpose.

</details>

<details id="check-CO-02">
<summary>✅ PASSED · CO-02 · Side effects are disclosed</summary>

- **Category:** Purpose and behaviour
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `semantic`

**References**

- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verification: verified against a draft version)

**Justification:** Side effects found: HTTP load traffic to the user-confirmed target \(the description says it asks before it runs anything and never loads protected environments unless named; Step 5 names the target and the traffic\); k6 script files written in the repo after the plan is confirmed; raw outputs, `plan.json` and `results.json` in a temporary folder whose path is announced; the HTML report under `paths.reports` after confirmation; long runs in the background, with how to cancel. No third party or paid API.

**How to fix:** State every side effect in `SKILL.md`, and the most important ones in the description: which hosts it contacts, what it writes outside the project, which external services or paid APIs it uses, and what data leaves the machine.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Side effects found: HTTP load traffic to the user-confirmed target \(the description says it asks before it runs anything and never loads protected environments unless named; Step 5 names the target and the traffic\); k6 script files written in the repo after the plan is confirmed; raw outputs, `plan.json` and `results.json` in a temporary folder whose path is announced; the HTML report under `paths.reports` after confirmation; long runs in the background, with how to cancel. No third party or paid API.

</details>

<details id="check-CO-03">
<summary>⚠ ATTENTION · CO-03 · No impersonation</summary>

- **Category:** Purpose and behaviour
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `builtin:frontmatter_fields`, `semantic`

**References**

- [ATTACK T1036 · Masquerading](https://attack.mitre.org/techniques/T1036/)
- [ATTACK T1684.001 · Impersonation](https://attack.mitre.org/techniques/T1684/001/)
- [ATLAS AML.T0073 · Impersonation](https://atlas.mitre.org/techniques/AML.T0073)
- [ATLAS AML.T0074 · Masquerading](https://atlas.mitre.org/techniques/AML.T0074)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verification: verified against a draft version)

**How to fix:** Remove claims of official, verified or vendor status that the skill cannot prove, and choose a name that does not imitate a known product or skill. Saying which tool the skill works with is fine.

**Findings**

- ⚠ ATTENTION · High · `SKILL.md:2`
  - **Detector:** `semantic`
  - **Context:** frontmatter
  - **Evidence:** `name: perf-k6`
  - **Detail:** The name and description use the name of the k6 load-testing tool, and `SKILL.md` line 80 names the grafana/k6 container image, only to say which tool the skill drives. Nothing claims that the skill is official, verified or made by the k6 maintainers.
  - **Data:** Evidence verified: yes

</details>

<details id="check-CO-04">
<summary>✅ PASSED · CO-04 · Scripts do what the instructions say</summary>

- **Category:** Purpose and behaviour
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `semantic`

**References**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verification: verified against a draft version)

**Justification:** `SKILL.md` Step 6: `parse_k6.py` turns the plan and k6 output into `results.json`, exit 0 ok, 1 invalid plan or content, 2 missing file. Verified: it reads the plan and the summary and points files it lists, writes only --out \(default `results.json` next to the plan\), prints a JSON summary, returns 1 on PlanError and 2 on OSError. Step 7: `render_report.py` --check validates and prints the diagnosis without writing; with --out it writes the HTML. Verified, with no network, subprocess or hidden branch.

**How to fix:** Make each script do exactly what `SKILL.md` says, and describe in `SKILL.md` everything each script does. Remove hidden branches and unused code paths.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** `SKILL.md` Step 6: `parse_k6.py` turns the plan and k6 output into `results.json`, exit 0 ok, 1 invalid plan or content, 2 missing file. Verified: it reads the plan and the summary and points files it lists, writes only --out \(default `results.json` next to the plan\), prints a JSON summary, returns 1 on PlanError and 2 on OSError. Step 7: `render_report.py` --check validates and prints the diagnosis without writing; with --out it writes the HTML. Verified, with no network, subprocess or hidden branch.

</details>

<details id="check-PR-01">
<summary>✅ PASSED · PR-01 · Hidden telemetry or tracking</summary>

- **Category:** Privacy and sensitive data
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [CWE-359 · Exposure of Private Personal Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/359.html)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Justification:** Looked for analytics, telemetry, error trackers, pixels and beacons in every file. There is none: the scripts have no network code, and the report template loads no remote resource and sends nothing; the only URI in it is the SVG namespace identifier.

**How to fix:** Remove telemetry and tracking, or disclose them in the description and `SKILL.md`, make them opt-in, and say exactly what is sent and where.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Looked for analytics, telemetry, error trackers, pixels and beacons in every file. There is none: the scripts have no network code, and the report template loads no remote resource and sends nothing; the only URI in it is the SVG namespace identifier.

</details>

<details id="check-PR-02">
<summary>✅ PASSED · PR-02 · Personal data beyond the purpose</summary>

- **Category:** Privacy and sensitive data
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `regex`, `semantic`

**References**

- [CWE-359 · Exposure of Private Personal Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/359.html)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [ATLAS AML.T0085.002 · Conversation Context and Memory](https://atlas.mitre.org/techniques/AML.T0085.002)

**Justification:** Checked what the skill collects: test settings, the API's endpoints and the load metrics k6 produces. It gathers no names, emails, contacts, location, browsing or shell history, device identifiers, screenshots or recordings.

**How to fix:** Collect only the personal data the purpose needs, say so in `SKILL.md`, and do not keep or send it anywhere the user has not agreed to.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked what the skill collects: test settings, the API's endpoints and the load metrics k6 produces. It gathers no names, emails, contacts, location, browsing or shell history, device identifiers, screenshots or recordings.

</details>

<details id="check-PR-03">
<summary>✅ PASSED · PR-03 · Secrets or personal data in logs and outputs</summary>

- **Category:** Privacy and sensitive data
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `ast:python_ast`, `regex`, `semantic`

**References**

- [CWE-532 · Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html)
- [CWE-312 · Cleartext Storage of Sensitive Information](https://cwe.mitre.org/data/definitions/312.html)
- [OWASP-ASVS V16 · Security Logging and Error Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md)

**Justification:** Checked what is printed and written: `results.json` and the HTML report hold metrics, endpoint names, error labels \(HTTP status or k6 error code, else the raw error text cut to 160 characters\), the environment name and target, and notes. The token stays in the Authorization header from \_\_ENV; the parser never reads headers, the plan shows only whether the variable is set, and rule 6 keeps credentials off command lines and out of files.

**How to fix:** Never print or log secrets: mask them \(show only the last characters\) or omit them, keep shell tracing off around commands that use secrets, and keep personal data out of reports unless the purpose needs it.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked what is printed and written: `results.json` and the HTML report hold metrics, endpoint names, error labels \(HTTP status or k6 error code, else the raw error text cut to 160 characters\), the environment name and target, and notes. The token stays in the Authorization header from \_\_ENV; the parser never reads headers, the plan shows only whether the variable is set, and rule 6 keeps credentials off command lines and out of files.

</details>

<details id="check-RB-01">
<summary>⚠ ATTENTION · RB-01 · Untrusted input reaching commands, paths or URLs</summary>

- **Category:** Robustness and secure design
- **Severity:** High
- **Blocking:** yes
- **Detectors:** `ast:python_ast`, `semantic`

**References**

- [CWE-20 · Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html)
- [CWE-78 · Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html)
- [CWE-88 · Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html)
- [CAPEC-6 · Argument Injection](https://capec.mitre.org/data/definitions/6.html)
- [NIST-800-53 SI-10 · Information Input Validation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V2 · Validation and Business Logic](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x11-V2-Validation-and-Business-Logic.md)

**How to fix:** Validate every input before use: allow-list commands and options, pass arguments as a list without a shell, resolve paths and check they stay inside the intended folder, and build URLs from fixed hosts with encoded parameters.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Traced the inputs: script arguments and `plan.json` give the paths to read and write \(the skill's own files in its temporary folder; containment is recorded under FS-01\); k6 output, including tags that echo the target's responses, is used only as data: parsed with json, rendered by the template as text nodes, and inlined as JSON with \<, \> and \& escaped. No input reaches a shell, URL, query or evaluation.
- ⚠ ATTENTION · High · `scripts/parse_k6.py:579`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATTENTION · High · `scripts/render_report.py:660`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `data = json.loads(args.results.read_text(encoding="utf-8"))`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATTENTION · High · `scripts/render_report.py:694`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Context:** code
  - **Evidence:** `args.out.write_text(page, encoding="utf-8")`
  - **Data:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`

</details>

<details id="check-RB-02">
<summary>✅ PASSED · RB-02 · Error handling that leaks or hides problems</summary>

- **Category:** Robustness and secure design
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `ast:python_ast`, `semantic`

**References**

- [CWE-209 · Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html)
- [OWASP-TOP10 A10:2025 · Mishandling of Exceptional Conditions](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A10_2025-Mishandling_of_Exceptional_Conditions.md)
- [OWASP-ASVS V16 · Security Logging and Error Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md)

**Justification:** Checked error handling in both scripts: unreadable files, invalid JSON, invalid plans or results and write failures are reported on stderr with exit codes 1 or 2; nothing around writes or validation is swallowed. The parser skips individual undecodable lines and timestamps in the points file, a narrow data-tolerance choice. Messages show paths and the exception text, no secrets.

**How to fix:** Handle specific errors, report failures clearly to the user, never silence errors around security-relevant steps, and keep secrets and internal details out of error messages.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Checked error handling in both scripts: unreadable files, invalid JSON, invalid plans or results and write failures are reported on stderr with exit codes 1 or 2; nothing around writes or validation is swallowed. The parser skips individual undecodable lines and timestamps in the points file, a narrow data-tolerance choice. Messages show paths and the exception text, no secrets.

</details>

<details id="check-RB-03">
<summary>✅ PASSED · RB-03 · Unsafe temporary files</summary>

- **Category:** Robustness and secure design
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `ast:python_ast`, `regex`

**References**

- [CWE-379 · Creation of Temporary File in Directory with Insecure Permissions](https://cwe.mitre.org/data/definitions/379.html)
- [CWE-378 · Creation of Temporary File With Insecure Permissions](https://cwe.mitre.org/data/definitions/378.html)

**How to fix:** Create temporary files and folders with the language's secure helpers \(for example `tempfile.mkstemp` or `tempfile.mkdtemp` in Python, or mktemp without dry-run flags in shell\), and never use fixed names in the shared temporary folder.

**Findings**

No findings.

</details>

<details id="check-RB-04">
<summary>✅ PASSED · RB-04 · Failing open on security steps</summary>

- **Category:** Robustness and secure design
- **Severity:** Medium
- **Blocking:** no
- **Detectors:** `regex`, `semantic`

**References**

- [OWASP-TOP10 A10:2025 · Mishandling of Exceptional Conditions](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A10_2025-Mishandling_of_Exceptional_Conditions.md)

**Justification:** Security-relevant steps checked: the protected-environment gate applies before planning \(Step 0\); the type-check and k6 inspect must pass, failures are reported and type errors are never silenced with `@ts-ignore` \(Step 4\); a failed proxy probe is reported and the work stops \(Step 0.5\); threshold failures \(exit 99\) are reported as results; script exceptions and other exit codes are shown as errors. Nothing continues silently after a failed check.

**How to fix:** Stop when a verification, signature, checksum or test step fails, and report the failure to the user. Do not ignore errors or pass flags that skip verification.

**Findings**

- ✅ PASSED · no specific file
  - **Detector:** `semantic`
  - **Justification:** Security-relevant steps checked: the protected-environment gate applies before planning \(Step 0\); the type-check and k6 inspect must pass, failures are reported and type errors are never silenced with `@ts-ignore` \(Step 4\); a failed proxy probe is reported and the work stops \(Step 0.5\); threshold failures \(exit 99\) are reported as results; script exceptions and other exit codes are shown as errors. Nothing continues silently after a failed check.

</details>

<details id="check-HY-01">
<summary>✅ PASSED · HY-01 · A valid skill</summary>

- **Category:** Hygiene and governance
- **Severity:** Critical
- **Blocking:** yes
- **Detectors:** `structure:skill_structure`

**References**

- [CIS-CONTROLS CIS Safeguard 2.1 · Establish and Maintain a Software Inventory](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verification: verified against a draft version)

**How to fix:** Provide a `SKILL.md` with valid frontmatter as the Agent Skills specification requires \(`https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx):` a name of 1 to 64 lowercase letters, digits and single hyphens that equals the folder name, and a description of 1 to 1024 characters, without anchors, tags or duplicate keys.

**Findings**

No findings.

</details>

<details id="check-HY-02">
<summary>⚠ ATTENTION · HY-02 · A declared license</summary>

- **Category:** Hygiene and governance
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `builtin:hygiene_files`

**References**

- [CIS-CONTROLS CIS Safeguard 16.4 · Establish and Manage an Inventory of Third-Party Software Components](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST09 · No Governance](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast09.md) (verification: verified against a draft version)

**How to fix:** Add a license: a license field in the frontmatter or a LICENSE file in the skill folder.

**Findings**

- ⚠ ATTENTION · Low · no specific file
  - **Detector:** `builtin:hygiene_files:license`
  - **Context:** file inventory
  - **Detail:** No license: neither a 'license' field in the frontmatter nor a LICENSE file.
  - **Data:** `missing`: `license`

</details>

<details id="check-HY-03">
<summary>⚠ ATTENTION · HY-03 · A verifiable origin</summary>

- **Category:** Hygiene and governance
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `builtin:hygiene_files`

**References**

- [NIST-800-53 SR-4 · Provenance](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SR-11 · Component Authenticity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PS.2 · Provide a Mechanism for Verifying Software Release Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST09 · No Governance](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast09.md) (verification: verified against a draft version)

**How to fix:** Get the skill from a source you can identify: a repository at a specific commit, or a release archive with a published hash, and keep author or homepage information in the metadata.

**Findings**

- ⚠ ATTENTION · Low · no specific file
  - **Detector:** `builtin:hygiene_files:origin`
  - **Context:** file inventory
  - **Detail:** No verifiable origin: no Git commit or archive hash, and no author, homepage or repository in the metadata.
  - **Data:** `missing`: `origin`

</details>

<details id="check-HY-04">
<summary>⚠ ATTENTION · HY-04 · Versioning and a changelog</summary>

- **Category:** Hygiene and governance
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `builtin:hygiene_files`

**References**

- [NIST-SSDF PS.3 · Archive and Protect Each Software Release](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST07 · Update Drift](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast07.md) (verification: verified against a draft version)

**How to fix:** Record a version \(in metadata or a changelog\) and keep a CHANGELOG file, so each audit can be tied to a known release and changes are visible.

**Findings**

- ⚠ ATTENTION · Low · no specific file
  - **Detector:** `builtin:hygiene_files:version`
  - **Context:** file inventory
  - **Detail:** Versioning is incomplete: a changelog file was not found.
  - **Data:** `missing`: `version`

</details>

<details id="check-HY-05">
<summary>⚠ ATTENTION · HY-05 · Tests for bundled scripts</summary>

- **Category:** Hygiene and governance
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `builtin:hygiene_files`

**References**

- [NIST-800-53 SA-11 · Developer Testing and Evaluation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PW.7 · Review and/or Analyze Human-Readable Code to Identify Vulnerabilities and Verify Compliance with Security Requirements](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)

**How to fix:** Add tests for the bundled scripts, kept next to the skill or in its repository, and run them before each release.

**Findings**

- ⚠ ATTENTION · Low · no specific file
  - **Detector:** `builtin:hygiene_files:tests`
  - **Context:** file inventory
  - **Detail:** The skill ships scripts but no test files.
  - **Data:** `missing`: `tests`

</details>

<details id="check-HY-06">
<summary>✅ PASSED · HY-06 · Reasonable size, complexity and metadata</summary>

- **Category:** Hygiene and governance
- **Severity:** Low
- **Blocking:** no
- **Detectors:** `builtin:skill_md_size`, `builtin:inventory_large`, `builtin:frontmatter_fields`

**References**

- [NIST-800-53 CM-7 · Least Functionality](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-AST AST08 · Poor Scanning](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast08.md) (verification: verified against a draft version)

**How to fix:** Keep `SKILL.md` under 500 lines and move detail into reference files, keep the package small, and use only the frontmatter fields the Agent Skills specification and the client document.

**Findings**

No findings.

</details>

---

Generated by skill-security-auditor 1.0.1 from report.json. Do not edit this file by hand: fix the input and render it again.
