"""TDD: verification of the remaining scaffold claims against pinned expectations.

Written before tools/claim_checks.py and claims/expected_surface.json exist:
these tests fail first and pass only once every unverified field, enum and
transition claim is checked against an explicit pinned expectation.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import claim_checks  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    claim_checks = None


class ClaimVerification(unittest.TestCase):
    def test_expected_surface_snapshot_exists(self) -> None:
        self.assertTrue((ROOT / "claims" / "expected_surface.json").is_file())

    def test_all_scaffold_claims_verify(self) -> None:
        self.assertIsNotNone(claim_checks, "tools/claim_checks.py must exist")
        findings = claim_checks.verify_all(ROOT)
        self.assertEqual(findings, [], findings[:10])

    def test_verify_reports_a_mutated_field_offset(self) -> None:
        self.assertIsNotNone(claim_checks)
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "repo"
            for name in ("schema", "invariants", "corpus", "claims", "tools"):
                shutil.copytree(ROOT / name, copy / name)
            path = copy / "schema" / "format.idl"
            text = path.read_text()
            self.assertIn("0x48   u64        identity", text)
            path.write_text(text.replace("0x48   u64        identity",
                                         "0x49   u64        identity", 1))
            findings = claim_checks.verify_all(copy)
            self.assertTrue(any("HEADER.identity" in f for f in findings), findings[:5])

    def test_verify_reports_a_mutated_enum_meaning(self) -> None:
        self.assertIsNotNone(claim_checks)
        import json
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "repo"
            for name in ("schema", "invariants", "corpus", "claims", "tools"):
                shutil.copytree(ROOT / name, copy / name)
            path = copy / "schema" / "enums.json"
            data = json.loads(path.read_text())
            for entry in data["enumerations"]:
                if entry["field"] == "HEADER.block_code":
                    entry["values"][0]["meaning"] = "changed"
            path.write_text(json.dumps(data, indent=2))
            findings = claim_checks.verify_all(copy)
            self.assertTrue(any("HEADER.block_code" in f for f in findings), findings[:5])

    def test_verified_claim_ids_cover_every_open_claim(self) -> None:
        self.assertIsNotNone(claim_checks)
        import claims as claims_mod
        open_claims = [r["claim_id"] for r in claims_mod.load_claims(ROOT)
                       if r["status"] == "unverified"]
        checked = set(claim_checks.checked_claim_ids(ROOT))
        self.assertEqual(sorted(set(open_claims) - checked), [])


if __name__ == "__main__":
    unittest.main()
