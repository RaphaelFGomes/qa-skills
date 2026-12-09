# Writing the steps

Most mindmaps have titles and expected results but no steps. The steps are the only part of the
export that you write, so they are where invention creeps in. Keep to what the sources support.

## Sources, in order

1. **Steps in the mindmap.** Keep them verbatim.
2. **The requirement, acceptance criteria, prototype or notes** the user points to, for the
   names of pages, fields, buttons and messages.
3. **The repo**: existing E2E or API specs and page objects for the same feature (Glob and Grep
   under `e2e.specs_dir` and `api.specs_dir`) show how the product is driven and what it is
   called.
4. **The case itself**: its title, expected results and test data.

If none of these name something, do not make it up. Write the step in generic terms and flag it
with `<!-- REVIEW -->`, or ask.

## Shape of a step

- One concrete action per step, imperative, present tense: `Open the Forgot password page`.
- Numbered by the output format, so the strings in the file carry no numbers.
- Start from a known state. The first step names the role (`roles.default` or the role the case
  needs) and the environment where the case needs one: `Log in as a shopper`.
- Quote exact UI texts and values as the mindmap or requirement gives them; write buttons in
  square brackets: `Click [Apply]`.
- Name test data the way the mindmap's `Test data` branch does (`the locked user`), never with a
  real credential. Passwords, tokens and keys never appear in steps.
- The last step triggers the behaviour. The checks live in the expected results, so do not
  repeat them as steps ("Verify that ..."), unless one step needs its own check; then use the
  `{"action", "expected"}` form for that step and keep the rest as strings.

## By tag

| Tag | Steps |
|---|---|
| `[E2E]`, `[E2E-COSTLY]` | What a person does in the UI, from the first state to the trigger |
| `[API]` | The request to send (method, path, the fields that matter), the state it needs (a token that is expired, an existing record), and how to read the result. Method and path only when the mindmap or requirement gives them. No credentials: say `authenticate as the locked user`. |
| `[MANUAL]` | What the tester must set up and look at, including where to look (a real inbox, a device, an email client) |
| `[UNIT]` | The input to give and the function or component to call. Usually not exported (see the skill) |

## Examples

Case: `Verify a token expires 30 minutes after it is issued` (`[API]`)

```json
"steps": [
  "Request a password reset for the active user and keep the token",
  "Confirm the reset with the token 29 minutes after it was issued",
  "Confirm the reset with the same kind of token 31 minutes after it was issued"
]
```

Case: `Verify the reset email renders correctly in common email clients` (`[MANUAL]`)

```json
"steps": [
  "Request a password reset for the active user",
  "Open the email in Gmail, Outlook and Apple Mail",
  "Look at the logo, the link button and the expiry notice"
]
```

## Review

Steps you could not trace to a source are flagged in the preview. When the user confirms the
preview, the markers are removed from the file by editing the steps, never left in: `render`
refuses a file that still has one.
