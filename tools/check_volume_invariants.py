#!/usr/bin/env python3
"""Executable invariant checks for the volume-info area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
VOLUME_INFO image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/vol-001.json).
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
import spec_values  # noqa: E402
from layout import View  # noqa: E402

STRUCT_NAME = "VOLUME_INFO"

PARAM_FLAGS = {
    "sector_size": "--sector-size",
    "sectors_per_unit": "--sectors-per-unit",
    "flags": "--flags",
    "unit_count": "--unit-count",
    "record_offset": "--record-offset",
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


def check_inv_vol_001(view: View) -> list[str]:
    """volume signature matches expected marker."""
    actual = view.raw("signature")
    expected = (spec_values.VOLUME_MARKER + b"\x00" * len(actual))[: len(actual)]
    if actual != expected:
        return ["INV-VOL-001: volume signature does not match expected marker"]
    return []


def check_inv_vol_002(view: View) -> list[str]:
    """sector size is a power of two."""
    size = view.integer("sector_size")
    if size <= 0 or (size & (size - 1)) != 0:
        return [f"INV-VOL-002: sector_size {size} is not a power of two"]
    return []


def check_inv_vol_003(view: View) -> list[str]:
    """logical unit size is a power of two within the declared maximum."""
    sector = view.integer("sector_size")
    per_unit = view.integer("sectors_per_unit")
    unit = sector * per_unit
    findings: list[str] = []
    if unit <= 0 or (unit & (unit - 1)) != 0:
        findings.append(f"INV-VOL-003: logical unit size {unit} is not a power of two")
    if unit > spec_values.MAX_UNIT_SIZE:
        findings.append(
            f"INV-VOL-003: logical unit size {unit} exceeds maximum {spec_values.MAX_UNIT_SIZE}"
        )
    return findings


def check_inv_vol_004(view: View) -> list[str]:
    """volume state belongs to the enumerated value set."""
    state = view.integer("state")
    allowed = _enumerated(view.root, "VOLUME_INFO.state") or {0, 1, 2}
    if state not in allowed:
        return [f"INV-VOL-004: state {state} is not an enumerated value"]
    return []


CHECKS = {
    "INV-VOL-001": check_inv_vol_001,
    "INV-VOL-002": check_inv_vol_002,
    "INV-VOL-003": check_inv_vol_003,
    "INV-VOL-004": check_inv_vol_004,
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
        args.manifest = str(root / "corpus" / "manifests" / "vol-001.json")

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
        print(f"check_volume_invariants: {failed} failing invariant(s)")
        return 1
    print("check_volume_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
