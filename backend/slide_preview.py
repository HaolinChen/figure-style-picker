"""Read-only DrawingML preview. All SVG dimensions and local coordinates use points."""
from __future__ import annotations

from base64 import b64encode
import colorsys
from functools import lru_cache
from io import BytesIO
import math
import re

from lxml import etree as ET
from PIL import Image, ImageColor, ImageFont
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.slide import Slide

from .svg import clean_svg

EMU = 12700
SVG = "http://www.w3.org/2000/svg"
NS = {k: qn(k + ":x")[1:-2] for k in ("p", "a")}
TRUE = ("1", "true", "on")


def _num(x):
    if not math.isfinite(x):
        raise ValueError("Invalid numeric coordinate")
    return "0" if abs(x) < .0000005 else f"{x:.6f}".rstrip("0").rstrip(".")


def _node(parent, tag, **attrs):
    node = ET.SubElement(parent, f"{{{SVG}}}{tag}")
    for key, value in attrs.items():
        if value is not None:
            node.set(key.replace("_", "-"), _num(value) if isinstance(value, float) else str(value))
    return node


def _find(el, path):
    return None if el is None else el.find(path, NS)


def _attr(el, key, default=None):
    return default if el is None else el.get(key, default)


def _value(el, key, default=0):
    return float(_attr(el, key, default))


def _pt(el, key, default=0):
    return _value(el, key, default * EMU) / EMU


def _first(elements, key, default):
    return next((e.get(key) for e in elements if e is not None and key in e.attrib), default)


def _clamp(f):
    return min(1, max(0, f))


def _color(base, colors, default):
    """Resolve direct and scheme colours including PowerPoint's brightness controls."""
    if base is None:
        return default
    for child in base:
        key = ET.QName(child).localname
        val = child.get("val", "")
        if key == "schemeClr":
            rgb = colors.get(val, default)
        elif key == "srgbClr":
            rgb = "#" + val
        elif key == "sysClr":
            rgb = "#" + child.get("lastClr", "")
        elif key == "prstClr":
            rgb = val
        else:
            continue
        try:
            channels = tuple(i / 255 for i in ImageColor.getrgb(rgb)[:3])
        except ValueError:
            return default
        for mod in child:
            v = _value(mod, "val") / 100000
            name = ET.QName(mod).localname
            if name in ("lumMod", "lumOff", "satMod", "satOff"):
                h, light, sat = colorsys.rgb_to_hls(*channels)
                def adjust(number):
                    return _clamp(number * v if name.endswith("Mod") else number + v)
                if name.startswith("lum"):
                    light = adjust(light)
                else:
                    sat = adjust(sat)
                channels = colorsys.hls_to_rgb(h, light, sat)
            elif name in ("tint", "shade"):
                extra = 1 - v if name == "tint" else 0
                channels = tuple(_clamp(i * v + extra) for i in channels)
        return "#" + "".join(f"{round(i*255):02X}" for i in channels)
    return default


