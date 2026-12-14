<p align="center">
  <img src="docs/assets/logo.svg" width="76" height="76" alt="Figure Style Picker">
</p>

<h1 align="center">Figure Style Picker</h1>

<p align="center">
  Open SVG and PowerPoint figures, explore visual styles, and save editable diagrams.<br>Works with <a href="https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill">FigGenie</a>.
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-007B78"></a>
  <a href="https://github.com/HaolinChen/figure-style-picker/releases"><img alt="Release" src="https://img.shields.io/github/v/release/HaolinChen/figure-style-picker?label=Release&amp;color=315582"></a>
  <a href="https://github.com/HaolinChen/figure-style-picker/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/HaolinChen/figure-style-picker/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill"><img alt="FigGenie Compatible" src="https://img.shields.io/badge/FigGenie-Compatible-005E60"></a>
</p>

<p align="center">
  <a href="https://haolinchen.github.io/figure-style-picker/"><b>Live Demo</b></a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="README.zh-CN.md">中文说明</a>
</p>

<p align="center">
  <img src="docs/assets/demo.gif" width="900" alt="Changing a preset and editing an element in a sample figure">
</p>

## What can I open?

**Already have a figure?** [Run the local app](#quick-start) and open one file. Press **Ctrl+S** (**⌘S** on macOS) to update it. To leave the original untouched, use **Save as** first. A project is optional.

| Starting point | Open this | Save or export |
| --- | --- | --- |
| An existing PowerPoint diagram | An unencrypted `.pptx` up to 24 MiB | Current slide as an editable PPTX, or a copy of the whole deck |
| A vector editor, drawing script or AI assistant | A self-contained `.svg` up to 8 MiB | SVG, PDF, PNG, or an editable PPTX with FigGenie |
| A [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) drawing | The generated `fig.svg` | The same formats as any supported SVG |

PNG, JPG and PDF are not editable input formats. For a drawing in Illustrator, Inkscape or another editor, export an SVG with live text first. A screenshot inside a slide stays a single picture.

## Do I need FigGenie?

**No** for editing existing SVGs and PPTX files, saving native PowerPoint copies, or making PDF and PNG files from SVG. **Yes** for converting SVG to editable slides and using the upstream palettes and symbol library. The optional Windows proof, PDF and PNG commands for an existing PPTX use desktop PowerPoint.

**Starting from an idea?** Ask [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) to draw your diagram. Then follow the [SVG workflow](#working-with-figgenie). This independent companion focuses on styling artwork you already have.

## Live Demo

[Try four examples in your browser](https://haolinchen.github.io/figure-style-picker/). Open the architecture example, switch to **Engineering blue**, select **Order topic**, try an icon and compare the original. Demo presets last for the current session. The demo uses bundled examples only. Open private files and save results in the [local app](#quick-start).

## Quick Start

Install Python 3.11+ with Tk, [uv](https://docs.astral.sh/uv/), Node.js 22.13+ and [pnpm 11.25.0](https://pnpm.io/). Run from a desktop session. The native file dialogs require Tk, which some Linux distributions package as `python3-tk`.

```sh
git clone https://github.com/HaolinChen/figure-style-picker.git
cd figure-style-picker
uv sync --frozen
uv run --frozen playwright install chromium
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run --frozen fsp open
```

On Windows you can double-click `start.bat` after installing the prerequisites. Keep the terminal open while editing. Press Ctrl+C there to stop the local server. Rebuild the frontend after upgrading a checkout.

### Style one SVG

1. Choose **Open file** and select [architecture.svg](examples/architecture.svg), or drag your own SVG onto the home screen.
2. Try a preset, then select a shape to change its fill, border or type. Use **Compare** to see the original. Select a module to add and drag an icon.
3. **Save** updates the current SVG. **Save as** creates a copy such as `architecture-styled.svg` and switches to it for further edits. **Export** writes SVG, PDF, PNG (300 DPI by default) or a single-slide PPTX with FigGenie and keeps your current file open.

**Save as preset** keeps reusable style settings. It does not export the drawing. Local presets can be transferred as JSON.

![Editing an SVG in the local app](docs/assets/svg.png)

### Choose and reset styles

Scroll through **Style presets** and click a card to apply it. The list includes the original drawing, five built-in styles, your saved presets and all available FigGenie palettes. FigGenie palettes change colors while preserving corners, line weights, arrowheads and fonts.

Select an element to see its fill, stroke and text colors in the preview. Local changes take precedence over slide or figure settings. Choose **Default style** to make one element follow the current style again, or **Reset all element styles** on the slide or figure tab. Both keep inserted icons and can be undone in one step. Reset remains available after saving in the same editing session. Closing and reopening a file starts from its saved appearance.

### Add an icon to an SVG or PPTX module

1. Select the outside of a rectangle, rounded rectangle or circle with enough space. The **Icons** section appears in the selection panel. Lines, text-only shapes and read-only pictures do not have this section.
2. Scroll through the thumbnails or choose **All icons** to search, filter, star a favorite or upload your own SVG. The local editor includes 12 icons. Connecting FigGenie adds its original icons (86 in the tested collection). The paper corpus remains available for reference only. SVGs that use `currentColor` support recoloring. Fixed-color artwork keeps its colors.
3. Click a thumbnail to add one icon. **Auto place** looks for room around text and other artwork without moving them. If space is tight, check the warning, resize the icon, use the nine alignment points or drag it on the canvas. Click the icon to select its owner again. Replacing it keeps its position, size and color. **None** or **Remove** deletes it. These edits support undo and redo.

When editing a PPTX, each inserted icon is a separate SVG picture with a transparent PNG fallback, in the same group as its owner. You can move and resize the picture in PowerPoint. Reopen the deck in Picker to replace, recolor or remove it. Keep the group and the picture's ownership information intact. Pictures that cannot be matched safely are left alone. For SVG batch projects, reopen the project to keep editing icon associations.

### Save and close files

Use **Open file**, a recent file, the CLI or a drop onto `start.bat` to save in place. Dropping a file onto the web page or using **Choose in browser** opens a snapshot. Choose a new file on the first save, then use **Ctrl+S** to update it. In batch mode **Save** still updates the project's `picker.json`.

**Save** and **Ctrl+S** check for disk changes and write directly to the current file without creating a local backup, even on the first save. To keep the original, use **Save as** to create a new file. Picker only backs up the destination when you explicitly use **Save as** to replace another existing file.

For an SVG that uses editor-specific layer metadata or CSS selectors such as `svg > rect`, save a copy first. Picker can remove editor metadata and wrap shapes in groups, which can change how those selectors apply.

Click **×** next to **Export** to close the current file and return home. If you have unsaved changes, cancel to keep editing or confirm to discard them.

### Editing alongside WPS

The local app watches a single PPTX or SVG. For a browser import, watching begins when you first save to a local destination. Picker checks immediately on focus and every three seconds while visible. Use **Reload from disk** next to Undo and Redo, or **Ctrl+Shift+R** where the browser allows it.

Check the status beside the filename. Once a change is stable for about half a second, Picker reloads automatically if you have no unsaved edits. It waits for a drag, property adjustment or dialog to finish. The app keeps panel layout and personal assets and tries to retain the slide, selection, zoom and scroll position. Reloading resets undo and redo history and uses the latest file as the starting point for styles and comparison.

If both copies changed, Picker blocks direct saving and leaves the versions separate. **Keep editing** preserves edits and history. **Save current version as…** saves the entire file and switches to the copy. **Load disk version** asks before discarding unsaved edits. The prompt appears once per external revision and returns on **Ctrl+S**. Picker keeps the preview and retries when a file is busy or unreadable. If it moved or disappeared, save a copy or open the file at its new location.

**Reopen the file in WPS after saving in Picker.** Saving from an older WPS window can overwrite your changes. New icons carry identifying information in the picture name and SVG. If WPS strips an older icon's marker, Picker can restore editing within the open session only when it can verify the original artwork and owner. Other pictures stay intact.

## PowerPoint

1. Open the most recently edited `.pptx`. Choose a slide in the sidebar, or open it directly with `uv run fsp open "diagram.pptx" --slide 3`.
2. Apply a preset to this slide or select an object. Adjust solid fills, line colors, widths, dashes, existing arrowheads, fonts and text colors. Use PowerPoint for content edits and moving objects.
3. **Save** always updates the entire deck, including edits on other slides. For a multi-slide deck, choose **Save as** → **Save deck as** to continue editing a new copy, or **Save slide as** to create a standalone file such as `diagram-p03-styled.pptx` and keep editing the current deck. For a single slide, choose **Save as** directly.

![A PowerPoint diagram opened for native styling](docs/assets/powerpoint.png)

The preview uses SVG. Saving changes targeted properties in a copy of the original PowerPoint package. Native text, coordinates, group structure, connectors and slide notes stay in the file. Single-slide export retains its layout, theme and referenced resources. If the slide links to another slide, save the full deck.

**Preview limits.** Text wrapping, fonts, gradients and effects can differ. Complex objects such as charts and SmartArt may appear as read-only placeholders. Files containing external relationships (including web links), macros, encryption, digital signatures or unsupported embedded content can be rejected.

**On Windows with desktop PowerPoint**, use **Proof** to inspect the current slide or **Export** to write its PDF or PNG. PowerPoint opens a temporary copy for rendering. All supported desktop platforms can save native PPTX files without Office or FigGenie.

## Working with FigGenie

Ask FigGenie for an initial drawing, for example, “Draw an order distribution diagram with two sources, a message topic and two subscribers. Keep text live, group the modules and save fig.svg.” Open that SVG, adjust its style, then export a standalone PPTX if needed.

Choose **one** way to configure the optional integration. For a new installation, run

```sh
uv run fsp figgenie --install
```

For an existing checkout, point the picker at the repository root or the skill directory containing `SKILL.md` and `scripts/`.

```sh
uv run fsp figgenie --path ./FigGenie-paper-diagram-skill/skills/figgenie-paper-diagram
```

Run `uv run fsp doctor` to see the detected skill, palette count, and symbol count. `FIGGENIE_PATH` takes precedence over a saved path. The installer downloads a pinned upstream revision into local application storage.

For a collection of FigGenie folders, pass their parent directory to `fsp init`. Each `fig.svg` takes its figure ID from the folder name and can use the title in `spec.json`. When you regenerate the artwork, keep the same group IDs and run `uv run fsp sync ./project` before reviewing local edits. To monitor the folder while drawing, run `uv run fsp sync ./project --watch` in a separate terminal and use the sync button to refresh the open view.

## Supported SVG Features

| For | Recommended source |
| --- | --- |
| Editable objects | Rectangles, circles, ellipses, paths, polygons, polylines, and lines |
| Labels | Live `<text>` with explicit font family and size |
| Local styling | Stable `<g>` IDs such as `n:topic`, `e:dispatch`, and `a:legend` for modules, connections, and annotations |
| Connectors | Local `marker-start` or `marker-end` references on the individual line or path |
| Consistent size | Explicit width and height with a matching `viewBox` aspect ratio |

Use self-contained SVGs up to 8 MiB each, with direct fill and stroke attributes. Scripts and remote assets are rejected. For PowerPoint, expand symbols, use simple solid arrowheads, and install the label fonts on the presentation computer. Filters, masks, clipping paths, and complex CSS may prevent slide conversion. Embedded raster images remain images.

## Batch SVG projects and CLI

For one file, use `uv run fsp open ./examples/pipeline.svg`. No project files are written alongside it. For multiple diagrams choose **Batch SVG projects**. Select a source directory and create a project there or specify a separate folder for `picker.json`.

```sh
uv run fsp doctor
uv run fsp init ./examples --project ./project
uv run fsp sync ./project
uv run fsp apply ./project --preset engineering-blue
uv run fsp check ./project
uv run fsp export ./project --formats svg,pdf,png --dpi 300
uv run fsp open ./project
```

Drag to change the slide order for merged output. The desktop batch dialog defaults to separate PPTX files. With FigGenie installed, use `uv run fsp export ./project --formats pptx --independent` for one deck per figure. Omit `--independent` to combine them. Each batch export gets a new directory such as `exports/v001/`, a style snapshot and a manifest. Existing v1 projects still open.

`check` returns a nonzero exit code if the project has warnings or no figures. If an SVG changed, inspect the source, sync the project, and check again. To export only two examples, append `--ids architecture,timeline` to the export command.

Complete [Quick Start](#quick-start) first so the CLI and renderer are available. To install the agent skill, copy the entire [`skills/figure-style-picker`](skills/figure-style-picker/) folder into a skills directory your agent scans, such as `.agents/skills/` in a supported project. Reload the agent, then invoke `$figure-style-picker`. For one-time use, ask the agent to read [SKILL.md](skills/figure-style-picker/SKILL.md) directly and run the commands from this checkout.

> Open the examples as a new project. Preview Engineering blue across all four figures. Keep the labels and layout intact. Check the result and export SVG and PDF.

## Examples

All four examples are original SVGs with live text. Select a thumbnail to inspect the source artwork.

| [Architecture](examples/architecture.svg) | [Data pipeline](examples/pipeline.svg) |
| :---: | :---: |
| [![Two order sources publish events to billing and shipping](examples/architecture.svg)](examples/architecture.svg) | [![Valid rows are normalized and saved while invalid rows go to an error log](examples/pipeline.svg)](examples/pipeline.svg) |
| **[Lifecycle](examples/lifecycle.svg)** | **[Request timeline](examples/timeline.svg)** |
| [![Job states with a retry path](examples/lifecycle.svg)](examples/lifecycle.svg) | [![A client requests an item and the server returns the record from a data store](examples/timeline.svg)](examples/timeline.svg) |

![The same diagram in several palettes](docs/assets/comparison.png)

## Privacy

The local app listens on `127.0.0.1`. Files are processed on your computer. Clearing recent paths on the start screen leaves existing backups in `~/.figure-style-picker/backups/` or the `backups/` directory under `FIGURE_STYLE_PICKER_HOME`. A single-slide copy can still contain notes, author fields, layouts, master artwork and associated media. Review them before sharing. The public demo accepts no files.

## Roadmap

Future work includes previews of complex slide objects, icon placement and support for scientific plots.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for development and testing, the [changelog](CHANGELOG.md) for release notes, and the [security policy](SECURITY.md) for private reports.

## Acknowledgements

Thanks to **Sleepy Avacado** for [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill). Figure Style Picker is an independent third-party companion. FigGenie is installed separately, and compatibility does not imply affiliation or endorsement.

## License

[MIT](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for dependency licenses and attribution.
