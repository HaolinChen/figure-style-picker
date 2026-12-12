"""Reference SVG sources without modifying them or embedding them in project files."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import tempfile
from threading import RLock

from backend.svg import MAX_BYTES, clean_svg

_CONFIG = "picker.json"
_LOCK = RLock()
_RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.I)


def _directory(path: Path) -> Path:
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError("Choose a directory")
    result = Path(path).expanduser().resolve()
    if result == result.parent:
        raise ValueError("Choose a directory below the filesystem root")
    return result


def _reference(source: Path, project: Path) -> str:
    try:
        return Path(os.path.relpath(source, project)).as_posix()
    except ValueError:  # Different volumes on Windows.
        return source.as_posix()


def _read(root: Path) -> tuple[Path, dict]:
    config = root / _CONFIG
    if config.is_symlink() or not config.is_file():
        raise ValueError("Project configuration is missing or linked")
    doc = json.loads(config.read_text(encoding="utf-8"))
    if (not isinstance(doc, dict) or doc.get("version") != 1
            or not isinstance(doc.get("state"), dict)
            or not isinstance(doc.get("title"), str)
            or not isinstance(doc.get("figures"), list)
            or not isinstance(doc.get("source"), str) or not doc["source"].strip()):
        raise ValueError("Invalid project configuration")
    seen, paths = set(), set()
    for f in doc["figures"]:
        if not isinstance(f, dict) or not all(
                isinstance(f.get(k), str) for k in ("id", "path", "title", "sha256")):
            raise ValueError("Invalid figure metadata")
        name, rel = f["id"], f["path"]
        if (not re.fullmatch(r"[\w-][\w.-]{0,159}", name)
                or name.endswith(".") or _RESERVED.match(name)
                or name.casefold() in seen or rel in paths
                or type(f.get("order")) is not int
                or not re.fullmatch(r"[0-9a-f]{64}", f["sha256"])):
            raise ValueError("Invalid or duplicate figure")
        if (PureWindowsPath(rel).drive or "\\" in rel or ":" in rel
                or any(not s or s.startswith(".") or s.casefold() == "exports" for s in rel.split("/"))
                or Path(rel).suffix.lower() != ".svg"):
            raise ValueError("Invalid source reference")
        seen.add(name.casefold())
        paths.add(rel)
    return _directory(root / doc["source"]), doc


def _write(root: Path, doc: dict, *, create=False) -> None:
    data = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    root.mkdir(parents=True, exist_ok=True)
    target = root / _CONFIG
    if create:
        with target.open("x", encoding="utf-8") as out:
            out.write(data)
        return
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
        except BaseException:
            out.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)


def _files(source: Path):
    def visible(p):
        return (not p.name.startswith(".") and p.name.casefold() != "exports"
                and not p.is_symlink() and p.resolve() == p)

    for folder, dirs, names in os.walk(source, followlinks=False):
        base = Path(folder)
        dirs[:] = sorted((d for d in dirs if visible(base / d)), key=str.casefold)
        siblings = {name.casefold() for name in names}
        for name in sorted(names, key=str.casefold):
            if (name.casefold().endswith((".final.svg", ".lint.svg"))
                    and name.casefold().rsplit(".", 2)[0] + ".svg" in siblings):
                continue
            p = base / name
            if (p.suffix.lower() == ".svg" and ":" not in name and "\\" not in name
                    and visible(p) and p.is_file()):
                yield p.relative_to(source).as_posix()


def _metadata(file: Path) -> dict:
    """Optional sidecars provide display metadata, never source paths."""
    try:
        if file.is_file() and file.resolve() == file and file.stat().st_size <= MAX_BYTES:
            obj = json.loads(file.read_text(encoding="utf-8-sig"))
            if isinstance(obj, dict):
                return obj
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def _details(path: Path) -> tuple[str, str]:
    if path.name.casefold() != "fig.svg":
        return path.stem, path.stem
    name = path.parent.name
    meta = _metadata(path.parent / "spec.json").get("meta")
    title = meta.get("title") if isinstance(meta, dict) else None
    return name, title.strip() if isinstance(title, str) and title.strip() else name


def _id(name: str, used: set[str]) -> str:
    stem = re.sub(r"[^\w-]+", "-", name).strip("-")[:96] or "figure"
    if _RESERVED.match(stem):
        stem = "figure-" + stem
    candidate = stem
    i = 1
    while candidate.casefold() in used:
        i += 1
        candidate = f"{stem}-{i}"
    used.add(candidate.casefold())
    return candidate


def _refresh(source: Path, doc: dict, *, scan=False) -> dict:
    """Refresh the runtime view. Retain metadata for temporarily unavailable files."""
    figures = {f["path"]: f for f in doc["figures"]}
    used = {f["id"].casefold() for f in figures.values()}
    order = max((f["order"] for f in figures.values()), default=0)
    paths = dict.fromkeys(figures)
    positions = {}
    if scan:
        paths.update(dict.fromkeys(sorted(_files(source), key=lambda p: (p.casefold(), p))))
        scenes = _metadata(source / "schematics-layout.json").get("scenes")
        if isinstance(scenes, list):
            for index, scene in enumerate(scenes, 1):
                if isinstance(scene, dict) and isinstance(scene.get("name"), str):
                    positions.setdefault(scene["name"].casefold(), index)
        order = max(order, max(positions.values(), default=0))
    taken = {f["order"] for f in figures.values()}
    ready, warnings = [], []
    if not source.is_dir():
        warnings.append("The source directory is unavailable.")
    for rel in paths:
        path = source / rel
        try:
            if path.is_symlink() or path.resolve() != path or not path.is_file():
                raise ValueError("missing or linked file")
            with path.open("rb") as f:
                content = f.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise ValueError("file is too large")
            svg = clean_svg(content.decode("utf-8-sig"))
        except (OSError, ValueError, RuntimeError) as exc:
            warnings.append(f"{rel}: {exc if isinstance(exc, ValueError) else 'cannot read file'}")
            continue
        digest = hashlib.sha256(content).hexdigest()
        item = figures.get(rel)
        if item is None:
            name, title = _details(path)
            slide = positions.get(name.casefold())
            if slide is None or slide in taken:
                order += 1
                slide = order
            taken.add(slide)
            item = dict(id=_id(name, used), path=rel, title=title, order=slide, sha256=digest)
            doc["figures"].append(item)
        elif item["sha256"] != digest:
            warnings.append(f"{rel}: source changed since last sync.")
            if scan:
                item["sha256"] = digest
        ready.append({**item, "sha256": digest, "svg": svg})
    return {k: doc[k] for k in ("version", "title", "state")} | {
        "figures": sorted(ready, key=lambda x: (x["path"].casefold(), x["path"])),
        "warnings": warnings,
    }


def init_project(source: Path, root: Path) -> dict:
    source, root = _directory(source), _directory(root)
    if not source.is_dir():
        raise ValueError("Choose an existing folder containing SVG files.")
    with _LOCK:
        if (root / _CONFIG).exists():
            raise FileExistsError("A project already exists here")
        doc = dict(version=1, title=source.name, source=_reference(source, root), figures=[], state={})
        view = _refresh(source, doc, scan=True)
        _write(root, doc, create=True)
        return view


def sync_project(root: Path) -> dict:
    root = _directory(root)
    with _LOCK:
        source, doc = _read(root)
        view = _refresh(source, doc, scan=True)
        _write(root, doc)
        return view


def load_project(root: Path) -> dict:
    with _LOCK:
        return _refresh(*_read(_directory(root)))


def save_project(root: Path, data: dict) -> dict:
    """Only state, project/figure titles and the slide order are editable."""
    root = _directory(root)
    with _LOCK:
        source, doc = _read(root)
        if (not isinstance(data, dict) or "source" in data or data.get("version", 1) != 1
                or not isinstance(data.get("state", {}), dict)
                or not isinstance(data.get("title", ""), str)
                or not isinstance(data.get("figures", []), list)):
            raise ValueError("Invalid project update")
        for key in ("state", "title"):
            if key in data:
                doc[key] = data[key]
        known = {f["id"]: f for f in doc["figures"]}
        for patch in data.get("figures", []):
            if not isinstance(patch, dict) or not isinstance(patch.get("id"), str):
                raise ValueError("Invalid figure update")
            item = known.pop(patch["id"], None)
            if not item or patch.get("path", item["path"]) != item["path"]:
                raise ValueError("Unknown, duplicated, or modified source reference")
            if type(patch.get("order", 1)) is not int or not isinstance(patch.get("title", ""), str):
                raise ValueError("Invalid slide order or title")
            for key in ("title", "order"):
                if key in patch:
                    item[key] = patch[key]
        orders = [f["order"] for f in doc["figures"]]
        if len(set(orders)) != len(orders) or any(n < 1 for n in orders):
            raise ValueError("Use a different positive slide number for each figure.")
        view = _refresh(source, doc)
        _write(root, doc)
        return view


def copy_project(root: Path, dest: Path) -> dict:
    """Copy settings only. Both projects continue to refer to the same artwork."""
    root, dest = _directory(root), _directory(dest)
    with _LOCK:
        source, doc = _read(root)
        if dest == source:
            raise ValueError("Choose a separate project directory")
        doc["source"] = _reference(source, dest)
        view = _refresh(source, doc)
        _write(dest, doc, create=True)
        return view


def source_folder(root: Path) -> Path:
    return _read(_directory(root))[0]
