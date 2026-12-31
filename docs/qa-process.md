# QA Process — AI-assisted QA, end to end

This is how a team works when the skills in this repo are part of its daily routine. For every
requirement it covers what to do, in which order, which skill writes the first draft, and what stays
with the QA.

Each skill works on its own. You can run `coverage-report` without ever opening a mindmap. This
document is the **process that connects them**: the path a requirement follows from "the document
exists" to "it is tested, automated and signed off".

> **Who this is for:** anyone joining a team that uses these skills, whether QA, developer, PM or
> product owner. You don't need to know Claude Code to follow it. The commands are there for whoever
> runs them.
>
> **A real run of every step.** Every step below links to what the skill actually produced for
> [REQ-001 — Borrow, renew and return
> books](../examples/demo-app/docs/requirements/REQ-001-borrow-renew-return.md), the requirement of
> the [Demo Library](../examples/README.md) example. Commands use the plugin prefix (`/qa:<skill>`).
> With copied folders, drop the `qa:`.

## Contents

1. [AI drafts, QA owns](#1-ai-drafts-qa-owns)
2. [The process at a glance](#2-the-process-at-a-glance)
3. [Who does what](#3-who-does-what)
4. [Once per repo: set up](#4-once-per-repo-set-up)
5. [For every requirement, step by step](#5-for-every-requirement-step-by-step)
   - [Step 1 — Test strategy mindmap](#step-1--test-strategy-mindmap)
   - [Step 2 — Acceptance criteria](#step-2--acceptance-criteria)
   - [Step 3 — Test suite](#step-3--test-suite)
   - [Step 4 — Automated tests](#step-4--automated-tests)
   - [Step 5 — Test execution and bugs](#step-5--test-execution-and-bugs)
   - [Step 6 — Performance and accessibility](#step-6--performance-and-accessibility)
   - [Step 7 — Release readiness](#step-7--release-readiness)
6. [Anytime: the health of the suite](#6-anytime-the-health-of-the-suite)
7. [Definition of Ready / Done](#7-definition-of-ready--done)
8. [Teach the skills what you learn](#8-teach-the-skills-what-you-learn)
9. [Make it yours](#9-make-it-yours)
10. [Command cheat sheet](#10-command-cheat-sheet)

---

## 1. AI drafts, QA owns

QA is AI-assisted from start to finish. A skill writes the first draft of almost every QA artifact:
the test strategy, acceptance criteria, test cases, automated tests, bug reports, performance and
coverage reports. The QA reviews it, corrects it and approves it. **The AI writes the draft. The QA
owns the result.**

QA is not a phase at the end of the sprint. It starts **as soon as the requirement document
exists**:

```mermaid
flowchart TB
    subgraph BEFORE["Before QA"]
        direction LR
        P1["<b>1 · Context</b><br/>.qa-skills.yml,<br/>vetted skills"]
        P2["<b>2 · Requirements</b><br/>discovery, UI/UX,<br/>written spec"]
        P3["<b>3 · Sprint planning</b><br/>refinement and<br/>technical design"]
        P1 --> P2 --> P3
    end
    DOC[["📄 <b>Requirement document</b><br/>🤖 AI-assisted QA starts here"]]
    subgraph QA["QA with the skills"]
        direction LR
        P4["<b>4 · Build</b><br/>strategy, test cases,<br/>code and automated tests"]
        P5["<b>5 · Validate</b><br/>PR review, CI,<br/>manual testing"]
        P6["<b>6 · Learn</b><br/>corrections go back<br/>into settings and skills ♻️"]
        P4 --> P5 --> P6
    end
    BEFORE --> DOC ==> QA

    classDef plan fill:#0b4a7a,stroke:#0b4a7a,color:#ffffff
    classDef build fill:#0a5240,stroke:#0a5240,color:#ffffff
    classDef validate fill:#3d348b,stroke:#3d348b,color:#ffffff
    classDef learn fill:#7a2e14,stroke:#7a2e14,color:#ffffff
    classDef doc fill:#f2a900,stroke:#a36f00,color:#1a1a1a
    class P1,P2,P3 plan
    class P4 build
    class P5 validate
    class P6 learn
    class DOC doc
```

Every QA activity runs through the same loop. The QA provides the inputs, a skill drafts the
artifact, and the QA reviews it. Whatever the QA had to correct goes back into the settings or the
skill, so the next run starts from a better draft:

```mermaid
flowchart LR
    IN["📥 <b>Inputs</b><br/>requirement, prototypes,<br/>notes, the repo itself"]
    AI["🤖 <b>Skill drafts</b><br/>preview in the chat"]
    QA["🔍 <b>QA reviews</b><br/>fixes, adds, removes"]
    OUT(["✅ <b>Approved artifact</b><br/>file, test, issue, report"])
    FB["🔄 <b>Feedback</b><br/>.qa-skills.yml or SKILL.md"]

    IN --> AI --> QA
    QA -- "approved" --> OUT
    QA -- "same fix twice?" --> FB
    FB --> AI

    classDef input fill:#0b4a7a,stroke:#0b4a7a,color:#ffffff
    classDef ai fill:#3d348b,stroke:#3d348b,color:#ffffff
    classDef review fill:#8a5a00,stroke:#8a5a00,color:#ffffff
    classDef done fill:#0a5240,stroke:#0a5240,color:#ffffff
    classDef learn fill:#7a2e14,stroke:#7a2e14,color:#ffffff
    class IN input
    class AI ai
    class QA review
    class OUT done
    class FB learn
```

### The rules that never change

These are the guarantees every skill implements ([conventions.md](conventions.md)). The process
depends on them:

| Rule                                    | What it means in practice                                                                                                                               |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Nothing goes out without review**     | Every skill shows a preview and waits for **Looks good** before it writes a file, creates an issue or sends a test case anywhere.                       |
| **Guesses are visible**                 | Anything a skill inferred instead of read is flagged with `<!-- REVIEW -->` and listed under "Needs your review". Checking that list is part of the review. |
| **Nothing is invented**                 | No made-up test cases, IDs, selectors, endpoints or metrics. A gap becomes an open question, not an assumption.                                         |
| **Every repeated correction goes back** | When the QA fixes the same thing twice, the fix belongs in the settings or the skill, not in another one-off edit. See [section 8](#8-teach-the-skills-what-you-learn). |
| **Artifacts are in English**            | You can prompt in any language. The deliverables are in English so everyone on the team can read them.                                                  |

---

## 2. The process at a glance

The mindmap sits at the centre. Once it is approved, it is the single source that the acceptance
criteria, the test suite and the automation are all built from. That is why they **never drift
apart**.

```mermaid
flowchart TD
    REQ["📄 <b>Requirement</b><br/>Markdown, PDF, issue + prototypes"]
    MM["🧠 <b>test-strategy-mindmap</b><br/>.txt · .html · .mm"]
    GATE{{"<b>QA review</b><br/>→ internal review<br/>→ stakeholder sign-off"}}
    AC["📝 <b>acceptance-criteria</b><br/>Gherkin, repo + wiki"]
    TS["🗂️ <b>test-suite-export</b><br/>CSV, Markdown or your tool"]
    E2E["🖥️ <b>e2e-cypress</b><br/><b>e2e-playwright</b><br/><b>e2e-selenium</b>"]
    API["🔌 <b>api-cypress</b><br/><b>api-playwright</b>"]
    PERF["⏱️ <b>perf-locust</b><br/><b>perf-k6</b><br/><b>perf-ui</b>"]
    A11Y["♿ <b>a11y-audit</b><br/>WCAG 2.2 in a browser"]
    RUN["▶️ <b>Test execution</b><br/>manual cycle + CI"]
    TRIAGE["🔎 <b>test-failure-triage</b><br/>why did CI fail?"]
    BUG["🐞 <b>bug-report</b><br/>filed in the tracker"]
    READY["✅ <b>release-readiness</b><br/>Definition of Done check"]

    REQ --> MM --> GATE
    GATE -- "every case, by tag" --> AC
    GATE -- "every case" --> TS
    GATE -- "[E2E] cases" --> E2E
    GATE -- "[API] cases" --> API
    GATE -- "Non-functional" --> PERF
    GATE -- "Non-functional" --> A11Y
    TS --> RUN
    E2E --> RUN
    API --> RUN
    RUN -- "CI is red" --> TRIAGE
    TRIAGE -- "app bug" --> BUG
    RUN -- "defect found" --> BUG
    BUG -. "fixed, re-tested" .-> RUN
    RUN -- "before closing" --> READY
    PERF -. "reports" .-> READY

    classDef src fill:#0b4a7a,stroke:#0b4a7a,color:#ffffff
    classDef skill fill:#3d348b,stroke:#3d348b,color:#ffffff
    classDef gate fill:#8a5a00,stroke:#8a5a00,color:#ffffff
    classDef exec fill:#0a5240,stroke:#0a5240,color:#ffffff
    classDef bug fill:#7a2e14,stroke:#7a2e14,color:#ffffff
    class REQ src
    class MM,AC,TS,E2E,API,PERF,A11Y,TRIAGE,READY skill
    class GATE gate
    class RUN exec
    class BUG bug
```

| #   | Step                                                  | When                                       | Skill                                                    | Main output                                           |
| --- | ----------------------------------------------------- | ------------------------------------------ | -------------------------------------------------------- | ----------------------------------------------------- |
| 0   | [Set up](#4-once-per-repo-set-up)                     | Once per repo, and before adding any skill | `qa-setup`, `skill-security-auditor`                     | `.qa-skills.yml`, an APPROVED / REJECTED verdict      |
| 1   | [Mindmap](#step-1--test-strategy-mindmap)             | As soon as the requirement document exists | `test-strategy-mindmap`                                  | `<slug>-mindmap.txt` · `.html` · `.mm`                |
| 2   | [Acceptance criteria](#step-2--acceptance-criteria)   | After sign-off, before refinement          | `acceptance-criteria`                                    | `<slug>-acceptance-criteria.md` + `.txt`              |
| 3   | [Test suite](#step-3--test-suite)                     | After sign-off                             | `test-suite-export`                                      | Step-by-step cases as CSV and Markdown, or in your tool |
| 4   | [Automated tests](#step-4--automated-tests)           | While the feature is being built           | `e2e-*`, `api-*`                                         | Specs, test data, helpers, in the repo's own style    |
| 5   | [Execution and bugs](#step-5--test-execution-and-bugs) | Test cycle, and whenever CI fails         | `test-failure-triage`, `bug-report`                      | A decision per failure, then a complete bug, filed or ready to paste |
| 6   | [Performance and accessibility](#step-6--performance-and-accessibility) | Non-functional items, before a release | `perf-locust`, `perf-k6`, `perf-ui`, `a11y-audit` | HTML report with SLO, budget or WCAG verdicts |
| 7   | [Release readiness](#step-7--release-readiness)       | Before closing a requirement or a release  | `release-readiness`                                      | Readiness report with a traceability matrix           |
| —   | [Suite health](#6-anytime-the-health-of-the-suite)    | End of sprint, before a release, on demand | `coverage-report`, `risk-prioritization`, `test-pyramid` | Manager and developer HTML reports                    |
| —   | [Explaining a rule](#explaining-a-business-rule)      | Refinement, walkthroughs, documentation    | `business-rule-slide`                                    | A 1280×720 slide (HTML, PNG, SVG)                     |

---

## 3. Who does what

The AI never approves its own work, and no role is replaced. Each person's attention moves to the
decisions that need a human.

| Activity            | 🤖 AI (skill)                             | 🔍 QA                                               | 👩‍💻 Developer               | 🧭 PM / PO / stakeholder           |
| ------------------- | ----------------------------------------- | --------------------------------------------------- | --------------------------- | ---------------------------------- |
| Mindmap             | Drafts it from the requirement            | Reviews and owns it, runs the internal review       | Challenges it in the review | Answers open questions, **signs off** |
| Acceptance criteria | Drafts Gherkin from the mindmap           | Reviews the wording, takes it to refinement         | Discusses it in refinement  | Agrees on it                       |
| Test suite          | Writes the steps, exports after confirm   | Reviews, **executes**, records the results          | —                           | —                                  |
| Automated tests     | Writes specs that match the house style   | Reviews, runs, maintains                            | Reviews the PR              | —                                  |
| Failed CI runs      | Groups the failures, reads the evidence, proposes a decision | Reviews each decision, sends bugs on, fixes tests | Fixes the app bugs | —                                  |
| Bugs                | Writes and files after confirm            | Describes, attaches evidence, **re-tests**          | Fixes                       | Prioritises                        |
| Performance         | Plans, runs and reports                   | Agrees the SLOs up front, reads the verdict         | Fixes regressions           | Accepts the SLO                    |
| Accessibility       | Scans the pages and walks them with the keyboard | Agrees the pages and the level, does the checks a person must do | Fixes the issues | Accepts any exception, with a date |
| Release readiness   | Gathers the evidence, traces every case   | Chases what is missing                              | —                           | **Decides** the release            |
| Suite health        | Measures and ranks                        | Reviews and shares                                  | Writes the missing tests    | Reads the one-page summary         |

---

## 4. Once per repo: set up

Two things happen before the first requirement, and again whenever the stack or the set of skills
changes.

```text
/qa:qa-setup
```

It discovers the stack (UI, API, unit and load-test frameworks with their versions, coverage tools,
CI, the tracker behind the git remote, OpenAPI files, docs folders) and writes a commented
`.qa-skills.yml`. Commit it, and every skill stops asking the same questions. It asks only for what
cannot be discovered, such as environment names. See [configuration.md](configuration.md) for every
key, and the Demo Library's [.qa-skills.yml](../examples/demo-app/.qa-skills.yml) for a real one.

```text
/qa:skill-security-auditor ./downloads/report-helper
```

Run it **before you add any third-party skill** to the project. It returns APPROVED or REJECTED,
fail-closed, and never runs the audited code. A skill can read your repo and run commands, so treat
a new one like a new dependency.

---

## 5. For every requirement, step by step

### Step 1 — Test strategy mindmap

> **Every requirement has a mindmap. No exceptions.** If there is a requirement, there is a mindmap
> that shows how it will be tested.

A mindmap is the test strategy on one page: which layer proves what, the risks, the test data, the
environments and every scenario. It is the first QA artifact, and every later one is built from it.

**Run it**

```text
/qa:test-strategy-mindmap @docs/requirements/REQ-001-borrow-renew-return.md
```

The requirement can be Markdown, a PDF, pasted text or an issue. Prototypes, designs and extra notes
are optional. The skill never builds a mindmap from an ID or a title alone.

**What you get.** Every mindmap has the same branches, in this order (the full contract is in the
skill's [mindmap format](../skills/test-strategy-mindmap/references/mindmap-format.md)):

```text
REQ-001 - Borrow, renew and return books
	Strategy
	Risks
	Test data
	Environments
	Scenarios
		Happy path
		Edge cases
		Non-functional
	Open questions
```

Every test case carries **one tag**: the cheapest layer that can prove the behaviour with
confidence. The tag decides where the case goes next:

| Tag            | Colour    | Use it when the behaviour…                                        | Goes to                                      |
| -------------- | --------- | ----------------------------------------------------------------- | -------------------------------------------- |
| `[E2E]`        | 🟢 green  | is only observable through the UI                                 | `e2e-cypress`, `e2e-playwright`, `e2e-selenium` |
| `[API]`        | 🔵 blue   | is fully observable in an API response, data state, event or file | `api-cypress`, `api-playwright`              |
| `[E2E-COSTLY]` | 🟠 amber  | can be automated in the UI, but the cost outweighs the value      | Manual suite. Automate it later if it pays off |
| `[UNIT]`       | 🟣 purple | is pure logic inside one component or function                    | Developers' unit tests                       |
| `[MANUAL]`     | ⚫ black  | needs human judgment that automation can't give reliably          | Manual suite only                            |

The REQ-001 mindmap has [49 cases](../examples/demo-app/docs/qa/req-001/req-001-mindmap.txt): 31
`[API]`, 13 `[E2E]`, 2 `[UNIT]`, 2 `[MANUAL]` and 1 `[E2E-COSTLY]`. It also has 8 open questions for
the product owner. Most loan rules are proven through the API, because that is cheaper and more
stable than through the UI.

Once the preview is approved, three files are written to `docs/qa/<slug>/`:

| File                   | What it's for                                                                                         |
| ---------------------- | ----------------------------------------------------------------------------------------------------- |
| `<slug>-mindmap.txt`   | Tab-indented text. Paste it into Miro, Whimsical, XMind or any tool that reads indented text.         |
| `<slug>-mindmap.html`  | A visual check before you share it: copy any line, **Download PNG / SVG**.                            |
| `<slug>-mindmap.mm`    | Freeplane or FreeMind, or an import into XMind, for QAs who keep editing in a mind-map tool.          |

**What the QA does**

The AI drafts the mindmap, but the QA is the one accountable for it:

```mermaid
sequenceDiagram
    autonumber
    actor QA
    participant AI as test-strategy-mindmap
    participant Team as Internal review
    participant SH as Stakeholder

    QA->>AI: requirement + prototypes + notes
    AI-->>QA: preview, "Needs your review" list, open questions
    QA->>QA: fix wrong cases, add missing ones, remove noise, re-tag
    QA->>AI: Looks good
    AI-->>QA: .txt · .html · .mm
    QA->>Team: internal review
    Team-->>QA: challenges and changes
    QA->>SH: walkthrough + open questions
    SH-->>QA: answers
    QA->>SH: e-mail asking for sign-off
    SH-->>QA: sign-off
    Note over QA,SH: Only now is the requirement "ready to be tested"
```

1. **Review and adjust.** Fix wrong cases, add missing ones, remove noise, and make sure every
   business rule and every condition in it is covered. Go through the "Needs your review" list and
   check each tag.
2. **Run an internal review.** The team (other QAs and developers) challenges the test cases before
   anyone outside the team sees them.
3. **Validate with the stakeholder.** Walk the stakeholder (product owner, client, business owner)
   through the tests that will be executed, and get answers to the **open questions**. Add the
   answers to the requirement and run the skill again, so they become cases instead of questions.
   Then send an e-mail asking for **sign-off** on those test cases.

The requirement counts as **ready to be tested** only once that sign-off is received.

> 💡 **Keep it lean.** One case per distinct behaviour beats ten near-duplicates. When two cases
> share the same data and the same flow, merge them and list both checks under *Expected results*. A
> lean mindmap leads to a lean suite and to faster automation.
>
> 💡 **Several requirements on one board?** Make each requirement a parent node under the scenario
> branch, so every case can be traced back to its requirement.

---

### Step 2 — Acceptance criteria

A requirement needs acceptance criteria that everyone agrees on before it can be validated. The
skill turns the **approved** mindmap into Gherkin, ready to be discussed in refinement.

**Run it**

```text
/qa:acceptance-criteria req-001
```

- **One declarative scenario for every test case**, grouped by area and numbered `AC 1`, `AC 2`, …
- **A Scenario Outline** for cases that vary only by data.
- **The test layer stays as a Gherkin tag** (`@e2e`, `@api`, `@e2e-costly`, `@unit`, `@manual`), so
  a scenario still says which layer proves it.
- **Open questions are carried over**, so they stay visible in refinement.

A real one, from the [REQ-001 acceptance
criteria](../examples/demo-app/docs/qa/req-001/req-001-acceptance-criteria.md) (49 scenarios, 12 of
them outlines):

```gherkin
@e2e
Scenario: A signed-in member can borrow a book from the catalog
  Given a member is signed in
  And a book has at least one copy on the shelf
  When the member borrows the book from the catalog
  Then the book appears in My loans with a due date 14 days after today and 1 renewal left
  And the catalog shows one copy fewer on the shelf for the book
```

**Two files, same content**

| File                              | Use it for                                                                                          |
| --------------------------------- | --------------------------------------------------------------------------------------------------- |
| `<slug>-acceptance-criteria.md`   | The repo, pull requests, Markdown wikis. Each AC is a `gherkin` block you can paste into a `.feature` file. |
| `<slug>-acceptance-criteria.txt`  | Wikis, tickets and documents that don't render Markdown. It contains no Markdown syntax at all, so nothing pastes as stray `**` or `##`. |

**What the QA does.** Review the wording, because a vague `Then` leads to a vague test. Take the ACs
to refinement, then publish the agreed version where the team keeps its requirements. Agreed ACs are
part of the [Definition of Ready](#7-definition-of-ready--done).

---

### Step 3 — Test suite

Once the mindmap is signed off, it becomes the manual test plan. Every case gets a title, its tag,
preconditions, step-by-step instructions and expected results.

**Run it**

```text
/qa:test-suite-export req-001 "Borrow, renew and return"
```

The mindmap can be the `.txt`, `.mm` or `.html` file, or an image or PDF of it. You choose how the
suite is delivered:

| Your tool                               | What you get                                     |
| --------------------------------------- | ------------------------------------------------ |
| Azure Test Plans                        | The suite created through the Azure DevOps MCP server |
| Qase                                    | The suite created through the Qase API           |
| TestRail, Xray for Jira, Zephyr Scale   | An import file for the tool                      |
| None, or "just give me files"           | CSV and Markdown to paste anywhere               |

For REQ-001 it produced [47 step-by-step
cases](../examples/demo-app/docs/qa/req-001/req-001-test-cases.md) and the
[CSV](../examples/demo-app/docs/qa/req-001/req-001-test-cases.csv) for TestRail. Nothing is created
in a tool before you confirm the preview.

**What the QA does.** Check that the cases match the mindmap and that the steps are realistic: could
someone new to the product follow them? Then **execute** the suite during the test cycle and record
each result.

---

### Step 4 — Automated tests

The automated tests are generated from **the same mindmap**, so the automation and the manual plan
never drift apart. Pick the skill for the framework your repo already uses:

| The cases                         | Skill                                                  | REQ-001 result (all pass in CI)                                                                                                                 |
| --------------------------------- | ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `[E2E]`: what only the UI shows   | `e2e-playwright`, `e2e-cypress` or `e2e-selenium`      | [27 Playwright](../examples/demo-app/test/e2e) · [19 Cypress](../examples/demo-app/cypress/e2e) · [18 Selenium Java](../examples/demo-app/selenium-java) · [18 Selenium Python](../examples/demo-app/selenium-python) |
| `[API]`: rules, contracts, data   | `api-playwright` or `api-cypress`                      | [34 Playwright](../examples/demo-app/test/api) · [35 Cypress](../examples/demo-app/cypress/api)                                                 |

```text
/qa:e2e-playwright docs/qa/req-001/req-001-mindmap.txt
/qa:api-playwright docs/qa/req-001/req-001-mindmap.txt
```

They also accept acceptance criteria, an OpenAPI file (API skills) or a single scenario described in
plain words.

**How the automation skills work**

```mermaid
flowchart LR
    MM["🧠 Mindmap or ACs<br/>[E2E] / [API] cases"]
    REPO["🗂️ The repo<br/>existing specs, config,<br/>installed version"]
    SRC["🔎 The app<br/>selectors, routes,<br/>OpenAPI"]
    PLAN["📋 <b>Plan preview</b><br/>case → test mapping"]
    FILES["✅ Specs · test data<br/>· helpers in the<br/>support layer"]

    MM --> PLAN
    REPO --> PLAN
    SRC --> PLAN
    PLAN -- "confirmed" --> FILES

    classDef in fill:#0b4a7a,stroke:#0b4a7a,color:#ffffff
    classDef plan fill:#8a5a00,stroke:#8a5a00,color:#ffffff
    classDef out fill:#0a5240,stroke:#0a5240,color:#ffffff
    class MM,REPO,SRC in
    class PLAN plan
    class FILES out
```

- They **learn the house style** from the existing specs, and use the newest stable APIs the
  installed version supports. When the repo has no suite yet, they set up a modern architecture.
- They use **only the selectors and endpoints they have actually seen** in the code or the app.
  Nothing is guessed.

Every UI spec follows the same principles (`references/principles.md` in each E2E skill):

| #   | Principle                                                  |
| --- | ---------------------------------------------------------- |
| 1   | Test data lives outside the spec                           |
| 2   | Set up state through the API, not the UI                   |
| 3   | Every test is independent and cleans up after itself       |
| 4   | Never wait for a fixed time                                |
| 5   | Stable selectors, never invented                           |
| 6   | One behaviour per test                                     |
| 7   | Helpers live in the support layer                          |
| 8   | Assert on outcomes, not on the absence of a crash          |
| 9   | Stub the network only on purpose                           |
| 10  | Leave nothing behind                                       |

The API skills add their own principles. Every endpoint, field and status code has a source. Every
call goes through one HTTP layer. Filters must prove exclusion, sorting is compared with an expected
order, pagination is checked end to end, and permissions are tested from both sides.

**What the QA does**

1. Review the **plan preview** before any file is written. Every `[E2E]` or `[API]` case must be
   mapped to a test, or listed with the reason it was not automated.
2. Run the new specs locally, then open the PR. CI runs the suite, and the developers review it like
   any other code.

---

### Step 5 — Test execution and bugs

The QA executes the manual suite, and CI runs the automated suites. When a CI run goes red,
`test-failure-triage` works out why. When something fails because of the application and not
because of the test, `bug-report` turns it into a complete bug report.

**When CI is red, triage first**

```text
/qa:test-failure-triage ci
```

It reads the result files your runners already write (Playwright JSON, JUnit XML, Jest or Vitest
JSON, `go test -json`, .NET TRX), from a local run or from the run's GitHub Actions artifacts. It
groups the failures that share a cause, and compares runs to tell a new failure from a flaky test.
Then it reads the failing test, the requirement and the recent changes, and decides each group:
**app bug**, **test problem**, **environment** or **unknown**, with the evidence behind it. App bugs
go on to `bug-report`, one per group. Test problems go back to the test, with the exact fix. Use
`flaky` instead of `ci` to rank tests by stability over the last runs.

REQ-001's example triaged two red CI runs. They had one failure between them, the WCAG scan of My
loans, and it was an app bug: the "On time" badge's text is 4.47:1 against its background, under the
4.5:1 that WCAG 2.2 AA asks for ([triage
report](../examples/demo-app/docs/qa/reports/test-failure-triage-2026-12-30.html)).

**Then report the bug**

You can describe the problem in plain words or hand over the failing Cypress, Playwright, Selenium
or API test as evidence.

```text
/qa:bug-report the "On time" badge on My loans fails the WCAG contrast check in the Playwright axe scan
```

The skill produces:

- a **greppable title** built from tags, `[BUG][LAYER][MODULE][SUB-MODULE] Symptom`. It names the
  symptom, never the guessed cause;
- a **fixed-format body**: `STEPS TO REPRODUCE` · `EXPECTED RESULT` · `ACTUAL RESULT` ·
  `ENVIRONMENT` · `EVIDENCE`, then `SEVERITY`, `PRIORITY`, `REPRODUCIBILITY` and `NOTES`.

After you confirm, it files the bug in GitHub Issues, GitLab, Jira, Azure DevOps or Linear, through
an MCP server or a CLI. Without either, it hands you copy-paste text. It can also put the bug in the
active sprint and link a parent epic per environment, when your settings ask for it.

The REQ-001 example has a real one. The first CI run of the Playwright suite failed its
accessibility scan, and the skill wrote [this
report](../examples/demo-app/docs/qa/bugs/on-time-badge-contrast-bug.md): `[BUG][FRONT][LOANS] "On
time" badge on My loans fails WCAG 2.2 AA colour contrast (4.47:1)`.

**The life of a bug**

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Found: a test fails
    Found --> Filed: bug-report, preview then confirm
    Filed --> Fixing: a developer picks it up
    Fixing --> Retest: fix deployed
    Retest --> Closed: passes
    Retest --> Fixing: still fails, reopened
    Closed --> [*]

    classDef open fill:#7a2e14,stroke:#7a2e14,color:#ffffff
    classDef work fill:#3d348b,stroke:#3d348b,color:#ffffff
    classDef done fill:#0a5240,stroke:#0a5240,color:#ffffff
    class Found,Filed open
    class Fixing,Retest work
    class Closed done
```

**What the QA does**

- Before filing, check that it really is the application's fault. A flaky selector or stale test
  data is a test bug, and you fix it in the test. For a red CI run, `test-failure-triage` makes
  that check for every failure; review its decisions.
- Attach the evidence: a screenshot, a video, a trace, the failing test and its command.
- **Re-test in the environment where the bug was found.** Close it if it passes, reopen it if it
  doesn't.
- If no automated test would have caught it, decide whether one should, and add the case to the
  mindmap.

---

### Step 6 — Performance and accessibility

**When.** Run it when the mindmap's **Non-functional** branch has a performance or accessibility
item, before a release, or after a change that could slow a page or an endpoint down, or change what
a page shows. Performance is measured on two fronts, the APIs and the UI; accessibility is checked
in a browser.

#### APIs — `perf-locust` or `perf-k6`

```text
/qa:perf-locust load test of the catalog search on STAGING, 50 users, p95 under 500 ms
```

Use the tool your repo already has. Each skill echoes the plan back (environment, users or rate,
ramp, duration, endpoints, SLOs) and **asks before it runs anything**. If the repo has no load-test
script, the skill writes one. Each test type answers a different question:

| Type            | The question it answers                                  |
| --------------- | -------------------------------------------------------- |
| **Load**        | Does it hold the *expected* traffic within the SLOs?     |
| **Stress**      | Where does it break?                                     |
| **Spike**       | How does it react to a sudden surge?                     |
| **Soak**        | Does it degrade or leak over a long run?                 |
| **Scalability** | Does throughput grow in proportion to the load, or just the latency? |

The report gives percentiles, throughput, per-endpoint and error breakdowns, and a plain-language
diagnosis ([Locust](../examples/demo-app/docs/qa/reports/perf-locust-2026-12-14.html) and
[k6](../examples/demo-app/docs/qa/reports/perf-k6-2026-12-15.html) reports for REQ-001).

> ⚠️ **Shared environments are shared.** The skills never load a production or protected environment
> unless you name it, and they warn you before stress, spike, soak or scalability runs against an
> environment other people use. Agree with the team before you run one.

#### UI — `perf-ui`

```text
/qa:perf-ui the catalog page on DEV vs STAGING
```

It measures a page load or a full user flow in a **real browser**, through Chrome DevTools MCP,
Playwright MCP or Safari MCP, whichever the session has. It runs each target several times (5 by
default) and reports **medians** against budgets. The budgets default to the Core Web Vitals "good"
thresholds: LCP 2500 ms, INP 200 ms, CLS 0.1, FCP 1800 ms and TTFB 800 ms. It flags a cold first
run, splits flow time between the API and the browser, and can compare two environments. See the
[catalog page report](../examples/demo-app/docs/qa/reports/perf-ui-2026-12-14-catalog.html) for
REQ-001.

#### Accessibility — `a11y-audit`

```text
/qa:a11y-audit the catalog, a book's page, My loans and the sign-in page on STAGING --keyboard
```

It audits pages and UI states (a dialog open, a form showing errors) against WCAG 2.2 level A or
AA, in a **real browser**, through the same MCP servers as `perf-ui`. It runs automated checks in
the page (accessible names, contrast, ARIA, target size, focus), a reflow check at 320 px wide, an
optional **keyboard walk** with real Tab presses and, with Chrome, Lighthouse. The report ranks the
issues by impact, lists an issue repeated across pages once, maps each one to the WCAG success
criteria it breaks, and lists what a person still has to check, such as a session with a screen
reader. It never claims conformance. See the
[accessibility report](../examples/demo-app/docs/qa/reports/a11y-audit-2026-12-31.html) for
REQ-001's pages.

**What the QA does.** Agree the SLOs, budgets, pages and WCAG level **before** the run, not after
you have seen the results. Then read the verdict and share the HTML report. A failed budget or an
accessibility issue becomes a bug or a decision for the team, never a silent note. An issue the team
accepts for now goes into the settings as an exception, with a reason and an end date.

---

### Step 7 — Release readiness

**When.** Before you close a requirement, and before a release made of several.

```text
/qa:release-readiness REQ-001
/qa:release-readiness release 2.4 REQ-001 REQ-002
```

It checks the requirement against the QA Definition of Done in
[section 7](#7-definition-of-ready--done), using the evidence the other skills already left: the
mindmap, the automated results from CI and local runs, the manual results from your test-management
tool, the bugs in your tracker, and the performance and coverage reports. It traces **every mindmap
case** to the automated tests that prove it, or to its manual result. Each checklist item comes out
*met*, *not met*, *no evidence*, *not applicable* or *waived*, and the one-page report (HTML and
Markdown) ends with a traceability matrix. Missing evidence is shown as missing, never assumed met,
and the release decision stays with the stakeholder.

For REQ-001 the check came out **Not ready**: every [E2E] and [API] case is traced, all 59 traced
tests pass in CI, the tracker has no bug and performance passed, but 5 cases have no recorded
result, coverage is under its 80% bar, 8 open questions remain and no sign-off is recorded ([the
report](../examples/demo-app/docs/qa/req-001/req-001-readiness.html)).

**What the QA does.** Chase what is missing, not what is green: record the manual results, answer
the open questions, get the sign-off. Waive an item only with a reason the team agrees on. Then hand
the report to the stakeholder, who makes the call.

---

## 6. Anytime: the health of the suite

These skills are not tied to one requirement. They look at the whole suite and tell you where to
invest. A good rhythm is the end of each sprint and every release. Use the `diff` scope to check a
single branch before it merges.

```mermaid
flowchart LR
    COV["📊 <b>coverage-report</b><br/>How DEEP is the suite?"]
    RISK["⚖️ <b>risk-prioritization</b><br/>Which gaps matter FIRST?"]
    PYR["🔺 <b>test-pyramid</b><br/>Is the suite well SHAPED?"]
    PLAN(["🎯 Where to invest<br/>next sprint"])

    COV -- "gap list" --> RISK
    RISK --> PLAN
    PYR --> PLAN

    classDef skill fill:#3d348b,stroke:#3d348b,color:#ffffff
    classDef out fill:#0a5240,stroke:#0a5240,color:#ffffff
    class COV,RISK,PYR skill
    class PLAN out
```

| Question                          | Skill                 | What you get                                                                                                                                                                                                         | REQ-001 |
| --------------------------------- | --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| How much of the code is tested?   | `coverage-report`     | A manager summary with traffic lights, a **developer worklist** of the files to test next, and a technical appendix. Any stack, per package in a monorepo. Scopes: `repo`, a package, a `feature`, `diff`. `--static` works without running tests. | [Report](../examples/demo-app/docs/qa/reports/coverage-report-2026-12-14.html) |
| Which of those gaps matter first? | `risk-prioritization` | The same gaps ranked by **criticality, churn (git), blast radius and defect history (tracker)**, with a safety floor for untested irreversible operations. Two reports: one for managers, one for developers.       | [Manager](../examples/demo-app/docs/qa/reports/risk-prioritization-2026-12-14.html) · [Developer](../examples/demo-app/docs/qa/reports/risk-prioritization-2026-12-14-dev.html) |
| Is the suite the right shape?     | `test-pyramid`        | For each feature, how its tests are split between unit, API/integration and E2E. Each feature is labelled *healthy*, *inverted*, *hollow*, *top-heavy*, *diamond*, *redundant* or *untested*, with a rebalancing plan when the suite needs one. | [Report](../examples/demo-app/docs/qa/reports/test-pyramid-2026-12-15.html) |

> Coverage alone doesn't tell you where to invest. A file at 40 % that nobody changes can wait. A
> permission check at 0 % that changed last week cannot. That is why the risk ranking reads the
> coverage gaps and never replaces them.

### Explaining a business rule

```text
/qa:business-rule-slide <paste the rule, in any language>
```

It turns one business rule into a presentation-ready slide: entry points, numbered conditions and
colour-coded outcomes. Before drawing anything, it checks the rule for **ambiguity** and shows its
analysis for approval. The slide is 1280×720 HTML with PNG (2×) and SVG download, and its colours,
fonts and logo text come from `.qa-skills.yml`. It is especially useful in the stakeholder
walkthrough of [Step 1](#step-1--test-strategy-mindmap), where one picture of a complex rule saves
ten minutes of explanation. See [the borrowing rule on one
slide](../examples/demo-app/docs/qa/req-001/req-001-rule-slide.html).

---

## 7. Definition of Ready / Done

Keep your team's DoR and DoD wherever the team keeps its working agreements. The checklists below
are the **QA items** this process adds to them, and every item is something a skill produces or
checks. They are a starting point, so adapt them to your team.

**Definition of Ready**: a requirement is ready to be tested when:

- [ ] The requirement document exists, with prototypes when the requirement changes the UI.
- [ ] Its mindmap exists, was reviewed by the QA and went through the **internal review**.
- [ ] Every **open question** is answered, and the answers are in the mindmap.
- [ ] The stakeholder **signed off** the test cases.
- [ ] The acceptance criteria were agreed in refinement and published.

**Definition of Done**: a requirement is done, from a QA point of view, when:

- [ ] The test suite exists, and every case has a recorded result.
- [ ] Every `[E2E]` and `[API]` case is automated, or listed as not automated with a reason.
- [ ] The new specs pass locally and in CI.
- [ ] Every defect found is reported, and the blocking ones are fixed and **re-tested**.
- [ ] The performance SLOs and budgets were checked, if the mindmap has a non-functional item.
- [ ] Coverage did not drop below the threshold (`/qa:coverage-report diff`).

`/qa:release-readiness` checks both lists against the evidence and shows what is behind each item
([Step 7](#step-7--release-readiness)).

---

## 8. Teach the skills what you learn

The loop in [section 1](#1-ai-drafts-qa-owns) only pays off if corrections actually flow back.
**When the QA fixes the same thing twice, that fix belongs somewhere permanent:**

| The fix is about…                                                                | Put it in                                                       | Example                                                                     |
| -------------------------------------------------------------------------------- | --------------------------------------------------------------- | --------------------------------------------------------------------------- |
| A fact about **your project**: paths, environments, roles, modules, glossary     | `.qa-skills.yml` ([configuration.md](configuration.md))          | `SKU` must never be translated. The bug modules are `CATALOG` and `LOANS`.  |
| A convention of **your test code**                                               | Your repo's own docs, or its `CLAUDE.md`                        | Which helper seeds a loan. Where downloaded files are checked.              |
| How a skill should behave **for every team**                                     | The skill itself, through a pull request ([CONTRIBUTING.md](../CONTRIBUTING.md)), or your organization's copy | A clearer rule for when a case is `[E2E-COSTLY]` instead of `[E2E]`.        |

Three rules keep the skills healthy:

1. **Keep the skills project-agnostic.** No company, product, path, URL or ID inside a skill. Those
   go in `.qa-skills.yml`, which is what lets the same skill serve every team.
2. **A skill change ships with its guide.** Change the skill's `README.md` in the same pull request,
   and this document too when the change alters a step of the process.
3. **Fix the cause, not the symptom.** If a skill keeps getting something wrong, the instruction is
   missing or unclear. Make it explicit and explain *why*. A reason generalises better than a rule
   in capitals.

---

## 9. Make it yours

This document is generic on purpose. To adopt it, **copy it into your project** (for example as
`docs/qa-process.md`) and replace each generic term with your team's actual tools and links:

| In this document          | Means                                          | Fill in with, or configure in                                       |
| ------------------------- | ---------------------------------------------- | ------------------------------------------------------------------- |
| *Internal review*         | The team's review of the test cases            | Who attends, when it happens, and the name your team gives it       |
| *Stakeholder*             | Who answers open questions and signs off       | The product owner, client or business owner, and how sign-off is recorded |
| *Whiteboard*              | Where mindmaps are shared                      | Your Miro, Whimsical or XMind board link                            |
| *Tracker*                 | Where bugs are filed                           | `tracker` and `bug_report` in `.qa-skills.yml`                      |
| *Test-management tool*    | Where suites and cases live                    | `test_management` in `.qa-skills.yml`                               |
| *Environments*            | DEV, STAGING, CI…                              | `environments` in `.qa-skills.yml`                                  |
| *Artifacts folder*        | Where every generated file goes                | `paths.artifacts` (default `docs/qa`)                               |

`/qa:qa-setup` fills in most of these for you.

---

## 10. Command cheat sheet

| When you need to…                               | Run                                                          |
| ----------------------------------------------- | ------------------------------------------------------------ |
| Set up a repo for the skills                    | `/qa:qa-setup`                                               |
| Vet a third-party skill before adding it        | `/qa:skill-security-auditor <folder, archive or Git URL>`    |
| Plan the tests of a new requirement             | `/qa:test-strategy-mindmap <requirement file, ID or text>`   |
| Write the acceptance criteria                   | `/qa:acceptance-criteria <mindmap or requirement ID>`        |
| Create the manual test suite                    | `/qa:test-suite-export <mindmap or requirement ID> [suite name]` |
| Automate the UI cases                           | `/qa:e2e-playwright`, `/qa:e2e-cypress` or `/qa:e2e-selenium` `<mindmap or ACs>` |
| Automate the API cases                          | `/qa:api-playwright` or `/qa:api-cypress` `<mindmap, ACs or OpenAPI file>` |
| Find out why tests failed, or which are flaky   | `/qa:test-failure-triage [<results file or folder> \| ci [<run>] \| flaky]` |
| Report a bug                                    | `/qa:bug-report <what happened, or the failing test>`        |
| Load-test the API                               | `/qa:perf-locust` or `/qa:perf-k6` `<type, environment, endpoints, SLOs>` |
| Time a page or a flow in a browser              | `/qa:perf-ui <page or flow> [vs <second target>]`            |
| Audit pages for accessibility                   | `/qa:a11y-audit <page, URL or flow> [on <environment>] [--keyboard]` |
| Check a requirement or a release against the DoD | `/qa:release-readiness <requirement ID> \| release <name> <requirement IDs>` |
| See coverage against thresholds                 | `/qa:coverage-report [repo \| <package> \| feature <id> \| diff] [--static]` |
| Rank coverage gaps by risk                      | `/qa:risk-prioritization`                                    |
| Check the test pyramid of each feature          | `/qa:test-pyramid [repo \| <feature> \| diff]`               |
| Turn a business rule into a slide               | `/qa:business-rule-slide <rule>`                             |

Each skill's own `README.md` has the full guide, with examples and troubleshooting.
