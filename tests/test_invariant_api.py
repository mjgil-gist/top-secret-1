"""TDD: unified invariant API so every registry invariant is executable by id.

Written before tools/inv_api.py exists: these tests fail first and pass only
once the API maps every registry invariant id to its check function and can
run it against the pinned fixture.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import inv_api  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    inv_api = None

import idl  # noqa: E402


class InvariantApi(unittest.TestCase):
    def test_every_registry_invariant_is_mapped(self) -> None:
        self.assertIsNotNone(inv_api, "tools/inv_api.py must exist")
        rows = idl.load_registry(ROOT)
        ids = {r["id"] for r in rows}
        self.assertTrue(ids)
        mapped = set(inv_api.all_checks())
        missing = ids - mapped
        self.assertEqual(missing, set(), f"unmapped invariants: {sorted(missing)}")

    def test_every_mapped_invariant_passes_on_its_pinned_fixture(self) -> None:
        self.assertIsNotNone(inv_api)
        for ident in inv_api.all_checks():
            findings = inv_api.check(ROOT, ident)
            self.assertEqual(findings, [], f"{ident}: {findings}")

    def test_unknown_id_is_rejected(self) -> None:
        self.assertIsNotNone(inv_api)
        with self.assertRaises(inv_api.UnknownInvariant):
            inv_api.check(ROOT, "INV-NOPE-999")

    def test_negative_case_is_reported(self) -> None:
        self.assertIsNotNone(inv_api)
        findings = inv_api.check_with_data(ROOT, "INV-HDR-001", b"\x00" * 512)
        self.assertTrue(findings, "a zeroed header must fail the marker invariant")


if __name__ == "__main__":
    unittest.main()
