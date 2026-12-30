#!/usr/bin/env python3
"""Executable invariant checks for the file name and attribute list grammar.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
FILE_NAME_ATTRIBUTE image, an ATTRIBUTE_LIST_ENTRY image, or reproduces the
pinned fixtures from their manifests.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import main as _runner_main  # noqa: E402
from invariant_runner import run_all as _runner_run_all  # noqa: E402

from layout import View  # noqa: E402

from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

FILE_NAME_STRUCT = "FILE_NAME_ATTRIBUTE"
ATTR_LIST_STRUCT = "ATTRIBUTE_LIST_ENTRY"
PARAM_FLAGS = {
    "parent_directory_ref": "--parent-directory-ref",
    "create_time": "--create-time",
    "modify_time": "--modify-time",
    "mft_modify_time": "--mft-modify-time",
    "read_time": "--read-time",
    "reparse_value": "--reparse-value",
    "name_length": "--name-length",
    "name_offset": "--name-offset",
    "name_namespace": "--name-namespace",
    "base_record_ref": "--base-record-ref",
    "attr_type": "--attr-type",
    "record_length": "--record-length",
    "start_vcn": "--start-vcn",
    "attribute_id": "--attribute-id",
    "allocated_size": "--allocated-size",
    "real_size": "--real-size",
    "flags": "--flags",
}


def check_inv_att_012(view: View) -> list[str]:
    """file name flags belong to the enumerated value set."""
    if view.struct.name != FILE_NAME_STRUCT:
        return []
    value = view.integer("flags")
    allowed = enumerated(view.root, "FILE_NAME_ATTRIBUTE.flags") or {
        1, 2, 4, 32, 256, 512
    }
    if value not in allowed:
        return [f"INV-ATT-012: file name flags {value} is not an enumerated value"]
    return []


def check_inv_att_013(view: View) -> list[str]:
    """file name namespace belongs to the enumerated value set."""
    if view.struct.name != FILE_NAME_STRUCT:
        return []
    value = view.integer("name_namespace")
    allowed = enumerated(view.root, "FILE_NAME_ATTRIBUTE.name_namespace") or {0, 1, 2, 3}
    if value not in allowed:
        return [f"INV-ATT-013: name_namespace {value} is not an enumerated value"]
    return []


def check_inv_att_014(view: View) -> list[str]:
    """file name length is non-zero and allocated size covers the real size."""
    if view.struct.name != FILE_NAME_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("name_length") == 0:
        findings.append("INV-ATT-014: name_length must be non-zero")
    if view.integer("allocated_size") < view.integer("real_size"):
        findings.append(
            f"INV-ATT-014: allocated_size {view.integer('allocated_size')} < "
            f"real_size {view.integer('real_size')}"
        )
    return findings


def check_inv_att_015(view: View) -> list[str]:
    """attribute list record length covers the fixed entry and fits a u16."""
    if view.struct.name != ATTR_LIST_STRUCT:
        return []
    length = view.integer("record_length")
    if length < view.struct.size:
        return [
            f"INV-ATT-015: record_length {length} is smaller than the "
            f"{view.struct.size}-byte entry"
        ]
    return []


def check_inv_att_016(view: View) -> list[str]:
    """attribute list type belongs to the attribute type value set."""
    if view.struct.name != ATTR_LIST_STRUCT:
        return []
    value = view.integer("attr_type")
    allowed = enumerated(view.root, "ATTRIBUTE_HEADER.attr_type") or set(range(16, 257, 16))
    if value not in allowed:
        return [f"INV-ATT-016: attr_type {value} is not an enumerated attribute type"]
    return []


def check_inv_att_017(view: View) -> list[str]:
    """attribute list name offset is zero when absent and after the entry otherwise."""
    if view.struct.name != ATTR_LIST_STRUCT:
        return []
    name_length = view.integer("name_length")
    name_offset = view.integer("name_offset")
    if name_length == 0:
        if name_offset != 0:
            return [f"INV-ATT-017: name_offset {name_offset} must be zero when name_length is zero"]
        return []
    if name_offset < view.struct.size:
        return [f"INV-ATT-017: name_offset {name_offset} overlaps the {view.struct.size}-byte entry"]
    return []


CHECKS = {
    "INV-ATT-012": check_inv_att_012,
    "INV-ATT-013": check_inv_att_013,
    "INV-ATT-014": check_inv_att_014,
    "INV-ATT-015": check_inv_att_015,
    "INV-ATT-016": check_inv_att_016,
    "INV-ATT-017": check_inv_att_017,
}


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    return reproduce(root, manifest_path, PARAM_FLAGS)


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    return _runner_run_all(view, CHECKS, only)


def main(argv: list[str] | None = None) -> int:
    parser = __import__("argparse").ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    import idl

    structs, errors = idl.load_schema(root)
    if errors:
        print("FAIL " + "; ".join(errors))
        return 1
    by_name = {s.name: s for s in structs}
    failed = 0
    for struct_name, manifest in ((FILE_NAME_STRUCT, "fname-001.json"),
                                  (ATTR_LIST_STRUCT, "attrlist-001.json")):
        struct = by_name.get(struct_name)
        if struct is None:
            print(f"FAIL struct {struct_name} not declared")
            failed += 1
            continue
        data = reproduce(root, root / "corpus" / "manifests" / manifest, PARAM_FLAGS)
        if len(data) != struct.size:
            print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
            failed += 1
            continue
        results = run_all(View(struct, data, root=root), CHECKS)
        applicable = {k: v for k, v in results.items() if v}
        if applicable:
            failed += len(applicable)
            for ident, findings in sorted(applicable.items()):
                for item in findings:
                    print(f"FAIL {item}")
        else:
            print(f"ok {struct_name}")
    if failed:
        print(f"check_naming_invariants: {failed} failing invariant(s)")
        return 1
    print("check_naming_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
