"""TDD: close the declared c-integrity-streams gap.

Gap: integrity failure has to propagate into a record-level accept/reject path
rather than only into a standalone policy lookup. A record-level integrity
record is the 16-byte header, the declared stream bytes, and the per-chunk
checksums of that stream. Walking a list of records gives one decision per
record (accept or reject with the findings that caused the rejection) and a
stream verdict that rejects the whole stream when any record rejects.

Written before the record-level walker exists: these tests fail first and pass
only once implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import integrity_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    integrity_ops = None

import fixture_ops  # noqa: E402


def header(checksum_type: int = 2, checksum_size: int = 32,
           chunk_size: int = 16, stream_size: int = 32) -> bytes:
    buf = bytearray(16)
    buf[0:2] = checksum_type.to_bytes(2, "big")
    buf[2:4] = checksum_size.to_bytes(2, "big")
    buf[4:8] = chunk_size.to_bytes(4, "big")
    buf[8:16] = stream_size.to_bytes(8, "big")
    return bytes(buf)


def record(h: bytes, payload: bytes, corrupt: bool = False) -> bytes:
    sums = bytearray(integrity_ops.seal(h, payload))
    if corrupt and sums:
        sums[0] ^= 0xFF
    return h + payload + bytes(sums)


class RecordWalk(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(integrity_ops, "tools/integrity_ops.py must exist")
        if not hasattr(integrity_ops, "walk_stream"):
            self.fail("integrity_ops.walk_stream must exist")

    def test_a_clean_record_accepts(self) -> None:
        h = header()
        payload = b"\x5A" * 32
        verdicts = integrity_ops.walk_stream([record(h, payload)])
        self.assertEqual([v["status"] for v in verdicts], ["accept"])
        self.assertEqual(verdicts[0]["findings"], [])

    def test_a_corrupted_record_rejects_with_a_checksum_finding(self) -> None:
        h = header()
        payload = b"\x5A" * 32
        verdicts = integrity_ops.walk_stream([record(h, payload, corrupt=True)])
        self.assertEqual(verdicts[0]["status"], "reject")
        self.assertTrue(any("checksum" in f for f in verdicts[0]["findings"]),
                        verdicts[0]["findings"])

    def test_a_walked_stream_accepts_every_record_clean_or_not(self) -> None:
        h = header()
        payload = b"\x5A" * 32
        verdicts = integrity_ops.walk_stream(
            [record(h, payload), record(h, payload, corrupt=True)])
        self.assertEqual([v["status"] for v in verdicts], ["accept", "reject"])

    def test_stream_accept_requires_every_record_to_accept(self) -> None:
        h = header()
        payload = b"\x5A" * 32
        clean = integrity_ops.stream_verdict([record(h, payload)])
        self.assertEqual(clean["status"], "accept")
        self.assertEqual(clean["accepted"], 1)
        self.assertEqual(clean["rejected"], 0)
        bad = integrity_ops.stream_verdict(
            [record(h, payload), record(h, payload, corrupt=True)])
        self.assertEqual(bad["status"], "reject")
        self.assertEqual(bad["rejected"], 1)
        self.assertEqual(bad["accepted"], 1)

    def test_an_empty_stream_accepts_with_no_records(self) -> None:
        verdict = integrity_ops.stream_verdict([])
        self.assertEqual(verdict["status"], "accept")
        self.assertEqual(verdict["accepted"], 0)
        self.assertEqual(verdict["rejected"], 0)

    def test_a_record_shorter_than_its_header_is_rejected(self) -> None:
        verdict = integrity_ops.stream_verdict([b"\x00" * 8])
        self.assertEqual(verdict["status"], "reject")
        self.assertTrue(verdict["records"][0]["findings"])

    def test_a_record_missing_its_declared_payload_is_rejected(self) -> None:
        h = header()
        verdict = integrity_ops.stream_verdict([h])
        self.assertEqual(verdict["status"], "reject")
        self.assertTrue(any("payload" in f or "short" in f
                            for f in verdict["records"][0]["findings"]))

    def test_the_pinned_fixture_round_trips_as_an_accepted_record(self) -> None:
        h = fixture_ops.generate(ROOT, "int-001")
        params = json.loads(
            (ROOT / "corpus" / "manifests" / "int-001.json").read_text()
        )["parameters"]
        payload = b"\x5A" * int(params["stream_size"])
        verdict = integrity_ops.stream_verdict([record(h, payload)])
        self.assertEqual(verdict["status"], "accept")


if __name__ == "__main__":
    unittest.main()
