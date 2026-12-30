"""TDD: attribute header grammar.

Written before the struct, generator, manifest and check tool exist: these
tests fail first and pass only once the Tier A attribute header grammar is
implemented.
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

EXPECTED_FIELDS = [
    ("attr_type", 0x00, 4),
    ("record_length", 0x04, 4),
    ("non_resident", 0x08, 1),
    ("name_length", 0x09, 1),
    ("name_offset", 0x0A, 2),
    ("flags", 0x0C, 2),
    ("attribute_id", 0x0E, 2),
]

MANIFEST = ROOT / "corpus" / "manifests" / "attr-001.json"


def reproduce() -> bytes:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    generator = ROOT / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "attribute.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed", str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(proc.stderr)
        return out.read_bytes()


class AttributeHeaderGrammar(unittest.TestCase):
    def _struct(self) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == "ATTRIBUTE_HEADER"), None)
        self.assertIsNotNone(struct, "ATTRIBUTE_HEADER is not declared")
        return struct

    def test_struct_declared_with_expected_fields(self) -> None:
        struct = self._struct()
        self.assertEqual(struct.size, 16)
        for name, offset, size in EXPECTED_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, f"missing field {name}")
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_fixture_bounds_and_types(self) -> None:
        data = reproduce()
        self.assertEqual(len(data), 16)
        view = View(self._struct(), data, root=ROOT)
        self.assertGreaterEqual(view.integer("record_length"), view.struct.size)
        self.assertEqual(view.integer("record_length") % 8, 0)
        self.assertIn(view.integer("non_resident"), (0, 1))

    def test_enumerated_type_and_flags(self) -> None:
        data = reproduce()
        view = View(self._struct(), data, root=ROOT)
        enums = json.loads((ROOT / "schema" / "enums.json").read_text(encoding="utf-8"))
        type_entry = next((e for e in enums["enumerations"]
                           if e["field"] == "ATTRIBUTE_HEADER.attr_type"), None)
        flags_entry = next((e for e in enums["enumerations"]
                            if e["field"] == "ATTRIBUTE_HEADER.flags"), None)
        self.assertIsNotNone(type_entry)
        self.assertIsNotNone(flags_entry)
        self.assertIn(view.integer("attr_type"), {v["raw"] for v in type_entry["values"]})
        self.assertIn(view.integer("flags"), {v["raw"] for v in flags_entry["values"]})

    def test_name_offset_rule(self) -> None:
        data = reproduce()
        view = View(self._struct(), data, root=ROOT)
        if view.integer("name_length") == 0:
            self.assertEqual(view.integer("name_offset"), 0)
        else:
            self.assertGreaterEqual(view.integer("name_offset"), view.struct.size)

    def test_invariant_tool_passes(self) -> None:
        tool = ROOT / "tools" / "check_attribute_invariants.py"
        self.assertTrue(tool.is_file(), "check_attribute_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