class _Theme:
    def __init__(self, slide):
        self.master = slide.slide_layout.slide_master
        self.layout_bodies = {}
        self.master_bodies = {}
        for layer, lookup, field in ((slide.slide_layout, self.layout_bodies, "idx"),
                                     (self.master, self.master_bodies, "type")):
            for shape in layer._element.findall("p:cSld/p:spTree/p:sp", NS):
                ph = _find(shape, "p:nvSpPr/p:nvPr/p:ph")
                if ph is not None:
                    lookup[ph.get(field, "0" if field == "idx" else "obj")] = _find(shape, "p:txBody")
        self.colors = dict(dk1="#000000", lt1="#FFFFFF", dk2="#44546A", lt2="#E7E6E6")
        self.fonts = {}
        self.lines = []
        try:
            xml = self.master.part.part_related_by(RT.THEME).blob
            theme = ET.fromstring(xml, parser=ET.XMLParser(resolve_entities=False, no_network=True))
            for color in theme.findall(".//a:clrScheme/*", NS):
                self.colors[ET.QName(color).localname] = _color(color, self.colors, "#000000")
            for name, code in [("major", "+mj-lt"), ("minor", "+mn-lt")]:
                latin = _find(theme, f".//a:{name}Font/a:latin")
                self.fonts[code] = _attr(latin, "typeface", "Arial")
            self.lines = theme.findall(".//a:lnStyleLst/a:ln", NS)
        except (KeyError, ET.XMLSyntaxError):
            pass
        mapping = dict(tx1="dk1", tx2="dk2", bg1="lt1", bg2="lt2")
        for owner in (self.master, slide.slide_layout, slide):
            for path in ("p:clrMap", "p:clrMapOvr/a:overrideClrMapping"):
                node = _find(owner._element, path)
                if node is not None:
                    mapping.update(node.attrib)
        self.colors.update({a: self.colors[b] for a, b in mapping.items() if b in self.colors})

    def paint(self, el, default):
        if _find(el, "a:noFill") is not None:
            return "none", None
        fill = _find(el, "a:solidFill")
        alpha = _find(fill, "*/a:alpha")
        return (_color(fill, self.colors, default),
                _clamp(_value(alpha, "val") / 100000) if alpha is not None else None)

    def geometry(self, el, props):
        fill_ref = _find(el, "p:style/a:fillRef")
        line_ref = _find(el, "p:style/a:lnRef")
        idx = int(_value(line_ref, "idx"))
        fallback = self.lines[idx-1] if 0 < idx <= len(self.lines) else None
        fill = _color(fill_ref, self.colors, "none") if _value(fill_ref, "idx") else "none"
        ink = _color(line_ref, self.colors, "none") if idx else "none"
        line = _find(props, "a:ln")
        fill, opacity = self.paint(props, fill)
        stroke, alpha = self.paint(line, ink)
        width = 0 if stroke == "none" else _pt(line, "w", _pt(fallback, "w", 1))
        cap = {"rnd": "round", "sq": "square"}.get(_attr(line, "cap"), "butt")
        dash = _attr(_find(line, "a:prstDash"), "val")
        pattern = {"dash": [4, 3], "lgDash": [8, 3], "dot": [1, 3],
                   "dashDot": [4, 3, 1, 3], "lgDashDot": [8, 3, 1, 3],
                   "lgDashDotDot": [8, 3, 1, 3, 1, 3], "sysDash": [3, 1],
                   "sysDot": [1, 1], "sysDashDot": [3, 1, 1, 1],
                   "sysDashDotDot": [3, 1, 1, 1, 1, 1]}.get(dash)
        custom = _find(line, "a:custDash")
        if custom is not None:
            pattern = [_value(v, k) / 100000 for v in custom for k in ("d", "sp")]
        return dict(fill=fill, fill_opacity=opacity, stroke=stroke, stroke_opacity=alpha,
                    stroke_width=width, stroke_linecap=cap,
                    stroke_linejoin="round" if _find(line, "a:round") is not None else "miter",
                    stroke_dasharray=" ".join(_num(v * width) for v in pattern) if pattern else None)


def _marker(defs, line, edge, sid, color):
    spec = _find(line, "a:headEnd" if edge == "start" else "a:tailEnd")
    arrow = _attr(spec, "type", "none")
    if arrow == "none" or color == "none":
        return None
    sizes = {"sm": 3, "med": 4.5, "lg": 6}
    w = sizes.get(spec.get("len"), 4.5)
    h = sizes.get(spec.get("w"), 4.5)
    key = f"m-{sid}-{edge}"
    start = edge == "start"
    tip, tail = (0, w) if start else (w, 0)
    marker = _node(defs, "marker", id=key, markerWidth=w, markerHeight=h,
                   refX=tip, refY=h/2, orient="auto", markerUnits="strokeWidth",
                   viewBox=f"0 0 {w} {h}", overflow="visible")
    if arrow == "oval":
        _node(marker, "ellipse", cx=w/2, cy=h/2, rx=w/2, ry=h/2, fill=color)
    else:
        path = f"M {tail} 0 L {tip} {h/2} L {tail} {h}"
        if arrow == "diamond":
            path = f"M 0 {h/2} L {w/2} 0 L {w} {h/2} L {w/2} {h}"
        elif arrow == "stealth":
            path += f" L {(3*tail+tip)/4} {h/2}"
        if arrow == "arrow":
            _node(marker, "path", d=path, fill="none", stroke=color, stroke_width=1)
        else:
            _node(marker, "path", d=path + " Z", fill=color, stroke="none")
    return f"url(#{key})"


