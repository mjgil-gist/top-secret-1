#!/usr/bin/env python3
"""Executable invariant checks for the run-entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
RUN_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/run-001.json).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402



def check_inv_run_001(view: View) -> list[str]:
    """run kind belongs to the enumerated value set."""
    kind = view.integer("run_kind")
    allowed = enumerated(view.root, "RUN_ENTRY.run_kind")
    if allowed is None:
        allowed = {0, 1, 2}
    if kind not in allowed:
        return [f"INV-RUN-001: run_kind {kind} is not an enumerated value"]
    return []


def check_inv_run_002(view: View) -> list[str]:
    """run length is non-zero."""
    if view.integer("run_length") == 0:
        return ["INV-RUN-002: run_length must be non-zero"]
    return []


def check_inv_run_003(view: View) -> list[str]:
    """run state belongs to the enumerated value set."""
    state = view.integer("state")
    allowed = enumerated(view.root, "RUN_ENTRY.state")
    if allowed is None:
        allowed = {0, 1, 2}
    if state not in allowed:
        return [f"INV-RUN-003: state {state} is not an enumerated value"]
    return []


def check_inv_run_004(view: View) -> list[str]:
    """cluster count never exceeds the declared run length."""
    if view.integer("cluster_count") > view.integer("run_length"):
        return ["INV-RUN-004: cluster_count exceeds run_length"]
    return []


def check_inv_run_005(view: View) -> list[str]:
    """padding bytes are zero-filled"""
    findings: list[str] = []
    for f in view.struct.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            if any(view.raw(f.name)):
                findings.append(f"INV-RUN-005: {f.name} is not zero-filled")
    return findings


CHECKS = {
    "INV-RUN-001": check_inv_run_001,
    "INV-RUN-002": check_inv_run_002,
    "INV-RUN-003": check_inv_run_003,
    "INV-RUN-004": check_inv_run_004,
    "INV-RUN-005": check_inv_run_005,
}


from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "RUN_ENTRY"
PARAM_FLAGS = {
    "run_kind": "--run-kind",
    "run_length": "--run-length",
    "data_lcn": "--data-lcn",
    "state": "--state",
    "cluster_count": "--cluster-count",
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
        tool_name="check_run_invariants",
        default_manifest="run-001.json",
    )


if __name__ == "__main__":
    raise SystemExit(main())
