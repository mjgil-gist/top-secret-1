"""Tier C: log replay over pinned fixtures and a persisted log chain.

`apply_fixture_chain(target, frames, payload_records, payload)` applies the
redo payload records to the target through `txn_apply.apply_logged` using the
frame list, and keeps the undo history. `undo_fixture_chain(result)` rolls the
target back to its original bytes.

A log chain file is the concatenation of fixed 24-byte LOG_FRAME records.
`save_chain` writes frames (ascending LSN), `load_chain` returns every valid
frame up to the first torn frame, and `append_frame` extends the chain only
when the new frame's LSN exceeds the persisted tail.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import log_replay  # noqa: E402
import txn_apply  # noqa: E402

FRAME_SIZE = 24
LSN_OFFSET = 0


class LogChainError(ValueError):
    """Raised when a log chain file cannot be extended."""


def _frame_lsn(frame: bytes) -> int:
    return int.from_bytes(frame[LSN_OFFSET : LSN_OFFSET + 8], "big")


def save_chain(path: Path, frames: list[bytes]) -> None:
    ordered = sorted(frames, key=_frame_lsn)
    path.write_bytes(b"".join(ordered))


def load_chain(path: Path) -> list[bytes]:
    raw = path.read_bytes()
    frames: list[bytes] = []
    offset = 0
    while offset + FRAME_SIZE <= len(raw):
        frame = raw[offset : offset + FRAME_SIZE]
        try:
            log_replay.verify_frame(frame)
        except log_replay.ReplayError:
            break
        frames.append(frame)
        offset += FRAME_SIZE
    return frames


def append_frame(path: Path, frame: bytes) -> None:
    existing = load_chain(path)
    if existing and _frame_lsn(frame) <= _frame_lsn(existing[-1]):
        raise LogChainError(
            f"frame LSN {_frame_lsn(frame)} does not exceed the persisted tail "
            f"{_frame_lsn(existing[-1])}"
        )
    with path.open("ab") as handle:
        handle.write(frame)


def _tx_record(tx_id: int, lsn: int, state: int) -> bytes:
    buf = bytearray(24)
    buf[0:2] = (1).to_bytes(2, "big")
    buf[2:4] = state.to_bytes(2, "big")
    buf[4:12] = tx_id.to_bytes(8, "big")
    buf[12:16] = (0).to_bytes(4, "big")
    buf[16:24] = lsn.to_bytes(8, "big")
    return bytes(buf)


def _stamp_crc(record: bytes, payload: bytes) -> bytes:
    """Recompute the record crc over its bytes and the payload."""
    body = record[28:32] + record[:24] + payload
    out = bytearray(record)
    out[24:28] = (sum(body) & 0xFFFFFFFF).to_bytes(4, "big")
    return bytes(out)


def apply_fixture_chain(target: bytes, frames: list[bytes],
                        payload_records: list[bytes], payload: bytes):
    """Apply payload records with the fixture frames as the transaction log."""
    tx_id = int.from_bytes(payload_records[0][20:24], "big") if payload_records else 0
    tx = _tx_record(tx_id, _frame_lsn(frames[0]) if frames else 0, 1)
    records = [(_stamp_crc(record, payload), payload) for record in payload_records]
    return txn_apply.apply_logged(target, frames, [tx], records)


def undo_fixture_chain(result) -> bytes:
    """Roll the target back to its pre-apply bytes using the undo history."""
    out = bytearray(result.target)
    for entry in reversed(result.undo):
        start = entry["offset"]
        before = entry["before"]
        out[start : start + len(before)] = before
    return bytes(out)
