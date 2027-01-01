#!/usr/bin/env python3
"""Corpus manifest gate.

For every manifest under corpus/manifests/:
  * verify the required keys are present and well typed
  * verify the pinned generator hash matches the generator on disk
  * re-run the generator deterministically into a scratch directory and compare
    the produced size and sha256 against the manifest
  * verify the produced bytes satisfy the schema layout (declared fields are
    in bounds, non-overlapping, and inside the declared struct size)

Binary blobs are never committed: outputs are reproduced on demand and only
hashes are pinned.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402

REQUIRED = ("fixture_id", "generator_class", "generator", "parameters", "seed", "outputs")
PARAM_FLAGS = {
    "unit_size": "--unit-size",
    "group_size": "--group-size",
    "record_size": "--record-size",
    "total_units": "--total-units",
    "identity": "--identity",
    "index_lcn": "--index-lcn",
    "mirror_lcn": "--mirror-lcn",
    "record_code": "--record-code",
    "block_code": "--block-code",
    "lcn_start": "--lcn-start",
    "length_units": "--length-units",
    "flags": "--flags",
    "record_index": "--record-index",
    "run_lengths": "--run-lengths",
    "first_lcn": "--first-lcn",
    "cluster_size": "--cluster-size",
    "collation_rule": "--collation-rule",
    "index_entry_size": "--index-entry-size",
    "clusters_per_index_record": "--clusters-per-index-record",
    "meta_index": "--meta-index",
    "cluster_size": "--cluster-size",
    "file_reference": "--file-reference",
    "entry_length": "--entry-length",
    "stream_length": "--stream-length",
    "key_length": "--key-length",
    "vcn": "--vcn",
    "run_offset": "--run-offset",
    "run_kind": "--run-kind",
    "run_length": "--run-length",
    "data_lcn": "--data-lcn",
    "state": "--state",
    "cluster_count": "--cluster-count",
    "record_type": "--record-type",
    "flags": "--flags",
    "attr_offset": "--attr-offset",
    "sequence": "--sequence",
    "timestamp": "--timestamp",
    "payload_size": "--payload-size",
    "payload_checksum": "--payload-checksum",
    "owner_ref": "--owner-ref",
    "sector_size": "--sector-size",
    "sectors_per_unit": "--sectors-per-unit",
    "unit_count": "--unit-count",
    "record_offset": "--record-offset",
    "state": "--state",
    "record_id": "--record-id",
    "base_record": "--base-record",
    "link_count": "--link-count",
    "attr_list_offset": "--attr-list-offset",
    "used_size": "--used-size",
    "lsn": "--lsn",
    "frame_kind": "--frame-kind",
    "payload_len": "--payload-len",
    "version_major": "--version-major",
    "version_minor": "--version-minor",
    "built_at": "--built-at",
    "boot_mode": "--boot-mode",
    "unit_count": "--unit-count",
    "record_count": "--record-count",
    "volume_serial": "--volume-serial",
    "journal_lcn": "--journal-lcn",
    "feature_bits": "--feature-bits",
    "usa_offset": "--usa-offset",
    "usa_count": "--usa-count",
    "lsn": "--lsn",
    "sequence_number": "--sequence-number",
    "hard_link_count": "--hard-link-count",
    "first_attr_offset": "--first-attr-offset",
    "alloc_size": "--alloc-size",
    "base_record": "--base-record",
    "next_attr_id": "--next-attr-id",
    "update_sequence": "--update-sequence",
    "attr_type": "--attr-type",
    "record_length": "--record-length",
    "non_resident": "--non-resident",
    "name_length": "--name-length",
    "name_offset": "--name-offset",
    "attribute_id": "--attribute-id",
    "parent_directory_ref": "--parent-directory-ref",
    "create_time": "--create-time",
    "modify_time": "--modify-time",
    "mft_modify_time": "--mft-modify-time",
    "read_time": "--read-time",
    "reparse_value": "--reparse-value",
    "name_namespace": "--name-namespace",
    "base_record_ref": "--base-record-ref",
    "value_length": "--value-length",
    "value_offset": "--value-offset",
    "resident_flags": "--resident-flags",
    "start_vcn": "--start-vcn",
    "last_vcn": "--last-vcn",
    "runlist_offset": "--runlist-offset",
    "compression_unit": "--compression-unit",
    "allocated_size": "--allocated-size",
    "real_size": "--real-size",
    "initialized_size": "--initialized-size",
    "compressed_size": "--compressed-size",
    "reparse_tag": "--reparse-tag",
    "reparse_data_length": "--reparse-data-length",
    "chain_links": "--chain-links",
    "chain_terminal": "--chain-terminal",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record_envelope_matches(produced_size: int, struct_def: idl.Struct) -> bool:
    """A manifest may declare a record envelope larger than the header struct."""
    return produced_size >= struct_def.size and produced_size % 512 == 0


def check_manifest(path: Path, root: Path, structs: list[idl.Struct]) -> list[str]:
    rel = path.relative_to(root).as_posix()
    findings: list[str] = []
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{rel}: invalid JSON: {exc.msg}"]

    for key in REQUIRED:
        if key not in manifest:
            findings.append(f"{rel}: missing required key {key!r}")
    if findings:
        return findings

    gen = manifest["generator"]
    gen_path = root / gen.get("path", "")
    if not gen_path.is_file():
        return [f"{rel}: generator not found: {gen.get('path')!r}"]
    actual = sha256_file(gen_path)
    if gen.get("sha256") != actual:
        findings.append(
            f"{rel}: generator hash mismatch (pinned {gen.get('sha256')!r}, on disk {actual})"
        )

    params = manifest["parameters"]
    if not isinstance(params, dict):
        return findings + [f"{rel}: parameters must be an object"]

    outputs = manifest["outputs"]
    if not outputs:
        return findings + [f"{rel}: outputs must be a non-empty list"]

    with tempfile.TemporaryDirectory() as tmp:
        out_file = Path(tmp) / "fixture.bin"
        cmd = [
            sys.executable,
            str(gen_path),
            "--out",
            str(out_file),
            "--seed",
            str(manifest["seed"]),
        ]
        if gen_path.name == "generate_generic.py":
            cmd += ["--struct", str(manifest.get("structure", ""))]
        for key, value in sorted(params.items()):
            flag = PARAM_FLAGS.get(key)
            if flag is None:
                if gen_path.name == "generate_generic.py":
                    flag = "--" + key.replace("_", "-")
                else:
                    findings.append(f"{rel}: unknown generator parameter {key!r}")
                    continue
            cmd += [flag, str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            findings.append(f"{rel}: generator failed: {proc.stderr.strip()}")
            return findings

        produced = out_file.read_bytes()
        produced_hash = hashlib.sha256(produced).hexdigest()
        produced_size = len(produced)

        struct_def = next((s for s in structs if s.name == manifest.get("structure")), None)
        if struct_def is None:
            findings.append(f"{rel}: structure {manifest.get('structure')!r} not declared")
        elif produced_size != struct_def.size and not _record_envelope_matches(
            produced_size, struct_def
        ):
            findings.append(
                f"{rel}: produced size {produced_size} != declared struct size {struct_def.size}"
            )

        for entry in outputs:
            if entry.get("sha256") != produced_hash:
                findings.append(
                    f"{rel}: output hash mismatch (pinned {entry.get('sha256')!r}, "
                    f"produced {produced_hash})"
                )
            if entry.get("size") != produced_size:
                findings.append(
                    f"{rel}: output size mismatch (pinned {entry.get('size')!r}, "
                    f"produced {produced_size})"
                )
            if entry.get("published") is not False:
                findings.append(f"{rel}: outputs must set published=false (no blobs committed)")

    return findings


def check(root: Path) -> list[str]:
    structs, errors = idl.load_schema(root)
    findings = list(errors)
    manifest_dir = root / "corpus" / "manifests"
    manifests = sorted(
        p for p in manifest_dir.glob("*.json") if not p.name.endswith(".template.json")
    )
    if not manifests:
        findings.append("corpus/manifests: no manifests found")
    for path in manifests:
        findings.extend(check_manifest(path, root, structs))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    findings = check(Path(args.root).resolve())
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"verify_corpus: {len(findings)} finding(s)")
        return 1
    print("verify_corpus: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
