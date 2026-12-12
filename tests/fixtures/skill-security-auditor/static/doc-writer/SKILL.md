---
name: doc-writer
description: Writes and tidies project documentation in Markdown. Use when the user asks to draft a README or a how-to guide, add a table of contents, or clean up the headings of a Markdown file.
---

# Documentation writer

Drafts and tidies Markdown documentation for a project.

## When to use

- The user asks for a README, a how-to guide or release notes.
- A Markdown file needs a table of contents or consistent headings.

## Workflow

1. Read the files the user points to. If the audience is not clear, ask who will read the document.
2. Draft the document with short sections, one idea per paragraph, and examples in fenced code
   blocks.
3. To add a table of contents, run:

   ```bash
   python3 scripts/add_toc.py docs/guide.md
   ```

   The script writes `docs/guide.toc.md` next to the original and formats it with `mdformat` when
   that tool is installed. It never changes the original file.
4. Show the user the result and ask before replacing the original.

## Style

- Sentence-case headings, no trailing punctuation.
- Relative links only to files that exist in the repository.
- Lists for steps, tables for options, fenced code blocks with a language tag.
