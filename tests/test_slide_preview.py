"""Projection tests build synthetic presentations in memory and never require Office."""
from io import BytesIO
import base64

from lxml import etree as ET
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt
import pytest

from backend.slide_preview import preview
from backend.svg import clean_svg


def blank():
    deck = Presentation()
    return deck.slides.add_slide(deck.slide_layouts[6])


def render(slide):
    original = slide._element.xml
    raw, issues = preview(slide, 720, 540)
    assert original == slide._element.xml
    assert clean_svg(raw) == raw
    assert preview(slide, 720, 540) == (raw, issues)
    return ET.fromstring(raw.encode()), issues


def by_id(root, shape):
    return root.find(f".//*[@data-shape-id='{shape.shape_id}']")


def test_round_rect_and_runs_are_mapped_without_mutating_the_slide():
    slide = blank()
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(10), Pt(20), Pt(120), Pt(64))
    shape.adjustments[0] = .25
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string("17BDF0")
    shape.line.width = Pt(1.25)
    shape.line.color.rgb = RGBColor.from_string("5F5F5F")
    frame = shape.text_frame
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.word_wrap = False
    p = frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.add_run().text = ""
    run = p.add_run()
    run.text = "One & two"
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.name = "Arial"
    run.font.color.rgb = RGBColor.from_string("010203")
    p = frame.add_paragraph()
    p.alignment = PP_ALIGN.RIGHT
    p.add_run().text = "Three"
    root, warnings = render(slide)
    assert not warnings
    assert root.get("viewBox") == "0 0 720 540"
    group = by_id(root, shape)
    assert group.get("id") == f"n:{shape.shape_id}"
    rect = group.find("{*}rect")
    assert [rect.get(k) for k in ("x", "y", "width", "height", "rx", "ry")] == [
        "10", "20", "120", "64", "16", "16"]
    assert [rect.get(k) for k in ("fill", "stroke", "stroke-width")] == [
        "#17BDF0", "#5F5F5F", "1.25"]
    a, b = group.findall("{*}text")
    assert all(x.get("data-pptx-id") == str(shape.shape_id) for x in (rect, a, b))
    assert a.get("data-pptx-run") == "1" and b.get("data-pptx-run") == "2"
    assert a.text == "One & two" and b.text == "Three"
    assert a.get("font-weight") == "bold" and a.get("font-size") == "12"
    assert a.get("fill") == "#010203" and a.get("font-family") == "Arial"
    assert a.get("text-anchor") == "middle" and a.get("x") == "70"
    assert b.get("text-anchor") == "end"
    assert float(a.get("y")) < float(b.get("y"))


def test_nested_group_transforms_and_connector_markers():
    slide = blank()
    outer = slide.shapes.add_group_shape()
    inner = outer.shapes.add_group_shape()
    edge = inner.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(70), Pt(5), Pt(10), Pt(45))
    edge.line.width = Pt(1)
    edge.line.color.rgb = RGBColor.from_string("304050")
    line = edge._element.xpath("./p:spPr/a:ln")[0]
    dash = ET.SubElement(line, qn("a:custDash"))
    ET.SubElement(dash, qn("a:ds"), d="375000", sp="250000")
    ET.SubElement(line, qn("a:headEnd"), type="arrow")
    ET.SubElement(line, qn("a:tailEnd"), type="triangle")
    inner.rotation = 30
    outer.width, outer.height = Pt(120), Pt(120)
    outer.left, outer.top = Pt(30), Pt(10)
    root, warnings = render(slide)
    assert not warnings
    a = by_id(root, outer)
    b = by_id(a, inner)
    group = by_id(b, edge)
    assert a.get("transform") == "translate(10 -5) scale(2 3)"
    assert b.get("transform") == "rotate(30 40 25)"
    assert "scale(-1 1)" in group.get("transform")
    assert group.get("id") == f"e:{edge.shape_id}"
    path = group.find("{*}line")
    assert path.get("stroke-dasharray") == "3.75 2.5"
    for key in ("marker-start", "marker-end"):
        ref = path.get(key)
        assert ref.startswith("url(#")
        assert root.find(f".//*[@id='{ref[5:-1]}']") is not None


def test_custom_path_and_scaled_coordinates():
    slide = blank()
    path = slide.shapes.build_freeform(0, 0, scale=Pt(1))
    path.add_line_segments([(30, 0), (30, 20), (10, 20)], close=False)
    shape = path.convert_to_shape(Pt(25), Pt(10))
    shape.width = Pt(60)
    shape.fill.background()
    root, warnings = render(slide)
    assert not warnings
    geometry = by_id(root, shape).find("{*}path")
    assert geometry.get("d") == "M 25 10 L 85 10 L 85 30 L 45 30"
    assert geometry.get("fill") == "none"


