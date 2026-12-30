#!/usr/bin/env python3
"""Executable invariant checks for the record area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
RECORD image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/rec-001.json).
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

STRUCT_NAME = "RECORD"

PARAM_FLAGS = {
    "record_type": "--record-type",
    "flags": "--flags",
    "attr_offset": "--attr-offset",
    "sequence": "--sequence",
    "timestamp": "--timestamp",
    "payload_size": "--payload-size",
    "payload_checksum": "--payload-checksum",
    "owner_ref": "--owner-ref",
    "state": "--state",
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


def check_inv_rec_001(view: View) -> list[str]:
    """record type belongs to the enumerated value set."""
    value = view.integer("record_type")
    allowed = _enumerated(view.root, "RECORD.record_type") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-REC-001: record_type {value} is not an enumerated value"]
    return []


def check_inv_rec_002(view: View) -> list[str]:
    """record payload size is non-zero."""
    if view.integer("payload_size") == 0:
        return ["INV-REC-002: payload_size must be non-zero"]
    return []


def check_inv_rec_003(view: View) -> list[str]:
    """record state belongs to the enumerated value set."""
    value = view.integer("state")
    allowed = _enumerated(view.root, "RECORD.state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-REC-003: state {value} is not an enumerated value"]
    return []


def check_inv_rec_004(view: View) -> list[str]:
    """attribute offset stays inside the declared record capacity."""
    offset = view.integer("attr_offset")
    if offset + 2 > view.struct.size:
        return [f"INV-REC-004: attr_offset {offset} exceeds record size {view.struct.size}"]
    return []


CHECKS = {
    "INV-REC-001": check_inv_rec_001,
    "INV-REC-002": check_inv_rec_002,
    "INV-REC-003": check_inv_rec_003,
    "INV-REC-004": check_inv_rec_004,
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
        args.manifest = str(root / "corpus" / "manifests" / "rec-001.json")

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
        print(f"check_record_invariants: {failed} failing invariant(s)")
        return 1
    print("check_record_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
