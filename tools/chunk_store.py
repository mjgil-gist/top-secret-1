"""Tier C: dedup chunk store keyed by the chunk digest prefix.

`ChunkStore.put(chunk)` returns a 24-byte DEDUP_CHUNK_RECORD (chunk_offset u64,
chunk_length u32, hash_algorithm u32 = 0 (SHA-256), hash_prefix [u8;8]) shared
by every identical chunk. `lookup(chunk)` returns the matching record or None.
"""

from __future__ import annotations

import hashlib

SHA256 = 0
PREFIX_SIZE = 8
RECORD_SIZE = 24


class ChunkStore:
    def __init__(self) -> None:
        self._records: dict[bytes, bytes] = {}

    def __len__(self) -> int:
        return len(self._records)

    @staticmethod
    def _prefix(chunk: bytes) -> bytes:
        return hashlib.sha256(chunk).digest()[:PREFIX_SIZE]

    def put(self, chunk: bytes) -> bytes:
        prefix = self._prefix(chunk)
        existing = self._records.get(prefix)
        if existing is not None:
            return existing
        record = bytearray(RECORD_SIZE)
        record[0:8] = (0).to_bytes(8, "big")
        record[8:12] = len(chunk).to_bytes(4, "big")
        record[12:16] = SHA256.to_bytes(4, "big")
        record[16:24] = prefix
        stored = bytes(record)
        self._records[prefix] = stored
        return stored

    def lookup(self, chunk: bytes) -> bytes | None:
        return self._records.get(self._prefix(chunk))
