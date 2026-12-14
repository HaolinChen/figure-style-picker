"""Exercise the built local editor and the static Pages demo in headless Chromium."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from unittest.mock import patch
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import projects
from backend.api import create_app

DEMO_PATH = "/figure-style-picker/"
PRESET = "engineering-blue"


@contextmanager
def serve(app):
    """Use one pre-bound ephemeral port so concurrent jobs cannot race."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", proxy_headers=False))
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not worker.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Local smoke-test server failed to start")
                time.sleep(0.02)
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            if worker.is_alive():
                raise RuntimeError("Smoke-test server failed to stop")


def exercise(browser, url, *, project=None):
    demo = project is None
    context = browser.new_context(locale="en-US", viewport={"width": 1600, "height": 1000},
                                  service_workers="block")
    requests, errors = [], []
    try:
        origin = urlsplit(url).netloc
        context.on("request", lambda req: requests.append(urlsplit(req.url).path))
        context.route("**/*", lambda route: route.continue_()
                      if urlsplit(route.request.url).netloc == origin else route.abort())
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.set_default_timeout(10000)
        page.goto(url, wait_until="networkidle")
        expect(page.locator("html")).to_have_attribute("lang", "en")
        expect(page.locator("[data-action=close-file]")).to_have_count(0)
        # Playwright CSS locators traverse the drawing's open shadow root.
        topic = page.locator("#drawing [data-pick='n:topic']")
        box = topic.locator("rect").first
        expect(topic).to_be_visible()
        original = box.get_attribute("fill")
        assert original, "Missing source color on the order topic"
        page.locator(f"button[data-theme='{PRESET}']").click()
        expect(box).not_to_have_attribute("fill", original)
        styled = box.get_attribute("fill")
        assert styled, "Preset removed the module fill"

        page.locator("button[data-action='undo']").click()
        expect(box).to_have_attribute("fill", original)
        page.locator("button[data-action='redo']").click()
        expect(box).to_have_attribute("fill", styled)

        compare = page.locator("button[data-action='compare']")
        compare.click()
        expect(compare).to_have_text("Back to edits")
        expect(page.locator("#drawing [id='n:topic'] > rect")).to_have_attribute("fill", original)
        compare.click()
        expect(box).to_have_attribute("fill", styled)
        topic.click()
        expect(topic).to_have_attribute("data-selected", "")
        expect(page.locator("button[data-action='insert']")).to_be_visible()
        fill = page.locator("input[data-paint='fill']")
        expect(fill).to_have_value(styled.lower())
        expect(page.locator("input[data-paint='ink']")).to_have_value("#124789")
        icon = topic.locator("[data-drag=icon]")
        page.locator("[data-icon-id='built-in/Browser']").click()
        expect(icon).to_have_count(1)
        page.locator("[data-align='2-2']").click()
        placed = icon.get_attribute("transform")
        page.locator("[data-icon-id='none']").click()
        expect(icon).to_have_count(0)
        page.locator("button[data-action='undo']").click()
        expect(icon).to_have_attribute("transform", placed)
        page.locator("#drawing [data-pick='n:web']").click()
        expect(fill).to_have_value("#ffffff")
        expect(page.locator("input[data-paint='stroke']")).to_have_value("#9dbad8")
        reset = page.locator("[data-action='reset-element']")
        expect(reset).to_be_disabled()
        fill.fill("#c01111")
        reset.click()
        expect(fill).to_have_value("#ffffff")
        page.keyboard.press("Control+z")
        expect(fill).to_have_value("#c01111")
        page.locator("[data-scope='1']").click()
        page.locator("[data-theme='monochrome']").click()
        web = page.locator("#drawing [data-pick='n:web'] rect").first
        expect(web).to_have_attribute("fill", "#c01111")
        page.locator("[data-action='reset-page']").click()
        expect(web).to_have_attribute("fill", "#FFFFFF")
        expect(page.locator("[data-action='reset-page']")).to_be_disabled()
        page.keyboard.press("Control+z")
        expect(web).to_have_attribute("fill", "#c01111")
        page.keyboard.press("Control+Shift+z")
        expect(web).to_have_attribute("fill", "#FFFFFF")
        page.locator("[data-theme='engineering-blue']").click()
        expect(web).to_have_attribute("stroke", "#9DBAD8")
        expect(icon).to_have_attribute("transform", placed)

        if not demo:
            with page.expect_response("**/api/save") as saved:
                page.locator("button[data-action='save']").click()
            assert saved.value.ok, f"Save failed with HTTP {saved.value.status}"
            expect(page.get_by_text("Project saved", exact=True)).to_be_visible()
            state = projects.load_project(project)["state"]
            assert state["global"]["preset"] == PRESET, "Preset was not saved to the project"
            page.reload(wait_until="networkidle")
            expect(box).to_have_attribute("fill", styled)
            expect(icon).to_have_attribute("transform", placed)
        else:
            page.wait_for_load_state("networkidle")
            calls = [path for path in requests if "api" in path.split("/")]
            assert not calls, f"The static demo requested API paths: {calls}"
        assert not errors, errors
    finally:
        context.close()


