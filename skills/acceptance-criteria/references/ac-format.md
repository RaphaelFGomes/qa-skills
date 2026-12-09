# Acceptance criteria file format — the contract

This file defines `<slug>-acceptance-criteria.md`. It is a contract: `scripts/render_plain_text.py`
validates it and derives `<slug>-acceptance-criteria.txt` from it, and other skills (the E2E and API
skills, `test-suite-export`) read it. Every AC is a `gherkin` code block, so the scenarios can be
pasted into a `.feature` file as they are.

## Layout

````markdown
# <ID> - <Title> — Acceptance criteria

- Source mindmap: `<path of the mindmap>`
- Requirement: `<path of the requirement, or "not provided">`

## <Area>

### AC 1. <Scenario title>

```gherkin
@<layer>
Scenario: <Scenario title>
  Given <context>
  When <action or event>
  Then <observable outcome>
  And <another outcome>
```

### AC 2. <Scenario title>

```gherkin
@<layer>
Scenario Outline: <Scenario title, may use <column>>
  Given <context with <column>>
  When <action>
  Then <outcome with <column>>

  Examples:
    | column | other column |
    | value  | value        |
```

## Open questions

1. <question still open>
````

## Rules

### Document

- **Title**: the first line, `# <mindmap root> — Acceptance criteria`. The mindmap root is
  `<ID> - <Title>`, or the title alone when the requirement has no ID.
- **Metadata**: optional `- <Label>: <value>` lines between the title and the first section. Use
  `Source mindmap`, `Requirement` and, when given, `Prototype`. Paths go in backticks.
- **Sections**: `## <name>`, in this order:
  1. one per Happy path area, in mindmap order, named exactly like the area;
  2. Edge cases that the mindmap grouped under the same area name join that area's section, after
     its happy-path ACs. Edge cases under an area that has no happy-path section get their own
     `## <Area>` section after the others;
  3. `## Edge cases` for edge cases listed directly under the branch;
  4. `## Non-functional` when the branch has cases;
  5. `## Open questions` last, only when questions are still open: numbered `1. `, `2. `, …
- No other content: no prose paragraphs, no tables outside code blocks, no notes. Anything the
  reader needs belongs in a scenario or an open question.

### Each AC

