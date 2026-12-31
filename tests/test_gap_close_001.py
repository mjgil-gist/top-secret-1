"""TDD: close the declared c-log-replay-protocol gaps.

Gap 1: payload-carrying redo/undo history over generated log fixtures.
Gap 2: restart protocol across a persisted log chain.

These tests use the pinned manifest generators (log-001 LOG_FRAME and
logrec-001 LOG_RECORD_PAYLOAD) and a small persisted log-chain file format
described by tools/log_chain.py (written for this slice).
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import log_chain  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    log_chain = None

import fixture_ops  # noqa: E402


class PayloadLogReplayOverFixtures(unittest.TestCase):
    def test_frame_and_redo_payload_from_pinned_fixtures_apply_and_undo(self) -> None:
        self.assertIsNotNone(log_chain, "tools/log_chain.py must exist")
        frame = fixture_ops.generate(ROOT, "log-001")
        payload_record = fixture_ops.generate(ROOT, "logrec-001")
        params = json.loads((ROOT / "corpus" / "manifests" / "logrec-001.json").read_text())
        payload = b"\xC0" * int(params["parameters"]["payload_length"])
        target = b"\x00" * 32
        result = log_chain.apply_fixture_chain(target, [frame], [payload_record], payload)
        self.assertEqual(result.target[4:8], payload)
        self.assertEqual(log_chain.undo_fixture_chain(result), target)

    def test_a_torn_fixture_frame_rolls_back_the_whole_chain(self) -> None:
        self.assertIsNotNone(log_chain)
        frame = bytearray(fixture_ops.generate(ROOT, "log-001"))
        frame[16] ^= 0xFF
        payload_record = fixture_ops.generate(ROOT, "logrec-001")
        params = json.loads((ROOT / "corpus" / "manifests" / "logrec-001.json").read_text())
        payload = b"\xC0" * int(params["parameters"]["payload_length"])
        target = b"\x00" * 32
        result = log_chain.apply_fixture_chain(target, [bytes(frame)],
                                               [payload_record], payload)
        self.assertEqual(result.target, target)


class PersistedLogChainRestart(unittest.TestCase):
    def test_chain_persists_to_disk_and_restarts_from_the_persisted_tail(self) -> None:
        self.assertIsNotNone(log_chain)
        frame = fixture_ops.generate(ROOT, "log-001")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chain.log"
            log_chain.save_chain(path, [frame])
            restored = log_chain.load_chain(path)
            self.assertEqual(restored, [frame])
            second = bytearray(frame)
            second[0:8] = (2000).to_bytes(8, "big")
            body = bytes(second[18:]) + bytes(second[:16])
            second[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
            log_chain.append_frame(path, bytes(second))
            restored2 = log_chain.load_chain(path)
            self.assertEqual(len(restored2), 2)
            self.assertEqual(int.from_bytes(restored2[1][0:8], "big"), 2000)

    def test_appending_a_frame_below_the_persisted_tail_is_rejected(self) -> None:
        self.assertIsNotNone(log_chain)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chain.log"
            frame = bytearray(24)
            frame[0:8] = (5000).to_bytes(8, "big")
            body = bytes(frame[18:]) + bytes(frame[:16])
            frame[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
            log_chain.save_chain(path, [bytes(frame)])
            older = bytearray(frame)
            older[0:8] = (4000).to_bytes(8, "big")
            body = bytes(older[18:]) + bytes(older[:16])
            older[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
            with self.assertRaises(log_chain.LogChainError):
                log_chain.append_frame(path, bytes(older))

    def test_loading_a_chain_with_a_torn_frame_stops_before_it(self) -> None:
        self.assertIsNotNone(log_chain)
        frame = fixture_ops.generate(ROOT, "log-001")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chain.log"
            log_chain.save_chain(path, [frame])
            data = bytearray(path.read_bytes())
            data[-1] ^= 0xFF  # corrupt part of the last frame's bytes
            path.write_bytes(bytes(data))
            restored = log_chain.load_chain(path)
            self.assertLessEqual(len(restored), 1)


if __name__ == "__main__":
    unittest.main()
