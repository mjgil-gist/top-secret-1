"""TDD: BITMAP and MFT_META_LAYOUT grammar.

Written before the structs, generators, manifests and check tool exist:
these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402
from layout import View  # noqa: E402

BITMAP_FIELDS = [
    ("cluster_count", 0x00, 4),
    ("flags", 0x04, 1),
    ("reserved", 0x05, 3),
]

META_FIELDS = [
    ("meta_index", 0x00, 4),
    ("record_size", 0x04, 4),
    ("cluster_size", 0x08, 4),
    ("flags", 0x0C, 4),
]


def reproduce(manifest_name: str) -> bytes:
    manifest = json.loads((ROOT / "corpus" / "manifests" / manifest_name).read_text())
    generator = ROOT / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "record.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed",
               str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
        return out.read_bytes()


class BitmapAndMetaGrammar(unittest.TestCase):
    def _struct(self, name: str) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == name), None)
        self.assertIsNotNone(struct, f"{name} is not declared")
        return struct

    def test_bitmap_struct_declared(self) -> None:
        struct = self._struct("BITMAP")
        self.assertEqual(struct.size, 8)
        for name, offset, size in BITMAP_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_meta_layout_struct_declared(self) -> None:
        struct = self._struct("MFT_META_LAYOUT")
        self.assertEqual(struct.size, 16)
        for name, offset, size in META_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_bitmap_fixture_bounds(self) -> None:
        data = reproduce("bitmap-001.json")
        view = View(self._struct("BITMAP"), data, root=ROOT)
        self.assertEqual(len(data), 8)
        self.assertGreater(view.integer("cluster_count"), 0)
        self.assertEqual(view.raw("reserved"), b"\x00" * 3)

    def test_bitmap_flag_enumerated(self) -> None:
        data = reproduce("bitmap-001.json")
        view = View(self._struct("BITMAP"), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        entry = next((e for e in enums["enumerations"] if e["field"] == "BITMAP.flags"), None)
        self.assertIsNotNone(entry)
        self.assertIn(view.integer("flags"), {v["raw"] for v in entry["values"]})

    def test_meta_fixture_bounds(self) -> None:
        data = reproduce("metas-001.json")
        view = View(self._struct("MFT_META_LAYOUT"), data, root=ROOT)
        self.assertEqual(len(data), 16)
        self.assertGreater(view.integer("record_size"), 0)
        self.assertEqual(view.integer("record_size") % 8, 0)
        self.assertGreater(view.integer("cluster_size"), 0)

    def test_meta_enums(self) -> None:
        data = reproduce("metas-001.json")
        view = View(self._struct("MFT_META_LAYOUT"), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        for field in ("MFT_META_LAYOUT.meta_index", "MFT_META_LAYOUT.flags"):
            entry = next((e for e in enums["enumerations"] if e["field"] == field), None)
            self.assertIsNotNone(entry, field)
            self.assertIn(view.integer(field.split(".")[1]),
                          {v["raw"] for v in entry["values"]})

    def test_invariant_tool_passes(self) -> None:
        tool = ROOT / "tools" / "check_meta_bitmap_invariants.py"
        self.assertTrue(tool.is_file(), "check_meta_bitmap_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
