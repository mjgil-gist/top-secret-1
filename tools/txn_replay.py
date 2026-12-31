"""Tier C: transaction outcome from replayed log frames.

A TXF_TRANSACTION record is 24 bytes: version u16, tx_state u16, tx_id u64,
isolation_level u32, log_frame_lsn u64 (big-endian). The transaction starts at
its log_frame_lsn; the first closing frame at or after that LSN decides the
outcome: LOG_FRAME.flags == 1 means committed, flags == 2 means rolled back.
Frames before the start LSN are ignored and a torn frame stops the replay.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import log_replay  # noqa: E402

TX_LSN_OFFSET = 16
COMMIT_FLAG = 1
ROLLBACK_FLAG = 2
FLAGS_OFFSET = 18


def _tx_lsn(tx: bytes) -> int:
    if len(tx) < 24:
        raise ValueError("transaction record is shorter than 24 bytes")
    return int.from_bytes(tx[TX_LSN_OFFSET : TX_LSN_OFFSET + 8], "big")


def _frame_flags(frame: bytes) -> int:
    return int.from_bytes(frame[FLAGS_OFFSET : FLAGS_OFFSET + 2], "big")


def outcome(frames: list[bytes], tx: bytes) -> str:
    """Return committed, rolled_back or active for the transaction record."""
    start = _tx_lsn(tx)
    applied, _dropped = log_replay.replay_until_torn(frames)
    for frame in applied:
        if log_replay.frame_lsn(frame) < start:
            continue
        flags = _frame_flags(frame)
        if flags == COMMIT_FLAG:
            return "committed"
        if flags == ROLLBACK_FLAG:
            return "rolled_back"
    return "active"
