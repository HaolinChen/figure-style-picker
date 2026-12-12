"""The single-file workflow must not write configuration next to user artwork."""
import base64
from pathlib import Path

from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.util import Pt
import pytest

from backend import native, projects, workspace
from backend.api import create_app

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 75"><rect width="80" height="50" fill="#d6f1ed"/></svg>'


def client(root=None, **opts):
    return TestClient(create_app(root, **opts), base_url="http://127.0.0.1", headers={"x-fsp": "1"})


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    # API-only tests run before a frontend build on desktop CI runners.
    monkeypatch.setattr(workspace, "DIST", tmp_path)
    monkeypatch.setenv("FIGURE_STYLE_PICKER_HOME", str(tmp_path / "app"))
    monkeypatch.setenv("FIGGENIE_PATH", str(tmp_path / "unused"))


def test_picker_cancel_changed_source_and_recent(tmp_path, monkeypatch):
    src = tmp_path / "Source diagram.svg"
    src.write_bytes(SVG)
    with client() as c:
        assert c.post("/api/load", json={}).json()["mode"] == "home"
        monkeypatch.setattr(native, "dialog", lambda *args: str(src))
        doc = c.post("/api/file", json={}).json()
        assert doc["mode"] == "svg"
        key = doc["project"]
        assert c.post("/api/recent", json={}).json()["paths"] == [str(src.resolve())]
        payload = dict(project=key, data={"state": {}}, format="svg")
        assert c.post("/api/write", json=payload).status_code == 400
        monkeypatch.setattr(native, "dialog", lambda *args: "")
        assert c.post("/api/write", json=payload).json() == {"cancelled": True}
        src.write_bytes(SVG.replace(b"180", b"190"))
        assert "changed" in c.post("/api/write", json=payload).json()["detail"]
        assert c.post("/api/file", json={"path": str(src.resolve())}).json()["project"] != key
        assert c.post("/api/write", json=payload).status_code == 400
        assert c.post("/api/recent", json={"clear": True}).json()["paths"] == []
        assert not (tmp_path / "picker.json").exists()
        assert not (tmp_path / "exports").exists()


def test_browser_drop_and_errors(tmp_path):
    with client() as c:
        payload = dict(name="sample.svg", content=base64.b64encode(SVG).decode())
        assert c.post("/api/file", json=payload).json()["title"] == "sample.svg"
        for name in ("../sample.svg", "bad.pptm", "bad.pptx", "x.png"):
            assert c.post("/api/file", json={**payload, "name": name}).status_code == 400
        assert c.post("/api/load", json={}).json()["title"] == "sample.svg"
        assert c.post("/api/recent", json={}).json()["paths"] == []


def test_single_page_default_and_complete_copy(tmp_path, monkeypatch):
    deck = Presentation()
    for label in ["My diagram", "Manual edit"]:
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(Pt(10), Pt(10), Pt(240), Pt(36)).text = label
        slide.notes_slide.notes_text_frame.text = "Keep " + label
    src = tmp_path / "Diagram.pptx"
    deck.save(src)
    original = src.read_bytes()
    monkeypatch.setattr(native, "dialog", lambda name, parent: str(parent / name))
    with client(src, slide=2) as c:
        doc = c.post("/api/load", json={}).json()
        assert doc["page"] == 2 and len(doc["figures"]) == 2
        req = dict(project=doc["project"], data=dict(state={}), format="pptx", page=2)
        for whole, count, name in [(False, 1, "Diagram-p02-styled.pptx"), (True, 2, "Diagram-styled.pptx")]:
            info = c.post("/api/write", json={**req, "whole": whole}).json()
            path = Path(info["path"])
            assert path.name == name
            saved = Presentation(path)
            assert len(saved.slides) == count
            assert saved.slides[-1].shapes[0].text == "Manual edit"
            assert saved.slides[-1].notes_slide.notes_text_frame.text == "Keep Manual edit"
        assert src.read_bytes() == original


def test_project_in_source_and_invalid_order(tmp_path):
    for name in ("plot", "schema"):
        (tmp_path / (name + ".svg")).write_bytes(SVG)
    result = projects.init_project(tmp_path, tmp_path)
    assert len(result["figures"]) == 2
    with pytest.raises(ValueError):
        projects.save_project(tmp_path, {"figures": [{"id": "plot", "order": 2}]})
    (tmp_path / "exports").mkdir()
    (tmp_path / "exports" / "extra.svg").write_bytes(SVG)
    assert result == projects.sync_project(tmp_path)
