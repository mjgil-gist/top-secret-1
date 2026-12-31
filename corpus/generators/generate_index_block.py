#!/usr/bin/env python3
"""Deterministic fixture generator for the INDEX_ALLOCATION_HEADER grammar.

Emits one 512-byte (one sector) index allocation block whose first 24 bytes
follow INDEX_ALLOCATION_HEADER and which carries a valid update sequence
array (fixup) at usa_offset.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fixup  # noqa: E402
import idl  # noqa: E402

STRUCT_NAME = "INDEX_ALLOCATION_HEADER"
BLOCK_SIZE = 512
BLOCK_SIGNATURE = b"INDX"


def keystream(seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/idx-block/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(struct_def: idl.Struct, params: dict) -> bytes:
    base = bytearray(keystream(int(params["seed"]), BLOCK_SIZE))
    field_map = {f.name: f for f in struct_def.fields}
    sig = field_map.get("block_signature")
    if sig is not None:
        base[sig.offset : sig.end] = BLOCK_SIGNATURE
    for name, value in params.items():
        if name in ("seed", "block_signature"):
            continue
        f = field_map.get(name)
        if f is None:
            continue
        raw = int(value).to_bytes(f.size, "big", signed=f.type_repr.startswith("i"))
        base[f.offset : f.end] = raw
    usa_offset = int(params["usa_offset"])
    usa_count = int(params["usa_count"])
    usn = int(params.get("update_sequence", 0x1234))
    sector_count = BLOCK_SIZE // fixup.SECTOR_SIZE
    if usa_count != sector_count + 1:
        raise ValueError(f"usa_count {usa_count} must equal {sector_count} + 1")
    if usa_offset < struct_def.size or usa_offset + 2 * usa_count > BLOCK_SIZE:
        raise ValueError("update sequence array must sit after the block header and fit")
    base[usa_offset : usa_offset + 2] = usn.to_bytes(2, "little")
    for index in range(1, usa_count):
        tail = index * fixup.SECTOR_SIZE - 2
        saved = bytes(base[tail : tail + 2])
        base[usa_offset + 2 * index : usa_offset + 2 * index + 2] = saved
        base[tail : tail + 2] = usn.to_bytes(2, "little")
    return bytes(base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--usa-offset", type=int, required=True)
    parser.add_argument("--usa-count", type=int, required=True)
    parser.add_argument("--lsn", type=int, required=True)
    parser.add_argument("--vcn", type=int, required=True)
    parser.add_argument("--update-sequence", type=int, default=0x1234)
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
        "usa_offset": args.usa_offset,
        "usa_count": args.usa_count,
        "lsn": args.lsn,
        "vcn": args.vcn,
        "update_sequence": args.update_sequence,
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