def _transform(xf, box, grouped):
    """Apply child-space translation, scale, reflection and rotation in that order."""
    x, y, w, h = box
    cx, cy = x+w/2, y+h/2
    angle = _value(xf, "rot") / 60000
    flip_x = _attr(xf, "flipH") in TRUE
    flip_y = _attr(xf, "flipV") in TRUE
    transforms = []
    if angle:
        transforms.append(f"rotate({_num(angle)} {_num(cx)} {_num(cy)})")
    if flip_x or flip_y:
        transforms.append(f"translate({_num(2*cx if flip_x else 0)} {_num(2*cy if flip_y else 0)}) "
                          f"scale({-1 if flip_x else 1} {-1 if flip_y else 1})")
    if grouped:
        off, ext = _find(xf, "a:chOff"), _find(xf, "a:chExt")
        sw, sh = _pt(ext, "cx"), _pt(ext, "cy")
        sx, sy = (w/sw if sw else 1), (h/sh if sh else 1)
        dx, dy = x - _pt(off, "x") * sx, y - _pt(off, "y") * sy
        if (dx, dy, sx, sy) != (0, 0, 1, 1):
            transforms.append(f"translate({_num(dx)} {_num(dy)}) scale({_num(sx)} {_num(sy)})")
    return " ".join(transforms) or None


def _arc(op, current, sx, sy):
    """DrawingML stores radial angles, not SVG endpoint coordinates."""
    a, b = _value(op, "wR"), _value(op, "hR")
    first = _value(op, "stAng") / 60000
    span = _value(op, "swAng") / 60000
    if a <= 0 or b <= 0 or abs(span) > 360:
        raise ValueError("Invalid arc")

    def offset(degrees):
        angle = math.radians(degrees)
        dx, dy = math.cos(angle), math.sin(angle)
        radius = a*b / math.hypot(b*dx, a*dy)
        return radius * dx * sx, radius * dy * sy

    dx, dy = offset(first)
    cx, cy = current[0]-dx, current[1]-dy
    # A full revolution needs two SVG arcs because its endpoints coincide.
    parts = 2 if abs(span) > 180 else 1
    for i in range(1, parts+1):
        dx, dy = offset(first + i*span/parts)
        yield ("A", _num(a*sx), _num(b*sy), "0", "0", "1" if span > 0 else "0"), (cx+dx, cy+dy)


def _custom(paths, box):
    x, y, w, h = box
    commands = []
    for path in paths:
        sx = w / (_value(path, "w") or w * EMU or 1)
        sy = h / (_value(path, "h") or h * EMU or 1)
        current = (x, y)
        for op in path:
            if op.tag == qn("a:arcTo"):
                for args, current in _arc(op, current, sx, sy):
                    commands.extend((*args, _num(current[0]), _num(current[1])))
                continue
            cmd = {"moveTo": "M", "lnTo": "L", "cubicBezTo": "C",
                   "quadBezTo": "Q", "close": "Z"}.get(ET.QName(op).localname)
            if not cmd:
                raise ValueError("Unsupported path operation")
            commands.append(cmd)
            for point in op:
                current = (x + _value(point, "x") * sx, y + _value(point, "y") * sy)
                commands.extend((_num(current[0]), _num(current[1])))
    return " ".join(commands)


