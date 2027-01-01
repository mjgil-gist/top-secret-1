#!/usr/bin/env python3
"""Single acceptance entry point for the executable specification.

Runs every repository gate in order, plus each distinct invariant check tool
named in invariants/registry.tsv, and prints one verdict line per gate. Exit
status is non-zero when any gate fails.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402

BASE_GATES = [
    ("provenance", ["tools/check_provenance.py"]),
    ("registry", ["tools/check_registry.py"]),
    ("sanitize", ["tools/sanitize.py"]),
    ("corpus", ["tools/verify_corpus.py"]),
    ("observations", ["tools/check_observations.py"]),
    ("dashboard", ["tools/dashboard.py"]),
    ("claims", ["tools/check_claims.py"]),
    ("evidence", ["tools/check_evidence.py"]),
    ("evidence_audit", ["tools/audit_runs.py"]),
    ("tdd_index", ["tools/tdd_index.py", "--check"]),
]


def _registry_check_tools(root: Path) -> list[str]:
    try:
        rows = idl.load_registry(root)
    except idl.SchemaError:
        return []
    seen: list[str] = []
    for row in rows:
        ref = row.get("check", "pending")
        if ref != "pending" and ref not in seen:
            seen.append(ref)
    return seen


def build_gate_list(root: Path) -> list[tuple[str, list[str]]]:
    gates: list[tuple[str, list[str]]] = []
    for name, script in BASE_GATES:
        gates.append((name, [str(root / script[0]), *script[1:]]))
    for ref in _registry_check_tools(root):
        gates.append((f"invariants:{Path(ref).stem}", [str(root / ref), "--root", str(root)]))
    return gates


def run(root: Path, with_tests: bool = False) -> list[dict]:
    gates = build_gate_list(root)
    if with_tests:
        gates.append(("tests", ["-m", "unittest", "discover", "-s", str(root / "tests")]))
    results: list[dict] = []
    for name, argv in gates:
        cmd = [sys.executable, *argv]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(root))
        results.append({
            "gate": name,
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "tail": (proc.stdout + proc.stderr).strip().splitlines()[-1:] or [""],
        })
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--with-tests", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    results = run(root, with_tests=args.with_tests)
    failed = [item["gate"] for item in results if not item["ok"]]
    if args.json:
        print(json.dumps({"gates": results, "ok": not failed, "failed": failed},
                         indent=2, sort_keys=True))
        return 1 if failed else 0
    for item in results:
        status = "ok" if item["ok"] else "FAIL"
        print(f"{status} {item['gate']}: {item['tail'][0]}")
    if failed:
        print(f"acceptance: FAILED ({len(failed)}): {', '.join(failed)}")
        return 1
    print(f"acceptance: ok ({len(results)} gates)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
