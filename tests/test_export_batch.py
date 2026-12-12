"""Exercise the exporter with isolated synthetic figures and optional local tools."""
import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from pptx import Presentation
from pypdf import PdfReader

from backend.exporters import export_batch

SKILL = os.environ.get("FIGGENIE_ROOT") or os.environ.get("FIGGENIE_PATH")
SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="192px" height="96" viewBox="0 0 192 96"
              font-family="Arial" font-size="14">
 <defs><marker id="head" markerWidth="6" markerHeight="6" orient="auto-start-reverse"
          refX="6" refY="3"><path d="M0 0 L6 3 L0 6Z" fill="#123456"/></marker></defs>
 <g id="n:note"><rect x="4" y="4" width="82" height="30" fill="#e1eefa"/>
 <text x="10" y="24">Example</text></g>
 <g id="e:flow" stroke="#123456" fill="none">
 <path d="M86 19 H110 V50 H162" marker-end="url(#head)"/>
 <line x1="160" y1="78" x2="50" y2="78" marker-start="url(#head)" marker-end="url(#head)"/></g>
 <g id="n:icon"><g transform="translate(138 15) scale(1.5)">
 <circle cx="0" cy="0" r="6" fill="#ff0000" stroke="#222222" stroke-width="0.8"/>
 <rect x="10" y="-4" width="8" height="8" fill="#00aa00"/></g></g>
