#!/usr/bin/env python3
"""Deterministic fixture generator for the abstract volume-info layout.

Emits one fixed-size VOLUME_INFO image laid out per schema/format.idl. The
signature field is the shared spec constant; other declared fields take the
supplied parameters; uncovered bytes come from a seed-derived stream.
No network, no execution of input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402
import spec_values  # noqa: E402

STRUCT_NAME = "VOLUME_INFO"


def keystream(seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/vol/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(struct_def: idl.Struct, params: dict) -> bytes:
    base = bytearray(keystream(int(params["seed"]), struct_def.size))
    field_map = {f.name: f for f in struct_def.fields}
    signature = field_map.get("signature")
    if signature is not None:
        raw = (spec_values.VOLUME_MARKER + b"\x00" * signature.size)[: signature.size]
        base[signature.offset : signature.offset + signature.size] = raw
    for name, value in params.items():
        if name == "seed":
            continue
        f = field_map.get(name)
        if f is None or name == "signature":
            continue
        raw = int(value).to_bytes(f.size, "big", signed=f.type_repr.startswith("i"))
        if len(raw) != f.size:
            raise ValueError(f"{name}: encoded width {len(raw)} != field width {f.size}")
        base[f.offset : f.offset + f.size] = raw
    # Declared padding and reserved regions are zero-filled.
    for f in struct_def.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            base[f.offset : f.end] = b"\x00" * f.size
    return bytes(base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--sector-size", type=int, required=True)
    parser.add_argument("--sectors-per-unit", type=int, required=True)
    parser.add_argument("--flags", type=int, required=True)
    parser.add_argument("--unit-count", type=int, required=True)
    parser.add_argument("--record-offset", type=int, required=True)
    parser.add_argument("--state", type=int, required=True)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args(argv)

    structs, errors = idl.load_schema(ROOT)
    if errors:
        for err in errors:
            print(f"FAIL {err}", file=sys.stderr)
        return 1
    struct_def = next((s for s in structs if s.name == STRUCT_NAME), None)
    if struct_def is None:
        print(f"FAIL struct {STRUCT_NAME} not found in schema", file=sys.stderr)
        return 1

    params = {
        "seed": args.seed,
        "sector_size": args.sector_size,
        "sectors_per_unit": args.sectors_per_unit,
        "flags": args.flags,
        "unit_count": args.unit_count,
        "record_offset": args.record_offset,
        "state": args.state,
    }
    data = build(struct_def, params)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    if args.report:
        print(json.dumps({"size": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                         sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
