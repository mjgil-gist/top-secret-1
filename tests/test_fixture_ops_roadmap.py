"""TDD: fixture-level flows for the remaining roadmap items and the dashboard
fixture-missing gate.

Written before the new fixture_ops flows and the dashboard fixture gate
exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fixture_ops  # noqa: E402
import dashboard  # noqa: E402


class RemainingFixtureFlows(unittest.TestCase):
    def test_header_flow_reads_the_pinned_geometry(self) -> None:
        result = fixture_ops.header_flow(ROOT)
        self.assertEqual(result["unit_size"], 512)
        self.assertEqual(result["total_units"], 8192)
        self.assertEqual(result["identity"], 4660)

    def test_attribute_list_flow_reads_the_pinned_entry(self) -> None:
        result = fixture_ops.attribute_list_flow(ROOT)
        self.assertEqual(result["attr_type"], 128)
        self.assertEqual(result["record_length"], 26)
        self.assertEqual(result["base_record_ref"], 5)

    def test_index_root_flow_reads_the_pinned_root_and_block(self) -> None:
        result = fixture_ops.index_root_flow(ROOT)
        self.assertEqual(result["index_entry_size"], 32)
        self.assertEqual(result["usa_count"], 2)
        self.assertTrue(result["fixup_ok"])

    def test_metafile_flow_reads_the_pinned_layout(self) -> None:
        result = fixture_ops.metafile_flow(ROOT)
        self.assertEqual(result["meta_index"], 0)
        self.assertEqual(result["record_size"], 1024)
        self.assertEqual(result["cluster_size"], 4096)

    def test_secure_flow_reads_the_pinned_descriptor(self) -> None:
        result = fixture_ops.secure_flow(ROOT)
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["control"], 1)

    def test_reparse_flow_reads_the_pinned_point(self) -> None:
        result = fixture_ops.reparse_flow(ROOT)
        self.assertEqual(result["tag"], 2684354572)
        self.assertEqual(result["data_length"], 12)

    def test_txf_flow_returns_the_active_outcome(self) -> None:
        result = fixture_ops.txf_flow(ROOT)
        self.assertEqual(result["tx_id"], 4660)
        self.assertEqual(result["outcome"], "active")

    def test_efs_flow_returns_the_encrypted_span(self) -> None:
        result = fixture_ops.efs_flow(ROOT)
        self.assertEqual(result["span_length"], 64)

    def test_integrity_flow_verifies_a_payload_with_the_pinned_header(self) -> None:
        result = fixture_ops.integrity_flow(ROOT)
        self.assertEqual(result["status"], "accept")

    def test_dedup_flow_checks_the_pinned_record_against_its_chunk(self) -> None:
        result = fixture_ops.dedup_flow(ROOT)
        self.assertEqual(result["algorithm"], 0)

    def test_sys_version_flow_maps_the_pinned_version(self) -> None:
        result = fixture_ops.sys_version_flow(ROOT)
        self.assertEqual(result["major"], 1)
        self.assertEqual(result["minor"], 2)

    def test_new_flows_are_named(self) -> None:
        names = set(fixture_ops.flow_names())
        for name in ("header", "attribute_list", "index_root", "metafile",
                     "secure", "reparse", "txf", "efs", "integrity", "dedup",
                     "sys_version"):
            self.assertIn(name, names)


class FixtureCoverageGate(unittest.TestCase):
    def test_dashboard_reports_fixture_missing_per_tier(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for tier in ("A", "B", "C"):
            self.assertIn("fixture_missing", roadmap["tiers"][tier])

    def test_no_roadmap_item_is_missing_a_fixture_flow(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        missing = [i["id"] for i in roadmap["items"] if not i["covered_by_fixture"]]
        self.assertEqual(missing, [], missing)


if __name__ == "__main__":
    unittest.main()
