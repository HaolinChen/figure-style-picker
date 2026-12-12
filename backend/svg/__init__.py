"""Static SVG for preview and rendering. Invalid input fails as a whole."""
import base64
import re
from xml.etree import ElementTree as ET

import tinycss2
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

MAX_BYTES = 8 * 1024 * 1024
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
XML = "http://www.w3.org/XML/1998/namespace"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)

_ELEMENTS = set("""
svg g defs title desc style path text tspan textPath line polyline polygon rect
circle ellipse marker symbol use mask clipPath pattern linearGradient radialGradient
stop filter feBlend feColorMatrix feComponentTransfer feComposite feDropShadow
feOffset feFlood feGaussianBlur feMerge feMergeNode feFuncA feFuncB feFuncG
feFuncR feMorphology image
""".split())
_PROPERTIES = set("""
alignment-baseline baseline-shift clip clip-path clip-rule color color-interpolation
color-interpolation-filters color-rendering direction display dominant-baseline
fill fill-opacity fill-rule filter flood-color flood-opacity font font-family
font-feature-settings font-kerning font-size font-size-adjust font-stretch
font-style font-variant font-weight image-rendering isolation letter-spacing
lighting-color marker marker-end marker-mid marker-start mask mask-type
mix-blend-mode opacity overflow paint-order pointer-events shape-rendering
stop-color stop-opacity stroke stroke-dasharray stroke-dashoffset stroke-linecap
stroke-linejoin stroke-miterlimit stroke-opacity stroke-width text-anchor
text-decoration text-rendering transform transform-origin unicode-bidi
vector-effect visibility white-space word-spacing writing-mode
""".split())
_FUNCTIONS = set("""
rgb rgba hsl hsla calc min max clamp translate translatex translatey rotate
matrix scale scalex scaley skew skewx skewy blur brightness contrast grayscale
hue-rotate invert opacity saturate sepia drop-shadow polygon inset circle ellipse
""".split())
_FRAGMENT = re.compile(r"#[\w.:-]+")
_RASTER = re.compile(r"data:image/(png|jpeg|jpg|gif|webp);base64,([A-Za-z0-9+/=\s]+)", re.I)


def _local(value: str) -> None:
    if not _FRAGMENT.fullmatch(value):
        raise ValueError("Only local SVG fragment references are allowed")


def _image(value: str) -> None:
    match = _RASTER.fullmatch(value)
    if not match:
        raise ValueError("Images must be embedded raster data")
    data = base64.b64decode("".join(match[2].split()), validate=True)
    signatures = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff",
                  "jpg": b"\xff\xd8\xff", "gif": b"GIF8", "webp": b"RIFF"}
    kind = match[1].lower()
    if not data.startswith(signatures[kind]) or (kind == "webp" and data[8:12] != b"WEBP"):
        raise ValueError("Image does not match its type")


def _values(tokens) -> None:
    for token in tokens:
        if token.type == "url":
            _local(token.value)
        elif token.type == "function":
            args = [x for x in token.arguments if x.type not in ("whitespace", "comment")]
            if token.lower_name == "url" and len(args) == 1 and args[0].type == "string":
                _local(args[0].value)
            elif token.lower_name in _FUNCTIONS:
                _values(args)
            else:
                raise ValueError("Unsupported CSS function")
        elif token.type not in {"ident", "hash", "string", "literal", "number",
                                "percentage", "dimension", "whitespace", "comment"}:
            raise ValueError("Unexpected CSS token")


def _declarations(css) -> None:
    for item in tinycss2.parse_declaration_list(css, skip_whitespace=True, skip_comments=True):
        if item.type != "declaration" or item.lower_name not in _PROPERTIES:
            raise ValueError("Unsupported CSS declaration")
        _values(item.value)


def _stylesheet(css: str) -> None:
    for rule in tinycss2.parse_stylesheet(css, skip_whitespace=True, skip_comments=True):
        if rule.type != "qualified-rule":
            raise ValueError("CSS at-rules are disabled")
        _values(rule.prelude)
        _declarations(rule.content)


def clean_svg(raw: str) -> str:
    """Return a self-contained, reserialized SVG. Never return the original bytes."""
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Invalid or oversized SVG")
    if re.search(r"<\?(?!xml\s)", raw, re.I):
        raise ValueError("XML processing instructions are disabled")
    try:
        root = SafeET.fromstring(raw, forbid_dtd=True)
        if root.tag not in ("svg", f"{{{SVG}}}svg"):
            raise ValueError("Expected an SVG root")
        pending = [(root, 0)]
        while pending:
            el, depth = pending.pop()
            if depth > 96:
                raise ValueError("SVG tree too deep")
            tag = el.tag.removeprefix(f"{{{SVG}}}")
            if tag not in _ELEMENTS:
                raise ValueError("Unsupported SVG element")
            el.tag = f"{{{SVG}}}{tag}"
            if tag == "style":
                if len(el):
                    raise ValueError("Unexpected children in style")
                _stylesheet(el.text or "")
            for key, value in list(el.attrib.items()):
                name = key.rsplit("}", 1)[-1].lower()
                if name.startswith("on") or name in {"base", "src", "srcset", "action"}:
                    raise ValueError("Unsafe SVG attribute")
                if name == "href":
                    if key not in ("href", f"{{{XLINK}}}href"):
                        raise ValueError("Unexpected reference namespace")
                    if tag == "image" and not value.startswith("#"):
                        _image(value)
                    else:
                        _local(value)
                elif key.startswith("{") and key not in (f"{{{XML}}}space", f"{{{XML}}}lang"):
                    del el.attrib[key]  # Strip editor-specific metadata.
                elif name == "style":
                    _declarations(value)
                elif (not name.startswith(("data-", "aria-"))
                      and ("(" in value or "\\" in value)):
                    # Presentation attributes outside the CSS property list
                    # (such as cursor) can also load external resources.
                    _values(tinycss2.parse_component_value_list(value))
            pending.extend((child, depth + 1) for child in el)
        return ET.tostring(root, encoding="unicode")
    except (DefusedXmlException, ET.ParseError, RecursionError) as exc:
        raise ValueError("Invalid or unsafe SVG") from exc
