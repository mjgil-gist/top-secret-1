#!/usr/bin/env python3
"""Executable invariant checks for the LOG_RECORD_PAYLOAD grammar."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import run_all as _runner_run_all  # noqa: E402

import idl  # noqa: E402
from layout import View  # noqa: E402
from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

STRUCT_NAME = "LOG_RECORD_PAYLOAD"
MANIFEST = "logrec-001.json"
PARAM_FLAGS: dict[str, str] = {}


def check_inv_log_001(view: View) -> list[str]:
    """payload op_kind belongs to the enumerated value set."""
    if view.struct.name != STRUCT_NAME:
        return []
    value = view.integer("op_kind")
    allowed = enumerated(view.root, "LOG_RECORD_PAYLOAD.op_kind") or {0, 1}
    if value not in allowed:
        return [f"INV-LOG-001: op_kind {value} is not an enumerated value"]
    return []


def check_inv_log_002(view: View) -> list[str]:
    """payload length does not exceed the target range length."""
    if view.struct.name != STRUCT_NAME:
        return []
    if view.integer("payload_length") > view.integer("target_range_length"):
        return [
            f"INV-LOG-002: payload_length {view.integer('payload_length')} exceeds "
            f"target_range_length {view.integer('target_range_length')}"
        ]
    return []


def check_inv_log_003(view: View) -> list[str]:
    """transaction id is non-zero and reserved bytes are zero-filled."""
    if view.struct.name != STRUCT_NAME:
        return []
    findings: list[str] = []
    if view.integer("transaction_id") == 0:
        findings.append("INV-LOG-003: transaction_id must be non-zero")
    if any(view.raw("reserved")):
        findings.append("INV-LOG-003: reserved bytes are not zero-filled")
    return findings


CHECKS = {
    "INV-LOG-001": check_inv_log_001,
    "INV-LOG-002": check_inv_log_002,
    "INV-LOG-003": check_inv_log_003,
}


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    return reproduce(root, manifest_path, PARAM_FLAGS)


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    return _runner_run_all(view, CHECKS, only)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    structs, errors = idl.load_schema(root)
    if errors:
        print("FAIL " + "; ".join(errors))
        return 1
    struct = next((s for s in structs if s.name == STRUCT_NAME), None)
    if struct is None:
        print(f"FAIL struct {STRUCT_NAME} not declared")
        return 1
    data = reproduce(root, root / "corpus" / "manifests" / MANIFEST, PARAM_FLAGS)
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(View(struct, data, root=root), CHECKS)
    bad = {k: v for k, v in results.items() if v}
    for ident, findings in sorted(bad.items()):
        for item in findings:
            print(f"FAIL {item}")
    if bad:
        print(f"check_log_record_invariants: {len(bad)} failing invariant(s)")
        return 1
    print("check_log_record_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