- A heading `### AC <n>. <title>`, then one ```` ```gherkin ```` block.
- **Numbering** is continuous across the document (`AC 1` … `AC n`), in document order. Never
  restart per section.
- **The heading title and the scenario name are identical.** The script checks it.
- Inside the block, in order:
  1. one tag line: the layer tag (`@e2e`, `@api`, `@e2e-costly`, `@unit` or `@manual`), plus any
     tag the user asked for (`@smoke`). Omit the line only for untagged mindmaps;
  2. `Scenario: <title>`, or `Scenario Outline: <title>` when it has Examples;
  3. steps, indented two spaces, each starting with `Given`, `When`, `Then`, `And` or `But`;
  4. for an outline, a blank line, `  Examples:` and the table, indented four spaces: a header row
     and at least one data row.
- Every `<placeholder>` in an outline's title or steps is an Examples column, and every column is
  used.
- Data tables and doc strings (`"""`) under a step are allowed when a step really needs them.
- **Not allowed** in the block: Gherkin comments (`#`), the `*` step keyword, more than one
  scenario, `Background`, `Rule`, `Feature`. Each AC must read on its own.
- **Values**: quote exact UI texts, messages, codes and amounts in double quotes (`"$72.00"`,
  `"COUPON_EXPIRED"`). No Markdown inside the block: no backticks, no `**`, no `|` except in
  tables.

### Saved file

- No `<!-- REVIEW -->` markers: they belong in the preview only.
- A single trailing newline.

## The plain-text copy

The script writes `<slug>-acceptance-criteria.txt` next to the `.md`. It holds the same ACs with
zero Markdown syntax, so it pastes cleanly into wikis, tickets and documents that do not render
Markdown. How each part is transformed is in [plain-text-fallback.md](plain-text-fallback.md); the
example below shows the result.

## Example

Input: the `Scenarios` and `Open questions` branches of a mindmap (the other branches are
omitted here; `Test data` said that `SAVE10` gives 10% off and is active).

```
CHK-210 - Apply discount coupons at checkout
	Scenarios
		Happy path
			Cart page
				[E2E] Verify a shopper can apply a valid coupon from the cart
					Expected results:
						1- The order summary shows the line 'Coupon SAVE10: -$8.00';
						2- The order total changes from $80.00 to $72.00.
				[E2E] Verify a shopper can remove an applied coupon
					Expected results:
						1- The coupon line disappears from the order summary;
						2- The order total returns to $80.00.
			Coupons API
				[API] Verify a percentage coupon applies to the subtotal before shipping
					Expected results:
						1- Applying SAVE10 to an $80.00 subtotal with $5.00 shipping returns a discount of 8.00;
						2- The returned total is 77.00.
		Edge cases
			[API] Verify coupons that cannot be used are rejected with the reason
				Expected results:
					1- An expired coupon returns 422 with error code COUPON_EXPIRED;
					2- A coupon the shopper already used returns 422 with error code COUPON_USED;
					3- A coupon for orders over $100.00 applied to an $80.00 cart returns 422 with error code MIN_SUBTOTAL_NOT_MET.
			[E2E-COSTLY] Verify the total is unchanged when the shopper closes the coupon field without applying
				Expected results:
					1- The order total stays $80.00.
			[UNIT] Verify the coupon input trims spaces and uppercases the code
				Expected results:
					1- ' save10 ' is sent as 'SAVE10'.
			[UNIT] Verify the CouponBadge component renders the applied variant when the applied prop is true
				Expected results:
					1- The badge has the applied style.
			[MANUAL] Verify the order confirmation email shows the coupon
				Expected results:
					1- The email shows the coupon code and the discount amount next to the subtotal.
		Non-functional
			[API] Verify coupon attempts are rate limited per shopper
				Expected results:
					1- The 11th attempt within 10 minutes returns 429.
	Open questions
		1- Can a coupon be combined with a gift card?
```

The second `[UNIT]` case is left out: it names a component and a prop, not behaviour a user or an
API client can observe. The preview lists it under "Left out".

Output, `chk-210-acceptance-criteria.md`:

````markdown
# CHK-210 - Apply discount coupons at checkout — Acceptance criteria

- Source mindmap: `docs/qa/chk-210/chk-210-mindmap.txt`
- Requirement: `docs/requirements/chk-210-coupons.md`

## Cart page

### AC 1. A valid coupon reduces the order total

```gherkin
@e2e
Scenario: A valid coupon reduces the order total
  Given a shopper has a cart with a subtotal of "$80.00"
  And the coupon "SAVE10" gives 10% off
  When the shopper applies the coupon "SAVE10"
  Then the order summary shows the line "Coupon SAVE10: -$8.00"
  And the order total is "$72.00"
```

### AC 2. Removing a coupon restores the order total

```gherkin
@e2e
Scenario: Removing a coupon restores the order total
  Given a shopper has applied the coupon "SAVE10" to a cart with a subtotal of "$80.00"
  When the shopper removes the coupon
  Then the order summary no longer shows the coupon line
  And the order total is "$80.00"
```

## Coupons API

### AC 3. A percentage coupon applies to the subtotal before shipping

```gherkin
@api
Scenario: A percentage coupon applies to the subtotal before shipping
  Given a cart with a subtotal of "$80.00" and shipping of "$5.00"
  And the coupon "SAVE10" gives 10% off
  When the shopper applies the coupon "SAVE10"
  Then the discount is "8.00"
  And the order total is "77.00"
```

## Edge cases

### AC 4. A coupon that cannot be used is rejected with the reason

```gherkin
@api
Scenario Outline: A coupon that cannot be used is rejected with the reason
  Given a shopper has a cart with a subtotal of "$80.00"
  And the shopper has a coupon that is <coupon state>
  When the shopper applies the coupon
  Then the coupon is rejected with status 422 and error code "<error code>"

  Examples:
    | coupon state                      | error code           |
    | expired                           | COUPON_EXPIRED       |
    | already used by the shopper       | COUPON_USED          |
    | only valid on orders over $100.00 | MIN_SUBTOTAL_NOT_MET |
```

### AC 5. Closing the coupon field without applying leaves the total unchanged

```gherkin
@e2e-costly
Scenario: Closing the coupon field without applying leaves the total unchanged
  Given a shopper has a cart with a subtotal of "$80.00"
  When the shopper types a coupon code and closes the coupon field without applying it
  Then the order total is still "$80.00"
```

### AC 6. Coupon codes ignore case and surrounding spaces

```gherkin
@unit
Scenario: Coupon codes ignore case and surrounding spaces
  Given the coupon "SAVE10" gives 10% off
  When the shopper enters the coupon code " save10 "
  Then the coupon "SAVE10" is applied
```

### AC 7. The order confirmation email shows the applied coupon

```gherkin
@manual
Scenario: The order confirmation email shows the applied coupon
  Given a shopper placed an order with the coupon "SAVE10" applied
  When the order confirmation email arrives
  Then the email shows the coupon code "SAVE10" next to the subtotal
  And the email shows the discount amount next to the subtotal
```

## Non-functional

### AC 8. Coupon attempts are rate limited per shopper

```gherkin
@api
Scenario: Coupon attempts are rate limited per shopper
  Given a shopper has made 10 coupon attempts in the last 10 minutes
  When the shopper makes another coupon attempt
  Then the attempt is refused with status 429
```

## Open questions

1. Can a coupon be combined with a gift card?
````

Plain-text copy generated by the script, `chk-210-acceptance-criteria.txt` (first section and the
outline only):

```
CHK-210 - APPLY DISCOUNT COUPONS AT CHECKOUT — ACCEPTANCE CRITERIA

Source mindmap: docs/qa/chk-210/chk-210-mindmap.txt
Requirement: docs/requirements/chk-210-coupons.md


CART PAGE

AC 1. A valid coupon reduces the order total
Tags: @e2e

  Given a shopper has a cart with a subtotal of "$80.00"
  And the coupon "SAVE10" gives 10% off
  When the shopper applies the coupon "SAVE10"
  Then the order summary shows the line "Coupon SAVE10: -$8.00"
  And the order total is "$72.00"


AC 2. Removing a coupon restores the order total
Tags: @e2e

  Given a shopper has applied the coupon "SAVE10" to a cart with a subtotal of "$80.00"
  When the shopper removes the coupon
  Then the order summary no longer shows the coupon line
  And the order total is "$80.00"


EDGE CASES

AC 4. A coupon that cannot be used is rejected with the reason
Tags: @api

  Given a shopper has a cart with a subtotal of "$80.00"
  And the shopper has a coupon that is <coupon state>
  When the shopper applies the coupon
  Then the coupon is rejected with status 422 and error code "<error code>"

  Examples:
    coupon state: expired; error code: COUPON_EXPIRED
    coupon state: already used by the shopper; error code: COUPON_USED
    coupon state: only valid on orders over $100.00; error code: MIN_SUBTOTAL_NOT_MET
```
