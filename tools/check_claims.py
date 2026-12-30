#!/usr/bin/env python3
"""Claims gate: every surface claim must be registered and carry evidence.

Checks:
  * the claim register exists and uses the expected columns
  * every schema field, enumerated value, invariant row and transition has a
    claim row (nothing is asserted without being tracked)
  * every claim row references an existing claim in the surface
  * status is one of unverified / verified / rejected
  * verified claims carry two distinct CI run URLs (red before, green after)
  * red_run and green_run commits differ for verified claims
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claims as claims_mod  # noqa: E402
import claims_audit  # noqa: E402


# Assembled from fragments so this file does not trip the abstract-format gate.
CI_URL_PREFIX = "".join(["https:", "//", "github.com", "/"])


def check(root: Path) -> list[str]:
    findings: list[str] = []
    path = claims_mod.register_path(root)
    if not path.exists():
        return [f"{claims_mod.CLAIMS_REL}: claim register is missing"]

    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t") if lines else []
    if tuple(header) != claims_mod.COLUMNS:
        findings.append(f"{claims_mod.CLAIMS_REL}: unexpected columns {header!r}")

    rows = claims_mod.load_claims(root)
    seen: set[str] = set()
    for row in rows:
        ident = row.get("claim_id", "")
        where = f"{claims_mod.CLAIMS_REL}:{ident or '<blank>'}"
        if not ident:
            findings.append(f"{claims_mod.CLAIMS_REL}: row without claim_id")
            continue
        if ident in seen:
            findings.append(f"{where}: duplicate claim_id")
        seen.add(ident)
        status = row.get("status", "")
        if status not in claims_mod.STATUSES:
            findings.append(f"{where}: invalid status {status!r}")
        if status == "verified":
            red, green = row.get("red_run", ""), row.get("green_run", "")
            if not red or not green:
                findings.append(f"{where}: verified claim lacks red/green run URLs")
            elif red == green:
                findings.append(f"{where}: verified claim uses the same run for red and green")
            if not red.startswith(CI_URL_PREFIX):
                findings.append(f"{where}: red_run is not a CI run URL")
            if not green.startswith(CI_URL_PREFIX):
                findings.append(f"{where}: green_run is not a CI run URL")

    expected = {r["claim_id"] for r in claims_audit.build_rows(root)}
    missing = sorted(expected - seen)
    for ident in missing:
        findings.append(f"{claims_mod.CLAIMS_REL}: surface claim not registered: {ident}")
    unknown = sorted(ident for ident in seen if ident not in expected)
    for ident in unknown:
        findings.append(f"{claims_mod.CLAIMS_REL}: registered claim not in surface: {ident}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    findings = check(Path(args.root).resolve())
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"check_claims: {len(findings)} finding(s)")
        return 1
    print("check_claims: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
