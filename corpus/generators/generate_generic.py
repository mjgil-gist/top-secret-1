#!/usr/bin/env python3
"""Generic deterministic fixture generator driven by the schema definition.

Usage:
    generate_generic.py --struct NAME --out FILE --seed N [--name value ...]

Writes one image matching the declared struct: a seed-derived keystream fills
the buffer, declared fields take the supplied values, pad/reserved regions are
zero-filled. Same struct, parameters and seed always give the same bytes.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import idl  # noqa: E402


def keystream(stem: str, seed: int, length: int) -> bytes:
    out = bytearray()
    counter = 0
    prefix = f"top-secret-1/{stem}/v1|{seed}".encode()
    while len(out) < length:
        out.extend(hashlib.sha256(prefix + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:length])


def parse_args(argv: list[str]) -> tuple[str, Path, int, dict]:
    struct_name = None
    out = None
    seed = None
    params: dict[str, int] = {}
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--struct":
            struct_name = argv[index + 1]
        elif token == "--out":
            out = Path(argv[index + 1])
        elif token == "--seed":
            seed = int(argv[index + 1])
        elif token == "--report":
            params["__report"] = 1
        elif token.startswith("--"):
            params[token[2:].replace("-", "_")] = int(argv[index + 1])
            index += 1
        index += 1
    if struct_name is None or out is None or seed is None:
        raise SystemExit("usage: generate_generic.py --struct NAME --out FILE --seed N")
    return struct_name, out, seed, params


def main(argv: list[str] | None = None) -> int:
    struct_name, out, seed, params = parse_args(list(sys.argv[1:] if argv is None else argv))
    structs, errors = idl.load_schema(ROOT)
    if errors:
        for err in errors:
            print(f"FAIL {err}", file=sys.stderr)
        return 1
    struct = next((s for s in structs if s.name == struct_name), None)
    if struct is None:
        print(f"FAIL struct {struct_name} not found in schema", file=sys.stderr)
        return 1
    base = bytearray(keystream(struct_name.lower(), seed, struct.size))
    fields = {f.name: f for f in struct.fields}
    for name, value in params.items():
        if name == "__report":
            continue
        field = fields.get(name)
        if field is None:
            continue
        raw = int(value).to_bytes(field.size, "big", signed=field.type_repr.startswith("i"))
        base[field.offset : field.end] = raw
    for field in struct.fields:
        if field.name.startswith("pad") or field.name.startswith("reserved"):
            base[field.offset : field.end] = b"\x00" * field.size
    out.parent.mkdir(parents=True, exist_ok=True)
    data = bytes(base)
    out.write_bytes(data)
    if params.get("__report"):
        print(json.dumps({"size": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                         sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
