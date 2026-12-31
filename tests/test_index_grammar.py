"""TDD: index entry and index allocation block grammar.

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

import fixup  # noqa: E402
import idl  # noqa: E402
from layout import View  # noqa: E402

INDEX_ENTRY_FIELDS = [
    ("file_reference", 0x00, 8),
    ("entry_length", 0x08, 2),
    ("stream_length", 0x0A, 2),
    ("key_length", 0x0C, 2),
    ("flags", 0x0E, 2),
]

INDEX_BLOCK_FIELDS = [
    ("block_signature", 0x00, 4),
    ("usa_offset", 0x04, 2),
    ("usa_count", 0x06, 2),
    ("lsn", 0x08, 8),
    ("vcn", 0x10, 8),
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


class IndexGrammar(unittest.TestCase):
    def _struct(self, name: str) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == name), None)
        self.assertIsNotNone(struct, f"{name} is not declared")
        return struct

    def test_index_entry_struct_declared(self) -> None:
        struct = self._struct("INDEX_ENTRY")
        self.assertEqual(struct.size, 16)
        for name, offset, size in INDEX_ENTRY_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_index_block_struct_declared(self) -> None:
        struct = self._struct("INDEX_ALLOCATION_HEADER")
        self.assertEqual(struct.size, 24)
        for name, offset, size in INDEX_BLOCK_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_index_entry_fixture_bounds(self) -> None:
        data = reproduce("ientry-001.json")
        view = View(self._struct("INDEX_ENTRY"), data, root=ROOT)
        self.assertEqual(len(data), 16)
        self.assertGreaterEqual(view.integer("entry_length"), 16)
        self.assertGreaterEqual(view.integer("stream_length"), view.integer("key_length"))

    def test_index_entry_flags_enumerated(self) -> None:
        data = reproduce("ientry-001.json")
        view = View(self._struct("INDEX_ENTRY"), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        entry = next((e for e in enums["enumerations"] if e["field"] == "INDEX_ENTRY.flags"),
                     None)
        self.assertIsNotNone(entry)
        self.assertIn(view.integer("flags"), {v["raw"] for v in entry["values"]})

    def test_index_block_fixture_signature_and_fixup(self) -> None:
        data = reproduce("iblock-001.json")
        view = View(self._struct("INDEX_ALLOCATION_HEADER"), data, root=ROOT)
        self.assertEqual(len(data), 512)
        self.assertEqual(view.raw("block_signature"), b"INDX")
        fixup.verify(data, view.integer("usa_offset"), view.integer("usa_count"))

    def test_invariant_tool_passes(self) -> None:
        tool = ROOT / "tools" / "check_index_grammar_invariants.py"
        self.assertTrue(tool.is_file(), "check_index_grammar_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
