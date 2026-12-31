"""TDD: fixture-level Tier B/C operations driven by the pinned manifests.

Written before tools/fixture_ops.py exists: these tests fail first and pass
only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import fixture_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    fixture_ops = None


class FixtureOperations(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(fixture_ops, "tools/fixture_ops.py must exist")

    def test_generate_reproduces_the_pinned_fixture_bytes(self) -> None:
        import hashlib
        import json
        manifest = json.loads((ROOT / "corpus/manifests/usn-001.json").read_text())
        data = fixture_ops.generate(ROOT, "usn-001")
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         manifest["outputs"][0]["sha256"])

    def test_bitmap_flow_allocates_and_frees_the_whole_volume(self) -> None:
        result = fixture_ops.bitmap_flow(ROOT)
        self.assertEqual(result["clusters"], 8192)
        self.assertEqual(result["allocated"], 8192)
        self.assertEqual(result["free_after_alloc"], 0)
        self.assertEqual(result["free_after_free"], 8192)

    def test_usn_flow_appends_the_pinned_record_and_queries_it(self) -> None:
        result = fixture_ops.usn_flow(ROOT)
        self.assertEqual(result["usn"], 1000)
        self.assertEqual(result["file_reference"], 5)
        self.assertEqual(result["filtered_by_reference"], 1)

    def test_log_flow_reports_the_pinned_frame_checksum_state(self) -> None:
        result = fixture_ops.log_flow(ROOT)
        self.assertEqual(result["lsn"], 1000)
        self.assertEqual(result["crc_valid"], True)
        self.assertEqual(result["replayed"], 1)

    def test_quota_flow_charges_up_to_the_limit_and_refuses_past_it(self) -> None:
        result = fixture_ops.quota_flow(ROOT)
        self.assertEqual(result["limit"], 1048576)
        self.assertEqual(result["used_before"], 4096)
        self.assertTrue(result["charged_ok"])
        self.assertEqual(result["used_after"], 1048576)
        self.assertTrue(result["refused"])

    def test_flows_are_declared_for_every_pinned_fixture_family(self) -> None:
        names = set(fixture_ops.flow_names())
        for family in ("bitmap", "usn", "log", "quota", "index", "attribute",
                       "fixup", "runlist", "naming"):
            self.assertIn(family, names)


if __name__ == "__main__":
    unittest.main()
