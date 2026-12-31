"""TDD: Tier C feature descriptors — security, TxF, EFS, integrity streams, dedup.

Written before the structs, enums, fixtures and check tool exist: these tests
fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402
import dashboard  # noqa: E402

EXPECTED = {
    "SECURITY_DESCRIPTOR": (16, [
        ("revision", 0x00, 1), ("control", 0x01, 1), ("owner_offset", 0x02, 2),
        ("group_offset", 0x04, 2), ("sacl_offset", 0x06, 2), ("dacl_offset", 0x08, 2),
        ("reserved", 0x0A, 2), ("sds_id", 0x0C, 4)]),
    "TXF_TRANSACTION": (24, [
        ("version", 0x00, 2), ("tx_state", 0x02, 2), ("tx_id", 0x04, 8),
        ("isolation_level", 0x0C, 4), ("log_frame_lsn", 0x10, 8)]),
    "EFS_HEADER": (16, [
        ("efs_marker", 0x00, 4), ("version", 0x04, 2), ("key_size_bits", 0x06, 2),
        ("cipher_suite", 0x08, 4), ("data_length", 0x0C, 4)]),
    "INTEGRITY_STREAM": (16, [
        ("checksum_type", 0x00, 2), ("checksum_size", 0x02, 2), ("chunk_size", 0x04, 4),
        ("stream_size", 0x08, 8)]),
    "DEDUP_CHUNK_RECORD": (24, [
        ("chunk_offset", 0x00, 8), ("chunk_length", 0x08, 4),
        ("hash_algorithm", 0x0C, 4), ("hash_prefix", 0x10, 8)]),
}


class TierCFeatureDescriptors(unittest.TestCase):
    def _structs(self) -> dict:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        return {s.name: s for s in structs}

    def test_structs_declared_with_expected_fields(self) -> None:
        by_name = self._structs()
        for name, (size, fields) in EXPECTED.items():
            struct = by_name.get(name)
            self.assertIsNotNone(struct, f"{name} is not declared")
            self.assertEqual(struct.size, size, name)
            for fname, offset, fsize in fields:
                field = struct.field_named(fname)
                self.assertIsNotNone(field, f"{name}.{fname}")
                self.assertEqual((field.offset, field.size), (offset, fsize),
                                 f"{name}.{fname}")

    def test_enums_declared(self) -> None:
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        fields = {e["field"]: e for e in enums["enumerations"]}
        for field in ("SECURITY_DESCRIPTOR.control", "TXF_TRANSACTION.tx_state",
                      "TXF_TRANSACTION.isolation_level", "EFS_HEADER.cipher_suite",
                      "INTEGRITY_STREAM.checksum_type", "DEDUP_CHUNK_RECORD.hash_algorithm"):
            self.assertIn(field, fields, field)
            self.assertGreaterEqual(len(fields[field]["values"]), 2, field)

    def test_fixtures_pass_invariant_tool(self) -> None:
        tool = ROOT / "tools" / "check_tierc_features_invariants.py"
        self.assertTrue(tool.is_file(), "check_tierc_features_invariants.py missing")
        import subprocess
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_roadmap_items_are_no_longer_missing(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        by_id = {i["id"]: i for i in roadmap["items"]}
        for ident in ("c-secure-metadata", "c-txf", "c-efs-boundary",
                      "c-integrity-streams", "c-dedup"):
            self.assertNotEqual(by_id[ident]["status"], "missing", ident)
            self.assertNotIn(ident, ())


if __name__ == "__main__":
    unittest.main()
