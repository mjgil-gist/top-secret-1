#!/usr/bin/env python3
"""Deterministic fixture generator for the abstract header layout.

Emits a fixed-size header image whose byte layout follows the struct declared
in schema/format.idl. Parameter values are written into the declared fields;
every byte not covered by a declared field is filled from a seed-derived
stream, so the same parameters and seed always produce the same bytes.

The generator never reads from the network and never executes input.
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

STRUCT_NAME = spec_values.HEADER_STRUCT
MARKER = spec_values.MARKER
ENTRY_PREFIX = spec_values.ENTRY_PREFIX


def keystream(seed: int, length: int) -> bytes:
    """Deterministic byte stream derived from the seed."""
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/fixture/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(struct_def: idl.Struct, params: dict) -> bytes:
    base = bytearray(keystream(int(params["seed"]), struct_def.size))

    field_map = {f.name: f for f in struct_def.fields}
    for name, value in params.items():
        f = field_map.get(name)
        if f is None or name == "seed":
            continue
        if isinstance(value, (bytes, bytearray)):
            raw = bytes(value)
        elif f.size == 1:
            raw = int(value).to_bytes(1, "big", signed=f.type_repr.startswith("i"))
        else:
            raw = int(value).to_bytes(f.size, "big", signed=f.type_repr.startswith("i"))
        if len(raw) != f.size:
            raise ValueError(f"{name}: encoded width {len(raw)} != field width {f.size}")
        base[f.offset : f.offset + f.size] = raw

    entry = field_map.get("entry")
    if entry is not None:
        raw = (ENTRY_PREFIX + hashlib.sha256(f"{params['seed']}|{params.get('unit_size')}"
                                             .encode()).digest())[: entry.size]
        base[entry.offset : entry.offset + entry.size] = raw

    marker = field_map.get("marker")
    if marker is not None:
        raw = (MARKER + b"\x00" * marker.size)[: marker.size]
        base[marker.offset : marker.offset + marker.size] = raw

    # Documented padding and reserved regions are zero-filled.
    for f in struct_def.fields:
        if f.name.startswith("pad_") or f.name.startswith("reserved"):
            base[f.offset : f.end] = b"\x00" * f.size

    checksum = field_map.get("header_checksum")
    if checksum is not None:
        body = bytes(base[checksum.end :]) + bytes(base[: checksum.offset])
        value = sum(body) & 0xFFFF
        base[checksum.offset : checksum.end] = value.to_bytes(checksum.size, "big")

    return bytes(base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="output file path")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--unit-size", type=int, required=True)
    parser.add_argument("--group-size", type=int, required=True)
    parser.add_argument("--record-size", type=int, required=True)
    parser.add_argument("--total-units", type=int, required=True)
    parser.add_argument("--identity", type=int, required=True)
    parser.add_argument("--index-lcn", type=int, default=0)
    parser.add_argument("--mirror-lcn", type=int, default=0)
    parser.add_argument("--record-code", type=int, default=-1)
    parser.add_argument("--block-code", type=int, default=-1)
    parser.add_argument("--volume-serial", type=int, default=4660)
    parser.add_argument("--journal-lcn", type=int, default=0)
    parser.add_argument("--feature-bits", type=int, default=3)
    parser.add_argument("--flags", type=int, default=0)
    parser.add_argument("--report", action="store_true", help="print a JSON summary")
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
        "unit_size": args.unit_size,
        "group_size": args.group_size,
        "record_size": args.record_size,
        "total_units": args.total_units,
        "identity": args.identity,
        "index_lcn": args.index_lcn,
        "mirror_lcn": args.mirror_lcn,
        "record_code": args.record_code,
        "block_code": args.block_code,
        "volume_serial": args.volume_serial,
        "journal_lcn": args.journal_lcn,
        "feature_bits": args.feature_bits,
        "flags": args.flags,
    }
    data = build(struct_def, params)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)

    summary = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if args.report:
        print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
