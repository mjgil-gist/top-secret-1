#!/usr/bin/env python3
"""Executable invariant checks for the MFT record header grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
1024-byte record image (--input) or reproduces the pinned fixture from a
manifest (--manifest, default corpus/manifests/mft-rec-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

import fixup  # noqa: E402
from layout import View  # noqa: E402

from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "MFT_RECORD_HEADER"
PARAM_FLAGS = {
    "usa_offset": "--usa-offset",
    "usa_count": "--usa-count",
    "lsn": "--lsn",
    "sequence_number": "--sequence-number",
    "hard_link_count": "--hard-link-count",
    "first_attr_offset": "--first-attr-offset",
    "flags": "--flags",
    "used_size": "--used-size",
    "alloc_size": "--alloc-size",
    "base_record": "--base-record",
    "next_attr_id": "--next-attr-id",
    "update_sequence": "--update-sequence",
}
RECORD_SIGNATURE = b"FILE"


def check_inv_mft_006(view: View) -> list[str]:
    """record signature matches the expected fixed marker."""
    if view.raw("record_signature") != RECORD_SIGNATURE:
        return ["INV-MFT-006: record signature does not match the expected marker"]
    return []


def check_inv_mft_007(view: View) -> list[str]:
    """update sequence array verifies across every sector of the record."""
    try:
        fixup.verify(view.data, view.integer("usa_offset"), view.integer("usa_count"))
    except fixup.FixupError as exc:
        return [f"INV-MFT-007: {exc}"]
    return []


def check_inv_mft_008(view: View) -> list[str]:
    """used size does not exceed alloc size and alloc size matches the record."""
    findings: list[str] = []
    used = view.integer("used_size")
    alloc = view.integer("alloc_size")
    if used > alloc:
        findings.append(f"INV-MFT-008: used_size {used} exceeds alloc_size {alloc}")
    if alloc != len(view.data):
        findings.append(f"INV-MFT-008: alloc_size {alloc} != record size {len(view.data)}")
    return findings


def check_inv_mft_009(view: View) -> list[str]:
    """sequence number and update sequence array fit inside the header."""
    findings: list[str] = []
    if view.integer("sequence_number") == 0:
        findings.append("INV-MFT-009: sequence_number must be non-zero")
    usa_offset = view.integer("usa_offset")
    usa_count = view.integer("usa_count")
    if usa_offset < view.struct.size or usa_offset + 2 * usa_count > len(view.data):
        findings.append(
            f"INV-MFT-009: update sequence array at {usa_offset} with {usa_count} entries "
            f"does not sit inside the {len(view.data)}-byte record after the header"
        )
    return findings


def check_inv_mft_010(view: View) -> list[str]:
    """record flags belong to the enumerated value set."""
    value = view.integer("flags")
    allowed = enumerated(view.root, "MFT_RECORD_HEADER.flags") or {0, 1, 2, 3, 4}
    if value not in allowed:
        return [f"INV-MFT-010: flags {value} is not an enumerated value"]
    return []


CHECKS = {
    "INV-MFT-006": check_inv_mft_006,
    "INV-MFT-007": check_inv_mft_007,
    "INV-MFT-008": check_inv_mft_008,
    "INV-MFT-009": check_inv_mft_009,
    "INV-MFT-010": check_inv_mft_010,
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
        tool_name="check_mft_header_invariants",
        default_manifest="mft-rec-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
