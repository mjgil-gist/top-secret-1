"""TDD: fixture-level Tier B flows (index, attribute append, fixup, runlist)
and roadmap derivation from fixture-level flows.

Written before the new fixture_ops flows and the dashboard fixture-coverage
input exist: these tests fail first and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fixture_ops  # noqa: E402
import dashboard  # noqa: E402


class FixtureLevelTierB(unittest.TestCase):
    def test_index_flow_inserts_a_clone_and_splits_the_node(self) -> None:
        result = fixture_ops.index_flow(ROOT)
        self.assertEqual(result["entry_length"], 32)
        self.assertEqual(result["inserted"], 3)
        self.assertEqual(result["split_left"], 1)
        self.assertEqual(result["split_right"], 1)

    def test_attribute_flow_appends_the_declared_value_length(self) -> None:
        result = fixture_ops.attribute_flow(ROOT)
        self.assertEqual(result["value_length"], 16)
        self.assertEqual(result["appended"], 32)
        self.assertEqual(result["value_offset"], 24)

    def test_fixup_flow_verifies_the_header_fixture_sectors(self) -> None:
        result = fixture_ops.fixup_flow(ROOT)
        self.assertEqual(result["usa_count"], 3)
        self.assertTrue(result["verified"])

    def test_runlist_flow_decodes_the_idx_entry_geometry(self) -> None:
        result = fixture_ops.runlist_flow(ROOT)
        self.assertEqual(result["entries"], 1)
        self.assertEqual(result["total_length"], 8)

    def test_tier_b_flows_are_named(self) -> None:
        names = set(fixture_ops.flow_names())
        for name in ("index", "attribute", "fixup", "runlist"):
            self.assertIn(name, names)


class RoadmapDerivation(unittest.TestCase):
    def test_dashboard_reports_fixture_coverage_per_roadmap_item(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for item in roadmap["items"]:
            self.assertIn("fixture_flows", item)
            self.assertIn("covered_by_fixture", item)

    def test_tier_b_items_have_fixture_level_flows(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        tier_b = [i for i in roadmap["items"] if i["tier"] == "B"]
        missing = [i["id"] for i in tier_b if not i["covered_by_fixture"]]
        self.assertEqual(missing, [], missing)


if __name__ == "__main__":
    unittest.main()
