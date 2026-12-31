#!/usr/bin/env python3
"""Executable invariant checks for the Tier C descriptors.

Keyed by invariant identifiers from invariants/registry.tsv. Reproduces the
pinned fixtures (usn-001.json, rpr-001.json, qta-001.json) and runs the checks
applicable to each struct.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from invariant_runner import run_all as _runner_run_all  # noqa: E402

import idl  # noqa: E402
from layout import View  # noqa: E402
from invariant_runner import enumerated  # noqa: E402,F401
from invariant_runner import reproduce  # noqa: E402

USN_STRUCT = "USN_RECORD"
RPR_STRUCT = "REPARSE_POINT"
QTA_STRUCT = "QUOTA_RECORD"
PARAM_FLAGS: dict[str, str] = {}


def check_inv_usn_001(view: View) -> list[str]:
    """USN record reason belongs to the enumerated value set."""
    if view.struct.name != USN_STRUCT:
        return []
    value = view.integer("reason")
    allowed = enumerated(view.root, "USN_RECORD.reason") or {
        1, 2, 256, 512, 4096, 8192
    }
    if value not in allowed:
        return [f"INV-USN-001: reason {value} is not an enumerated value"]
    return []


def check_inv_usn_002(view: View) -> list[str]:
    """USN record declares major version 2 and minor version 0."""
    if view.struct.name != USN_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("major_version") != 2:
        findings.append(f"INV-USN-002: major_version {view.integer('major_version')} != 2")
    if view.integer("minor_version") != 0:
        findings.append(f"INV-USN-002: minor_version {view.integer('minor_version')} != 0")
    return findings


def check_inv_usn_003(view: View) -> list[str]:
    """USN record name length is non-zero and the name starts after the record."""
    if view.struct.name != USN_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("file_name_length") == 0:
        findings.append("INV-USN-003: file_name_length must be non-zero")
    if view.integer("file_name_offset") < view.struct.size:
        findings.append(
            f"INV-USN-003: file_name_offset {view.integer('file_name_offset')} overlaps the "
            f"{view.struct.size}-byte record"
        )
    return findings


def check_inv_rpr_001(view: View) -> list[str]:
    """reparse tag belongs to the enumerated value set."""
    if view.struct.name != RPR_STRUCT:
        return []
    value = view.integer("reparse_tag")
    allowed = enumerated(view.root, "REPARSE_POINT.reparse_tag") or {
        2684354563, 2684354572, 2147483659
    }
    if value not in allowed:
        return [f"INV-RPR-001: reparse_tag {value} is not an enumerated value"]
    return []


def check_inv_rpr_002(view: View) -> list[str]:
    """reparse data length is non-zero and reserved is zero-filled."""
    if view.struct.name != RPR_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("reparse_data_length") == 0:
        findings.append("INV-RPR-002: reparse_data_length must be non-zero")
    if any(view.raw("reserved")):
        findings.append("INV-RPR-002: reserved bytes are not zero-filled")
    return findings


def check_inv_qta_001(view: View) -> list[str]:
    """quota flags belong to the enumerated value set."""
    if view.struct.name != QTA_STRUCT:
        return []
    value = view.integer("flags")
    allowed = enumerated(view.root, "QUOTA_RECORD.flags") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-QTA-001: flags {value} is not an enumerated value"]
    return []


def check_inv_qta_002(view: View) -> list[str]:
    """quota used does not exceed quota limit and reserved is zero-filled."""
    if view.struct.name != QTA_STRUCT:
        return []
    findings: list[str] = []
    if view.integer("quota_used") > view.integer("quota_limit"):
        findings.append(
            f"INV-QTA-002: quota_used {view.integer('quota_used')} exceeds "
            f"quota_limit {view.integer('quota_limit')}"
        )
    if any(view.raw("reserved")):
        findings.append("INV-QTA-002: reserved bytes are not zero-filled")
    return findings


CHECKS = {
    "INV-USN-001": check_inv_usn_001,
    "INV-USN-002": check_inv_usn_002,
    "INV-USN-003": check_inv_usn_003,
    "INV-RPR-001": check_inv_rpr_001,
    "INV-RPR-002": check_inv_rpr_002,
    "INV-QTA-001": check_inv_qta_001,
    "INV-QTA-002": check_inv_qta_002,
}


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    return reproduce(root, manifest_path, PARAM_FLAGS)


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    return _runner_run_all(view, CHECKS, only)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    structs, errors = idl.load_schema(root)
    if errors:
        print("FAIL " + "; ".join(errors))
        return 1
    by_name = {s.name: s for s in structs}
    failed = 0
    for struct_name, manifest in ((USN_STRUCT, "usn-001.json"),
                                  (RPR_STRUCT, "rpr-001.json"),
                                  (QTA_STRUCT, "qta-001.json")):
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
        bad = {k: v for k, v in results.items() if v}
        if bad:
            failed += len(bad)
            for ident, findings in sorted(bad.items()):
                for item in findings:
                    print(f"FAIL {item}")
        else:
            print(f"ok {struct_name}")
    if failed:
        print(f"check_tierc_invariants: {failed} failing invariant(s)")
        return 1
    print("check_tierc_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
