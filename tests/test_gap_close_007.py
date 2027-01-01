"""TDD: close the declared c-efs-boundary gap.

Gap: the EFS boundary has to be enforced inside a record walk rather than only
as a standalone header check. A record list walk applies the boundary rule to
every record: a record that carries the EFS marker must be exactly header plus
encrypted span (no trailing bytes, no short span) and is marked encrypted; a
record that does not carry the marker is plain and passes through unchanged.

Written before the record-walk boundary enforcement exists: these tests fail
first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import efs_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    efs_ops = None

import fixture_ops  # noqa: E402


def header(marker: bytes = b"EFS1", data_length: int = 64) -> bytes:
    buf = bytearray(16)
    buf[0:4] = marker
    buf[4:6] = (1).to_bytes(2, "big")
    buf[6:8] = (256).to_bytes(2, "big")
    buf[8:12] = (0).to_bytes(4, "big")
    buf[12:16] = data_length.to_bytes(4, "big")
    return bytes(buf)


def encrypted_record(data_length: int = 64, trailing: int = 0,
                     marker: bytes = b"EFS1") -> bytes:
    return header(marker, data_length) + b"\x33" * data_length + b"\x00" * trailing


class RecordWalkBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(efs_ops, "tools/efs_ops.py must exist")
        if not hasattr(efs_ops, "walk_records"):
            self.fail("efs_ops.walk_records must exist")

    def test_a_plain_record_passes_the_walk_unchanged(self) -> None:
        plain = b"PLAINRECORD" + b"\x00" * 20
        result = efs_ops.walk_records([plain])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "plain")
        self.assertEqual(result[0]["value"], plain)

    def test_an_encrypted_record_is_accepted_with_its_span(self) -> None:
        rec = encrypted_record()
        result = efs_ops.walk_records([rec])
        self.assertEqual(result[0]["status"], "encrypted")
        self.assertEqual(result[0]["value"], rec[16:80])

    def test_a_record_with_trailing_bytes_is_rejected_by_the_walk(self) -> None:
        rec = encrypted_record(trailing=4)
        result = efs_ops.walk_records([rec])
        self.assertEqual(result[0]["status"], "reject")
        self.assertTrue(result[0]["findings"])

    def test_a_record_truncated_before_the_span_end_is_rejected(self) -> None:
        rec = encrypted_record(data_length=64)[:40]
        result = efs_ops.walk_records([rec])
        self.assertEqual(result[0]["status"], "reject")

    def test_a_record_with_a_bad_length_is_rejected_by_the_walk(self) -> None:
        rec = encrypted_record(data_length=7)
        result = efs_ops.walk_records([rec])
        self.assertEqual(result[0]["status"], "reject")

    def test_the_record_verdict_carries_the_status_of_every_record(self) -> None:
        good = encrypted_record()
        plain = b"P" * 32
        bad = encrypted_record(trailing=8)
        verdict = efs_ops.walk_record_list([plain, good, bad])
        self.assertEqual([v["status"] for v in verdict], ["plain", "encrypted", "reject"])
        self.assertEqual(sum(1 for v in verdict if v["status"] == "reject"), 1)

    def test_a_walk_reject_stops_the_stream_from_accepting(self) -> None:
        good = encrypted_record()
        bad = encrypted_record(trailing=8)
        self.assertTrue(efs_ops.walk_accepts([good]))
        self.assertFalse(efs_ops.walk_accepts([good, bad]))

    def test_the_pinned_fixture_encrypted_record_round_trips(self) -> None:
        h = fixture_ops.generate(ROOT, "efs-001")
        rec = h + b"\x33" * 64
        result = efs_ops.walk_records([rec])
        self.assertEqual(result[0]["status"], "encrypted")
        self.assertEqual(len(result[0]["value"]), 64)


if __name__ == "__main__":
    unittest.main()
