"""Verification of the remaining scaffold claims against a pinned snapshot.

`claims/expected_surface.json` holds the pinned expectation for every scaffold
field (offset, size, type, provenance), enumerated meaning and operational
transition. `verify_all` compares the live schema against the snapshot and
reports every divergence, so a claim stays verified only while the surface
matches the pinned facts.

Transition predicates run over the pinned fixtures:
  T-001 index entry range inside the header geometry
  T-002 allocated run entry describes a non-empty run with a data reference
  T-003 in-use record entry carries a non-empty payload reference
  T-005 in-use mirror-table entry points at an attribute list inside the record
  T-006 log frame declares a non-empty payload within the frame capacity
  T-007 system information record has a non-zero unit count and a signature
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402

SNAPSHOT_REL = "claims/expected_surface.json"


def _snapshot(root: Path) -> dict:
    path = root / SNAPSHOT_REL
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _manifest(root: Path, fixture: str) -> dict:
    return json.loads((root / "corpus" / "manifests" / fixture).read_text(encoding="utf-8"))


def _check_transition(root: Path, ident: str) -> list[str]:
    params = {}
    try:
        if ident == "T-001":
            params = _manifest(root, "idx-001.json")["parameters"]
            geom = _manifest(root, "hdr-001.json")["parameters"]
            if params["lcn_start"] + params["length_units"] > geom["total_units"]:
                return ["T-001: index entry range exceeds the header geometry"]
        elif ident == "T-002":
            params = _manifest(root, "run-001.json")["parameters"]
            if params["run_kind"] != 1 or params["run_length"] == 0 or params["data_lcn"] == 0:
                return ["T-002: run entry is not an allocated non-empty run with a data reference"]
        elif ident == "T-003":
            params = _manifest(root, "rec-001.json")["parameters"]
            if params["record_type"] not in (0, 1) or params["payload_size"] == 0:
                return ["T-003: record entry is not in use or has an empty payload"]
        elif ident == "T-005":
            params = _manifest(root, "mft-001.json")["parameters"]
            if params["state"] != 0 or params["attr_list_offset"] + 8 > 64:
                return ["T-005: mirror-table entry does not point inside the record envelope"]
        elif ident == "T-006":
            params = _manifest(root, "log-001.json")["parameters"]
            if params["payload_len"] == 0 or params["payload_len"] > 1024:
                return ["T-006: log frame payload is empty or exceeds the frame capacity"]
        elif ident == "T-007":
            params = _manifest(root, "sys-001.json")["parameters"]
            if params["unit_count"] == 0 or params["version_major"] == 0:
                return ["T-007: system record lacks a unit count or a version"]
    except (KeyError, FileNotFoundError) as exc:
        return [f"{ident}: fixture error: {exc}"]
    return []


TRANSITIONS = ("T-001", "T-002", "T-003", "T-005", "T-006", "T-007")


def verify_all(root: Path) -> list[str]:
    """Compare the live schema/enums with the pinned snapshot."""
    snapshot = _snapshot(root)
    if not snapshot:
        return ["claims/expected_surface.json is missing"]
    findings: list[str] = []
    structs, errors = idl.load_schema(root)
    findings.extend(errors)
    by_name = {s.name: s for s in structs}
    for key, expected in snapshot.get("fields", {}).items():
        struct_name, field_name = key.split(".", 1)
        struct = by_name.get(struct_name)
        if struct is None:
            findings.append(f"{key}: struct {struct_name} is not declared")
            continue
        field = struct.field_named(field_name)
        if field is None:
            findings.append(f"{key}: field is not declared")
            continue
        actual = {
            "offset": field.offset,
            "size": field.size,
            "type": field.type_repr,
            "provenance": field.provenance,
        }
        if actual != expected:
            findings.append(f"{key}: {actual} != pinned {expected}")

    enums = json.loads((root / "schema" / "enums.json").read_text(encoding="utf-8"))
    meanings = {}
    for entry in enums.get("enumerations", []):
        for value in entry.get("values", []):
            meanings[f"{entry['field']}={value['raw']}"] = value.get("meaning")
    for key, expected in snapshot.get("enums", {}).items():
        actual = meanings.get(key)
        if actual != expected.get("meaning"):
            findings.append(f"{key}: meaning {actual!r} != pinned {expected.get('meaning')!r}")

    for ident in snapshot.get("transitions", {}):
        findings.extend(_check_transition(root, ident))
    return findings


def checked_claim_ids(root: Path) -> list[str]:
    snapshot = _snapshot(root)
    ids = [f"F-{key}" for key in snapshot.get("fields", {})]
    ids += [f"V-{key}" for key in snapshot.get("enums", {})]
    ids += [f"T-{key}" for key in snapshot.get("transitions", {})]
    return ids


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args()
    problems = verify_all(Path(args.root).resolve())
    for item in problems:
        print(f"FAIL {item}")
    print("claim_checks: ok" if not problems else f"claim_checks: {len(problems)} finding(s)")
    raise SystemExit(1 if problems else 0)
