#!/usr/bin/env python3
"""Executable invariant checks for the log-frame area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
LOG_FRAME image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/log-001.json).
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

STRUCT_NAME = "LOG_FRAME"
PARAM_FLAGS = {
    "lsn": "--lsn",
    "frame_kind": "--frame-kind",
    "payload_len": "--payload-len",
    "flags": "--flags",
}


def check_inv_log_001(view: View) -> list[str]:
    """frame kind belongs to the enumerated value set."""
    value = view.integer("frame_kind")
    allowed = enumerated(view.root, "LOG_FRAME.frame_kind") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-LOG-001: frame_kind {value} is not an enumerated value"]
    return []


def check_inv_log_002(view: View) -> list[str]:
    """frame flags belong to the enumerated value set."""
    value = view.integer("flags")
    allowed = enumerated(view.root, "LOG_FRAME.flags") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-LOG-002: flags {value} is not an enumerated value"]
    return []


def check_inv_log_003(view: View) -> list[str]:
    """declared payload length is non-zero and fits the frame payload window."""
    length = view.integer("payload_len")
    if length == 0:
        return ["INV-LOG-003: payload_len must be non-zero"]
    window = view.unit_limit
    if window is not None and length > window:
        return [f"INV-LOG-003: payload_len {length} exceeds window {window}"]
    return []


def check_inv_log_004(view: View) -> list[str]:
    """log sequence number is non-zero."""
    if view.integer("lsn") == 0:
        return ["INV-LOG-004: lsn must be non-zero"]
    return []


def check_inv_log_005(view: View) -> list[str]:
    """reserved bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-LOG-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-LOG-001": check_inv_log_001,
    "INV-LOG-002": check_inv_log_002,
    "INV-LOG-003": check_inv_log_003,
    "INV-LOG-004": check_inv_log_004,
    "INV-LOG-005": check_inv_log_005,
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
        tool_name="check_log_invariants",
        default_manifest="log-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
