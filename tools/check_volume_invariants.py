#!/usr/bin/env python3
"""Executable invariant checks for the volume-info area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
VOLUME_INFO image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/vol-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

import spec_values  # noqa: E402
from layout import View  # noqa: E402



def check_inv_vol_001(view: View) -> list[str]:
    """volume signature matches expected marker."""
    actual = view.raw("signature")
    expected = (spec_values.VOLUME_MARKER + b"\x00" * len(actual))[: len(actual)]
    if actual != expected:
        return ["INV-VOL-001: volume signature does not match expected marker"]
    return []


def check_inv_vol_002(view: View) -> list[str]:
    """sector size is a power of two."""
    size = view.integer("sector_size")
    if size <= 0 or (size & (size - 1)) != 0:
        return [f"INV-VOL-002: sector_size {size} is not a power of two"]
    return []


def check_inv_vol_003(view: View) -> list[str]:
    """logical unit size is a power of two within the declared maximum."""
    sector = view.integer("sector_size")
    per_unit = view.integer("sectors_per_unit")
    unit = sector * per_unit
    findings: list[str] = []
    if unit <= 0 or (unit & (unit - 1)) != 0:
        findings.append(f"INV-VOL-003: logical unit size {unit} is not a power of two")
    if unit > spec_values.MAX_UNIT_SIZE:
        findings.append(
            f"INV-VOL-003: logical unit size {unit} exceeds maximum {spec_values.MAX_UNIT_SIZE}"
        )
    return findings


def check_inv_vol_004(view: View) -> list[str]:
    """volume state belongs to the enumerated value set."""
    state = view.integer("state")
    allowed = enumerated(view.root, "VOLUME_INFO.state") or {0, 1, 2}
    if state not in allowed:
        return [f"INV-VOL-004: state {state} is not an enumerated value"]
    return []


def check_inv_vol_005(view: View) -> list[str]:
    """reserved bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-VOL-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-VOL-001": check_inv_vol_001,
    "INV-VOL-002": check_inv_vol_002,
    "INV-VOL-003": check_inv_vol_003,
    "INV-VOL-004": check_inv_vol_004,
    "INV-VOL-005": check_inv_vol_005,
}


from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "VOLUME_INFO"
PARAM_FLAGS = {
    "sector_size": "--sector-size",
    "sectors_per_unit": "--sectors-per-unit",
    "flags": "--flags",
    "unit_count": "--unit-count",
    "record_offset": "--record-offset",
    "state": "--state",
}


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    return reproduce(root, manifest_path, PARAM_FLAGS)


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    return _runner_run_all(view, CHECKS, only)


def main(argv: list[str] | None = None) -> int:
    return _runner_main(
        argv,
        struct_name=STRUCT_NAME,
        checks=CHECKS,
        param_flags=PARAM_FLAGS,
        tool_name="check_volume_invariants",
        default_manifest="vol-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
