#!/usr/bin/env python3
"""Executable invariant checks for the Tier C feature descriptors.

Keyed by invariant identifiers from invariants/registry.tsv. Reproduces the
pinned fixtures (sec-001, txf-001, efs-001, int-001, ded-001) and runs the
checks applicable to each struct.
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

SEC = "SECURITY_DESCRIPTOR"
TXF = "TXF_TRANSACTION"
EFS = "EFS_HEADER"
INT = "INTEGRITY_STREAM"
DED = "DEDUP_CHUNK_RECORD"
EFS_MARKER = b"EFS1"
PARAM_FLAGS: dict[str, str] = {}


def check_inv_sec_001(view: View) -> list[str]:
    """security descriptor revision is 1."""
    if view.struct.name != SEC:
        return []
    if view.integer("revision") != 1:
        return [f"INV-SEC-001: revision {view.integer('revision')} != 1"]
    return []


def check_inv_sec_002(view: View) -> list[str]:
    """security descriptor control flags belong to the enumerated value set."""
    if view.struct.name != SEC:
        return []
    value = view.integer("control")
    allowed = enumerated(view.root, "SECURITY_DESCRIPTOR.control") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-SEC-002: control {value} is not an enumerated value"]
    return []


def check_inv_sec_003(view: View) -> list[str]:
    """security descriptor reserved bytes are zero-filled."""
    if view.struct.name != SEC:
        return []
    if any(view.raw("reserved")):
        return ["INV-SEC-003: reserved bytes are not zero-filled"]
    return []


def check_inv_txf_001(view: View) -> list[str]:
    """transaction state belongs to the enumerated value set."""
    if view.struct.name != TXF:
        return []
    value = view.integer("tx_state")
    allowed = enumerated(view.root, "TXF_TRANSACTION.tx_state") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-TXF-001: tx_state {value} is not an enumerated value"]
    return []


def check_inv_txf_002(view: View) -> list[str]:
    """transaction id is non-zero and the isolation level is enumerated."""
    if view.struct.name != TXF:
        return []
    findings: list[str] = []
    if view.integer("tx_id") == 0:
        findings.append("INV-TXF-002: tx_id must be non-zero")
    allowed = enumerated(view.root, "TXF_TRANSACTION.isolation_level") or {0, 1}
    if view.integer("isolation_level") not in allowed:
        findings.append(
            f"INV-TXF-002: isolation_level {view.integer('isolation_level')} is not enumerated"
        )
    return findings


def check_inv_efs_001(view: View) -> list[str]:
    """EFS metadata boundary marker matches the fixed signature."""
    if view.struct.name != EFS:
        return []
    if view.raw("efs_marker") != EFS_MARKER:
        return ["INV-EFS-001: efs_marker does not match the fixed signature"]
    return []


def check_inv_efs_002(view: View) -> list[str]:
    """EFS cipher suite is enumerated and the key size is non-zero."""
    if view.struct.name != EFS:
        return []
    findings: list[str] = []
    allowed = enumerated(view.root, "EFS_HEADER.cipher_suite") or {0, 1}
    if view.integer("cipher_suite") not in allowed:
        findings.append(
            f"INV-EFS-002: cipher_suite {view.integer('cipher_suite')} is not enumerated"
        )
    if view.integer("key_size_bits") == 0:
        findings.append("INV-EFS-002: key_size_bits must be non-zero")
    return findings


def check_inv_int_001(view: View) -> list[str]:
    """integrity checksum type belongs to the enumerated value set."""
    if view.struct.name != INT:
        return []
    value = view.integer("checksum_type")
    allowed = enumerated(view.root, "INTEGRITY_STREAM.checksum_type") or {0, 1, 2}
    if value not in allowed:
        return [f"INV-INT-001: checksum_type {value} is not an enumerated value"]
    return []


def check_inv_int_002(view: View) -> list[str]:
    """integrity chunk size is a power of two and the checksum size is non-zero."""
    if view.struct.name != INT:
        return []
    findings: list[str] = []
    chunk = view.integer("chunk_size")
    if chunk <= 0 or (chunk & (chunk - 1)) != 0:
        findings.append(f"INV-INT-002: chunk_size {chunk} is not a power of two")
    if view.integer("checksum_size") == 0:
        findings.append("INV-INT-002: checksum_size must be non-zero")
    return findings


def check_inv_ded_001(view: View) -> list[str]:
    """dedup hash algorithm belongs to the enumerated value set."""
    if view.struct.name != DED:
        return []
    value = view.integer("hash_algorithm")
    allowed = enumerated(view.root, "DEDUP_CHUNK_RECORD.hash_algorithm") or {0, 1}
    if value not in allowed:
        return [f"INV-DED-001: hash_algorithm {value} is not an enumerated value"]
    return []


def check_inv_ded_002(view: View) -> list[str]:
    """dedup chunk length is non-zero."""
    if view.struct.name != DED:
        return []
    if view.integer("chunk_length") == 0:
        return ["INV-DED-002: chunk_length must be non-zero"]
    return []


CHECKS = {
    "INV-SEC-001": check_inv_sec_001,
    "INV-SEC-002": check_inv_sec_002,
    "INV-SEC-003": check_inv_sec_003,
    "INV-TXF-001": check_inv_txf_001,
    "INV-TXF-002": check_inv_txf_002,
    "INV-EFS-001": check_inv_efs_001,
    "INV-EFS-002": check_inv_efs_002,
    "INV-INT-001": check_inv_int_001,
    "INV-INT-002": check_inv_int_002,
    "INV-DED-001": check_inv_ded_001,
    "INV-DED-002": check_inv_ded_002,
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
    for struct_name, manifest in ((SEC, "sec-001.json"), (TXF, "txf-001.json"),
                                  (EFS, "efs-001.json"), (INT, "int-001.json"),
                                  (DED, "ded-001.json")):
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
        print(f"check_tierc_features_invariants: {failed} failing invariant(s)")
        return 1
    print("check_tierc_features_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
