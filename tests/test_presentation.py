"""Native PowerPoint package tests use synthetic in-memory presentations."""
from io import BytesIO
from zipfile import ZipFile

import pytest
from lxml import etree as ET
from PIL import Image
from pptx import Presentation
from pptx.chart.data import ChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.util import Pt

from backend import presentation
from backend.presentation import inspect_deck, write_deck


def _save(ppt):
    result = BytesIO()
    ppt.save(result)
    return result.getvalue()


def _members(data):
    with ZipFile(BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _pack(members):
    result = BytesIO()
    with ZipFile(result, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return result.getvalue()


@pytest.fixture
def deck():
    ppt = Presentation()
    for index in (1, 2):
        slide = ppt.slides.add_slide(ppt.slide_layouts[6])
        slide.name = f"Card {index}"
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(25), Pt(20), Pt(120), Pt(40))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string("123456")
        box.line.width = Pt(2)
        box.line.color.rgb = RGBColor.from_string("102030")
        for text in (f"Label {index}", " units"):
            run = box.text_frame.paragraphs[0].add_run()
            run.text = text
            run.font.name = "Arial"
            run.font.size = Pt(12)
            run.font.bold = True
            run.font.color.rgb = RGBColor.from_string("111111")
        edge = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(145), Pt(40), Pt(245), Pt(40))
        edge.line.width = Pt(1)
        edge.line.color.rgb = RGBColor.from_string("334455")
        ET.SubElement(edge._element.spPr.find(qn("a:ln")), qn("a:tailEnd"), type="triangle", w="lg")
        slide.shapes.add_group_shape([box, edge])
        slide.notes_slide.notes_text_frame.text = f"Speaker note {index}"
        image = BytesIO()
        Image.new("RGB", (3, 3), (80 * index, 12, 50)).save(image, "PNG")
        slide.shapes.add_picture(image, Pt(15), Pt(100))
    return _save(ppt)


def _changes(svg):
    root = ET.fromstring(svg.encode())
    box = root.find(".//{*}rect[@data-pptx-id='2']")
    box.attrib.update({"fill": "#778899", "stroke": "#228855", "stroke-width": "3", "rx": "4"})
    run = root.find(".//{*}text[@data-pptx-run='0']")
    run.attrib.update({"font-family": "Verdana", "fill": "#226677", "font-size": "15"})
    edge = root.find(".//*[@marker-end]")
    edge.set("stroke-dasharray", "4 2")
    marker_id = edge.get("marker-end")[5:-1]
    root.find(f".//{{*}}marker[@id='{marker_id}']")[0].set("fill", "none")
    return ET.tostring(root, encoding="unicode")


def test_native_edits_only_touch_selected_style_fields(deck):
    figures = inspect_deck(deck)["figures"]
    assert [(f["id"], f["title"], f["order"]) for f in figures] == [
        ("slide-1", "Card 1", 1), ("slide-2", "Card 2", 2)
    ]
    assert write_deck(deck, {}, None) == deck
    assert write_deck(deck, {f["id"]: f["svg"] for f in figures}, None) == deck
    updated = write_deck(deck, {"slide-2": _changes(figures[1]["svg"])}, None)
    original, saved = _members(deck), _members(updated)
    assert original.keys() == saved.keys()
    assert [k for k in saved if saved[k] != original[k]] == ["ppt/slides/slide2.xml"]
    slide = Presentation(BytesIO(updated)).slides[1]
    box, edge = slide.shapes[0].shapes
    assert box.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE
    assert box.adjustments[0] == pytest.approx(0.1)
    assert (box.left, box.top, box.width, box.height) == tuple(Pt(x) for x in (25, 20, 120, 40))
    assert str(box.fill.fore_color.rgb) == "778899"
    assert str(box.line.color.rgb) == "228855"
    assert box.line.width == Pt(3)
    first, second = box.text_frame.paragraphs[0].runs
    assert (first.text, first.font.size, first.font.name, first.font.bold) == ("Label 2", Pt(15), "Verdana", True)
    assert str(first.font.color.rgb) == "226677"
    assert (second.font.size, second.font.name) == (Pt(12), "Arial")
    line = edge._element.spPr.find(qn("a:ln"))
    assert line.find(qn("a:tailEnd")).attrib == {"type": "arrow", "w": "lg"}
    assert line.find(qn("a:custDash"))[0].attrib == {"d": "400000", "sp": "200000"}
    assert slide.notes_slide.notes_text_frame.text == "Speaker note 2"
    assert len(inspect_deck(updated)["figures"]) == 2


