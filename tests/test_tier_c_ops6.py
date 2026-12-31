"""TDD: Tier C depth round 2 — log replay carrying redo payloads with rollback,
USN journal compaction, integrity failure propagation, and the strict
dashboard checking the TDD evidence index.

Written before the implementation lands (tools/log_apply.py, the journal
compaction, the integrity walk and the strict-document check): these tests
fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import log_apply  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    log_apply = None

import usn_journal  # noqa: E402
import integrity_ops  # noqa: E402
import dashboard  # noqa: E402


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
    buf[16:24] = log_frame_lsn.to_bytes(8, "big")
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


def usn_record(file_ref: int, usn: int, reason: int = 256) -> bytes:
    buf = bytearray(60)
    buf[0:4] = (60).to_bytes(4, "big")
    buf[4:6] = (2).to_bytes(2, "big")
    buf[8:16] = file_ref.to_bytes(8, "big")
    buf[24:32] = usn.to_bytes(8, "big")
    buf[40:44] = reason.to_bytes(4, "big")
    buf[56:58] = (10).to_bytes(2, "big")
    buf[58:60] = (60).to_bytes(2, "big")
    return bytes(buf)


class LogApplyWithPayloads(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(log_apply, "tools/log_apply.py must exist")

    def test_committed_payload_is_applied_to_the_target(self) -> None:
        frames = [log_frame(10, flags=1)]
        txs = [tx_record(7, 1, 10)]
        payloads = {7: [(payload_record(0, 2, 0, 2, 7, b"HI"), b"HI")]}
        out, skipped = log_apply.apply_log(frames, txs, payloads, b"\x00" * 8)
        self.assertEqual(out[:2], b"HI")
        self.assertEqual(skipped, 0)

    def test_rolled_back_payload_is_not_applied(self) -> None:
        frames = [log_frame(10, flags=2)]
        txs = [tx_record(7, 2, 10)]
        payloads = {7: [(payload_record(0, 2, 0, 2, 7, b"HI"), b"HI")]}
        out, skipped = log_apply.apply_log(frames, txs, payloads, b"\x00" * 8)
        self.assertEqual(out, b"\x00" * 8)
        self.assertEqual(skipped, 1)

    def test_a_failing_payload_rolls_the_target_back(self) -> None:
        frames = [log_frame(10, flags=1)]
        txs = [tx_record(7, 1, 10)]
        bad = payload_record(0, 2, 2, 2, 7, b"GO", crc=0)
        payloads = {7: [(payload_record(0, 2, 0, 2, 7, b"HI"), b"HI"), (bad, b"GO")]}
        with self.assertRaises(log_apply.ApplyError):
            log_apply.apply_log(frames, txs, payloads, b"\x00" * 8)

    def test_two_committed_transactions_apply_in_lsn_order(self) -> None:
        frames = [log_frame(10, flags=1), log_frame(20, flags=1)]
        txs = [tx_record(2, 1, 20), tx_record(1, 1, 10)]
        payloads = {
            1: [(payload_record(0, 2, 0, 2, 1, b"AA"), b"AA")],
            2: [(payload_record(0, 2, 2, 2, 2, b"BB"), b"BB")],
        }
        out, skipped = log_apply.apply_log(frames, txs, payloads, b"\x00" * 8)
        self.assertEqual(out[:4], b"AABB")
        self.assertEqual(skipped, 0)


class JournalCompaction(unittest.TestCase):
    def test_compact_drops_records_below_the_retention_and_keeps_the_rest(self) -> None:
        journal = usn_journal.Journal()
        for usn in (100, 200, 300):
            journal.append(usn_record(5, usn))
        dropped = journal.compact(200)
        self.assertEqual(dropped, 1)
        self.assertEqual([usn_journal.usn_of(r) for r in journal.records()], [200, 300])

    def test_compact_keeps_the_journal_able_to_accept_later_records(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        journal.append(usn_record(5, 200))
        journal.compact(200)
        journal.append(usn_record(5, 300))
        self.assertEqual([usn_journal.usn_of(r) for r in journal.records()], [200, 300])

    def test_compact_with_a_retention_above_all_records_empties_the_journal(self) -> None:
        journal = usn_journal.Journal()
        journal.append(usn_record(5, 100))
        self.assertEqual(journal.compact(500), 1)
        self.assertEqual(len(journal), 0)


class IntegrityPropagation(unittest.TestCase):
    def _header(self) -> bytes:
        buf = bytearray(16)
        buf[0:2] = (2).to_bytes(2, "big")   # SHA-256
        buf[2:4] = (32).to_bytes(2, "big")
        buf[4:8] = (4).to_bytes(4, "big")
        buf[8:16] = (8).to_bytes(8, "big")
        return bytes(buf)

    def test_walk_accepts_a_clean_record_and_returns_the_payload(self) -> None:
        header = self._header()
        payload = b"abcdefgh"
        sums = integrity_ops.seal(header, payload)
        ok, body, findings = integrity_ops.walk_record(header + sums, payload)
        self.assertTrue(ok)
        self.assertEqual(body, payload)
        self.assertEqual(findings, [])

    def test_walk_rejects_a_tampered_payload(self) -> None:
        header = self._header()
        payload = b"abcdefgh"
        sums = integrity_ops.seal(header, payload)
        ok, _body, findings = integrity_ops.walk_record(header + sums, b"abcdefgZ")
        self.assertFalse(ok)
        self.assertTrue(findings)

    def test_walk_rejects_a_record_shorter_than_the_declared_checksums(self) -> None:
        header = self._header()
        payload = b"abcdefgh"
        sums = integrity_ops.seal(header, payload)
        ok, _body, findings = integrity_ops.walk_record(header, payload)
        self.assertFalse(ok)
        self.assertTrue(findings)


class StrictDocumentCheck(unittest.TestCase):
    def test_strict_reports_a_stale_tdd_document(self) -> None:
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "repo"
            for name in ("schema", "invariants", "corpus", "tools", "reports",
                         "transitions", "claims", "docs"):
                shutil.copytree(ROOT / name, copy / name)
            (copy / "docs" / "tdd.md").write_text("stale\n")
            metrics = dashboard.compute(copy)
            findings = dashboard.strict_findings(copy, metrics)
            self.assertTrue(any("tdd" in f.lower() for f in findings), findings[:5])

    def test_strict_surfaces_only_the_declared_gap_finding_on_the_repository(self) -> None:
        metrics = dashboard.compute(ROOT)
        findings = dashboard.strict_findings(ROOT, metrics)
        self.assertEqual(len(findings), 1, findings)
        self.assertIn("declared roadmap gap", findings[0])
        metrics["roadmap"]["gaps_total"] = 0
        self.assertEqual(dashboard.strict_findings(ROOT, metrics), [])


if __name__ == "__main__":
    unittest.main()
