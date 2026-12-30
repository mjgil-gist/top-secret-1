#!/usr/bin/env python3
"""Executable invariant checks for the header area.

Each function is keyed by a stable invariant identifier from
invariants/registry.tsv and returns a list of human-readable findings (empty
means satisfied). The module can check a raw header image file, or reproduce
the pinned fixture from a manifest and check that.

Usage:
    python3 tools/check_header_invariants.py --manifest corpus/manifests/hdr-001.json
    python3 tools/check_header_invariants.py --input /path/to/header.bin
    python3 tools/check_header_invariants.py --manifest ... --only INV-HDR-002
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

import spec_values  # noqa: E402

from layout import View  # noqa: E402,F401  (re-exported for callers)


def check_inv_hdr_001(view: View) -> list[str]:
    """header signature matches expected marker."""
    actual = view.raw("marker")
    expected = (spec_values.MARKER + b"\x00" * len(actual))[: len(actual)]
    if actual != expected:
        return ["INV-HDR-001: header marker does not match expected signature"]
    return []


def check_inv_hdr_002(view: View) -> list[str]:
    """unit size is a power of two and >= group size."""
    findings: list[str] = []
    unit_size = view.integer("unit_size")
    group_size = view.integer("group_size")
    if unit_size <= 0 or (unit_size & (unit_size - 1)) != 0:
        findings.append(f"INV-HDR-002: unit_size {unit_size} is not a power of two")
    if group_size <= 0:
        findings.append("INV-HDR-002: group_size must be positive")
    elif unit_size < group_size:
        findings.append(f"INV-HDR-002: unit_size {unit_size} < group_size {group_size}")
    return findings


def check_inv_hdr_003(view: View) -> list[str]:
    """alignment padding bytes are zero."""
    findings: list[str] = []
    for name in ("pad_block", "pad_identity", "pad_checksum"):
        if any(view.raw(name)):
            findings.append(f"INV-HDR-003: {name} padding is not zero-filled")
    return findings


def check_inv_hdr_004(view: View) -> list[str]:
    """header checksum equals the folded byte sum of the other header bytes."""
    checksum = view.struct.field_named("header_checksum")
    if checksum is None:
        return ["INV-HDR-004: header_checksum field is not declared"]
    body = view.data[checksum.end :] + view.data[: checksum.offset]
    expected = sum(body) & 0xFFFF
    actual = view.integer("header_checksum")
    if actual != expected:
        return [f"INV-HDR-004: header_checksum {actual} != computed {expected}"]
    return []


def check_inv_hdr_005(view: View) -> list[str]:
    """reserved tail region is zero-filled."""
    if any(view.raw("reserved_tail")):
        return ["INV-HDR-005: reserved_tail is not zero-filled"]
    return []


def check_inv_hdr_006(view: View) -> list[str]:
    """feature bits and header flags belong to the enumerated value sets."""
    findings: list[str] = []
    for field in ("feature_bits", "flags"):
        value = view.integer(field)
        allowed = enumerated(view.root, f"HEADER.{field}")
        if allowed is None:
            allowed = {0, 1, 2, 3, 4} if field == "feature_bits" else {0, 1, 2}
        if value not in allowed:
            findings.append(f"INV-HDR-006: {field} {value} is not an enumerated value")
    return findings


def check_inv_hdr_007(view: View) -> list[str]:
    """entry bytes begin with the declared entry prefix"""
    entry = view.raw("entry")
    if not entry.startswith(spec_values.ENTRY_PREFIX):
        return ["INV-HDR-007: entry does not begin with the declared entry prefix"]
    return []


CHECKS = {
    "INV-HDR-001": check_inv_hdr_001,
    "INV-HDR-002": check_inv_hdr_002,
    "INV-HDR-003": check_inv_hdr_003,
    "INV-HDR-004": check_inv_hdr_004,
    "INV-HDR-005": check_inv_hdr_005,
    "INV-HDR-006": check_inv_hdr_006,
    "INV-HDR-007": check_inv_hdr_007,
}

from invariant_runner import enumerated, reproduce  # noqa: E402

PARAM_FLAGS = {
    "unit_size": "--unit-size",
    "group_size": "--group-size",
    "record_size": "--record-size",
    "total_units": "--total-units",
    "identity": "--identity",
    "index_lcn": "--index-lcn",
    "mirror_lcn": "--mirror-lcn",
    "record_code": "--record-code",
    "block_code": "--block-code",
    "volume_serial": "--volume-serial",
    "journal_lcn": "--journal-lcn",
    "feature_bits": "--feature-bits",
    "flags": "--flags",
}


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    return reproduce(root, manifest_path, PARAM_FLAGS)


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    return _runner_run_all(view, CHECKS, only)


def main(argv: list[str] | None = None) -> int:
    return _runner_main(
        argv,
        struct_name=spec_values.HEADER_STRUCT,
        checks=CHECKS,
        param_flags=PARAM_FLAGS,
        tool_name="check_header_invariants",
        default_manifest="hdr-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
