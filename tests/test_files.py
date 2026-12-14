"""The single-file workflow must not write configuration next to user artwork."""
import base64
from hashlib import sha256
import os
from pathlib import Path

from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
import pytest

from backend import files, native, projects, workspace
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


def render_colors(doc, ids=None):
    """Substitute only the headless renderer on CI runners without Chromium."""
    result = []
    for f in doc["figures"]:
        if ids is not None and f["id"] not in ids:
            continue
        fill = doc["state"]["figures"][f["id"]]["fill"]
        svg = f["svg"].replace("#d6f1ed", fill).replace("#D6F1ED", fill)
        result.append({**f, "svg": svg})
    return result


def save_request(doc, fill="#000011", intent="save"):
    return dict(project=doc["project"], format="svg", intent=intent,
                data={"state": {"figures": {"figure": {"fill": fill}}}})


def test_save_in_place_without_backup_and_reject_stale_tab(tmp_path, monkeypatch):
    src = tmp_path / "图稿.svg"
    src.write_bytes(SVG)
    monkeypatch.setattr(workspace, "styled", render_colors)
    monkeypatch.setattr(native, "dialog", lambda *args: pytest.fail("Unexpected dialog"))
    with client(src) as c:
        doc = c.post("/api/load", json={}).json()
        assert doc["bound"]
        first = save_request(doc)
        for invalid in ({"format": "pdf"}, {"intent": "other"}):
            assert c.post("/api/write", json={**first, **invalid}).status_code == 400
        other = tmp_path / "other.svg"
        saved = c.post("/api/write", json={**first, "path": str(other)}).json()
        assert not other.exists() and b"#000011" in src.read_bytes()
        assert saved["bound"] and saved["title"] == src.name and Path(saved["path"]) == src.resolve()
        assert "backup" not in saved and not (tmp_path / "app" / "backups").exists()
        assert saved["project"] != doc["project"]
        assert c.post("/api/write", json=first).status_code == 400
        reload = c.post("/api/load", json={}).json()
        assert reload["state"] == first["data"]["state"] and reload["figures"] == doc["figures"]
        second = c.post("/api/write", json=save_request(reload, "#000022")).json()
        assert b"#000022" in src.read_bytes() and "backup" not in second
        assert not (tmp_path / "app" / "backups").exists()
        assert not list(tmp_path.glob(".fsp-*"))


def test_snapshot_save_binds_new_target_save_as_follows_copy(tmp_path, monkeypatch):
    first, second, exported = [tmp_path / name for name in ("one.svg", "two.svg", "export.svg")]
    dialogs = iter(["", str(first), str(second), str(exported)])
    monkeypatch.setattr(native, "dialog", lambda *args: next(dialogs))
    monkeypatch.setattr(workspace, "styled", render_colors)
    with client() as c:
        doc = c.post("/api/file", json=dict(name="snap.svg", content=base64.b64encode(SVG).decode())).json()
        assert not doc["bound"]
        assert c.post("/api/write", json=save_request(doc)).json() == {"cancelled": True}
        assert c.post("/api/load", json={}).json() == doc
        saved = c.post("/api/write", json=save_request(doc)).json()
        assert saved["bound"] and saved["title"] == first.name and "backup" not in saved
        again = c.post("/api/write", json=save_request(saved, "#000022")).json()
        assert b"#000022" in first.read_bytes() and "backup" not in again
        copy = c.post("/api/write", json=save_request(again, "#000033", "save-as")).json()
        assert copy["title"] == second.name and b"#000033" in second.read_bytes()
        assert c.post("/api/recent", json={}).json()["paths"] == [str(second.resolve()), str(first.resolve())]
        before = c.post("/api/load", json={}).json()
        assert before["bound"] and before["title"] == second.name
        assert c.post("/api/write", json=save_request(copy, "#000044", "export")).is_success
        assert b"#000044" in exported.read_bytes() and c.post("/api/load", json={}).json() == before
        assert c.post("/api/write", json=save_request(copy, "#000055")).is_success
        assert b"#000055" in second.read_bytes() and b"#000022" in first.read_bytes()
        assert not (tmp_path / "app" / "backups").exists()


