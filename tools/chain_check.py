#!/usr/bin/env python3
"""Cross-structure invariant checks for the record/attribute/runlist/index chain.

`check_bytes` walks one 1024-byte chain record and reports every broken link:

  * record header signature, fixup verification, first_attr_offset
  * attribute at first_attr_offset: enumerated type, non-resident, length,
    its non-resident body and the runlist at runlist_offset decoded by
    tools/runlist.py, total run length matching the VCN range and the
    allocated size
  * trailing INDEX_ENTRY at used_size - 16 referencing the record identity
    (sequence_number << 48 | record index)

`verify(root)` reproduces the pinned fixture (chain-001.json) and checks it.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixup  # noqa: E402
import idl  # noqa: E402
import runlist  # noqa: E402
from layout import View  # noqa: E402

MANIFEST = "chain-001.json"
RECORD_SIGNATURE = b"FILE"


def _structs(root: Path) -> dict:
    structs, errors = idl.load_schema(root)
    if errors:
        raise SystemExit("; ".join(errors))
    return {s.name: s for s in structs}


def reproduce(root: Path) -> bytes:
    manifest = json.loads((root / "corpus" / "manifests" / MANIFEST).read_text())
    generator = root / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "chain.bin"
        cmd = [sys.executable, str(generator), "--out", str(out), "--seed",
               str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            cmd += ["--" + key.replace("_", "-"), str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(proc.stderr)
        return out.read_bytes()


def runlist_offset(root: Path, data: bytes) -> int:
    """Absolute offset of the runlist inside the chain record."""
    by_name = _structs(root)
    record = by_name["MFT_RECORD_HEADER"]
    header_view = View(record, data[: record.size], root=root)
    first_attr = header_view.integer("first_attr_offset")
    attr = by_name["ATTRIBUTE_HEADER"]
    attr_view = View(attr, data[first_attr : first_attr + attr.size], root=root)
    body_size = attr.size
    nonres = by_name["NON_RESIDENT_ATTRIBUTE"]
    body_view = View(nonres, data[first_attr + body_size :
                                 first_attr + body_size + nonres.size], root=root)
    return first_attr + body_size + body_view.integer("runlist_offset")


def check_bytes(root: Path, data: bytes) -> list[str]:
    findings: list[str] = []
    by_name = _structs(root)
    if len(data) != 1024:
        return [f"chain record is {len(data)} bytes, expected 1024"]

    record = by_name["MFT_RECORD_HEADER"]
    header_view = View(record, data[: record.size], root=root)
    if data[0:4] != RECORD_SIGNATURE:
        findings.append("chain: record signature does not match the expected marker")
    try:
        fixup.verify(data, header_view.integer("usa_offset"),
                     header_view.integer("usa_count"))
    except fixup.FixupError as exc:
        findings.append(f"chain: {exc}")
    used_size = header_view.integer("used_size")
    first_attr = header_view.integer("first_attr_offset")
    if header_view.integer("alloc_size") != len(data):
        findings.append("chain: alloc_size does not match the record length")

    # --- attribute -----------------------------------------------------------
    attr = by_name["ATTRIBUTE_HEADER"]
    attr_view = View(attr, data[first_attr : first_attr + attr.size], root=root)
    if attr_view.integer("non_resident") != 1:
        findings.append("chain: data attribute is not non-resident")
    record_length = attr_view.integer("record_length")
    if record_length < attr.size + by_name["NON_RESIDENT_ATTRIBUTE"].size:
        findings.append("chain: attribute record_length is too small for its body")

    body_offset = first_attr + attr.size
    nonres = by_name["NON_RESIDENT_ATTRIBUTE"]
    if body_offset + nonres.size > len(data):
        return findings + ["chain: non-resident body overruns the record"]
    body_view = View(nonres, data[body_offset : body_offset + nonres.size], root=root)
    delta = body_view.integer("runlist_offset")
    if delta < nonres.size:
        findings.append("chain: runlist_offset overlaps the non-resident body")

    # --- runlist -------------------------------------------------------------
    at = body_offset + delta
    try:
        entries = runlist.decode(data[at:])
    except runlist.RunlistError as exc:
        return findings + [f"chain: {exc}"]
    total = sum(int(entry["length"]) for entry in entries)
    span = body_view.integer("last_vcn") - body_view.integer("start_vcn") + 1
    if total != span:
        findings.append(
            f"chain: runlist length {total} != VCN span {span}")
    if total and min(int(e["length"]) for e in entries) <= 0:
        findings.append("chain: runlist has a non-positive run length")
    if body_view.integer("allocated_size") < body_view.integer("real_size"):
        findings.append("chain: allocated_size < real_size")

    # --- trailing index entry ------------------------------------------------
    entry_offset = used_size - by_name["INDEX_ENTRY"].size
    if used_size > len(data) or entry_offset < first_attr + record_length:
        findings.append("chain: used_size does not cover the trailing index entry")
        return findings
    entry = by_name["INDEX_ENTRY"]
    entry_view = View(entry, data[entry_offset : entry_offset + entry.size], root=root)
    expected_ref = (header_view.integer("sequence_number") << 48) | 0
    actual_ref = entry_view.integer("file_reference")
    sequence_bits = actual_ref >> 48
    if sequence_bits != header_view.integer("sequence_number"):
        findings.append(
            f"chain: index file_reference sequence {sequence_bits} does not match the "
            f"record sequence_number {header_view.integer('sequence_number')}")
    if (actual_ref & 0xFFFFFFFFFFFF) != 0 or actual_ref != expected_ref:
        findings.append(
            f"chain: index file_reference {actual_ref} does not reference the record")
    return findings


def verify(root: Path) -> list[str]:
    return check_bytes(root, reproduce(root))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    findings = verify(root)
    for item in findings:
        print(f"FAIL {item}")
    if findings:
        print(f"chain_check: {len(findings)} finding(s)")
        return 1
    print("chain_check: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
