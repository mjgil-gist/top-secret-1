"""TDD: Tier C log redo payload records, integrity failure policy, EFS walk and
per-build table.

Written before the LOG_RECORD_PAYLOAD struct, tools/log_redo.py, the extra
integrity/EFS operations and the version_matrix build table exist: these tests
fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import log_redo  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    log_redo = None

import idl  # noqa: E402
import integrity_ops  # noqa: E402
import efs_ops  # noqa: E402
import version_matrix  # noqa: E402

PAYLOAD_FIELDS = [
    ("op_kind", 0x00, 2),
    ("payload_length", 0x02, 2),
    ("target_offset", 0x04, 8),
    ("target_range_length", 0x0C, 8),
    ("transaction_id", 0x14, 4),
    ("crc", 0x18, 4),
    ("reserved", 0x1C, 4),
]


def payload_record(op_kind: int, payload_length: int, target_offset: int,
                   target_range_length: int, transaction_id: int,
                   payload: bytes = b"", crc: int | None = None) -> bytes:
    buf = bytearray(32)
    buf[0:2] = op_kind.to_bytes(2, "big")
    buf[2:4] = payload_length.to_bytes(2, "big")
    buf[4:12] = target_offset.to_bytes(8, "big")
    buf[12:20] = target_range_length.to_bytes(8, "big")
    buf[20:24] = transaction_id.to_bytes(4, "big")
    buf[28:32] = (0).to_bytes(4, "big")
    if crc is None:
        body = bytes(buf[28:32]) + bytes(buf[:24]) + payload
        crc = sum(body) & 0xFFFFFFFF
    buf[24:28] = crc.to_bytes(4, "big")
    return bytes(buf)


class LogRecordPayloadGrammar(unittest.TestCase):
    def _struct(self) -> idl.Struct:
        structs, errors = idl.load_schema(ROOT)
        self.assertEqual(errors, [])
        struct = next((s for s in structs if s.name == "LOG_RECORD_PAYLOAD"), None)
        self.assertIsNotNone(struct, "LOG_RECORD_PAYLOAD is not declared")
        return struct

    def test_struct_declared_with_expected_fields(self) -> None:
        struct = self._struct()
        self.assertEqual(struct.size, 32)
        for name, offset, size in PAYLOAD_FIELDS:
            field = struct.field_named(name)
            self.assertIsNotNone(field, name)
            self.assertEqual((field.offset, field.size), (offset, size), name)

    def test_op_kind_is_enumerated(self) -> None:
        enums = json.loads((ROOT / "schema" / "enums.json").read_text())
        entry = next((e for e in enums["enumerations"]
                      if e["field"] == "LOG_RECORD_PAYLOAD.op_kind"), None)
        self.assertIsNotNone(entry)
        self.assertEqual({v["raw"] for v in entry["values"]}, {0, 1})

    def test_fixture_passes_invariant_tool(self) -> None:
        tool = ROOT / "tools" / "check_log_record_invariants.py"
        self.assertTrue(tool.is_file(), "check_log_record_invariants.py missing")
        proc = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class LogRedoApplication(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(log_redo, "tools/log_redo.py must exist")

    def test_write_payload_overwrites_the_target_range(self) -> None:
        target = bytearray(b"\x00" * 16)
        payload = b"ABCD"
        record = payload_record(0, 4, 4, 4, 7, payload)
        out = log_redo.apply(bytes(target), record, payload)
        self.assertEqual(out[4:8], b"ABCD")
        self.assertEqual(out[:4], b"\x00" * 4)

    def test_zero_payload_zeroes_the_target_range(self) -> None:
        target = bytearray(b"\xFF" * 16)
        record = payload_record(1, 0, 4, 8, 7)
        out = log_redo.apply(bytes(target), record, b"")
        self.assertEqual(out[4:12], b"\x00" * 8)
        self.assertEqual(out[:4], b"\xFF" * 4)

    def test_payload_length_mismatch_is_rejected(self) -> None:
        record = payload_record(0, 6, 0, 4, 7, b"ABC")
        with self.assertRaises(log_redo.RedoError):
            log_redo.apply(b"\x00" * 16, record, b"ABC")

    def test_out_of_bounds_range_is_rejected(self) -> None:
        record = payload_record(0, 4, 14, 4, 7, b"ABCD")
        with self.assertRaises(log_redo.RedoError):
            log_redo.apply(b"\x00" * 16, record, b"ABCD")

    def test_bad_crc_is_rejected(self) -> None:
        record = payload_record(0, 4, 0, 4, 7, b"ABCD", crc=0)
        with self.assertRaises(log_redo.RedoError):
            log_redo.apply(b"\x00" * 16, record, b"ABCD")

    def test_apply_sequence_applies_records_in_transaction_order(self) -> None:
        target = bytearray(b"\x00" * 16)
        first = (payload_record(0, 2, 0, 2, 1, b"HI"), b"HI")
        second = (payload_record(0, 2, 2, 2, 1, b"GO"), b"GO")
        out = log_redo.apply_sequence(bytes(target), [first, second])
        self.assertEqual(out[:4], b"HIGO")


class IntegrityFailurePolicy(unittest.TestCase):
    def test_policy_reports_reject_on_a_checksum_mismatch(self) -> None:
        header = bytearray(16)
        header[0:2] = (2).to_bytes(2, "big")
        header[2:4] = (32).to_bytes(2, "big")
        header[4:8] = (4).to_bytes(4, "big")
        header[8:16] = (8).to_bytes(8, "big")
        header = bytes(header)
        chonks = integrity_ops.seal(header, b"abcdefgh")
        verdict = integrity_ops.policy(header, b"abcdefgZ", chonks)
        self.assertEqual(verdict["status"], "reject")
        ok = integrity_ops.policy(header, b"abcdefgh", chonks)
        self.assertEqual(ok["status"], "accept")


class EfsBoundaryWalk(unittest.TestCase):
    def test_walk_returns_the_encrypted_span_bytes(self) -> None:
        header = bytearray(16)
        header[0:4] = b"EFS1"
        header[4:6] = (1).to_bytes(2, "big")
        header[6:8] = (256).to_bytes(2, "big")
        header[8:12] = (0).to_bytes(4, "big")
        header[12:16] = (8).to_bytes(4, "big")
        record = bytes(header) + b"\xAA" * 8 + b"tail"
        span_bytes = efs_ops.walk(record)
        self.assertEqual(span_bytes, b"\xAA" * 8)

    def test_walk_rejects_a_record_shorter_than_the_span(self) -> None:
        header = bytearray(16)
        header[0:4] = b"EFS1"
        header[4:6] = (1).to_bytes(2, "big")
        header[6:8] = (256).to_bytes(2, "big")
        header[8:12] = (0).to_bytes(4, "big")
        header[12:16] = (8).to_bytes(4, "big")
        with self.assertRaises(efs_ops.EfsError):
            efs_ops.walk(bytes(header) + b"\xAA" * 4)


class BuildTable(unittest.TestCase):
    def test_build_status_map_resolves_a_build_to_its_version(self) -> None:
        self.assertEqual(version_matrix.build_version(ROOT, 1000), (2, 0))

    def test_unknown_build_is_not_resolved(self) -> None:
        self.assertIsNone(version_matrix.build_version(ROOT, 999999))

    def test_every_build_entry_declares_a_version_in_the_matrix(self) -> None:
        for entry in version_matrix.builds(ROOT):
            self.assertTrue(version_matrix.supports(ROOT, entry["major"], entry["minor"],
                                                    "header_geometry"))


if __name__ == "__main__":
    unittest.main()
