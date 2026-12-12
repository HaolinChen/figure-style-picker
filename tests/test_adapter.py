from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile

from backend import adapters


def library(root):
    skill = root / "skills" / "figgenie-paper-diagram"
    (skill / "scripts").mkdir(parents=True)
    (skill / "scripts" / "stub.py").write_text("", encoding="utf8")
    (skill / "references").mkdir()
    (skill / "references/palettes.json").write_text(
        '{"palettes":[{"id":"plain","roles":{"text":"#111111"}}]}', encoding="utf8")
    directory = skill / "assets/symbols"
    entries = []
    for kind, item in (("one", "circle"), ("two", "rect")):
        (directory / kind).mkdir(parents=True)
        file = kind + "/box.svg"
        (directory / file).write_text(f"<svg><{item}/></svg>", encoding="utf8")
        entries.append(dict(file=file, name="box", kind=kind, category="basic",
                            tags=["new"], provenance="sample"))
    (directory / "index.json").write_text(json.dumps({"entries": entries}), encoding="utf8")
    return skill


class AdapterTests(TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.base = Path(td.name).resolve()
        self.checkout = self.base / "sample"
        self.skill = library(self.checkout)
        env = mock.patch.dict(os.environ, {"FIGURE_STYLE_PICKER_HOME": str(self.base / "app"),
                                           "FIGGENIE_PATH": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_index_and_refresh(self):
        self.assertEqual(adapters.configure(self.checkout), self.skill)
        self.assertEqual(adapters.discover(), self.skill)
        self.assertEqual(adapters.palette_list()[0]["id"], "plain")
        items = adapters.symbols()
        self.assertEqual([x["name"] for x in items], ["box", "box"])
        self.assertEqual([x["id"] for x in items], ["one/box.svg", "two/box.svg"])
        self.assertIn("<circle", adapters.symbol(items[0]["id"]))
        self.assertIn("<rect", adapters.symbol(items[1]["id"]))
        symbols = self.skill / "assets/symbols"
        (symbols / "spare.svg").write_text("<svg/>", encoding="utf8")
        for key in ("spare.svg", "one/../spare.svg", "box", "../box.svg", "/box.svg"):
            with self.assertRaises(ValueError):
                adapters.symbol(key)
        (symbols / "one/box.svg").write_text("<svg><script/></svg>", encoding="utf8")
        with self.assertRaises(ValueError):
            adapters.symbol("one/box.svg")
        (symbols / "index.json").write_text('{"entries":[]}', encoding="utf8")
        self.assertEqual(adapters.symbols(), [])
        with self.assertRaises(ValueError):
            adapters.symbol("two/box.svg")

    @mock.patch("backend.adapters.urlopen")
    def test_no_implicit_install_and_pinned_archive(self, request):
        os.environ["FIGGENIE_PATH"] = str(self.base / "missing")
        self.assertIsNone(adapters.discover())
        self.assertEqual(adapters.symbols(), [])
        self.assertEqual(adapters.palette_list(), [])
        request.assert_not_called()
        os.environ["FIGGENIE_PATH"] = ""
        stream = BytesIO()
        prefix = "upstream-" + adapters.COMMIT + "/"
        with ZipFile(stream, "w") as archive:
            for path in self.checkout.rglob("*"):
                if path.is_file():
                    archive.write(path, prefix + path.relative_to(self.checkout).as_posix())
        stream.seek(0)
        request.return_value = stream
        installed = adapters.install()
        self.assertEqual(request.call_count, 1)
        self.assertTrue(request.call_args.args[0].endswith(adapters.COMMIT))
        self.assertEqual(installed, adapters.discover())
        self.assertEqual(adapters.install(), installed)
        self.assertEqual(request.call_count, 1)

    @mock.patch("backend.adapters.urlopen")
    def test_archive_traversal(self, request):
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr(f"upstream-{adapters.COMMIT}/../bad", b"x")
        stream.seek(0)
        request.return_value = stream
        with self.assertRaises(ValueError):
            adapters.install()
