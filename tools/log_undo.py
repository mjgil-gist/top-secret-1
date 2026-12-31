"""Tier C: apply redo payload records while keeping an undo history.

`apply_with_undo(target, records)` applies each (record, payload) pair and
records, per record, the byte range it touched and the bytes that were there
before. `rollback(result)` reverses the history in order and returns the
original target.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import log_redo  # noqa: E402

TARGET_OFFSET_OFFSET = 4
TARGET_RANGE_OFFSET = 12
OP_KIND_OFFSET = 0
OP_WRITE = 0


@dataclass
class ApplyResult:
    target: bytes
    undo: list[dict] = field(default_factory=list)


def _touched_range(record: bytes, payload: bytes) -> tuple[int, int]:
    offset = int.from_bytes(record[TARGET_OFFSET_OFFSET : TARGET_OFFSET_OFFSET + 8], "big")
    range_length = int.from_bytes(record[TARGET_RANGE_OFFSET : TARGET_RANGE_OFFSET + 8], "big")
    op_kind = int.from_bytes(record[OP_KIND_OFFSET : OP_KIND_OFFSET + 2], "big")
    if op_kind == OP_WRITE:
        return offset, offset + len(payload)
    return offset, offset + range_length


def apply_with_undo(target: bytes, records: list[tuple[bytes, bytes]]) -> ApplyResult:
    """Apply the records in order and keep a per-record undo history."""
    current = target
    undo: list[dict] = []
    for record, payload in records:
        start, end = _touched_range(record, payload)
        before = current[start:end]
        current = log_redo.apply(current, record, payload)
        undo.append({"offset": start, "before": before})
    return ApplyResult(target=current, undo=undo)


def rollback(result: ApplyResult) -> bytes:
    """Restore the bytes saved in the undo history, newest first."""
    out = bytearray(result.target)
    for entry in reversed(result.undo):
        start = entry["offset"]
        before = entry["before"]
        out[start : start + len(before)] = before
    return bytes(out)
