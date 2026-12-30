#!/usr/bin/env python3
"""Executable invariant checks for the header area.

Each function is keyed by a stable invariant identifier from
invariants/registry.tsv and returns a list of human-readable findings (empty
means satisfied). The module can check a raw header image file, or reproduce
the pinned fixture from a manifest and check that.

Usage:
    python3 tools/check_header_invariants.py --manifest corpus/manifests/hdr-001.json
    python3 tools/check_header_invariants.py --input /path/to/header.bin
    python3 tools/check_header_invariants.py --manifest ... --only INV-HDR-002
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402
import spec_values  # noqa: E402

INT_FORMATS = {1: ("b", "B"), 2: ("h", "H"), 4: ("i", "I"), 8: ("q", "Q")}


class View:
    """Byte view of one struct instance with field accessors."""

    def __init__(self, struct: idl.Struct, data: bytes) -> None:
        self.struct = struct
        self.data = data

    def raw(self, name: str) -> bytes:
        f = self.struct.field_named(name)
        if f is None:
            raise KeyError(f"schema: struct {self.struct.name} has no field {name}")
        if f.end > len(self.data):
            raise ValueError(f"data too short for {self.struct.name}.{name}")
        return self.data[f.offset : f.end]

    def integer(self, name: str) -> int:
        f = self.struct.field_named(name)
        if f is None:
            raise KeyError(f"schema: struct {self.struct.name} has no field {name}")
        raw = self.raw(name)
        signed, unsigned = INT_FORMATS[f.size]
        fmt = signed if f.type_repr.startswith("i") else unsigned
        return int.from_bytes(raw, "big", signed=(fmt == signed))


def check_inv_hdr_001(view: View) -> list[str]:
    """header signature matches expected marker."""
    actual = view.raw("marker")
    expected = (spec_values.MARKER + b"\x00" * len(actual))[: len(actual)]
    if actual != expected:
        return ["INV-HDR-001: header marker does not match expected signature"]
    return []


def check_inv_hdr_002(view: View) -> list[str]:
    """unit size is a power of two and >= group size."""
    findings: list[str] = []
    unit_size = view.integer("unit_size")
    group_size = view.integer("group_size")
    if unit_size <= 0 or (unit_size & (unit_size - 1)) != 0:
        findings.append(f"INV-HDR-002: unit_size {unit_size} is not a power of two")
    if group_size <= 0:
        findings.append("INV-HDR-002: group_size must be positive")
    elif unit_size < group_size:
        findings.append(f"INV-HDR-002: unit_size {unit_size} < group_size {group_size}")
    return findings


CHECKS = {
    "INV-HDR-001": check_inv_hdr_001,
    "INV-HDR-002": check_inv_hdr_002,
}


def _load_struct(root: Path) -> idl.Struct:
    structs, errors = idl.load_schema(root)
    if errors:
        raise SystemExit("schema errors: " + "; ".join(errors))
    struct = next((s for s in structs if s.name == spec_values.HEADER_STRUCT), None)
    if struct is None:
        raise SystemExit(f"struct {spec_values.HEADER_STRUCT} not declared")
    return struct


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    import subprocess

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gen = root / manifest["generator"]["path"]
    with __import__("tempfile").TemporaryDirectory() as tmp:
        out = Path(tmp) / "fixture.bin"
        cmd = [sys.executable, str(gen), "--out", str(out), "--seed", str(manifest["seed"])]
        flags = {
            "unit_size": "--unit-size",
            "group_size": "--group-size",
            "record_size": "--record-size",
            "total_units": "--total-units",
            "identity": "--identity",
            "index_lcn": "--index-lcn",
            "mirror_lcn": "--mirror-lcn",
            "record_code": "--record-code",
            "block_code": "--block-code",
        }
        for key, value in sorted(manifest["parameters"].items()):
            if key in flags:
                cmd += [flags[key], str(value)]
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
    parser.add_argument("--input", help="raw header image to check")
    parser.add_argument("--manifest", help="reproduce the fixture pinned by this manifest")
    parser.add_argument("--only", help="check a single invariant id")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not args.input and not args.manifest:
        args.manifest = str(root / "corpus" / "manifests" / "hdr-001.json")

    struct = _load_struct(root)
    if args.input:
        data = Path(args.input).read_bytes()
    else:
        data = _reproduce(root, root / args.manifest if not Path(args.manifest).is_absolute()
                          else Path(args.manifest))
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1

    view = View(struct, data)
    results = run_all(view, args.only)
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
        print(f"check_header_invariants: {failed} failing invariant(s)")
        return 1
    print("check_header_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
