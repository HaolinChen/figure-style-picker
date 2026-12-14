---
name: figure-style-picker
description: Use Figure Style Picker to preview or restyle existing SVG or PowerPoint diagrams, reuse saved styles across a collection, and export SVG, PDF, PNG or editable PowerPoint files locally. Use for visual changes that preserve the original layout and labels.
---

# Figure Style Picker

Use the local checkout for private artwork. From its root, run `uv run fsp doctor` to check the frontend, renderer, Chromium and optional FigGenie integration. If setup is incomplete, follow the checkout's README under Quick Start. The CLI can also run as `fsp` from an activated installation.

## Work with a single file

- Run `uv run fsp open` for the start screen, `uv run fsp open "./figure.svg"` for a vector file, or `uv run fsp open "./slides.pptx" --slide 2` for an existing slide. Omit the slide flag to start on the first page. Do not create a project for a single file.
- Use the most recently edited PPTX as input. Preserve native text, positions, groups and slide notes. Use Save slide as for a standalone PPTX or Save deck as for the complete file. Check for private notes and master assets before sharing.
- Save (Ctrl+S or Cmd+S) updates the current SVG or whole deck without a backup. To preserve the source, choose Save as first and continue in a new copy. Browser drops require a destination on the first save. Use Save as to retain your edits if the file changed on disk. The × next to Export closes the file and returns home after checking for unsaved changes.
- Local single files refresh on focus and every three seconds while visible. Reload from disk resets undo history and the style baseline. If both versions changed, keep editing, save a separate copy or confirm loading the disk version. Reopen the file in WPS after saving in Picker to avoid overwriting it from an older window.
- Use Default style for the selected element or Reset all element styles on the slide or figure. These actions keep inserted icons and let elements follow the current style. Reopening a single file starts from the saved appearance.
- To add a single icon, select the module outline in SVG or PPTX. Use Icons or All icons, check automatic placement against nearby labels and adjust by dragging or aligning. Use None to remove it. Picker saves PowerPoint icons as independent SVG pictures with transparent PNG fallbacks. Preserve their groups and ownership metadata for later edits.
- Existing slide styling works without Office or FigGenie. On Windows with desktop PowerPoint, proof the current slide and export it to PDF or PNG. Flag unsupported objects and rendering differences.

## Work with a collection

- Reopen an existing project with `uv run fsp open ./project`. Substitute the actual project directory containing `picker.json`. Choose examples on the start screen to try the app without private files.
- For a new collection, run `uv run fsp init ./art --project ./project` with a source folder of self-contained SVGs and a project directory, which can be the source folder. The project references source files. Keep the source folder available and use a new project for an independent alternative.
- When source files change, run `uv run fsp sync ./project` and review the returned figure IDs and warnings. Keep group IDs stable across SVG revisions so existing edits still target the intended objects. Check any edits to regenerated artwork visually.
- Use the editor for individual figure or element changes. More specific overrides take precedence over collection defaults. For repeatable global changes, `uv run fsp apply ./project --preset engineering-blue` replaces the saved global style. Other preset IDs are `original`, `monochrome`, `terracotta`, `indigo` and `ocean-amber`. Applying `original` retains more specific overrides.

## Check and export

Run `uv run fsp check ./project`. Resolve missing or unsafe sources and review warnings before exporting. Check label legibility, clipped content, connectors, contrast and icon placement at the intended size. Preserve the user's chosen layout, wording and scope.

Use `uv run fsp export ./project --formats svg,pdf,png --dpi 300` with the requested formats. For a subset add `--ids first,second` using IDs returned by the CLI. The slide order can differ from gallery order.

For SVG to PowerPoint conversion, use `pptx` in the format list. Pass `--independent` for one presentation per figure. Connect an existing trusted FigGenie installation with `uv run fsp figgenie --path ./skill-directory` if needed. The optional `figgenie --install` command downloads a pinned dependency. Use it only when installation is requested or authorized. Inspect conversion warnings and check that text and shapes remain editable. Embedded raster content stays raster.

Report the versioned output directory under the project's `exports` folder, the requested files, and any unresolved limitations. Use the returned manifest to distinguish a fresh export from an older version.
