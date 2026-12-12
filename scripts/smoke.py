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

        if not demo:
            with page.expect_response("**/api/save") as saved:
                page.locator("button[data-action='save']").click()
            assert saved.value.ok, f"Save failed with HTTP {saved.value.status}"
            expect(page.get_by_text("Project saved", exact=True)).to_be_visible()
            state = projects.load_project(project)["state"]
            assert state["global"]["preset"] == PRESET, "Preset was not saved to the project"
            page.reload(wait_until="networkidle")
            expect(box).to_have_attribute("fill", styled)
        else:
            page.wait_for_load_state("networkidle")
            calls = [path for path in requests if "api" in path.split("/")]
            assert not calls, f"The static demo requested API paths: {calls}"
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