@pytest.mark.parametrize("timing", ["before", "during", "missing"])
def test_conflict_preserves_file_and_allows_save_as(tmp_path, monkeypatch, timing):
    src, target = tmp_path / "edit.svg", tmp_path / "rescued.svg"
    src.write_bytes(SVG)
    target.write_bytes(b"previous target")
    external = SVG.replace(b"180", b"190")

    def render(doc):
        if timing == "during":
            src.write_bytes(external)
        return render_colors(doc)

    monkeypatch.setattr(workspace, "styled", render)
    monkeypatch.setattr(native, "dialog", lambda *args: str(target))
    with client(src) as c:
        doc = c.post("/api/load", json={}).json()
        if timing == "before":
            src.write_bytes(external)
        elif timing == "missing":
            src.unlink()
        assert c.post("/api/write", json=save_request(doc)).status_code == 400
        assert c.post("/api/load", json={}).json() == doc
        assert not list(tmp_path.glob(".fsp-*"))
        saved = c.post("/api/write", json=save_request(doc, intent="save-as")).json()
        assert Path(saved["backup"]).read_bytes() == b"previous target"
        assert b"#000011" in target.read_bytes()
        if timing == "missing":
            assert not src.exists()
        else:
            assert src.read_bytes() == external


def test_only_explicit_save_as_over_another_file_needs_backup_folder(tmp_path, monkeypatch):
    src = tmp_path / "edit.svg"
    src.write_bytes(SVG)
    monkeypatch.setattr(workspace, "styled", render_colors)
    with client(src) as c:
        doc = c.post("/api/load", json={}).json()
        existing = tmp_path / "app" / "backups"
        existing.write_bytes(b"Not a directory")
        response = c.post("/api/write", json=save_request(doc))
        assert response.is_success and b"#000011" in src.read_bytes()
        assert existing.read_bytes() == b"Not a directory"
        other = tmp_path / "other.svg"
        other.write_bytes(SVG)
        monkeypatch.setattr(native, "dialog", lambda *args: str(other))
        copy = c.post("/api/write", json=save_request(response.json(), intent="save-as"))
        assert copy.json()["code"] == "backup" and other.read_bytes() == SVG


@pytest.mark.parametrize("problem", ["read-only", "locked"])
def test_failed_save_keeps_disk_and_session_intact(tmp_path, monkeypatch, problem):
    src = tmp_path / "edit.svg"
    src.write_bytes(SVG)
    monkeypatch.setattr(workspace, "styled", render_colors)
    with client(src) as c:
        doc = c.post("/api/load", json={}).json()
        if problem == "read-only":
            src.chmod(0o444)
        else:
            def locked(*args):
                raise PermissionError("File is open elsewhere")
            monkeypatch.setattr(Path, "replace", locked)
        try:
            result = c.post("/api/write", json=save_request(doc))
            assert result.status_code == 400
            assert result.json()["code"] == problem
            assert c.post("/api/load", json={}).json() == doc
            assert src.read_bytes() == SVG and not list(tmp_path.glob(".fsp-*"))
            assert not list((tmp_path / "app" / "backups").glob("*.svg"))
        finally:
            if problem == "read-only":
                src.chmod(0o644)


def test_direct_powerpoint_save_is_always_complete_and_undoable(tmp_path, monkeypatch):
    src = tmp_path / "deck.pptx"
    deck = Presentation()
    for index in (1, 2):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(10), Pt(10), Pt(200), Pt(35))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string("D6F1ED")
        slide.notes_slide.notes_text_frame.text = f"Note {index}"
    deck.save(src)
    original = src.read_bytes()
    monkeypatch.setattr(workspace, "styled", render_colors)
    with client(src) as c:
        doc = c.post("/api/load", json={}).json()
        state = {"figures": {"slide-1": {"fill": "#112233"}, "slide-2": {"fill": "#445566"}}}
        request = dict(project=doc["project"], intent="save", format="pptx", whole=False, page=2,
                       data={"state": state})
        saved = c.post("/api/write", json=request).json()
        assert "backup" not in saved and not (tmp_path / "app" / "backups").exists()
        slides = Presentation(src).slides
        assert [str(s.shapes[0].fill.fore_color.rgb) for s in slides] == ["112233", "445566"]
        assert [s.notes_slide.notes_text_frame.text for s in slides] == ["Note 1", "Note 2"]
        reload = c.post("/api/load", json={}).json()
        assert reload["page"] == 2 and reload["state"] == state
        request.update(project=saved["project"], data={"state": {}})
        assert c.post("/api/write", json=request).is_success
        assert src.read_bytes() == original
        assert not (tmp_path / "app" / "backups").exists()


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


def status(c, doc, **opts):
    return c.post("/api/file-status", json={"project": doc["project"], **opts})


def reload_file(c, doc, version, page=1, **opts):
    return c.post("/api/reload", json={"project": doc["project"], "version": version, "page": page, **opts})