def _geometry(parent, props, kind, box, attrs):
    x, y, w, h = box
    kind = {"flowChartProcess": "rect", "flowChartDecision": "diamond",
            "flowChartConnector": "ellipse", "flowChartData": "parallelogram"}.get(kind, kind)
    paths = props.findall("a:custGeom/a:pathLst/a:path", NS)
    if paths:
        paints = {(p.get("fill", "norm"), p.get("stroke", "1")) for p in paths}
        if len(paints) != 1:
            raise ValueError("Mixed styles")
        if paths[0].get("fill") == "none":
            attrs["fill"] = "none"
        if paths[0].get("stroke") in ("0", "false"):
            attrs["stroke"] = "none"
        return _node(parent, "path", d=_custom(paths, box), **attrs)
    if kind in ("line", "lineInv", "straightConnector1"):
        attrs["fill"] = "none"
        first, last = (x+w, x) if kind == "lineInv" else (x, x+w)
        return _node(parent, "line", x1=first, y1=y, x2=last, y2=y+h, **attrs)
    adj = _attr(_find(props, "a:prstGeom/a:avLst/a:gd"), "fmla", "").split()
    if kind in ("bentConnector2", "bentConnector3"):
        attrs["fill"] = "none"
        ratio = float(adj[1])/100000 if len(adj) == 2 else .5
        mid = x+w if kind == "bentConnector2" else x+w*ratio
        return _node(parent, "path", d=f"M{x} {y} H{mid} V{y+h} H{x+w}", **attrs)
    if kind == "ellipse":
        return _node(parent, "ellipse", cx=x+w/2, cy=y+h/2, rx=w/2, ry=h/2, **attrs)
    polygons = {"triangle": [(0,1),(.5,0),(1,1)], "rtTriangle": [(0,0),(1,1),(0,1)],
                "diamond": [(0,.5),(.5,0),(1,.5),(.5,1)],
                "hexagon": [(0,.5),(.25,0),(.75,0),(1,.5),(.75,1),(.25,1)],
                "parallelogram": [(0,1),(.25,0),(1,0),(.75,1)]}
    if kind in polygons:
        points = " ".join(f"{_num(x+w*i)},{_num(y+h*j)}" for i, j in polygons[kind])
        return _node(parent, "polygon", points=points, **attrs)
    if kind not in ("rect", "roundRect", "flowChartTerminator"):
        raise ValueError("Unsupported preset")
    radius = min(w,h) / 2 if kind == "flowChartTerminator" else 0
    if kind == "roundRect":
        ratio = float(adj[1])/100000 if len(adj) == 2 else 1/6
        radius = min(w, h) * min(.5, max(0, ratio))
    return _node(parent, "rect", x=x, y=y, width=w, height=h, rx=radius, ry=radius, **attrs)


@lru_cache(maxsize=12)
def _metrics(bold, italic):
    # Never treat a document's font name as a local file path.
    suffix = ("bi" if italic else "bd") if bold else "i" if italic else ""
    for face in ["arial" + suffix + ".ttf", "LiberationSans-Regular.ttf"]:
        try:
            return ImageFont.truetype(face, 64)
        except OSError:
            continue
    return ImageFont.load_default(size=64)


def _measure(text, style):
    font = _metrics(style["font_weight"] == "bold", style["font_style"] == "italic")
    return font.getlength(text) * style["font_size"] / 64


def _spacing(props, name, base, fallback):
    spacing = _find(props, "a:" + name)
    if spacing is None:
        return fallback
    fixed = _find(spacing, "a:spcPts")
    if fixed is not None:
        return _value(fixed, "val") / 100
    return base * _value(_find(spacing, "a:spcPct"), "val", 100000) / 100000


