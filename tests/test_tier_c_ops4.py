"""TDD: Tier C operations — quota enforcement, reparse point targets, USN
journal persistence and atomic redo application.

Written before tools/quota_ops.py, tools/reparse_ops.py exist and before
usn_journal/log_redo gain persistence/atomicity: these tests fail first and
pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import quota_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    quota_ops = None

try:
    import reparse_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    reparse_ops = None

import usn_journal  # noqa: E402
import log_redo  # noqa: E402


def quota_record(limit: int, used: int, flags: int = 1) -> bytes:
    buf = bytearray(28)
    buf[0:4] = (256).to_bytes(4, "big")
    buf[4:12] = limit.to_bytes(8, "big")
    buf[12:20] = used.to_bytes(8, "big")
    buf[20:24] = flags.to_bytes(4, "big")
    return bytes(buf)


def reparse_record(tag: int, data: bytes) -> bytes:
    buf = bytearray(8)
    buf[0:4] = tag.to_bytes(4, "big")
    buf[4:6] = len(data).to_bytes(2, "big")
    buf[6:8] = (0).to_bytes(2, "big")
    return bytes(buf) + data


def usn_record(file_ref: int, usn: int, reason: int = 256) -> bytes:
    buf = bytearray(60)
    buf[0:4] = (60).to_bytes(4, "big")
    buf[4:6] = (2).to_bytes(2, "big")
    buf[8:16] = file_ref.to_bytes(8, "big")
    buf[16:24] = (4).to_bytes(8, "big")
    buf[24:32] = usn.to_bytes(8, "big")
    buf[32:40] = (500).to_bytes(8, "big")
    buf[40:44] = reason.to_bytes(4, "big")
    buf[48:52] = (256).to_bytes(4, "big")
    buf[52:56] = (32).to_bytes(4, "big")
    buf[56:58] = (10).to_bytes(2, "big")
    buf[58:60] = (60).to_bytes(2, "big")
    return bytes(buf)


def payload_record(op_kind: int, length: int, offset: int, range_len: int,
                   tx: int, payload: bytes = b"", crc: int | None = None) -> bytes:
    buf = bytearray(32)
    buf[0:2] = op_kind.to_bytes(2, "big")
    buf[2:4] = length.to_bytes(2, "big")
    buf[4:12] = offset.to_bytes(8, "big")
    buf[12:20] = range_len.to_bytes(8, "big")
    buf[20:24] = tx.to_bytes(4, "big")
    if crc is None:
        body = bytes(buf[28:32]) + bytes(buf[:24]) + payload
        crc = sum(body) & 0xFFFFFFFF
    buf[24:28] = crc.to_bytes(4, "big")
    return bytes(buf)


class QuotaEnforcement(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(quota_ops, "tools/quota_ops.py must exist")

    def test_charge_within_limit_updates_quota_used(self) -> None:
        record, allowed = quota_ops.charge(quota_record(1000, 100), 200)
        self.assertTrue(allowed)
        self.assertEqual(int.from_bytes(record[12:20], "big"), 300)

    def test_charge_over_limit_is_denied_and_leaves_the_record_unchanged(self) -> None:
        original = quota_record(1000, 950)
        record, allowed = quota_ops.charge(original, 200)
        self.assertFalse(allowed)
        self.assertEqual(record, original)

    def test_credit_releases_usage_never_below_zero(self) -> None:
        record = quota_ops.credit(quota_record(1000, 100), 250)
        self.assertEqual(int.from_bytes(record[12:20], "big"), 0)

    def test_exceeded_flag_is_set_when_a_charge_crosses_the_limit(self) -> None:
        record = quota_ops.charge(quota_record(100, 50), 25)[0]
        self.assertEqual(int.from_bytes(record[20:24], "big"), 1)
        denied = quota_ops.enforce(quota_record(100, 95, flags=0), 10)
        self.assertEqual(int.from_bytes(denied[20:24], "big"), 2)

    def test_usage_ratio_and_limit_checks(self) -> None:
        self.assertAlmostEqual(quota_ops.usage_ratio(quota_record(1000, 250)), 0.25)
        self.assertTrue(quota_ops.fits(quota_record(1000, 900), 100))
        self.assertFalse(quota_ops.fits(quota_record(1000, 900), 101))


class ReparsePointTargets(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(reparse_ops, "tools/reparse_ops.py must exist")

    def test_target_returns_the_declared_reparse_data(self) -> None:
        record = reparse_record(2684354572, b"\x01\x02\x03\x04")
        self.assertEqual(reparse_ops.target(record), b"\x01\x02\x03\x04")

    def test_target_rejects_a_short_record(self) -> None:
        record = bytearray(reparse_record(2684354572, b"\x01\x02\x03\x04"))
        record[4:6] = (40).to_bytes(2, "big")
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.target(bytes(record))

    def test_is_symlink_matches_the_symbolic_link_tag(self) -> None:
        symlink = reparse_record(2684354572, b"target")
        mount = reparse_record(2684354563, b"target")
        self.assertTrue(reparse_ops.is_symlink(symlink))
        self.assertFalse(reparse_ops.is_symlink(mount))

    def test_reserved_bytes_must_be_zero(self) -> None:
        record = bytearray(reparse_record(2684354572, b"target"))
        record[6:8] = (1).to_bytes(2, "big")
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.target(bytes(record))


class UsnJournalPersistence(unittest.TestCase):
    def test_journal_round_trips_through_bytes(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        journal.append(usn_record(6, 200))
        restored = usn_journal.Journal.from_bytes(journal.to_bytes())
        self.assertEqual(len(restored), 2)
        self.assertEqual([usn_journal.usn_of(r) for r in restored.records()], [100, 200])

    def test_journal_loader_rejects_a_truncated_buffer(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        raw = journal.to_bytes()
        with self.assertRaises(usn_journal.JournalError):
            usn_journal.Journal.from_bytes(raw[:-5])

    def test_restored_journal_still_enforces_increasing_usn(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        restored = usn_journal.Journal.from_bytes(journal.to_bytes())
        with self.assertRaises(usn_journal.JournalError):
            restored.append(usn_record(5, 50))


class AtomicRedoApplication(unittest.TestCase):
    def test_apply_atomic_returns_the_result_of_every_record(self) -> None:
        target = b"\x00" * 16
        records = [
            (payload_record(0, 2, 0, 2, 1, b"HI"), b"HI"),
            (payload_record(0, 2, 2, 2, 1, b"GO"), b"GO"),
        ]
        out = log_redo.apply_atomic(target, records)
        self.assertEqual(out[:4], b"HIGO")

    def test_apply_atomic_leaves_the_target_unchanged_on_failure(self) -> None:
        target = b"\x00" * 16
        good = (payload_record(0, 2, 0, 2, 1, b"HI"), b"HI")
        bad = (payload_record(0, 2, 2, 2, 1, b"GO", crc=0), b"GO")
        with self.assertRaises(log_redo.RedoError):
            log_redo.apply_atomic(target, [good, bad])
        self.assertEqual(target, b"\x00" * 16)


if __name__ == "__main__":
    unittest.main()
