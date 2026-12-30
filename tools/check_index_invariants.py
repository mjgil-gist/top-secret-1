#!/usr/bin/env python3
"""Executable invariant checks for the index-entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
IDX_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/idx-001.json).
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

STRUCT_NAME = "IDX_ENTRY"

PARAM_FLAGS = {
    "lcn_start": "--lcn-start",
    "length_units": "--length-units",
    "flags": "--flags",
    "run_offset": "--run-offset",
    "identity": "--identity",
}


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


CHECKS = {
    "INV-IDX-001": check_inv_idx_001,
    "INV-IDX-002": check_inv_idx_002,
    "INV-IDX-003": check_inv_idx_003,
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


def _view(root: Path, struct: idl.Struct, data: bytes) -> View:
    return View(struct, data, root=root)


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
        args.manifest = str(root / "corpus" / "manifests" / "idx-001.json")

    struct = _load_struct(root)
    data = Path(args.input).read_bytes() if args.input else _reproduce(
        root, Path(args.manifest) if Path(args.manifest).is_absolute() else root / args.manifest
    )
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(_view(root, struct, data), args.only)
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
        print(f"check_index_invariants: {failed} failing invariant(s)")
        return 1
    print("check_index_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
