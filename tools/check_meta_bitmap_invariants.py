#!/usr/bin/env python3
"""Executable invariant checks for the BITMAP and MFT_META_LAYOUT grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Reproduces the
pinned fixtures (bitmap-001.json, metas-001.json) and runs the checks
applicable to each struct.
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

BITMAP_STRUCT = "BITMAP"
META_STRUCT = "MFT_META_LAYOUT"
PARAM_FLAGS = {
    "cluster_count": "--cluster-count",
    "flags": "--flags",
    "meta_index": "--meta-index",
    "record_size": "--record-size",
    "cluster_size": "--cluster-size",
}


def check_inv_vol_006(view: View) -> list[str]:
    """bitmap flags belong to the enumerated value set."""
    if view.struct.name != BITMAP_STRUCT:
        return []
    value = view.integer("flags")
    allowed = enumerated(view.root, "BITMAP.flags") or {0, 1}
    if value not in allowed:
        return [f"INV-VOL-006: bitmap flags {value} is not an enumerated value"]
    return []


def check_inv_vol_007(view: View) -> list[str]:
    """bitmap cluster count is non-zero and reserved bytes are zero-filled."""
    if view.struct.name != BITMAP_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("cluster_count") == 0:
        findings.append("INV-VOL-007: cluster_count must be non-zero")
    if any(view.raw("reserved")):
        findings.append("INV-VOL-007: reserved bytes are not zero-filled")
    return findings


def check_inv_mft_011(view: View) -> list[str]:
    """metafile index belongs to the enumerated metafile set."""
    if view.struct.name != META_STRUCT:
        return []
    value = view.integer("meta_index")
    allowed = enumerated(view.root, "MFT_META_LAYOUT.meta_index") or set(range(0, 15))
    if value not in allowed:
        return [f"INV-MFT-011: meta_index {value} is not an enumerated value"]
    return []


def check_inv_mft_012(view: View) -> list[str]:
    """metafile record and cluster sizes are power-of-two and 8-byte aligned."""
    if view.struct.name != META_STRUCT:
        return []
    findings: list[str] = []
    for field in ("record_size", "cluster_size"):
        size = view.integer(field)
        if size <= 0 or (size & (size - 1)) != 0:
            findings.append(f"INV-MFT-012: {field} {size} is not a power of two")
        elif size % 8 != 0:
            findings.append(f"INV-MFT-012: {field} {size} is not 8-byte aligned")
    return findings


def check_inv_mft_013(view: View) -> list[str]:
    """metafile flags belong to the enumerated value set."""
    if view.struct.name != META_STRUCT:
        return []
    value = view.integer("flags")
    allowed = enumerated(view.root, "MFT_META_LAYOUT.flags") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-MFT-013: flags {value} is not an enumerated value"]
    return []


CHECKS = {
    "INV-VOL-006": check_inv_vol_006,
    "INV-VOL-007": check_inv_vol_007,
    "INV-MFT-011": check_inv_mft_011,
    "INV-MFT-012": check_inv_mft_012,
    "INV-MFT-013": check_inv_mft_013,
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
    by_name = {s.name: s for s in structs}
    failed = 0
    for struct_name, manifest in ((BITMAP_STRUCT, "bitmap-001.json"),
                                  (META_STRUCT, "metas-001.json")):
        struct = by_name.get(struct_name)
        if struct is None:
            print(f"FAIL struct {struct_name} not declared")
            failed += 1
            continue
        data = reproduce(root, root / "corpus" / "manifests" / manifest, PARAM_FLAGS)
        if len(data) != struct.size:
            print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
            failed += 1
            continue
        results = run_all(View(struct, data, root=root), CHECKS)
        bad = {k: v for k, v in results.items() if v}
        if bad:
            failed += len(bad)
            for ident, findings in sorted(bad.items()):
                for item in findings:
                    print(f"FAIL {item}")
        else:
            print(f"ok {struct_name}")
    if failed:
        print(f"check_meta_bitmap_invariants: {failed} failing invariant(s)")
        return 1
    print("check_meta_bitmap_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
