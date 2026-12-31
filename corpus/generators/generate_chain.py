#!/usr/bin/env python3
"""Deterministic cross-structure chain fixture generator.

Builds one 1024-byte record that contains the whole chain:

    MFT_RECORD_HEADER (48 bytes) + update sequence array (6 bytes)
    -> ATTRIBUTE_HEADER + NON_RESIDENT_ATTRIBUTE body + runlist
    -> INDEX_ENTRY referencing the owning record (sequence << 48 | record index)

The record header's used_size covers the trailing index entry. A seed-derived
keystream fills every byte not written by the chain. No network, no execution
of input.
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

RECORD_SIZE = 1024
RECORD_SIGNATURE = b"FILE"
HEADER_SIZE = 48
USA_OFFSET = 48
FIRST_ATTR_OFFSET = 56
ATTR_RECORD_LENGTH = 88
NONRESIDENT_RUNLIST_OFFSET = 64
INDEX_ENTRY_SIZE = 16


def keystream(seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    stem = f"top-secret-1/chain/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(stem + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def build(seed: int, params: dict) -> bytes:
    base = bytearray(keystream(seed, RECORD_SIZE))
    structs, errors = idl.load_schema(ROOT)
    if errors:
        raise SystemExit("; ".join(errors))
    by_name = {s.name: s for s in structs}

    def put(struct_name: str, offset: int, values: dict) -> None:
        struct = by_name[struct_name]
        for name, value in values.items():
            f = struct.field_named(name)
            if f is None:
                continue
            base[offset + f.offset : offset + f.end] = int(value).to_bytes(
                f.size, "big", signed=f.type_repr.startswith("i"))
        for f in struct.fields:
            if f.name.startswith("pad") or f.name.startswith("reserved"):
                base[offset + f.offset : offset + f.end] = b"\x00" * f.size

    sequence = int(params["sequence_number"])
    record_index = int(params["record_index"])
    run_lengths = [int(x) for x in str(params["run_lengths"]).split(",") if x]
    first_lcn = int(params["first_lcn"])
    cluster_size = int(params["cluster_size"])

    # runlist: one dense entry per length with absolute LCNs accumulated as deltas
    runlist = bytearray()
    lcn = 0
    for length in run_lengths:
        delta = first_lcn - lcn
        lcn = first_lcn
        offset_size = 1 if -128 <= delta <= 127 else 2
        header = (offset_size << 4) | 1
        runlist.append(header)
        runlist.append(length)
        runlist += delta.to_bytes(offset_size, "big", signed=True)
    runlist.append(0)
    total_clusters = sum(run_lengths)
    total_bytes = total_clusters * cluster_size

    index_offset = FIRST_ATTR_OFFSET + ATTR_RECORD_LENGTH
    used_size = index_offset + INDEX_ENTRY_SIZE

    put("MFT_RECORD_HEADER", 0, {
        "usa_offset": USA_OFFSET,
        "usa_count": 3,
        "lsn": params["lsn"],
        "sequence_number": sequence,
        "hard_link_count": 1,
        "first_attr_offset": FIRST_ATTR_OFFSET,
        "flags": 1,
        "used_size": used_size,
        "alloc_size": RECORD_SIZE,
        "base_record": 0,
        "next_attr_id": 2,
    })
    base[0:4] = RECORD_SIGNATURE

    put("ATTRIBUTE_HEADER", FIRST_ATTR_OFFSET, {
        "attr_type": 128,
        "record_length": ATTR_RECORD_LENGTH,
        "non_resident": 1,
        "name_length": 0,
        "name_offset": 0,
        "flags": 0,
        "attribute_id": 1,
    })
    put("NON_RESIDENT_ATTRIBUTE", FIRST_ATTR_OFFSET + 16, {
        "start_vcn": 0,
        "last_vcn": total_clusters - 1,
        "runlist_offset": NONRESIDENT_RUNLIST_OFFSET,
        "compression_unit": 0,
        "allocated_size": total_bytes,
        "real_size": total_bytes,
        "initialized_size": total_bytes,
        "compressed_size": total_bytes,
    })
    runlist_at = FIRST_ATTR_OFFSET + 16 + NONRESIDENT_RUNLIST_OFFSET
    base[runlist_at : runlist_at + len(runlist)] = runlist
    base[runlist_at + len(runlist) : index_offset] = b"\x00" * (
        index_offset - runlist_at - len(runlist))

    put("INDEX_ENTRY", index_offset, {
        "file_reference": (sequence << 48) | record_index,
        "entry_length": INDEX_ENTRY_SIZE,
        "stream_length": 0,
        "key_length": 0,
        "flags": 0,
    })

    # update sequence array + fixup
    usn = int(params["update_sequence"])
    base[USA_OFFSET : USA_OFFSET + 2] = usn.to_bytes(2, "little")
    for index in range(1, 3):
        tail = index * fixup.SECTOR_SIZE - 2
        base[USA_OFFSET + 2 * index : USA_OFFSET + 2 * index + 2] = bytes(
            base[tail : tail + 2])
        base[tail : tail + 2] = usn.to_bytes(2, "little")
    return bytes(base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--lsn", type=int, required=True)
    parser.add_argument("--sequence-number", type=int, required=True)
    parser.add_argument("--record-index", type=int, required=True)
    parser.add_argument("--run-lengths", required=True)
    parser.add_argument("--first-lcn", type=int, required=True)
    parser.add_argument("--cluster-size", type=int, required=True)
    parser.add_argument("--update-sequence", type=int, default=0x1234)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args(argv)
    data = build(args.seed, {
        "lsn": args.lsn,
        "sequence_number": args.sequence_number,
        "record_index": args.record_index,
        "run_lengths": args.run_lengths,
        "first_lcn": args.first_lcn,
        "cluster_size": args.cluster_size,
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
