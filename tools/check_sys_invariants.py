#!/usr/bin/env python3
"""Executable invariant checks for the system-info area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
SYS_INFO image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/sys-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

import spec_values  # noqa: E402
from layout import View  # noqa: E402

from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "SYS_INFO"
PARAM_FLAGS = {
    "version_major": "--version-major",
    "version_minor": "--version-minor",
    "built_at": "--built-at",
    "boot_mode": "--boot-mode",
    "state": "--state",
    "unit_count": "--unit-count",
    "record_count": "--record-count",
}


def check_inv_sys_001(view: View) -> list[str]:
    """system information signature matches expected marker."""
    actual = view.raw("signature")
    expected = (spec_values.SYS_MARKER + b"\x00" * len(actual))[: len(actual)]
    if actual != expected:
        return ["INV-SYS-001: system signature does not match expected marker"]
    return []


def check_inv_sys_002(view: View) -> list[str]:
    """boot mode belongs to the enumerated value set."""
    value = view.integer("boot_mode")
    allowed = enumerated(view.root, "SYS_INFO.boot_mode") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-SYS-002: boot_mode {value} is not an enumerated value"]
    return []


def check_inv_sys_003(view: View) -> list[str]:
    """system state belongs to the enumerated value set."""
    value = view.integer("state")
    allowed = enumerated(view.root, "SYS_INFO.state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-SYS-003: state {value} is not an enumerated value"]
    return []


def check_inv_sys_004(view: View) -> list[str]:
    """declared unit count is non-zero and the record count does not exceed it."""
    unit_count = view.integer("unit_count")
    record_count = view.integer("record_count")
    findings: list[str] = []
    if unit_count == 0:
        findings.append("INV-SYS-004: unit_count must be non-zero")
    if record_count > unit_count:
        findings.append(
            f"INV-SYS-004: record_count {record_count} exceeds unit_count {unit_count}"
        )
    return findings


def check_inv_sys_005(view: View) -> list[str]:
    """reserved bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-SYS-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-SYS-001": check_inv_sys_001,
    "INV-SYS-002": check_inv_sys_002,
    "INV-SYS-003": check_inv_sys_003,
    "INV-SYS-004": check_inv_sys_004,
    "INV-SYS-005": check_inv_sys_005,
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
        tool_name="check_sys_invariants",
        default_manifest="sys-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
