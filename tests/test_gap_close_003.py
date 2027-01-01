"""TDD: close the declared c-secure-metadata gap.

Gap: the SDS table is built from the record stream rather than from synthetic
descriptors. A record stream is a sequence of fixed-size records; each record
carries its 16-byte SECURITY_DESCRIPTOR at offset 0 and padding up to the
record size. Walking the stream validates every descriptor, indexes the valid
ones by their sds_id in an SdsTable, and reports one finding per rejected
record with the record index.

Written before the stream walker exists: these tests fail first and pass only
once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import secure_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    secure_ops = None

import fixture_ops  # noqa: E402

RECORD_SIZE = 32


def descriptor(sds_id: int = 1, revision: int = 1, control: int = 1,
               owner: int = 20, group: int = 24, sacl: int = 0,
               dacl: int = 28) -> bytes:
    buf = bytearray(16)
    buf[0] = revision
    buf[1] = control
    buf[2:4] = owner.to_bytes(2, "big")
    buf[4:6] = group.to_bytes(2, "big")
    buf[6:8] = sacl.to_bytes(2, "big")
    buf[8:10] = dacl.to_bytes(2, "big")
    buf[12:16] = sds_id.to_bytes(4, "big")
    return bytes(buf)


def record(desc: bytes, record_size: int = RECORD_SIZE) -> bytes:
    """A record stream entry: the descriptor followed by zero padding."""
    assert len(desc) == 16
    return desc + b"\x00" * (record_size - 16)


class SdsStream(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(secure_ops, "tools/secure_ops.py must exist")
        if not hasattr(secure_ops, "table_from_stream"):
            self.fail("secure_ops.table_from_stream must exist")

    def test_a_stream_of_valid_records_indexes_every_descriptor(self) -> None:
        stream = record(descriptor(1)) + record(descriptor(2)) + record(descriptor(3))
        table, findings = secure_ops.table_from_stream(stream, RECORD_SIZE)
        self.assertEqual(findings, [])
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get(2), record(descriptor(2))[:16])
        self.assertIsNone(table.get(4))

    def test_an_invalid_record_is_skipped_and_reported_by_index(self) -> None:
        stream = (record(descriptor(1))
                  + record(descriptor(2, revision=9))
                  + record(descriptor(3)))
        table, findings = secure_ops.table_from_stream(stream, RECORD_SIZE)
        self.assertEqual(len(table), 2)
        self.assertIsNone(table.get(2))
        self.assertEqual(len(findings), 1)
        self.assertIn("record 1", findings[0])

    def test_the_record_index_counts_every_record_including_rejected_ones(self) -> None:
        stream = record(descriptor(1, sds_id=0)) + record(descriptor(5))
        table, findings = secure_ops.table_from_stream(stream, RECORD_SIZE)
        self.assertEqual(len(table), 1)
        self.assertIsNotNone(table.get(5))
        self.assertTrue(any("record 0" in f for f in findings), findings)

    def test_a_duplicate_sds_id_keeps_the_later_descriptor(self) -> None:
        first = descriptor(7, control=1)
        later = descriptor(7, control=2)
        stream = record(first) + record(later)
        table, findings = secure_ops.table_from_stream(stream, RECORD_SIZE)
        self.assertEqual(findings, [])
        self.assertEqual(table.get(7), later)

    def test_a_short_trailing_chunk_is_reported_rather_than_ignored(self) -> None:
        stream = record(descriptor(1)) + b"\x00" * 8
        _table, findings = secure_ops.table_from_stream(stream, RECORD_SIZE)
        self.assertTrue(any("trailing" in f for f in findings), findings)

    def test_a_zero_record_size_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            secure_ops.table_from_stream(b"", 0)

    def test_an_empty_stream_yields_an_empty_table(self) -> None:
        table, findings = secure_ops.table_from_stream(b"", RECORD_SIZE)
        self.assertEqual(len(table), 0)
        self.assertEqual(findings, [])

    def test_the_pinned_descriptor_round_trips_through_a_single_record_stream(self) -> None:
        desc = fixture_ops.generate(ROOT, "sec-001")
        table, findings = secure_ops.table_from_stream(
            record(desc, 320), 320)
        self.assertEqual(findings, [])
        self.assertEqual(len(table), 1)
        self.assertEqual(table.get(1), desc)


if __name__ == "__main__":
    unittest.main()
