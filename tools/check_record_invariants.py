#!/usr/bin/env python3
"""Executable invariant checks for the record area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
RECORD image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/rec-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402



def check_inv_rec_001(view: View) -> list[str]:
    """record type belongs to the enumerated value set."""
    value = view.integer("record_type")
    allowed = enumerated(view.root, "RECORD.record_type") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-REC-001: record_type {value} is not an enumerated value"]
    return []


def check_inv_rec_002(view: View) -> list[str]:
    """record payload size is non-zero."""
    if view.integer("payload_size") == 0:
        return ["INV-REC-002: payload_size must be non-zero"]
    return []


def check_inv_rec_003(view: View) -> list[str]:
    """record state belongs to the enumerated value set."""
    value = view.integer("state")
    allowed = enumerated(view.root, "RECORD.state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-REC-003: state {value} is not an enumerated value"]
    return []


def check_inv_rec_004(view: View) -> list[str]:
    """attribute offset stays inside the declared record capacity."""
    offset = view.integer("attr_offset")
    if offset + 2 > view.struct.size:
        return [f"INV-REC-004: attr_offset {offset} exceeds record size {view.struct.size}"]
    return []


def check_inv_rec_005(view: View) -> list[str]:
    """reserved and padding bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-REC-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-REC-001": check_inv_rec_001,
    "INV-REC-002": check_inv_rec_002,
    "INV-REC-003": check_inv_rec_003,
    "INV-REC-004": check_inv_rec_004,
    "INV-REC-005": check_inv_rec_005,
}


from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "RECORD"
PARAM_FLAGS = {
    "record_type": "--record-type",
    "flags": "--flags",
    "attr_offset": "--attr-offset",
    "sequence": "--sequence",
    "timestamp": "--timestamp",
    "payload_size": "--payload-size",
    "payload_checksum": "--payload-checksum",
    "owner_ref": "--owner-ref",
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
        tool_name="check_record_invariants",
        default_manifest="rec-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
