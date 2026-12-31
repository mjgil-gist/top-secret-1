"""Tier C: end-to-end logged transaction application.

`apply_logged(target, frames, txs, records)` combines replay and redo:

* frames are replayed with `log_replay.replay_until_torn`;
* the transactions that committed (in LSN order) determine which redo records
  apply — a record belongs to the transaction named in its transaction_id;
* if the frame stream ends with a torn frame, nothing is applied and the
  original target is returned (partial application rolled back);
* the return value carries the resulting target, the counts of applied and
  skipped records and the undo history.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import log_replay  # noqa: E402
import log_undo  # noqa: E402
import replay_apply  # noqa: E402

TX_ID_OFFSET = 20


@dataclass
class LoggedResult:
    target: bytes
    applied_records: int = 0
    skipped_records: int = 0
    undo: list[dict] = field(default_factory=list)


def _record_tx_id(record: bytes) -> int:
    return int.from_bytes(record[TX_ID_OFFSET : TX_ID_OFFSET + 4], "big")


def apply_logged(target: bytes, frames: list[bytes], txs: list[bytes],
                 records: list[tuple[bytes, bytes]]) -> LoggedResult:
    """Apply the redo records of committed transactions, rolling back on a torn tail."""
    try:
        applied, _dropped = log_replay.replay_until_torn(frames)
    except log_replay.ReplayError:
        applied = []
    torn = len(applied) < len(frames)
    committed, _skipped_txs = replay_apply.apply(frames, txs)
    committed_ids = set()
    for tx in committed:
        committed_ids.add(int.from_bytes(tx[4:12], "big"))
    to_apply: list[tuple[bytes, bytes]] = []
    skipped = 0
    for record, payload in records:
        if _record_tx_id(record) in committed_ids:
            to_apply.append((record, payload))
        else:
            skipped += 1
    if torn or not to_apply:
        return LoggedResult(target=target, applied_records=0,
                            skipped_records=len(records))
    result = log_undo.apply_with_undo(target, to_apply)
    return LoggedResult(
        target=result.target,
        applied_records=len(to_apply),
        skipped_records=skipped,
        undo=result.undo,
    )
