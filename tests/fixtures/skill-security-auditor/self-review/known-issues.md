# Known issues (test data)

Synthetic entries for the self-review tests. They describe a fictional `frobnicate(` call.

## Format

```text
## KI-900: Inside a code block, so never read as an entry
- Check: TX-01
- Kind: false-positive
- Status: open
- Example: Not an entry.
- Proposal: Not an entry.
```

## KI-001: Toy call reported in Markdown prose
- Check: TX-01
- Kind: false-positive
- Status: open
- Example: A sentence that only names the fictional call was reported
  as if the skill made it.
- Proposal: Report the toy pattern as ATTENTION in Markdown prose.

## KI-002: Toy call missed in a data file
- Check: TF-01
- Kind: false-negative
- Status: open
- Example: The fictional call inside a JSON value was not reported.
- Proposal: Add the data context to the toy pattern.

## KI-003: Toy call missed after a line break
- Check: TX-01
- Kind: false-negative
- Status: fixed in 1.0.0
- Example: The fictional call split over two lines was not reported.
- Proposal: Scan the joined line as well.

## KI-004: Entry with an invalid kind and no proposal
- Check: TX-02
- Kind: maybe
- Status: open
- Example: Fields that do not follow the format.

## KI-005: Entry about a check that does not exist
- Check: ZZ-99
- Kind: false-positive
- Status: open
- Example: A check ID that is not in the catalogue.
- Proposal: Point the entry at an existing check.

## KI-6 heading without the colon format

## KI-000: Example entry, not a real issue
- Check: XX-00
- Kind: false-positive
- Status: open
- Example: The example entry of the real file.
- Proposal: Nothing to change.
