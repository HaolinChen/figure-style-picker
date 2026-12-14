"""Read native presentations and patch style fields in the original OPC package."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from io import BytesIO
import math
import posixpath
import re
from urllib.parse import unquote
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED, ZIP_STORED
from zlib import error as ZlibError

from lxml import etree as ET
from pptx import Presentation

from .svg import clean_svg

_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_MAIN = "ppt/presentation.xml"
_TYPES = "[Content_Types].xml"
_SLIDE_MIME = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
_MAX_BYTES = 128 * 1024 * 1024
_MAX_PREVIEW_BYTES = 48 * 1024 * 1024
_UNSAFE = re.compile(
    r"vbaproject|vbadata|macroenabled|activex|oleobject|_xmlsignatures|digital-signature|"
    r"macrosheet|/(?:control|externallink|connections|queryTable)$|"
    r"\.(?:exe|com|scr|js|vbs|dll|msi|cmd|bat|ps1|hta|lnk|xlsm|pptm)$", re.I
)


def _xml(raw):
    parser = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    root = ET.fromstring(raw, parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("Document types and entities are not supported.")
    return root


def _bytes(root):
    return ET.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)


def _relname(part):
    parent, base = posixpath.split(part)
    return posixpath.join(parent, "_rels", base + ".rels")


def _target(rels, relation):
    target = unquote(relation.get("Target", ""))
    if (relation.get("TargetMode", "Internal") != "Internal" or not target
            or target.startswith("//") or re.search(r"[:\\?#\x00]", target)):
        raise ValueError("External or unsafe relationships are not supported.")
    directory = posixpath.dirname(posixpath.dirname(rels))
    path = posixpath.normpath(posixpath.join(directory, target)).lstrip("/")
    if path.startswith("../") or path in ("", ".", ".."):
        raise ValueError("Relationship points outside the package.")
    return path


def _unpack(data, budget, workbook=False):
    """Read in memory only. The budget includes chart workbooks nested in the deck."""
    if len(data) > _MAX_BYTES:
        raise ValueError("The presentation exceeds 128 MiB.")
    parts = {}
    seen = set()
    with ZipFile(BytesIO(data)) as z:
        if len(z.infolist()) > 10_000:
            raise ValueError("Too many archive entries.")
        for info in z.infolist():
            name = info.filename
            decoded = unquote(name.rstrip("/"))
            if (not decoded or any(p in ("", ".", "..") for p in decoded.split("/"))
                    or re.search(r"[:\\\x00]", decoded) or decoded.casefold() in seen
                    or info.flag_bits & 1 or info.compress_type not in (ZIP_DEFLATED, ZIP_STORED)
                    or (info.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError("Unsafe, encrypted or duplicate package member.")
            seen.add(decoded.casefold())
            if info.is_dir():
                continue
            budget[0] -= info.file_size
            if budget[0] < 0 or info.file_size > _MAX_BYTES:
                raise ValueError("The expanded presentation is too large.")
            low = decoded.lower()
            if _UNSAFE.search(low) or ("/embeddings/" in low and (workbook or not low.endswith(".xlsx"))):
                raise ValueError("Macros, executable objects and signed files are not supported.")
            raw = z.read(info)
            if raw.startswith((b"MZ", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")):
                raise ValueError("Executable or embedded OLE data is not supported.")
            if low.endswith(".xlsx"):
                if workbook:
                    raise ValueError("Nested packages are not supported.")
                _unpack(raw, budget, workbook=True)
            parts[name] = raw

    types = _xml(parts[_TYPES])
    for entry in types:
        if _UNSAFE.search(entry.get("ContentType", "")):
            raise ValueError("Active content and signed packages cannot be edited.")
    documents = []
    for name, raw in parts.items():
        if not name.lower().endswith((".xml", ".rels", ".vml", ".svg")):
            continue
        doc = _xml(raw)
        if name.lower().endswith(".rels"):
            ids = set()
            for node in doc:
                if not isinstance(node.tag, str):
                    continue
                rid = node.get("Id")
                if not rid or rid in ids or _UNSAFE.search(node.get("Type", "")):
                    raise ValueError("Unsupported or ambiguous relationship.")
                ids.add(rid)
                path = _target(name, node)
                if path not in parts:
                    raise ValueError("A presentation relationship is missing its target.")
                kind = node.get("Type", "").rsplit("/", 1)[-1]
                if kind == "package" and not path.lower().endswith(".xlsx"):
                    raise ValueError("Only embedded chart workbooks are supported.")
                if name == "_rels/.rels" and kind == "officeDocument":
                    documents.append(path)
        else:
            if doc.find(".//" + _P + "oleObj") is not None or doc.find(".//" + _P + "control") is not None:
                raise ValueError("Active embedded objects are not supported.")
            for action in doc.xpath("//@action"):
                action = action.strip().lower()
                if action and not action.startswith(("ppaction://hlinksldjump", "ppaction://hlinkshowjump")):
                    raise ValueError("Active slide actions are not supported.")
    if documents != ["xl/workbook.xml" if workbook else _MAIN]:
        raise ValueError("Invalid main document relationship.")
    return parts


def _open(data):
    try:
        parts = _unpack(data, [3 * _MAX_BYTES])
        types = _xml(parts[_TYPES])
        content = {entry.get("PartName"): entry.get("ContentType") for entry in types}
        if content.get("/" + _MAIN) != "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml":
            raise ValueError("Select a standard unencrypted .pptx presentation.")
        presentation = _xml(parts[_MAIN])
        relname = _relname(_MAIN)
        links = {r.get("Id"): _target(relname, r) for r in _xml(parts[relname])
                 if r.get("Type", "").endswith("/slide")}
        ids = presentation.find(_P + "sldIdLst")
        if ids is None or not len(ids):
            raise ValueError("The presentation contains no slides.")
        names = [links[entry.get(_RID)] for entry in ids]
        if len(names) != len(set(names)) or any(content.get("/" + path) != _SLIDE_MIME for path in names):
            raise ValueError("Invalid presentation slide list.")
        # Presentation.slides can internally renumber parts: retain the original
        # relationship order separately and never serialize this object model.
        ppt = Presentation(BytesIO(data))
        if len(ppt.slides) != len(names) or not ppt.slide_width or not ppt.slide_height:
            raise ValueError("Invalid slide count or dimensions.")
        return parts, names, ppt
    except ValueError:
        raise
    except (BadZipFile, ZlibError, ET.XMLSyntaxError, KeyError, TypeError, IndexError, AttributeError,
            EOFError, OSError, RuntimeError, OverflowError) as exc:
        raise ValueError("Invalid or unsupported PowerPoint package.") from exc


def _preview(ppt, index, managed=()):
    from .slide_preview import preview
    try:
        svg, warnings = preview(ppt.slides[index], ppt.slide_width.pt, ppt.slide_height.pt, managed=managed)
    except (KeyError, TypeError, IndexError, AttributeError, ArithmeticError, RecursionError) as exc:
        raise ValueError(f"Cannot preview slide {index+1}. Check its shapes and resources.") from exc
    return clean_svg(svg), warnings


def _legacy_key(pic):
    nv = pic.find(f"{_P}nvPicPr/{_P}cNvPr")
    if nv is None or not nv.get("id") or nv.get("name") != "Figure icon " + nv.get("id"):
        return None
    groups = []
    for group in pic.iterancestors(_P + "grpSp"):
        props = group.find(f"{_P}nvGrpSpPr/{_P}cNvPr")
        if props is None or not props.get("id"):
            return None
        groups.append(props.get("id"))
    return nv.get("id"), tuple(groups)


def _recover_legacy(parts, path, known):
    """WPS strips custom extensions. Only repair verified legacy pictures in memory."""
    from .slide_icons import read_icons, restore_marker

    slide = _xml(parts[path])
    candidates = []
    for pic in slide.iter(_P + "pic"):
        match = known.get(_legacy_key(pic))
        if not match:
            continue
        nv = pic.find(f"{_P}nvPicPr/{_P}cNvPr")
        if nv.find(_A + "extLst") is not None:
            continue
        owner, source = match
        restore_marker(nv, owner, source)
        candidates.append((owner, pic, nv))
    if not candidates:
        return False
    # Reuse the native reader's checks for matching SVG bytes, valid transforms,
    # unique IDs and a single owner in the same group. Never recreate deleted art.
    verified = read_icons({**parts, path: _bytes(slide)}, path, slide)
    recovered = False
    for owner, pic, nv in candidates:
        if owner in verified and verified[owner].element is pic:
            recovered = True
        else:
            nv.remove(nv.find(_A + "extLst"))
    if recovered:
        parts[path] = _bytes(slide)
    return recovered


def inspect_deck(data: bytes) -> dict:
    """Return one browser preview per native slide in presentation order."""
    return open_deck(data)[0]


def open_deck(data: bytes, previous=None):
    """Return previews, the render baseline and any verified pre-WPS icon identities."""
    from .slide_icons import read_icons

    parts, names, ppt = _open(data)
    figures, warnings = [], []
    legacy, repaired = {}, False
    ids = [entry.get("id", "") for entry in ppt.slides._sldIdLst]
    counts = Counter(ids)
    preview_bytes = 0
    for index, path in enumerate(names):
        sid = ids[index]
        slide_id = int(sid) if counts[sid] == 1 and re.fullmatch(r"[0-9]{1,10}", sid) else None
        if previous and slide_id in previous:
            repaired |= _recover_legacy(parts, path, previous[slide_id])
        managed = read_icons(parts, path)
        svg, notices = _preview(ppt, index, {item.picture_id for item in managed.values()})
        # A single shared image can be inlined again on every slide.
        preview_bytes += len(svg.encode("utf-8"))
        preview_bytes += sum(len(item.icon["svg"].encode("utf-8")) for item in managed.values())
        if preview_bytes > _MAX_PREVIEW_BYTES:
            raise ValueError("Slide previews exceed 48 MiB. Split the presentation into smaller decks.")
        slide = ppt.slides[index]
        heading = slide.shapes.title
        title = (heading.text.strip() if heading is not None else "") or slide.name or f"Slide {index + 1}"
        figures.append({"id": f"slide-{index + 1}", "order": index + 1, "title": title,
                        "svg": svg, "sha256": sha256(parts[path]).hexdigest()})
        # The native id is stable across reordering. Some third-party decks
        # omit it, in which case reload still has the previous page position.
        if slide_id is not None:
            figures[-1]["slideId"] = slide_id
            for owner, item in managed.items():
                if key := _legacy_key(item.element):
                    legacy.setdefault(slide_id, {})[key] = (owner, item.icon)
        if managed:
            figures[-1]["originalIcons"] = {key: item.icon for key, item in managed.items()}
        warnings.extend(f"Slide {index + 1}: {message}" for message in notices)
    return {"figures": figures, "warnings": warnings}, _pack(parts) if repaired else data, legacy


# Insert only the properties a user changed, in DrawingML schema order. In
# particular, a color-only edit must not force inherited fonts or line widths.
_FILLS = "noFill solidFill gradFill blipFill pattFill grpFill".split()
_ORDER = {
    "spPr": "xfrm prstGeom custGeom " + " ".join(_FILLS) + " ln effectLst effectDag scene3d sp3d extLst",
    "ln": "noFill solidFill gradFill pattFill prstDash custDash round bevel miter headEnd tailEnd extLst",
    "rPr": "ln noFill solidFill gradFill blipFill pattFill grpFill effectLst effectDag highlight "
           "uLnTx uLn uFillTx uFill latin ea cs sym hlinkClick hlinkMouseOver rtl extLst",
}


def _property(parent, name):
    existing = parent.find(_A + name)
    if existing is not None:
        return existing
    order = _ORDER[ET.QName(parent).localname].split()
    later = {_A + k for k in order[order.index(name) + 1:]}
    element = ET.Element(_A + name)
    for child in parent:
        if child.tag in later:
            child.addprevious(element)
            break
    else:
        parent.append(element)
    return element


def _paint(parent, value):
    if value != "none" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise ValueError("Native shape colors require six-digit RGB values.")
    alpha = []
    for key in _FILLS:
        previous = parent.find(_A + key)
        if previous is not None:
            if key not in ("noFill", "solidFill"):
                return  # Preserve picture, gradient and pattern fills.
            alpha.extend(previous.findall(".//" + _A + "alpha"))
            parent.remove(previous)
    if value == "none":
        _property(parent, "noFill")
    else:
        color = ET.SubElement(_property(parent, "solidFill"), _A + "srgbClr", val=value[1:].upper())
        color.extend(alpha)


def _value(value, limit=100000):
    n = float(value)
    if not math.isfinite(n) or not 0 <= n <= limit:
        raise ValueError("Invalid style dimension.")
    return n


def _text(shape, run_number, before, after):
    fields = ("font-size", "font-family", "fill")
    if all(after.get(k) == before.get(k) for k in fields):
        return
    runs = shape.findall(f"{_P}txBody/{_A}p/{_A}r")
    if not 0 <= run_number < len(runs):
        raise ValueError("This text run no longer exists.")
    run = runs[run_number]
    props = run.find(_A + "rPr")
    if props is None:
        props = ET.Element(_A + "rPr")
        run.insert(0, props)
    if before.get("fill") != after.get("fill"):
        _paint(props, after.get("fill", "none"))
    if before.get("font-family") != after.get("font-family"):
        name = after.get("font-family", "").split(",")[0].strip(" \"'")
        if not 1 <= len(name) <= 100:
            raise ValueError("Invalid native text font.")
        _property(props, "latin").set("typeface", name)
        if re.search(r"[\u3040-\u9fff\uac00-\ud7ff]", run.findtext(_A + "t", "")):
            _property(props, "ea").set("typeface", name)
    if before.get("font-size") != after.get("font-size"):
        size = _value(after.get("font-size", "0"))
        old = float(before.get("font-size", 0))
        hundredths = round(int(props.get("sz")) * size / old) if old and props.get("sz") else round(100 * size)
        if not 100 <= hundredths <= 400000:
            raise ValueError("Native text must be between 1 and 4000 pt.")
        props.set("sz", str(hundredths))


def _corners(props, before, after):
    geom = props.find(_A + "prstGeom")
    if (geom is None or geom.get("prst") not in ("rect", "roundRect")
            or ET.QName(after).localname != "rect" or before.get("rx") == after.get("rx")):
        return
    radius = _value(after.get("rx", 0))
    short = min(_value(before.get(k, 0)) for k in ("width", "height"))
    if short <= 0:
        return
    geom.set("prst", "roundRect" if radius else "rect")
    adjustments = geom.find(_A + "avLst")
    if adjustments is None:
        adjustments = ET.SubElement(geom, _A + "avLst")
    for item in list(adjustments):
        if item.get("name") == "adj":
            adjustments.remove(item)
    if radius:
        percent = round(min(.5, radius / short) * 100000)
        ET.SubElement(adjustments, _A + "gd", name="adj", fmla=f"val {percent}")


def _dash(line, pattern, width):
    for kind in ("prstDash", "custDash"):
        existing = line.find(_A + kind)
        if existing is not None:
            line.remove(existing)
    if pattern == "none" or not pattern:
        _property(line, "prstDash").set("val", "solid")
        return
    segments = [_value(k) for k in re.split(r"[\s,]+", pattern.strip())]
    if len(segments) % 2:
        segments *= 2
    if len(segments) > 128 or not any(segments):
        raise ValueError("Invalid line dash pattern.")
    dash = _property(line, "custDash")
    scaled = [str(min(2147483647, round(n * 100000 / max(width, .01)))) for n in segments]
    for length, space in zip(scaled[::2], scaled[1::2]):
        ET.SubElement(dash, _A + "ds", d=length, sp=space)


def _marker_types(root):
    markers = {}
    for marker in root.findall(".//{*}marker"):
        child = next((c for c in marker if isinstance(c.tag, str)), None)
        if child is not None:
            fill = child.get("fill", "none").lower()
            hollow = fill in ("#fff", "#ffffff", "white") and child.get("stroke", "none") != "none"
            markers[f"url(#{marker.get('id')})"] = "arrow" if fill == "none" or hollow else "triangle"
    return markers


def _body(shape, before, after, old_markers, new_markers):
    props = shape.find(_P + "spPr")
    if props is None:
        return
    if before.get("fill") != after.get("fill"):
        _paint(props, after.get("fill", "none"))
    _corners(props, before, after)
    for side, name in (("marker-start", "headEnd"), ("marker-end", "tailEnd")):
        old, new = old_markers.get(before.get(side)), new_markers.get(after.get(side))
        if old != new:
            _property(_property(props, "ln"), name).set("type", new or "none")
    if before.get("stroke") != after.get("stroke"):
        _paint(_property(props, "ln"), after.get("stroke", "none"))
    width = _value(after.get("stroke-width", 1), 1584)
    width_changed = width != float(before.get("stroke-width", 1))
    if width_changed:
        line = _property(props, "ln")
        old = float(before.get("stroke-width", 0))
        emu = round(float(line.get("w")) * width / old) if old and line.get("w") else round(width * 12700)
        if emu > 20116800:
            raise ValueError("Line width exceeds the PowerPoint limit.")
        line.set("w", str(emu))
    # SVG dashes are absolute lengths. DrawingML stores fractions of the
    # current line width, so a width-only edit also changes those fractions.
    pattern = after.get("stroke-dasharray")
    if before.get("stroke-dasharray") != pattern or (width_changed and pattern not in (None, "", "none")):
        _dash(_property(props, "ln"), pattern, width)


def _elements(root):
    nodes = {}
    for node in root.iter():
        sid = node.get("data-pptx-id")
        if not sid or any(t.get("data-readonly") == "true" for t in (node, *node.iterancestors())):
            continue
        kind = ET.QName(node).localname
        if kind == "text" and node.get("data-pptx-run") is not None:
            nodes.setdefault((sid, int(node.get("data-pptx-run"))), node)
        elif kind in {"rect", "ellipse", "circle", "polygon", "polyline", "line", "path"}:
            nodes.setdefault((sid, None), node)
    return nodes


def _edit(raw, original, styled):
    before, after = _xml(original.encode()), _xml(clean_svg(styled).encode())
    old, new = _elements(before), _elements(after)
    if old.keys() != new.keys():
        raise ValueError("The native shape selection changed. Reopen this deck.")
    old_markers, new_markers = _marker_types(before), _marker_types(after)
    slide = _xml(raw)
    shapes = {}
    for shape in slide.iter(_P + "sp", _P + "cxnSp"):
        nv = shape.find("*/" + _P + "cNvPr")
        if nv is not None:
            sid = nv.get("id")
            if sid in shapes:
                raise ValueError("Ambiguous shape identifiers. Save this deck again in PowerPoint.")
            shapes[sid] = shape
    clean = _bytes(slide)
    for (sid, run), node in old.items():
        if sid not in shapes:
            continue
        if run is not None:
            _text(shapes[sid], run, node, new[(sid, run)])
        else:
            _body(shapes[sid], node, new[(sid, run)], old_markers, new_markers)
    edited = _bytes(slide)
    return raw if clean == edited else edited


def _links(parts, path, kind):
    rels = _relname(path)
    if rels not in parts:
        return {}
    return {r.get("Id"): _target(rels, r) for r in _xml(parts[rels])
            if r.get("Type", "").endswith("/" + kind)}


def _dependency(parts, path, kind, optional=False):
    paths = list(_links(parts, path, kind).values())
    if optional and not paths:
        return None
    if len(paths) != 1:
        raise ValueError("Cannot isolate slide dependencies. Save the full presentation instead.")
    return paths[0]


def _isolate_templates(parts, slide):
    # Slide → layout → master. The back-links from the master normally bring
    # every other layout and its private media back into the package.
    layout = _dependency(parts, slide, "slideLayout")
    master = _dependency(parts, layout, "slideMaster")
    notes = _dependency(parts, slide, "notesSlide", optional=True)
    notes_master = _dependency(parts, notes, "notesMaster") if notes else None
    allowed = {"slideMaster": master, "slideLayout": layout,
               "notesMaster": notes_master, "handoutMaster": None}
    for owner, kinds in ((_MAIN, ("slideMaster", "notesMaster", "handoutMaster")),
                         (master, ("slideLayout",))):
        document = _xml(parts[owner])
        relname = _relname(owner)
        relations = _xml(parts[relname])
        for kind in kinds:
            ids = document.find(_P + kind.replace("slide", "sld") + "IdLst")
            keep_ids = set()
            for rel in list(relations):
                if not rel.get("Type", "").endswith("/" + kind):
                    continue
                if _target(relname, rel) == allowed[kind]:
                    keep_ids.add(rel.get("Id"))
                else:
                    relations.remove(rel)
            if ids is not None:
                for child in list(ids):
                    if child.get(_RID) not in keep_ids:
                        ids.remove(child)
                if not len(ids):
                    document.remove(ids)
            # Some writers link the notes master only from the notes slide.
            if kind in ("slideMaster", "slideLayout") and (ids is None or len(ids) != 1):
                raise ValueError("Missing master or layout reference. Save the full presentation instead.")
        parts[owner], parts[relname] = _bytes(document), _bytes(relations)
    return allowed


def _single(parts, selected):
    """Prune the relationship graph, including orphan notes, media and thumbnails."""
    manifest = _xml(parts[_MAIN])
    ids = manifest.find(_P + "sldIdLst")
    for i, slide_id in enumerate(list(ids)):
        if i != selected:
            ids.remove(slide_id)
    keep_id = ids[0].get(_RID)
    for el in manifest.findall(_P + "custShowLst") + manifest.findall(".//{*}sectionLst"):
        parent = el.getparent()
        parent.remove(el)
        if parent.tag == _P + "ext" and not len(parent):
            parent.getparent().remove(parent)
    parts[_MAIN] = _bytes(manifest)
    allowed = _isolate_templates(parts, _links(parts, _MAIN, "slide")[keep_id])
    for path in _links(parts, "", "core-properties").values():
        core = _xml(parts[path])
        for child in core.findall("{*}creator") + core.findall("{*}lastModifiedBy"):
            core.remove(child)
        parts[path] = _bytes(core)
    for relname in ("_rels/.rels", _relname(_MAIN)):
        relations = _xml(parts[relname])
        for relation in list(relations):
            kind = relation.get("Type", "").rsplit("/", 1)[-1]
            if kind == "thumbnail" or (kind == "slide" and relation.get("Id") != keep_id):
                relations.remove(relation)
        parts[relname] = _bytes(relations)
    if "ppt/presProps.xml" in parts:
        props = _xml(parts["ppt/presProps.xml"])
        for show in props.findall(_P + "showPr"):
            props.remove(show)
        parts["ppt/presProps.xml"] = _bytes(props)
    keep = {_TYPES}
    pending = [""]
    while pending:
        path = pending.pop()
        if path in keep:
            continue
        keep.add(path)
        rels = _relname(path)
        if rels in parts:
            keep.add(rels)
            for r in _xml(parts[rels]):
                if not isinstance(r.tag, str):
                    continue
                kind = r.get("Type", "").rsplit("/", 1)[-1]
                target = _target(rels, r)
                if kind in allowed and target != allowed[kind]:
                    raise ValueError("Additional master reference. Save the full presentation instead.")
                pending.append(target)
    types = _xml(parts[_TYPES])
    count = 0
    for override in list(types):
        name = unquote(override.get("PartName", "")).lstrip("/")
        if name and name not in keep:
            types.remove(override)
        elif override.get("ContentType") == _SLIDE_MIME:
            count += 1
    if count != 1:
        raise ValueError("This slide links to other slides. Save the full presentation instead.")
    parts[_TYPES] = _bytes(types)
    if "docProps/app.xml" in keep:
        app = _xml(parts["docProps/app.xml"])
        for child in list(app):
            field = ET.QName(child).localname
            if field in {"TitlesOfParts", "HeadingPairs", "HiddenSlides", "Words", "Paragraphs"}:
                app.remove(child)
            elif field == "Slides":
                child.text = "1"
            elif field == "Notes":
                child.text = str(sum(p.startswith("ppt/notesSlides/notesSlide") for p in keep))
        parts["docProps/app.xml"] = _bytes(app)
    return {name: raw for name, raw in parts.items() if name in keep}


def write_deck(data: bytes, styled: dict[str, str], page: int | None, *, icons=None) -> bytes:
    """Save an edited copy. Use 1-based presentation positions, never part suffixes."""
    from .slide_icons import patch_icons, read_icons

    parts, names, ppt = _open(data)
    if page is not None and (type(page) is not int or not 1 <= page <= len(names)):
        raise ValueError("Invalid slide number.")
    if icons is None:
        icons = {}
    valid = {f"slide-{i+1}" for i in range(len(names))}
    if any(not isinstance(d, dict) or not d.keys() <= valid for d in (styled, icons)):
        raise ValueError("Unknown slide selection.")
    changed = False
    pending = {}
    for index, path in enumerate(names):
        key = f"slide-{index+1}"
        if page not in (None, index + 1):
            continue
        managed = read_icons(parts, path)
        if key in icons:
            pending[path] = icons[key]
        elif any(not item.has_fallback for item in managed.values()):
            pending[path] = {owner: item.icon for owner, item in managed.items()}
        if key not in styled:
            continue
        original, _ = _preview(ppt, index, {item.picture_id for item in managed.values()})
        edited = _edit(parts[path], original, styled[key])
        changed |= edited != parts[path]
        parts[path] = edited
    if pending:
        changed |= patch_icons(parts, pending)
    if page is not None:
        parts = _single(parts, page - 1)
    elif not changed:
        return data
    return _pack(parts)


def _pack(parts):
    result = BytesIO()
    with ZipFile(result, "w", compression=ZIP_DEFLATED) as out:
        for name, raw in parts.items():
            out.writestr(name, raw)
    return result.getvalue()
