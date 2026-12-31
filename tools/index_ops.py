"""Tier B transitions: index node insertion and split.

An index node is a byte buffer of fixed-width 16-byte INDEX_ENTRY records
ordered ascending by the big-endian 64-bit file reference in the first eight
bytes. `insert` keeps the order, `split` returns the two halves and the median
entry that moves up to the parent.
"""

from __future__ import annotations

ENTRY_SIZE = 16


class IndexError_(ValueError):
    """Base error for index node transitions."""


class DuplicateKeyError(IndexError_):
    """Raised when an entry with the same file reference already exists."""


class IndexFullError(IndexError_):
    """Raised when the node has no room for another entry."""


def _keys(node: bytes) -> list[int]:
    if len(node) % ENTRY_SIZE != 0:
        raise IndexError_(f"node length {len(node)} is not a multiple of {ENTRY_SIZE}")
    return [int.from_bytes(node[i : i + 8], "big") for i in range(0, len(node), ENTRY_SIZE)]


def insert(node: bytes, new_entry: bytes, capacity: int | None = None) -> bytes:
    """Insert new_entry keeping the node sorted by file reference."""
    if len(new_entry) != ENTRY_SIZE:
        raise IndexError_(f"entry must be {ENTRY_SIZE} bytes")
    keys = _keys(node)
    if capacity is not None and len(keys) + 1 > capacity:
        raise IndexFullError(f"node is full at capacity {capacity}")
    new_key = int.from_bytes(new_entry[:8], "big")
    if new_key in keys:
        raise DuplicateKeyError(f"file reference {new_key} is already indexed")
    entries = [node[i : i + ENTRY_SIZE] for i in range(0, len(node), ENTRY_SIZE)]
    position = 0
    while position < len(keys) and keys[position] < new_key:
        position += 1
    entries.insert(position, new_entry)
    return b"".join(entries)


def split(node: bytes) -> tuple[bytes, bytes, bytes]:
    """Split a node into (left, median separator entry, right)."""
    keys = _keys(node)
    if len(keys) < 3:
        raise IndexError_("a node needs at least three entries to split")
    entries = [node[i : i + ENTRY_SIZE] for i in range(0, len(node), ENTRY_SIZE)]
    mid = len(entries) // 2
    return b"".join(entries[:mid]), entries[mid], b"".join(entries[mid + 1 :])
