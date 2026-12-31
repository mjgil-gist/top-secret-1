"""TDD: roadmap coverage matrix in the dashboard.

Written before schema/roadmap.json and the dashboard roadmap section exist:
these tests fail first and pass only once implemented.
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


class RoadmapMatrix(unittest.TestCase):
    def test_roadmap_file_declares_all_three_tiers(self) -> None:
        self.assertTrue(ROADMAP.is_file(), "schema/roadmap.json missing")
        data = json.loads(ROADMAP.read_text())
        tiers = {item["tier"] for item in data["items"]}
        self.assertEqual(tiers, {"A", "B", "C"})
        tiers_all = [item["tier"] for item in data["items"]]
        self.assertGreaterEqual(tiers_all.count("A"), 8)
        self.assertGreaterEqual(tiers_all.count("C"), 8)

    def test_roadmap_items_are_well_formed(self) -> None:
        data = json.loads(ROADMAP.read_text())
        ids = [item["id"] for item in data["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        for item in data["items"]:
            self.assertIn(item["tier"], ("A", "B", "C"))
            self.assertTrue(item["title"])
            self.assertIn("structs", item["covers"])
            self.assertIn("transitions", item["covers"])

    def test_dashboard_reports_roadmap_section(self) -> None:
        metrics = dashboard.compute(ROOT)
        self.assertIn("roadmap", metrics)
        roadmap = metrics["roadmap"]
        self.assertIn("tiers", roadmap)
        self.assertEqual(set(roadmap["tiers"]), {"A", "B", "C"})
        self.assertEqual(roadmap["items_total"], len(roadmap["items"]))

    def test_tier_a_items_have_no_missing_structs_or_transitions(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        tier_a = [i for i in roadmap["items"] if i["tier"] == "A"]
        self.assertTrue(tier_a)
        for item in tier_a:
            self.assertEqual(item["missing_structs"], [], item["id"])
            self.assertEqual(item["missing_transitions"], [], item["id"])
            self.assertIn(item["status"], ("covered", "partial"), item["id"])
            self.assertGreater(item["claims_total"], 0, item["id"])

    def test_roadmap_status_is_partial_while_claims_unverified(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        partial = [i["id"] for i in roadmap["items"] if i["status"] == "partial"]
        self.assertTrue(partial)
        for item in roadmap["items"]:
            if item["status"] == "covered":
                self.assertEqual(item["claims_verified"], item["claims_total"], item["id"])

    def test_roadmap_statuses_are_derived_from_the_surface(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        by_id = {i["id"]: i for i in roadmap["items"]}
        for ident in ("c-secure-metadata", "c-txf", "c-efs-boundary",
                      "c-integrity-streams", "c-dedup"):
            self.assertIn(ident, by_id)
            self.assertIn(by_id[ident]["status"], ("covered", "partial", "missing"), ident)
            if by_id[ident]["missing_structs"]:
                self.assertEqual(by_id[ident]["status"] != "covered", True, ident)

    def test_unverified_claims_count_against_coverage(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for item in roadmap["items"]:
            self.assertIn("claims_verified", item)
            self.assertIn("claims_total", item)
            self.assertLessEqual(item["claims_verified"], item["claims_total"])


if __name__ == "__main__":
    unittest.main()
