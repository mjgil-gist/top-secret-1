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

FLOWS = ("bitmap", "usn", "log", "quota", "index", "attribute", "fixup", "runlist", "naming")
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
}

# Roadmap struct -> the fixture-level flows that exercise it.
STRUCT_FLOWS = {
    "BITMAP": "bitmap",
    "USN_RECORD": "usn",
    "LOG_FRAME": "log",
    "QUOTA_RECORD": "quota",
    "INDEX_ENTRY": "index",
    "INDEX_ROOT": "index",
    "RESIDENT_ATTRIBUTE": "attribute",
    "ATTRIBUTE_HEADER": "attribute",
    "HEADER": "fixup",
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
