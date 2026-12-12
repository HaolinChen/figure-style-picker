"""Represent outlined triangular arrowheads as editable paths for PowerPoint."""
from copy import deepcopy
import math
import re

from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path
from lxml import etree as ET


def _points(el):
    tag = ET.QName(el).localname
    if tag == "line":
        return [(float(el.get("x" + i, 0)), float(el.get("y" + i, 0))) for i in ("1", "2")]
    if tag == "polyline":
        vals = list(map(float, re.split(r"[\s,]+", el.get("points", "").strip())))
        return list(zip(vals[::2], vals[1::2], strict=True))
    if tag == "path":
        pen = RecordingPen()
        parse_path(el.get("d", ""), pen)
        if sum(op == "moveTo" for op, _ in pen.value) == 1:
            # The first/last control point gives a curved segment's endpoint tangent.
            return [p for _, pts in pen.value for p in pts if p is not None]
    raise ValueError("Use a single connected open line for a hollow arrow.")


def inherited(el, key, default=None):
    while el is not None:
        if key in el.attrib:
            return el.get(key)
        el = el.getparent()
    return default


def expand_hollow(root, markers):
    """Leave ordinary filled and open native markers for the converter."""
    count = 0
    for edge in list(root.iter()):
        for side in ("marker-start", "marker-end"):
            url = edge.get(side)
            if url is None:
                continue
            marker = markers.get(url.removeprefix("url(#").removesuffix(")"))
            if marker is None:
                continue
            head = next((node for node in marker if isinstance(node.tag, str)
                         and ET.QName(node).localname in {"path", "polygon", "polyline"}), None)
            if (head is None or head.get("fill", "").lower() not in {"#fff", "#ffffff", "white"}
                    or head.get("stroke", "none") == "none"):
                continue
            start = side == "marker-start"
            pts = _points(edge)
            if not start:
                pts.reverse()
            if not pts or not (other := next((point for point in pts if point != pts[0]), None)):
                raise ValueError("Hollow arrow endpoints must be distinct.")
            x, y = pts[0]
            angle = math.degrees(math.atan2(other[1] - y, other[0] - x))
            orient = marker.get("orient", "0")
            if orient not in ("auto", "auto-start-reverse"):
                angle = float(orient)
            elif not start or orient == "auto-start-reverse":
                angle += 180
            scale = 1.
            if marker.get("markerUnits", "strokeWidth") == "strokeWidth":
                scale = float(inherited(edge, "stroke-width", 1))
            if marker.get("viewBox"):
                _, _, w, h = map(float, re.split(r"[\s,]+", marker.get("viewBox").strip()))
                if min(w, h) <= 0:
                    raise ValueError("Invalid hollow marker dimensions.")
                scale *= min(float(marker.get("markerWidth", 3)) / w, float(marker.get("markerHeight", 3)) / h)
            rx, ry = float(marker.get("refX", 0)), float(marker.get("refY", 0))
            clone = deepcopy(head)
            clone.attrib.pop("id", None)
            clone.set("stroke-dasharray", "none")
            clone.set("stroke-width", clone.get("stroke-width", "1"))
            clone.set("transform", f'{edge.get("transform", "")} translate({x} {y}) rotate({angle}) '
                      f'scale({scale}) translate({-rx} {-ry}) {head.get("transform", "")}')
            edge.addnext(clone)
            del edge.attrib[side]
            count += 1
    return count
