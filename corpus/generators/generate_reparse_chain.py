#!/usr/bin/env python3
"""Deterministic reparse-chain fixture generator.

Emits one 512-byte image made of fixed 16-byte reparse records. Each record is
a REPARSE_POINT header (tag u32, reparse_data_length u16, reserved u16) whose
data is a NUL-padded ASCII target naming the next record of the chain. The
chain has `links` symbolic-link records naming the following record index and
one terminal record whose data is the terminal target text.

Every record is a valid REPARSE_POINT with no trailing bytes after its declared
data. No network access, no execution of input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

RECORD_SIZE = 16
HEADER_SIZE = 8
DATA_SIZE = RECORD_SIZE - HEADER_SIZE
TAG_SYMLINK = 2684354572
IMAGE_SIZE = 512


def encode_record(tag: int, data: bytes) -> bytes:
    if len(data) > DATA_SIZE:
        raise ValueError(f"reparse data of {len(data)} bytes exceeds {DATA_SIZE}")
    padded = data + b"\x00" * (DATA_SIZE - len(data))
    header = tag.to_bytes(4, "big") + DATA_SIZE.to_bytes(2, "big") + b"\x00\x00"
    return header + padded


def build(seed: int, params: dict) -> bytes:
    links = int(params["chain_links"])
    terminal = str(params["chain_terminal"]).encode("ascii")
    records = []
    for index in range(links):
        records.append(encode_record(TAG_SYMLINK, str(index + 1).encode("ascii")))
    records.append(encode_record(TAG_SYMLINK, terminal))
    image = b"".join(records)
    if len(image) > IMAGE_SIZE:
        raise ValueError(f"chain of {len(records)} records exceeds {IMAGE_SIZE} bytes")
    # the seed selects the fill byte of the unreferenced tail, so the fixture is
    # deterministic for a seed while the chain bytes depend only on the parameters
    fill = hashlib.sha256(f"top-secret-1/reparse-chain/v1|{seed}".encode()).digest()[0]
    return image + bytes([fill]) * (IMAGE_SIZE - len(image))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--chain-links", type=int, required=True)
    parser.add_argument("--chain-terminal", required=True)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args(argv)
    data = build(args.seed, {
        "chain_links": args.chain_links,
        "chain_terminal": args.chain_terminal,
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
