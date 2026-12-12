import unittest
from xml.etree import ElementTree as ET

from backend.svg import clean_svg


class SvgTests(unittest.TestCase):
    def test_document(self):
        raw = """<svg viewBox="0 0 100 100" xmlns:xlink="http://www.w3.org/1999/xlink">
          <style>.link { stroke:#338; fill:none; }</style>
          <defs><marker id="a"><path d="M0 0L2 0"/></marker>
            <clipPath id="clip"><rect width="3" height="4"/></clipPath></defs>
          <g id="n:one" data-kind="node" style="mix-blend-mode:multiply">
            <text xml:space="preserve">X &amp; Y<tspan>1</tspan></text>
            <use xlink:href="#n:other" clip-path="url('#clip')"/>
          </g>
          <g id="n:other"><circle r="1"/></g>
          <path class="link" marker-end="url(#a)" d="M0 0L1 1"/>
        </svg>"""
        safe = clean_svg(raw)
        self.assertEqual(ET.fromstring(safe).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn('id="n:one"', safe)
        self.assertIn("X &amp; Y", safe)
        self.assertEqual(clean_svg(safe), safe)

    def test_block_active_or_remote(self):
        cases = [
            "<html/>", "<svg>", '<!DOCTYPE svg><svg/>',
            '<!DOCTYPE svg [<!ENTITY x "abc">]><svg>&x;</svg>',
            '<?xml-stylesheet href="a.css"?><svg/>',
            '<svg xmlns="urn:other"/>', '<svg xml:base="https://example.invalid/"/>',
            '<svg><script/></svg>', '<svg><foreignObject/></svg>',
            '<svg onLoad="f()"/>', '<svg><animate attributeName="href"/></svg>',
            '<svg><image href="data:image/svg+xml;base64,PHN2Zy8+"/></svg>',
            '<svg><use href="file:///tmp/x"/></svg>', '<svg><use href="//example.invalid"/></svg>',
            '<svg><path fill="url(https://example.invalid)"/></svg>',
            '<svg cursor="url(https://example.invalid/p),pointer"/>',
            r'<svg cursor="u\72l(https://example.invalid/p),pointer"/>',
            '<svg style="fill:url(//example.invalid)"/>',
            r'<svg style="fill: u\72l(//example.invalid)"/>',
            '<svg><style>@import "other.css";</style></svg>',
            '<svg><style>.a { stroke: url(./a); }</style></svg>',
            '<svg><style>.a { fill: image-set(&quot;foo&quot;); }</style></svg>',
            '<svg style="width:expression(x)"/>',
        ]
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                clean_svg(raw)
