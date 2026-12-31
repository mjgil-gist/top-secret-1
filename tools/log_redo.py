"""Tier C: apply log redo payload records to a target buffer.

A LOG_RECORD_PAYLOAD is 32 bytes: op_kind u16 (0 write payload, 1 zero range),
payload_length u16, target_offset u64, target_range_length u64,
transaction_id u32, crc u32 at 24, reserved u32. The crc is the folded byte
sum of the record bytes outside the crc field plus the payload bytes.
`apply_sequence` applies records in the given order.
"""

from __future__ import annotations

OP_KIND_OFFSET = 0
PAYLOAD_LENGTH_OFFSET = 2
TARGET_OFFSET_OFFSET = 4
TARGET_RANGE_OFFSET = 12
TRANSACTION_ID_OFFSET = 20
CRC_OFFSET = 24
CRC_SIZE = 4
RECORD_SIZE = 32
OP_WRITE = 0
OP_ZERO = 1


class RedoError(ValueError):
    """Raised when a redo payload record cannot be applied."""


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "big")


def _u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "big")


def _u64(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 8], "big")


def apply(target: bytes, record: bytes, payload: bytes) -> bytes:
    """Return the target buffer with the redo record applied."""
    if len(record) < RECORD_SIZE:
        raise RedoError(f"record of {len(record)} bytes is shorter than {RECORD_SIZE}")
    op_kind = _u16(record, OP_KIND_OFFSET)
    payload_length = _u16(record, PAYLOAD_LENGTH_OFFSET)
    offset = _u64(record, TARGET_OFFSET_OFFSET)
    range_length = _u64(record, TARGET_RANGE_OFFSET)
    crc = _u32(record, CRC_OFFSET)
    computed = sum(record[CRC_OFFSET + CRC_SIZE :] + record[:CRC_OFFSET] + payload) & 0xFFFFFFFF
    if crc != computed:
        raise RedoError(f"record crc {crc} != computed {computed}")
    if op_kind == OP_WRITE and payload_length != len(payload):
        raise RedoError(
            f"payload_length {payload_length} != payload size {len(payload)}"
        )
    if offset + range_length > len(target):
        raise RedoError(
            f"target range {offset}+{range_length} exceeds the {len(target)}-byte target"
        )
    out = bytearray(target)
    if op_kind == OP_WRITE:
        out[offset : offset + len(payload)] = payload
    elif op_kind == OP_ZERO:
        out[offset : offset + range_length] = b"\x00" * range_length
    else:
        raise RedoError(f"unknown op_kind {op_kind}")
    return bytes(out)


def apply_atomic(target: bytes, records: list[tuple[bytes, bytes]]) -> bytes:
    """Apply every record or raise without touching the caller's target.

    The caller's buffer is never modified in place: a failure raises RedoError
    and the original target remains the value the caller holds.
    """
    out = target
    for record, payload in records:
        out = apply(out, record, payload)
    return out


def apply_sequence(target: bytes, records: list[tuple[bytes, bytes]]) -> bytes:
    """Apply (record, payload) pairs in order."""
    out = target
    for record, payload in records:
        out = apply(out, record, payload)
    return out
