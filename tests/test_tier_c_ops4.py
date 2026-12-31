"""TDD: Tier C operations — reparse point targets, quota enforcement and
USN journal persistence.

Written before tools/reparse_ops.py, tools/quota_ops.py and the journal
serialization exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import reparse_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    reparse_ops = None

try:
    import quota_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    quota_ops = None

import usn_journal  # noqa: E402


def reparse_header(tag: int, length: int) -> bytes:
    buf = bytearray(8)
    buf[0:4] = tag.to_bytes(4, "big")
    buf[4:6] = length.to_bytes(2, "big")
    buf[6:8] = (0).to_bytes(2, "big")
    return bytes(buf)


def quota_record(limit: int, used: int, flags: int = 1) -> bytes:
    buf = bytearray(28)
    buf[0:4] = (256).to_bytes(4, "big")
    buf[4:12] = limit.to_bytes(8, "big")
    buf[12:20] = used.to_bytes(8, "big")
    buf[20:24] = flags.to_bytes(4, "big")
    return bytes(buf)


def usn_record(usn: int, file_ref: int = 5) -> bytes:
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


class ReparsePointTargets(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(reparse_ops, "tools/reparse_ops.py must exist")

    def test_span_starts_after_the_reparse_header(self) -> None:
        header = reparse_header(0xA000000C, 12)
        self.assertEqual(reparse_ops.span(header), (8, 20))

    def test_data_returns_the_declared_slice(self) -> None:
        record = reparse_header(0xA000000C, 4) + b"PATH" + b"tail"
        self.assertEqual(reparse_ops.data(record), b"PATH")

    def test_zero_length_is_rejected(self) -> None:
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.span(reparse_header(0xA000000C, 0))

    def test_unknown_tag_is_rejected(self) -> None:
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.span(reparse_header(0x12345678, 12))

    def test_is_symlink_recognises_the_symbolic_link_tag(self) -> None:
        self.assertTrue(reparse_ops.is_symlink(reparse_header(0xA000000C, 12)))
        self.assertFalse(reparse_ops.is_symlink(reparse_header(0xA0000003, 12)))

    def test_data_rejects_a_record_shorter_than_the_span(self) -> None:
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.data(reparse_header(0xA000000C, 12) + b"short")


class QuotaEnforcement(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(quota_ops, "tools/quota_ops.py must exist")

    def test_charge_within_the_limit_updates_used_size(self) -> None:
        record, allowed = quota_ops.charge(quota_record(1000, 100), 200)
        self.assertTrue(allowed)
        self.assertEqual(quota_ops.used(record), 300)

    def test_charge_beyond_the_limit_sets_the_exceeded_flag(self) -> None:
        record, allowed = quota_ops.charge(quota_record(1000, 900), 200)
        self.assertFalse(allowed)
        self.assertEqual(quota_ops.used(record), 900)
        self.assertEqual(quota_ops.flags(record), 2)

    def test_release_decreases_used_size(self) -> None:
        record = quota_ops.release(quota_record(1000, 300), 200)
        self.assertEqual(quota_ops.used(record), 100)

    def test_release_beyond_used_size_is_rejected(self) -> None:
        with self.assertRaises(quota_ops.QuotaError):
            quota_ops.release(quota_record(1000, 100), 200)

    def test_limit_quota_reads_the_fixture_fields(self) -> None:
        record = quota_record(1048576, 4096)
        self.assertEqual(quota_ops.limit(record), 1048576)
        self.assertEqual(quota_ops.used(record), 4096)
        self.assertEqual(quota_ops.flags(record), 1)


class UsnJournalPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(usn_journal, "tools/usn_journal.py must exist")

    def test_journal_round_trips_through_its_serialized_bytes(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(100))
        journal.append(usn_record(200))
        blob = journal.dumps()
        self.assertEqual(len(blob), 120)
        restored = usn_journal.Journal.loads(blob)
        self.assertEqual([usn_journal.usn_of(r) for r in restored.records()], [100, 200])

    def test_loads_rejects_a_truncated_journal(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(100))
        blob = journal.dumps()
        with self.assertRaises(usn_journal.JournalError):
            usn_journal.Journal.loads(blob[:-5])

    def test_loads_rejects_non_increasing_sequence_numbers(self) -> None:
        blob = usn_record(200) + usn_record(100)
        with self.assertRaises(usn_journal.JournalError):
            usn_journal.Journal.loads(blob)


if __name__ == "__main__":
    unittest.main()
