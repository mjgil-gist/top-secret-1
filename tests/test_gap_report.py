"""TDD: roadmap items declare what they still lack beyond their declared flow,
and the dashboard reports that gap list without treating it as coverage.

Written before schema/roadmap.json carries `gaps` entries and before the
dashboard gap report exists: these tests fail first and pass only once
implemented.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import dashboard  # noqa: E402

ROADMAP = ROOT / "schema" / "roadmap.json"


class GapReport(unittest.TestCase):
    def test_every_roadmap_item_declares_a_gap_list(self) -> None:
        data = json.loads(ROADMAP.read_text())
        for item in data["items"]:
            self.assertIn("gaps", item, item["id"])
            self.assertIsInstance(item["gaps"], list, item["id"])

    def test_tier_c_items_declare_their_unimplemented_semantics(self) -> None:
        data = json.loads(ROADMAP.read_text())
        by_id = {item["id"]: item for item in data["items"]}
        self.assertTrue(by_id["c-txf"]["gaps"])
        self.assertTrue(by_id["c-usn-journal"]["gaps"])
        # c-log-replay-protocol closed its declared gaps and is no longer listed
        self.assertEqual(by_id["c-log-replay-protocol"]["gaps"], [])

    def test_dashboard_reports_gap_counts_and_items(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        self.assertIn("gaps_total", roadmap)
        self.assertGreater(roadmap["gaps_total"], 0)
        for item in roadmap["items"]:
            self.assertIn("gaps", item)
        tier_c = roadmap["tiers"]["C"]
        self.assertIn("gaps", tier_c)
        self.assertGreater(tier_c["gaps"], 0)

    def test_gaps_do_not_change_covered_status(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for item in roadmap["items"]:
            if item["status"] == "covered":
                self.assertTrue(item["covered_by_fixture"], item["id"])

    def test_strict_surfaces_declared_gaps(self) -> None:
        metrics = dashboard.compute(ROOT)
        findings = dashboard.strict_findings(ROOT, metrics)
        self.assertTrue(any("gap" in f.lower() for f in findings), findings[:5])


if __name__ == "__main__":
    unittest.main()
