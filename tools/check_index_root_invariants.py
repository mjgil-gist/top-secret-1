#!/usr/bin/env python3
"""Executable invariant checks for the INDEX_ROOT grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Reproduces the
pinned fixture iroot-001.json and runs the INDEX_ROOT checks.
"""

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

STRUCT_NAME = "INDEX_ROOT"
PARAM_FLAGS = {
    "attr_type": "--attr-type",
    "collation_rule": "--collation-rule",
    "index_entry_size": "--index-entry-size",
    "clusters_per_index_record": "--clusters-per-index-record",
}


def check_inv_idx_010(view: View) -> list[str]:
    """index root attr_type belongs to the attribute type value set."""
    value = view.integer("attr_type")
    allowed = enumerated(view.root, "ATTRIBUTE_HEADER.attr_type") or set(range(16, 257, 16))
    if value not in allowed:
        return [f"INV-IDX-010: attr_type {value} is not an enumerated attribute type"]
    return []


def check_inv_idx_011(view: View) -> list[str]:
    """index entry size is a power of two of at least the index entry width."""
    size = view.integer("index_entry_size")
    if size < view.struct.size or (size & (size - 1)) != 0:
        return [f"INV-IDX-011: index_entry_size {size} is not a power of two >= 16"]
    return []


def check_inv_idx_012(view: View) -> list[str]:
    """collation rule belongs to the enumerated value set."""
    value = view.integer("collation_rule")
    allowed = enumerated(view.root, "INDEX_ROOT.collation_rule") or {1, 2, 3}
    if value not in allowed:
        return [f"INV-IDX-012: collation_rule {value} is not an enumerated value"]
    return []


def check_inv_idx_013(view: View) -> list[str]:
    """clusters per index record is non-zero and reserved bytes are zero-filled."""
    findings: list[str] = []
    if view.integer("clusters_per_index_record") == 0:
        findings.append("INV-IDX-013: clusters_per_index_record must be non-zero")
    if any(view.raw("reserved")):
        findings.append("INV-IDX-013: reserved bytes are not zero-filled")
    return findings


CHECKS = {
    "INV-IDX-010": check_inv_idx_010,
    "INV-IDX-011": check_inv_idx_011,
    "INV-IDX-012": check_inv_idx_012,
    "INV-IDX-013": check_inv_idx_013,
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
    data = reproduce(root, root / "corpus" / "manifests" / "iroot-001.json", PARAM_FLAGS)
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(View(struct, data, root=root), CHECKS)
    bad = {k: v for k, v in results.items() if v}
    for ident, findings in sorted(bad.items()):
        for item in findings:
            print(f"FAIL {item}")
    if bad:
        print(f"check_index_root_invariants: {len(bad)} failing invariant(s)")
        return 1
    print("check_index_root_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
