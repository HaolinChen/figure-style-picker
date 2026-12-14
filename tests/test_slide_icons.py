"""Synthetic PPTX picture round trips. No installed FigGenie or Office required."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree as ET
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
import pytest

from backend import slide_icons, workspace
from backend.files import Document
from backend.presentation import inspect_deck, write_deck

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">'
       '<rect width="10" height="10" fill="currentColor"/>'
       '<rect x="10" width="10" height="10" fill="#112233"/></svg>')
ICON = dict(id="test/icon", svg=SVG, x=18, y=25, size=12, color="#147B55")
HOST = "n:2"
PAGE = "slide-1"
SLIDE = "ppt/slides/slide1.xml"
RELS = "ppt/slides/_rels/slide1.xml.rels"
TYPES = "[Content_Types].xml"


def _parts(data):
    with ZipFile(BytesIO(data)) as archive:
        return {k: archive.read(k) for k in archive.namelist()}


def _pack(parts):
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    return stream.getvalue()


def _png():
    out = BytesIO()
    Image.new("RGBA", (10, 10), (40, 50, 60, 128)).save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def fallbacks(monkeypatch):
    monkeypatch.setattr(slide_icons, "_bitmaps", lambda assets: {path: _png() for path in assets})


@pytest.fixture
def deck():
    ppt = Presentation()
    for i in (1, 2):
        slide = ppt.slides.add_slide(ppt.slide_layouts[6])
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(10), Pt(20), Pt(60), Pt(40))
        shape.text = f"Host {i}"
        if i == 1:
            shape.rotation = 90
            shape._element.spPr.xfrm.set("flipH", "1")
            group = slide.shapes.add_group_shape([shape])
            group.rotation = 35
            group.width = Pt(140)
        slide.shapes.add_picture(BytesIO(_png()), Pt(100), Pt(150), Pt(30), Pt(30))
        slide.notes_slide.notes_text_frame.text = f"Preserve {i}"
    out = BytesIO()
    ppt.save(out)
    return out.getvalue()


def _add(deck):
    return write_deck(deck, {}, None, icons={PAGE: {HOST: ICON}})


def _media(parts):
    return {k for k in parts if k.startswith("ppt/media/fsp-")}


def test_native_picture_is_sibling_and_only_changes_needed_parts(deck, fallbacks):
    updated = _add(deck)
    before, after = _parts(deck), _parts(updated)
    assert {k for k in before if after.get(k) != before[k]} == {SLIDE, RELS, TYPES}
    assert set(after) - set(before) == _media(after) and len(_media(after)) == 2
    ppt = Presentation(BytesIO(updated))
    group, unrelated_image = ppt.slides[0].shapes
    host, icon = group.shapes
    assert host.text == "Host 1" and host.shape_id == 2 and icon.shape_id != host.shape_id
    assert icon.image.content_type == "image/png" and unrelated_image.image.blob == _png()
    assert icon.rotation == 90 and icon._element.spPr.xfrm.get("flipH") == "1"
    # Center (24,31) relative to host center (40,40), flip X then rotate 90.
    assert (icon.left, icon.top, icon.width, icon.height) == tuple(Pt(i) for i in (43, 50, 12, 12))
    vector = next(after[name] for name in _media(after) if name.endswith(".svg"))
    assert b"#147B55" in vector and b"#112233" in vector and b"currentColor" not in vector
    assert b"svgBlip" in after[SLIDE] and b"image/svg+xml" in after[TYPES]
    figure = inspect_deck(updated)["figures"][0]
    assert figure["svg"] == inspect_deck(deck)["figures"][0]["svg"]
    restored = figure["originalIcons"][HOST]
    assert "currentColor" in restored["svg"] and restored["color"] == ICON["color"]
    assert (restored["x"], restored["y"], restored["size"]) == pytest.approx((18, 25, 12))
    assert write_deck(updated, {}, None, icons={PAGE: figure["originalIcons"]}) == updated


def test_external_move_and_resize_then_move_again_reuses_media(deck, fallbacks, monkeypatch):
    loaded = Presentation(BytesIO(_add(deck)))
    picture = loaded.slides[0].shapes[0].shapes[1]
    picture.left += Pt(2)
    picture.top -= Pt(3)
    picture.width, picture.height = Pt(20), Pt(14)
    out = BytesIO()
    loaded.save(out)
    moved = out.getvalue()
    original = inspect_deck(moved)["figures"][0]["originalIcons"][HOST]
    assert [original[k] for k in ("x", "y", "width", "height")] == pytest.approx([16, 18, 20, 14])
    monkeypatch.setattr(slide_icons, "_bitmaps", lambda *a: pytest.fail("Movement re-rendered the icon"))
    output = write_deck(moved, {}, None, icons={PAGE: {HOST: {**original, "x": 30}}})
    before, after = _parts(moved), _parts(output)
    assert {name for name in after if before.get(name) != after[name]} == {SLIDE}
    assert inspect_deck(output)["figures"][0]["originalIcons"][HOST]["x"] == pytest.approx(30)


def test_office_save_as_can_drop_png_while_preserving_the_vector(deck, fallbacks):
    parts = _parts(_add(deck))
    pic = slide_icons.read_icons(parts, SLIDE)[HOST]
    png_rid, svg_rid = pic.references
    # Reproduce the package written by PowerPoint after a move and Save As.
    root = pic.element.getroottree().getroot()
    del pic.element.find(slide_icons._PNG, slide_icons._NS).attrib[slide_icons._EMBED]
    parts[SLIDE] = slide_icons._bytes(root)
    rels = slide_icons._xml(parts[RELS])
    rel = next(r for r in rels if r.get("Id") == png_rid)
    png = slide_icons._target(RELS, rel)
    rels.remove(rel)
    parts[RELS] = slide_icons._bytes(rels)
    slide_icons._update_media(parts, {}, set(), {png})
    external = _pack(parts)
    restored = inspect_deck(external)["figures"][0]["originalIcons"][HOST]
    assert restored["id"] == ICON["id"] and restored["color"] == ICON["color"]
    assert slide_icons.read_icons(parts, SLIDE)[HOST].references == (svg_rid,)
    for edits in ({}, {PAGE: {HOST: {**restored, "x": 16}}}):
        saved = write_deck(external, {}, None, icons=edits)
        repaired = _parts(saved)
        picture = slide_icons.read_icons(repaired, SLIDE)[HOST]
        assert picture.has_fallback and picture.references[1] == svg_rid
        assert picture.icon["x"] == pytest.approx(16 if edits else restored["x"])
        assert len(_media(repaired)) == 2
        assert write_deck(saved, {}, None) == saved
    assert not _media(_parts(write_deck(external, {}, None, icons={PAGE: {}})))


def test_replace_then_delete_last_icon_via_reopened_document(deck, fallbacks, monkeypatch, tmp_path):
    monkeypatch.setenv("FIGURE_STYLE_PICKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(workspace, "styled", lambda *a: pytest.fail("Unexpected style projection"))
    file = tmp_path / "test.pptx"
    file.write_bytes(_add(deck))
    old = _media(_parts(file.read_bytes()))
    doc = Document.open(file)
    restored = doc.doc["state"]["nodes"][PAGE][HOST]["icon"]
    assert restored == doc.doc["figures"][0]["originalIcons"][HOST]
    replacement = {**restored, "id": "another", "color": "#123456"}
    state = {"nodes": {PAGE: {HOST: {"icon": replacement}}}}
    for _ in range(2):
        doc.save(dict(intent="save", format="pptx", project=doc.doc["project"], data={"state": state}))
    replaced = _parts(file.read_bytes())
    assert not old.intersection(replaced) and len(_media(replaced)) == 2
    assert len(Presentation(file).slides[0].shapes[0].shapes) == 2
    doc = Document.open(file)
    assert doc.doc["state"]["nodes"][PAGE][HOST]["icon"]["id"] == "another"
    doc.save(dict(intent="save", format="pptx", project=doc.doc["project"], data={"state": {}}))
    removed = _parts(file.read_bytes())
    assert set(removed) == set(_parts(deck)) and b"fsp-" not in removed[TYPES] + removed[RELS]
    assert "originalIcons" not in inspect_deck(file.read_bytes())["figures"][0]
    assert len(Presentation(file).slides[0].shapes[0].shapes) == 1


def test_shared_fallback_and_standalone_slide_survive_removal(deck, fallbacks):
    both = write_deck(deck, {}, None, icons={PAGE: {HOST: ICON}, "slide-2": {HOST: ICON}})
    assert len(_media(_parts(both))) == 2
    remaining = write_deck(both, {}, None, icons={PAGE: {}})
    assert _media(_parts(remaining)) == _media(_parts(both))
    first, second = inspect_deck(remaining)["figures"]
    assert "originalIcons" not in first and second["originalIcons"][HOST]["id"] == ICON["id"]
    standalone = write_deck(remaining, {}, 2)
    ppt = Presentation(BytesIO(standalone))
    assert len(ppt.slides) == 1 and ppt.slides[0].notes_slide.notes_text_frame.text == "Preserve 2"
    assert inspect_deck(standalone)["figures"][0]["originalIcons"][HOST]["id"] == ICON["id"]
    assert not _media(_parts(write_deck(remaining, {}, 1)))


def test_native_styles_and_icon_projection_are_separate(deck, fallbacks, monkeypatch, tmp_path):
    monkeypatch.setenv("FIGURE_STYLE_PICKER_HOME", str(tmp_path / "home"))
    file = tmp_path / "edit.pptx"
    file.write_bytes(deck)
    doc = Document.open(file)

    def style_only(projection, ids):
        assert ids == [PAGE]
        assert projection["state"]["nodes"] == {PAGE: {HOST: {"fill": "#123456"}}}
        svg = projection["figures"][0]["svg"]
        return [{"id": PAGE, "svg": svg.replace('fill="#4F81BD"', 'fill="#123456"')}]

    monkeypatch.setattr(workspace, "styled", style_only)
    state = {"nodes": {PAGE: {HOST: {"icon": ICON, "fill": "#123456"}}}}
    result, _ = doc._make(state, "pptx", 1, False, 300)
    ppt = Presentation(BytesIO(result))
    assert len(ppt.slides) == 1
    host, picture = ppt.slides[0].shapes[0].shapes
    assert str(host.fill.fore_color.rgb) == "123456" and picture.image.content_type == "image/png"
    assert inspect_deck(result)["figures"][0]["originalIcons"][HOST]["id"] == ICON["id"]


def test_unrecognized_picture_and_tampered_metadata_are_preserved(deck, fallbacks):
    for old, new in [(b'version="1" owner=', b'version="2" owner='),
                     (b'owner="n:2"', b'owner="n:404"'),
                     (b'&lt;svg ', b'&lt;svg onload="bad" ')]:
        parts = _parts(_add(deck))
        assert old in parts[SLIDE]
        parts[SLIDE] = parts[SLIDE].replace(old, new)
        external = _pack(parts)
        figure = inspect_deck(external)["figures"][0]
        assert "originalIcons" not in figure and figure["svg"].count("<image ") == 2
        assert write_deck(external, {}, None, icons={PAGE: {}}) == external


def test_invalid_shape_or_art_fails_before_saving(deck):
    for changes in [{"e:2": ICON}, {HOST: {**ICON, "x": float("inf")}}, {HOST: {**ICON, "size": 0}},
                    {HOST: {**ICON, "color": "url(bad)"}}, {HOST: {**ICON, "svg": "<svg><script/></svg>"}}]:
        with pytest.raises(ValueError):
            write_deck(deck, {}, None, icons={PAGE: changes})


def _strip_extensions(parts, name=SLIDE):
    pictures = slide_icons.read_icons(parts, name)
    assert pictures
    for item in pictures.values():
        nv = item.element.find("p:nvPicPr/p:cNvPr", slide_icons._NS)
        nv.remove(nv.find(slide_icons._A + "extLst"))
    parts[name] = slide_icons._bytes(item.element.getroottree().getroot())
    return pictures


def test_wps_removes_picture_extension_then_reopen_move_and_delete(deck, fallbacks):
    parts = _parts(_add(deck))
    picture = _strip_extensions(parts)[HOST]
    assert slide_icons._FSP.encode() not in parts[SLIDE]
    media = _media(parts)
    svg = next(parts[name] for name in media if name.endswith(".svg"))
    assert b"data-fsp-source" in svg and b"data-fsp-owner" not in svg
    external = _pack(parts)
    original = inspect_deck(external)["figures"][0]["originalIcons"][HOST]
    assert original == picture.icon and "currentColor" in original["svg"]
    assert write_deck(external, {}, None, icons={PAGE: {HOST: original}}) == external
    moved = write_deck(external, {}, None, icons={PAGE: {HOST: {**original, "y": 40}}})
    after = _parts(moved)
    assert slide_icons._FSP.encode() in after[SLIDE] and _media(after) == media
    assert slide_icons.read_icons(after, SLIDE)[HOST].icon["y"] == pytest.approx(40)
    assert not _media(_parts(write_deck(external, {}, None, icons={PAGE: {}})))


def test_wps_shared_media_has_independent_owners_on_one_slide(deck, fallbacks):
    ppt = Presentation(BytesIO(deck))
    second = ppt.slides[1].shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(140), Pt(30), Pt(60), Pt(40))
    other = "n:" + str(second.shape_id)
    stream = BytesIO()
    ppt.save(stream)
    icons = {HOST: ICON, other: {**ICON, "x": 151}}
    path = "ppt/slides/slide2.xml"
    parts = _parts(write_deck(stream.getvalue(), {}, None, icons={"slide-2": icons}))
    assert len(_media(parts)) == 2
    _strip_extensions(parts, path)
    recovered = slide_icons.read_icons(parts, path)
    assert recovered.keys() == icons.keys()
    assert recovered[HOST].picture_id != recovered[other].picture_id
    assert recovered[other].icon["x"] == 151
    removed = write_deck(_pack(parts), {}, None, icons={"slide-2": {other: recovered[other].icon}})
    remaining = _parts(removed)
    assert _media(remaining) == _media(parts) and set(slide_icons.read_icons(remaining, path)) == {other}


def test_wps_rejects_corrupt_bindings_sources_and_ambiguous_hosts(deck, fallbacks):
    source = _parts(_add(deck))
    for defect in ("image", "source", "version", "owner", "copy", "different group", "partial marker"):
        parts = source.copy()
        item = _strip_extensions(parts)[HOST]
        pic = item.element
        nv = pic.find("p:nvPicPr/p:cNvPr", slide_icons._NS)
        root = pic.getroottree().getroot()
        if defect in ("image", "source", "version"):
            svg = next(name for name in _media(parts) if name.endswith(".svg"))
            node = slide_icons._xml(parts[svg])
            if defect == "image":
                node[0].set("fill", "#000000")
            elif defect == "source":
                node.set("data-fsp-source", "not-base64")
            else:
                node.set("data-fsp-version", "77")
            parts[svg] = ET.tostring(node, encoding="utf-8")
            # Even a matching picture name cannot bypass the artwork/source check.
            nv.set("name", slide_icons._picture_name(item.picture_id, HOST, parts[svg]))
        elif defect == "owner":
            nv.set("name", nv.get("name").replace("n:2", "n:999"))
        elif defect == "copy":
            duplicate = deepcopy(pic)
            duplicate.find("p:nvPicPr/p:cNvPr", slide_icons._NS).set("id", "901")
            pic.addnext(duplicate)
        elif defect == "different group":
            root.find("p:cSld/p:spTree", slide_icons._NS).append(pic)
        else:
            slide_icons.restore_marker(nv, HOST, slide_icons._source(ICON))
            marker = pic.find(slide_icons._MARKER, slide_icons._NS)
            marker.getparent().remove(marker)
        parts[SLIDE] = slide_icons._bytes(root)
        data = _pack(parts)
        assert not slide_icons.read_icons(parts, SLIDE), defect
        assert write_deck(data, {}, None, icons={PAGE: {}}) == data, defect


def _legacy_parts(deck):
    parts = _parts(_add(deck))
    item = _strip_extensions(parts)[HOST]
    nv = item.element.find("p:nvPicPr/p:cNvPr", slide_icons._NS)
    nv.set("name", f"Figure icon {item.picture_id}")
    svg = next(name for name in _media(parts) if name.endswith(".svg"))
    source = slide_icons._source(ICON)
    parts[svg] = slide_icons._vector(source)[0]
    root = item.element.getroottree().getroot()
    slide_icons.restore_marker(nv, HOST, source)
    parts[SLIDE] = slide_icons._bytes(root)
    return parts


def test_legacy_vector_keeps_its_extension_but_is_not_guessed_from_its_name(deck, fallbacks):
    parts = _legacy_parts(deck)
    item = slide_icons.read_icons(parts, SLIDE)[HOST]
    assert item.icon["id"] == ICON["id"] and item.icon["color"] == ICON["color"]
    assert inspect_deck(_pack(parts))["figures"][0]["originalIcons"][HOST] == item.icon
    _strip_extensions(parts)
    assert not slide_icons.read_icons(parts, SLIDE)


@pytest.mark.parametrize("edit", ["move", "rename", "replace"])
def test_legacy_wps_reload_recovers_only_verified_art(deck, fallbacks, monkeypatch, tmp_path, edit):
    monkeypatch.setenv("FIGURE_STYLE_PICKER_HOME", str(tmp_path / "home"))
    path = tmp_path / "legacy.pptx"
    parts = _legacy_parts(deck)
    path.write_bytes(_pack(parts))
    doc = Document.open(path)
    assert doc.doc["figures"][0]["originalIcons"][HOST]["id"] == ICON["id"]

    picture = _strip_extensions(parts)[HOST].element
    off = picture.find("p:spPr/a:xfrm/a:off", slide_icons._NS)
    off.set("x", str(int(off.get("x")) + Pt(3)))
    off.set("y", str(int(off.get("y")) + Pt(2)))
    if edit == "rename":
        picture.find("p:nvPicPr/p:cNvPr", slide_icons._NS).set("name", "Manual image")
    elif edit == "replace":
        media = next(name for name in _media(parts) if name.endswith(".svg"))
        parts[media] = parts[media].replace(b"#147B55", b"#987654")
    parts[SLIDE] = slide_icons._bytes(picture.getroottree().getroot())
    external = _pack(parts)
    path.write_bytes(external)

    status = doc.status(force=True)
    assert status["status"] == "changed"
    reopened = doc.reload(status["version"], 1)
    assert reopened.check() == path.read_bytes() == external
    figure = reopened.doc["figures"][0]
    if edit == "move":
        # Flip X + rotate 90 degrees maps the external (+3,+2) move to (-2,-3).
        icon = figure["originalIcons"][HOST]
        assert (icon["x"], icon["y"]) == pytest.approx((16, 22))
        assert reopened.doc["state"]["nodes"][PAGE][HOST]["icon"] == icon
        assert figure["svg"].count("<image ") == 1
    else:
        assert "originalIcons" not in figure and figure["svg"].count("<image ") == 2


def test_transparent_fallback_preserves_colors_and_centers_art(deck):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as browser:
        if not Path(browser.chromium.executable_path).is_file():
            pytest.skip("Requires the Playwright Chromium browser.")
    parts = _parts(_add(deck))
    with Image.open(BytesIO(next(parts[name] for name in _media(parts) if name.endswith(".png")))) as image:
        assert image.size == (256, 256)
        assert image.getpixel((100, 10))[-1] == 0
        assert image.getpixel((64, 128)) == (20, 123, 85, 255)
        assert image.getpixel((192, 128)) == (17, 34, 51, 255)
