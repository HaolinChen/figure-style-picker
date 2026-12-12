"""A single user-selected document in memory. Never create a project beside the source."""
from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import secrets
import tempfile

from . import adapters, native, workspace
from .exporters import export_batch
from .svg import MAX_BYTES, clean_svg

LIMIT = 24 * 1024**2


def recent(clear=False, add=None):
    file = adapters._home() / "recent.json"
    if clear:
        file.unlink(missing_ok=True)
        return []
    try:
        paths = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(paths, list) or any(not isinstance(p, str) for p in paths):
            paths = []
    except (ValueError, OSError):
        paths = []
    if add is not None:
        paths = [str(add), *(p for p in paths if p != str(add))][:8]
        try:
            file.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.NamedTemporaryFile(mode="w", dir=file.parent, encoding="utf-8",
                                             delete=False) as tmp:
                json.dump(paths, tmp)
            Path(tmp.name).replace(file)
        except OSError:
            pass  # A read-only preferences folder must not prevent opening art.
    return paths


def _read(path):
    if not path.is_file():
        raise ValueError("Source file unavailable. Open it again.")
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Choose a PPTX smaller than 24 MiB or an SVG up to 8 MiB.")
    return data


def _stamp(path):
    if path.is_symlink():
        raise ValueError("Choose a regular destination file.")
    if path.exists():
        s = path.stat()
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns
    return None


@dataclass
class Document:
    path: Path | None
    blob: bytes
    doc: dict

    @classmethod
    def open(cls, path: Path | None, *, name="", content="", page=1):
        if path:
            path = path.expanduser().resolve()
            name = path.name
        if not name or any(s in name for s in ("/", "\\", ":", "\x00")):
            raise ValueError("Invalid file name.")
        mode = Path(name).suffix.lower()[1:]
        if mode not in ("svg", "pptx"):
            raise ValueError("Choose a .svg or .pptx file.")
        blob = _read(path) if path else b64decode(content, validate=True)
        limit = LIMIT if mode == "pptx" else MAX_BYTES
        if not 0 < len(blob) <= limit:
            raise ValueError("Empty or oversized file. Maximum SVG 8 MiB, PPTX 24 MiB.")
        if mode == "svg":
            raw = clean_svg(blob.decode("utf-8-sig"))
            source = dict(figures=[dict(id="figure", title=name, order=1, svg=raw)], warnings=[])
        else:
            from .presentation import inspect_deck
            source = inspect_deck(blob)
            for item in source["figures"]:
                item["svg"] = clean_svg(item["svg"])
        if type(page) is not int or not 1 <= page <= len(source["figures"]):
            raise ValueError("Slide number outside the presentation.")
        for f in source["figures"]:
            f["sha256"] = sha256(f["svg"].encode("utf-8")).hexdigest()
        doc = dict(mode=mode, title=name, project=secrets.token_hex(16), page=page,
                   figures=source["figures"], warnings=source["warnings"], state={},
                   powerpoint=native.powerpoint_available())
        if path:
            recent(add=path)
        return cls(path, blob, doc)

    def check(self):
        if self.path is not None and sha256(_read(self.path)).digest() != sha256(self.blob).digest():
            raise ValueError("Source changed on disk. Reopen the file before saving.")

    def filename(self, fmt, page, whole):
        suffix = "" if whole or len(self.doc["figures"]) == 1 else f"-p{page:02d}"
        return f"{Path(self.doc['title']).stem}{suffix}-styled.{fmt}"

    def _make(self, state, fmt, page, whole, dpi):
        if self.doc["mode"] == "svg":
            styled = workspace.styled({**self.doc, "state": state})
            if fmt == "svg":
                return styled[0]["svg"].encode("utf-8"), []
            with tempfile.TemporaryDirectory(prefix="fsp-export-") as work:
                manifest = export_batch(styled, Path(work), [fmt], dpi, adapters.discover())
                name = "figures.pptx" if fmt == "pptx" else "figure." + fmt
                out = Path(work) / "exports" / manifest["version"] / name
                return out.read_bytes(), manifest["warnings"]
        from .presentation import write_deck
        ids = [f["id"] for i, f in enumerate(self.doc["figures"], 1) if
               (whole or i == page) and (state.get("global") or
                any(state.get(k, {}).get(f["id"]) for k in ("figures", "nodes")))]
        rendered = workspace.styled({**self.doc, "state": state}, ids) if ids else []
        changes = {f["id"]: f["svg"] for f in rendered}
        deck = write_deck(self.blob, changes, None if whole or len(self.doc["figures"]) == 1 else page)
        return (deck if fmt == "pptx" else native.print_slide(deck, fmt, dpi)), self.doc["warnings"]

    def save(self, payload, proof=False):
        if payload.get("project") != self.doc["project"]:
            raise ValueError("File changed. Reload the page.")
        self.check()
        state = workspace.validate(payload["data"]["state"])
        fmt = "png" if proof else payload["format"]
        page = payload.get("page", 1)
        dpi = 150 if proof else payload.get("dpi", 300)
        whole = not proof and fmt == "pptx" and payload.get("whole") is True
        if type(page) is not int or not 1 <= page <= len(self.doc["figures"]):
            raise ValueError("Invalid slide number.")
        if type(dpi) is not int or not 36 <= dpi <= 2400:
            raise ValueError("Choose a resolution from 36 to 2400 DPI.")
        if fmt not in ("svg", "pptx", "png", "pdf") or (
                self.doc["mode"] == "pptx" and fmt == "svg"):
            raise ValueError("Unsupported export format.")
        if proof:
            image, _ = self._make(state, fmt, page, whole, dpi)
            return {"image": "data:image/png;base64," + b64encode(image).decode("ascii")}
        selected = native.dialog(self.filename(fmt, page, whole), self.path.parent if self.path else None)
        if not selected:
            return {"cancelled": True}
        target = Path(selected)
        if target.suffix.lower() != "." + fmt or not target.is_absolute():
            raise ValueError("Choose the requested file extension.")
        previous = _stamp(target)
        if target.resolve() == self.path or (previous and (
                (self.path and target.samefile(self.path)) or
                (not self.path and target.name.casefold() == self.doc["title"].casefold()))):
            raise ValueError("Choose a different file to keep the original intact.")
        data, warnings = self._make(state, fmt, page, whole, dpi)
        self.check()
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, prefix=".fsp-") as f:
            temp = Path(f.name)
            try:
                f.write(data)
                f.close()
                if _stamp(target) != previous:
                    raise ValueError("Destination changed during export. Save again.")
                temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)
        return {"path": str(target), "warnings": warnings}
