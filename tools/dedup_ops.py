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


class FixtureChunkStore:
    """A chunk store backed by a pinned DEDUP_CHUNK_RECORD image.

    The record declares the chunk offset, the chunk length, the hash algorithm
    and the digest prefix shared by every deduplicated chunk. A chunk is served
    when its length equals the recorded chunk length and its digest prefix
    equals the recorded prefix under the recorded algorithm.
    """

    def __init__(self, record: bytes) -> None:
        if len(record) < 24:
            raise DedupError("dedup record is shorter than 24 bytes")
        algorithm = int.from_bytes(record[12:16], "big")
        if algorithm not in ALGORITHMS:
            raise DedupError(f"unknown hash algorithm {algorithm}")
        self.record = bytes(record)
        self.chunk_offset = int.from_bytes(record[0:8], "big")
        self.chunk_length = int.from_bytes(record[8:12], "big")
        self.hash_algorithm = algorithm
        self._prefix = record[16:24]

    @property
    def algorithm_name(self) -> str:
        return ALGORITHMS[self.hash_algorithm]

    def serves(self, chunk: bytes) -> bool:
        if len(chunk) != self.chunk_length:
            return False
        digest = hashlib.new(self.algorithm_name, chunk).digest()
        return digest[:HASH_PREFIX_SIZE] == self._prefix

    def lookup(self, chunk: bytes) -> bytes | None:
        return self.record if self.serves(chunk) else None
