"""Loopback API. Local files are selected on the machine running the workbench."""
from __future__ import annotations

import json
import tempfile
import subprocess
import sys
from pathlib import Path
from threading import RLock

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import adapters, projects, workspace
from ..svg import clean_svg


def select_folder():
    script = """from tkinter import Tk, filedialog
import json
app=Tk()
app.withdraw()
app.attributes('-topmost',True)
print(json.dumps(filedialog.askdirectory(parent=app)))
app.destroy()
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=180)
    if result.returncode:
        raise ValueError("Use the folder path field if Tk is unavailable.")
    return json.loads(result.stdout)


def create_app(root: Path):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    lock = RLock()
    app.state.project = root.resolve()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # Forbid cross-origin requests (including form posts and local network probes).
        if request.url.path.startswith("/api/"):
            if (request.headers.get("x-fsp") != "1"
                    or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
                    or request.headers.get("origin", str(request.base_url).rstrip("/"))
                    != str(request.base_url).rstrip("/")):
                return Response(status_code=403)
            if int(request.headers.get("content-length") or 0) > 36 * 1024**2:
                return Response(status_code=413)
        r = await call_next(request)
        r.headers.update({"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
                          "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; "
                          "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
                          "frame-ancestors 'none'; form-action 'none'"})
        return r

    def check(payload):
        if payload.get("project") != str(app.state.project):
            raise ValueError("Project changed. Reload the page.")
        workspace.validate(payload["data"]["state"])
        previous = {f["id"]: f.get("sha256") for f in payload["data"]["figures"]}
        current = {f["id"]: f["sha256"] for f in projects.load_project(app.state.project)["figures"]}
        if previous != current:
            raise ValueError("Source changed. Sync the project first.")

    def response(doc):
        workspace.validate(doc["state"])
        return {**doc, "project": str(app.state.project)}

    @app.post("/api/{action}")
    def handle(action: str, payload: dict):
        try:
            if action == "preferences":
                with lock:
                    target = adapters._home() / "presets.json"
                    if "saved" in payload:
                        saved = workspace.validate(payload["saved"])
                        target.parent.mkdir(exist_ok=True, parents=True)
                        with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=target.parent,
                                                         delete=False) as stream:
                            json.dump(saved, stream, ensure_ascii=False)
                        Path(stream.name).replace(target)
                        return saved
                    return (workspace.validate(json.loads(target.read_text(encoding="utf8")))
                            if target.exists() else {})
            if action == "browse":
                return {"path": select_folder()}
            if action == "library":
                return {"symbols": adapters.symbols(), "palettes": adapters.palette_list(),
                        "connected": bool(adapters.discover())}
            if action == "install":
                adapters.install()
                return {"connected": True}
            if action == "symbol":
                return {"svg": adapters.symbol(payload["id"])}
            if action == "icon":
                return {"svg": clean_svg(payload["svg"])}
            with lock:
                current = app.state.project
                if action == "load":
                    return response(workspace.view(current))
                if action in ("open", "init", "copy"):
                    if not payload.get("path", "").strip():
                        raise ValueError("Choose a project directory.")
                    dest = Path(payload["path"]).expanduser().resolve()
                    if action == "init":
                        if not payload.get("source", "").strip():
                            raise ValueError("Choose a source directory.")
                        doc = projects.init_project(Path(payload["source"]), dest)
                    elif action == "copy":
                        check(payload)
                        projects.save_project(current, payload["data"])
                        doc = projects.copy_project(current, dest)
                    else:
                        doc = workspace.view(dest)
                    app.state.project = dest
                    return response(doc)
                if action == "sync":
                    if payload.get("project") != str(current):
                        raise ValueError("Project changed. Reload the page.")
                    return response(projects.sync_project(current))
                if action in ("save", "export"):
                    check(payload)
                    updated = projects.save_project(current, payload["data"])
                    if action == "save":
                        return response(updated)
                    return workspace.export(current, payload["formats"], payload["dpi"], payload["ids"])
                raise ValueError("Unknown command.")
        except (KeyError, TypeError, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    app.mount("/", StaticFiles(directory=workspace.DIST, html=True))
    return app