def _run_style(run, context, ref, theme, factor):
    props = [_find(run, "a:rPr")] + [_find(p, "a:defRPr") for p in context]
    font = _first([_find(p, "a:latin") for p in props], "typeface",
                  "+mj-lt" if _attr(ref, "idx") == "major" else "+mn-lt")
    family = theme.fonts.get(font, font)
    if not re.fullmatch(r"[\w '.-]{1,100}", family):
        family = "Arial"
    color = _color(ref, theme.colors, theme.colors["tx1"])
    opacity = None
    for prop in props:
        if _find(prop, "a:solidFill") is not None or _find(prop, "a:noFill") is not None:
            color, opacity = theme.paint(prop, color)
            break
    size = float(_first(props, "sz", "1800")) * factor / 100
    return dict(font_family=family, font_size=size, fill=color, fill_opacity=opacity,
                font_weight="bold" if _first(props, "b", "0") in TRUE else "normal",
                font_style="italic" if _first(props, "i", "0") in TRUE else "normal",
                text_decoration="underline" if _first(props, "u", "none") != "none" else None)


def _wrap(runs, width, wrapping):
    """Preserve the source run index across explicit and automatic line breaks."""
    line = []
    cursor = 0
    for text, style in runs:
        if text is None:
            yield line
            line, cursor = [], 0
            continue
        if not text:
            continue
        length = _measure(text, style)
        if not wrapping or length + cursor <= width + .5:
            line.append((text, style, length))
            cursor += length
            continue
        for piece in re.findall(r"\S+\s*|\s+", text):
            length = _measure(piece, style)
            if line and cursor + length > width + .5:
                yield line
                line, cursor = [], 0
            if line and line[-1][1] is style:
                previous, _, pos = line.pop()
                line.append((previous+piece, style, pos+length))
            else:
                line.append((piece, style, length))
            cursor += length
    yield line


def _text(group, el, sid, box, theme, warn):
    body = _find(el, "p:txBody")
    if body is None or _find(body, ".//a:t") is None:
        return
    props = _find(body, "a:bodyPr")
    x, y, w, h = box
    left, top = _pt(props, "lIns", 7.2), _pt(props, "tIns", 3.6)
    right, bottom = _pt(props, "rIns", 7.2), _pt(props, "bIns", 3.6)
    scale = _value(_find(props, "a:normAutofit"), "fontScale", 100000) / 100000
    ref = _find(el, "p:style/a:fontRef")
    placeholder = _find(el, "p:nvSpPr/p:nvPr/p:ph")
    ph = _attr(placeholder, "type", "obj")
    title = ph in ("title", "ctrTitle")
    style = "titleStyle" if title else "bodyStyle" if ph in ("body", "obj", "subTitle") else "otherStyle"
    bodies = [body]
    if placeholder is not None:
        master_key = "title" if title else "body" if style == "bodyStyle" else ph
        bodies += [theme.layout_bodies.get(placeholder.get("idx", "0")),
                   theme.master_bodies.get(master_key)]
    anchor = _first([_find(b, "a:bodyPr") for b in bodies], "anchor", "t")
    if _attr(props, "vert", "horz") != "horz":
        warn("vertical text is approximated")
    angle = _value(props, "rot") / 60000
    transform = f"rotate({_num(angle)} {_num(x+w/2)} {_num(y+h/2)})" if angle else None
    lines = []
    cursor = 0
    index = 0
    for para_num, paragraph in enumerate(body.findall("a:p", NS)):
        pp = _find(paragraph, "a:pPr")
        level = int(_attr(pp, "lvl", 0)) + 1
        context = [pp, *(_find(b, f"a:lstStyle/a:lvl{level}pPr") for b in bodies)]
        if placeholder is not None:
            context.append(_find(theme.master._element, f"p:txStyles/p:{style}/a:lvl{level}pPr"))
        align = _first(context, "algn", "ctr" if title else "l")
        start = x + left + _pt(pp, "marL")
        end = x + w - right - _pt(pp, "marR")
        runs = []
        ordinal = 0
        for run in paragraph:
            if run.tag == qn("a:br"):
                runs.append((None, None))
            if run.tag not in (qn("a:r"), qn("a:fld")):
                continue
            attrs = _run_style(run, context, ref, theme, scale)
            attrs.update(data_pptx_id=sid, data_paragraph=para_num)
            if run.tag == qn("a:r"):
                attrs.update(data_pptx_run=index, data_run=ordinal)
                index += 1
                ordinal += 1
            else:
                attrs["data_readonly"] = "true"
            text = run.findtext("a:t", "", NS)
            runs.append((text, attrs))
        wrapping = _attr(props, "wrap", "square") != "none" and end > start
        for number, parts in enumerate(_wrap(runs, end-start, wrapping)):
            size = max((p[1]["font_size"] for p in parts), default=18)
            height = _spacing(pp, "lnSpc", size * 1.15, size * 1.15)
            if number == 0:
                cursor += _spacing(pp, "spcBef", size, 0)
            lines.append((parts, align, start, end, cursor + height/2 + size*.35))
            cursor += height
        cursor += _spacing(pp, "spcAft", size, 0)
    spare = h - top - bottom - cursor
    shift = y + top + spare * {"ctr": .5, "b": 1}.get(anchor, 0)
    for parts, align, start, end, baseline in lines:
        # Single runs can use browser-native anchoring. For mixed formatting keep
        # each run individually addressable and place it at its own advance.
        ratio = {"ctr": .5, "r": 1}.get(align, 0)
        pos = start + ratio * (end - start)
        text_anchor = {0: "start", .5: "middle", 1: "end"}[ratio]
        if len(parts) > 1:
            pos -= ratio * sum(item[2] for item in parts)
            text_anchor = "start"
        for value, attrs, advance in parts:
            text = _node(group, "text", x=pos, y=shift + baseline, text_anchor=text_anchor,
                         transform=transform, **attrs)
            text.set("{http://www.w3.org/XML/1998/namespace}space",
                     "preserve")
            text.text = value
            pos += advance


