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
