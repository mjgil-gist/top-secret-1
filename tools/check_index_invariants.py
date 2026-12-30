#!/usr/bin/env python3
"""Executable invariant checks for the index-entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
IDX_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/idx-001.json).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402



def check_inv_idx_001(view: View) -> list[str]:
    """index entry covers at least one unit."""
    if view.integer("length_units") == 0:
        return ["INV-IDX-001: length_units must be non-zero"]
    return []


def check_inv_idx_002(view: View) -> list[str]:
    """index entry flags belong to the enumerated value set."""
    flags = view.integer("flags")
    path = view.root / "schema" / "enums.json" if view.root else None
    allowed = {0, 1, 2}
    if path is not None and path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        for entry in data.get("enumerations", []):
            if entry.get("field") == "IDX_ENTRY.flags":
                allowed = {int(v["raw"]) for v in entry.get("values", [])}
    if flags not in allowed:
        return [f"INV-IDX-002: flags {flags} is not an enumerated value"]
    return []


def check_inv_idx_003(view: View) -> list[str]:
    """index entry range lies within the declared unit geometry when bounded."""
    lcn_start = view.integer("lcn_start")
    length = view.integer("length_units")
    limit = view.unit_limit
    if lcn_start + length < lcn_start:
        return ["INV-IDX-003: lcn_start + length_units overflows"]
    if limit is not None and lcn_start + length > limit:
        return [f"INV-IDX-003: range ends at {lcn_start + length} beyond {limit}"]
    return []


def check_inv_idx_004(view: View) -> list[str]:
    """reserved bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-IDX-004: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-IDX-001": check_inv_idx_001,
    "INV-IDX-002": check_inv_idx_002,
    "INV-IDX-003": check_inv_idx_003,
    "INV-IDX-004": check_inv_idx_004,
}


from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "IDX_ENTRY"
PARAM_FLAGS = {
    "lcn_start": "--lcn-start",
    "length_units": "--length-units",
    "flags": "--flags",
    "run_offset": "--run-offset",
    "identity": "--identity",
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
        tool_name="check_index_invariants",
        default_manifest="idx-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
