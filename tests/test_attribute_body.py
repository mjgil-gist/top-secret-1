"""TDD: resident and non-resident attribute bodies and runlist decoding.

Written before the structs, generators, manifests, decoder and check tool
exist: these tests fail first and pass only once implemented.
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

try:
    import runlist  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    runlist = None

RESIDENT_FIELDS = [
    ("value_length", 0x00, 4),
    ("value_offset", 0x04, 2),
    ("resident_flags", 0x06, 1),
    ("reserved", 0x07, 1),
]

NON_RESIDENT_FIELDS = [
    ("start_vcn", 0x00, 8),
    ("last_vcn", 0x08, 8),
    ("runlist_offset", 0x10, 2),
    ("compression_unit", 0x12, 2),
    ("pad", 0x14, 4),
    ("allocated_size", 0x18, 8),
    ("real_size", 0x20, 8),
    ("initialized_size", 0x28, 8),
    ("compressed_size", 0x30, 8),
    ("reserved", 0x38, 8),
]


def reproduce(manifest_name: str) -> bytes:
    manifest = json.loads((ROOT / "corpus" / "manifests" / manifest_name).read_text())
    generator = ROOT / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "body.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed",
               str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
        return out.read_bytes()


class AttributeBodyGrammar(unittest.TestCase):
    def _struct(self, name: str) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == name), None)
        self.assertIsNotNone(struct, f"{name} is not declared")
        return struct

    def test_resident_body_declared(self) -> None:
        struct = self._struct("RESIDENT_ATTRIBUTE")
        self.assertEqual(struct.size, 8)
        for name, offset, size in RESIDENT_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_non_resident_body_declared(self) -> None:
        struct = self._struct("NON_RESIDENT_ATTRIBUTE")
        self.assertEqual(struct.size, 64)
        for name, offset, size in NON_RESIDENT_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_resident_fixture_bounds(self) -> None:
        data = reproduce("res-001.json")
        view = View(self._struct("RESIDENT_ATTRIBUTE"), data, root=ROOT)
        self.assertEqual(len(data), 8)
        self.assertEqual(view.raw("reserved"), b"\x00")
        self.assertGreaterEqual(view.integer("value_length"), 1)

    def test_non_resident_fixture_bounds(self) -> None:
        data = reproduce("nonres-001.json")
        view = View(self._struct("NON_RESIDENT_ATTRIBUTE"), data, root=ROOT)
        self.assertEqual(len(data), 64)
        self.assertLessEqual(view.integer("start_vcn"), view.integer("last_vcn"))
        self.assertGreaterEqual(view.integer("allocated_size"), view.integer("real_size"))
        self.assertGreaterEqual(view.integer("real_size"), view.integer("initialized_size"))
        self.assertGreaterEqual(view.integer("runlist_offset"), 64)
        self.assertEqual(view.raw("pad"), b"\x00" * 4)
        self.assertEqual(view.raw("reserved"), b"\x00" * 8)

    def test_runlist_decodes_dense_and_sparse_entries(self) -> None:
        self.assertIsNotNone(runlist, "tools/runlist.py must exist")
        entries = runlist.decode(b"\x21\x08\x40\x00\x01\x05\x00")
        self.assertEqual(entries, [
            {"length": 8, "lcn": 64, "sparse": False},
            {"length": 5, "lcn": None, "sparse": True},
        ])

    def test_runlist_rejects_missing_terminator(self) -> None:
        self.assertIsNotNone(runlist)
        with self.assertRaises(runlist.RunlistError):
            runlist.decode(b"\x21\x08\x40\x00")

    def test_runlist_rejects_truncated_entry(self) -> None:
        self.assertIsNotNone(runlist)
        with self.assertRaises(runlist.RunlistError):
            runlist.decode(b"\x21\x08\x40\x00\x01")

    def test_runlist_tracks_negative_delta(self) -> None:
        self.assertIsNotNone(runlist)
        entries = runlist.decode(b"\x11\x02\x64\x11\x03\xfe\x00")
        self.assertEqual(entries, [
            {"length": 2, "lcn": 100, "sparse": False},
            {"length": 3, "lcn": 98, "sparse": False},
        ])

    def test_invariant_tools_pass(self) -> None:
        for tool_name in ("check_resident_invariants.py", "check_nonresident_invariants.py"):
            tool = ROOT / "tools" / tool_name
            self.assertTrue(tool.is_file(), f"{tool_name} missing")
            proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
