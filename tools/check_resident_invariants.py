#!/usr/bin/env python3
"""Executable invariant checks for the resident attribute body.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
RESIDENT_ATTRIBUTE image (--input) or reproduces the pinned fixture from a
manifest (--manifest, default corpus/manifests/res-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402

from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "RESIDENT_ATTRIBUTE"
PARAM_FLAGS = {
    "value_length": "--value-length",
    "value_offset": "--value-offset",
    "resident_flags": "--resident-flags",
}
ATTRIBUTE_HEADER_SIZE = 16
RESIDENT_BODY_SIZE = 8


def check_inv_att_006(view: View) -> list[str]:
    """resident value length is non-zero."""
    if view.integer("value_length") == 0:
        return ["INV-ATT-006: value_length must be non-zero"]
    return []


def check_inv_att_007(view: View) -> list[str]:
    """resident value offset starts after the attribute header plus body and reserved is zero."""
    findings: list[str] = []
    offset = view.integer("value_offset")
    if offset < ATTRIBUTE_HEADER_SIZE + RESIDENT_BODY_SIZE:
        findings.append(
            f"INV-ATT-007: value_offset {offset} overlaps the header and resident body"
        )
    if any(view.raw("reserved")):
        findings.append("INV-ATT-007: reserved byte is not zero-filled")
    return findings


def check_inv_att_008(view: View) -> list[str]:
    """resident flags belong to the enumerated value set."""
    value = view.integer("resident_flags")
    allowed = enumerated(view.root, "RESIDENT_ATTRIBUTE.resident_flags") or {0, 1}
    if value not in allowed:
        return [f"INV-ATT-008: resident_flags {value} is not an enumerated value"]
    return []


CHECKS = {
    "INV-ATT-006": check_inv_att_006,
    "INV-ATT-007": check_inv_att_007,
    "INV-ATT-008": check_inv_att_008,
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
        tool_name="check_resident_invariants",
        default_manifest="res-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