def test_layout_and_theme():
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    title = slide.shapes.title
    title.text = "Project outline"
    subtitle = slide.placeholders[1]
    subtitle.text = "A short subtitle"
    item = slide.shapes.add_shape(MSO_SHAPE.OVAL, Pt(10), Pt(20), Pt(80), Pt(60))
    item.fill.solid()
    item.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_1
    item.fill.fore_color.brightness = .5
    item.line.fill.background()
    root, warnings = render(slide)
    assert not warnings
    text = by_id(root, title).find("{*}text")
    assert text.get("x") == "360"
    assert text.get("font-size") == "44"
    assert float(text.get("y")) == pytest.approx(title.top.pt + title.height.pt/2 + 44*.35)
    assert by_id(root, subtitle).find("{*}text").get("text-anchor") == "middle"
    geometry = by_id(root, item).find("{*}ellipse")
    assert geometry.get("stroke") == "none"
    assert geometry.get("fill") == "#A7C0DE"


def test_compound_custom_geometry_supports_curves_and_arcs():
    slide = blank()
    drawing = slide.shapes.build_freeform(0, 0, scale=Pt(1))
    drawing.add_line_segments([(80, 0), (80, 40), (0, 40)])
    shape = drawing.convert_to_shape()
    path = shape._element.xpath(".//a:path")[0]
    path.clear()
    path.set("w", "80")
    path.set("h", "40")
    for tag, pts in (("moveTo", [(0, 0)]), ("quadBezTo", [(10, 10), (20, 0)]),
                     ("cubicBezTo", [(20, 10), (30, 10), (40, 0)])):
        op = ET.SubElement(path, qn("a:" + tag))
        for x, y in pts:
            ET.SubElement(op, qn("a:pt"), x=str(x), y=str(y))
    ET.SubElement(path, qn("a:arcTo"), wR="10", hR="15", stAng="0", swAng="21600000")
    ET.SubElement(path, qn("a:close"))
    root, warnings = render(slide)
    assert not warnings
    assert by_id(root, shape).find("{*}path").get("d") == (
        "M 0 0 Q 10 10 20 0 C 20 10 30 10 40 0 A 10 15 0 0 1 20 0 A 10 15 0 0 1 40 0 Z")


def test_readonly_fill_and_text_wrapping():
    slide = blank()
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(10), Pt(10), Pt(100), Pt(90))
    shape.fill.gradient()
    shape.text_frame.word_wrap = True
    shape.text = "First second third fourth"
    root, warnings = render(slide)
    assert len(warnings) == 1
    group = by_id(root, shape)
    assert group.get("data-readonly") == "true"
    labels = group.findall("{*}text")
    assert len(labels) > 1
    assert all(node.get("data-pptx-run") == "0" for node in labels)
    assert "".join(node.text for node in labels) == shape.text


def test_picture_is_embedded_and_crop_is_local():
    slide = blank()
    stream = BytesIO()
    Image.new("RGB", (10, 10), "green").save(stream, format="PNG")
    picture = slide.shapes.add_picture(stream, Pt(10), Pt(10), Pt(50), Pt(50))
    picture.crop_left = .5
    root, warnings = render(slide)
    assert not warnings
    group = by_id(root, picture)
    assert group.get("data-readonly") == "true"
    image = group.find("{*}image")
    assert image.get("width") == "100" and image.get("x") == "-40"
    assert group.get("clip-path", "").startswith("url(#clip-")
    assert base64.b64decode(image.get("href").split(",", 1)[1]) == stream.getvalue()
    blip = picture._element.xpath(".//a:blip")[0]
    del blip.attrib[qn("r:embed")]
    blip.set(qn("r:link"), "rIdMissing")
    root, warnings = render(slide)
    assert warnings
    assert by_id(root, picture).find("{*}image") is None


def test_unsupported_object_does_not_obscure_other_shapes():
    slide = blank()
    table = slide.shapes.add_table(2, 2, Pt(3), Pt(5), Pt(110), Pt(80))
    sibling = slide.shapes.add_textbox(Pt(13), Pt(98), Pt(150), Pt(40))
    sibling.text = "Another object"
    root, warnings = render(slide)
    assert len(warnings) == 1 and str(table.shape_id) in warnings[0]
    assert by_id(root, table).get("data-readonly") == "true"
    assert by_id(root, sibling).find("{*}text").text == sibling.text


@pytest.mark.parametrize("size", [0, -1, float("nan"), float("inf")])
def test_invalid_dimensions(size):
    with pytest.raises(ValueError):
        preview(blank(), 100, size)
