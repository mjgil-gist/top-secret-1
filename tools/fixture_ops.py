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

import bitmap_ops  # noqa: E402
import log_replay  # noqa: E402
import quota_ops  # noqa: E402
import usn_journal  # noqa: E402
import verify_corpus  # noqa: E402

FLOWS = ("bitmap", "usn", "log", "quota")
FIXTURES = {
    "bitmap": "bitmap-001",
    "usn": "usn-001",
    "log": "log-001",
    "quota": "qta-001",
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
