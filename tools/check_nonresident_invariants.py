#!/usr/bin/env python3
"""Executable invariant checks for the non-resident attribute body.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
NON_RESIDENT_ATTRIBUTE image (--input) or reproduces the pinned fixture from a
manifest (--manifest, default corpus/manifests/nonres-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402

from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "NON_RESIDENT_ATTRIBUTE"
PARAM_FLAGS = {
    "start_vcn": "--start-vcn",
    "last_vcn": "--last-vcn",
    "runlist_offset": "--runlist-offset",
    "compression_unit": "--compression-unit",
    "allocated_size": "--allocated-size",
    "real_size": "--real-size",
    "initialized_size": "--initialized-size",
    "compressed_size": "--compressed-size",
}


def check_inv_att_009(view: View) -> list[str]:
    """the VCN range is ordered, starting at or below the last VCN."""
    if view.integer("start_vcn") > view.integer("last_vcn"):
        return [
            f"INV-ATT-009: start_vcn {view.integer('start_vcn')} exceeds "
            f"last_vcn {view.integer('last_vcn')}"
        ]
    return []


def check_inv_att_010(view: View) -> list[str]:
    """allocated size >= real size >= initialized size."""
    findings: list[str] = []
    allocated = view.integer("allocated_size")
    real = view.integer("real_size")
    initialized = view.integer("initialized_size")
    if allocated < real:
        findings.append(f"INV-ATT-010: allocated_size {allocated} < real_size {real}")
    if real < initialized:
        findings.append(f"INV-ATT-010: real_size {real} < initialized_size {initialized}")
    return findings


def check_inv_att_011(view: View) -> list[str]:
    """runlist offset starts after the non-resident body and pad regions are zero."""
    findings: list[str] = []
    if view.integer("runlist_offset") < view.struct.size:
        findings.append(
            f"INV-ATT-011: runlist_offset {view.integer('runlist_offset')} overlaps the "
            f"{view.struct.size}-byte non-resident body"
        )
    if any(view.raw("pad")):
        findings.append("INV-ATT-011: pad bytes are not zero-filled")
    if any(view.raw("reserved")):
        findings.append("INV-ATT-011: reserved bytes are not zero-filled")
    return findings


CHECKS = {
    "INV-ATT-009": check_inv_att_009,
    "INV-ATT-010": check_inv_att_010,
    "INV-ATT-011": check_inv_att_011,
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
        tool_name="check_nonresident_invariants",
        default_manifest="nonres-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
