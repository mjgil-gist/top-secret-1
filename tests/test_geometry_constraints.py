"""TDD: geometry constraints beyond the declared struct offsets.

Closes the `a-boot-header` gap "geometry constraints beyond the declared struct
offsets": the header geometry and the volume-info geometry must agree, every
unit reference must lie inside the declared unit span, the unit must be a whole
number of groups, and the record area must start inside the volume byte span.

Written before tools/geometry_ops.py exists: these tests fail first and pass
only once the geometry agreement rules are implemented.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import geometry_ops  # noqa: E402
except ImportError:  # pragma: no cover - red phase
    geometry_ops = None

import check_header_invariants  # noqa: E402
import fixture_ops  # noqa: E402
import idl  # noqa: E402
from layout import View  # noqa: E402


def _struct(name: str) -> idl.Struct:
    structs, errors = idl.load_schema(ROOT)
    assert not errors, errors
    return next(s for s in structs if s.name == name)


HEADER = _struct("HEADER")
VOLUME = _struct("VOLUME_INFO")


def header_bytes() -> bytearray:
    return bytearray(check_header_invariants._reproduce(
        ROOT, ROOT / "corpus" / "manifests" / "hdr-001.json"))


def volume_bytes() -> bytearray:
    import check_volume_invariants

    return bytearray(check_volume_invariants._reproduce(
        ROOT, ROOT / "corpus" / "manifests" / "vol-001.json"))


def patch(struct: idl.Struct, data: bytearray, name: str, value: int) -> bytes:
    f = struct.field_named(name)
    assert f is not None, name
    data[f.offset : f.end] = int(value).to_bytes(
        f.size, "big", signed=f.type_repr.startswith("i"))
    return bytes(data)


def header_view(data: bytes | None = None) -> View:
    return View(HEADER, data if data is not None else bytes(header_bytes()), root=ROOT)


def volume_view(data: bytes | None = None) -> View:
    return View(VOLUME, data if data is not None else bytes(volume_bytes()), root=ROOT)


class GeometryAgreement(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(geometry_ops, "tools/geometry_ops.py must exist")

    def test_the_pinned_header_and_volume_geometry_agrees(self) -> None:
        self.assertEqual(geometry_ops.check(header_view(), volume_view()), [])

    def test_the_geometry_summary_reports_both_sides(self) -> None:
        summary = geometry_ops.geometry(header_view(), volume_view())
        self.assertEqual(summary["total_units"], 8192)
        self.assertEqual(summary["unit_count"], 8192)
        self.assertEqual(summary["unit_size"], 512)
        self.assertEqual(summary["logical_unit"], 4096)
        self.assertEqual(summary["byte_span"], 8192 * 4096)

    def test_a_total_units_that_disagrees_with_the_volume_unit_count_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "total_units", 4096)
        findings = geometry_ops.check(header_view(data), volume_view())
        self.assertTrue(any("total_units" in f for f in findings), findings)

    def test_an_index_reference_past_the_unit_span_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "index_lcn", 9000)
        findings = geometry_ops.check(header_view(data), volume_view())
        self.assertTrue(any("index_lcn" in f for f in findings), findings)

    def test_a_mirror_reference_past_the_unit_span_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "mirror_lcn", 9000)
        findings = geometry_ops.check(header_view(data), volume_view())
        self.assertTrue(any("mirror_lcn" in f for f in findings), findings)

    def test_a_journal_reference_past_the_unit_span_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "journal_lcn", 9000)
        findings = geometry_ops.check(header_view(data), volume_view())
        self.assertTrue(any("journal_lcn" in f for f in findings), findings)

    def test_the_last_unit_reference_is_still_inside_the_span(self) -> None:
        data = patch(HEADER, header_bytes(), "index_lcn", 8191)
        self.assertEqual(geometry_ops.check(header_view(data), volume_view()), [])

    def test_a_zero_total_units_geometry_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "total_units", 0)
        volume = patch(VOLUME, volume_bytes(), "unit_count", 0)
        findings = geometry_ops.check(header_view(data), volume_view(volume))
        self.assertTrue(any("total_units" in f for f in findings), findings)

    def test_a_group_size_that_does_not_divide_the_unit_size_is_reported(self) -> None:
        data = patch(HEADER, header_bytes(), "group_size", 3)
        findings = geometry_ops.check(header_view(data), volume_view())
        self.assertTrue(any("group_size" in f for f in findings), findings)

    def test_a_integer_reference_helper_accepts_only_in_span_units(self) -> None:
        header = header_view()
        self.assertTrue(geometry_ops.reference_in_span(header, 0))
        self.assertTrue(geometry_ops.reference_in_span(header, 8191))
        self.assertFalse(geometry_ops.reference_in_span(header, 8192))
        self.assertFalse(geometry_ops.reference_in_span(header, -1))

    def test_a_record_offset_past_the_volume_byte_span_is_reported(self) -> None:
        volume = patch(VOLUME, volume_bytes(), "record_offset", 8192 * 4096)
        findings = geometry_ops.check(header_view(), volume_view(volume))
        self.assertTrue(any("record_offset" in f for f in findings), findings)

    def test_a_record_offset_inside_the_volume_byte_span_is_accepted(self) -> None:
        volume = patch(VOLUME, volume_bytes(), "record_offset", 8192 * 4096 - 1)
        self.assertEqual(geometry_ops.check(header_view(), volume_view(volume)), [])


class GeometryInvariants(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(geometry_ops, "tools/geometry_ops.py must exist")

    def test_inv_hdr_008_rejects_a_unit_count_disagreement(self) -> None:
        check = check_header_invariants.CHECKS.get("INV-HDR-008")
        self.assertIsNotNone(check, "INV-HDR-008 must be implemented")
        data = patch(HEADER, header_bytes(), "total_units", 4096)
        findings = check(header_view(data))
        self.assertTrue(any("INV-HDR-008" in f for f in findings), findings)
        self.assertEqual(check(header_view()), [])

    def test_inv_hdr_009_rejects_a_reference_past_the_unit_span(self) -> None:
        check = check_header_invariants.CHECKS.get("INV-HDR-009")
        self.assertIsNotNone(check, "INV-HDR-009 must be implemented")
        data = patch(HEADER, header_bytes(), "mirror_lcn", 9000)
        findings = check(header_view(data))
        self.assertTrue(any("INV-HDR-009" in f for f in findings), findings)
        self.assertEqual(check(header_view()), [])

    def test_inv_hdr_010_rejects_a_group_size_that_does_not_divide_the_unit(self) -> None:
        check = check_header_invariants.CHECKS.get("INV-HDR-010")
        self.assertIsNotNone(check, "INV-HDR-010 must be implemented")
        data = patch(HEADER, header_bytes(), "group_size", 3)
        findings = check(header_view(data))
        self.assertTrue(any("INV-HDR-010" in f for f in findings), findings)
        self.assertEqual(check(header_view()), [])

    def test_inv_hdr_011_rejects_a_record_offset_past_the_volume_span(self) -> None:
        check = check_header_invariants.CHECKS.get("INV-HDR-011")
        self.assertIsNotNone(check, "INV-HDR-011 must be implemented")
        volume = patch(VOLUME, volume_bytes(), "record_offset", 8192 * 4096)
        view = header_view()
        view.volume_override = volume  # type: ignore[attr-defined]
        findings = check(view)
        self.assertTrue(any("INV-HDR-011" in f for f in findings), findings)


class GeometryFixtureFlow(unittest.TestCase):
    def test_geometry_flow_reports_the_pinned_agreement(self) -> None:
        result = fixture_ops.geometry_flow(ROOT)
        self.assertEqual(result["total_units"], 8192)
        self.assertEqual(result["unit_count"], 8192)
        self.assertEqual(result["findings"], 0)


if __name__ == "__main__":
    unittest.main()
