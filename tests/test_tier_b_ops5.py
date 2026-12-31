"""TDD: INDEX_ROOT grammar and Tier B attribute insertion into an MFT record.

Written before the INDEX_ROOT struct, its fixture/enum/invariants and
tools/attr_insert.py exist: these tests fail first and pass only once
implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import attr_insert  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    attr_insert = None

import idl  # noqa: E402

INDEX_ROOT_FIELDS = [
    ("attr_type", 0x00, 4),
    ("collation_rule", 0x04, 4),
    ("index_entry_size", 0x08, 4),
    ("clusters_per_index_record", 0x0C, 1),
    ("reserved", 0x0D, 3),
]


def attribute(record_length: int, attr_type: int = 0x80) -> bytes:
    """Build one 8-byte-aligned attribute header record."""
    buf = bytearray(record_length)
    buf[0:4] = attr_type.to_bytes(4, "big")
    buf[4:8] = record_length.to_bytes(4, "big")
    return bytes(buf)


class IndexRootGrammar(unittest.TestCase):
    def _struct(self) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == "INDEX_ROOT"), None)
        self.assertIsNotNone(struct, "INDEX_ROOT is not declared")
        return struct

    def test_index_root_struct_declared(self) -> None:
        struct = self._struct()
        self.assertEqual(struct.size, 16)
        for name, offset, size in INDEX_ROOT_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_index_root_enumerated_fields(self) -> None:
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        collation = next((e for e in enums["enumerations"]
                          if e["field"] == "INDEX_ROOT.collation_rule"), None)
        self.assertIsNotNone(collation)
        self.assertEqual({v["raw"] for v in collation["values"]}, {1, 2, 3})

    def test_index_root_fixture_passes_invariant_tool(self) -> None:
        tool = ROOT / "tools" / "check_index_root_invariants.py"
        self.assertTrue(tool.is_file(), "check_index_root_invariants.py missing")
        import subprocess
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class AttributeInsertion(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(attr_insert, "tools/attr_insert.py must exist")

    def _record(self) -> bytes:
        buf = bytearray(1024)
        first = 56
        buf[first : first + 24] = attribute(24)
        used = first + 24
        buf[0x26:0x28] = used.to_bytes(2, "big")   # MFT_RECORD_HEADER.used_size
        buf[0x14:0x16] = first.to_bytes(2, "big")  # first_attr_offset
        return bytes(buf)

    def test_insert_appends_the_attribute_at_the_used_size_offset(self) -> None:
        record = self._record()
        updated, new_used = attr_insert.insert(record, 56, 80, attribute(16))
        self.assertEqual(new_used, 80 + 16)
        self.assertEqual(updated[80:84], (0x80).to_bytes(4, "big"))
        self.assertEqual(int.from_bytes(updated[0x26:0x28], "big"), 96)

    def test_insert_aligns_the_new_attribute_to_eight_bytes(self) -> None:
        record = self._record()
        updated, new_used = attr_insert.insert(record, 56, 81, attribute(16))
        self.assertEqual((new_used - 16) % 8, 0)
        self.assertEqual(updated[(new_used - 16) : (new_used - 12)],
                         (0x80).to_bytes(4, "big"))

    def test_insert_rejects_a_record_that_is_not_eight_byte_aligned(self) -> None:
        record = self._record()
        with self.assertRaises(attr_insert.AttrInsertError):
            attr_insert.insert(record, 56, 80, attribute(12))

    def test_insert_rejects_a_record_that_would_overrun_the_allocation(self) -> None:
        record = self._record()
        with self.assertRaises(attr_insert.AttrInsertError):
            attr_insert.insert(record, 56, 1000, attribute(64))

    def test_insert_rejects_a_record_length_below_the_attribute_header(self) -> None:
        record = self._record()
        with self.assertRaises(attr_insert.AttrInsertError):
            attr_insert.insert(56, 0, attribute(8)) if False else attr_insert.insert(
                record, 56, 80, attribute(8))


if __name__ == "__main__":
    unittest.main()
