"""Convert with a separately installed FigGenie and combine editable slides."""
from copy import deepcopy
from io import BytesIO
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree as ET
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt
from .markers import expand_hollow, inherited

_SHAPES = {"rect", "circle", "ellipse", "line", "polyline", "path", "polygon"}
_ALLOWED = _SHAPES | {"svg", "g", "text", "image", "title", "desc", "defs", "marker", "metadata", "style"}


def _local_scale(element):
    # The upstream converter transforms coordinates but applies line weights
    # and font sizes in unscaled units. Account for nested icon scales here.
    scale = 1.
    for node in (element, *element.iterancestors()):
        for command, raw in re.findall(r"(\w+)\s*\(([^)]*)\)", node.get("transform", "")):
            if command == "scale":
                factors = list(map(float, re.split(r"[\s,]+", raw.strip())))
                if len(factors) not in (1, 2) or factors[0] != factors[-1] or factors[0] <= 0:
                    raise ValueError("Use a positive uniform scale for editable PowerPoint graphics.")
                scale *= factors[0]
    return scale


def _run(script, *args):
    try:
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(script), *args],
                                encoding="utf-8", errors="replace", capture_output=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ValueError(f"FigGenie {script.name} did not complete.") from exc
    if result.returncode:
        raise ValueError(f"FigGenie {script.name} failed. Check the local skill and SVG compatibility.")
    if "[warn]" in result.stdout:
        # Converter warnings include unsupported primitives and substituted colors.
        msg = result.stdout.split("[warn]", 1)[1].splitlines()[0].strip()
        raise ValueError(f"FigGenie could not reproduce this SVG: {msg[:180]}")


def _native_source(item, width, height, warnings):
    """Prepare a copy in source coordinates. Only the copy receives slide padding."""
    root = deepcopy(item["tree"])
    name = item["id"]
    x, y, w, h = item["viewbox"]
    scale = item["width_pt"] / w
    if not math.isclose(scale, item["height_pt"] / h, rel_tol=1e-5):
        raise ValueError(f"{name}: PPTX requires matching viewBox and physical aspect ratios.")
    if x or y:
        for child in root:
            if isinstance(child.tag, str) and ET.QName(child).localname in _SHAPES | {"g", "text", "image"}:
                child.set("transform", f"translate({-x} {-y}) " + child.get("transform", ""))
    root.set("viewBox", f"0 0 {width / scale} {height / scale}")
    root.set("width", f"{width}pt")
    root.set("height", f"{height}pt")
    if not root.get("font-size"):
        root.set("font-size", "16")
    markers = {m.get("id"): m for m in root.findall(".//{*}marker")}
    if expand_hollow(root, markers):
        warnings.append(f"{name}: hollow arrowheads are separate editable outlines. Move them with their lines.")
    arrows = []
    counts = {"shapes": 0, "images": 0, "texts": 0}
    fonts = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = ET.QName(el).localname
        if tag not in _ALLOWED or (tag == "svg" and el is not root):
            raise ValueError(f"{name}: <{tag}> is unsupported in PPTX. Expand it into plain SVG shapes.")
        if tag == "style":
            if re.sub(r"@font-face\s*\{[^}]*\}", "", el.text or "", flags=re.I).strip():
                raise ValueError(f"{name}: inline CSS rules into SVG attributes for PPTX.")
            warnings.append(f"{name}: PowerPoint uses installed fonts. Embedded SVG font files are not copied.")
        if el.get("data-symbol") == "tex":
            raise ValueError(f"{name}: expand formula placeholders before exporting to PPTX.")
        for declaration in el.attrib.pop("style", "").split(";"):
            key, sep, value = declaration.partition(":")
            if sep:
                el.set(key.strip(), value.strip())
        if any(k in el.attrib for k in ("filter", "mask", "clip-path", "marker-mid", "vector-effect")):
            raise ValueError(f"{name}: unsupported SVG effect or marker in PPTX.")
        if el.get("visibility") == "hidden" or el.get("display") == "none":
            raise ValueError(f"{name}: remove hidden SVG elements for PPTX.")
        if tag in {"g", "svg"} and any(el.get(k) for k in ("marker-start", "marker-end")):
            raise ValueError(f"{name}: place marker attributes directly on individual paths for PPTX.")
        if any(ET.QName(a).localname in ("defs", "marker", "metadata") for a in el.iterancestors()):
            continue
        if tag in _SHAPES:
            counts["shapes"] += 1
            factor = _local_scale(el)
            if factor != 1 and inherited(el, "stroke", "none") != "none":
                el.set("stroke-width", str(factor * float(inherited(el, "stroke-width", 1))))
            flags = []
            for side in ("marker-start", "marker-end"):
                value = el.get(side, "none")
                if value != "none":
                    target = re.fullmatch(r"""url\(['"]?#([^'")]+)['"]?\)""", value)
                    if not target or target[1] not in markers:
                        raise ValueError(f"{name}: missing {side} definition.")
                flags.append(value != "none")
            if any(flags):
                arrows.append(tuple(flags))
        elif tag == "image":
            href = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href", "")
            if not href.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
                raise ValueError(f"{name}: PowerPoint needs embedded PNG or JPEG images.")
            counts["images"] += 1
        elif tag == "text" and (el.text or "").strip():
            counts["texts"] += 1
            factor = _local_scale(el)
            if factor != 1:
                el.set("font-size", str(factor * float(inherited(el, "font-size"))))
            family = inherited(el, "font-family", "").split(",")[0].strip(" '\"")
            spacing = inherited(el, "letter-spacing", "0").removesuffix("px")
            fonts.append((family, float(spacing) * scale * factor if spacing != "normal" else 0))
    return ET.tostring(root, encoding="utf-8"), scale, counts, arrows, fonts


