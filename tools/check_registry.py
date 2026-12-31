#!/usr/bin/env python3
"""Registry gate: invariant identifiers and unknown-range declarations.

Checks:
  * registry IDs follow INV-<AREA>-<NNN>, are unique, and agree with the area prefix
  * tier is one of A/B/C (conformance levels from docs/governance.md)
  * statement is non-empty
  * `check` and `fixture` are either `pending` or a repository-relative path that exists
  * the `check` tool references the invariant id it claims to implement
  * a `fixture` manifest declares a schema structure whose area matches the row
  * unknown rows use UNK-nnnn, are unique, reference a declared struct, sit inside
    that struct, and do not overlap each other
  * every UNK-nnnn declared in unknowns.tsv is referenced from the schema
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402

INV_RE = re.compile(r"^INV-([A-Z]{3})-(\d{3})$")
AREAS = {"HDR", "IDX", "REC", "MFT", "RUN", "LOG", "VOL", "SYS", "ATT", "USN", "RPR", "QTA", "SEC", "TXF", "EFS", "INT", "DED"}
TIERS = {"A", "B", "C"}

# Declared structures and the invariant area they belong to.
STRUCT_AREA = {
    "HEADER": "HDR",
    "IDX_ENTRY": "IDX",
    "RUN_ENTRY": "RUN",
    "RECORD": "REC",
    "VOLUME_INFO": "VOL",
    "MFT_ENTRY": "MFT",
    "LOG_FRAME": "LOG",
    "LOG_RECORD_PAYLOAD": "LOG",
    "SYS_INFO": "SYS",
    "MFT_RECORD_HEADER": "MFT",
    "ATTRIBUTE_HEADER": "ATT",
    "RESIDENT_ATTRIBUTE": "ATT",
    "NON_RESIDENT_ATTRIBUTE": "ATT",
    "FILE_NAME_ATTRIBUTE": "ATT",
    "ATTRIBUTE_LIST_ENTRY": "ATT",
    "INDEX_ENTRY": "IDX",
    "INDEX_ALLOCATION_HEADER": "IDX",
    "INDEX_ROOT": "IDX",
    "USN_RECORD": "USN",
    "REPARSE_POINT": "RPR",
    "QUOTA_RECORD": "QTA",
    "SECURITY_DESCRIPTOR": "SEC",
    "TXF_TRANSACTION": "TXF",
    "EFS_HEADER": "EFS",
    "INTEGRITY_STREAM": "INT",
    "DEDUP_CHUNK_RECORD": "DED",
    "BITMAP": "VOL",
    "MFT_META_LAYOUT": "MFT",
}


def _int(value: str) -> int | None:
    try:
        return int(value, 0)
    except (TypeError, ValueError):
        return None


def _check_fixture(
    fixture_path: Path,
    fixture_ref: str,
    row: dict,
    by_name: dict,
) -> list[str]:
    """A fixture manifest must declare a declared struct whose area matches."""
    findings: list[str] = []
    try:
        manifest = json.loads(fixture_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{fixture_ref}: invalid JSON: {exc.msg}"]
    structure = manifest.get("structure")
    if structure not in by_name:
        findings.append(f"{fixture_ref}: manifest structure {structure!r} is not declared in schema")
        return findings
    area = STRUCT_AREA.get(structure)
    if area is not None and area != row.get("area"):
        findings.append(
            f"{fixture_ref}: structure {structure} belongs to area {area}, "
            f"row {row.get('id')} is area {row.get('area')}"
        )
    schema_path = manifest.get("schema", {}).get("path")
    if schema_path and not (fixture_path.parents[2] / schema_path).exists():
        findings.append(f"{fixture_ref}: manifest schema path does not exist: {schema_path}")
    return findings


def check(root: Path) -> list[str]:
    findings: list[str] = []
    try:
        structs, errors = idl.load_schema(root)
        registry = idl.load_registry(root)
        unknowns = idl.load_unknowns(root)
    except idl.SchemaError as exc:
        return [str(exc)]
    findings.extend(errors)

    by_name = {s.name: s for s in structs}

    # --- invariant registry -------------------------------------------------
    seen: set[str] = set()
    for i, row in enumerate(registry, start=2):
        inv = row.get("id", "")
        where = f"invariants/registry.tsv:{i}"
        m = INV_RE.match(inv)
        if not m:
            findings.append(f"{where}: malformed invariant id {inv!r}")
        else:
            if inv in seen:
                findings.append(f"{where}: duplicate invariant id {inv}")
            seen.add(inv)
            if row.get("area") != m.group(1):
                findings.append(
                    f"{where}: area {row.get('area')!r} does not match id prefix {m.group(1)}"
                )
        if row.get("area") not in AREAS:
            findings.append(f"{where}: unknown area {row.get('area')!r}")
        if row.get("tier") not in TIERS:
            findings.append(f"{where}: tier must be one of A/B/C, found {row.get('tier')!r}")
        if not row.get("statement", "").strip():
            findings.append(f"{where}: empty statement")
        check_ref = row.get("check", "")
        if check_ref != "pending":
            check_path = root / check_ref
            if not check_path.exists():
                findings.append(f"{where}: check path does not exist: {check_ref}")
            elif inv and inv not in check_path.read_text(encoding="utf-8", errors="replace"):
                findings.append(
                    f"{where}: check tool {check_ref} does not reference {inv}"
                )
        fixture_ref = row.get("fixture", "")
        if fixture_ref != "pending":
            fixture_path = root / fixture_ref
            if not fixture_path.exists():
                findings.append(f"{where}: fixture path does not exist: {fixture_ref}")
            else:
                findings.extend(_check_fixture(fixture_path, fixture_ref, row, by_name))

    # --- unknown ranges -----------------------------------------------------
    referenced: set[str] = set()
    for s in structs:
        referenced.update(s.unk_refs)
        for f in s.fields:
            if idl.UNK_RE.match(f.provenance):
                referenced.add(f.provenance)

    seen_unk: set[str] = set()
    spans: list[tuple[str, int, int, str]] = []
    for i, row in enumerate(unknowns, start=2):
        where = f"invariants/unknowns.tsv:{i}"
        unk = row.get("id", "")
        if not idl.UNK_RE.match(unk):
            findings.append(f"{where}: malformed unknown id {unk!r}")
        elif unk in seen_unk:
            findings.append(f"{where}: duplicate unknown id {unk}")
        seen_unk.add(unk)

        name = row.get("structure", "")
        struct = by_name.get(name)
        if struct is None:
            findings.append(f"{where}: unknown structure {name!r}")
            continue
        offset = _int(row.get("offset", ""))
        size = _int(row.get("size", ""))
        if offset is None or size is None or offset < 0 or size <= 0:
            findings.append(f"{where}: offset/size must be non-negative integers")
            continue
        if offset + size > struct.size:
            findings.append(
                f"{where}: range 0x{offset:X}+{size} exceeds struct {name} size {struct.size}"
            )
            continue
        for o_struct, o_off, o_size, o_id in spans:
            if o_struct != name:
                continue
            if offset < o_off + o_size and o_off < offset + size:
                findings.append(f"{where}: {unk} overlaps {o_id} in {name}")
        spans.append((name, offset, size, unk))

        if not row.get("note", "").strip():
            findings.append(f"{where}: unknown range {unk} must carry a note")
        if unk not in referenced:
            findings.append(f"{where}: {unk} is not referenced from schema/")

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    findings = check(Path(args.root).resolve())
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"check_registry: {len(findings)} finding(s)")
        return 1
    print("check_registry: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