def test_status_caches_only_observations_never_accepts_an_external_save(tmp_path, monkeypatch):
    path = tmp_path / "sample.svg"
    path.write_bytes(SVG)
    with client(path) as c:
        doc = c.post("/api/load", json={}).json()
        reads = []
        read = files._read

        def track(src):
            reads.append(src)
            return read(src)

        monkeypatch.setattr(files, "_read", track)
        unchanged = {"status": "same", "version": sha256(SVG).hexdigest()}
        assert status(c, doc).json() == unchanged and not reads
        assert status(c, doc, force=True).json() == unchanged and len(reads) == 1
        stamp = path.stat()
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 2_000_000_000))
        assert status(c, doc).json() == unchanged and len(reads) == 2
        assert status(c, doc).json() == unchanged and len(reads) == 2
        # A writer can preserve both byte length and mtime. A forced probe must still detect it.
        stamp = path.stat()
        external = SVG.replace(b"180", b"190")
        path.write_bytes(external)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        changed = {"status": "changed", "version": sha256(external).hexdigest()}
        assert status(c, doc, force=True).json() == changed
        assert status(c, doc).json() == changed and len(reads) == 3
        assert c.post("/api/write", json=save_request(doc)).json()["code"] == "changed"
        assert path.read_bytes() == external
        assert reload_file(c, doc, unchanged["version"]).json()["code"] == "unstable"
        assert c.post("/api/load", json={}).json() == doc
        reloaded = reload_file(c, doc, changed["version"]).json()
        assert reloaded["project"] != doc["project"] and reloaded["bound"]
        assert "190" in reloaded["figures"][0]["svg"]
        assert status(c, reloaded).json() == {**changed, "status": "same"}
        assert status(c, doc).json()["code"] == "stale"
        assert reload_file(c, doc, changed["version"]).json()["code"] == "stale"
        assert c.post("/api/write", json=save_request(doc)).json()["code"] == "stale"


def test_reload_restarts_original_and_saves_without_backup(tmp_path, monkeypatch):
    path = tmp_path / "sample.svg"
    path.write_bytes(SVG)
    monkeypatch.setattr(workspace, "styled", render_colors)
    with client(path) as c:
        doc = c.post("/api/load", json={}).json()
        saved = c.post("/api/write", json=save_request(doc)).json()
        assert status(c, saved).json() == {"status": "same", "version": sha256(path.read_bytes()).hexdigest()}
        assert status(c, doc).json()["code"] == "stale"
        external = SVG.replace(b"180", b"210")
        alternate = tmp_path / "alternate.svg"
        alternate.write_bytes(external)
        alternate.replace(path)
        version = status(c, saved).json()["version"]
        reopened = reload_file(c, saved, version).json()
        assert reopened["state"] == {} and "210" in reopened["figures"][0]["svg"]
        after = c.post("/api/write", json=save_request(reopened, "#223344")).json()
        assert "backup" not in saved and "backup" not in after
        assert not (tmp_path / "app" / "backups").exists()
        assert b"210" in path.read_bytes() and b"#223344" in path.read_bytes()


def test_file_watch_rejects_unbound_sessions_and_client_paths(tmp_path, monkeypatch):
    path = tmp_path / "sample.svg"
    path.write_bytes(SVG)
    version = sha256(SVG).hexdigest()
    with client() as c:
        assert status(c, {"project": ""}).json()["code"] == "stale"
        snap = c.post("/api/file", json=dict(name=path.name, content=base64.b64encode(SVG).decode())).json()
        assert status(c, snap).json()["code"] == "stale"
        assert reload_file(c, snap, version).json()["code"] == "stale"
        monkeypatch.setattr(native, "dialog", lambda: str(path))
        doc = c.post("/api/file", json={}).json()
        assert status(c, doc, path=str(path)).json()["code"] == "invalid"
        assert reload_file(c, doc, version, path=str(path)).json()["code"] == "invalid"
        assert status(c, doc, force=1).json()["code"] == "invalid"
        for page, candidate in [(False, version), (0, version), (2, version), (1, "bad")]:
            assert reload_file(c, doc, candidate, page).json()["code"] == "invalid"
        assert c.post("/api/load", json={}).json() == doc
        c.post("/api/home", json={})
        assert status(c, doc).json()["code"] == "stale"


