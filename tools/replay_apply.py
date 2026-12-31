"""Tier C: apply committed transactions from a replayed log stream.

`apply(frames, txs)` replays the frames (stopping at the first torn frame) and
returns the transactions whose closing frame decides "committed", in ascending
start-LSN order. Rolled-back and active transactions are skipped and counted.
Duplicate transaction ids are rejected.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import txn_replay  # noqa: E402

TX_ID_OFFSET = 4
TX_LSN_OFFSET = 16


class ApplyError(ValueError):
    """Raised when the transaction set cannot be applied."""


def _tx_id(tx: bytes) -> int:
    return int.from_bytes(tx[TX_ID_OFFSET : TX_ID_OFFSET + 8], "big")


def _tx_lsn(tx: bytes) -> int:
    return int.from_bytes(tx[TX_LSN_OFFSET : TX_LSN_OFFSET + 8], "big")


def apply(frames: list[bytes], txs: list[bytes]) -> tuple[list[bytes], int]:
    """Return (applied transactions in LSN order, skipped count)."""
    seen: set[int] = set()
    for tx in txs:
        ident = _tx_id(tx)
        if ident in seen:
            raise ApplyError(f"duplicate transaction id {ident}")
        seen.add(ident)
    ordered = sorted(txs, key=_tx_lsn)
    applied: list[bytes] = []
    skipped = 0
    for tx in ordered:
        if txn_replay.outcome(frames, tx) == "committed":
            applied.append(tx)
        else:
            skipped += 1
    return applied, skipped
