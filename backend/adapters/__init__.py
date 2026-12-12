"""Read FigGenie assets locally. Only install() uses the network."""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import sqlite3
import tempfile
from threading import RLock
from urllib.request import urlopen
from zipfile import ZipFile, BadZipFile

from backend.svg import MAX_BYTES, clean_svg

COMMIT = "c136a6aeefc6f6fe11fc615a5199cca57be3322a"
_SKILL = "figgenie-paper-diagram"
_URL = "https://codeload.github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill/zip/" + COMMIT
_LOCK = RLock()


def _home() -> Path:
    value = os.environ.get("FIGURE_STYLE_PICKER_HOME")
    return Path(value).expanduser() if value else Path.home() / ".figure-style-picker"


def _skill(directory: Path) -> Path | None:
    for root in (directory, directory / "skills" / _SKILL):
        if ((root / "scripts").is_dir() and (root / "references/palettes.json").is_file()
                and (root / "assets/symbols/index.json").is_file()):
            return root.resolve()
    return None


def discover() -> Path | None:
    value = os.environ.get("FIGGENIE_PATH", "")
    if value.strip():
        return _skill(Path(value).expanduser())
    saved = _home() / "figgenie.path"
    if saved.is_file():
        value = saved.read_text(encoding="utf8").strip()
        if value:
            return _skill(Path(value))
    for directory in (".agents", ".codex", ".claude", ".cursor"):
        found = _skill(Path.home() / directory / "skills" / _SKILL)
        if found:
            return found
    return None


def configure(path: Path) -> Path:
    root = _skill(Path(path).expanduser())
    if not root:
        raise ValueError("Choose the FigGenie skill folder or a checkout containing it")
    folder = _home()
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, mode="w", encoding="utf8", delete=False) as out:
        out.write(str(root))
    Path(out.name).replace(folder / "figgenie.path")
    return root


def _safe_parts(rel: str) -> bool:
    return (isinstance(rel, str) and "\\" not in rel and ":" not in rel
            and not PureWindowsPath(rel).drive
            and all(s and not s.endswith((" ", ".")) and not PureWindowsPath(s).is_reserved()
                    for s in rel.split("/")))


def install() -> Path:
    """Install a pinned upstream snapshot in private app storage, never in a project."""
    folder = _home() / "lib"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / ("fg-" + COMMIT[:12])
    if dest.exists():
        return configure(dest)
    with tempfile.TemporaryDirectory(dir=folder) as stage:
        tmp = Path(stage)
        archive = tmp / "source.zip"
        tree = tmp / "tree"
        try:
            with urlopen(_URL, timeout=90) as src, archive.open("xb") as out:
                while chunk := src.read(1024 * 1024):
                    if out.tell() + len(chunk) > 1024**3:
                        raise ValueError("FigGenie archive is too large")
                    out.write(chunk)
            with ZipFile(archive) as z:
                files = z.infolist()
                if len(files) > 50000 or sum(f.file_size for f in files) > 2 * 1024**3:
                    raise ValueError("Unexpected FigGenie archive size")
                for f in files:
                    if f.is_dir():
                        continue
                    top, _, rel = f.filename.partition("/")
                    if not top.endswith("-" + COMMIT) or not _safe_parts(rel):
                        raise ValueError("Invalid archive member")
                    if not (rel.startswith("skills/" + _SKILL + "/")
                            or rel in ("LICENSE", "SOURCES.md", "CREDITS.md")):
                        continue
                    path = tree / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    # Extract as ordinary files only, never as symbolic links.
                    with z.open(f) as source, path.open("xb") as target:
                        shutil.copyfileobj(source, target)
            if not _skill(tree):
                raise ValueError("Incomplete FigGenie archive")
            tree.rename(dest)
        except (BadZipFile, OSError) as exc:
            raise ValueError("Unable to install the pinned FigGenie snapshot") from exc
    return configure(dest)


def palette_list() -> list[dict]:
    root = discover()
    if not root:
        return []
    palettes = json.loads((root / "references/palettes.json").read_text(encoding="utf-8-sig"))
    return [p for p in palettes["palettes"] if isinstance(p.get("id"), str)
            and isinstance(p.get("roles"), dict)]


def _index(db: sqlite3.Connection, path: Path) -> None:
    """Rebuild on changes to the selected index, leaving upstream files untouched."""
    stat = path.stat()
    stamp = json.dumps([str(path), stat.st_mtime_ns, stat.st_size])
    with _LOCK, db:
        db.execute("CREATE TABLE IF NOT EXISTS source (stamp TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS symbols (file TEXT PRIMARY KEY, meta TEXT NOT NULL)")
        if db.execute("SELECT stamp FROM source").fetchone() == (stamp,):
            return
        entries = json.loads(path.read_text(encoding="utf-8-sig"))["entries"]
        db.execute("DELETE FROM source")
        db.execute("DELETE FROM symbols")
        for entry in entries:
            key = entry.get("file")
            if not _safe_parts(key) or not key.lower().endswith(".svg"):
                continue
            meta = {field: entry.get(field, "") for field in
                    ("name", "category", "kind", "provenance")}
            meta.update(id=key, tags=entry.get("tags", []))
            db.execute("INSERT INTO symbols VALUES (?, ?)", (key, json.dumps(meta)))
        db.execute("INSERT INTO source VALUES (?)", (stamp,))


def _lookup(key=None):
    root = discover()
    if root is None:
        if key is None:
            return []
        raise ValueError("FigGenie is not configured")
    directory = root / "assets/symbols"
    folder = _home()
    folder.mkdir(parents=True, exist_ok=True)
    with _LOCK, closing(sqlite3.connect(folder / "symbols.sqlite3")) as db:
        _index(db, directory / "index.json")
        if key is None:
            return [json.loads(r[0]) for r in db.execute("SELECT meta FROM symbols ORDER BY rowid")]
        row = db.execute("SELECT file FROM symbols WHERE file = ?", (key,)).fetchone()
    if row is None:
        raise ValueError("Unknown symbol")
    path = directory / row[0]
    if path.resolve() != path or not path.is_file():
        raise ValueError("Symbol file is unavailable or linked")
    with path.open("rb") as src:
        data = src.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Symbol is too large")
    return clean_svg(data.decode("utf-8-sig"))


def symbols() -> list[dict]:
    return _lookup()


def symbol(id: str) -> str:
    if not _safe_parts(id) or not id.lower().endswith(".svg"):
        raise ValueError("Invalid symbol identifier")
    return _lookup(id)
