#!/usr/bin/env python3
"""Deterministic fixture generator for the MFT record header grammar.

Emits one 1024-byte, two-sector record image whose first 48 bytes follow the
MFT_RECORD_HEADER struct in schema/format.idl. After the declared fields are
written, an update sequence array is laid out at usa_offset and the standard
fixup is applied: each sector tail is replaced by the update sequence number
and the original tail value is saved in the array.

Same parameters and seed always produce the same bytes. No network, no
execution of input.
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

STRUCT_NAME = "MFT_RECORD_HEADER"
RECORD_SIZE = 1024
RECORD_SIGNATURE = b"FILE"


def keystream(seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/mft-rec/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(struct_def: idl.Struct, params: dict) -> bytes:
    base = bytearray(keystream(int(params["seed"]), RECORD_SIZE))
    field_map = {f.name: f for f in struct_def.fields}
    signature = field_map.get("record_signature")
    if signature is not None:
        base[signature.offset : signature.end] = RECORD_SIGNATURE
    for name, value in params.items():
        if name in ("seed", "record_signature"):
            continue
        f = field_map.get(name)
        if f is None:
            continue
        raw = int(value).to_bytes(f.size, "big", signed=f.type_repr.startswith("i"))
        if len(raw) != f.size:
            raise ValueError(f"{name}: encoded width {len(raw)} != field width {f.size}")
        base[f.offset : f.end] = raw
    for f in struct_def.fields:
        if f.name.startswith("pad") or f.name.startswith("reserved"):
            base[f.offset : f.end] = b"\x00" * f.size

    usa_offset = int(params["usa_offset"])
    usa_count = int(params["usa_count"])
    usn = int(params.get("update_sequence", 0x1234))
    sector_count = len(base) // fixup.SECTOR_SIZE
    if usa_count != sector_count + 1:
        raise ValueError(f"usa_count {usa_count} must equal {sector_count} + 1")
    if usa_offset + 2 * usa_count > len(base):
        raise ValueError("update sequence array overruns the record")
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
    parser.add_argument("--sequence-number", type=int, required=True)
    parser.add_argument("--hard-link-count", type=int, required=True)
    parser.add_argument("--first-attr-offset", type=int, required=True)
    parser.add_argument("--flags", type=int, required=True)
    parser.add_argument("--used-size", type=int, required=True)
    parser.add_argument("--alloc-size", type=int, required=True)
    parser.add_argument("--base-record", type=int, required=True)
    parser.add_argument("--next-attr-id", type=int, required=True)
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

    params = {
        "seed": args.seed,
        "usa_offset": args.usa_offset,
        "usa_count": args.usa_count,
        "lsn": args.lsn,
        "sequence_number": args.sequence_number,
        "hard_link_count": args.hard_link_count,
        "first_attr_offset": args.first_attr_offset,
        "flags": args.flags,
        "used_size": args.used_size,
        "alloc_size": args.alloc_size,
        "base_record": args.base_record,
        "next_attr_id": args.next_attr_id,
        "update_sequence": args.update_sequence,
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