def exercise_files(browser, url, work):
    """Use the real file handlers, substituting only the desktop modal dialogs."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
    from pptx.util import Pt

    source = work / "Source diagram.pptx"
    deck = Presentation()
    for label in ("Open file", "Keep this label"):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(Pt(20), Pt(30), Pt(220), Pt(45)).text = label
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(40), Pt(90), Pt(200), Pt(90))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
        box.line.color.rgb = RGBColor.from_string("486272")
        box.line.width = Pt(2)
        slide.notes_slide.notes_text_frame.text = "Original notes"
    deck.save(source)
    original = source.read_bytes()
    context = browser.new_context(locale="en-US", viewport={"width": 1400, "height": 900})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(12000)

    def action(key):
        return page.locator(f"button[data-action='{key}']").first

    def dialog(name="", directory=None):
        return str(work / name if name else source)

    def save(key):
        with page.expect_response("**/api/write", timeout=45000) as response:
            if "+" in key:
                page.keyboard.press(key)
            else:
                action(key).click()
        assert response.value.ok, response.value.text()
        result = response.value.json()
        if key in ("save", "Control+s", "Meta+s"):
            assert "backup" not in result
        path = Path(result["path"])
        assert path.exists()
        expect(page.locator(".loading")).to_have_count(0)
        return path

    def close_unsaved(*, discard):
        with page.expect_event("dialog") as confirmation:
            page.once("dialog", lambda d: d.accept() if discard else d.dismiss())
            action("close-file").click()
        assert confirmation.value.type == "confirm"

    def check_picture(slide):
        pics = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        assert len(pics) == 1
        assert pics[0].image.blob.startswith(b"\x89PNG")
        assert "svgBlip" in pics[0]._element.xml

    try:
        with patch("backend.native.dialog", side_effect=dialog) as dialogs:
            page.goto(url, wait_until="networkidle")
            expect(action("batch")).to_be_visible()
            expect(action("close-file")).to_have_count(0)
            page.locator("[data-action='file-input']").set_input_files(str(ROOT / "examples/pipeline.svg"))
            expect(action("close-file")).to_be_visible()
            expect(action("save-as")).to_be_enabled()
            expect(page.locator(".thumbnail")).to_have_count(0)
            expect(action("reload")).to_have_count(0)
            page.locator(f"button[data-theme='{PRESET}']").click()
            out = save("Control+s")
            assert out.name == "pipeline-styled.svg"
            assert "#195dc5" in out.read_text(encoding="utf-8").lower() or "#d8ebff" in out.read_text(encoding="utf-8").lower()
            expect(page.locator(".caption span")).to_have_text(out.name)
            expect(page.locator("[data-sync=synced]")).to_be_visible()
            expect(action("reload")).to_be_visible()
            previous = out.read_bytes()
            page.locator("[data-theme='ocean-amber']").click()
            page.locator(".props input[type=range]").first.focus()
            assert save("Control+s") == out and dialogs.call_count == 1
            assert out.read_bytes() != previous
            backups = work / "app/backups"
            assert not backups.exists()
            page.keyboard.press("Control+z")
            expect(action("save")).to_contain_text("•")
            assert save("save") == out and out.read_bytes() == previous
            assert dialogs.call_count == 1
            assert not backups.exists()
            page.locator("[data-theme='monochrome']").click()
            close_unsaved(discard=False)
            expect(action("save")).to_contain_text("•")
            expect(page.locator(".caption span")).to_contain_text(out.name)
            close_unsaved(discard=True)
            expect(action("close-file")).to_have_count(0)
            expect(action("recent")).to_contain_text(out.name)
            assert out.read_bytes() == previous
            action("recent").click()
            expect(action("close-file")).to_be_visible()
            expect(page.locator(".caption span")).to_have_text(out.name)
            expect(action("save")).to_have_text("Save")
            # A folder left by an older installation must remain untouched.
            backups.mkdir()
            legacy = backups / "existing.svg"
            legacy.write_bytes(previous)
            action("open-file").click()
            expect(page.locator(".thumbnail")).to_have_count(2)
            page.locator(".thumbnail").nth(1).click()
            expect(page.locator("#drawing")).to_contain_text("Keep this label")
            page.locator("button[data-theme='ocean-amber']").click()
            slide_box = page.locator("#drawing rect[data-pptx-id]").last
            slide_box.click()
            expect(page.locator("input[data-paint=fill]")).to_have_value("#ffffff")
            expect(page.locator("input[data-paint=stroke]")).to_have_value("#214e69")
            page.locator("input[data-paint=fill]").fill("#bb1177")
            drawing_icon = page.locator("#drawing [data-drag=icon]")
            page.locator("[data-icon-id='built-in/Browser']").click()
            expect(drawing_icon).to_have_count(1)
            page.locator("[data-icon-color]").fill("#abcdef")
            page.locator("[data-align='0-0']").click()
            expect(page.locator("input[data-paint=fill]")).to_have_value("#bb1177")
            action("save-as").click()
            one = save("save-slide")
            assert one.name == "Source diagram-p02-styled.pptx"
            single = Presentation(one)
            assert len(single.slides) == 1
            assert single.slides[0].shapes[0].text == "Keep this label"
            assert single.slides[0].notes_slide.notes_text_frame.text == "Original notes"
            check_picture(single.slides[0])
            expect(action("save")).to_contain_text("•")
            expect(page.locator(".caption span")).to_contain_text(source.name)
            action("save-as").click()
            whole = save("save-deck")
            assert len(Presentation(whole).slides) == 2
            expect(page.locator(".caption span")).to_have_text(whole.name)
            expect(action("save")).to_have_text("Save")
            page.locator(".thumbnail").first.click()
            page.locator("button[data-theme='monochrome']").click()
            assert save("Meta+s") == whole
            reopened = Presentation(whole)
            assert str(reopened.slides[0].shapes[1].line.color.rgb) == "232323"
            assert str(reopened.slides[1].shapes[1].fill.fore_color.rgb) == "BB1177"
            assert reopened.slides[1].shapes[1].line.width.pt == 2.5
            assert [s.notes_slide.notes_text_frame.text for s in reopened.slides] == ["Original notes"] * 2
            check_picture(reopened.slides[1])
            assert len(reopened.slides[0].shapes) == 2
            assert source.read_bytes() == original
            action("close-file").click()
            expect(action("close-file")).to_have_count(0)
            expect(page.locator("button[data-action='recent']")).to_have_count(3)
            expect(action("recent")).to_contain_text(whole.name)
            action("recent").click()
            page.locator(".thumbnail").nth(1).click()
            expect(drawing_icon).to_have_count(1)
            drawing_icon.click()
            expect(page.locator("[data-icon-color]")).to_have_value("#abcdef")
            # A second editor moves the current slide to the front. Track its
            # actual slide ID and the existing picture, without reopening Home.
            external_deck = Presentation(whole)
            external_deck.slides[1].shapes[0].text = "Reordered externally"
            external_deck.slides[1].shapes[2].left += Pt(4)
            ids = external_deck.slides._sldIdLst
            ids.insert(0, ids[1])
            page.locator("button[title='+']").click()
            action("sidebar").click()
            old_position = drawing_icon.get_attribute("transform")
            external_deck.save(whole)
            expect(page.locator("#drawing")).to_contain_text("Reordered externally", timeout=10000)
            expect(page.locator(".pages select")).to_have_value("0")
            expect(action("sidebar")).to_have_attribute("aria-expanded", "false")
            expect(page.locator(".pct")).to_have_text("125%")
            expect(page.locator("[data-icon-color]")).to_have_value("#abcdef")
            expect(drawing_icon).not_to_have_attribute("transform", old_position)
            expect(action("undo")).to_be_disabled()
            expect(page.locator("[data-sync=synced]")).to_be_visible()
            page.locator("[data-icon-color]").fill("#aa1166")
            external_deck.slides[0].shapes[0].text = "External change"
            external_deck.save(whole)
            page.evaluate("window.dispatchEvent(new Event('focus'))")
            expect(action("conflict-load")).to_be_visible()
            page.once("dialog", lambda d: d.dismiss())
            action("conflict-load").click()
            expect(action("conflict-load")).to_be_visible()
            expect(page.locator("[data-icon-color]")).to_have_value("#aa1166")
            page.once("dialog", lambda d: d.accept())
            action("conflict-load").click()
            expect(page.locator("#drawing")).to_contain_text("External change")
            expect(page.locator("[data-icon-color]")).to_have_value("#abcdef")
            expect(action("undo")).to_be_disabled()
            action("remove-icon").click()
            expect(drawing_icon).to_have_count(0)
            assert save("Control+s") == whole
            expect(page.locator(".toast")).to_contain_text("WPS")
            assert len(Presentation(whole).slides[0].shapes) == 2
            action("home").click()
            action("clear-recent").click()
            expect(action("recent")).to_have_count(0)
            # A browser drop has no trusted disk path. Cancellation must
            # leave the snapshot and its unsaved edits ready for another save.
            page.evaluate("""svg => {
                const dataTransfer = new DataTransfer();
                dataTransfer.items.add(new File([svg], 'dropped.svg', {type: 'image/svg+xml'}));
                window.dispatchEvent(new DragEvent('drop', {dataTransfer}));
            }""", (ROOT / "examples/architecture.svg").read_text(encoding="utf-8"))
            page.locator("[data-theme='ocean-amber']").click()
            topic = page.locator("#drawing [data-pick='n:topic']")
            topic.click()
            action("insert").click()
            page.locator(".elements input[type=file]").set_input_files({
                "name": "own.svg", "mimeType": "image/svg+xml",
                "buffer": b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><circle cx="6" cy="6" r="5" fill="currentColor"/></svg>',
            })
            page.locator(".elements .detail .primary").click()
            expect(page.locator(".icon-gallery [aria-pressed=true]")).to_have_text("own.svg")
            page.locator("[data-icon-color]").fill("#aabbce")
            picture = topic.locator("[data-drag=icon]")
            position = picture.get_attribute("transform")
            picture.hover()
            origin = picture.bounding_box()
            page.mouse.down()
            page.mouse.move(origin["x"] + 4, origin["y"] + 5, steps=4)
            page.mouse.up()
            expect(picture).not_to_have_attribute("transform", position)
            page.locator("button[data-scope='1']").click()
            with patch("backend.native.dialog", return_value=""):
                with page.expect_response("**/api/write") as cancel:
                    action("save").click()
                assert cancel.value.json() == {"cancelled": True}
            expect(page.locator(".loading")).to_have_count(0)
            expect(page.locator(".caption span")).to_have_text("dropped.svg •")
            dest = save("Control+s")
            assert dest.name == "dropped-styled.svg"
            assert b"#aabbce" in dest.read_bytes() and b"data-drag" not in dest.read_bytes()
            exported = dest.read_bytes()
            dest.write_bytes(b"<svg")
            action("reload").click()
            expect(page.locator("[data-sync=unavailable]")).to_be_visible()
            expect(topic).to_be_visible()
            dest.write_bytes(exported.replace(b"Order topic", b"Revised topic"))
            page.keyboard.press("Control+Shift+r")
            expect(topic).to_contain_text("Revised topic")
            expect(page.locator("[data-sync=synced]")).to_be_visible()
            page.locator("[data-theme='monochrome']").click()
            external = dest.read_bytes() + b"\n"
            dest.write_bytes(external)
            action("save").click()
            expect(action("conflict-keep")).to_be_visible()
            action("conflict-keep").click()
            expect(page.locator("[data-sync=conflict]")).to_be_visible()
            with page.expect_response("**/api/file-status"):
                page.evaluate("window.dispatchEvent(new Event('focus'))")
            expect(action("conflict-keep")).to_have_count(0)
            expect(action("save")).to_contain_text("•")
            page.keyboard.press("Control+s")
            expect(action("conflict-copy")).to_be_visible()
            with patch("backend.native.dialog", return_value=""):
                with page.expect_response("**/api/write") as cancelled_copy:
                    action("conflict-copy").click()
                assert cancelled_copy.value.json()["cancelled"]
            expect(page.locator("[data-sync=conflict]")).to_be_visible()
            action("save").click()
            rescued = save("conflict-copy")
            assert rescued != dest and dest.read_bytes() == external
            assert b"#121212" in rescued.read_bytes()
            expect(page.locator("[data-sync=synced]")).to_be_visible()
            expect(page.locator(".caption span")).to_have_text(rescued.name)
            assert list(backups.iterdir()) == [legacy] and legacy.read_bytes() == previous
            assert not errors, errors
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("both", "local", "demo"), default="both")
    mode = parser.parse_args().mode
    build = ROOT / "frontend"
    for name, folder, command in (("local", "dist", "build"), ("demo", "demo-dist", "demo")):
        if mode in ("both", name) and not (build / folder / "index.html").is_file():
            parser.error(f"Run 'pnpm --dir frontend {command}' before testing {name} mode.")

    with TemporaryDirectory(prefix="fsp-smoke-") as temp, sync_playwright() as pw:
        work = Path(temp)
        browser = pw.chromium.launch(headless=True)
        try:
            if mode in ("both", "local"):
                # Isolate the project, preference store and optional library discovery.
                source = shutil.copytree(ROOT / "examples", work / "source")
                project = work / "project"
                with patch.dict(os.environ, FIGURE_STYLE_PICKER_HOME=str(work / "app"),
                                FIGGENIE_PATH=str(work / "unconfigured")):
                    projects.init_project(source, project)
                    with serve(create_app(project)) as base:
                        exercise(browser, base + "/", project=project)
                    with serve(create_app()) as base:
                        exercise_files(browser, base + "/", work)
                print("PASS files: vector icons, save without backups, close, reload, reordered slides, invalid files, conflict actions, recent paths")
                print("PASS local: preset, undo/redo, comparison, selection, save and reload")
            if mode in ("both", "demo"):
                static = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
                static.mount(DEMO_PATH.rstrip("/"), StaticFiles(directory=build / "demo-dist", html=True))
                with serve(static) as base:
                    exercise(browser, base + DEMO_PATH)
                print("PASS demo: subpath, preset, undo/redo, comparison, selection and no API requests")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
