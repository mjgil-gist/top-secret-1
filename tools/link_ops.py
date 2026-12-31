"""Tier B transitions: hard link count changes on an MFT record header.

The hard link count lives in MFT_RECORD_HEADER at offset 0x12 as a 16-bit
big-endian unsigned value. `add_link` increments it on an in-use record;
`remove_link` decrements it and reports whether the last link is gone.
"""

from __future__ import annotations

LINK_COUNT_OFFSET = 0x12
LINK_COUNT_SIZE = 2


class LinkError(ValueError):
    """Raised when a hard link transition is not allowed."""


def _check_record(data: bytes) -> None:
    if len(data) < LINK_COUNT_OFFSET + LINK_COUNT_SIZE:
        raise LinkError("record is too short to carry a hard link count")


def link_count(data: bytes) -> int:
    """Return the 16-bit hard link count of the record header."""
    _check_record(data)
    return int.from_bytes(
        data[LINK_COUNT_OFFSET : LINK_COUNT_OFFSET + LINK_COUNT_SIZE], "big"
    )


def set_link_count(data: bytes, count: int) -> bytes:
    """Return the record with the hard link count replaced."""
    _check_record(data)
    if not 0 <= count <= 0xFFFF:
        raise LinkError(f"link count {count} does not fit a 16-bit unsigned value")
    out = bytearray(data)
    out[LINK_COUNT_OFFSET : LINK_COUNT_OFFSET + LINK_COUNT_SIZE] = count.to_bytes(2, "big")
    return bytes(out)


def add_link(data: bytes) -> bytes:
    """Increment the hard link count of an in-use record."""
    count = link_count(data)
    if count == 0:
        raise LinkError("cannot add a link to a record with no links")
    if count == 0xFFFF:
        raise LinkError("hard link count is already at its maximum")
    return set_link_count(data, count + 1)


def remove_link(data: bytes) -> tuple[bytes, bool]:
    """Decrement the hard link count; report whether the last link was removed."""
    count = link_count(data)
    if count == 0:
        raise LinkError("cannot remove a link from a record with no links")
    return set_link_count(data, count - 1), count == 1
