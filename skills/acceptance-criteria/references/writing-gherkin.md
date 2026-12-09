# Writing the acceptance criteria

How to turn mindmap cases into scenarios. The file layout is in [ac-format.md](ac-format.md).

## Contents

- [Reading the mindmap](#reading-the-mindmap)
- [Which cases become ACs](#which-cases-become-acs)
- [From a case to a scenario](#from-a-case-to-a-scenario)
- [Scenario or Scenario Outline](#scenario-or-scenario-outline)
- [Style](#style)
- [Mindmap, requirement and prototype disagree](#mindmap-requirement-and-prototype-disagree)

## Reading the mindmap

Prefer the `.txt`, then the `.mm`, then the `.html`, then an image or PDF.

| Format | How to read it |
|---|---|
| `.txt` | One tab per level. The root is `<ID> - <Title>`. A case is a node that starts with a tag in brackets and has an `Expected results:` child whose children are the numbered outcomes. |
| `.mm` | Freeplane XML: the same tree, one `<node TEXT="…">` per line of the text. Tags stay in `TEXT`. Unescape `&amp;`, `&lt;`, `&gt;`, `&quot;`. |
| `.html` | The tree is the JSON after `const DATA =` in the page. Tags are removed from `name` and stored in `category` (`e2e`, `api`, `e2e-costly`, `unit`, `manual`). |
| Image or PDF | Read the tree visually. Any text you cannot read with certainty gets `<!-- REVIEW -->`. |

Branch names are matched case-insensitively. Older mindmaps use other names; read them as:

| Older name | Current name |
|---|---|
| `Outlines` | `Edge cases` |
| `Data mass` | `Test data` |
| `Environment` | `Environments` |
| `Non function requirements`, `Non-functional requirements` | `Non-functional` |

What each branch is for here:

| Branch | Use |
|---|---|
| `Scenarios` → `Happy path`, `Edge cases`, `Non-functional` | The cases. Each kept case becomes one AC. |
| `Test data` | The data states that make a `Given` concrete ("a member with 4 active loans"). |
| `Open questions` | Carried into the `## Open questions` section, minus any the user answers during the review. |
| `Strategy`, `Risks`, `Environments` | Not part of the ACs. |

A mindmap without tags (older ones may have none): every node with an `Expected results:` child
is a case. Include them all, without layer tags, and say so in the preview.

## Which cases become ACs

An acceptance criterion states behaviour that must hold, whatever layer will test it. So the tag
does not decide whether a case is in; it travels with the scenario as a Gherkin tag. BDD runners,
the E2E and API skills and test-management tools can then pick, or skip, scenarios by layer.

| Mindmap tag | In the ACs? | Gherkin tag |
|---|---|---|
| `[E2E]` | Yes | `@e2e` |
| `[API]` | Yes | `@api` |
| `[E2E-COSTLY]` | Yes. It is still accepted behaviour; the tag records that it is not worth automating through the UI. | `@e2e-costly` |
| `[MANUAL]` | Yes. Someone still has to accept it. The tag tells runners and automation skills to leave it to a person. | `@manual` |
| `[UNIT]` | Only when the case states a rule a user or an API client can observe: a calculation, a validation rule, a format. Rewrite it in those terms and mark the rewrite `<!-- REVIEW -->` in the preview. Leave it out when it only makes sense in code terms (a component, a prop, a function name, internal state) and list it under "Left out". | `@unit` |
| Untagged | Yes | none |

Never merge, split or drop a case silently. Every case is either an AC or a line under "Left out"
with the reason. The only planned merges are Scenario Outlines (below), and they keep one Examples
row per expected result.

## From a case to a scenario

| Mindmap | Scenario |
|---|---|
| The case title, without the tag and without a leading `Verify` / `Verify that` | The scenario title: the behaviour as a statement. `[E2E] Verify a shopper can remove an applied coupon` → `Removing a coupon restores the order total`. |
| The area, the condition in the title ("when the email is not registered"), the `Test data` branch, the requirement | `Given`: the starting state |
| The action the title names | `When`: one action or event |
| Each numbered item under `Expected results:` | One `Then` (the first) or `And` (the rest), in order |

- **Given** describes state, not the steps to reach it: `Given a member has 4 active loans`, not
  `Given the member borrows 4 books`. Name the actor with the role the requirement uses. If it
  names none, use `roles.default`; if that is unset, write `the user` and flag the first one
  `<!-- REVIEW -->`.
- **When** is one action or event in domain words: `When the member borrows a book`. Two actions
  that only make sense together are fine (`When the shopper types a code and closes the coupon
  field`); two behaviours are two scenarios.
- **Then** is observable: a value, a message, a state, a record, a status code. Keep every value
  the expected result names, exactly: amounts, codes, quoted UI texts. Do not add outcomes the
  mindmap does not list, even obvious ones.
- **But** is fine for a negative outcome that follows a positive one: `But no email is sent`.
- For `[API]` cases, keep status and error codes when the mindmap lists them (they are the
  contract), but describe the action in domain words: `When the shopper applies the coupon`, not
  `When POST /cart/coupons is called`. Method and path belong in the tests.

## Scenario or Scenario Outline

A case is **parameterized** when its expected results apply the same check to different inputs:
one item per input, value, role or state. Make it a `Scenario Outline`:

1. Write the steps once, with a `<placeholder>` for each part that varies.
2. Each expected-results item becomes one Examples row. Columns are named in plain words
   (`coupon state`, `error code`), never `param1`.
3. Take row values only from the mindmap and the requirement. If a row needs a value neither gives
   (a concrete code, an amount), describe the state instead ("expired"), or flag it
   `<!-- REVIEW -->`.

This happens most in `Edge cases`, but applies to any branch. A case whose expected results are
several outcomes of one action ("the line disappears; the total returns to $80.00") is a plain
`Scenario` with several `Then`/`And` steps.

When two or more sibling cases differ only in data, keep them as separate ACs, and suggest merging
them into one outline in the preview. Merge only if the user agrees.

## Style

- **Declarative, not imperative.** Say what happens, not how to click it.

  ```gherkin
  # Imperative: avoid
  When the shopper clicks the "Coupon" link
  And types "SAVE10" in the "code" field
  And clicks "Apply"

  # Declarative: use
  When the shopper applies the coupon "SAVE10"
  ```

- **One behaviour per scenario.** A `When` after a `Then` means two behaviours: split them.
- **Present tense, third person**: `the order total is "$72.00"`, not `should be` and not `I see`.
- **Domain language**: the requirement's terms for things, states and roles. Glossary terms
  (`project.glossary`) stay exactly as written: never translated, expanded or re-cased.
- **No test mechanics**: no selectors, URLs, waits, retries, test ids, database tables.
- **Short**: three to six steps is typical. More than eight usually means more than one behaviour.
- **Quotes**: exact texts, codes and amounts in double quotes. Do not quote ordinary words.
- **English**, whatever the language of the sources.

## Mindmap, requirement and prototype disagree

- The **mindmap** decides scope and decomposition: which ACs exist, in which order.
- The **requirement** decides wording and exact values: state names, messages, limits.
- A **prototype** can supply exact UI texts the requirement lacks.
- Every disagreement goes into "Needs your review" in the preview, with both versions.
