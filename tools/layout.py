"""Shared byte view over a declared struct instance.

Field accessors read only from the schema-declared offsets and widths, with
big-endian integers and signed interpretation for `i*` types.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402

INT_FORMATS = {1: ("b", "B"), 2: ("h", "H"), 4: ("i", "I"), 8: ("q", "Q")}


class View:
    """Byte view of one struct instance with field accessors."""

    def __init__(
        self,
        struct: idl.Struct,
        data: bytes,
        root: "Path | None" = None,
        unit_limit: "int | None" = None,
    ) -> None:
        self.struct = struct
        self.data = data
        self.root = root
        self.unit_limit = unit_limit

    def raw(self, name: str) -> bytes:
        f = self.struct.field_named(name)
        if f is None:
            raise KeyError(f"schema: struct {self.struct.name} has no field {name}")
        if f.end > len(self.data):
            raise ValueError(f"data too short for {self.struct.name}.{name}")
        return self.data[f.offset : f.end]

    def integer(self, name: str) -> int:
        f = self.struct.field_named(name)
        if f is None:
            raise KeyError(f"schema: struct {self.struct.name} has no field {name}")
        raw = self.raw(name)
        signed, unsigned = INT_FORMATS[f.size]
        fmt = signed if f.type_repr.startswith("i") else unsigned
        return int.from_bytes(raw, "big", signed=(fmt == signed))
