"""Shared runner for the invariant check tools.

Each check tool declares its struct name, parameter-to-flag map and `CHECKS`
table, and delegates the CLI/boilerplate here. Keeping the boilerplate in one
place means every area is checked and reported identically.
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


def enumerated(root: Path | None, field: str) -> set[int] | None:
    """Return the enumerated raw values for a field, or None when undeclared."""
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


def load_struct(root: Path, struct_name: str) -> idl.Struct:
    structs, errors = idl.load_schema(root)
    if errors:
        raise SystemExit("schema errors: " + "; ".join(errors))
    struct = next((s for s in structs if s.name == struct_name), None)
    if struct is None:
        raise SystemExit(f"struct {struct_name} not declared")
    return struct


def reproduce(root: Path, manifest_path: Path, param_flags: dict[str, str]) -> bytes:
    """Run the manifest's generator deterministically and return its bytes."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gen_root = root
    if manifest["schema"]["path"] and not (root / manifest["generator"]["path"]).exists():
        gen_root = root
    gen = gen_root / manifest["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "fixture.bin"
        cmd = [sys.executable, str(gen), "--out", str(out), "--seed", str(manifest["seed"])]
        generic = gen.name == "generate_generic.py"
        if generic:
            cmd += ["--struct", str(manifest.get("structure", ""))]
        for key, value in sorted(manifest["parameters"].items()):
            flag = param_flags.get(key) or ("--" + key.replace("_", "-") if generic else None)
            if flag is not None:
                cmd += [flag, str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(f"generator failed: {proc.stderr.strip()}")
        return out.read_bytes()


def run_all(view: View, checks: dict, only: str | None = None) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for ident, fn in checks.items():
        if only and ident != only:
            continue
        try:
            results[ident] = fn(view)
        except (KeyError, ValueError) as exc:
            results[ident] = [f"{ident}: {exc}"]
    return results


def main(
    argv: list[str] | None,
    *,
    struct_name: str,
    checks: dict,
    param_flags: dict[str, str],
    tool_name: str,
    default_manifest: str,
) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--input")
    parser.add_argument("--manifest")
    parser.add_argument("--only")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if not args.input and not args.manifest:
        args.manifest = str(root / "corpus" / "manifests" / default_manifest)

    struct = load_struct(root, struct_name)
    if args.input:
        data = Path(args.input).read_bytes()
    else:
        manifest = Path(args.manifest)
        if not manifest.is_absolute():
            manifest = root / manifest
        data = reproduce(root, manifest, param_flags)
    if len(data) != struct.size and not (
        len(data) >= struct.size and len(data) % 512 == 0
    ):
        print(f"FAIL fixture size {len(data)} != declared struct size {struct.size}")
        return 1
    results = run_all(View(struct, data, root=root), checks, args.only)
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
        print(f"{tool_name}: {failed} failing invariant(s)")
        return 1
    print(f"{tool_name}: ok")
    return 0
