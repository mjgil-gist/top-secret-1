#!/usr/bin/env python3
"""Deterministic fixture generator for the FILE_NAME_ATTRIBUTE grammar.

Emits one 66-byte FILE_NAME_ATTRIBUTE image laid out per schema/format.idl.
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

STRUCT_NAME = "FILE_NAME_ATTRIBUTE"


def keystream(seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/fname/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(struct_def: idl.Struct, params: dict) -> bytes:
    base = bytearray(keystream(int(params["seed"]), struct_def.size))
    field_map = {f.name: f for f in struct_def.fields}
    for name, value in params.items():
        if name == "seed":
            continue
        f = field_map.get(name)
        if f is None:
            continue
        raw = int(value).to_bytes(f.size, "big", signed=f.type_repr.startswith("i"))
        base[f.offset : f.end] = raw
    return bytes(base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--parent-directory-ref", type=int, required=True)
    parser.add_argument("--create-time", type=int, required=True)
    parser.add_argument("--modify-time", type=int, required=True)
    parser.add_argument("--mft-modify-time", type=int, required=True)
    parser.add_argument("--read-time", type=int, required=True)
    parser.add_argument("--allocated-size", type=int, required=True)
    parser.add_argument("--real-size", type=int, required=True)
    parser.add_argument("--flags", type=int, required=True)
    parser.add_argument("--reparse-value", type=int, required=True)
    parser.add_argument("--name-length", type=int, required=True)
    parser.add_argument("--name-namespace", type=int, required=True)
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
    data = build(struct_def, {
        "seed": args.seed,
        "parent_directory_ref": args.parent_directory_ref,
        "create_time": args.create_time,
        "modify_time": args.modify_time,
        "mft_modify_time": args.mft_modify_time,
        "read_time": args.read_time,
        "allocated_size": args.allocated_size,
        "real_size": args.real_size,
        "flags": args.flags,
        "reparse_value": args.reparse_value,
        "name_length": args.name_length,
        "name_namespace": args.name_namespace,
    })
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    if args.report:
        print(json.dumps({"size": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                         sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
