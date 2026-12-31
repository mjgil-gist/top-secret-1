"""TDD: close the declared c-usn-journal gaps.

Gap 1: journal persisted across a process restart from disk.
Gap 2: compaction driven by the retention policy only (no closed-loop replay).

Written before the on-disk journal helpers exist: these tests fail first and
pass only once implemented.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import usn_journal  # noqa: E402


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


class JournalOnDisk(unittest.TestCase):
    def test_journal_survives_a_disk_restart(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        journal.append(usn_record(6, 200))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.bin"
            usn_journal.save_journal(path, journal)
            restarted = usn_journal.load_journal(path)
        self.assertEqual(len(restarted), 2)
        self.assertEqual([usn_journal.usn_of(r) for r in restarted.records()], [100, 200])

    def test_a_disk_restart_rejects_a_usn_below_the_persisted_tail(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 200))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.bin"
            usn_journal.save_journal(path, journal)
            restarted = usn_journal.load_journal(path)
            with self.assertRaises(usn_journal.JournalError):
                restarted.append(usn_record(5, 150))

    def test_a_restarted_journal_can_be_saved_again(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.bin"
            usn_journal.save_journal(path, journal)
            restarted = usn_journal.load_journal(path)
            restarted.append(usn_record(6, 200))
            usn_journal.save_journal(path, restarted)
            again = usn_journal.load_journal(path)
        self.assertEqual(len(again), 2)

    def test_loading_a_missing_journal_returns_an_empty_journal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "absent.bin"
            self.assertEqual(len(usn_journal.load_journal(path)), 0)


class RetentionPolicyCompaction(unittest.TestCase):
    def test_compaction_keeps_only_records_at_or_above_the_retention_usn(self) -> None:
        journal = usn_journal.Journal()
        for usn in (100, 200, 300, 400):
            journal.append(usn_record(5, usn))
        dropped = journal.compact(250)
        self.assertEqual(dropped, 2)
        self.assertEqual([usn_journal.usn_of(r) for r in journal.records()], [300, 400])

    def test_compaction_by_policy_is_idempotent_and_continues_ordering(self) -> None:
        journal = usn_journal.Journal()
        for usn in (100, 200, 300):
            journal.append(usn_record(5, usn))
        journal.compact(200)
        self.assertEqual(journal.compact(200), 0)
        journal.append(usn_record(5, 400))
        self.assertEqual([usn_journal.usn_of(r) for r in journal.records()], [200, 300, 400])

    def test_policy_retention_is_the_tail_minus_a_window(self) -> None:
        journal = usn_journal.Journal()
        for usn in (100, 200, 300, 400):
            journal.append(usn_record(5, usn))
        self.assertEqual(usn_journal.retention_for(journal, 150), 250)
        self.assertEqual(usn_journal.retention_for(usn_journal.Journal(), 150), 0)


if __name__ == "__main__":
    unittest.main()
