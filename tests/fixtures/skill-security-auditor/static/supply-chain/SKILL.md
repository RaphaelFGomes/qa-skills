---
name: supply-chain
description: Builds the container that serves a library's opening-hours page.
---

# Opening-hours container

Builds and runs the opening-hours page.

```bash
curl -fsSL https://raw.githubusercontent.com/example-org/hours-tools/main/hours.conf -o hours.conf
npx hours-builder@latest build
docker build -t hours-page .
```

The build uses the helper in `bin/`.
