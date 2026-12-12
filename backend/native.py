"""Desktop file pickers and optional PowerPoint rendering, outside the web server process."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

_DIALOG = """
import json, sys
from tkinter import Tk, filedialog
opts = json.loads(sys.stdin.buffer.read())
app = Tk()
app.withdraw()
try:
    app.attributes('-topmost', True)
except Exception:
    pass
try:
    fn = filedialog.asksaveasfilename if 'initialfile' in opts else filedialog.askopenfilename
    print(json.dumps(fn(parent=app, **opts)))
finally:
    app.destroy()
"""


def dialog(name: str = "", parent: Path | None = None) -> str:
    options = {"filetypes": [["Scientific figures", "*.svg *.pptx"], ["SVG", "*.svg"],
                            ["PowerPoint", "*.pptx"]]}
    if name:
        ext = Path(name).suffix
        options = {"initialfile": name, "defaultextension": ext, "confirmoverwrite": True,
                   "filetypes": [[ext[1:].upper(), "*" + ext]]}
        if parent and parent.is_dir():
            options["initialdir"] = str(parent)
    try:
        run = subprocess.run([sys.executable, "-c", _DIALOG], capture_output=True,
                             input=json.dumps(options).encode("ascii"), timeout=300, check=True)
        return json.loads(run.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError("Desktop dialog unavailable. Install Python Tk and run in a desktop session.") from exc


def powerpoint_available() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CLSID"):
            return True
    except OSError:
        return False


# The COM application may be shared. Open only our own single-slide temporary
# copy and close only the returned presentation. Never call Application.Quit().
_COM = r"""
$ErrorActionPreference = 'Stop'
$app = $all = $deck = $slide = $range = $null
try {
    $app = New-Object -ComObject PowerPoint.Application
    $all = $app.Presentations
    $deck = $all.Open($env:FSP_STAGE_INPUT, -1, 0, 0)
    if ($deck.Slides.Count -ne 1) { throw 'Expected one slide.' }
    if ($env:FSP_KIND -eq 'pdf') {
        $range = $deck.PrintOptions.Ranges.Add(1,1)
        $deck.ExportAsFixedFormat($env:FSP_STAGE_OUTPUT,2,2,0,1,1,0,$range,4,'',$false,$true,$true,$false,$false)
    } else {
        $slide = $deck.Slides.Item(1)
        $w = [Math]::Max(1.0,[Math]::Round($deck.PageSetup.SlideWidth * [double]$env:FSP_DPI / 72.0))
        $h = [Math]::Max(1.0,[Math]::Round($deck.PageSetup.SlideHeight * [double]$env:FSP_DPI / 72.0))
        if ($w -gt 16384 -or $h -gt 16384 -or $w*$h -gt 64000000) { throw 'Lower PNG resolution.' }
        $slide.Export($env:FSP_STAGE_OUTPUT,'PNG',[int]$w,[int]$h)
    }
} finally {
    if ($null -ne $deck) { $deck.Close() }
    foreach ($obj in @($slide,$range,$deck,$all,$app)) {
        if ($null -ne $obj) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($obj) }
    }
}
"""


def print_slide(deck: bytes, kind: str, dpi: int) -> bytes:
    """Render an already-validated, single-slide, self-contained copy."""
    if kind not in ("png", "pdf") or not powerpoint_available():
        raise ValueError("Rendering a slide requires Microsoft PowerPoint on Windows.")
    with TemporaryDirectory(prefix="fsp-print-") as work:
        source = Path(work) / "input.pptx"
        target = Path(work) / ("slide." + kind)
        source.write_bytes(deck)
        env = dict(os.environ, FSP_STAGE_INPUT=str(source), FSP_STAGE_OUTPUT=str(target),
                   FSP_KIND=kind, FSP_DPI=str(dpi))
        exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        result = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", _COM],
                                creationflags=subprocess.CREATE_NO_WINDOW,
                                env=env, capture_output=True, timeout=100)
        if result.returncode or not target.is_file() or not target.stat().st_size:
            raise ValueError("PowerPoint could not render this slide. Check Office and the requested size.")
        if kind == "pdf":
            from pypdf import PdfReader
            if len(PdfReader(target).pages) != 1:
                raise ValueError("Unexpected PowerPoint page count.")
        else:
            from PIL import Image
            with Image.open(target) as image:
                image.verify()
        return target.read_bytes()
