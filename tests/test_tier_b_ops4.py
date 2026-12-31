"""TDD: Tier B rename (file name attribute) and crash-consistency replay stop.

Written before tools/name_ops.py exists and before log_replay gains frame
checksum/torn-frame stopping: these tests fail first and pass only once
implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import name_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    name_ops = None

import log_replay  # noqa: E402

HEADER_SIZE = 66


def file_name_record(name: str) -> bytes:
    header = bytearray(HEADER_SIZE)
    header[0x40] = len(name)            # name_length
    header[0x41] = 3                    # Win32 and DOS namespace
    return bytes(header) + name.encode("utf-16-le")


def log_frame(lsn: int, kind: int, payload_len: int = 8) -> bytes:
    buf = bytearray(24)
    buf[0:8] = lsn.to_bytes(8, "big")
    buf[8:12] = kind.to_bytes(4, "big")
    buf[12:16] = payload_len.to_bytes(4, "big")
    buf[18:20] = (0).to_bytes(2, "big")
    body = bytes(buf[18:]) + bytes(buf[:16])
    buf[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
    return bytes(buf)


class RenameTransitions(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(name_ops, "tools/name_ops.py must exist")

    def test_rename_replaces_the_name_and_updates_the_length(self) -> None:
        record = file_name_record("alpha")
        renamed = name_ops.rename(record, "beta")
        self.assertEqual(renamed[0x40], 4)
        self.assertEqual(name_ops.name(renamed), "beta")

    def test_rename_rejects_an_empty_name(self) -> None:
        record = file_name_record("alpha")
        with self.assertRaises(name_ops.NameError_):
            name_ops.rename(record, "")

    def test_rename_rejects_a_name_longer_than_255_characters(self) -> None:
        record = file_name_record("alpha")
        with self.assertRaises(name_ops.NameError_):
            name_ops.rename(record, "x" * 256)

    def test_name_reads_the_declared_utf16_slice(self) -> None:
        record = file_name_record("gamma")
        self.assertEqual(name_ops.name(record), "gamma")

    def test_rename_keeps_the_header_fields_other_than_the_length(self) -> None:
        record = file_name_record("alpha")
        renamed = name_ops.rename(record, "delta")
        self.assertEqual(renamed[:0x40], record[:0x40])
        self.assertEqual(renamed[0x41], record[0x41])


class CrashConsistencyReplay(unittest.TestCase):
    def test_verify_frame_accepts_a_frame_with_a_matching_checksum(self) -> None:
        log_replay.verify_frame(log_frame(10, 0))

    def test_verify_frame_rejects_a_frame_with_a_bad_checksum(self) -> None:
        frame = bytearray(log_frame(10, 0))
        frame[16] ^= 0xFF
        with self.assertRaises(log_replay.ReplayError):
            log_replay.verify_frame(bytes(frame))

    def test_replay_until_torn_stops_before_the_first_bad_frame(self) -> None:
        good1, good2 = log_frame(10, 0), log_frame(20, 0)
        torn = bytearray(log_frame(30, 0))
        torn[16] ^= 0xFF
        after = log_frame(40, 0)
        applied, dropped = log_replay.replay_until_torn(
            [good1, good2, bytes(torn), after]
        )
        self.assertEqual([log_replay.frame_lsn(f) for f in applied], [10, 20])
        self.assertEqual(dropped, 2)

    def test_replay_until_torn_applies_everything_when_all_frames_are_valid(self) -> None:
        frames = [log_frame(20, 0), log_frame(10, 0)]
        applied, dropped = log_replay.replay_until_torn(frames)
        self.assertEqual([log_replay.frame_lsn(f) for f in applied], [10, 20])
        self.assertEqual(dropped, 0)


if __name__ == "__main__":
    unittest.main()