def test_one_page_follows_display_order_and_drops_unused_content(deck):
    ppt = Presentation(BytesIO(deck))
    ids = ppt.slides._sldIdLst
    ids.insert(0, ids[1])
    reordered = _save(ppt)
    fig = inspect_deck(reordered)["figures"][0]
    assert fig["title"] == "Card 2"
    result = write_deck(reordered, {"slide-1": _changes(fig["svg"])}, 1)
    parts = _members(result)
    for folder in ("ppt/slides/slide", "ppt/notesSlides/notesSlide", "ppt/media/"):
        assert sum(k.startswith(folder) for k in parts) == 1
    assert not any("thumbnail" in k for k in parts)
    assert not any(b"Speaker note 1" in raw or b"Label 1" in raw for raw in parts.values())
    assert len(inspect_deck(result)["figures"]) == 1
    selected = Presentation(BytesIO(result)).slides[0]
    assert selected.notes_slide.notes_text_frame.text == "Speaker note 2"
    assert selected.shapes[1].image.blob == ppt.slides[0].shapes[1].image.blob
    assert str(selected.shapes[0].shapes[0].fill.fore_color.rgb) == "778899"


def test_chart_workbook_is_preserved_as_an_opaque_part(deck):
    ppt = Presentation(BytesIO(deck))
    table = ChartData()
    table.categories = ["A", "B"]
    table.add_series("Series", [1, 2])
    ppt.slides[1].shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Pt(50), Pt(80), Pt(100), Pt(120), table)
    original = _save(ppt)
    svg = inspect_deck(original)["figures"][1]["svg"]
    parts = _members(write_deck(original, {"slide-2": _changes(svg)}, 2))
    workbooks = [name for name in parts if name.endswith(".xlsx")]
    assert len(workbooks) == 1
    assert parts[workbooks[0]] == _members(original)[workbooks[0]]


@pytest.mark.parametrize("page", [0, -1, 3, True, "1"])
def test_invalid_page(deck, page):
    with pytest.raises(ValueError):
        write_deck(deck, {}, page)


@pytest.mark.parametrize("member", ["../bad.xml", "ppt/vbaProject.bin", "ppt/embeddings/object.bin",
                                   "ppt/activeX/control.xml", "ppt/unsafe.exe"])
def test_untrusted_archive_member(deck, member):
    with pytest.raises(ValueError):
        inspect_deck(_pack({**_members(deck), member: b"invalid"}))


def test_invalid_inputs_and_external_links_are_blocked(deck):
    with pytest.raises(ValueError):
        inspect_deck(b"invalid")
    with pytest.raises(ValueError):
        write_deck(deck, {"slide-3": "<svg/>"}, None)
    with pytest.raises(ValueError):
        inspect_deck(_pack({**_members(deck), "custom.xml": b"<!DOCTYPE x><x/>"}))
    ppt = Presentation(BytesIO(deck))
    ppt.slides[1].shapes[1].click_action.hyperlink.address = "https://example.invalid"
    with pytest.raises(ValueError, match="External"):
        inspect_deck(_save(ppt))


def test_internal_links_cannot_reintroduce_a_deleted_slide(deck):
    ppt = Presentation(BytesIO(deck))
    ppt.slides[1].shapes[1].click_action.target_slide = ppt.slides[0]
    linked = _save(ppt)
    assert write_deck(linked, {}, None) == linked
    with pytest.raises(ValueError, match="other slides"):
        write_deck(linked, {}, 2)


def test_color_only_keeps_inherited_text_properties_and_manual_opacity():
    ppt = Presentation()
    slide = ppt.slides.add_slide(ppt.slide_layouts[6])
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(10), Pt(10), Pt(150), Pt(50))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor.from_string("E1E2E3")
    color = box._element.spPr.find(".//" + qn("a:srgbClr"))
    ET.SubElement(color, qn("a:alpha"), val="40000")
    box.text = "Example"
    deck = _save(ppt)
    preview = ET.fromstring(inspect_deck(deck)["figures"][0]["svg"].encode())
    preview.find(".//{*}rect[@data-pptx-id]").set("fill", "#ABCDEF")
    preview.find(".//{*}text[@data-pptx-run]").set("fill", "#133355")
    after = write_deck(deck, {"slide-1": ET.tostring(preview, encoding="unicode")}, None)
    shape = Presentation(BytesIO(after)).slides[0].shapes[0]
    assert str(shape.fill.fore_color.rgb) == "ABCDEF"
    assert shape._element.spPr.find(".//" + qn("a:alpha")).get("val") == "40000"
    font = shape.text_frame.paragraphs[0].runs[0].font
    assert str(font.color.rgb) == "133355"
    assert font.name is None and font.size is None and font.bold is None


