"""Shared project and rendering operations used by the UI and CLI."""
from __future__ import annotations

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from . import adapters, projects
from .exporters import export_batch
from .svg import clean_svg

BASE = Path(__file__).resolve().parents[1]
DIST = BASE / "frontend" / "dist"
PRESETS = ("original", "engineering-blue", "monochrome", "terracotta", "indigo", "ocean-amber")


def sample_project() -> Path:
    home = Path(os.environ.get("FIGURE_STYLE_PICKER_HOME") or Path.home() / ".figure-style-picker")
    root = home / "sample"
    if not (root / "picker.json").exists():
        projects.init_project(BASE / "examples", root)
    return root


def validate(sheet):
    """Validate embedded user-provided icons even when a project was edited outside the app."""
    if not isinstance(sheet, dict):
        raise ValueError("Invalid style sheet")
    if len(json.dumps(sheet, allow_nan=False)) > 32 * 1024 * 1024:
        raise ValueError("Style sheet too large")
    stack = [sheet]
    while stack:
        entry = stack.pop()
        if isinstance(entry, list):
            stack.extend(entry)
        elif isinstance(entry, dict):
            if any(key in entry for key in ("__proto__", "constructor", "prototype")):
                raise ValueError("Reserved configuration field")
            if "svg" in entry and isinstance(entry["svg"], str):
                entry["svg"] = clean_svg(entry["svg"])
            stack.extend(entry.values())
    return sheet


def view(root: Path, action=projects.load_project):
    doc = action(root)
    validate(doc["state"])
    return doc


def styled(doc: dict, ids=None):
    """Use the exact web renderer without opening any external documents."""
    renderer = DIST / "engine" / "renderer.js"
    if not renderer.exists():
        raise ValueError("Build the frontend with pnpm --dir frontend build first.")
    validate(doc["state"])
    result = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            page.add_script_tag(path=str(renderer))
            for fig in doc["figures"]:
                if ids is not None and fig["id"] not in ids:
                    continue
                result_svg = page.evaluate(
                    "([svg,state,id])=>FSP.render(svg,state,id)",
                    [fig["svg"], doc["state"], fig["id"]])
                result.append({**fig, "svg": clean_svg(result_svg)})
        finally:
            browser.close()
    return result


def export(root: Path, formats: list[str], dpi: int, ids=None, *, independent=False):
    doc = view(root)
    if not 36 <= dpi <= 2400:
        raise ValueError("DPI must be between 36 and 2400")
    items = styled(doc, ids)
    if ids is not None and {f["id"] for f in items} != set(ids):
        raise ValueError("A selected figure is unavailable. Sync and retry.")
    if ids is None and doc["warnings"]:
        raise ValueError("Review source warnings before exporting: " + "; ".join(doc["warnings"]))
    return export_batch(items, root, formats, dpi, adapters.discover(), state=doc["state"], independent=independent)
