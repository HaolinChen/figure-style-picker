<p align="center">
  <img src="docs/assets/logo.svg" width="76" height="76" alt="Figure Style Picker">
</p>

<h1 align="center">Figure Style Picker</h1>

<p align="center">
  An interactive style picker for scientific figures.<br>Preview palettes, customize visual elements, and export editable diagrams. Works with <a href="https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill">FigGenie</a>.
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

![Side-by-side styles for the same example](docs/assets/comparison.png)

## Overview

Start with an SVG, try a palette across the whole collection, then refine a single diagram or module. A local project keeps style choices separate from your source artwork. Reuse those choices when a diagram changes, or export the result for publication or further editing.

## Live Demo

[Try the editor in your browser](https://haolinchen.github.io/figure-style-picker/). Open the architecture example, switch to **Engineering blue**, and compare it with the original. Select **Order topic**, add an icon, and drag it into place. Undo the change to compare both versions.

| Capability | Live demo | Local app |
| --- | :---: | :---: |
| Four examples, six presets, preview and comparison | ✓ | ✓ |
| Collection, figure, and element styles | ✓ | ✓ |
| Built-in icon placement, undo and redo | ✓ | ✓ |
| Your own SVGs and saved projects | — | ✓ |
| Full FigGenie color and symbol libraries | — | With FigGenie |
| File export | — | ✓ |
| Editable PowerPoint export | — | With FigGenie |

## Examples

All four examples are original SVGs with live text. Select a thumbnail to inspect the source artwork.

| [Architecture](examples/architecture.svg) | [Data pipeline](examples/pipeline.svg) |
| :---: | :---: |
| [![Two order sources publish events to billing and shipping](examples/architecture.svg)](examples/architecture.svg) | [![Valid rows are normalized and saved while invalid rows go to an error log](examples/pipeline.svg)](examples/pipeline.svg) |
| **[Lifecycle](examples/lifecycle.svg)** | **[Request timeline](examples/timeline.svg)** |
| [![Job states with a retry path](examples/lifecycle.svg)](examples/lifecycle.svg) | [![A client requests an item and the server returns the record from a data store](examples/timeline.svg)](examples/timeline.svg) |

## Features

- **Compare styles.** Keep the layout fixed while exploring color, typography, strokes, corners, and arrowheads.
- **Choose the scope.** Apply a shared preset, override one figure, then adjust individual elements. A more specific setting wins for that property.
- **Find and save elements.** Search by name or tag, filter by source or category, and click the heart to add an item to Favorites. Corpus items can be saved as visual references.
- **Place icons.** Select a module, insert an icon, then drag it on the canvas. Adjust size and color or snap it to the left, center, or right.
- **Reuse a preset.** Save the current style by name. The local app can reuse it across projects on this computer and transfer it as JSON. Demo presets last for the session.
- **Keep earlier exports.** Select the figures and formats you need. Each export gets a new version so you can compare revisions.

## Quick Start

Use Python 3.11+, [uv](https://docs.astral.sh/uv/), Node.js 22.13+ and [pnpm 11.25.0](https://pnpm.io/). Run these commands in a terminal.

```sh
git clone https://github.com/HaolinChen/figure-style-picker.git
cd figure-style-picker
uv sync --frozen
uv run playwright install chromium
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run fsp open
```

On Windows, after installing the prerequisites, you can also double-click `start.bat`. It checks dependencies, builds the interface and starts the workbench.

With no project argument, `fsp open` launches the sample project on `127.0.0.1`. Press `Ctrl+C` in the terminal to stop it. To create a separate project, run the following from the repository root.

```sh
uv run fsp init ./examples --project ./project
uv run fsp open ./project
```

Replace `./examples` with a folder of SVG files and use a new project directory for your own collection. Reopen the project with `uv run fsp open ./project`. After a frontend change, repeat `pnpm --dir frontend build`.

## Working with FigGenie

[FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) can create the diagram. Figure Style Picker can then style its SVG and use FigGenie's converter to create editable slides. SVG, PNG, and PDF export work independently of FigGenie.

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

## Export

| Format | Best use |
| --- | --- |
| SVG | Continue editing vector objects and text. |
| PDF | Place the figure in a document at its intended print size. |
| PNG | Prepare a raster preview at a selected resolution. |
| PPTX | Edit supported shapes and labels in PowerPoint through FigGenie. |

The first export creates `./project/exports/v001/`. The next creates `v002/`, leaving previous versions intact. Each folder includes the selected files, a `style.json` snapshot, and a `manifest.json` listing file hashes.

For a 640 × 360 pt example, 300 dpi produces a 2667 × 1500 px PNG. A slide deck uses one shared canvas, so smaller figures may have extra space. Check labels and arrows at the final size.

## CLI & Agent Skills

After creating the project in [Quick Start](#quick-start), run the steps you need. The last command includes the optional PowerPoint converter. For the three standalone formats, use `--formats svg,pdf,png`.

```sh
uv run fsp doctor
uv run fsp sync ./project
uv run fsp apply ./project --preset engineering-blue
uv run fsp check ./project
uv run fsp export ./project --formats svg,pdf,png,pptx --dpi 300
```

`check` returns a nonzero exit code if the project has warnings or no figures. If an SVG changed, inspect the source, sync the project, and check again. To export only two examples, append `--ids architecture,timeline` to the export command.

Complete [Quick Start](#quick-start) first so the CLI and renderer are available. To install the agent skill, copy the entire [`skills/figure-style-picker`](skills/figure-style-picker/) folder into a skills directory your agent scans, such as `.agents/skills/` in a supported project. Reload the agent, then invoke `$figure-style-picker`. For one-time use, ask the agent to read [SKILL.md](skills/figure-style-picker/SKILL.md) directly and run the commands from this checkout.

> Open the examples as a new project. Preview Engineering blue across all four figures. Keep the labels and layout intact. Check the result and export SVG and PDF.

## Privacy

The public demo works with the bundled examples. Use the local app for private files and keep its service on the loopback interface. The local `picker.json` stores source references and editing state. Check it for private information before sharing. Installation downloads dependencies and Chromium. The optional FigGenie installation also needs network access. Review your agent's data-sharing settings before giving it access to private artwork.

## Roadmap

| Planned version | Focus |
| --- | --- |
| v0.2 | Smart positioning for icons and labels |
| v0.3 | Styling scientific plots and curves |
| v0.4 | Importing PowerPoint diagrams |
| v0.5 | Automatic diagram layout |

## Contributing

See the [contribution guide](CONTRIBUTING.md) for development and testing, the [changelog](CHANGELOG.md) for release notes, and the [security policy](SECURITY.md) for private reports.

## Acknowledgements

Thanks to **Sleepy Avacado** for [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill). Figure Style Picker is an independent third-party companion. FigGenie is installed separately, and compatibility does not imply affiliation or endorsement.

## License

[MIT](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for dependency licenses and attribution.
