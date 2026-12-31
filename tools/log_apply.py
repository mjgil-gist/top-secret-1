"""Tier C: apply a replayed log to a target through committed transaction payloads.

`apply_log(frames, txs, payloads, target)` replays the frames, keeps the
transactions whose outcome is "committed" (in start-LSN order), and applies
each transaction's redo payload records to the target with undo history. Any
failure while applying a payload raises ApplyError and leaves the caller's
target untouched.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import log_redo  # noqa: E402
import log_undo  # noqa: E402
import replay_apply  # noqa: E402


class ApplyError(ValueError):
    """Raised when a replayed transaction payload cannot be applied."""


def _tx_id(tx: bytes) -> int:
    return int.from_bytes(tx[4:12], "big")


def apply_log(
    frames: list[bytes],
    txs: list[bytes],
    payloads: dict[int, list[tuple[bytes, bytes]]],
    target: bytes,
) -> tuple[bytes, int]:
    """Return (target after committed payloads, skipped transaction count)."""
    committed, skipped = replay_apply.apply(frames, txs)
    current = target
    for tx in committed:
        records = payloads.get(_tx_id(tx), [])
        if not records:
            continue
        try:
            result = log_undo.apply_with_undo(current, records)
        except log_redo.RedoError as exc:
            raise ApplyError(str(exc)) from exc
        current = result.target
    return current, skipped
