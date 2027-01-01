"""Tier C: quota accounting on QUOTA_RECORD entries.

A QUOTA_RECORD is 28 bytes, big-endian: owner_security_id u32 at 0,
quota_limit u64 at 4, quota_used u64 at 12, flags u32 at 20 (bit 2 marks an
exceeded quota), reserved u32 at 24. `charge` adds usage when the limit
allows; `credit` releases usage; `enforce` records the exceeded flag when a
charge is refused.
"""

from __future__ import annotations

LIMIT_OFFSET = 4
USED_OFFSET = 12
FLAGS_OFFSET = 20
RECORD_SIZE = 28
FLAG_EXCEEDED = 2


def _u64(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 8], "big")


def _u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "big")


def _check(record: bytes) -> None:
    if len(record) < RECORD_SIZE:
        raise ValueError(f"quota record of {len(record)} bytes is shorter than {RECORD_SIZE}")


def fits(record: bytes, amount: int) -> bool:
    return _u64(record, USED_OFFSET) + amount <= _u64(record, LIMIT_OFFSET)


def charge(record: bytes, amount: int) -> tuple[bytes, bool]:
    """Charge `amount` when it fits; return (record, allowed)."""
    _check(record)
    if not fits(record, amount):
        return record, False
    out = bytearray(record)
    out[USED_OFFSET : USED_OFFSET + 8] = (_u64(record, USED_OFFSET) + amount).to_bytes(8, "big")
    return bytes(out), True


def credit(record: bytes, amount: int) -> bytes:
    """Release `amount` of usage, never below zero."""
    _check(record)
    out = bytearray(record)
    used = max(_u64(record, USED_OFFSET) - amount, 0)
    out[USED_OFFSET : USED_OFFSET + 8] = used.to_bytes(8, "big")
    return bytes(out)


def enforce(record: bytes, amount: int) -> bytes:
    """Charge or, when refused, return the record with the exceeded flag set."""
    updated, allowed = charge(record, amount)
    if allowed:
        return updated
    out = bytearray(updated)
    out[FLAGS_OFFSET : FLAGS_OFFSET + 4] = (_u32(record, FLAGS_OFFSET) | FLAG_EXCEEDED).to_bytes(
        4, "big")
    return bytes(out)


def usage_ratio(record: bytes) -> float:
    _check(record)
    limit = _u64(record, LIMIT_OFFSET)
    if limit == 0:
        return 0.0
    return _u64(record, USED_OFFSET) / limit


class Writer:
    """Record-level write path that enforces the quota of every owner.

    The writer holds one QUOTA_RECORD per owner security id. A write charges
    the owner's record when the limit allows it; a write that would exceed the
    limit is refused and marks the owner's record as exceeded; a write for an
    owner that has no quota record is refused.
    """

    def __init__(self, records: list[bytes]) -> None:
        self._records: dict[int, bytes] = {}
        for record in records:
            _check(record)
            self._records[int.from_bytes(record[0:4], "big")] = bytes(record)

    def _owner_of(self, record: bytes) -> int:
        return int.from_bytes(record[0:4], "big")

    def write(self, owner: int, amount: int) -> dict:
        if amount < 0:
            raise ValueError(f"amount {amount} must not be negative")
        record = self._records.get(owner)
        if record is None:
            return {"allowed": False, "owner_security_id": owner,
                    "findings": [f"owner {owner} has no quota record"]}
        updated, allowed = charge(record, amount)
        if allowed:
            self._records[owner] = updated
            return {"allowed": True, "owner_security_id": owner, "findings": []}
        out = bytearray(record)
        out[FLAGS_OFFSET : FLAGS_OFFSET + 4] = (
            _u32(record, FLAGS_OFFSET) | FLAG_EXCEEDED).to_bytes(4, "big")
        self._records[owner] = bytes(out)
        return {"allowed": False, "owner_security_id": owner,
                "findings": [f"owner {owner} would exceed the quota limit"]}

    def apply(self, operations: list[tuple[int, int]]) -> list[dict]:
        return [self.write(owner, amount) for owner, amount in operations]

    def release(self, owner: int, amount: int) -> None:
        record = self._records.get(owner)
        if record is None:
            raise ValueError(f"owner {owner} has no quota record")
        self._records[owner] = credit(record, amount)

    def used(self, owner: int) -> int:
        record = self._records.get(owner)
        if record is None:
            raise ValueError(f"owner {owner} has no quota record")
        return _u64(record, USED_OFFSET)

    def exceeded(self, owner: int) -> bool:
        record = self._records.get(owner)
        if record is None:
            raise ValueError(f"owner {owner} has no quota record")
        return bool(_u32(record, FLAGS_OFFSET) & FLAG_EXCEEDED)

    def record(self, owner: int) -> bytes:
        record = self._records.get(owner)
        if record is None:
            raise ValueError(f"owner {owner} has no quota record")
        return record
