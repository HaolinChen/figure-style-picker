"""Command line entry point for the local picker."""
import argparse
import json
from pathlib import Path
import socket
import sys
import threading
import webbrowser

from . import __version__, adapters, native, projects, workspace


def main():
    parser = argparse.ArgumentParser(prog="fsp", description="Style SVG and PowerPoint figures locally.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check installation")
    opt = sub.add_parser("figgenie", help="Connect an optional trusted FigGenie installation")
    group = opt.add_mutually_exclusive_group(required=True)
    group.add_argument("--path", type=Path)
    group.add_argument("--install", action="store_true")
    init = sub.add_parser("init", help="Reference a folder of SVGs")
    init.add_argument("source", type=Path)
    init.add_argument("--project", type=Path, default=Path("project"))
    serve = sub.add_parser("open")
    serve.add_argument("project", type=Path, nargs="?", help="A file or a batch project folder")
    serve.add_argument("--slide", type=int, help="Initial slide of a PPTX file (1-based)")
    serve.add_argument("--port", type=int, default=0)
    serve.add_argument("--no-browser", action="store_true")
    for cmd in ("sync", "check", "apply", "export"):
        task = sub.add_parser(cmd)
        task.add_argument("project", type=Path)
        if cmd == "sync":
            task.add_argument("--watch", action="store_true", help="Track SVG files until interrupted")
        if cmd == "apply":
            task.add_argument("--preset", required=True, help="Built-in name or a style JSON file")
        if cmd == "export":
            task.add_argument("--formats", default="svg,pdf,png")
            task.add_argument("--independent", action="store_true", help="One PPTX per figure")
            task.add_argument("--dpi", type=int, default=300)
            task.add_argument("--ids", help="Comma-separated figure IDs")
    args = parser.parse_args()
    try:
        result = run(args)
    except Exception as exc:
        print(f"fsp: {exc}", file=sys.stderr)
        return 1
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command == "check" and (result["warnings"] or not result["figures"]):
            return 1
    return 0


def run(args):
    cmd = args.command
    if cmd == "doctor":
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            chromium = Path(pw.chromium.executable_path).exists()
        return {"version": __version__, "powerpoint": native.powerpoint_available(), "python": sys.version.split()[0],
                "frontend": (workspace.DIST / "index.html").exists(),
                "renderer": (workspace.DIST / "engine/renderer.js").exists(),
                "chromium": chromium, "figgenie": str(adapters.discover() or ""),
                "palettes": len(adapters.palette_list()), "elements": len(adapters.symbols())}
    if cmd == "figgenie":
        return {"figgenie": str(adapters.install() if args.install else adapters.configure(args.path))}
    root = args.project.resolve() if args.project else None
    if cmd == "open":
        import uvicorn
        from .api import create_app
        if args.slide is not None and (not root or root.suffix.lower() != ".pptx" or args.slide < 1):
            raise ValueError("--slide requires a PPTX and a positive slide number.")
        if root and root.is_dir():
            workspace.view(root)
        app = create_app(root, slide=args.slide or 1)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", args.port))
            url = f"http://127.0.0.1:{sock.getsockname()[1]}/"
            print(f"Figure Style Picker   {url}", flush=True)
            print("Keep this window open while editing. Press Ctrl+C to stop the local server.", flush=True)
            if not args.no_browser:
                threading.Timer(1, webbrowser.open, [url]).start()
            server = uvicorn.Server(uvicorn.Config(app, log_level="warning", proxy_headers=False))
            server.run(sockets=[sock])
        return None
    if cmd == "init":
        doc = projects.init_project(args.source, root)
    elif cmd == "sync":
        doc = projects.sync_project(root)
        if args.watch:
            from watchfiles import watch
            source = projects.source_folder(root)
            print("Watching for SVG changes. Press Ctrl+C to stop.", flush=True)
            try:
                for changes in watch(source):
                    if any(path.lower().endswith(".svg") and "exports" not in Path(path).relative_to(source).parts
                           and (root == source or root not in Path(path).parents) for _, path in changes):
                        doc = projects.sync_project(root)
                        print(len(doc["figures"]), "figures", *doc["warnings"], flush=True)
            except KeyboardInterrupt:
                pass
    elif cmd == "export":
        return workspace.export(root, args.formats.split(","), args.dpi,
                                args.ids.split(",") if args.ids else None, independent=args.independent)
    else:
        doc = workspace.view(root)
        if cmd == "apply":
            style = {"preset": args.preset}
            if args.preset not in workspace.PRESETS:
                style = json.loads(Path(args.preset).read_text(encoding="utf8"))
                if not isinstance(style, dict) or "icon" in style:
                    raise ValueError("Expected a global style JSON object.")
            doc["state"]["global"] = style
            workspace.validate(doc["state"])
            projects.save_project(root, {"state": doc["state"]})
        elif cmd == "check":
            workspace.styled(doc)
    return {"project": str(root), "figures": [i["id"] for i in doc["figures"]],
            "warnings": doc["warnings"]}


if __name__ == "__main__":
    raise SystemExit(main())
