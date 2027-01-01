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


TX_RECORD_SIZE = 24
FRAME_SIZE = 24
COMMIT_FLAG = 1
ROLLBACK_FLAG = 2
ISOLATION_SERIALIZABLE = 0


class TxError(ValueError):
    """Raised when a transaction-manager operation is not allowed."""


def _frame(lsn: int, flags: int) -> bytes:
    buf = bytearray(FRAME_SIZE)
    buf[0:8] = lsn.to_bytes(8, "big")
    buf[8:12] = (0).to_bytes(4, "big")
    buf[12:16] = (8).to_bytes(4, "big")
    buf[18:20] = flags.to_bytes(2, "big")
    body = bytes(buf[18:]) + bytes(buf[:16])
    buf[16:18] = (sum(body) & 0xFFFF).to_bytes(2, "big")
    return bytes(buf)


def _record(tx_id: int, state: int, lsn: int, isolation: int) -> bytes:
    buf = bytearray(TX_RECORD_SIZE)
    buf[0:2] = (1).to_bytes(2, "big")
    buf[2:4] = state.to_bytes(2, "big")
    buf[4:12] = tx_id.to_bytes(8, "big")
    buf[12:16] = isolation.to_bytes(4, "big")
    buf[16:24] = lsn.to_bytes(8, "big")
    return bytes(buf)


class TransactionManager:
    """Drives begin/commit/rollback over the log frames of its transactions.

    Begin creates an active TXF_TRANSACTION record at its start LSN; commit and
    rollback append the closing LOG_FRAME (flags 1 and 2) and move the record
    to its final state. Only an active transaction may be closed, a transaction
    id may be begun once, and every LSN written (begin or closing frame) is
    strictly greater than the last LSN the manager has written.
    """

    def __init__(self) -> None:
        self._records: dict[int, bytes] = {}
        self._order: list[int] = []
        self._frames: list[bytes] = []
        self._last_lsn: int | None = None

    def _check_lsn(self, lsn: int) -> None:
        if lsn < 0:
            raise TxError(f"lsn {lsn} must not be negative")
        if self._last_lsn is not None and lsn <= self._last_lsn:
            raise TxError(f"lsn {lsn} is not after the last written lsn {self._last_lsn}")
        self._last_lsn = lsn

    def begin(self, tx_id: int, lsn: int, isolation: int = ISOLATION_SERIALIZABLE) -> bytes:
        if tx_id in self._records:
            raise TxError(f"transaction {tx_id} has already begun")
        if isolation not in ISOLATION_VALUES:
            raise TxError(f"isolation_level {isolation} is not an enumerated value")
        self._check_lsn(lsn)
        record = _record(tx_id, 0, lsn, isolation)
        self._records[tx_id] = record
        self._order.append(tx_id)
        return record

    def _close(self, tx_id: int, lsn: int, flag: int, state: int) -> bytes:
        record = self._records.get(tx_id)
        if record is None:
            raise TxError(f"transaction {tx_id} is not known")
        if not can_transition(state_of(record), STATE_NAMES[state]):
            raise TxError(
                f"transaction {tx_id} in state {state_of(record)} can not move to "
                f"{STATE_NAMES[state]}"
            )
        self._check_lsn(lsn)
        self._frames.append(_frame(lsn, flag))
        updated = _record(
            tx_id, state, int.from_bytes(record[16:24], "big"),
            int.from_bytes(record[12:16], "big"),
        )
        self._records[tx_id] = updated
        return updated

    def commit(self, tx_id: int, lsn: int) -> bytes:
        return self._close(tx_id, lsn, COMMIT_FLAG, 1)

    def rollback(self, tx_id: int, lsn: int) -> bytes:
        return self._close(tx_id, lsn, ROLLBACK_FLAG, 2)

    def records(self) -> list[bytes]:
        return [self._records[ident] for ident in self._order]

    def frames(self) -> list[bytes]:
        return list(self._frames)
