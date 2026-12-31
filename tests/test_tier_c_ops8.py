"""TDD: end-to-end log transaction replay, journal restart and descriptor gate.

Written before tools/txn_apply.py exists and before the journal restart and
security-descriptor wiring: these tests fail first and pass only once
implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import txn_apply  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    txn_apply = None

import secure_ops  # noqa: E402
import usn_journal  # noqa: E402


def log_frame(lsn: int, kind: int = 0, flags: int = 0) -> bytes:
    buf = bytearray(24)
    buf[0:8] = lsn.to_bytes(8, "big")
    buf[8:12] = kind.to_bytes(4, "big")
    buf[12:16] = (8).to_bytes(4, "big")
    buf[18:20] = flags.to_bytes(2, "big")
    body = bytes(buf[18:]) + bytes(buf[:16])
    buf[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
    return bytes(buf)


def tx_record(tx_id: int, state: int, lsn: int) -> bytes:
    buf = bytearray(24)
    buf[0:2] = (1).to_bytes(2, "big")
    buf[2:4] = state.to_bytes(2, "big")
    buf[4:12] = tx_id.to_bytes(8, "big")
    buf[12:16] = (0).to_bytes(4, "big")
    buf[16:24] = lsn.to_bytes(8, "big")
    return bytes(buf)


def redo_record(op_kind: int, length: int, offset: int, range_len: int,
                tx: int, payload: bytes = b"") -> bytes:
    buf = bytearray(32)
    buf[0:2] = op_kind.to_bytes(2, "big")
    buf[2:4] = length.to_bytes(2, "big")
    buf[4:12] = offset.to_bytes(8, "big")
    buf[12:20] = range_len.to_bytes(8, "big")
    buf[20:24] = tx.to_bytes(4, "big")
    body = bytes(buf[28:32]) + bytes(buf[:24]) + payload
    buf[24:28] = (sum(body) & 0xFFFFFFFF).to_bytes(4, "big")
    return bytes(buf)


def usn_record(file_ref: int, usn: int) -> bytes:
    buf = bytearray(60)
    buf[0:4] = (60).to_bytes(4, "big")
    buf[4:6] = (2).to_bytes(2, "big")
    buf[8:16] = file_ref.to_bytes(8, "big")
    buf[16:24] = (4).to_bytes(8, "big")
    buf[24:32] = usn.to_bytes(8, "big")
    buf[32:40] = (500).to_bytes(8, "big")
    buf[40:44] = (256).to_bytes(4, "big")
    buf[48:52] = (256).to_bytes(4, "big")
    buf[52:56] = (32).to_bytes(4, "big")
    buf[56:58] = (10).to_bytes(2, "big")
    buf[58:60] = (60).to_bytes(2, "big")
    return bytes(buf)


class EndToEndTransaction(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(txn_apply, "tools/txn_apply.py must exist")

    def test_committed_transaction_rewrites_the_target(self) -> None:
        target = b"\x00" * 16
        frames = [log_frame(10), log_frame(20, flags=1)]
        tx = tx_record(7, 1, 10)
        records = [(redo_record(0, 4, 4, 4, 7, b"ABCD"), b"ABCD")]
        result = txn_apply.apply_logged(target, frames, [tx], records)
        self.assertEqual(result.target[4:8], b"ABCD")

    def test_rolled_back_transaction_keeps_the_original_target(self) -> None:
        target = b"\x00" * 16
        frames = [log_frame(10), log_frame(20, flags=2)]
        tx = tx_record(7, 2, 10)
        records = [(redo_record(0, 4, 4, 4, 7, b"ABCD"), b"ABCD")]
        result = txn_apply.apply_logged(target, frames, [tx], records)
        self.assertEqual(result.target, target)
        self.assertEqual(result.skipped_records, 1)

    def test_a_torn_final_frame_rolls_back_the_partial_apply(self) -> None:
        target = b"\x00" * 16
        torn = bytearray(log_frame(20, flags=1))
        torn[16] ^= 0xFF
        frames = [log_frame(10), bytes(torn)]
        tx = tx_record(7, 0, 10)
        records = [(redo_record(0, 4, 4, 4, 7, b"ABCD"), b"ABCD")]
        result = txn_apply.apply_logged(target, frames, [tx], records)
        self.assertEqual(result.target, target)

    def test_result_carries_the_applied_record_count(self) -> None:
        target = b"\x00" * 16
        frames = [log_frame(10), log_frame(20, flags=1)]
        tx = tx_record(7, 1, 10)
        records = [
            (redo_record(0, 2, 0, 2, 7, b"HI"), b"HI"),
            (redo_record(0, 2, 2, 2, 7, b"GO"), b"GO"),
        ]
        result = txn_apply.apply_logged(target, frames, [tx], records)
        self.assertEqual(result.applied_records, 2)
        self.assertEqual(result.target[:4], b"HIGO")


class JournalRestart(unittest.TestCase):
    def test_a_restarted_journal_continues_after_the_persisted_records(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        journal.append(usn_record(6, 200))
        restarted = usn_journal.Journal.from_bytes(journal.to_bytes())
        restarted.append(usn_record(5, 300))
        self.assertEqual(len(restarted), 3)
        self.assertEqual(
            [usn_journal.usn_of(r) for r in restarted.by_file_reference(5)], [100, 300]
        )

    def test_restart_rejects_a_record_below_the_last_persisted_usn(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 200))
        restarted = usn_journal.Journal.from_bytes(journal.to_bytes())
        with self.assertRaises(usn_journal.JournalError):
            restarted.append(usn_record(5, 150))

    def test_restart_keeps_the_journal_serializable_again(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        restarted = usn_journal.Journal.from_bytes(journal.to_bytes())
        restarted.append(usn_record(6, 200))
        again = usn_journal.Journal.from_bytes(restarted.to_bytes())
        self.assertEqual(len(again), 2)


class DescriptorGate(unittest.TestCase):
    def test_validate_reports_nothing_for_a_valid_descriptor(self) -> None:
        buf = bytearray(16)
        buf[0] = 1
        buf[1] = 1
        buf[2:4] = (20).to_bytes(2, "big")
        buf[4:6] = (24).to_bytes(2, "big")
        buf[6:8] = (0).to_bytes(2, "big")
        buf[8:10] = (28).to_bytes(2, "big")
        buf[12:16] = (1).to_bytes(4, "big")
        self.assertEqual(secure_ops.validate(bytes(buf), 32), [])

    def test_validate_flags_an_offset_pointing_past_the_record(self) -> None:
        buf = bytearray(16)
        buf[0] = 1
        buf[1] = 1
        buf[2:4] = (200).to_bytes(2, "big")
        buf[12:16] = (1).to_bytes(4, "big")
        findings = secure_ops.validate(bytes(buf), 16)
        self.assertTrue(findings)


if __name__ == "__main__":
    unittest.main()
