"""TDD: Tier C depth — transaction undo, quota cycle, EFS enforcement, dedup store.

Written before tools/log_undo.py, tools/chunk_store.py and the extra
quota/efs behaviour exist: these tests fail first and pass once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import log_undo  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    log_undo = None

try:
    import chunk_store  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    chunk_store = None

import quota_ops  # noqa: E402
import efs_ops  # noqa: E402


def payload_record(op_kind: int, payload: bytes, offset: int, range_len: int,
                   tx: int, crc: int | None = None) -> bytes:
    buf = bytearray(32)
    buf[0:2] = op_kind.to_bytes(2, "big")
    buf[2:4] = len(payload).to_bytes(2, "big")
    buf[4:12] = offset.to_bytes(8, "big")
    buf[12:20] = range_len.to_bytes(8, "big")
    buf[20:24] = tx.to_bytes(4, "big")
    if crc is None:
        body = bytes(buf[28:32]) + bytes(buf[:24]) + payload
        crc = sum(body) & 0xFFFFFFFF
    buf[24:28] = crc.to_bytes(4, "big")
    return bytes(buf)


class UndoHistory(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(log_undo, "tools/log_undo.py must exist")

    def test_applying_records_keeps_an_undo_history(self) -> None:
        target = b"\x00" * 8
        rec = payload_record(0, b"AB", 0, 2, 1)
        result = log_undo.apply_with_undo(target, [(rec, b"AB")])
        self.assertEqual(result.target[:2], b"AB")
        self.assertEqual(len(result.undo), 1)

    def test_rollback_restores_the_original_target(self) -> None:
        target = b"\x11\x22\x33\x44\x55\x66\x77\x88"
        rec1 = payload_record(0, b"AB", 0, 2, 1)
        rec2 = payload_record(1, b"", 4, 2, 1)
        result = log_undo.apply_with_undo(target, [(rec1, b"AB"), (rec2, b"")])
        self.assertNotEqual(result.target, target)
        restored = log_undo.rollback(result)
        self.assertEqual(restored, target)

    def test_rollback_of_an_empty_history_returns_the_target(self) -> None:
        result = log_undo.apply_with_undo(b"\x00" * 4, [])
        self.assertEqual(log_undo.rollback(result), b"\x00" * 4)

    def test_history_records_each_prior_byte_range(self) -> None:
        target = b"\x00" * 8
        rec = payload_record(0, b"AB", 2, 2, 1)
        result = log_undo.apply_with_undo(target, [(rec, b"AB")])
        entry = result.undo[0]
        self.assertEqual(entry["offset"], 2)
        self.assertEqual(entry["before"], b"\x00\x00")

    def test_a_bad_record_raises_without_changing_the_target(self) -> None:
        target = b"\x00" * 8
        bad = payload_record(0, b"AB", 0, 2, 1, crc=0)
        with self.assertRaises(Exception):
            log_undo.apply_with_undo(target, [(bad, b"AB")])


class QuotaCycle(unittest.TestCase):
    def _record(self, limit: int, used: int, flags: int = 1) -> bytes:
        buf = bytearray(28)
        buf[0:4] = (256).to_bytes(4, "big")
        buf[4:12] = limit.to_bytes(8, "big")
        buf[12:20] = used.to_bytes(8, "big")
        buf[20:24] = flags.to_bytes(4, "big")
        return bytes(buf)

    def test_charge_credit_recharge_cycle_uses_both_paths(self) -> None:
        record = self._record(1000, 0)
        record, ok = quota_ops.charge(record, 600)
        self.assertTrue(ok)
        record, ok = quota_ops.charge(record, 600)
        self.assertFalse(ok)
        record = quota_ops.enforce(record, 600)
        record = quota_ops.credit(record, 300)
        record, ok = quota_ops.charge(record, 300)
        self.assertTrue(ok)
        self.assertEqual(int.from_bytes(record[12:20], "big"), 600)

    def test_fits_and_ratio_after_credit(self) -> None:
        record = self._record(400, 300)
        self.assertTrue(quota_ops.fits(record, 100))
        record = quota_ops.credit(record, 100)
        self.assertAlmostEqual(quota_ops.usage_ratio(record), 0.5)


class EfsEnforcement(unittest.TestCase):
    def _header(self, data_length: int) -> bytes:
        buf = bytearray(16)
        buf[0:4] = b"EFS1"
        buf[4:6] = (1).to_bytes(2, "big")
        buf[6:8] = (256).to_bytes(2, "big")
        buf[8:12] = (0).to_bytes(4, "big")
        buf[12:16] = data_length.to_bytes(4, "big")
        return bytes(buf)

    def test_enforce_accepts_a_record_exactly_at_the_span_end(self) -> None:
        record = self._header(8) + b"\xAA" * 8
        self.assertEqual(efs_ops.enforce(record), b"\xAA" * 8)

    def test_enforce_rejects_a_record_with_trailing_bytes_after_the_span(self) -> None:
        record = self._header(8) + b"\xAA" * 8 + b"extra"
        with self.assertRaises(efs_ops.EfsError):
            efs_ops.enforce(record)

    def test_enforce_rejects_a_record_shorter_than_the_span(self) -> None:
        record = self._header(8) + b"\xAA" * 4
        with self.assertRaises(efs_ops.EfsError):
            efs_ops.enforce(record)


class ChunkStore(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(chunk_store, "tools/chunk_store.py must exist")

    def test_two_identical_chunks_deduplicate_to_one_entry(self) -> None:
        store = chunk_store.ChunkStore()
        first = store.put(b"same-chunk")
        second = store.put(b"same-chunk")
        self.assertEqual(first, second)
        self.assertEqual(len(store), 1)

    def test_a_near_miss_chunk_is_stored_separately(self) -> None:
        store = chunk_store.ChunkStore()
        a = store.put(b"chunk-one")
        b = store.put(b"chunk-two")
        self.assertNotEqual(a, b)
        self.assertEqual(len(store), 2)

    def test_lookup_returns_the_record_that_matches_the_chunk(self) -> None:
        store = chunk_store.ChunkStore()
        record = store.put(b"payload")
        found = store.lookup(b"payload")
        self.assertEqual(found, record)
        self.assertIsNone(store.lookup(b"missing"))

    def test_records_use_the_dedup_chunk_record_layout(self) -> None:
        store = chunk_store.ChunkStore()
        record = store.put(b"payload")
        self.assertEqual(len(record), 24)
        self.assertEqual(int.from_bytes(record[12:16], "big"), 0)


if __name__ == "__main__":
    unittest.main()
