# Contributing to Figure Style Picker

Small, reproducible examples make rendering issues easier to fix. Use the [bundled diagrams](examples/) or draw a minimal example you have permission to share.

## Set up a working copy

Use Python 3.11 or newer, uv, Node.js 22.13 or newer, and pnpm 11.25.0. Run these commands from the repository root.

```sh
uv sync --frozen
uv run playwright install chromium
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run fsp open
```

The local app loads a built frontend. Rebuild after editing the interface. For SVG to PPTX conversion, configure FigGenie separately as described in [Working with FigGenie](README.md#working-with-figgenie).

## Test the change

```sh
uv run pytest
pnpm --dir frontend test
pnpm --dir frontend build
pnpm --dir frontend demo
uv run python scripts/smoke.py
```

- Add a focused regression test for each bug. For a visual change, compare the same example before and after at the same zoom.
- Check the scope of a style change on a diagram with several modules. Undo and redo the change, reopen the local project, and verify that the source SVG is unchanged.
- For export changes, inspect labels, line endings, and arrowheads. Open a generated slide and edit a label when testing PowerPoint support.
- For the static demo, check that it works without a local service and that local-only actions are clearly identified.

Native PPTX tests generate small presentations at runtime. Run them on Windows, macOS and Linux. For a Windows release, also open a styled copy in desktop PowerPoint, verify labels, notes and connectors, and check the current-page PDF and PNG. Keep test inputs synthetic and review all recorded browser frames for private details.

## Submit a pull request

Describe the user-visible change, the steps to reproduce it, and the checks you ran. Update the English and Chinese READMEs together when changing commands or features. Keep unrelated formatting changes, generated exports, local projects, credentials, and private paths out of the diff.

Credit third-party material and include its license. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for existing dependencies. Use [private reporting](SECURITY.md) for vulnerabilities.
