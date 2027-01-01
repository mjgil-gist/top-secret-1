"""TDD: close the declared c-quotas gap.

Gap: quota enforcement has to be wired into a record-level write path rather
than only into a standalone charge helper. A write path is a list of write
operations (owner, amount) against a set of quota records keyed by owner
security id; applying the write records each owner's charge into its quota
record, refuses a write whose owner would exceed the limit and marks that
owner's quota record as exceeded, and refuses a write for an owner that has no
quota record.

Written before the writer exists: these tests fail first and pass only once
implemented.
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

import fixture_ops  # noqa: E402


def quota_record(owner: int = 256, limit: int = 1000, used: int = 0,
                 flags: int = 0) -> bytes:
    buf = bytearray(28)
    buf[0:4] = owner.to_bytes(4, "big")
    buf[4:12] = limit.to_bytes(8, "big")
    buf[12:20] = used.to_bytes(8, "big")
    buf[20:24] = flags.to_bytes(4, "big")
    return bytes(buf)


class RecordWritePath(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(quota_ops, "tools/quota_ops.py must exist")
        if not hasattr(quota_ops, "Writer"):
            self.fail("quota_ops.Writer must exist")

    def test_a_write_within_the_limit_updates_the_owner_record(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 0)])
        result = writer.write(256, 400)
        self.assertTrue(result["allowed"])
        self.assertEqual(writer.used(256), 400)
        self.assertEqual(result["owner_security_id"], 256)

    def test_a_write_past_the_limit_is_refused_and_marks_the_record_exceeded(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 900)])
        result = writer.write(256, 200)
        self.assertFalse(result["allowed"])
        self.assertEqual(writer.used(256), 900)
        self.assertTrue(writer.exceeded(256))

    def test_a_write_for_an_owner_without_a_quota_record_is_refused(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 0)])
        result = writer.write(999, 10)
        self.assertFalse(result["allowed"])
        self.assertEqual(result["findings"], ["owner 999 has no quota record"])

    def test_a_write_sequence_tracks_every_charge_in_order(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 0)])
        results = writer.apply([(256, 300), (256, 300), (256, 500)])
        self.assertEqual([r["allowed"] for r in results], [True, True, False])
        self.assertEqual(writer.used(256), 600)

    def test_a_credit_releases_usage_through_the_writer(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 500)])
        writer.write(256, 100)
        writer.release(256, 600)
        self.assertEqual(writer.used(256), 0)

    def test_the_writer_exposes_the_updated_record_bytes(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 0)])
        writer.write(256, 100)
        record = writer.record(256)
        self.assertEqual(int.from_bytes(record[12:20], "big"), 100)

    def test_the_pinned_quota_fixture_round_trips_through_the_writer(self) -> None:
        record = fixture_ops.generate(ROOT, "qta-001")
        writer = quota_ops.Writer([record])
        owner = int.from_bytes(record[0:4], "big")
        limit = int.from_bytes(record[4:12], "big")
        used = int.from_bytes(record[12:20], "big")
        result = writer.write(owner, limit - used)
        self.assertTrue(result["allowed"])
        self.assertEqual(writer.used(owner), limit)
        self.assertFalse(writer.write(owner, 1)["allowed"])

    def test_a_negative_amount_is_rejected(self) -> None:
        writer = quota_ops.Writer([quota_record(256, 1000, 0)])
        with self.assertRaises(ValueError):
            writer.write(256, -1)


if __name__ == "__main__":
    unittest.main()
