---
name: release-notes-writer
description: Turns a plain list of merged changes into grouped release notes in Markdown. Use when the user asks for release notes or a changelog entry from a list of changes.
license: MIT
metadata:
  version: "1.0.0"
  author: "Example Docs Team"
---

# Release notes writer

Turns a text file with one change per line (for example `feat: add export button`) into release
notes grouped under Features, Fixes and Other.

1. Ask the user for the file with the list of changes, or save the list they paste to a file.
2. Run the helper, which writes the notes next to the input file:

   ```bash
   python3 scripts/format_notes.py changes.txt
   ```

3. Show the generated Markdown and ask whether to adjust any wording.

The helper only reads the file it is given and writes one Markdown file next to it. It uses no
network and no other files.
