"""TDD: Tier C descriptors — USN journal record, reparse point and quota record.

Written before the structs, enums, fixtures, generators and check tool
exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402
from layout import View  # noqa: E402

USN_FIELDS = [
    ("record_length", 0x00, 4),
    ("major_version", 0x04, 2),
    ("minor_version", 0x06, 2),
    ("file_reference", 0x08, 8),
    ("parent_reference", 0x10, 8),
    ("usn", 0x18, 8),
    ("timestamp", 0x20, 8),
    ("reason", 0x28, 4),
    ("source_info", 0x2C, 4),
    ("security_id", 0x30, 4),
    ("file_attributes", 0x34, 4),
    ("file_name_length", 0x38, 2),
    ("file_name_offset", 0x3A, 2),
]

REPARSE_FIELDS = [
    ("reparse_tag", 0x00, 4),
    ("reparse_data_length", 0x04, 2),
    ("reserved", 0x06, 2),
]

QUOTA_FIELDS = [
    ("owner_security_id", 0x00, 4),
    ("quota_limit", 0x04, 8),
    ("quota_used", 0x0C, 8),
    ("flags", 0x14, 4),
    ("reserved", 0x18, 4),
]


class TierCDescriptors(unittest.TestCase):
    def _struct(self, name: str) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == name), None)
        self.assertIsNotNone(struct, f"{name} is not declared")
        return struct

    def test_usn_record_declared(self) -> None:
        struct = self._struct("USN_RECORD")
        self.assertEqual(struct.size, 60)
        for name, offset, size in USN_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_reparse_point_declared(self) -> None:
        struct = self._struct("REPARSE_POINT")
        self.assertEqual(struct.size, 8)
        for name, offset, size in REPARSE_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_quota_record_declared(self) -> None:
        struct = self._struct("QUOTA_RECORD")
        self.assertEqual(struct.size, 28)
        for name, offset, size in QUOTA_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_enumerations_declared(self) -> None:
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        fields = {e["field"]: e for e in enums["enumerations"]}
        for field in ("USN_RECORD.reason", "REPARSE_POINT.reparse_tag", "QUOTA_RECORD.flags"):
            self.assertIn(field, fields, field)
            self.assertGreaterEqual(len(fields[field]["values"]), 2, field)

    def test_fixtures_pass_invariant_tool(self) -> None:
        tool = ROOT / "tools" / "check_tierc_invariants.py"
        self.assertTrue(tool.is_file(), "check_tierc_invariants.py missing")
        import subprocess
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
