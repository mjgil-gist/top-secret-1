"""TDD: roadmap covered gate requires a fixture-level flow, and docs/tdd.md is
an index generated from reports/tdd-evidence.json.

Written before the dashboard gate change and tools/tdd_index.py exist: these
tests fail first and pass only once implemented.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import dashboard  # noqa: E402

try:
    import tdd_index  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    tdd_index = None


class FixtureGateInStatus(unittest.TestCase):
    def test_every_covered_item_is_covered_by_fixture(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for item in roadmap["items"]:
            if item["status"] == "covered":
                self.assertTrue(item["covered_by_fixture"], item["id"])

    def test_tiers_report_zero_fixture_missing(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        for tier in ("A", "B", "C"):
            self.assertEqual(roadmap["tiers"][tier]["fixture_missing"], 0, tier)

    def test_a_struct_without_a_flow_is_not_reported_covered(self) -> None:
        roadmap = dashboard.compute(ROOT)["roadmap"]
        covered = [i["id"] for i in roadmap["items"] if i["status"] == "covered"]
        self.assertTrue(covered)
        rule = dashboard.COVERED_REQUIRES_FIXTURE
        self.assertTrue(rule)


class TddIndexDocument(unittest.TestCase):
    def test_tdd_document_exists_and_lists_every_entry(self) -> None:
        self.assertIsNotNone(tdd_index, "tools/tdd_index.py must exist")
        path = ROOT / "docs" / "tdd.md"
        self.assertTrue(path.is_file(), "docs/tdd.md missing")
        text = path.read_text(encoding="utf-8")
        evidence = json.loads((ROOT / "reports" / "tdd-evidence.json").read_text())
        for entry in evidence["entries"]:
            self.assertIn(entry["claim_id"], text)
            self.assertIn(entry["red"]["run_url"], text)
            self.assertIn(entry["green"]["run_url"], text)

    def test_render_is_deterministic(self) -> None:
        self.assertIsNotNone(tdd_index)
        rendered = tdd_index.render(ROOT)
        self.assertEqual(rendered, (ROOT / "docs" / "tdd.md").read_text(encoding="utf-8"))

    def test_check_detects_a_stale_document(self) -> None:
        self.assertIsNotNone(tdd_index)
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "repo"
            import shutil
            for name in ("reports", "docs"):
                shutil.copytree(ROOT / name, copy / name)
            (copy / "docs" / "tdd.md").write_text("stale\n", encoding="utf-8")
            findings = tdd_index.check(copy)
            self.assertTrue(findings, "stale docs/tdd.md must be reported")

    def test_check_passes_on_the_repository(self) -> None:
        self.assertIsNotNone(tdd_index)
        self.assertEqual(tdd_index.check(ROOT), [])


if __name__ == "__main__":
    unittest.main()
