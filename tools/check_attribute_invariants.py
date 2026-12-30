#!/usr/bin/env python3
"""Executable invariant checks for the attribute header grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
ATTRIBUTE_HEADER image (--input) or reproduces the pinned fixture from a
manifest (--manifest, default corpus/manifests/attr-001.json).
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

STRUCT_NAME = "ATTRIBUTE_HEADER"
PARAM_FLAGS = {
    "attr_type": "--attr-type",
    "record_length": "--record-length",
    "non_resident": "--non-resident",
    "name_length": "--name-length",
    "name_offset": "--name-offset",
    "flags": "--flags",
    "attribute_id": "--attribute-id",
}


def check_inv_att_001(view: View) -> list[str]:
    """attribute type belongs to the enumerated value set."""
    value = view.integer("attr_type")
    allowed = enumerated(view.root, "ATTRIBUTE_HEADER.attr_type")
    if allowed is None:
        allowed = {16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192, 208, 224, 240, 256}
    if value not in allowed:
        return [f"INV-ATT-001: attr_type {value} is not an enumerated value"]
    return []


def check_inv_att_002(view: View) -> list[str]:
    """record length covers the header and is aligned to 8 bytes."""
    length = view.integer("record_length")
    findings: list[str] = []
    if length < view.struct.size:
        findings.append(
            f"INV-ATT-002: record_length {length} is smaller than the {view.struct.size}-byte header"
        )
    if length % 8 != 0:
        findings.append(f"INV-ATT-002: record_length {length} is not 8-byte aligned")
    return findings


def check_inv_att_003(view: View) -> list[str]:
    """the resident flag is either 0 (resident) or 1 (non-resident)."""
    value = view.integer("non_resident")
    if value not in (0, 1):
        return [f"INV-ATT-003: non_resident {value} is not 0 or 1"]
    return []


def check_inv_att_004(view: View) -> list[str]:
    """name offset is zero when the name is absent and after the header otherwise."""
    name_length = view.integer("name_length")
    name_offset = view.integer("name_offset")
    if name_length == 0:
        if name_offset != 0:
            return [f"INV-ATT-004: name_offset {name_offset} must be zero when name_length is zero"]
        return []
    if name_offset < view.struct.size:
        return [
            f"INV-ATT-004: name_offset {name_offset} overlaps the {view.struct.size}-byte header"
        ]
    return []


def check_inv_att_005(view: View) -> list[str]:
    """attribute flags belong to the enumerated value set."""
    value = view.integer("flags")
    allowed = enumerated(view.root, "ATTRIBUTE_HEADER.flags")
    if allowed is None:
        allowed = {0, 1, 16384, 32768, 49152}
    if value not in allowed:
        return [f"INV-ATT-005: flags {value} is not an enumerated value"]
    return []


CHECKS = {
    "INV-ATT-001": check_inv_att_001,
    "INV-ATT-002": check_inv_att_002,
    "INV-ATT-003": check_inv_att_003,
    "INV-ATT-004": check_inv_att_004,
    "INV-ATT-005": check_inv_att_005,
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
        tool_name="check_attribute_invariants",
        default_manifest="attr-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
