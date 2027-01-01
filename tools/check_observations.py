#!/usr/bin/env python3
"""Observation-intake gate.

The repository's clean output surface carries sanitized, normalized
observation records under `corpus/observations/`. They arrive from the
private evidence campaign; nothing else about that campaign is recorded here.

`corpus/observations/MANIFEST.json` (schema `observation-intake/1`) pins the
transfer: the upstream campaign commit, the export-manifest hash, and for
every artifact its path, size, sha256 and declared schema id.

This gate re-verifies the intake:

  * the manifest parses, declares the intake schema, and matches the
    artifacts on disk (count, paths, sizes, hashes)
  * no path escapes the intake directory and no file is unlisted
  * only text artifacts are present (`.json`, `.tsv`, `.md`)
  * every artifact's declared schema id equals the `schema` field inside the
    JSON record, and every schema id is documented in
    `docs/observation-schemas.md`
  * records that state an agreement outcome (`all_agree`, `all_equal`) agree
  * `fixture_count` agrees with the `fixtures` collection where both are
    present
  * `generated_by` is a relative path and `generated_by_sha256` is a 64-hex
    digest where present

Findings never echo artifact content: only the location and the rule.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

INTAKE_REL = "corpus/observations"
MANIFEST_NAME = "MANIFEST.json"
INTAKE_SCHEMA = "observation-intake/1"
SCHEMA_DOC_REL = "docs/observation-schemas.md"
ALLOWED_SUFFIXES = (".json", ".tsv", ".md")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_rel(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path or ":" in path:
        return False
    parts = path.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def _documented_schema_ids(root: Path) -> set[str]:
    doc = root / SCHEMA_DOC_REL
    if not doc.is_file():
        return set()
    text = doc.read_text(encoding="utf-8")
    return set(re.findall(r"`([A-Za-z0-9][A-Za-z0-9-]*/\d+)`", text))


def _check_record(path: Path, rel: str, declared_schema: str | None,
                  documented: set[str]) -> list[str]:
    findings: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return [f"{INTAKE_REL}/{rel}: not a valid utf-8 json record"]
    if not isinstance(data, dict):
        return findings
    schema = data.get("schema")
    if declared_schema is not None and schema != declared_schema:
        findings.append(
            f"{INTAKE_REL}/{rel}: record schema does not match the manifest schema"
        )
    if schema is not None and schema not in documented:
        findings.append(
            f"{INTAKE_REL}/{rel}: schema id is not documented in {SCHEMA_DOC_REL}"
        )
    for key in ("all_agree", "all_equal"):
        if key in data and data[key] is not True:
            findings.append(f"{INTAKE_REL}/{rel}: {key} is not true")
    if "fixture_count" in data and "fixtures" in data:
        fixtures = data["fixtures"]
        count = len(fixtures) if isinstance(fixtures, (list, dict)) else None
        if isinstance(data["fixture_count"], int) and data["fixture_count"] != count:
            findings.append(
                f"{INTAKE_REL}/{rel}: fixture_count does not match the fixtures collection"
            )
    origin = data.get("generated_by")
    if isinstance(origin, str) and not _safe_rel(origin):
        findings.append(f"{INTAKE_REL}/{rel}: generated_by is not a relative path")
    digest = data.get("generated_by_sha256")
    if isinstance(digest, str) and not HEX64.match(digest):
        findings.append(f"{INTAKE_REL}/{rel}: generated_by_sha256 is not a sha256 digest")
    return findings


def check(root: Path) -> list[str]:
    base = root / INTAKE_REL
    manifest_path = base / MANIFEST_NAME
    if not manifest_path.is_file():
        return [f"{INTAKE_REL}/{MANIFEST_NAME}: missing"]
    findings: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [f"{INTAKE_REL}/{MANIFEST_NAME}: invalid JSON"]
    if not isinstance(manifest, dict) or manifest.get("schema") != INTAKE_SCHEMA:
        return [f"{INTAKE_REL}/{MANIFEST_NAME}: schema must be {INTAKE_SCHEMA}"]
    listed = manifest.get("artifacts")
    if not isinstance(listed, list) or not listed:
        return [f"{INTAKE_REL}/{MANIFEST_NAME}: artifacts must be a non-empty list"]
    if manifest.get("artifact_count") != len(listed):
        findings.append(f"{INTAKE_REL}/{MANIFEST_NAME}: artifact_count does not match artifacts")
    upstream = manifest.get("upstream_commit")
    if not isinstance(upstream, str) or not re.fullmatch(r"[0-9a-f]{40}", upstream):
        findings.append(f"{INTAKE_REL}/{MANIFEST_NAME}: upstream_commit is not a full sha")
    export_sha = manifest.get("export_manifest_sha256")
    if not isinstance(export_sha, str) or not HEX64.match(export_sha):
        findings.append(f"{INTAKE_REL}/{MANIFEST_NAME}: export_manifest_sha256 is not a sha256")
    documented = _documented_schema_ids(root)
    seen: set[str] = set()
    for entry in listed:
        if not isinstance(entry, dict):
            findings.append(f"{INTAKE_REL}/{MANIFEST_NAME}: malformed artifact entry")
            continue
        rel = entry.get("path", "")
        if not isinstance(rel, str) or not _safe_rel(rel):
            findings.append(f"{INTAKE_REL}/{MANIFEST_NAME}: unsafe artifact path")
            continue
        if rel in seen:
            findings.append(f"{INTAKE_REL}/{rel}: listed more than once")
            continue
        seen.add(rel)
        path = base / rel
        if not path.is_file():
            findings.append(f"{INTAKE_REL}/{rel}: listed but missing")
            continue
        if path.suffix not in ALLOWED_SUFFIXES:
            findings.append(f"{INTAKE_REL}/{rel}: artifact type is not an allowed text type")
            continue
        if path.stat().st_size != entry.get("size"):
            findings.append(f"{INTAKE_REL}/{rel}: size does not match the manifest")
        if _sha256(path) != entry.get("sha256"):
            findings.append(f"{INTAKE_REL}/{rel}: sha256 does not match the manifest")
        if path.suffix == ".json":
            findings.extend(_check_record(path, rel, entry.get("schema"), documented))
    present = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
    for extra in sorted(present - seen - {MANIFEST_NAME}):
        findings.append(f"{INTAKE_REL}/{extra}: present but not listed in the manifest")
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
        print(f"check_observations: {len(findings)} finding(s)")
        return 1
    print("check_observations: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
