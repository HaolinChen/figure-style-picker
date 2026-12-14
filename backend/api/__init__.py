"""Loopback API. Local files are selected on the machine running the workbench."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import RLock
from zipfile import BadZipFile

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import adapters, files, native, projects, workspace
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


def create_app(root: Path | None = None, *, slide=1):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    lock = RLock()
    app.state.project = root.resolve() if root and root.is_dir() else None
    app.state.file = files.Document.open(root, page=slide) if root and not root.is_dir() else None
    home = dict(mode="home", title="", figures=[], state={}, warnings=[], page=1,
                powerpoint=native.powerpoint_available())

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
        return {**doc, "project": str(app.state.project), "mode": "project",
                "powerpoint": home["powerpoint"]}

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
                if action == "home":
                    app.state.file = app.state.project = None
                    return home
                if action == "recent":
                    return {"paths": files.recent(clear=payload.get("clear") is True)}
                if action == "file":
                    if "content" in payload:
                        opened = files.Document.open(None, name=payload["name"], content=payload["content"])
                    else:
                        path = payload.get("path")
                        if path and path not in files.recent():
                            raise ValueError("Use Browse to select a local file.")
                        path = path or native.dialog()
                        if not path:
                            return {"cancelled": True}
                        opened = files.Document.open(Path(path))
                    app.state.file, app.state.project = opened, None
                    return opened.doc
                if action in ("file-status", "reload"):
                    active = app.state.file
                    if active is None or active.path is None or payload.get("project") != active.doc["project"]:
                        raise files.FileIssue("stale", "Open the current file again.")
                    if "path" in payload:
                        raise files.FileIssue("invalid", "File checks use the selected document only.")
                    if action == "file-status":
                        return active.status(payload.get("force", False))
                    opened = active.reload(payload.get("version"), payload.get("page"))
                    app.state.file = opened
                    return opened.doc
                if action in ("write", "proof"):
                    if not app.state.file:
                        raise ValueError("Select a file first.")
                    return app.state.file.save(payload, proof=action == "proof")
                if action == "sample":
                    root = workspace.sample_project()
                    doc = workspace.view(root)
                    app.state.project, app.state.file = root, None
                    return response(doc)
                if action == "load":
                    if app.state.file:
                        return app.state.file.doc
                    return response(workspace.view(current)) if current else home
                if action in ("copy", "sync", "save", "export") and not current:
                    raise ValueError("Open a batch project first.")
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
                    app.state.project, app.state.file = dest, None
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
                    return workspace.export(current, payload["formats"], payload["dpi"], payload["ids"],
                                            independent=payload.get("independent") is True)
                raise ValueError("Unknown command.")
        except files.FileIssue as exc:
            return JSONResponse({"detail": str(exc), "code": exc.code}, status_code=400)
        except (KeyError, TypeError, ValueError, OSError, RuntimeError, subprocess.SubprocessError, BadZipFile) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    app.mount("/", StaticFiles(directory=workspace.DIST, html=True))
    return app