def _verify(slide, counts, arrows, name):
    tree = slide.shapes._spTree
    shapes = tree.xpath(".//p:sp|.//p:cxnSp")
    texts = tree.xpath(".//p:sp[.//a:t]")
    observed = {"texts": len(texts), "images": len(tree.xpath(".//p:pic")),
                "shapes": len(shapes) - len(texts)}
    heads = [(bool(s.xpath(".//a:headEnd")), bool(s.xpath(".//a:tailEnd"))) for s in shapes]
    if counts != observed or arrows != [h for h in heads if any(h)]:
        raise ValueError(f"{name}: SVG primitives, text, images or arrowheads changed in conversion.")


def _append(deck, source, item, fonts):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.name = item["id"]
    slide.notes_slide.notes_text_frame.text = item["title"]
    for shape in source.shapes:
        element = deepcopy(shape.element)
        # Image relationships are local to each original slide. Rebind every
        # image, including those nested in groups, in the destination package.
        for blip in element.xpath(".//a:blip"):
            rid = blip.get(qn("r:embed"))
            if not rid:
                raise ValueError("PowerPoint export requires embedded PNG or JPEG images.")
            data = source.part.related_part(rid).blob
            _, replacement = slide.part.get_or_add_image_part(BytesIO(data))
            blip.set(qn("r:embed"), replacement)
        slide.shapes._spTree.insert_element_before(element, "p:extLst")
    # The external converter picks one font for the entire SVG. Reapply
    # local typography to each native text run after checking inventory.
    for props, (family, spacing) in zip(slide.shapes._spTree.xpath(".//a:r[a:t]/a:rPr"), fonts, strict=True):
        if family and family not in {"serif", "sans-serif", "monospace"}:
            props.find(qn("a:latin")).set("typeface", family)
        if spacing:
            props.set("spc", str(round(spacing * 100)))


def make_deck(pages, staged, figgenie, warnings):
    if not figgenie:
        raise ValueError("Select a local FigGenie skill folder for editable PowerPoint export.")
    scripts = Path(figgenie).resolve() / "scripts"
    convert, check = scripts / "svg2pptx.py", scripts / "pptx_check.py"
    if not convert.is_file() or not check.is_file():
        raise ValueError("The local FigGenie skill needs scripts/svg2pptx.py and scripts/pptx_check.py.")
    width = max(72., max(p["width_pt"] for p in pages))
    height = max(72., max(p["height_pt"] for p in pages))
    if max(width, height) > 4032:
        raise ValueError("PowerPoint supports slides up to 56 inches per side.")
    if any((p["width_pt"], p["height_pt"]) != (width, height) for p in pages):
        warnings.append("Smaller figures keep their original print size at the top left of a shared canvas.")
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(width), Pt(height)
    output = staged / "figures.pptx"
    expected = []
    with TemporaryDirectory(dir=staged) as temp:
        for index, item in enumerate(pages):
            svg, scale, counts, arrows, fonts = _native_source(item, width, height, warnings)
            src, dst = Path(temp) / f"{index}.svg", Path(temp) / f"{index}.pptx"
            src.write_bytes(svg)
            try:
                _run(convert, src, "--scale", str(scale), "-o", dst)
                _run(check, dst, "--svg", src, "--scale", str(scale))
                slide = Presentation(dst).slides[0]
                _verify(slide, counts, arrows, item["id"])
                _append(deck, slide, item, fonts)
            except ValueError as exc:
                raise ValueError(f'{item["id"]}: {exc}') from exc
            expected.append((counts, arrows, item["id"]))
        deck.save(output)
    saved = Presentation(output)
    if [s.name for s in saved.slides] != [p["id"] for p in pages]:
        raise ValueError("PowerPoint slide order changed during assembly.")
    for slide, values in zip(saved.slides, expected):
        _verify(slide, *values)
