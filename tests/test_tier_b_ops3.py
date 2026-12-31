"""TDD: Tier B compression unit rules, log replay ordering, torn-sector rejection.

Written before tools/compression_ops.py and tools/log_replay.py exist: these
tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import compression_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    compression_ops = None

try:
    import log_replay  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    log_replay = None

import fixup  # noqa: E402


def dense(length: int, lcn: int) -> dict:
    return {"length": length, "lcn": lcn, "sparse": False}


def sparse(length: int) -> dict:
    return {"length": length, "lcn": None, "sparse": True}


def log_frame(lsn: int, frame_kind: int, payload_len: int = 8) -> bytes:
    buf = bytearray(24)
    buf[0:8] = lsn.to_bytes(8, "big")
    buf[8:12] = frame_kind.to_bytes(4, "big")
    buf[12:16] = payload_len.to_bytes(4, "big")
    return bytes(buf)


class CompressionUnitRules(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(compression_ops, "tools/compression_ops.py must exist")

    def test_unit_size_is_cluster_size_shifted_by_the_compression_unit(self) -> None:
        self.assertEqual(compression_ops.unit_size(4096, 4), 4096 * 16)

    def test_validate_accepts_runs_aligned_to_the_compression_unit(self) -> None:
        entries = [dense(4, 64), dense(8, 128), sparse(4)]
        self.assertEqual(compression_ops.validate_runs(entries, 4), [])

    def test_validate_rejects_a_dense_run_not_aligned_to_the_unit(self) -> None:
        entries = [dense(3, 64)]
        findings = compression_ops.validate_runs(entries, 4)
        self.assertTrue(any("aligned" in f for f in findings), findings)

    def test_validate_rejects_a_sparse_run_not_aligned_to_the_unit(self) -> None:
        findings = compression_ops.validate_runs([sparse(5)], 4)
        self.assertTrue(as_text(findings).find("aligned") >= 0, findings)

    def test_map_units_expands_runs_to_unit_granularity(self) -> None:
        entries = [dense(8, 64), sparse(4)]
        units = compression_ops.map_units(entries, 4)
        self.assertEqual(units, [
            {"start_vcn": 0, "length": 4, "lcn": 64, "sparse": False},
            {"start_vcn": 4, "length": 4, "lcn": 68, "sparse": False},
            {"start_vcn": 8, "length": 4, "lcn": None, "sparse": True},
        ])

    def test_map_units_rejects_an_unaligned_run(self) -> None:
        with self.assertRaises(compression_ops.CompressionError):
            compression_ops.map_units([dense(3, 64)], 4)


def as_text(findings: list[str]) -> str:
    return " ".join(findings)


class LogReplayRules(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(log_replay, "tools/log_replay.py must exist")

    def test_replay_orders_frames_by_log_sequence_number(self) -> None:
        frames = [log_frame(30, 0), log_frame(10, 0), log_frame(20, 1)]
        ordered = log_replay.replay(frames)
        self.assertEqual([log_replay.frame_lsn(f) for f in ordered], [10, 20, 30])

    def test_replay_rejects_a_duplicate_log_sequence_number(self) -> None:
        with self.assertRaises(log_replay.ReplayError):
            log_replay.replay([log_frame(10, 0), log_frame(10, 1)])

    def test_restart_point_is_the_last_checkpoint_marker(self) -> None:
        frames = [log_frame(10, 0), log_frame(20, 1), log_frame(30, 0), log_frame(40, 1)]
        self.assertEqual(log_replay.restart_point(frames), 40)

    def test_restart_point_is_zero_without_a_checkpoint_marker(self) -> None:
        self.assertEqual(log_replay.restart_point([log_frame(10, 0)]), 0)

    def test_frames_since_a_checkpoint_returns_later_frames_only(self) -> None:
        frames = [log_frame(10, 0), log_frame(20, 1), log_frame(30, 0)]
        later = log_replay.frames_since(frames, 20)
        self.assertEqual([log_replay.frame_lsn(f) for f in later], [30])

    def test_a_frame_shorter_than_the_header_is_rejected(self) -> None:
        with self.assertRaises(log_replay.ReplayError):
            log_replay.replay([b"\x00" * 8])


class TornSectorRejection(unittest.TestCase):
    def test_torn_sector_tail_is_rejected_by_fixup(self) -> None:
        sector = 512
        data = bytearray(b"\x11" * (sector * 2))
        usa_offset, usa_count, usn = 0x2A, 3, 0x1234
        data[usa_offset : usa_offset + 2] = usn.to_bytes(2, "little")
        data[usa_offset + 2 : usa_offset + 4] = b"\xAA\xBB"
        data[usa_offset + 4 : usa_offset + 6] = b"\xCC\xDD"
        data[sector - 2 : sector] = usn.to_bytes(2, "little")
        data[2 * sector - 2 : 2 * sector] = usn.to_bytes(2, "little")
        fixup.verify(bytes(data), usa_offset, usa_count)
        torn = bytearray(data)
        torn[2 * sector - 1] ^= 0xFF
        with self.assertRaises(fixup.FixupError):
            fixup.verify(bytes(torn), usa_offset, usa_count)


if __name__ == "__main__":
    unittest.main()
