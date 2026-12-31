"""Tier C: dedup chunk record hashing.

A DEDUP_CHUNK_RECORD is 24 bytes: chunk_offset u64, chunk_length u32,
hash_algorithm u32 (0 SHA-256, 1 SHA-1), hash_prefix [u8;8]. `matches` compares
the first eight bytes of the chunk digest against the recorded prefix.
"""

from __future__ import annotations

import hashlib

HASH_PREFIX_OFFSET = 16
HASH_PREFIX_SIZE = 8
HASH_ALGORITHM_OFFSET = 12
ALGORITHMS = {0: "sha256", 1: "sha1"}


class DedupError(ValueError):
    """Raised when a dedup record cannot be evaluated."""


def matches(record: bytes, chunk: bytes) -> bool:
    """Return True when the chunk digest prefix equals the recorded prefix."""
    if len(record) < 24:
        raise DedupError("dedup record is shorter than 24 bytes")
    algorithm = int.from_bytes(record[HASH_ALGORITHM_OFFSET : HASH_ALGORITHM_OFFSET + 4], "big")
    name = ALGORITHMS.get(algorithm)
    if name is None:
        raise DedupError(f"unknown hash algorithm {algorithm}")
    digest = hashlib.new(name, chunk).digest()
    prefix = record[HASH_PREFIX_OFFSET : HASH_PREFIX_OFFSET + HASH_PREFIX_SIZE]
    return digest[:HASH_PREFIX_SIZE] == prefix
