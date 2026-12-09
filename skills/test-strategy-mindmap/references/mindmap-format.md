# Mindmap format — the contract

This file defines the text format of a QA mindmap. It is a contract: downstream skills
(`acceptance-criteria`, `e2e-cypress`, `e2e-playwright`, `e2e-selenium`, `api-cypress`,
`api-playwright`, `test-suite-export`) parse it, and `scripts/render_mindmap.py` validates and
renders it. Change it only with a version note in the repo `CHANGELOG.md`.

## Layout

```
<ID> - <Title>
	Strategy
	Risks
	Test data
	Environments
	Scenarios
		Happy path
			<Area>
				[TAG] <Test case title>
					Expected results:
						1- <observable outcome>;
						2- <observable outcome>.
		Edge cases
			[TAG] <Test case title>
				Expected results:
					1- ...
		Non-functional
			N/A
	Open questions
		1- <question for the product owner>
```

- **Top-level branches** (in this order): `Strategy`, `Risks`, `Test data`, `Environments`,
  `Scenarios`, and `Open questions` only when at least one question is still open.
- **`Scenarios`** children (in this order): `Happy path`, `Edge cases`, `Non-functional`.
- **`<Area>`** groups Happy path cases by the product's natural unit: a page, screen, endpoint,
  job, CLI command, or module. Use the names the requirement uses. Edge cases may be grouped by
  area as well when there are many; otherwise list them directly.
- Branch names are matched case-insensitively by parsers. Older names are accepted when parsing
  but are never emitted: `Data mass` → `Test data`, `Environment` → `Environments`,
  `Outlines` → `Edge cases`, `Non function requirements` → `Non-functional`.

## Root node

`<ID> - <Title>`, where `<ID>` is the identifier the team already uses (`REQ-011`, `PROJ-123`,
`#482`, `US-7`). If the requirement has no identifier, ask for one; if there is none, use the title
alone. Never invent an ID.

## Test cases

A test case is a node that starts with a classification tag and has exactly one child,
`Expected results:`, whose children are numbered outcomes.

### Classification tags

Tag each case by the **cheapest layer that can prove the behaviour with confidence**.

| Tag            | Colour | Use when |
|----------------|--------|----------|
| `[E2E]`        | green  | The behaviour is only observable through the UI: rendering, navigation, UI state, interaction flows, UI-driven validation messages. |
| `[API]`        | blue   | The behaviour is fully observable in an API response, data state, event, or file produced by a service, with no UI logic involved: business-rule calculations, permissions enforced server-side, contracts, filters, sorting, pagination, persistence. |
| `[E2E-COSTLY]` | amber  | Automatable through the UI, but the cost outweighs the value: the expected result is "nothing happens", it needs heavy or slow setup, or it duplicates an `[API]` case for little gain. |
| `[UNIT]`       | purple | Pure logic inside one component or function: a formatter, a validator, a component prop state. |
| `[MANUAL]`     | black  | Needs human judgment or verification that automation cannot do reliably: visual layout, content of an email in a real inbox, third-party UI, physical devices, exploratory checks. |

Rules:

- One tag per test case, at the start of the title, followed by one space.
- Never tag `Expected results:` nodes, areas, or branch nodes.
- A behaviour that has a UI part and a server rule usually splits into two cases: an `[API]` case
  for the rule (all its combinations) and one `[E2E]` case proving the UI shows the result.
- When unsure between two tags, pick the more expensive one (`[E2E]` over `[API]`) and add a
  `<!-- REVIEW -->` note in the preview. Do not write the marker into the saved file.

### Titles

- Start with a verb and name one behaviour: `Verify the reset link expires after 30 minutes`.
- Include the condition when it distinguishes the case: `... when the email is not registered`.
- Use the product's own terms (from the requirement and the glossary). Do not translate or expand
  glossary terms or acronyms.

### Expected results

- Numbered `1- `, `2- `, …; every item ends with `;` except the last, which ends with `.`.
- Each item is observable and specific: a value, a message text, a state, a status code, a
  record. Never "works correctly" or "is displayed properly".
- Quote exact UI texts and messages when the source gives them: `'Link expired' message is shown`.

## Formatting rules

1. One tab per level. Never spaces. Write real tab characters, not `\t`.
2. One line per node. No line breaks inside a node.
3. No blank lines anywhere (Miro and other tools treat them as a break).
4. English only.
5. No Markdown inside nodes (no `**`, no backticks, no links).
6. No `<!-- REVIEW -->` markers in the saved file — they belong in the preview only.

## Example

```
AUTH-042 - Password reset via email link
	Strategy
		1- Cover the reset rules (token expiry, single use, rate limit) with API tests;
		2- Cover the user-facing flow (request form, email link, new password form) with Playwright E2E tests;
		3- Re-run the existing login and session E2E suites to catch regressions in authentication.
	Risks
		1- Reset tokens that do not expire or can be reused would allow account takeover;
		2- Changing the password must invalidate existing sessions, which touches the shared session store.
	Test data
		1- One active user with a verified email, one locked user, one unverified user;
		2- A reset token that is valid, one that is expired (older than 30 minutes) and one already used.
	Environments
		DEV
		STAGING
	Scenarios
		Happy path
			Forgot password page
				[E2E] Verify a registered user can request a reset link from the Forgot password page
					Expected results:
						1- Submitting a registered email shows 'Check your inbox for a reset link';
						2- The submit button is disabled until a valid email format is typed.
			Reset password API
				[API] Verify a valid token lets the user set a new password
					Expected results:
						1- POST /password-reset/confirm with a valid token and a compliant password returns 204;
						2- The user can authenticate with the new password and not with the old one;
						3- All existing sessions for the user are revoked.
				[API] Verify a token expires 30 minutes after it is issued
					Expected results:
						1- A token used at 29 minutes is accepted;
						2- A token used at 31 minutes returns 410 with error code TOKEN_EXPIRED.
		Edge cases
			[API] Verify the same response is returned for unregistered emails
				Expected results:
					1- Requesting a reset for an unknown email returns 202, exactly like a registered one;
					2- No email is sent.
			[E2E-COSTLY] Verify nothing changes when the user closes the reset page without submitting
				Expected results:
					1- The old password still works.
			[MANUAL] Verify the reset email renders correctly in common email clients
				Expected results:
					1- Logo, link button and expiry notice are visible in Gmail, Outlook and Apple Mail.
		Non-functional
			[API] Verify reset requests are rate limited per email
				Expected results:
					1- The 6th request within 15 minutes for the same email returns 429.
	Open questions
		1- Should a locked account be able to reset its password, or must it be unlocked by support first?
```
