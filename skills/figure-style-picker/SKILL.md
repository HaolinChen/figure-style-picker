---
name: figure-style-picker
description: Use Figure Style Picker to preview or restyle existing SVG diagrams, reuse saved styles across a collection, and export SVG, PDF, PNG or editable PowerPoint files locally. Use for visual changes that preserve the original layout and labels.
---

# Figure Style Picker

Use the local checkout for private artwork. From its root, run `uv run fsp doctor` to check the frontend, renderer, Chromium and optional FigGenie integration. If setup is incomplete, follow the checkout's README under Quick Start. The CLI can also run as `fsp` from an activated installation.

## Work with a collection

- Reopen an existing project with `uv run fsp open ./project`. Substitute the actual project directory containing `picker.json`. With no argument, `open` uses the bundled examples.
- For a new collection, run `uv run fsp init ./art --project ./project` with a source folder of self-contained SVGs and a separate project directory. The project references source files. Keep the source folder available and use a new project for an independent alternative.
- When source files change, run `uv run fsp sync ./project` and review the returned figure IDs and warnings. Keep group IDs stable across SVG revisions so existing edits still target the intended objects. Check any edits to regenerated artwork visually.
- Use the editor for individual figure or element changes. More specific overrides take precedence over collection defaults. For repeatable global changes, `uv run fsp apply ./project --preset engineering-blue` replaces the saved global style. Other preset IDs are `original`, `monochrome`, `terracotta`, `indigo` and `ocean-amber`. Applying `original` retains more specific overrides.

## Check and export

Run `uv run fsp check ./project`. Resolve missing or unsafe sources and review warnings before exporting. Check label legibility, clipped content, connectors, contrast and icon placement at the intended size. Preserve the user's chosen layout, wording and scope.

Use `uv run fsp export ./project --formats svg,pdf,png --dpi 300` with the requested formats. For a subset add `--ids first,second` using IDs returned by the CLI. The slide order can differ from gallery order.

For editable slides, use `pptx` in the format list. Connect an existing trusted FigGenie installation with `uv run fsp figgenie --path ./skill-directory` if needed. The optional `figgenie --install` command downloads a pinned dependency. Use it only when installation is requested or authorized. Inspect conversion warnings and check that text and shapes remain editable. Embedded raster content stays raster.

Report the versioned output directory under the project's `exports` folder, the requested files, and any unresolved limitations. Use the returned manifest to distinguish a fresh export from an older version.
