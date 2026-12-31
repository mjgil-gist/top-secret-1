"""Tier B transitions: allocation and deallocation on a cluster bitmap.

A bitmap is a sequence of bytes holding one bit per cluster, least
significant bit first within each byte. Bits past `cluster_count` are padding
and are ignored. `allocate` picks the lowest free cluster indices and marks
them used; `deallocate` clears them again.
"""

from __future__ import annotations


class BitmapError(ValueError):
    """Raised when a bitmap request is invalid."""


class NoSpaceError(BitmapError):
    """Raised when the bitmap has fewer free clusters than requested."""


def _check_layout(data: bytes, cluster_count: int) -> None:
    if cluster_count <= 0:
        raise BitmapError(f"cluster_count must be positive, got {cluster_count}")
    if len(data) * 8 < cluster_count:
        raise BitmapError(
            f"{len(data)} bytes hold {len(data) * 8} bits, fewer than {cluster_count} clusters"
        )


def _used(data: bytes, index: int) -> bool:
    return bool(data[index // 8] & (1 << (index % 8)))


def free_clusters(data: bytes, cluster_count: int) -> int:
    """Return how many clusters below cluster_count are free."""
    _check_layout(data, cluster_count)
    return sum(1 for i in range(cluster_count) if not _used(data, i))


def allocate(data: bytes, cluster_count: int, count: int) -> tuple[list[int], bytes]:
    """Allocate `count` clusters, returning (cluster indices, updated bitmap)."""
    _check_layout(data, cluster_count)
    if count <= 0:
        raise BitmapError(f"allocation count must be positive, got {count}")
    out = bytearray(data)
    picked: list[int] = []
    for index in range(cluster_count):
        if len(picked) == count:
            break
        if _used(out, index):
            continue
        out[index // 8] |= 1 << (index % 8)
        picked.append(index)
    if len(picked) < count:
        raise NoSpaceError(
            f"requested {count} cluster(s) but only {len(picked)} free cluster(s) exist"
        )
    return picked, bytes(out)


def deallocate(data: bytes, cluster_count: int, indexes: list[int]) -> bytes:
    """Free the given cluster indices, returning the updated bitmap."""
    _check_layout(data, cluster_count)
    out = bytearray(data)
    for index in indexes:
        if index < 0 or index >= cluster_count:
            raise BitmapError(f"cluster index {index} is outside 0..{cluster_count - 1}")
        if not _used(out, index):
            raise BitmapError(f"cluster index {index} is already free")
        out[index // 8] &= ~(1 << (index % 8)) & 0xFF
    return bytes(out)