def _picture(slide, el, group, sid, box, defs, budget):
    """Accept only verified internal bitmaps and never dereference linked media."""
    blip = _find(el, "p:blipFill/a:blip")
    key = _attr(blip, qn("r:embed"))
    if not key:
        raise ValueError("Missing internal image")
    rel = slide.part.rels[key]
    if rel.is_external or rel.reltype != RT.IMAGE:
        raise ValueError("Not an internal image")
    data = rel.target_part.blob
    if not data or len(data) > budget:
        raise ValueError("Image too large")
    with Image.open(BytesIO(data), formats=("PNG", "JPEG", "GIF", "WEBP")) as img:
        if img.width * img.height > 32_000_000:
            raise ValueError("Image too large")
        kind = img.format.lower()
        img.verify()
    x, y, w, h = box
    crop = _find(el, "p:blipFill/a:srcRect")
    if crop is not None:
        left, top, right, bottom = [_value(crop, k) / 100000 for k in ("l", "t", "r", "b")]
        if left + right >= 1 or top + bottom >= 1:
            raise ValueError("Invalid image crop")
        clip = _node(defs, "clipPath", id=f"clip-{sid}")
        _node(clip, "rect", x=x, y=y, width=w, height=h)
        group.set("clip-path", f"url(#clip-{sid})")
        w, h = w / (1-left-right), h / (1-top-bottom)
        x, y = x-left*w, y-top*h
    _node(group, "image", data_pptx_id=sid, x=x, y=y, width=w, height=h,
          preserveAspectRatio="none", href=f"data:image/{kind};base64," + b64encode(data).decode())
    return len(data)


def _box(shape, xf):
    off, ext = _find(xf, "a:off"), _find(xf, "a:ext")
    if off is not None and ext is not None:
        return _pt(off, "x"), _pt(off, "y"), _pt(ext, "cx"), _pt(ext, "cy")
    # Placeholder geometry can be inherited from the layout or slide master.
    return tuple((getattr(shape, k) or 0) / EMU for k in ("left", "top", "width", "height"))


