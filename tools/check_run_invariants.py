#!/usr/bin/env python3
"""Executable invariant checks for the run-entry area.

Keyed by invariant identifiers from invariants/registry.tsv. Checks a raw
RUN_ENTRY image (--input) or reproduces the pinned fixture from a manifest
(--manifest, default corpus/manifests/run-001.json).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402
from layout import View  # noqa: E402

STRUCT_NAME = "RUN_ENTRY"

PARAM_FLAGS = {
    "run_kind": "--run-kind",
    "run_length": "--run-length",
    "data_lcn": "--data-lcn",
    "state": "--state",
    "cluster_count": "--cluster-count",
}


def _enumerated(root: Path | None, field: str) -> set[int] | None:
    if root is None:
        return None
    path = root / "schema" / "enums.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data.get("enumerations", []):
        if entry.get("field") == field:
            return {int(v["raw"]) for v in entry.get("values", [])}
    return None


def check_inv_run_001(view: View) -> list[str]:
    """run kind belongs to the enumerated value set."""
    kind = view.integer("run_kind")
    allowed = _enumerated(view.root, "RUN_ENTRY.run_kind")
    if allowed is None:
        allowed = {0, 1, 2}
    if kind not in allowed:
        return [f"INV-RUN-001: run_kind {kind} is not an enumerated value"]
    return []


def check_inv_run_002(view: View) -> list[str]:
    """run length is non-zero."""
    if view.integer("run_length") == 0:
        return ["INV-RUN-002: run_length must be non-zero"]
    return []


def check_inv_run_003(view: View) -> list[str]:
    """run state belongs to the enumerated value set."""
    state = view.integer("state")
    allowed = _enumerated(view.root, "RUN_ENTRY.state")
    if allowed is None:
        allowed = {0, 1, 2}
    if state not in allowed:
        return [f"INV-RUN-003: state {state} is not an enumerated value"]
    return []


def check_inv_run_004(view: View) -> list[str]:
    """cluster count never exceeds the declared run length."""
    if view.integer("cluster_count") > view.integer("run_length"):
        return ["INV-RUN-004: cluster_count exceeds run_length"]
    return []


CHECKS = {
    "INV-RUN-001": check_inv_run_001,
    "INV-RUN-002": check_inv_run_002,
    "INV-RUN-003": check_inv_run_003,
    "INV-RUN-004": check_inv_run_004,
}


def _load_struct(root: Path) -> idl.Struct:
    structs, errors = idl.load_schema(root)
    if errors:
        raise SystemExit("schema errors: " + "; ".join(errors))
    struct = next((s for s in structs if s.name == STRUCT_NAME), None)
    if struct is None:
        raise SystemExit(f"struct {STRUCT_NAME} not declared")
    return struct


def _reproduce(root: Path, manifest_path: Path) -> bytes:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gen = root / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "fixture.bin"
        cmd = [sys.executable, str(gen), "--out", str(out), "--seed", str(manifest["seed"])]
        for key, value in sorted(manifest["parameters"].items()):
            flag = PARAM_FLAGS.get(key)
            if flag is not None:
                cmd += [flag, str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(f"generator failed: {proc.stderr.strip()}")
        return out.read_bytes()


def run_all(view: View, only: str | None = None) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for ident, fn in CHECKS.items():
        if only and ident != only:
            continue
        try:
            results[ident] = fn(view)
        except (KeyError, ValueError) as exc:
            results[ident] = [f"{ident}: {exc}"]
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--input")
    parser.add_argument("--manifest")
    parser.add_argument("--only")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not args.input and not args.manifest:
        args.manifest = str(root / "corpus" / "manifests" / "run-001.json")

    struct = _load_struct(root)
    data = Path(args.input).read_bytes() if args.input else _reproduce(
        root, Path(args.manifest) if Path(args.manifest).is_absolute() else root / args.manifest
    )
    if len(data) != struct.size:
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(View(struct, data, root=root), args.only)
    if not results:
        print(f"FAIL no invariant matched {args.only!r}")
        return 1
    failed = 0
    for ident, findings in sorted(results.items()):
        if findings:
            failed += 1
            for item in findings:
                print(f"FAIL {item}")
        else:
            print(f"ok {ident}")
    if failed:
        print(f"check_run_invariants: {failed} failing invariant(s)")
        return 1
    print("check_run_invariants: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
