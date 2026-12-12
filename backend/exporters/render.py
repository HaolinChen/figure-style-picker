"""Print self-contained vector artwork offline or rasterize at the requested pixel density."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import math

from PIL import Image
from playwright.sync_api import Error as BrowserError, sync_playwright
from pypdf import PdfReader

_SHELL = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';
 font-src data:; img-src data:;">
<style>html,body{margin:0;padding:0;overflow:hidden}
body>svg{display:block;position:absolute;left:0;top:0;print-color-adjust:exact}</style><body></body>"""
_SHOW = """async ({svg,viewBox,width,height}) => {
    const xml = new DOMParser().parseFromString(svg,'image/svg+xml');
    const art = document.importNode(xml.documentElement, true);
    if (art.localName !== 'svg') throw Error('Invalid SVG');
    art.setAttribute('viewBox', viewBox.join(' '));
    art.style.setProperty('width', width, 'important');
    art.style.setProperty('height', height, 'important');
    document.body.replaceChildren(art);
    await Promise.all([...art.querySelectorAll('image')].map(node => {
        const im = new Image();
        im.src = node.href.baseVal;
        return im.decode();
    }));
    art.getBoundingClientRect();
    await document.fonts.ready;
}"""


def _print(page, item, folder, formats, dpi):
    w, h = item["width_pt"], item["height_pt"]
    args = {"svg": item["svg"], "viewBox": item["viewbox"]}
    name = item["id"]
    page.set_content(_SHELL)
    if "pdf" in formats:
        page.add_style_tag(content=f"@page {{ size: {w}pt {h}pt; margin:0 }}")
        page.evaluate(_SHOW, {**args, "width": f"{w}pt", "height": f"{h}pt"})
        data = page.pdf(prefer_css_page_size=True, print_background=True)
        pdf = PdfReader(BytesIO(data))
        box = pdf.pages[0].mediabox
        if len(pdf.pages) != 1 or abs(float(box.width) - w) > 1 or abs(float(box.height) - h) > 1:
            raise ValueError(f"{name}: browser returned an unexpected print size.")
        (folder / f"{name}.pdf").write_bytes(data)
    if "png" in formats:
        width, height = (max(1, math.floor(points * dpi / 72 + .5)) for points in (w, h))
        if max(width, height) > 16384 or width * height > 64_000_000:
            raise ValueError(f"{name}: PNG is too large. Lower the DPI or canvas size.")
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate(_SHOW, {**args, "width": f"{width}px", "height": f"{height}px"})
        with Image.open(BytesIO(page.screenshot(omit_background=True))) as im:
            if im.size != (width, height):
                raise ValueError(f"{name}: unexpected PNG dimensions.")
            im.save(folder / f"{name}.png", dpi=(dpi, dpi))


def _run(pages, folder, formats, dpi):
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch()
            try:
                page = browser.new_page(offline=True, service_workers="block")
                page.route("**/*", lambda route: route.abort())
                for item in pages:
                    _print(page, item, folder, formats, dpi)
            finally:
                browser.close()
    except BrowserError as exc:
        raise ValueError("Could not render the SVG offline. Check the image data and the local "
                         "Chromium installation (python -m playwright install chromium).") from exc


def render(pages, folder, formats, dpi):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _run(pages, folder, formats, dpi)
    # The synchronous Playwright API must run outside an existing event loop.
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(_run, pages, folder, formats, dpi).result()
