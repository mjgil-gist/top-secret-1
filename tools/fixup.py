"""Update-sequence (fixup) rules for sector-aligned record images.

A record ends each sector with an update sequence number (USN). The record
header carries the USN followed by the saved original tail values for every
sector. `verify` checks the arrangement; `apply` restores the saved tails.

Little-endian 16-bit values; the sector size is a parameter (512 by default).
"""

from __future__ import annotations

SECTOR_SIZE = 512


class FixupError(ValueError):
    """Raised when a record violates the update-sequence rules."""


def _validate(data: bytes, usa_offset: int, usa_count: int, sector_size: int) -> None:
    if len(data) < sector_size:
        raise FixupError("record shorter than one sector")
    if usa_count < 2:
        raise FixupError(f"usa_count {usa_count} must be at least 2")
    sector_count = len(data) // sector_size
    if usa_count != sector_count + 1:
        raise FixupError(
            f"usa_count {usa_count} does not match {sector_count} sector(s) plus one USN"
        )
    if usa_offset < 0 or usa_offset + 2 * usa_count > len(data):
        raise FixupError(
            f"update sequence array at {usa_offset} with count {usa_count} overruns the record"
        )


def update_sequence_number(data: bytes, usa_offset: int) -> int:
    """Return the 16-bit update sequence number stored at usa_offset."""
    return int.from_bytes(data[usa_offset : usa_offset + 2], "little")


def verify(data: bytes, usa_offset: int, usa_count: int, sector_size: int = SECTOR_SIZE) -> None:
    """Check the update sequence array and every sector tail. Raises FixupError."""
    _validate(data, usa_offset, usa_count, sector_size)
    usn = update_sequence_number(data, usa_offset)
    expected = usn.to_bytes(2, "little")
    for index in range(1, usa_count):
        tail = index * sector_size - 2
        if data[tail : tail + 2] != expected:
            raise FixupError(
                f"sector {index - 1} tail {data[tail:tail + 2]!r} != update sequence "
                f"number {expected!r}"
            )


def apply(data: bytes, usa_offset: int, usa_count: int, sector_size: int = SECTOR_SIZE) -> bytes:
    """Return the record with each sector tail restored from its saved value."""
    verify(data, usa_offset, usa_count, sector_size)
    restored = bytearray(data)
    for index in range(1, usa_count):
        saved = data[usa_offset + 2 * index : usa_offset + 2 * index + 2]
        tail = index * sector_size - 2
        restored[tail : tail + 2] = saved
    return bytes(restored)