def test_missing_locked_invalid_sources_keep_old_session_and_allow_rescue(tmp_path, monkeypatch):
    source = tmp_path / "sample.svg"
    source.write_bytes(SVG)
    with client(source) as c:
        doc = c.post("/api/load", json={}).json()
        version = sha256(SVG).hexdigest()
        with monkeypatch.context() as patch:
            def locked(*args):
                raise PermissionError("Simulated sharing violation")
            patch.setattr(Path, "open", locked)
            assert status(c, doc, force=True).json()["code"] == "locked"
            assert reload_file(c, doc, version).json()["code"] == "locked"
        source.write_bytes(b"<svg><script/></svg>")
        changed = status(c, doc).json()
        assert changed["status"] == "changed"
        assert reload_file(c, doc, changed["version"]).json()["code"] == "invalid"
        source.unlink()
        assert status(c, doc).json()["code"] == "missing"
        assert reload_file(c, doc, version).json()["code"] == "missing"
        assert c.post("/api/load", json={}).json() == doc
        target = tmp_path / "recovered.svg"
        monkeypatch.setattr(native, "dialog", lambda *args: str(target))
        monkeypatch.setattr(workspace, "styled", render_colors)
        rescued = c.post("/api/write", json=save_request(doc, intent="save-as")).json()
        assert b"#000011" in target.read_bytes() and status(c, rescued).json()["status"] == "same"


def test_open_and_save_never_tag_old_contents_with_a_later_stamp(tmp_path, monkeypatch):
    path = tmp_path / "sample.svg"
    path.write_bytes(SVG)
    original_clean = files.clean_svg
    external = SVG.replace(b"180", b"2100")

    def edit_while_parsing(raw):
        path.write_bytes(external)
        return original_clean(raw)

    monkeypatch.setattr(files, "clean_svg", edit_while_parsing)
    with client(path) as c:
        doc = c.post("/api/load", json={}).json()
        assert status(c, doc).json() == {"status": "changed", "version": sha256(external).hexdigest()}
        path.write_bytes(SVG)
        monkeypatch.setattr(workspace, "styled", render_colors)
        replace = Path.replace

        def edit_after_save(temp, dest):
            result = replace(temp, dest)
            if Path(dest) == path.resolve():
                path.write_bytes(external)
            return result

        monkeypatch.setattr(Path, "replace", edit_after_save)
        saved = c.post("/api/write", json=save_request(doc)).json()
        assert status(c, saved).json() == {"status": "changed", "version": sha256(external).hexdigest()}


def test_volatile_probe_and_same_stamp_change_during_reload(tmp_path, monkeypatch):
    source = tmp_path / "sample.svg"
    source.write_bytes(SVG)
    with client(source) as c:
        doc = c.post("/api/load", json={}).json()
        external = SVG.replace(b"180", b"1220")
        read = files._read
        with monkeypatch.context() as patch:
            def edit_while_reading(path):
                data = read(path)
                path.write_bytes(external)
                return data
            patch.setattr(files, "_read", edit_while_reading)
            assert status(c, doc, force=True).json()["code"] == "unstable"
        changed = status(c, doc).json()
        assert changed == {"status": "changed", "version": sha256(external).hexdigest()}
        clean = files.clean_svg

        def edit_during_reload(raw):
            stamp = source.stat()
            source.write_bytes(external.replace(b"1220", b"3333"))
            os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            return clean(raw)

        monkeypatch.setattr(files, "clean_svg", edit_during_reload)
        assert reload_file(c, doc, changed["version"]).json()["code"] == "unstable"
        assert c.post("/api/load", json={}).json() == doc
        assert status(c, doc, force=True).json()["version"] == sha256(source.read_bytes()).hexdigest()


def test_pptx_reload_follows_slide_identity_then_clamps_after_deletion(tmp_path):
    path = tmp_path / "three.pptx"
    ppt = Presentation()
    for name in ("A", "B", "C"):
        ppt.slides.add_slide(ppt.slide_layouts[6]).name = name
    ppt.save(path)
    with client(path) as c:
        doc = c.post("/api/load", json={}).json()
        ids = ppt.slides._sldIdLst
        current_id = ppt.slides[1].slide_id
        assert doc["figures"][1]["slideId"] == current_id
        ids.insert(0, ids[2])
        ppt.save(path)
        updated = reload_file(c, doc, status(c, doc, force=True).json()["version"], 2).json()
        assert updated["page"] == 3 and updated["figures"][2]["slideId"] == current_id
        ppt.part.drop_rel(ids[2].rId)
        ids.remove(ids[2])
        ppt.save(path)
        shorter = reload_file(c, updated, status(c, updated, force=True).json()["version"], 3).json()
        assert shorter["page"] == 2 and shorter["figures"][1]["title"] == "A"
        path.write_bytes(b"not a presentation")
        assert reload_file(c, shorter, status(c, shorter).json()["version"], 2).json()["code"] == "invalid"
        assert c.post("/api/load", json={}).json() == shorter
