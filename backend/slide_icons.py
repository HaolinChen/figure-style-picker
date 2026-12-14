"""Editable icon overlays in existing PPTX files. Never rebuild the original shape tree."""
from __future__ import annotations

from base64 import b64decode, b64encode
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import count
import math
from pathlib import Path
import posixpath
import re
from tempfile import TemporaryDirectory

from lxml import etree as ET
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

from .exporters.render import render
from .presentation import _A, _P, _TYPES, _bytes, _links, _relname, _target, _xml
from .slide_preview import EMU, TRUE
from .svg import MAX_BYTES, clean_svg

_FSP = "urn:figure-style-picker:picture"
_FSP_EXT = "{3B3AAD83-7092-4827-926E-A614C52F0C99}"
_ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
_SVG_EXT = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
_OVERRIDE = "{http://schemas.openxmlformats.org/package/2006/content-types}Override"
_EMBED = _R + "embed"
_NS = {"a": _A[1:-1], "p": _P[1:-1], "asvg": _ASVG, "fsp": _FSP}
_MARKER = f"p:nvPicPr/p:cNvPr/a:extLst/a:ext[@uri='{_FSP_EXT}']/fsp:icon"
_PNG = "p:blipFill/a:blip"
_VECTOR = _PNG + f"/a:extLst/a:ext[@uri='{_SVG_EXT}']/asvg:svgBlip"
_NAME = re.compile(r"Figure icon ([0-9]+) \[FSP1 (n:[0-9]+) [a-f0-9]{24}\]")


def _source(item):
    if (not isinstance(item, dict) or not isinstance(item.get("id"), str)
            or not 1 <= len(item["id"]) <= 1024 or not isinstance(item.get("color"), str)
            or not re.fullmatch(r"#[0-9a-fA-F]{6}", item["color"])):
        raise ValueError("Invalid icon identifier or color.")
    return dict(id=item["id"], color=item["color"], svg=clean_svg(item.get("svg")))


def _viewbox(root):
    if root.get("viewBox"):
        coords = [float(x) for x in re.split(r"[\s,]+", root.get("viewBox").strip())]
        if len(coords) != 4 or not all(map(math.isfinite, coords)) or min(coords[2:]) <= 0:
            raise ValueError("Invalid icon viewBox.")
        return coords

    def length(name):
        raw = root.get(name, "").strip()
        n = re.match(r"[-+]?(?:\d*\.?\d+)(?:[eE][-+]?\d+)?", raw)
        value = float(n[0]) if n and "%" not in raw else 0
        return value if math.isfinite(value) and value > 0 else 24

    return 0, 0, length("width"), length("height")


def _vector(source):
    """Letterbox once, then allow Office to stretch the whole square on resize."""
    root = _xml(source["svg"].encode("utf-8"))
    x, y, w, h = _viewbox(root)
    for node in root.iter():
        for key in ("fill", "stroke", "color", "stop-color", "flood-color", "style"):
            if key in node.attrib:
                node.set(key, re.sub(r"\bcurrentcolor\b", source["color"], node.get(key), flags=re.I))
        if ET.QName(node).localname == "style" and node.text:
            node.text = re.sub(r"\bcurrentcolor\b", source["color"], node.text, flags=re.I)
    side = max(w, h)
    box = x - (side-w)/2, y - (side-h)/2, side, side
    root.set("viewBox", " ".join(map(str, box)))
    root.set("width", "256")
    root.set("height", "256")
    root.set("preserveAspectRatio", "none")
    return ET.tostring(root, encoding="utf-8"), box


def _tagged_vector(source):
    """Keep the recolorable artwork in the media even when WPS strips DrawingML extensions."""
    vector, box = _vector(source)
    root = _xml(vector)
    root.set("data-fsp-version", "1")
    root.set("data-fsp-id", source["id"])
    root.set("data-fsp-color", source["color"])
    root.set("data-fsp-source", b64encode(source["svg"].encode("utf-8")).decode("ascii"))
    return ET.tostring(root, encoding="utf-8"), box


