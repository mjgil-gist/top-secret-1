"""TDD: Tier C operational semantics — log transactions, integrity streams,
dedup chunk hashing, EFS boundary span and the version/build matrix.

Written before tools/txn_replay.py, tools/integrity_ops.py, tools/dedup_ops.py,
tools/efs_ops.py, tools/version_matrix.py and schema/version_matrix.json
exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import txn_replay  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    txn_replay = None

try:
    import integrity_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    integrity_ops = None

try:
    import dedup_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    dedup_ops = None

try:
    import efs_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    efs_ops = None

try:
    import version_matrix  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    version_matrix = None


def log_frame(lsn: int, kind: int, flags: int = 0, payload_len: int = 8) -> bytes:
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


class TransactionReplay(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(txn_replay, "tools/txn_replay.py must exist")

    def test_committed_transaction_outcome(self) -> None:
        frames = [log_frame(10, 0), log_frame(20, 0, flags=1)]
        tx = tx_record(7, 1, 10)
        self.assertEqual(txn_replay.outcome(frames, tx), "committed")

    def test_rolled_back_transaction_outcome(self) -> None:
        frames = [log_frame(10, 0), log_frame(20, 0, flags=2)]
        tx = tx_record(7, 2, 10)
        self.assertEqual(txn_replay.outcome(frames, tx), "rolled_back")

    def test_active_transaction_has_no_closing_frame(self) -> None:
        frames = [log_frame(10, 0), log_frame(20, 0)]
        tx = tx_record(7, 0, 10)
        self.assertEqual(txn_replay.outcome(frames, tx), "active")

    def test_outcome_ignores_frames_before_the_transaction_lsn(self) -> None:
        frames = [log_frame(5, 0, flags=1), log_frame(10, 0), log_frame(20, 0, flags=2)]
        tx = tx_record(7, 2, 10)
        self.assertEqual(txn_replay.outcome(frames, tx), "rolled_back")

    def test_a_torn_frame_stops_the_replay_before_the_closing_frame(self) -> None:
        torn = bytearray(log_frame(20, 0, flags=1))
        torn[16] ^= 0xFF
        frames = [log_frame(10, 0), bytes(torn)]
        tx = tx_record(7, 0, 10)
        self.assertEqual(txn_replay.outcome(frames, tx), "active")


class IntegrityStreams(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(integrity_ops, "tools/integrity_ops.py must exist")

    def _header(self, ctype: int, csize: int, chunk: int, size: int) -> bytes:
        buf = bytearray(16)
        buf[0:2] = ctype.to_bytes(2, "big")
        buf[2:4] = csize.to_bytes(2, "big")
        buf[4:8] = chunk.to_bytes(4, "big")
        buf[8:16] = size.to_bytes(8, "big")
        return bytes(buf)

    def test_crc32c_of_known_vector(self) -> None:
        self.assertEqual(integrity_ops.crc32c(b"123456789"), 0xE3069283)

    def test_verify_chunks_accepts_matching_sha256_chunks(self) -> None:
        header = self._header(2, 32, 4, 8)
        chunks = integrity_ops.seal(header, b"abcdefgh")
        self.assertEqual(integrity_ops.verify(header, b"abcdefgh", chunks), [])

    def test_verify_chunks_reports_a_mutated_payload(self) -> None:
        header = self._header(2, 32, 4, 8)
        chunks = integrity_ops.seal(header, b"abcdefgh")
        findings = integrity_ops.verify(header, b"abcdefgZ", chunks)
        self.assertTrue(any("chunk" in f for f in findings), findings)

    def test_verify_rejects_a_payload_length_mismatch(self) -> None:
        header = self._header(2, 32, 4, 8)
        chunks = integrity_ops.seal(header, b"abcdefgh")
        findings = integrity_ops.verify(header, b"abcd", chunks)
        self.assertTrue(any("length" in f for f in findings), findings)

    def test_checksum_type_none_produces_no_chunks_and_no_findings(self) -> None:
        header = self._header(0, 0, 4, 8)
        self.assertEqual(integrity_ops.seal(header, b"abcdefgh"), b"")
        self.assertEqual(integrity_ops.verify(header, b"abcdefgh", b""), [])


class DedupChunks(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(dedup_ops, "tools/dedup_ops.py must exist")

    def _record(self, algo: int, prefix: bytes) -> bytes:
        buf = bytearray(24)
        buf[0:8] = (0).to_bytes(8, "big")
        buf[8:12] = (64).to_bytes(4, "big")
        buf[12:16] = algo.to_bytes(4, "big")
        buf[16:24] = prefix
        return bytes(buf)

    def test_sha256_chunk_hash_matches_the_digest_prefix(self) -> None:
        import hashlib
        data = b"chunk-data"
        record = self._record(0, hashlib.sha256(data).digest()[:8])
        self.assertTrue(dedup_ops.matches(record, data))

    def test_a_different_chunk_does_not_match(self) -> None:
        import hashlib
        data = b"chunk-data"
        record = self._record(0, hashlib.sha256(data).digest()[:8])
        self.assertFalse(dedup_ops.matches(record, b"other-data"))

    def test_sha1_algorithm_is_honoured(self) -> None:
        import hashlib
        data = b"chunk-data"
        record = self._record(1, hashlib.sha1(data).digest()[:8])
        self.assertTrue(dedup_ops.matches(record, data))

    def test_unknown_hash_algorithm_is_reported(self) -> None:
        with self.assertRaises(dedup_ops.DedupError):
            dedup_ops.matches(self._record(9, b"\x00" * 8), b"x")


class EfsBoundary(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(efs_ops, "tools/efs_ops.py must exist")

    def _header(self, marker: bytes, data_length: int, cipher: int = 0) -> bytes:
        buf = bytearray(16)
        buf[0:4] = marker
        buf[4:6] = (1).to_bytes(2, "big")
        buf[6:8] = (256).to_bytes(2, "big")
        buf[8:12] = cipher.to_bytes(4, "big")
        buf[12:16] = data_length.to_bytes(4, "big")
        return bytes(buf)

    def test_boundary_span_starts_after_the_header(self) -> None:
        header = self._header(b"EFS1", 64)
        self.assertEqual(efs_ops.span(header), (16, 80))

    def test_span_rejects_an_unaligned_data_length(self) -> None:
        header = self._header(b"EFS1", 13)
        with self.assertRaises(efs_ops.EfsError):
            efs_ops.span(header)

    def test_span_rejects_a_wrong_marker(self) -> None:
        with self.assertRaises(efs_ops.EfsError):
            efs_ops.span(self._header(b"NOPE", 64))


class VersionMatrix(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(version_matrix, "tools/version_matrix.py must exist")

    def test_matrix_declares_tiers_for_supported_versions(self) -> None:
        rows = version_matrix.rows(ROOT)
        self.assertTrue(rows)
        majors = {r["major"] for r in rows}
        self.assertIn(2, majors)

    def test_supports_lookup(self) -> None:
        self.assertTrue(version_matrix.supports(ROOT, 2, 0, "usn_journal"))
        self.assertFalse(version_matrix.supports(ROOT, 0, 0, "usn_journal"))

    def test_requires_rejects_an_unsupported_feature(self) -> None:
        with self.assertRaises(version_matrix.VersionError):
            version_matrix.requires(ROOT, 2, 1, "no-such-feature")


if __name__ == "__main__":
    unittest.main()
