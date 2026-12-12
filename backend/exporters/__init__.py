"""Versioned, local export of already styled SVGs. No project files are overwritten."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from lxml import etree as ET

from .render import render
from .slides import make_deck

_SVG = "{http://www.w3.org/2000/svg}svg"
_UNITS = {"": .75, "px": .75, "pt": 1, "in": 72, "mm": 72 / 25.4, "cm": 72 / 2.54, "pc": 12}


def _points(value):
    if value is None or value.strip() == "100%":
        return None
    match = re.fullmatch(r"(\d+(?:\.\d*)?|\.\d+)([a-z]*)", value.strip().lower())
    if not match or match[2] not in _UNITS or float(match[1]) <= 0:
        raise ValueError("SVG dimensions need positive px, pt, in, cm, mm or pc lengths.")
    return float(match[1]) * _UNITS[match[2]]


def _prepare(item):
    name = item["id"]
    if (not isinstance(name, str) or not re.fullmatch(r"[\w-][\w.-]{0,159}", name)
            or name.endswith(".") or re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name, re.I)):
        raise ValueError("Invalid figure file name.")
    if type(item["order"]) is not int:
        raise ValueError("Figure order must be an integer.")
    svg = item["svg"]
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet", svg, re.I):
        raise ValueError(f"{name}: external XML resources are not supported.")
    root = ET.fromstring(svg.encode("utf-8"), parser=ET.XMLParser(resolve_entities=False, no_network=True))
    if root.tag != _SVG:
        raise ValueError(f"{name}: expected an SVG with an SVG namespace.")
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        if ET.QName(element).localname in {"script", "foreignObject"}:
            raise ValueError(f"{name}: active content is not supported.")
        for key, value in element.attrib.items():
            key = ET.QName(key).localname.lower()
            if key.startswith("on") or (key in {"href", "src"} and not re.match(
                    r"^(?:#|data:image/(?:png|jpe?g|webp|gif);base64,)", value, re.I)):
                raise ValueError(f"{name}: expected self-contained SVG content.")
    w, h = _points(root.get("width")), _points(root.get("height"))
    if root.get("viewBox"):
        vb = tuple(map(float, re.split(r"[\s,]+", root.get("viewBox").strip())))
    elif w and h:
        # The initial user coordinate system of an SVG without a viewBox uses CSS pixels.
        vb = (0., 0., w / .75, h / .75)
    else:
        raise ValueError(f"{name}: specify a viewBox or two physical dimensions.")
    if len(vb) != 4 or not all(map(math.isfinite, vb)) or min(vb[2:]) <= 0:
        raise ValueError(f"{name}: invalid SVG viewBox.")
    # Bare viewBoxes in the figure workflow are in print points.
    if w is None and h is None:
        w, h = vb[2:]
    elif w is None:
        w = h * vb[2] / vb[3]
    elif h is None:
        h = w * vb[3] / vb[2]
    if not (0 < w <= 14400 and 0 < h <= 14400):
        raise ValueError(f"{name}: unsupported physical size.")
    return {**item, "tree": root, "viewbox": vb, "width_pt": w, "height_pt": h}


def _publish(staged, manifest):
    # Finish in a private staging directory. A concurrent completed version
    # has a nonempty directory, so rename cannot replace it.
    versions = [int(p.name[1:]) for p in staged.parent.iterdir() if re.fullmatch(r"v\d+", p.name)]
    number = max(versions, default=0) + 1
    while True:
        dest = staged.parent / f"v{number:03d}"
        manifest["version"] = dest.name
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False)
                                              + "\n", encoding="utf-8")
        try:
            if not dest.exists() and not dest.is_symlink():
                staged.rename(dest)
                return manifest
        except OSError:
            if not dest.exists():
                raise
        number += 1


def export_batch(items: list[dict], root: Path, formats: list[str], dpi: int,
                 figgenie: Path | None, state: dict | None = None, *, independent=False) -> dict:
    """Return the saved manifest. File names are relative to exports/<version>."""
    try:
        if not items or not formats or isinstance(formats, str):
            raise ValueError("Choose at least one figure and one export format.")
        formats = list(dict.fromkeys(f.lower() for f in formats))
        if not set(formats) <= {"svg", "pdf", "png", "pptx"}:
            raise ValueError("Use svg, pdf, png or pptx.")
        if type(dpi) is not int or dpi <= 0:
            raise ValueError("DPI must be a positive integer.")
        pages = sorted((_prepare(i) for i in items), key=lambda i: i["order"])
        if len({p["id"].casefold() for p in pages}) != len(pages):
            raise ValueError("Duplicate output file names.")
        exports = Path(root).resolve(strict=True) / "exports"
        if exports.resolve() != exports:
            raise ValueError("The export directory must be inside the project.")
        exports.mkdir(exist_ok=True)
        warnings = []
        with TemporaryDirectory(dir=exports, prefix=".staging-") as temp:
            staged = Path(temp)
            if state is not None:
                if not isinstance(state, dict):
                    raise ValueError("The style snapshot must be a JSON object.")
                snapshot = json.dumps(state, indent=2, ensure_ascii=False, allow_nan=False)
                (staged / "style.json").write_text(snapshot + "\n", encoding="utf-8")
            if "pptx" in formats:
                if independent:
                    for item in pages:
                        with TemporaryDirectory(dir=staged) as work:
                            make_deck([item], Path(work), figgenie, warnings)
                            (Path(work) / "figures.pptx").rename(staged / (item["id"] + ".pptx"))
                else:
                    make_deck(pages, staged, figgenie, warnings)
            if "svg" in formats:
                for item in pages:
                    (staged / (item["id"] + ".svg")).write_bytes(item["svg"].encode("utf-8"))
            if "pdf" in formats or "png" in formats:
                render(pages, staged, formats, dpi)
            records = [{k: p[k] for k in ("id", "title", "order", "sha256", "width_pt", "height_pt")}
                       | {"styled_sha256": hashlib.sha256(p["svg"].encode("utf-8")).hexdigest()}
                       for p in pages]
            hashes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(staged.iterdir())}
            return _publish(staged, {"files": [*hashes, "manifest.json"], "warnings": warnings,
                                     "formats": formats, "dpi": dpi, "items": records,
                                     "output_sha256": hashes})
    except (ET.XMLSyntaxError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        raise ValueError("Invalid figure metadata or SVG input.") from exc
    except OSError as exc:
        raise ValueError("Unable to write the export. Check the project directory and permissions.") from exc
