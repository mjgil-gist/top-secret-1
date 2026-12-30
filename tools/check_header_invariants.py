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


CHECKS = {
    "INV-HDR-001": check_inv_hdr_001,
    "INV-HDR-002": check_inv_hdr_002,
}

from invariant_runner import reproduce  # noqa: E402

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
