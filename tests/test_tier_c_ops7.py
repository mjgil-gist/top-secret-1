"""TDD: Tier C depth round 3 — security descriptor validation, TxF state
machine, reparse target walk and version matrix resolution.

Written before tools/secure_ops.py and tools/txf_ops.py exist and before
reparse_ops.resolve / version_matrix.resolve exist: these tests fail first
and pass only once implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import secure_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    secure_ops = None

try:
    import txf_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    txf_ops = None

import reparse_ops  # noqa: E402
import version_matrix  # noqa: E402


def security_descriptor(owner=20, group=24, sacl=0, dacl=28, sds_id=1,
                        control=1, revision=1) -> bytes:
    buf = bytearray(16)
    buf[0] = revision
    buf[1] = control
    buf[2:4] = owner.to_bytes(2, "big")
    buf[4:6] = group.to_bytes(2, "big")
    buf[6:8] = sacl.to_bytes(2, "big")
    buf[8:10] = dacl.to_bytes(2, "big")
    buf[12:16] = sds_id.to_bytes(4, "big")
    return bytes(buf)


def txf_record(state: int, tx_id: int = 7, lsn: int = 1000) -> bytes:
    buf = bytearray(24)
    buf[0:2] = (1).to_bytes(2, "big")
    buf[2:4] = state.to_bytes(2, "big")
    buf[4:12] = tx_id.to_bytes(8, "big")
    buf[12:16] = (0).to_bytes(4, "big")
    buf[16:24] = lsn.to_bytes(8, "big")
    return bytes(buf)


def reparse_record(tag: int, data: bytes) -> bytes:
    buf = bytearray(8)
    buf[0:4] = tag.to_bytes(4, "big")
    buf[4:6] = len(data).to_bytes(2, "big")
    return bytes(buf) + data


class SecureMetadataOps(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(secure_ops, "tools/secure_ops.py must exist")

    def test_validate_accepts_a_well_formed_descriptor(self) -> None:
        problems = secure_ops.validate(security_descriptor(), record_size=32)
        self.assertEqual(problems, [])

    def test_validate_rejects_an_offset_past_the_record(self) -> None:
        problems = secure_ops.validate(security_descriptor(dacl=28), record_size=24)
        self.assertTrue(any("dacl_offset" in p for p in problems), problems)

    def test_validate_rejects_an_owner_that_overlaps_the_header(self) -> None:
        problems = secure_ops.validate(security_descriptor(owner=4), record_size=32)
        self.assertTrue(any("owner_offset" in p for p in problems), problems)

    def test_validate_rejects_an_unknown_control_value(self) -> None:
        problems = secure_ops.validate(security_descriptor(control=9), record_size=32)
        self.assertTrue(any("control" in p for p in problems), problems)

    def test_validate_rejects_a_zero_sds_id(self) -> None:
        problems = secure_ops.validate(security_descriptor(sds_id=0), record_size=32)
        self.assertTrue(any("sds_id" in p for p in problems), problems)

    def test_sds_table_lookup_returns_the_descriptor_by_id(self) -> None:
        a = security_descriptor(sds_id=1)
        b = security_descriptor(sds_id=2)
        table = secure_ops.SdsTable([a, b])
        self.assertEqual(table.get(2), b)
        self.assertIsNone(table.get(3))


class TxfStateMachine(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(txf_ops, "tools/txf_ops.py must exist")

    def test_a_committed_outcome_matches_the_committed_state(self) -> None:
        self.assertEqual(txf_ops.consistent(txf_record(1), "committed"), [])

    def test_a_state_outcome_mismatch_is_reported(self) -> None:
        problems = txf_ops.consistent(txf_record(0), "committed")
        self.assertTrue(any("tx_state" in p for p in problems), problems)

    def test_active_state_with_active_outcome_is_consistent(self) -> None:
        self.assertEqual(txf_ops.consistent(txf_record(0), "active"), [])

    def test_rolled_back_state_requires_the_rolled_back_outcome(self) -> None:
        self.assertEqual(txf_ops.consistent(txf_record(2), "rolled_back"), [])
        self.assertTrue(txf_ops.consistent(txf_record(2), "committed"))

    def test_a_zero_isolation_level_is_serializable_and_accepted(self) -> None:
        self.assertEqual(txf_ops.consistent(txf_record(1), "committed"), [])
        bad = bytearray(txf_record(1))
        bad[12:16] = (9).to_bytes(4, "big")
        self.assertTrue(txf_ops.consistent(bytes(bad), "committed"))

    def test_transition_matrix_allows_only_active_to_committed_or_rolled_back(self) -> None:
        self.assertTrue(txf_ops.can_transition("active", "committed"))
        self.assertTrue(txf_ops.can_transition("active", "rolled_back"))
        self.assertFalse(txf_ops.can_transition("committed", "rolled_back"))
        self.assertFalse(txf_ops.can_transition("rolled_back", "committed"))


class ReparseResolve(unittest.TestCase):
    def test_resolve_returns_the_target_of_a_symlink(self) -> None:
        record = reparse_record(2684354572, b"\x01\x02\x03")
        self.assertEqual(reparse_ops.resolve(record), b"\x01\x02\x03")

    def test_resolve_returns_none_for_a_mount_point(self) -> None:
        record = reparse_record(2684354563, b"\x01")
        self.assertIsNone(reparse_ops.resolve(record))

    def test_resolve_rejects_a_trailing_byte_record(self) -> None:
        record = reparse_record(2684354572, b"ab") + b"\x00"
        with self.assertRaises(reparse_ops.ReparseError):
            reparse_ops.resolve(record)


class VersionResolution(unittest.TestCase):
    def test_resolve_returns_the_features_of_a_declared_version(self) -> None:
        features = version_matrix.resolve(ROOT, 2, 0)
        self.assertIn("usn_journal", features)

    def test_resolve_returns_an_empty_tuple_for_an_undeclared_version(self) -> None:
        self.assertEqual(version_matrix.resolve(ROOT, 9, 9), ())

    def test_resolve_by_build_uses_the_build_table(self) -> None:
        features = version_matrix.resolve_by_build(ROOT, 1000)
        self.assertIn("header_geometry", features)
        self.assertEqual(version_matrix.resolve_by_build(ROOT, 424242), ())


if __name__ == "__main__":
    unittest.main()
