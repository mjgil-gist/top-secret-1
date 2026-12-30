"""TDD: MFT record header grammar and fixup verification.

Written before the struct, generator, manifest and check tool exist: these
tests fail first and pass only once the Tier A header grammar is implemented.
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

EXPECTED_FIELDS = [
    ("record_signature", 0x00, 4),
    ("usa_offset", 0x04, 2),
    ("usa_count", 0x06, 2),
    ("lsn", 0x08, 8),
    ("sequence_number", 0x10, 2),
    ("hard_link_count", 0x12, 2),
    ("first_attr_offset", 0x14, 2),
    ("flags", 0x16, 2),
    ("used_size", 0x18, 4),
    ("alloc_size", 0x1C, 4),
    ("base_record", 0x20, 8),
    ("next_attr_id", 0x28, 2),
    ("pad", 0x2A, 2),
    ("reserved", 0x2C, 4),
]

MANIFEST = ROOT / "corpus" / "manifests" / "mft-rec-001.json"


def reproduce() -> bytes:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    generator = ROOT / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "record.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed", str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
        return out.read_bytes()


class MftRecordHeaderGrammar(unittest.TestCase):
    def _struct(self) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == "MFT_RECORD_HEADER"), None)
        self.assertIsNotNone(struct, "MFT_RECORD_HEADER is not declared")
        return struct

    def test_struct_declared_with_expected_fields(self) -> None:
        struct = self._struct()
        self.assertEqual(struct.size, 48)
        for name, offset, size in EXPECTED_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, f"missing field {name}")
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_fixture_is_a_fixup_verified_record(self) -> None:
        data = reproduce()
        self.assertEqual(len(data), 1024)
        view = View(self._struct(), data, root=ROOT)
        fixup.verify(data, view.integer("usa_offset"), view.integer("usa_count"))

    def test_fixture_signature_and_bounds(self) -> None:
        data = reproduce()
        view = View(self._struct(), data, root=ROOT)
        self.assertEqual(view.raw("record_signature"), b"FILE")
        self.assertLessEqual(view.integer("used_size"), view.integer("alloc_size"))
        self.assertEqual(view.integer("alloc_size"), len(data))
        self.assertGreater(view.integer("sequence_number"), 0)

    def test_flags_are_enumerated(self) -> None:
        data = reproduce()
        view = View(self._struct(), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text(encoding="utf-8"))
        entry = next((e for e in enums["enumerations"]
                      if e["field"] == "MFT_RECORD_HEADER.flags"), None)
        self.assertIsNotNone(entry)
        allowed = {v["raw"] for v in entry["values"]}
        self.assertIn(view.integer("flags"), allowed)

    def test_header_invariant_tool_passes(self) -> None:
        tool = ROOT / "tools" / "check_mft_header_invariants.py"
        self.assertTrue(tool.is_file(), "check_mft_header_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
