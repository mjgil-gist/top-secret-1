#!/usr/bin/env python3
"""Executable invariant checks for the mirror-table entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
MFT_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/mft-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402



def check_inv_mft_001(view: View) -> list[str]:
    """entry flags belong to the enumerated value set."""
    value = view.integer("flags")
    allowed = enumerated(view.root, "MFT_ENTRY.flags") or {0, 1, 2, 3, 4}
    if value not in allowed:
        return [f"INV-MFT-001: flags {value} is not an enumerated value"]
    return []


def check_inv_mft_002(view: View) -> list[str]:
    """entry state belongs to the enumerated value set."""
    value = view.integer("state")
    allowed = enumerated(view.root, "MFT_ENTRY.state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-MFT-002: state {value} is not an enumerated value"]
    return []


def check_inv_mft_003(view: View) -> list[str]:
    """attribute list offset is 8-byte aligned and inside the entry envelope."""
    offset = view.integer("attr_list_offset")
    findings: list[str] = []
    if offset % 8 != 0:
        findings.append(f"INV-MFT-003: attr_list_offset {offset} is not 8-byte aligned")
    if offset + 8 > view.struct.size:
        findings.append(
            f"INV-MFT-003: attr_list_offset {offset} leaves no room inside {view.struct.size}"
        )
    return findings


def check_inv_mft_004(view: View) -> list[str]:
    """used size does not exceed the entry envelope."""
    if view.integer("used_size") > view.struct.size:
        return [f"INV-MFT-004: used_size {view.integer('used_size')} exceeds {view.struct.size}"]
    return []


def check_inv_mft_005(view: View) -> list[str]:
    """reserved bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-MFT-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-MFT-001": check_inv_mft_001,
    "INV-MFT-002": check_inv_mft_002,
    "INV-MFT-003": check_inv_mft_003,
    "INV-MFT-004": check_inv_mft_004,
    "INV-MFT-005": check_inv_mft_005,
}


from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "MFT_ENTRY"
PARAM_FLAGS = {
    "record_id": "--record-id",
    "flags": "--flags",
    "owner_ref": "--owner-ref",
    "base_record": "--base-record",
    "sequence": "--sequence",
    "link_count": "--link-count",
    "attr_list_offset": "--attr-list-offset",
    "state": "--state",
    "used_size": "--used-size",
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
        tool_name="check_mft_invariants",
        default_manifest="mft-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