def _placeholder(group, box):
    group.set("data-readonly", "true")
    x, y, w, h = box
    _node(group, "rect", x=x, y=y, width=w, height=h, fill="#F5F7F9",
          stroke="#64748B", stroke_width=.75, stroke_dasharray="3 2")
    if w > 80 and h > 14:
        _node(group, "text", x=x+w/2, y=y+h/2+3, font_size=9,
              fill="#475569", text_anchor="middle").text = "Preview unavailable"


def preview(slide: Slide, width_pt: float, height_pt: float, *, managed=()) -> tuple[str, list[str]]:
    """Produce an editable projection, keyed by the original shape and text run IDs."""
    if any(not math.isfinite(n) or n <= 0 for n in (width_pt, height_pt)):
        raise ValueError("Invalid slide dimensions")
    width, height = _num(width_pt), _num(height_pt)
    root = ET.Element(f"{{{SVG}}}svg", nsmap={None: SVG}, viewBox=f"0 0 {width} {height}",
                      width=width+"pt", height=height+"pt")
    defs = _node(root, "defs")
    warnings = []
    theme = _Theme(slide)
    remaining = 4 * 1024 * 1024
    seen = set()
    background = _find(slide._element, "p:cSld/p:bg/p:bgPr")
    if background is not None:
        paint, opacity = theme.paint(background, "none")
        if paint != "none":
            group = _node(root, "g", id="a:paper", data_readonly="true")
            _node(group, "rect", width=width, height=height, fill=paint, fill_opacity=opacity)
        else:
            warnings.append("Complex slide background omitted from preview.")

    def draw(shape, parent, depth=0):
        nonlocal remaining
        if depth > 90:
            raise ValueError("Shape group nesting exceeds preview limits")
        el = shape._element
        tag = ET.QName(el).localname
        sid = str(shape.shape_id)
        if sid in seen:
            raise ValueError("Duplicate shape ID on the same slide")
        seen.add(sid)
        if tag == "pic" and sid in managed:
            return
        if _attr(_find(el, "*/p:cNvPr"), "hidden") in TRUE:
            return
        grouped = tag == "grpSp"
        props = _find(el, "p:grpSpPr" if grouped else "p:spPr")
        xf = _find(props, "a:xfrm")
        box = _box(shape, xf)
        kind = _attr(_find(props, "a:prstGeom"), "prst", "rect")
        is_edge = (tag == "cxnSp" or kind in ("line", "lineInv")
                   or _find(props, "a:ln/a:headEnd") is not None
                   or _find(props, "a:ln/a:tailEnd") is not None)
        prefix = "c" if grouped else "e" if is_edge else "n"
        group = _node(parent, "g", id=f"{prefix}:{sid}", data_shape_id=sid,
                      transform=_transform(xf, box, grouped))

        def warn(message):
            warnings.append(f"Shape {sid}: {message}.")

        if grouped:
            for child in shape.shapes:
                draw(child, group, depth+1)
            return
        if tag == "pic":
            group.set("data-readonly", "true")
            try:
                remaining -= _picture(slide, el, group, sid, box, defs, remaining)
            except (KeyError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                _placeholder(group, box)
                warn("linked, invalid, large or unsupported image omitted")
            return
        if tag not in ("sp", "cxnSp") or props is None:
            _placeholder(group, box)
            warn("complex object shown as a placeholder")
            return

        attrs = theme.geometry(el, props)
        attrs["data_pptx_id"] = sid
        for special in ("a:gradFill", "a:pattFill", "a:blipFill", "a:ln/a:gradFill"):
            if _find(props, special) is not None:
                group.set("data-readonly", "true")
                warn("complex fill approximated")
                break
        for edge in ("start", "end"):
            attrs["marker_"+edge] = _marker(defs, _find(props, "a:ln"), edge, sid, attrs["stroke"])
        try:
            _geometry(group, props, kind, box, attrs)
        except (ValueError, ZeroDivisionError):
            _placeholder(group, box)
            warn("complex geometry approximated")
        _text(group, el, sid, box, theme, warn)

    for shape in slide.shapes:
        draw(shape, root)
    return clean_svg(ET.tostring(root, encoding="unicode")), warnings
