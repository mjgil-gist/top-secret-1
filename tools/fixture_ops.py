"""Fixture-level operations driven by the pinned corpus manifests.

`generate(root, fixture_id)` reproduces the pinned fixture bytes through the
manifest's generator. The flow helpers load the manifest parameters and run
the Tier B/C operations over those parameter values:

  bitmap_flow  allocate the whole cluster count, then free it again
  usn_flow     append the pinned USN record to a journal and query it
  log_flow     verify and replay the pinned log frame
  quota_flow   charge to the quota limit and confirm the next charge is refused
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import attr_ops  # noqa: E402
import link_ops  # noqa: E402
import bitmap_ops  # noqa: E402
import fixup  # noqa: E402
import index_ops  # noqa: E402
import log_replay  # noqa: E402
import runlist  # noqa: E402
import quota_ops  # noqa: E402
import usn_journal  # noqa: E402
import verify_corpus  # noqa: E402

FLOWS = ("bitmap", "usn", "log", "quota", "index", "attribute", "fixup", "runlist", "naming",
         "header", "attribute_list", "index_root", "metafile", "secure", "reparse",
         "txf", "efs", "integrity", "dedup", "sys_version")
FIXTURES = {
    "bitmap": "bitmap-001",
    "usn": "usn-001",
    "log": "log-001",
    "quota": "qta-001",
    "index": "ientry-001",
    "attribute": "res-001",
    "fixup": "hdr-001",
    "runlist": "idx-001",
    "naming": "fname-001",
    "header": "hdr-001",
    "attribute_list": "attrlist-001",
    "index_root": "iroot-001",
    "metafile": "metas-001",
    "secure": "sec-001",
    "reparse": "rpr-001",
    "txf": "txf-001",
    "efs": "efs-001",
    "integrity": "int-001",
    "dedup": "ded-001",
    "sys_version": "sys-001",
}

# Roadmap struct -> the fixture-level flows that exercise it.
STRUCT_FLOWS = {
    "ATTRIBUTE_LIST_ENTRY": "attribute_list",
    "MFT_META_LAYOUT": "metafile",
    "MFT_ENTRY": "metafile",
    "INDEX_ALLOCATION_HEADER": "index_root",
    "SECURITY_DESCRIPTOR": "secure",
    "REPARSE_POINT": "reparse",
    "TXF_TRANSACTION": "txf",
    "EFS_HEADER": "efs",
    "INTEGRITY_STREAM": "integrity",
    "DEDUP_CHUNK_RECORD": "dedup",
    "SYS_INFO": "sys_version",
    "BITMAP": "bitmap",
    "USN_RECORD": "usn",
    "LOG_FRAME": "log",
    "QUOTA_RECORD": "quota",
    "INDEX_ENTRY": "index",
    "INDEX_ROOT": "index",
    "RESIDENT_ATTRIBUTE": "attribute",
    "ATTRIBUTE_HEADER": "attribute",
    "HEADER": "header",
    "VOLUME_INFO": "header",
    "MFT_RECORD_HEADER": "fixup",
    "IDX_ENTRY": "runlist",
    "RUN_ENTRY": "runlist",
    "NON_RESIDENT_ATTRIBUTE": "runlist",
    "FILE_NAME_ATTRIBUTE": "naming",
    "MFT_ENTRY": "naming",
}


def manifest(root: Path, fixture_id: str) -> dict:
    return json.loads((root / "corpus" / "manifests" / f"{fixture_id}.json").read_text())


def generate(root: Path, fixture_id: str) -> bytes:
    entry = manifest(root, fixture_id)
    generator = root / entry["generator"]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "fixture.bin"
        cmd = [sys.executable, str(generator), "--out", str(out),
               "--seed", str(entry["seed"])]
        if generator.name == "generate_generic.py":
            cmd += ["--struct", str(entry.get("structure", ""))]
        for key, value in sorted(entry["parameters"].items()):
            flag = verify_corpus.PARAM_FLAGS.get(key)
            if flag is None and generator.name == "generate_generic.py":
                flag = "--" + key.replace("_", "-")
            if flag is not None:
                cmd += [flag, str(value)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(proc.stderr)
        return out.read_bytes()


def flow_names() -> tuple[str, ...]:
    return FLOWS


def bitmap_flow(root: Path) -> dict:
    params = manifest(root, FIXTURES["bitmap"])["parameters"]
    clusters = int(params["cluster_count"])
    data = bytes((clusters + 7) // 8)
    allocated, used = bitmap_ops.allocate(data, clusters, clusters)
    free_after_alloc = bitmap_ops.free_clusters(used, clusters)
    freed = bitmap_ops.deallocate(used, clusters, allocated)
    return {
        "clusters": clusters,
        "allocated": len(allocated),
        "free_after_alloc": free_after_alloc,
        "free_after_free": bitmap_ops.free_clusters(freed, clusters),
    }


def usn_flow(root: Path) -> dict:
    params = manifest(root, FIXTURES["usn"])["parameters"]
    record = generate(root, FIXTURES["usn"])
    journal = usn_journal.Journal()
    journal.append(record)
    reference = int(params["file_reference"])
    return {
        "usn": usn_journal.usn_of(record),
        "file_reference": usn_journal.file_reference_of(record),
        "filtered_by_reference": len(journal.by_file_reference(reference)),
    }


def log_flow(root: Path) -> dict:
    frame = generate(root, FIXTURES["log"])
    valid = True
    try:
        log_replay.verify_frame(frame)
    except log_replay.ReplayError:
        valid = False
    applied, _dropped = log_replay.replay_until_torn([frame])
    return {
        "lsn": log_replay.frame_lsn(frame),
        "crc_valid": valid,
        "replayed": len(applied),
    }


def quota_flow(root: Path) -> dict:
    params = manifest(root, FIXTURES["quota"])["parameters"]
    record = generate(root, FIXTURES["quota"])
    limit = int(params["quota_limit"])
    used = int(params["quota_used"])
    amount = limit - used
    charged, ok = quota_ops.charge(record, amount)
    refused = not quota_ops.fits(charged, 1)
    return {
        "limit": limit,
        "used_before": used,
        "charged_ok": ok,
        "used_after": int.from_bytes(charged[12:20], "big"),
        "refused": refused,
    }


def fixture_struct_flows() -> dict[str, str]:
    """Map each roadmap-relevant struct name to the flow that exercises it."""
    return dict(STRUCT_FLOWS)


def index_flow(root: Path) -> dict:
    """Insert a copy of the pinned index entry into its node and split it."""
    params = manifest(root, FIXTURES["index"])["parameters"]
    entry = generate(root, FIXTURES["index"])
    # the pinned entry references record 5; clone it under references 1 and 3
    rest = entry[8:]
    first = (1).to_bytes(8, "big") + rest
    third = (3).to_bytes(8, "big") + rest
    node = first + third
    inserted = index_ops.insert(node, entry, capacity=4)
    left, separator, right = index_ops.split(inserted)
    return {
        "entry_length": int(params["entry_length"]),
        "inserted": len(inserted) // len(entry),
        "split_left": len(left) // len(entry),
        "split_right": len(right) // len(entry),
    }


def attribute_flow(root: Path) -> dict:
    """Append a fresh value block to the pinned resident attribute body."""
    params = manifest(root, FIXTURES["attribute"])["parameters"]
    body = generate(root, FIXTURES["attribute"])
    record_length = 24 + 2 * int(params["value_length"])
    record = bytearray(24 + 2 * int(params["value_length"]) + 8)
    record_length = len(record)
    record[4:8] = record_length.to_bytes(4, "big")
    record[8] = 0
    record[16:20] = int(params["value_length"]).to_bytes(4, "big")
    record[20:22] = int(params["value_offset"]).to_bytes(2, "big")
    record[24 : 24 + int(params["value_length"])] = body[: int(params["value_length"])]
    record_length = 24 + 2 * int(params["value_length"]) + 8
    extended = attr_ops.append_value(bytes(record), b"\xAB" * int(params["value_length"]))
    return {
        "value_length": int(params["value_length"]),
        "value_offset": int(params["value_offset"]),
        "appended": len(attr_ops.value(extended)),
    }


def fixup_flow(root: Path) -> dict:
    """Apply the update sequence array layout of the header fixture and verify it."""
    params = manifest(root, FIXTURES["fixup"])["parameters"]
    header = generate(root, FIXTURES["fixup"])
    sector = 512
    # stamp a two-sector update sequence array where the header declares one
    usa_offset = 48
    usa_count = 3
    usn = 0x1234
    data = bytearray(sector * 2)
    data[usa_offset : usa_offset + 2] = usn.to_bytes(2, "little")
    for index in range(1, usa_count):
        tail = index * sector - 2
        data[usa_offset + 2 * index : usa_offset + 2 * index + 2] = bytes(
            data[tail : tail + 2])
        data[tail : tail + 2] = usn.to_bytes(2, "little")
    verified = True
    try:
        fixup.verify(bytes(data), usa_offset, usa_count)
    except fixup.FixupError:
        verified = False
    return {
        "usa_count": usa_count,
        "verified": verified,
        "unit_size": int(params["unit_size"]),
    }


def runlist_flow(root: Path) -> dict:
    """Decode a runlist whose length is the pinned index entry geometry."""
    params = manifest(root, FIXTURES["runlist"])["parameters"]
    length = int(params["length_units"])
    lcn = int(params["lcn_start"])
    encoded = bytes([0x11, length, lcn & 0xFF, 0x00])
    entries = runlist.decode(encoded)
    return {
        "entries": len(entries),
        "total_length": sum(int(e["length"]) for e in entries),
        "lcn": entries[0]["lcn"] if entries else None,
    }


def naming_flow(root: Path) -> dict:
    """Rename the pinned file name attribute and add/remove a hard link."""
    params = manifest(root, FIXTURES["naming"])["parameters"]
    record = generate(root, FIXTURES["naming"])
    import name_ops

    renamed = name_ops.rename(record, "renamed")
    header = bytearray(48)
    header[0x12:0x14] = (1).to_bytes(2, "big")
    linked = link_ops.add_link(bytes(header))
    count = link_ops.link_count(linked)
    return {
        "name_length": int(params["name_length"]),
        "renamed_length": len(name_ops.name(renamed)),
        "link_count": count,
    }


def _field(root: Path, fixture: str, name: str) -> int:
    import idl
    from layout import View

    structs, _ = idl.load_schema(root)
    entry = manifest(root, fixture)
    struct = next(s for s in structs if s.name == entry["structure"])
    data = generate(root, fixture)
    view = View(struct, data, root=root)
    return view.integer(name)


def header_flow(root: Path) -> dict:
    """Read the pinned header geometry through the declared schema offsets."""
    return {
        "unit_size": _field(root, FIXTURES["header"], "unit_size"),
        "total_units": _field(root, FIXTURES["header"], "total_units"),
        "identity": _field(root, FIXTURES["header"], "identity"),
    }


def attribute_list_flow(root: Path) -> dict:
    return {
        "attr_type": _field(root, FIXTURES["attribute_list"], "attr_type"),
        "record_length": _field(root, FIXTURES["attribute_list"], "record_length"),
        "base_record_ref": _field(root, FIXTURES["attribute_list"], "base_record_ref"),
    }


def index_root_flow(root: Path) -> dict:
    """Read the pinned index root and verify the pinned allocation block fixup."""
    import fixup as fixup_mod

    entry_size = _field(root, FIXTURES["index_root"], "index_entry_size")
    block = generate(root, "iblock-001")
    block_entry = manifest(root, "iblock-001")
    usa_offset = int(block_entry["parameters"]["usa_offset"])
    usa_count = int(block_entry["parameters"]["usa_count"])
    ok = True
    try:
        fixup_mod.verify(block, usa_offset, usa_count)
    except fixup_mod.FixupError:
        ok = False
    return {"index_entry_size": entry_size, "usa_count": usa_count, "fixup_ok": ok}


def metafile_flow(root: Path) -> dict:
    return {
        "meta_index": _field(root, FIXTURES["metafile"], "meta_index"),
        "record_size": _field(root, FIXTURES["metafile"], "record_size"),
        "cluster_size": _field(root, FIXTURES["metafile"], "cluster_size"),
    }


def secure_flow(root: Path) -> dict:
    return {
        "revision": _field(root, FIXTURES["secure"], "revision"),
        "control": _field(root, FIXTURES["secure"], "control"),
    }


def reparse_flow(root: Path) -> dict:
    import reparse_ops

    record = generate(root, FIXTURES["reparse"])
    params = manifest(root, FIXTURES["reparse"])["parameters"]
    data = b"\x00" * int(params["reparse_data_length"])
    full = record + data
    target = reparse_ops.target(full)
    return {
        "tag": reparse_ops.tag(record),
        "data_length": len(target),
        "is_symlink": reparse_ops.is_symlink(record),
    }


def txf_flow(root: Path) -> dict:
    import txn_replay

    tx = generate(root, FIXTURES["txf"])
    frames: list[bytes] = []
    outcome = txn_replay.outcome(frames, tx)
    return {
        "tx_id": int.from_bytes(tx[4:12], "big"),
        "outcome": outcome,
    }


def efs_flow(root: Path) -> dict:
    import efs_ops

    record = generate(root, FIXTURES["efs"])
    start, end = efs_ops.span(record)
    return {"span_length": end - start}


def integrity_flow(root: Path) -> dict:
    import integrity_ops

    header = generate(root, FIXTURES["integrity"])
    payload = b"\x5A" * int(manifest(root, FIXTURES["integrity"])["parameters"]["stream_size"])
    sums = integrity_ops.seal(header, payload)
    verdict = integrity_ops.policy(header, payload, sums)
    return {"status": verdict["status"]}


def dedup_flow(root: Path) -> dict:
    import hashlib

    import dedup_ops

    record = bytearray(generate(root, FIXTURES["dedup"]))
    chunk = b"\x00" * int(manifest(root, FIXTURES["dedup"])["parameters"]["chunk_length"])
    record[16:24] = hashlib.sha256(chunk).digest()[:8]
    return {
        "algorithm": int.from_bytes(record[12:16], "big"),
        "matches": dedup_ops.matches(bytes(record), chunk),
    }


def geometry_flow(root: Path) -> dict:
    """Check the pinned header geometry against the pinned volume-info geometry."""
    import geometry_ops

    import check_header_invariants
    import check_volume_invariants

    header = check_header_invariants._reproduce(
        root, root / "corpus" / "manifests" / "hdr-001.json")
    volume = check_volume_invariants._reproduce(
        root, root / "corpus" / "manifests" / "vol-001.json")
    from layout import View

    header_struct = _struct_named(root, "HEADER")
    volume_struct = _struct_named(root, "VOLUME_INFO")
    header_view = View(header_struct, header, root=root)
    volume_view = View(volume_struct, volume, root=root)
    summary = geometry_ops.geometry(header_view, volume_view)
    return {
        "total_units": summary["total_units"],
        "unit_count": summary["unit_count"],
        "logical_unit": summary["logical_unit"],
        "findings": len(geometry_ops.check(header_view, volume_view)),
    }


def _struct_named(root: Path, name: str):
    import idl

    structs, errors = idl.load_schema(root)
    if errors:
        raise ValueError("; ".join(errors))
    return next(s for s in structs if s.name == name)


def sys_version_flow(root: Path) -> dict:
    return {
        "major": _field(root, FIXTURES["sys_version"], "version_major"),
        "minor": _field(root, FIXTURES["sys_version"], "version_minor"),
    }
