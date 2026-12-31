"""Tier C: reparse point header and target data.

A REPARSE_POINT is 8 bytes big-endian: reparse_tag u32 at 0,
reparse_data_length u16 at 4, reserved u16 at 6 (must be zero). The target
data follows the header for exactly reparse_data_length bytes.
"""

from __future__ import annotations

HEADER_SIZE = 8
TAG_SYMLINK = 2684354572
TAG_MOUNT_POINT = 2684354563


class ReparseError(ValueError):
    """Raised when a reparse point record is not valid."""


def tag(record: bytes) -> int:
    if len(record) < HEADER_SIZE:
        raise ReparseError("record is shorter than the reparse point header")
    return int.from_bytes(record[0:4], "big")


def target(record: bytes) -> bytes:
    """Return the reparse data that follows the header."""
    if len(record) < HEADER_SIZE:
        raise ReparseError("record is shorter than the reparse point header")
    if int.from_bytes(record[6:8], "big") != 0:
        raise ReparseError("reserved bytes are not zero-filled")
    length = int.from_bytes(record[4:6], "big")
    end = HEADER_SIZE + length
    if end > len(record):
        raise ReparseError(
            f"declared reparse data of {length} bytes exceeds the {len(record)}-byte record"
        )
    return record[HEADER_SIZE:end]


def is_symlink(record: bytes) -> bool:
    return tag(record) == TAG_SYMLINK
