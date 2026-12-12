---
name: scoped-tools
description: Works out the due dates of library loans from a CSV export and lists the loans that are overdue. Use when the user asks which loans are due or overdue.
allowed-tools: Bash(python3 scripts/due_dates.py:*), Read
license: MIT
metadata:
  author: Library Tools Team
  version: 1.2.0
---

# Loan due dates

Lists due and overdue loans from a CSV export of the loan system.

## Usage

1. Ask the user for the path of the CSV export if they did not give it.
2. Run the helper, which only reads the file it is given and prints a table:

   ```bash
   python3 scripts/due_dates.py loans.csv --today 2026-12-01
   ```

3. Summarise the overdue loans for the user, oldest first.

The CSV needs the columns `member`, `title`, `borrowed` (YYYY-MM-DD) and `days`.