def _embedded_source(vector):
    root = _xml(vector)
    encoded = root.get("data-fsp-source", "")
    if root.get("data-fsp-version") != "1" or not 0 < len(encoded) <= 4 * ((MAX_BYTES+2)//3):
        raise ValueError("Unsupported icon metadata.")
    svg = b64decode(encoded, validate=True).decode("utf-8")
    return _source(dict(id=root.get("data-fsp-id"), color=root.get("data-fsp-color"), svg=svg))


def _picture_name(sid, owner, vector):
    # Ownership belongs to each picture. The same SVG/PNG pair can safely be
    # reused by independent shapes on the same or different slides.
    binding = sha256(f"{sid}/{owner}/".encode("ascii") + vector).hexdigest()[:24]
    return f"Figure icon {sid} [FSP1 {owner} {binding}]"


def _bitmaps(vectors):
    """Use one offline Chromium session for all distinct transparent fallbacks."""
    with TemporaryDirectory(prefix="fsp-icons-") as tmp:
        pages = [{"id": str(i), "width_pt": 72, "height_pt": 72, "viewbox": box,
                  "svg": svg.decode("utf-8")} for i, (svg, box) in enumerate(vectors.values())]
        render(pages, Path(tmp), ["png"], 256)
        return {key: (Path(tmp) / f"{i}.png").read_bytes() for i, key in enumerate(vectors)}


def _orientation(xf):
    if xf is None:
        return 0, False, False
    return int(xf.get("rot", 0)) % 21600000, xf.get("flipH") in TRUE, xf.get("flipV") in TRUE


def _center(xf, x, y, *, inverse=False):
    """Match the preview's flip-then-rotate about the host's center, in parent EMUs."""
    angle, horizontal, vertical = _orientation(xf)
    if not (angle or horizontal or vertical):
        return x, y
    off, ext = xf.find(_A + "off"), xf.find(_A + "ext")
    if off is None or ext is None:
        raise ValueError("Missing icon host geometry.")
    cx = int(off.get("x")) + int(ext.get("cx")) / 2
    cy = int(off.get("y")) + int(ext.get("cy")) / 2
    dx, dy = x-cx, y-cy
    theta = math.radians(angle / 60000)
    c, s = math.cos(theta), math.sin(theta)
    if inverse:
        dx, dy = dx*c + dy*s, dy*c - dx*s
    if horizontal:
        dx = -dx
    if vertical:
        dy = -dy
    if not inverse:
        dx, dy = dx*c - dy*s, dx*s + dy*c
    return cx+dx, cy+dy


def _position(pic, host, item):
    size = item.get("size")
    values = item.get("x"), item.get("y"), item.get("width", size), item.get("height", size), size
    if (not all(type(n) in (int, float) and abs(n) <= 1_000_000 and math.isfinite(n) for n in values)
            or min(values[2:]) < 1/EMU):
        raise ValueError("Invalid icon placement.")
    x, y, w, h, _ = [n * EMU for n in values]
    parent = host.find("p:spPr/a:xfrm", _NS)
    cx, cy = _center(parent, x+w/2, y+h/2)
    xf = pic.find("p:spPr/a:xfrm", _NS)
    angle, flip_x, flip_y = _orientation(parent)
    if angle:
        xf.set("rot", str(angle))
    if flip_x:
        xf.set("flipH", "1")
    if flip_y:
        xf.set("flipV", "1")
    xf.find(_A + "off").attrib.update({"x": str(round(cx-w/2)), "y": str(round(cy-h/2))})
    xf.find(_A + "ext").attrib.update({"cx": str(round(w)), "cy": str(round(h))})


def _placement(pic, host):
    parent = host.find("p:spPr/a:xfrm", _NS)
    xf = pic.find("p:spPr/a:xfrm", _NS)
    if xf is None or _orientation(xf) != _orientation(parent):
        raise ValueError("Icon orientation was changed externally.")
    off, ext = xf.find(_A + "off"), xf.find(_A + "ext")
    if off is None or ext is None:
        raise ValueError("Missing picture coordinates.")
    w, h = int(ext.get("cx")), int(ext.get("cy"))
    cx, cy = _center(parent, int(off.get("x"))+w/2, int(off.get("y"))+h/2, inverse=True)
    if min(w, h) <= 0:
        raise ValueError("Invalid picture dimensions.")
    result = dict(x=(cx-w/2)/EMU, y=(cy-h/2)/EMU, size=max(w, h)/EMU)
    if w != h:
        result.update(width=w/EMU, height=h/EMU)
    return result


@dataclass
class Picture:
    element: ET._Element
    icon: dict
    references: tuple[str, ...]
    picture_id: str

    @property
    def has_fallback(self):
        return len(self.references) == 2


def _hosts(slide):
    return {"n:" + nv.get("id"): shape for shape in slide.iter(_P + "sp")
            if (nv := shape.find("p:nvSpPr/p:cNvPr", _NS)) is not None and nv.get("id")
            and nv.get("hidden") not in TRUE}


def read_icons(parts, path, slide=None):
    """Only manage our own intact pictures. Ambiguous or replaced art stays read-only."""
    if _FSP.encode() not in parts[path] and b"[FSP1 " not in parts[path]:
        return {}
    if slide is None:
        slide = _xml(parts[path])
    hosts = _hosts(slide)
    media = _links(parts, path, "image")
    identifiers = Counter(nv.get("id") for nv in slide.iter(_P + "cNvPr"))
    found, claims = {}, Counter()
    for pic in slide.iter(_P + "pic"):
        nv = pic.find("p:nvPicPr/p:cNvPr", _NS)
        if nv is None or not nv.get("id"):
            continue
        sid, name = nv.get("id"), nv.get("name", "")
        markers = pic.findall(_MARKER, _NS)
        if nv.findall("a:extLst/a:ext", _NS):
            # A damaged or unknown extension must not fall through to the
            # secondary copy, even when the SVG itself is perfectly intact.
            if len(markers) != 1 or markers[0].get("version") != "1":
                continue
            marker = markers[0]
            key = marker.get("owner")
        else:
            match = _NAME.fullmatch(name)
            if not match:
                continue
            marker = None
            key = match[2]
        claims[key] += 1
        host = hosts.get(key)
        crop = pic.find("p:blipFill/a:srcRect", _NS)
        if (host is None or host.getparent() is not pic.getparent() or nv.get("hidden") in TRUE
                or identifiers[sid] != 1 or identifiers[key[2:]] != 1
                or (crop is not None and any(v != "0" for v in crop.attrib.values()))):
            continue
        raster, vector = pic.find(_PNG, _NS), pic.find(_VECTOR, _NS)
        if raster is None or vector is None:
            continue
        try:
            # Desktop PowerPoint may discard a:blip/@r:embed and its PNG
            # on Save As. The intact SVG and marker still identify the icon.
            png, svg = raster.get(_EMBED), vector.get(_EMBED)
            artwork = parts[media[svg]]
            if png is not None and not parts[media[png]].startswith(b"\x89PNG\r\n\x1a\n"):
                continue
            if marker is not None:
                source = _source(dict(id=marker.get("id"), svg=marker.text, color=marker.get("color")))
            else:
                source = _embedded_source(artwork)
            if marker is not None and "[FSP" not in name:
                if artwork != _vector(source)[0]:
                    continue  # Legacy marker with a plain SVG and an ordinary picture name.
            elif name != _picture_name(sid, key, artwork) or artwork != _tagged_vector(source)[0]:
                continue
            refs = (png, svg) if png is not None else (svg,)
            placement = _placement(pic, host)
        except (ValueError, TypeError, KeyError, OverflowError, ET.XMLSyntaxError):
            continue
        found[key] = Picture(pic, {**source, **placement}, refs, sid)
    return {key: item for key, item in found.items() if claims[key] == 1}


def restore_marker(nv, owner, source):
    """Add a previously verified icon's extension to its existing p:cNvPr."""
    extensions = nv.find(_A + "extLst")
    if extensions is None:
        extensions = ET.SubElement(nv, _A + "extLst")
    if any(e.get("uri") == _FSP_EXT for e in extensions):
        raise ValueError("An icon extension is already present.")
    ext = ET.SubElement(extensions, _A + "ext", uri=_FSP_EXT)
    mark = ET.SubElement(ext, f"{{{_FSP}}}icon", nsmap={"fsp": _FSP}, version="1",
                         owner=owner, id=source["id"], color=source["color"])
    mark.text = source["svg"]


def _picture(sid, owner, source, links, vector):
    pic = ET.Element(_P + "pic")
    nv = ET.SubElement(pic, _P + "nvPicPr")
    props = ET.SubElement(nv, _P + "cNvPr", id=sid, name=_picture_name(sid, owner, vector))
    restore_marker(props, owner, source)
    ET.SubElement(nv, _P + "cNvPicPr")
    ET.SubElement(nv, _P + "nvPr")
    fill = ET.SubElement(pic, _P + "blipFill")
    blip = ET.SubElement(fill, _A + "blip", {_EMBED: links[0]})
    ext = ET.SubElement(ET.SubElement(blip, _A + "extLst"), _A + "ext", uri=_SVG_EXT)
    ET.SubElement(ext, f"{{{_ASVG}}}svgBlip", {_EMBED: links[1]}, nsmap={"asvg": _ASVG})
    ET.SubElement(ET.SubElement(fill, _A + "stretch"), _A + "fillRect")
    props = ET.SubElement(pic, _P + "spPr")
    xf = ET.SubElement(props, _A + "xfrm")
    ET.SubElement(xf, _A + "off")
    ET.SubElement(xf, _A + "ext")
    ET.SubElement(ET.SubElement(props, _A + "prstGeom", prst="rect"), _A + "avLst")
    return pic


def _attach(rels, path, targets):
    used = {rel.get("Id") for rel in rels}
    links = []
    counter = 1
    for target in targets:
        while f"rId{counter}" in used:
            counter += 1
        rid = f"rId{counter}"
        ET.SubElement(rels, _REL,
                      Id=rid, Type=RT.IMAGE, Target=posixpath.relpath(target, posixpath.dirname(path)))
        links.append(rid)
        counter += 1
    return links


def _update_media(parts, vectors, include_svg, removed):
    if not vectors and not removed:
        return
    manifest = _xml(parts[_TYPES])
    if removed:
        # An unrelated picture or another slide may share either fallback.
        for name, raw in parts.items():
            if name.endswith(".rels"):
                removed.difference_update(_target(name, rel) for rel in _xml(raw) if isinstance(rel.tag, str))
        if not removed and not vectors:
            return
        for name in removed:
            del parts[name]
        for entry in list(manifest):
            if entry.get("PartName", "").lstrip("/") in removed:
                manifest.remove(entry)
    if vectors:
        png = _bitmaps(vectors)
        for base, (svg, _) in vectors.items():
            files = [(".png", png[base], "png")]
            if base in include_svg:
                files.append((".svg", svg, "svg+xml"))
            for suffix, data, kind in files:
                name = base + suffix
                parts[name] = data
                ET.SubElement(manifest, _OVERRIDE, PartName="/" + name, ContentType="image/" + kind)
    parts[_TYPES] = _bytes(manifest)


def patch_icons(parts, pending):
    """An explicit empty slide map removes all its known icons, leaving other art intact."""
    vectors, assets, include_svg, removed = {}, {}, set(), set()
    occupied = {part.casefold() for part in parts}
    changed = False
    for path, desired in pending.items():
        slide = _xml(parts[path])
        hosts = _hosts(slide)
        if not isinstance(desired, dict) or not desired.keys() <= hosts.keys():
            raise ValueError("Select an editable shape to insert an icon.")
        existing = read_icons(parts, path, slide)
        if (all(obj.has_fallback for obj in existing.values())
                and desired == {key: obj.icon for key, obj in existing.items()}):
            continue
        relname = _relname(path)
        rels = _xml(parts[relname])
        original_rels = _bytes(rels)
        unlinked = set()
        used = {int(n.get("id")) for n in slide.iter(_P + "cNvPr")}
        available_ids = (str(n) for n in count(1) if n not in used)
        for owner, old in existing.items():
            if owner not in desired:
                old.element.getparent().remove(old.element)
                unlinked.update(old.references)
        for owner, item in desired.items():
            old = existing.get(owner)
            if old and old.has_fallback and old.icon == item:
                continue
            host = hosts[owner]
            source = _source(item)
            same_art = old and all(old.icon[k] == v for k, v in source.items())
            if same_art and old.element.find(_MARKER, _NS) is None:
                restore_marker(old.element.find("p:nvPicPr/p:cNvPr", _NS), owner, source)
            if same_art and old.has_fallback:
                # Translation and resizing only require updating the picture transform.
                pic = old.element
            else:
                vector, box = _tagged_vector(source)
                digest = sha256(vector).hexdigest()
                if digest not in assets:
                    base = "ppt/media/fsp-" + digest[:24]
                    while any((base + suffix).casefold() in occupied for suffix in (".png", ".svg")):
                        base += "-1"
                    assets[digest] = base
                    vectors[base] = vector, box
                    occupied.update((base + ".png", base + ".svg"))
                base = assets[digest]
                if same_art:
                    # Restore just the compatibility bitmap. Preserve Office's
                    # picture metadata, SVG relationship, and exact geometry.
                    pic = old.element
                    link, = _attach(rels, path, (base + ".png",))
                    pic.find(_PNG, _NS).set(_EMBED, link)
                    if old.icon != item:
                        _position(pic, host, item)
                    continue
                include_svg.add(base)
                links = _attach(rels, path, (base + ".png", base + ".svg"))
                if old:
                    sid = old.picture_id
                    unlinked.update(old.references)
                else:
                    sid = next(available_ids)
                pic = _picture(sid, owner, source, links, vector)
                if old:
                    host.getparent().replace(old.element, pic)
                else:
                    host.addnext(pic)
            _position(pic, host, item)
        if unlinked:
            for element in slide.iter():
                for k, v in element.attrib.items():
                    if k.startswith(_R):
                        unlinked.discard(v)
            for rel in list(rels):
                if rel.get("Id") in unlinked:
                    target = _target(relname, rel)
                    if target.startswith("ppt/media/"):
                        removed.add(target)
                    rels.remove(rel)
        parts[path] = _bytes(slide)
        if _bytes(rels) != original_rels:
            parts[relname] = _bytes(rels)
        changed = True
    _update_media(parts, vectors, include_svg, removed)
    return changed
