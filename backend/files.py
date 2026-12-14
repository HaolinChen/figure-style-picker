"""A single user-selected document in memory. Never create a project beside the source."""
from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
from zipfile import BadZipFile

from lxml.etree import LxmlError
from pptx.exc import PythonPptxError

from . import adapters, native, workspace
from .exporters import export_batch
from .svg import MAX_BYTES, clean_svg

LIMIT = 24 * 1024**2
Stamp = tuple[int, int, int, int]


class FileIssue(ValueError):
    """A recoverable disk error with a stable identifier for translated messages."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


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


def _signature(info) -> Stamp:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _stamp(path):
    # Never follow a link put in place of a selected document by an external writer.
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise FileIssue("locked", "File locked or inaccessible. Close it in other apps or use Save As.") from exc
    if not stat.S_ISREG(info.st_mode):
        raise FileIssue("invalid", "Choose a regular file.")
    return _signature(info)


def _read(path):
    try:
        with path.open("rb") as f:
            before = _signature(os.fstat(f.fileno()))
            data = f.read(LIMIT + 1)
            after = _signature(os.fstat(f.fileno()))
    except FileNotFoundError as exc:
        raise FileIssue("missing", "File unavailable. Reopen it or use Save As to keep your edits.") from exc
    except OSError as exc:
        raise FileIssue("locked", "File locked or inaccessible. Close it in other apps or use Save As.") from exc
    if before != after or _stamp(path) != before:
        raise FileIssue("unstable", "The file changed while it was being read.")
    if len(data) > LIMIT:
        raise FileIssue("invalid", "Choose a PPTX smaller than 24 MiB or an SVG up to 8 MiB.")
    return data


def _snapshot(path, stamp):
    if stamp is None:
        raise FileIssue("missing", "File unavailable. Reopen it or use Save As to keep your edits.")
    data = _read(path)
    if _stamp(path) != stamp or len(data) != stamp[2]:
        raise FileIssue("unstable", "The file changed while it was being read.")
    return data


def _backup(target: Path, data: bytes) -> Path:
    folder = adapters._home() / "backups"
    backup = None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, prefix=target.stem[:48] + "-",
                                         suffix=target.suffix, delete=False) as f:
            backup = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        return backup
    except OSError as exc:
        if backup:
            backup.unlink(missing_ok=True)
        raise FileIssue("backup", "Could not back up the original. Check the backup folder or use Save As.") from exc


@dataclass
class Document:
    path: Path | None
    # Always render from the opened artwork. Reapplying the sheet to a saved
    # rendition would compound relative font/line sizes and duplicate icons.
    blob: bytes
    doc: dict
    disk_hash: bytes | None
    # Cache a verified observation separately from the last accepted disk version.
    observed: tuple[Stamp, bytes] | None = None
    legacy_icons: dict | None = None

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
        stamp = _stamp(path) if path else None
        blob = _snapshot(path, stamp) if path else b64decode(content, validate=True)
        opened = cls._parse(path, name, mode, blob, stamp, page)
        if path:
            recent(add=path)
        return opened

    @classmethod
    def _parse(cls, path, name, mode, blob, stamp, page, previous=None):
        limit = LIMIT if mode == "pptx" else MAX_BYTES
        if not 0 < len(blob) <= limit:
            raise ValueError("Empty or oversized file. Maximum SVG 8 MiB, PPTX 24 MiB.")
        # Hash exactly what was read, even if an old WPS icon marker is
        # recovered in the in-memory render baseline.
        digest = sha256(blob).digest() if path else None
        legacy = None
        if mode == "svg":
            raw = clean_svg(blob.decode("utf-8-sig"))
            source = dict(figures=[dict(id="figure", title=name, order=1, svg=raw)], warnings=[])
        else:
            from .presentation import open_deck
            source, blob, legacy = open_deck(blob, previous)
            for item in source["figures"]:
                item["svg"] = clean_svg(item["svg"])
        if type(page) is not int or not 1 <= page <= len(source["figures"]):
            raise ValueError("Slide number outside the presentation.")
        for f in source["figures"]:
            f["sha256"] = sha256(f["svg"].encode("utf-8")).hexdigest()
        icons = {f["id"]: {key: {"icon": dict(icon)} for key, icon in f["originalIcons"].items()}
                 for f in source["figures"] if f.get("originalIcons")}
        doc = dict(mode=mode, title=name, project=secrets.token_hex(16), page=page,
                   figures=source["figures"], warnings=source["warnings"], state={"nodes": icons} if icons else {},
                   powerpoint=native.powerpoint_available(), bound=path is not None)
        return cls(path, blob, doc, digest, observed=(stamp, digest) if path else None, legacy_icons=legacy)

    def status(self, force=False):
        if type(force) is not bool:
            raise FileIssue("invalid", "Invalid file status request.")
        stamp = _stamp(self.path)
        if force or self.observed is None or stamp != self.observed[0]:
            self.observed = None
            raw = _snapshot(self.path, stamp)
            self.observed = stamp, sha256(raw).digest()
        digest = self.observed[1]
        return {"status": "same" if digest == self.disk_hash else "changed", "version": digest.hex()}

    def reload(self, version, page):
        old = self.doc["figures"]
        if (type(page) is not int or not 1 <= page <= len(old) or
                not isinstance(version, str) or not re.fullmatch("[0-9a-f]{64}", version)):
            raise FileIssue("invalid", "Invalid reload version or slide number.")
        self.observed = None
        stamp = _stamp(self.path)
        raw = _snapshot(self.path, stamp)
        if sha256(raw).hexdigest() != version:
            raise FileIssue("unstable", "The requested file version has changed.")
        try:
            opened = self._parse(self.path, self.path.name, self.doc["mode"], raw, stamp, 1, self.legacy_icons)
        except (ValueError, OSError, RuntimeError, BadZipFile, KeyError, TypeError, IndexError,
                AttributeError, ArithmeticError, LxmlError, PythonPptxError) as exc:
            if _snapshot(self.path, stamp) != raw:
                raise FileIssue("unstable", "The file changed during reload.") from exc
            raise FileIssue("invalid", "The updated file cannot be opened. Check the file and retry.") from exc
        figures = opened.doc["figures"]
        slide_id = old[page-1].get("slideId")
        indices = [i for i, f in enumerate(figures, 1) if slide_id is not None and f.get("slideId") == slide_id]
        opened.doc["page"] = indices[0] if len(indices) == 1 else min(page, len(figures))
        # Parsing a large deck can take time. Verify bytes again even on a stamp
        # match, and do not promote this candidate until verification succeeds.
        if _snapshot(self.path, stamp) != raw:
            raise FileIssue("unstable", "The file changed during reload.")
        return opened

    def check(self):
        if self.path is None:
            return None
        current = _snapshot(self.path, _stamp(self.path))
        if sha256(current).digest() != self.disk_hash:
            raise FileIssue("changed", "Source changed on disk. Use Save As to keep your edits or reopen the file.")
        return current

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
        # A picture is its own DrawingML object. Keep it out of the style-only
        # projection, including when deleting the last icon on a reopened slide.
        ids, icons, nodes = [], {}, {}
        source_nodes = state.get("nodes", {})
        if not isinstance(source_nodes, dict):
            raise ValueError("Invalid slide element styles.")
        for i, figure in enumerate(self.doc["figures"], 1):
            if not whole and i != page:
                continue
            key = figure["id"]
            pictures, styles = {}, {}
            entries = source_nodes.get(key, {})
            if not isinstance(entries, dict):
                raise ValueError("Invalid slide element styles.")
            for owner, style in entries.items():
                if not isinstance(style, dict):
                    raise ValueError("Invalid slide element style.")
                if style.get("icon") is not None:
                    pictures[owner] = style["icon"]
                rest = {k: v for k, v in style.items() if k != "icon"}
                if rest:
                    styles[owner] = rest
            if pictures != figure.get("originalIcons", {}):
                icons[key] = pictures
            if styles:
                nodes[key] = styles
            if styles or state.get("global") or state.get("figures", {}).get(key):
                ids.append(key)
        projection = {**self.doc, "state": {**state, "nodes": nodes}}
        rendered = workspace.styled(projection, ids) if ids else []
        changes = {f["id"]: f["svg"] for f in rendered}
        deck = write_deck(self.blob, changes, None if whole or len(self.doc["figures"]) == 1 else page,
                          icons=icons)
        return (deck if fmt == "pptx" else native.print_slide(deck, fmt, dpi)), self.doc["warnings"]

    def _destination(self, fmt, page, whole):
        selected = native.dialog(self.filename(fmt, page, whole), self.path.parent if self.path else None)
        if not selected:
            return None
        target = Path(selected)
        if target.suffix.lower() != "." + fmt or not target.is_absolute():
            raise ValueError("Choose the requested file extension.")
        target = target.parent.resolve() / target.name
        if target == self.path or (target.exists() and (
                (self.path and self.path.exists() and target.samefile(self.path)) or
                (not self.path and target.name.casefold() == self.doc["title"].casefold()))):
            raise ValueError("Choose a different file to keep the original intact.")
        return target

    def _replace(self, target, data, previous, original, *, intent):
        stage = backup = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, prefix=".fsp-") as f:
                stage = Path(f.name)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if intent == "export":
                self.check()
            # Only an explicit Save As over another existing file gets a
            # recovery copy. Regular saves still verify the bytes below.
            if intent == "save-as" and original is not None:
                backup = _backup(target, original)
            if _stamp(target) != previous or (original is not None and _read(target) != original):
                raise FileIssue("changed", "Destination changed during save. Use Save As to keep your edits.")
            stage.replace(target)
            return backup
        except (ValueError, OSError):
            if backup:
                backup.unlink(missing_ok=True)
            raise
        finally:
            if stage:
                stage.unlink(missing_ok=True)

    def save(self, payload, proof=False):
        if payload.get("project") != self.doc["project"]:
            raise FileIssue("stale", "File changed. Reload the page.")
        intent = "export" if proof else payload.get("intent", "export")
        if intent not in ("save", "save-as", "export"):
            raise ValueError("Unknown file action.")
        exporting = intent == "export"
        direct = intent == "save" and self.path is not None
        state = workspace.validate(payload["data"]["state"])
        fmt = "png" if proof else payload.get("format", None if exporting else self.doc["mode"])
        page = payload.get("page", 1)
        dpi = 150 if proof else payload.get("dpi", 300)
        # Saving a file can never extract one slide, even on a stale client.
        whole = fmt == "pptx" and (not exporting or payload.get("whole") is True)
        if type(page) is not int or not 1 <= page <= len(self.doc["figures"]):
            raise ValueError("Invalid slide number.")
        if type(dpi) is not int or not 36 <= dpi <= 2400:
            raise ValueError("Choose a resolution from 36 to 2400 DPI.")
        if fmt not in ("svg", "pptx", "png", "pdf") or (
                self.doc["mode"] == "pptx" and fmt == "svg"):
            raise ValueError("Unsupported export format.")
        if not exporting and fmt != self.doc["mode"]:
            raise ValueError("Save requires the original file format.")
        if exporting:
            self.check()
        if proof:
            image, _ = self._make(state, fmt, page, whole, dpi)
            return {"image": "data:image/png;base64," + b64encode(image).decode("ascii")}

        # A separate Save As can rescue the in-memory edits after a disk conflict.
        target = self.path if direct else self._destination(fmt, page, whole)
        if not target:
            return {"cancelled": True}
        previous = _stamp(target)
        if previous and not (target.stat().st_mode & 0o222):
            raise FileIssue("read-only", "File is read-only. Use Save As to choose another file.")
        original = None
        if direct:
            original = self.check()
        elif previous and not exporting:
            original = _read(target)
        data, warnings = self._make(state, fmt, page, whole, dpi)
        if not exporting and not 0 < len(data) <= (MAX_BYTES if fmt == "svg" else LIMIT):
            raise ValueError("Result exceeds the editable file size limit.")
        try:
            backup = self._replace(target, data, previous, original, intent=intent)
        except PermissionError as exc:
            raise FileIssue("locked", "File is locked or read-only. Close it in other apps or use Save As.") from exc

        result = {"path": str(target), "warnings": warnings}
        if not exporting:
            self.path = target
            self.disk_hash = sha256(data).digest()
            # An external save can race the successful replace. Do not attach
            # the new contents' hash to a stamp obtained after the replacement.
            self.observed = None
            self.doc.update(title=target.name, project=secrets.token_hex(16), state=state, page=page, bound=True)
            if fmt == "svg":
                self.doc["figures"][0]["title"] = target.name
            elif self.legacy_icons:
                # A deleted or replaced legacy icon must never be inferred again.
                for figure in self.doc["figures"]:
                    known = self.legacy_icons.get(figure.get("slideId"), {})
                    saved = state.get("nodes", {}).get(figure["id"], {})
                    for key, (owner, source) in list(known.items()):
                        icon = saved.get(owner, {}).get("icon") or {}
                        if any(icon.get(k) != source[k] for k in ("id", "color", "svg")):
                            del known[key]
            if not direct:
                recent(add=target)
            result.update(title=target.name, project=self.doc["project"], bound=True)
            if backup:
                result["backup"] = str(backup)
        return result
