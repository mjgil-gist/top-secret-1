"""TDD: FILE_NAME_ATTRIBUTE and ATTRIBUTE_LIST_ENTRY grammar.

Written before the structs, generators, manifests, check tool and enums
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

FILE_NAME_FIELDS = [
    ("parent_directory_ref", 0x00, 8),
    ("create_time", 0x08, 8),
    ("modify_time", 0x10, 8),
    ("mft_modify_time", 0x18, 8),
    ("read_time", 0x20, 8),
    ("allocated_size", 0x28, 8),
    ("real_size", 0x30, 8),
    ("flags", 0x38, 4),
    ("reparse_value", 0x3C, 4),
    ("name_length", 0x40, 1),
    ("name_namespace", 0x41, 1),
]

ATTR_LIST_FIELDS = [
    ("attr_type", 0x00, 4),
    ("record_length", 0x04, 2),
    ("name_length", 0x06, 1),
    ("name_offset", 0x07, 1),
    ("start_vcn", 0x08, 8),
    ("base_record_ref", 0x10, 8),
    ("attribute_id", 0x18, 2),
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


class FileNameAndAttrListGrammar(unittest.TestCase):
    def _struct(self, name: str) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == name), None)
        self.assertIsNotNone(struct, f"{name} is not declared")
        return struct

    def test_file_name_struct_declared(self) -> None:
        struct = self._struct("FILE_NAME_ATTRIBUTE")
        self.assertEqual(struct.size, 66)
        for name, offset, size in FILE_NAME_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_attribute_list_struct_declared(self) -> None:
        struct = self._struct("ATTRIBUTE_LIST_ENTRY")
        self.assertEqual(struct.size, 26)
        for name, offset, size in ATTR_LIST_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_file_name_fixture_bounds(self) -> None:
        data = reproduce("fname-001.json")
        view = View(self._struct("FILE_NAME_ATTRIBUTE"), data, root=ROOT)
        self.assertEqual(len(data), 66)
        self.assertGreater(view.integer("name_length"), 0)
        self.assertGreaterEqual(view.integer("allocated_size"), view.integer("real_size"))

    def test_file_name_enumerated_fields(self) -> None:
        data = reproduce("fname-001.json")
        view = View(self._struct("FILE_NAME_ATTRIBUTE"), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        for field in ("FILE_NAME_ATTRIBUTE.flags", "FILE_NAME_ATTRIBUTE.name_namespace"):
            entry = next((e for e in enums["enumerations"] if e["field"] == field), None)
            self.assertIsNotNone(entry, field)
            self.assertIn(view.integer(field.split(".")[1]),
                          {v["raw"] for v in entry["values"]})

    def test_attribute_list_fixture_bounds(self) -> None:
        data = reproduce("attrlist-001.json")
        view = View(self._struct("ATTRIBUTE_LIST_ENTRY"), data, root=ROOT)
        self.assertEqual(len(data), 26)
        self.assertGreaterEqual(view.integer("record_length"), 26)
        self.assertEqual(view.integer("name_offset"), 0)

    def test_attribute_list_type_matches_attribute_header_enum(self) -> None:
        data = reproduce("attrlist-001.json")
        view = View(self._struct("ATTRIBUTE_LIST_ENTRY"), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        entry = next(e for e in enums["enumerations"]
                     if e["field"] == "ATTRIBUTE_HEADER.attr_type")
        self.assertIn(view.integer("attr_type"), {v["raw"] for v in entry["values"]})

    def test_invariant_tool_passes(self) -> None:
        tool = ROOT / "tools" / "check_naming_invariants.py"
        self.assertTrue(tool.is_file(), "check_naming_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
