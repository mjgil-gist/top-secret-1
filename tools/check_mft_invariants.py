#!/usr/bin/env python3
"""Executable invariant checks for the mirror-table entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
MFT_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/mft-001.json).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402
from layout import View  # noqa: E402

STRUCT_NAME = "MFT_ENTRY"

PARAM_FLAGS = {
    "record_id": "--record-id",
    "flags": "--flags",
    "owner_ref": "--owner-ref",
    "base_record": "--base-record",
    "sequence": "--sequence",
    "link_count": "--link-count",
    "attr_list_offset": "--attr-list-offset",
    "state": "--state",
    "used_size": "--used-size",
}


def _enumerated(root: Path | None, field: str) -> set[int] | None:
    if root is None:
        return None
    path = root / "schema" / "enums.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data.get("enumerations", []):
        if entry.get("field") == field:
            return {int(v["raw"]) for v in entry.get("values", [])}
    return None


def check_inv_mft_001(view: View) -> list[str]:
    """entry flags belong to the enumerated value set."""
    value = view.integer("flags")
    allowed = _enumerated(view.root, "MFT_ENTRY.flags") or {0, 1, 2, 3, 4}
    if value not in allowed:
        return [f"INV-MFT-001: flags {value} is not an enumerated value"]
    return []


def check_inv_mft_002(view: View) -> list[str]:
    """entry state belongs to the enumerated value set."""
    value = view.integer("state")
    allowed = _enumerated(view.root, "MFT_ENTRY.state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-MFT-002: state {value} is not an enumerated value"]
    return []


def check_inv_mft_003(view: View) -> list[str]:
    """attribute list offset is 8-byte aligned and inside the entry envelope."""
    offset = view.integer("attr_list_offset")
    findings: list[str] = []
    if offset % 8 != 0:
        findings.append(f"INV-MFT-003: attr_list_offset {offset} is not 8-byte aligned")
    if offset + 8 > view.struct.size:
        findings.append(
            f"INV-MFT-003: attr_list_offset {offset} leaves no room inside {view.struct.size}"
        )
    return findings


def check_inv_mft_004(view: View) -> list[str]:
    """used size does not exceed the entry envelope."""
    if view.integer("used_size") > view.struct.size:
        return [f"INV-MFT-004: used_size {view.integer('used_size')} exceeds {view.struct.size}"]
    return []


CHECKS = {
    "INV-MFT-001": check_inv_mft_001,
    "INV-MFT-002": check_inv_mft_002,
    "INV-MFT-003": check_inv_mft_003,
    "INV-MFT-004": check_inv_mft_004,
}


def _load_struct(root: Path) -> idl.Struct:
    structs, errors = idl.load_schema(root)
    if errors:
        raise SystemExit("schema errors: " + "; ".join(errors))
    struct = next((s for s in structs if s.name == STRUCT_NAME), None)
    if struct is None:
        raise SystemExit(f"struct {STRUCT_NAME} not declared")
    return struct


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gen = root / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "fixture.bin"
        cmd = [sys.executable, str(gen), "--out", str(out), "--seed", str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            flag = PARAM_FLAGS.get(key)
            if flag is not None:
                cmd += [flag, str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(f"generator failed: {proc.stderr.strip()}")
        return out.read_bytes()


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for ident, fn in CHECKS.items():
        if only and ident != only:
            continue
        try:
            results[ident] = fn(view)
        except (KeyError, ValueError) as exc:
            results[ident] = [f"{ident}: {exc}"]
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--input")
    parser.add_argument("--manifest")
    parser.add_argument("--only")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not args.input and not args.manifest:
        args.manifest = str(root / "corpus" / "manifests" / "mft-001.json")

    struct = _load_struct(root)
    data = Path(args.input).read_bytes() if args.input else _reproduce(
        root, Path(args.manifest) if Path(args.manifest).is_absolute() else root / args.manifest
    )
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(View(struct, data, root=root), args.only)
    if not results:
        print(f"FAIL no invariant matched {args.only!r}")
        return 1
    failed = 0
    for ident, findings in sorted(results.items()):
        if findings:
            failed += 1
            for item in findings:
                print(f"FAIL {item}")
        else:
            print(f"ok {ident}")
    if failed:
        print(f"check_mft_invariants: {failed} failing invariant(s)")
        return 1
    print("check_mft_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
