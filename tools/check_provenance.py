#!/usr/bin/env python3
"""Provenance gate: every schema field and invariant row carries a valid tag.

Valid tags: DOC, OBS, INF, or an UNK-nnnn identifier registered in
invariants/unknowns.tsv. Unknown ranges must be declared, never omitted.
Exit status is non-zero when any finding is reported.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402


def check(root: Path) -> list[str]:
    findings: list[str] = []
    try:
        structs, errors = idl.load_schema(root)
        findings.extend(errors)
        unknown_rows = idl.load_unknowns(root)
        registry_rows = idl.load_registry(root)
    except idl.SchemaError as exc:
        return [str(exc)]

    unknown_ids = {r.get("id", "") for r in unknown_rows}

    for struct in structs:
        if not struct.fields:
            findings.append(f"{struct.path}:{struct.line}: struct {struct.name} declares no fields")
        for f in struct.fields:
            if not idl.valid_provenance(f.provenance, unknown_ids):
                if idl.UNK_RE.match(f.provenance):
                    findings.append(
                        f"{struct.path}:{f.line}: field {struct.name}.{f.name} "
                        f"references unregistered {f.provenance}"
                    )
                else:
                    findings.append(
                        f"{struct.path}:{f.line}: field {struct.name}.{f.name} "
                        f"has invalid provenance tag {f.provenance!r}"
                    )

    for row in registry_rows:
        tag = row.get("provenance", "")
        inv = row.get("id", "<no id>")
        if not idl.valid_provenance(tag, unknown_ids):
            findings.append(f"invariants/registry.tsv: {inv} has invalid provenance tag {tag!r}")

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    findings = check(root)
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"check_provenance: {len(findings)} finding(s)")
        return 1
    print("check_provenance: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