def test_missing_relationship_target_and_disguised_object_are_rejected(deck):
    parts = _members(deck)
    with pytest.raises(ValueError, match="OLE"):
        inspect_deck(_pack({**parts, "custom/data.bin": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"}))
    del parts["ppt/notesSlides/notesSlide1.xml"]
    with pytest.raises(ValueError, match="missing its target"):
        write_deck(_pack(parts), {}, 2)


def test_preview_limit_counts_cumulative_utf8_bytes(deck, monkeypatch):
    assert presentation._MAX_PREVIEW_BYTES == 48 * 1024 * 1024
    svg = "<svg><text>μ</text></svg>"
    monkeypatch.setattr(presentation, "_preview", lambda ppt, index, managed=(): (svg, []))
    total = len(svg.encode("utf-8")) * 2
    monkeypatch.setattr(presentation, "_MAX_PREVIEW_BYTES", total)
    assert len(inspect_deck(deck)["figures"]) == 2
    monkeypatch.setattr(presentation, "_MAX_PREVIEW_BYTES", total - 1)
    with pytest.raises(ValueError, match="48 MiB.*Split"):
        inspect_deck(deck)


@pytest.mark.parametrize("preset", [True, False])
def test_width_only_edit_preserves_absolute_dashes_and_gaps(deck, preset):
    ppt = Presentation(BytesIO(deck))
    edge = ppt.slides[0].shapes[0].shapes[1]
    line = edge._element.spPr.find(qn("a:ln"))
    if preset:
        line.insert(1, ET.Element(qn("a:prstDash"), val="dash"))
    else:
        custom = ET.Element(qn("a:custDash"))
        ET.SubElement(custom, qn("a:ds"), d="250000", sp="125000")
        line.insert(1, custom)
    original = _save(ppt)
    root = ET.fromstring(inspect_deck(original)["figures"][0]["svg"].encode())
    connector = root.find(".//*[@marker-end]")
    pattern = connector.get("stroke-dasharray")
    assert pattern == ("4 3" if preset else "2.5 1.25")
    connector.set("stroke-width", "2")
    updated = write_deck(original, {"slide-1": ET.tostring(root, encoding="unicode")}, None)
    preview = ET.fromstring(inspect_deck(updated)["figures"][0]["svg"].encode())
    saved = preview.find(".//*[@marker-end]")
    assert float(saved.get("stroke-width")) == 2
    assert saved.get("stroke-dasharray") == pattern


def test_single_page_prunes_template_media_and_core_authorship(deck):
    ppt = Presentation(BytesIO(deck))
    ppt.core_properties.author = "Example author"
    ppt.core_properties.last_modified_by = "Example editor"
    ppt.core_properties.title = "Demo title"
    # The unused layout references the same private image as the discarded slide.
    for layout, index in ((ppt.slide_layouts[0], 0), (ppt.slide_layouts[6], 1)):
        layout.part.get_or_add_image_part(BytesIO(ppt.slides[index].shapes[1].image.blob))
    parts = _members(_save(ppt))
    # Attach a second master with an independent picture relationship.
    main = ET.fromstring(parts["ppt/presentation.xml"])
    master_ids = main.find(qn("p:sldMasterIdLst"))
    extra = ET.SubElement(master_ids, qn("p:sldMasterId"), id="2147483670")
    extra.set(qn("r:id"), "rIdExtra")
    parts["ppt/presentation.xml"] = ET.tostring(main)
    rels = ET.fromstring(parts["ppt/_rels/presentation.xml.rels"])
    ET.SubElement(rels, rels[0].tag, Id="rIdExtra", Type=rels[0].get("Type"),
                  Target="slideMasters/slideMaster2.xml")
    parts["ppt/_rels/presentation.xml.rels"] = ET.tostring(rels)
    source = "ppt/slideMasters/slideMaster1.xml"
    other = "ppt/slideMasters/slideMaster2.xml"
    parts[other] = parts[source]
    master_rels = ET.fromstring(parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"])
    ET.SubElement(master_rels, master_rels[0].tag, Id="rIdImage", Target="../media/extra.png",
                  Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
    parts["ppt/slideMasters/_rels/slideMaster2.xml.rels"] = ET.tostring(master_rels)
    parts["ppt/media/extra.png"] = parts["ppt/media/image1.png"]
    types = ET.fromstring(parts["[Content_Types].xml"])
    original = types.find(f"{{*}}Override[@PartName='/{source}']")
    ET.SubElement(types, original.tag, PartName="/" + other, ContentType=original.get("ContentType"))
    parts["[Content_Types].xml"] = ET.tostring(types)
    data = _pack(parts)
    assert write_deck(data, {}, None) == data
    result = write_deck(data, {}, 2)
    saved = Presentation(BytesIO(result))
    assert len(saved.slide_masters) == len(saved.slide_layouts) == 1
    assert saved.slides[0].slide_layout.name == ppt.slide_layouts[6].name
    assert saved.slides[0].notes_slide.notes_text_frame.text == "Speaker note 2"
    assert saved.core_properties.title == "Demo title"
    assert not saved.core_properties.author and not saved.core_properties.last_modified_by
    out = _members(result)
    assert other not in out and "ppt/slideLayouts/slideLayout1.xml" not in out
    assert [name for name in out if name.startswith("ppt/media/")] == ["ppt/media/image2.png"]
    assert len(inspect_deck(result)["figures"]) == 1
