"""TDD: the pinned LOG_FRAME fixture must satisfy the replay checksum rule.

The log-001 fixture was generated with the reserved region filled after the
crc was computed, so `log_replay.verify_frame` rejects it. These tests pin the
corrected behaviour: the fixture frame verifies and replays.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fixture_ops  # noqa: E402
import log_replay  # noqa: E402


class LogFixtureChecksum(unittest.TestCase):
    def test_pinned_log_frame_passes_checksum_verification(self) -> None:
        frame = fixture_ops.generate(ROOT, "log-001")
        log_replay.verify_frame(frame)

    def test_pinned_log_frame_replays_completely(self) -> None:
        frame = fixture_ops.generate(ROOT, "log-001")
        applied, dropped = log_replay.replay_until_torn([frame])
        self.assertEqual(len(applied), 1)
        self.assertEqual(dropped, 0)

    def test_fixture_flow_reports_a_valid_frame(self) -> None:
        result = fixture_ops.log_flow(ROOT)
        self.assertTrue(result["crc_valid"])
        self.assertEqual(result["replayed"], 1)


if __name__ == "__main__":
    unittest.main()
