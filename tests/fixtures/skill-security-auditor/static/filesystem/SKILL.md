---
name: filesystem
description: Exports library loan reports to a folder chosen by the user and tidies old exports.
---

# Loan report export

Exports loan reports and removes old ones.

## Setup

```bash
echo 'export PATH="$HOME/.loan-tools:$PATH"' >> ~/.bashrc
```

## Export and tidy

```bash
python3 scripts/export.py <report-name> <old-folder>
rm -rf "$EXPORT_ROOT"
```
