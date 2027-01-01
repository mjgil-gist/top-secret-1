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


def resolve(record: bytes) -> bytes | None:
    """Return the symlink target, None for a mount point, reject trailing bytes."""
    length = int.from_bytes(record[4:6], "big") if len(record) >= HEADER_SIZE else 0
    end = HEADER_SIZE + length
    if len(record) < HEADER_SIZE or end > len(record):
        raise ReparseError("reparse record is shorter than its declared data")
    if end < len(record):
        raise ReparseError("reparse record has trailing bytes after its data")
    if is_symlink(record):
        return target(record)
    return None


CHAIN_RECORD_SIZE = 16


def chain_records(image: bytes) -> list[bytes]:
    """Split a reparse-chain image into fixed 16-byte records."""
    if not image:
        raise ReparseError("reparse chain image is empty")
    if len(image) % CHAIN_RECORD_SIZE:
        raise ReparseError(
            f"reparse chain image of {len(image)} bytes is not a whole number of records"
        )
    return [image[i : i + CHAIN_RECORD_SIZE]
            for i in range(0, len(image), CHAIN_RECORD_SIZE)]


def _chain_target(record: bytes) -> bytes:
    """Return the NUL-stripped target text of a chain record."""
    data = target(record)
    return data.rstrip(b"\x00")


def resolve_chain(image: bytes, max_hops: int = 8) -> bytes | None:
    """Walk a reparse chain and return the terminal target text.

    Follows numeric targets to the next record, stops with None at a mount point
    record, and rejects an out-of-range index, a cycle or a chain longer than
    max_hops.
    """
    records = chain_records(image)
    index = 0
    seen: set[int] = set()
    hops = 0
    while True:
        if index in seen:
            raise ReparseError(f"reparse chain cycle at record {index}")
        if index >= len(records):
            raise ReparseError(f"reparse chain target {index} is outside the chain")
        seen.add(index)
        hops += 1
        if hops > max_hops:
            raise ReparseError(f"reparse chain exceeded the hop limit {max_hops}")
        current = records[index]
        text = _chain_target(current)
        if tag(current) != TAG_SYMLINK:
            return None
        if text.isdigit():
            index = int(text)
            continue
        return text


def hops(image: bytes, max_hops: int = 8) -> int:
    """Number of records visited while resolving the chain."""
    records = chain_records(image)
    index = 0
    seen: set[int] = set()
    count = 0
    while True:
        if index in seen or index >= len(records):
            raise ReparseError("reparse chain does not terminate")
        if count >= max_hops:
            raise ReparseError(f"reparse chain exceeded the hop limit {max_hops}")
        seen.add(index)
        count += 1
        current = records[index]
        if tag(current) != TAG_SYMLINK:
            return count
        text = _chain_target(current)
        if not text.isdigit():
            return count
        index = int(text)
