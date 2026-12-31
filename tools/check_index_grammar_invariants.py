#!/usr/bin/env python3
"""Executable invariant checks for the index entry and allocation block grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Reproduces the
pinned fixtures (ientry-001.json, iblock-001.json) and runs the checks
applicable to each struct.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import run_all as _runner_run_all  # noqa: E402

import fixup  # noqa: E402
import idl  # noqa: E402
from layout import View  # noqa: E402
from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

ENTRY_STRUCT = "INDEX_ENTRY"
BLOCK_STRUCT = "INDEX_ALLOCATION_HEADER"
BLOCK_SIGNATURE = b"INDX"
PARAM_FLAGS = {
    "file_reference": "--file-reference",
    "entry_length": "--entry-length",
    "stream_length": "--stream-length",
    "key_length": "--key-length",
    "flags": "--flags",
    "usa_offset": "--usa-offset",
    "usa_count": "--usa-count",
    "lsn": "--lsn",
    "vcn": "--vcn",
    "update_sequence": "--update-sequence",
}


def check_inv_idx_005(view: View) -> list[str]:
    """index entry flags belong to the enumerated value set."""
    if view.struct.name != ENTRY_STRUCT:
        return []
    value = view.integer("flags")
    allowed = enumerated(view.root, "INDEX_ENTRY.flags") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-IDX-005: flags {value} is not an enumerated value"]
    return []


def check_inv_idx_006(view: View) -> list[str]:
    """index entry length covers the fixed entry and stream length covers the key."""
    if view.struct.name != ENTRY_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("entry_length") < view.struct.size:
        findings.append(
            f"INV-IDX-006: entry_length {view.integer('entry_length')} is smaller than "
            f"the {view.struct.size}-byte entry"
        )
    if view.integer("stream_length") < view.integer("key_length"):
        findings.append(
            f"INV-IDX-006: stream_length {view.integer('stream_length')} < "
            f"key_length {view.integer('key_length')}"
        )
    return findings


def check_inv_idx_007(view: View) -> list[str]:
    """index allocation block signature matches the fixed index block marker."""
    if view.struct.name != BLOCK_STRUCT:
        return []
    if view.raw("block_signature") != BLOCK_SIGNATURE:
        return ["INV-IDX-007: index block signature does not match the expected marker"]
    return []


def check_inv_idx_008(view: View) -> list[str]:
    """index allocation block update sequence array verifies across its sectors."""
    if view.struct.name != BLOCK_STRUCT:
        return []
    try:
        fixup.verify(view.data, view.integer("usa_offset"), view.integer("usa_count"))
    except fixup.FixupError as exc:
        return [f"INV-IDX-008: {exc}"]
    return []


def check_inv_idx_009(view: View) -> list[str]:
    """index allocation array sits after the block header and fits the block."""
    if view.struct.name != BLOCK_STRUCT:
        return []
    offset = view.integer("usa_offset")
    count = view.integer("usa_count")
    if offset < view.struct.size or offset + 2 * count > len(view.data):
        return [
            f"INV-IDX-009: update sequence array at {offset} with {count} entries does not "
            f"sit inside the block after the {view.struct.size}-byte header"
        ]
    return []


CHECKS = {
    "INV-IDX-005": check_inv_idx_005,
    "INV-IDX-006": check_inv_idx_006,
    "INV-IDX-007": check_inv_idx_007,
    "INV-IDX-008": check_inv_idx_008,
    "INV-IDX-009": check_inv_idx_009,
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
    for struct_name, manifest in ((ENTRY_STRUCT, "ientry-001.json"),
                                  (BLOCK_STRUCT, "iblock-001.json")):
        struct = by_name.get(struct_name)
        if struct is None:
            print(f"FAIL struct {struct_name} not declared")
            failed += 1
            continue
        data = reproduce(root, root / "corpus" / "manifests" / manifest, PARAM_FLAGS)
        if len(data) != struct.size and not (len(data) >= struct.size
                                             and len(data) % 512 == 0):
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
        print(f"check_index_grammar_invariants: {failed} failing invariant(s)")
        return 1
    print("check_index_grammar_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