</svg>"""


def item(name="sample", order=10, svg=SVG):
    return {"id": name, "title": "Example " + name, "svg": svg, "order": order,
            "sha256": sha256(svg.encode()).hexdigest()}


def with_image(color):
    raw = BytesIO()
    Image.new("RGB", (2, 2), color).save(raw, format="PNG")
    data = base64.b64encode(raw.getvalue()).decode()
    tag = f'<image width="9" height="9" x="8" y="48" href="data:image/png;base64,{data}"/>'
    return SVG.replace("</svg>", f'<g id="n:art">{tag}</g></svg>')


class BatchTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.exports = self.root / "exports"

    def test_exact_svg_version_and_manifest(self):
        before = item()
        state = {"global": {"preset": "monochrome"}, "favorites": ["color"]}
        result = export_batch([before], self.root, ["svg"], 300, None, state=state)
        self.assertEqual(result["version"], "v001")
        dest = self.exports / "v001"
        self.assertIn("style.json", result["files"])
        self.assertEqual(json.loads((dest / "style.json").read_text("utf-8")), state)
        self.assertEqual(result, json.loads((dest / "manifest.json").read_text("utf-8")))
        self.assertEqual(result["output_sha256"]["sample.svg"], before["sha256"])
        self.assertEqual(result["items"][0]["width_pt"], 144)
        self.assertEqual(result["items"][0]["height_pt"], 72)
        self.assertNotIn(str(self.root), str(result))
        second = export_batch([item(svg=SVG.replace("Example", "Next"))], self.root, ["svg"], 600, None)
        self.assertEqual(second["version"], "v002")
        self.assertEqual((dest / "sample.svg").read_bytes(), SVG.encode())

    @unittest.skipUnless(SKILL, "Set FIGGENIE_ROOT to a local FigGenie skill directory.")
    def test_independent_files(self):
        figures = [item("later", 2), item("earlier", 1, SVG.replace("Example", "First"))]
        result = export_batch(figures, self.root, ["pptx"], 300, Path(SKILL), independent=True)
        dest = self.exports / result["version"]
        self.assertEqual({p.name for p in dest.glob("*.pptx")}, {"earlier.pptx", "later.pptx"})
        for name, expected in [("earlier", "First"), ("later", "Example")]:
            deck = Presentation(dest / (name + ".pptx"))
            self.assertEqual(len(deck.slides), 1)
            self.assertIn(expected, deck.slides[0]._element.xml)

    def test_parallel_versions(self):
        def publish(i):
            return export_batch([item(f"figure{i}")], self.root, ["svg"], 300, None)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(publish, range(4)))
        self.assertEqual(len({r["version"] for r in results}), 4)
        for i, result in enumerate(results):
            self.assertTrue((self.exports / result["version"] / f"figure{i}.svg").is_file())

    def test_bad_inputs_do_not_publish(self):
        for args in [([item("../bad")], ["svg"]), ([item("A"), item("a")], ["svg"]),
                     ([item(svg="<svg>")], ["pdf"]), ([item()], ["svg", "pptx"]),
                     ([item()], ["other"]), ([item(svg=SVG.replace("<defs>", "<script/><defs>"))], ["svg"]),
                     ([item(svg=SVG.replace("<defs>", '<image href="file:///example"/><defs>'))], ["svg"])]:
            with self.subTest(formats=args[1]), self.assertRaises(ValueError):
                export_batch(args[0], self.root, args[1], 300, None)
        self.assertFalse(self.exports.is_dir() and list(self.exports.iterdir()))

    def test_browser_physical_size_density_and_searchable_text(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as engine:
            if not Path(engine.chromium.executable_path).is_file():
                self.skipTest("Requires the Playwright Chromium browser.")
        for dpi in (300, 600, 143):
            result = export_batch([item()], self.root, ["png", "pdf"], dpi, None)
            dest = self.exports / result["version"]
            with Image.open(dest / "sample.png") as image:
                self.assertEqual(image.size, (2 * dpi, dpi))
                self.assertAlmostEqual(image.info["dpi"][0], dpi, places=1)
                self.assertEqual(image.getpixel((round(138 * dpi / 96), round(15 * dpi / 96)))[:3],
                                 (255, 0, 0))
            pdf = PdfReader(BytesIO((dest / "sample.pdf").read_bytes()))
            self.assertEqual(len(pdf.pages), 1)
            self.assertAlmostEqual(float(pdf.pages[0].mediabox.width), 144, delta=1)
            self.assertIn("Example", pdf.pages[0].extract_text())

    @unittest.skipUnless(SKILL, "Set FIGGENIE_ROOT to a local FigGenie skill directory.")
    def test_native_order_geometry_and_pictures(self):
        first = item("first", 1, with_image("red"))
        last = item("last", 4, with_image("green").replace("192px", "192pt").replace('height="96"', 'height="96pt"'))
        result = export_batch([last, first], self.root, ["pptx", "svg"], 300, Path(SKILL))
        path = self.exports / result["version"] / "figures.pptx"
        ppt = Presentation(path)
        self.assertEqual([s.name for s in ppt.slides], ["first", "last"])
        self.assertAlmostEqual(ppt.slide_width.pt, 192)
        self.assertAlmostEqual(ppt.slide_height.pt, 96)
        for i, slide in enumerate(ppt.slides):
            self.assertEqual(slide.notes_slide.notes_text_frame.text, [first, last][i]["title"])
            tree = slide.shapes._spTree
            self.assertEqual(len(tree.xpath(".//p:grpSp")), 3)
            self.assertEqual(len(tree.xpath(".//a:headEnd")), 1)
            self.assertEqual(len(tree.xpath(".//a:tailEnd")), 2)
            self.assertEqual(len(tree.xpath(".//a:custGeom")), 1)
            self.assertEqual(tree.xpath(".//a:t/text()"), ["Example"])
            self.assertEqual(len(tree.xpath(".//p:pic")), 1)
            img = slide.shapes[-1].image
            with Image.open(BytesIO(img.blob)) as px:
                self.assertEqual(px.getpixel((0, 0)), [(255, 0, 0), (0, 128, 0)][i])
            self.assertAlmostEqual(slide.shapes[0].shapes[0].width.pt, [61.5, 82][i], places=2)
            icon = slide.shapes[2].shapes[0]
            self.assertAlmostEqual(icon.width.pt, [13.5, 18][i], places=2)
            self.assertAlmostEqual(icon.line.width.pt, [.9, 1.2][i], places=2)

    @unittest.skipUnless(SKILL, "Set FIGGENIE_ROOT to a local FigGenie skill directory.")
    def test_native_outline_open_arrows_and_local_typography(self):
        outline = SVG.replace('fill="#123456"', 'fill="#ffffff" stroke="#234567" stroke-width="1"')
        outline = outline.replace('<text x=', '<text font-family="Cambria" letter-spacing="1" x=')
        opened = SVG.replace('fill="#123456"', 'fill="none" stroke="#234567" stroke-width="1"')
        result = export_batch([item("outline", 1, outline), item("opened", 2, opened)],
                              self.root, ["pptx", "svg"], 300, Path(SKILL))
        folder = self.exports / result["version"]
        self.assertEqual((folder / "outline.svg").read_bytes(), outline.encode())
        ppt = Presentation(folder / "figures.pptx")
        hollow = ppt.slides[0].shapes._spTree
        self.assertEqual(len(hollow.xpath(".//a:custGeom")), 4)
        self.assertEqual(len(hollow.xpath('.//a:solidFill/a:srgbClr[@val="FFFFFF"]')), 3)
        self.assertEqual(hollow.xpath(".//a:rPr/a:latin/@typeface"), ["Cambria"])
        self.assertEqual(hollow.xpath(".//a:rPr/@spc"), ["75"])
        self.assertTrue(result["warnings"])
        arrows = ppt.slides[1].shapes._spTree.xpath(".//a:tailEnd/@type|.//a:headEnd/@type")
        self.assertEqual(arrows, ["arrow"] * 3)

    @unittest.skipUnless(SKILL, "Set FIGGENIE_ROOT to a local FigGenie skill directory.")
    def test_no_partial_deck_on_incompatible_second_page(self):
        bad = item("incompatible", 2, SVG.replace("Example", "<tspan>Text</tspan>"))
        with self.assertRaisesRegex(ValueError, "tspan"):
            export_batch([item(order=1), bad], self.root, ["pptx", "svg"], 300, Path(SKILL))
        self.assertFalse(list(self.exports.iterdir()))
