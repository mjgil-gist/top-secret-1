"""TDD: Tier C operational depth — log replay application and USN journal ops.

Written before tools/replay_apply.py and tools/usn_journal.py exist: these
tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import replay_apply  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    replay_apply = None

try:
    import usn_journal  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    usn_journal = None

import idl  # noqa: E402


def log_frame(lsn: int, kind: int = 0, flags: int = 0, payload_len: int = 8) -> bytes:
    buf = bytearray(24)
    buf[0:8] = lsn.to_bytes(8, "big")
    buf[8:12] = kind.to_bytes(4, "big")
    buf[12:16] = payload_len.to_bytes(4, "big")
    buf[18:20] = flags.to_bytes(2, "big")
    body = bytes(buf[18:]) + bytes(buf[:16])
    buf[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
    return bytes(buf)


def tx_record(tx_id: int, tx_state: int, log_frame_lsn: int) -> bytes:
    buf = bytearray(24)
    buf[0:2] = (1).to_bytes(2, "big")
    buf[2:4] = tx_state.to_bytes(2, "big")
    buf[4:12] = tx_id.to_bytes(8, "big")
    buf[12:16] = (0).to_bytes(4, "big")
    buf[16:24] = log_frame_lsn.to_bytes(8, "big")
    return bytes(buf)


def usn_record(file_ref: int, parent_ref: int, usn: int, reason: int = 256,
               name_offset: int = 60, name_len: int = 10) -> bytes:
    buf = bytearray(60)
    buf[0:4] = (60).to_bytes(4, "big")
    buf[4:6] = (2).to_bytes(2, "big")
    buf[6:8] = (0).to_bytes(2, "big")
    buf[8:16] = file_ref.to_bytes(8, "big")
    buf[16:24] = parent_ref.to_bytes(8, "big")
    buf[24:32] = usn.to_bytes(8, "big")
    buf[32:40] = (500).to_bytes(8, "big")
    buf[40:44] = reason.to_bytes(4, "big")
    buf[44:48] = (0).to_bytes(4, "big")
    buf[48:52] = (256).to_bytes(4, "big")
    buf[52:56] = (32).to_bytes(4, "big")
    buf[56:58] = name_len.to_bytes(2, "big")
    buf[58:60] = name_offset.to_bytes(2, "big")
    return bytes(buf)


class ReplayApplication(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(replay_apply, "tools/replay_apply.py must exist")

    def test_committed_transactions_are_applied_in_lsn_order(self) -> None:
        frames = [log_frame(10, flags=0), log_frame(20, flags=1), log_frame(30, flags=1)]
        txs = [tx_record(1, 1, 10), tx_record(2, 1, 30)]
        applied, skipped = replay_apply.apply(frames, txs)
        self.assertEqual([tx_id(t) for t in applied], [1, 2])
        self.assertEqual(skipped, 0)

    def test_rolled_back_transactions_are_skipped(self) -> None:
        frames = [log_frame(10, flags=1), log_frame(20, flags=2)]
        txs = [tx_record(1, 1, 10), tx_record(2, 2, 20)]
        applied, skipped = replay_apply.apply(frames, txs)
        self.assertEqual([tx_id(t) for t in applied], [1])
        self.assertEqual(skipped, 1)

    def test_active_transactions_are_not_applied(self) -> None:
        frames = [log_frame(10, flags=0)]
        txs = [tx_record(1, 0, 10)]
        applied, skipped = replay_apply.apply(frames, txs)
        self.assertEqual(applied, [])
        self.assertEqual(skipped, 1)

    def test_a_torn_frame_prevents_later_transactions_from_applying(self) -> None:
        torn = bytearray(log_frame(20, flags=1))
        torn[16] ^= 0xFF
        frames = [log_frame(10, flags=1), bytes(torn)]
        txs = [tx_record(1, 1, 10), tx_record(2, 0, 20)]
        applied, skipped = replay_apply.apply(frames, txs)
        self.assertEqual([tx_id(t) for t in applied], [1])
        self.assertEqual(skipped, 1)

    def test_duplicate_transaction_ids_are_rejected(self) -> None:
        frames = [log_frame(10, flags=1)]
        txs = [tx_record(1, 1, 10), tx_record(1, 1, 10)]
        with self.assertRaises(replay_apply.ApplyError):
            replay_apply.apply(frames, txs)


def tx_id(tx: bytes) -> int:
    return int.from_bytes(tx[4:12], "big")


class UsnJournalOps(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(usn_journal, "tools/usn_journal.py must exist")

    def test_append_requires_a_strictly_increasing_usn(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 4, 100))
        journal.append(usn_record(5, 4, 200))
        with self.assertRaises(usn_journal.JournalError):
            journal.append(usn_record(5, 4, 150))
        self.assertEqual(len(journal), 2)

    def test_by_file_reference_returns_only_matching_records(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 4, 100))
        journal.append(usn_record(6, 4, 200))
        journal.append(usn_record(5, 4, 300))
        matches = journal.by_file_reference(5)
        self.assertEqual([usn_journal.usn_of(r) for r in matches], [100, 300])

    def test_reason_filter_selects_file_create_records(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 4, 100, reason=256))
        journal.append(usn_record(6, 4, 200, reason=512))
        self.assertEqual(len(journal.by_reason(256)), 1)

    def test_truncate_drops_records_below_the_retention_usn(self) -> None:
        journal = usn_journal.Journal()
        for usn in (100, 200, 300):
            journal.append(usn_record(5, 4, usn))
        dropped = journal.truncate_below(200)
        self.assertEqual(dropped, 1)
        self.assertEqual([usn_journal.usn_of(r) for r in journal.records()], [200, 300])

    def test_a_record_with_a_bad_length_is_rejected(self) -> None:
        journal = usn_journal.Journal()
        bad = bytearray(usn_record(5, 4, 100))
        bad[0:4] = (40).to_bytes(4, "big")
        with self.assertRaises(usn_journal.JournalError):
            journal.append(bytes(bad))


class StructConstants(unittest.TestCase):
    def test_usn_record_offsets_match_the_schema(self) -> None:
        self.assertIsNotNone(usn_journal)
        structs, _ = idl.load_schema(ROOT)
        struct = next(s for s in structs if s.name == "USN_RECORD")
        self.assertEqual(struct.size, usn_journal.RECORD_SIZE)
        self.assertEqual(struct.field_named("usn").offset, usn_journal.USN_OFFSET)
        self.assertEqual(struct.field_named("file_reference").offset,
                         usn_journal.FILE_REFERENCE_OFFSET)
        self.assertEqual(struct.field_named("reason").offset, usn_journal.REASON_OFFSET)


if __name__ == "__main__":
    unittest.main()
