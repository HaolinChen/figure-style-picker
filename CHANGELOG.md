# Changelog

## 0.2.0

### Added

- Open an SVG or PPTX directly, drop a file, or choose a recent file. Save a named copy through the desktop file dialog.
- Style native PowerPoint objects, export the current slide by default or save the whole deck. Existing text, positions, groups and notes stay editable.
- Preview and export the current slide to PDF or PNG with desktop PowerPoint on Windows.
- Open a particular slide from the CLI with `fsp open slides.pptx --slide 2`. Use `--independent` for separate PPTX files in batch CLI exports.

### Changed

- `fsp open` without a path now opens the file picker. Examples and batch projects are available from the start screen.
- SVG projects can share the source directory. Batch slide order is draggable. The desktop batch interface defaults to one presentation per figure, while the CLI keeps its combined default.
- The static demo identifies local features and links to setup instructions.

## 0.1.0

### Added

- A browser demo with four original SVG examples, six presets, comparison, and undo/redo.
- Styling for a collection, an individual diagram, or selected elements. Built-in icons can be placed and adjusted inside modules.
- Local projects for SVG collections with a command-line workflow for synchronization, preset application, checks, and export.
- SVG, PDF, and PNG export, plus editable PowerPoint slides through a separately installed FigGenie skill.
- An agent skill for sharing the same workflow with a coding assistant.
- English and Simplified Chinese guides.
