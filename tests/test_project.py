import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from backend.projects import copy_project, init_project, load_project, save_project, sync_project

ART = '<svg viewBox="0 0 12 12"><rect width="8" height="7"/></svg>'


class ProjectTests(TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.base = Path(td.name)
        self.src = self.base / "art"
        self.src.mkdir()
        self.dest = self.base / "project"
        self.first = self.src / "box.svg"
        self.first.write_text(ART, encoding="utf8")
        self.file = self.dest / "picker.json"

    def test_reference_sync_and_copy(self):
        child = self.src / "more"
        child.mkdir()
        second = child / "box.svg"
        second.write_text(ART, encoding="utf8")
        for name in ("exports", ".other"):
            path = child / name
            path.mkdir()
            (path / "ignored.svg").write_text(ART, encoding="utf8")
        project = init_project(self.src, self.dest)
        one, two = project["figures"]
        self.assertNotEqual(one["id"], two["id"])
        self.assertEqual(one["sha256"], hashlib.sha256(self.first.read_bytes()).hexdigest())
        with self.assertRaises(FileExistsError):
            init_project(self.src, self.dest)
        self.assertNotIn("<svg", self.file.read_text(encoding="utf8"))
        state = {"selected": [one["id"]], "colors": {"a": [1, 2]}}
        project.update(title="Group", state=state)
        one.update(title="Modified", order=4, svg="untrusted")
        saved = save_project(self.dest, project)
        self.assertEqual([f["id"] for f in saved["figures"]], [one["id"], two["id"]])
        self.assertEqual(saved["figures"][0]["order"], 4)
        self.assertEqual(saved["state"], state)
        self.assertNotIn("untrusted", self.file.read_text(encoding="utf8"))
        self.assertEqual(self.first.read_text(encoding="utf8"), ART)
        self.first.write_text(ART.replace("8", "6"), encoding="utf8")
        before = self.file.read_bytes()
        changed = load_project(self.dest)
        self.assertTrue(changed["warnings"])
        self.assertNotEqual(changed["figures"][0]["sha256"], one["sha256"])
        self.assertEqual(before, self.file.read_bytes())
        second.unlink()
        (self.src / "new.svg").write_text(ART, encoding="utf8")
        refreshed = sync_project(self.dest)
        self.assertTrue(refreshed["warnings"])
        self.assertEqual(refreshed["state"], state)
        self.assertEqual(refreshed["figures"][0]["title"], "Modified")
        second.write_text(ART, encoding="utf8")
        restored = sync_project(self.dest)
        self.assertEqual(restored["warnings"], [])
        self.assertEqual(restored["figures"][1]["id"], two["id"])
        self.assertEqual(len(restored["figures"]), 3)
        duplicate = self.base / "sub" / "copy"
        self.assertEqual(copy_project(self.dest, duplicate), restored)
        self.assertEqual(load_project(duplicate), restored)
        save_project(duplicate, {"title": "Other", "state": {}})
        self.assertEqual(load_project(self.dest), restored)
        with self.assertRaises(FileExistsError):
            copy_project(self.dest, duplicate)

    def test_slide_order_is_independent_of_gallery(self):
        group = self.src / "alpha"
        group.mkdir()
        for name in ("fig.svg", "fig.final.svg"):
            (group / name).write_text(ART, encoding="utf8")
        (group / "spec.json").write_text('{"meta":{"title":"Start"}}', encoding="utf8")
        (self.src / "schematics-layout.json").write_text(
            '{"scenes":[{"name":"box"},{"name":"alpha"}]}', encoding="utf8")
        a, b = init_project(self.src, self.dest)["figures"]
        self.assertEqual((a["id"], a["path"], a["title"], a["order"]),
                         ("alpha", "alpha/fig.svg", "Start", 2))
        self.assertEqual((b["id"], b["order"]), ("box", 1))
        save_project(self.dest, {"figures": [{"id": "alpha", "order": 3, "title": "Edit"}]})
        edited = sync_project(self.dest)["figures"][0]
        self.assertEqual((edited["id"], edited["order"], edited["title"]), ("alpha", 3, "Edit"))

    def test_source_integrity(self):
        with self.assertRaises(ValueError):
            init_project("", self.dest)
        with self.assertRaises(ValueError):
            init_project(Path(self.src.anchor), self.dest)
        init_project(self.src, self.dest)
        before = self.file.read_bytes()
        for patch in ({"source": ".."}, {"state": []}, {"figures": [{"id": "unknown"}]},
                      {"figures": [{"id": "box", "path": "../outside.svg"}]},
                      {"figures": [{"id": "box", "order": True}]}):
            with self.assertRaises(ValueError):
                save_project(self.dest, patch)
            self.assertEqual(before, self.file.read_bytes())
        for ref in ("../outside.svg", "nested/../../outside.svg", "exports/s.svg", "X:s.svg"):
            doc = json.loads(before)
            doc["figures"][0]["path"] = ref
            self.file.write_text(json.dumps(doc), encoding="utf8")
            with self.assertRaises(ValueError):
                load_project(self.dest)

    def test_unsafe_input(self):
        init_project(self.src, self.dest)
        self.first.write_text("<svg><script/></svg>", encoding="utf8")
        result = sync_project(self.dest)
        self.assertTrue(result["warnings"])
        self.assertEqual(result["figures"], [])

    def test_symlink(self):
        outside = self.base / "outside.svg"
        outside.write_text(ART, encoding="utf8")
        try:
            (self.src / "alias.svg").symlink_to(outside)
        except OSError:
            self.skipTest("Symlinks are unavailable")
        self.assertEqual(len(init_project(self.src, self.dest)["figures"]), 1)
