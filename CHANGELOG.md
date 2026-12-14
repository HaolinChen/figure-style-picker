# Changelog

## 0.3.0

### Added

- Track external changes to local SVG and PPTX files. Reload clean documents, preserve the working view and offer conflict actions for unsaved edits.
- Retain editable icon placement across WPS saves when the picture and its owner can be verified.
- Add a searchable icon picker, automatic placement, nine alignment points and canvas dragging for SVG and PPTX shapes.
- Store inserted PPTX icons as separate SVG pictures with transparent PNG previews. Reopen a deck to edit or remove an icon after moving or resizing it in PowerPoint.
- Close an open file with × beside Export. Confirm before discarding unsaved edits.
- Browse built-in styles, saved presets and FigGenie palettes together. Restore local styles for one element or the current slide or figure.

### Changed

- Save SVG or complete PPTX files in place with Ctrl+S or Cmd+S without creating local backups. Save As switches to the new full copy and backs up a pre-existing destination.
- Reuse built frontend assets on Windows and show a reminder to keep the terminal open while editing.

### Fixed

- Show the selected element's rendered colors, including mixed, transparent and complex fills.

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
