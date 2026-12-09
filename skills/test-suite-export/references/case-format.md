# The cases file

`scripts/mindmap_to_cases.py` reads a mindmap and writes a **cases file**: JSON, one entry per test
case. You add the steps, then the same script turns it into CSV, Markdown or an API payload.
Everything after the extraction depends on this file, so it is a contract.

## Contents

- [Layout](#layout)
- [Fields](#fields)
- [Reading the mindmap formats](#reading-the-mindmap-formats)
- [Output files](#output-files)
- [Without Python](#without-python)

## Layout

```json
{
  "version": 1,
  "source": "auth-042-mindmap.txt",
  "suite": {
    "id": "AUTH-042",
    "title": "Password reset via email link",
    "name": "AUTH-042 - Password reset via email link",
    "prefix": "",
    "slug": "auth-042",
    "labels": ["auth"],
    "environments": [{"name": "DEV"}, {"name": "STAGING", "url": "https://staging.example.com"}],
    "test_data": ["One active user with a verified email, one locked user, one unverified user"],
    "open_questions": ["Should a locked account be able to reset its password?"]
  },
  "cases": [
    {
      "seq": 1,
      "tag": "E2E",
      "title": "Verify a registered user can request a reset link from the Forgot password page",
      "group": "Happy path",
      "area": "Forgot password page",
      "data": [],
      "steps": [
        "Open the Forgot password page",
        {"action": "Submit a registered email", "expected": "The confirmation message is shown"}
      ],
      "expected": ["Submitting a registered email shows 'Check your inbox for a reset link'"]
    }
  ]
}
```

## Fields

| Field | Filled by | Meaning |
|---|---|---|
| `suite.id`, `suite.title` | extract | The mindmap root `<ID> - <Title>`; an ID must contain a digit. No ID: `id` is empty and the title is the whole root text. Never invented. |
| `suite.name` | extract (`--name` overrides) | The suite's name before the prefix |
| `suite.prefix` | `--prefix` or `test_management.suite_prefix` | Text put before the name in the tool |
| `suite.slug` | extract | Lowercase ID, else kebab-case title. Used in file names |
| `suite.labels` | `--labels` or `test_management.labels` | Applied to the suite and every case |
| `suite.environments[].name` | extract | From the `Environments` branch |
| `suite.environments[].url` | you, from `environments[]` | Only when a name matches a configured environment; never guessed |
| `suite.test_data`, `suite.open_questions` | extract | From the `Test data` and `Open questions` branches, numbering stripped |
| `cases[].seq` | extract | Position in the export, from 1 |
| `cases[].tag` | extract | `E2E`, `API`, `E2E-COSTLY`, `UNIT`, `MANUAL`, or empty for an untagged (older) mindmap |
| `cases[].title` | extract | The case title without its tag |
| `cases[].group`, `area` | extract | `Happy path`, `Edge cases` or `Non-functional`, and the area names below it joined with ` > ` |
| `cases[].data` | extract | The case's own test data, if the mindmap has any (older mindmaps do) |
| `cases[].steps` | the mindmap if it has them, else you | Strings, or `{"action", "expected"}` objects when a step has its own check |
| `cases[].expected` | extract | The numbered outcomes without the numbers or the closing `;` or `.` |

Rules the script enforces on `render`:

- every case has a title, and a known tag or none;
- a string anywhere in the file containing `<!-- REVIEW` is an error: markers belong in the
  preview only;
- with `--require-steps` (and always for `qase` and `azure`) every case needs steps;
- warnings, not errors: a case without expected results, a case without steps, a duplicate title.

## Reading the mindmap formats

| Format | How |
|---|---|
| `.txt` | Preferred. `extract` reads it. |
| `.mm` | Freeplane XML. `extract` reads it; the tags stay in the node text. |
| `.html` | The page from `test-strategy-mindmap`. `extract` reads the JSON after `const DATA =`; the tag is in `category`. |
| Image or PDF | `extract` refuses (exit 2). Read the image yourself with Read, write the cases file by hand following the layout above, flag every title or outcome you could not read with certainty in the preview, then run `render`. |

Older mindmaps are read as they are: `Data mass` is `Test data`, `Environment` is `Environments`,
`Outlines` is `Edge cases`, `Non function requirements` is `Non-functional`. A case without a tag
is any node with an `Expected results:` child; it exports with an empty Type column.

## Output files

`render --out-dir DIR` writes, next to each other, with the suite slug as the prefix:

| `--format` | File | Use |
|---|---|---|
| always | `<slug>-test-cases.json` | The cases file with the steps added: the source of the other files |
| `csv` | `<slug>-test-cases.csv` | Any tool's CSV importer, or a spreadsheet |
| `md` | `<slug>-test-cases.md` | Pasting into a wiki, a ticket or a pull request |
| `qase` | `<slug>-qase-cases.json` | The body for Qase's bulk case endpoint |
| `azure` | `<slug>-azure-cases.json` | Titles and `steps` strings for the Azure DevOps MCP test-case tool |

`--suffix v2` inserts `-v2` after the slug. Existing files are never replaced unless `--overwrite`
is given.

CSV columns, one row per test case: `Suite`, `Section`, `Area`, `Title`, `Type` (the tag),
`Layer`, `Preconditions`, `Steps` (numbered, one per line, in one cell), `Expected result`
(numbered, in one cell), `Labels` (comma-separated). UTF-8, `\n` inside cells. A cell that starts
with `=`, `+`, `-` or `@` gets a leading `'` so spreadsheets do not run it as a formula.

## Without Python

If Python 3 is not available, or the script cannot be found, build the same result by hand and
tell the user you did:

1. Read the mindmap and list every node that starts with a tag and has an `Expected results:` child.
2. For each, take the title (without the tag), the tag, the area (the Happy path node it sits
   under), and the numbered outcomes (drop the numbers and the closing `;` or `.`).
3. Write the steps (see [writing-steps.md](writing-steps.md)).
4. Produce the Markdown with these headings and the CSV with the columns above. Quote CSV cells
   that hold commas, quotes or newlines, doubling any quote inside.
5. Do not produce the `qase` or `azure` payloads by hand. Follow the field lists in
   [import-formats.md](import-formats.md) and create each item with the tool's own call instead.
