"""Tier C: TxF transaction state consistency and transition matrix.

A TXF_TRANSACTION is 24 bytes: version u16 at 0, tx_state u16 at 2 (0 active,
1 committed, 2 rolled back), tx_id u64 at 4, isolation_level u32 at 12 (0
serializable, 1 read committed), log_frame_lsn u64 at 16.
"""

from __future__ import annotations

STATE_NAMES = {0: "active", 1: "committed", 2: "rolled_back"}
ISOLATION_VALUES = {0, 1}
ALLOWED_TRANSITIONS = {
    ("active", "committed"),
    ("active", "rolled_back"),
}


def state_of(record: bytes) -> str:
    if len(record) < 24:
        raise ValueError("transaction record is shorter than 24 bytes")
    raw = int.from_bytes(record[2:4], "big")
    return STATE_NAMES.get(raw, f"unknown:{raw}")


def consistent(record: bytes, outcome: str) -> list[str]:
    """Report every way the record disagrees with the replayed outcome."""
    problems: list[str] = []
    if len(record) < 24:
        return ["transaction record is shorter than 24 bytes"]
    state = state_of(record)
    if state != outcome:
        problems.append(f"tx_state {state} does not match outcome {outcome}")
    isolation = int.from_bytes(record[12:16], "big")
    if isolation not in ISOLATION_VALUES:
        problems.append(f"isolation_level {isolation} is not an enumerated value")
    if int.from_bytes(record[4:12], "big") == 0:
        problems.append("tx_id must be non-zero")
    return problems


def can_transition(before: str, after: str) -> bool:
    """Only active transactions may commit or roll back."""
    return (before, after) in ALLOWED_TRANSITIONS
