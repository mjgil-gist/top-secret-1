"""Parser for the abstract layout-definition subset stored under schema/.

The schema directory is the single source of truth for layout structure. This
module only understands the small declarative subset used there:

    // free-form comment (may reference UNK-nnnn identifiers)
    struct NAME @0xBASE size N {
      0xOFF   TYPE   field_name   ; PROVENANCE
    }

TYPE is either a scalar width (u8, u16, u32, u64, i8, i16, i32, i64) or a
fixed-length array `[u8; N]`. PROVENANCE is one of DOC, OBS, INF or an
UNK-nnnn identifier. Nothing here interprets payload values; values live in
code, documents stay abstract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

SCALAR_SIZES: Dict[str, int] = {
    "u8": 1,
    "i8": 1,
    "u16": 2,
    "i16": 2,
    "u32": 4,
    "i32": 4,
    "u64": 8,
    "i64": 8,
}

PROVENANCE_TAGS = ("DOC", "OBS", "INF")
UNK_RE = re.compile(r"^UNK-(\d{4})$")
UNK_ID_RE = re.compile(r"\bUNK-\d{4}\b")

STRUCT_RE = re.compile(
    r"^struct\s+([A-Za-z_][A-Za-z0-9_]*)\s+@\s*(0x[0-9A-Fa-f]+)\s+size\s+(\d+)\s*\{\s*$"
)
FIELD_RE = re.compile(
    r"^\s*(0x[0-9A-Fa-f]+|\d+)\s+"
    r"(\[[A-Za-z0-9]+\s*;\s*\d+\]|[A-Za-z][A-Za-z0-9]*)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*;\s*"
    r"([A-Za-z0-9_-]+)\s*(.*)$"
)
CLOSE_RE = re.compile(r"^\s*\}\s*$")


class SchemaError(Exception):
    """Raised when a schema file cannot be parsed at all."""


@dataclass
class Field:
    name: str
    type_repr: str
    offset: int
    size: int
    provenance: str
    line: int
    trailing: str = ""

    @property
    def end(self) -> int:
        return self.offset + self.size


@dataclass
class Struct:
    name: str
    base: int
    size: int
    path: str
    line: int
    fields: List[Field] = field(default_factory=list)
    unk_refs: Dict[str, int] = field(default_factory=dict)  # id -> line

    def field_named(self, name: str) -> Optional[Field]:
        for f in self.fields:
            if f.name == name:
                return f
        return None

    @property
    def end(self) -> int:
        return self.base + self.size


def type_size(type_repr: str) -> Optional[int]:
    """Return the byte width of a declared type, or None if unrecognised."""
    t = type_repr.replace(" ", "")
    if t in SCALAR_SIZES:
        return SCALAR_SIZES[t]
    if t.startswith("[") and t.endswith("]"):
        inner = t[1:-1]
        if ";" not in inner:
            return None
        elem, count = inner.split(";", 1)
        if elem not in SCALAR_SIZES or not count.isdigit():
            return None
        return SCALAR_SIZES[elem] * int(count)
    return None


def parse_idl(path: Path, rel_path: Optional[str] = None) -> List[Struct]:
    """Parse one .idl file. Raises SchemaError on malformed input."""
    text = path.read_text(encoding="utf-8")
    structs: List[Struct] = []
    current: Optional[Struct] = None
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("//", 1)[0].rstrip()
        comment = raw.split("//", 1)[1] if "//" in raw else ""
        if current is None:
            m = STRUCT_RE.match(line)
            if m:
                current = Struct(
                    name=m.group(1),
                    base=int(m.group(2), 0),
                    size=int(m.group(3)),
                    path=rel_path or str(path),
                    line=lineno,
                )
                _collect_unks(current, comment, lineno)
                continue
            if line.strip() and not line.strip().startswith(";"):
                raise SchemaError(
                    f"{rel_path or path}:{lineno}: unexpected text outside struct: {line.strip()}"
                )
            continue

        _collect_unks(current, comment, lineno)
        if CLOSE_RE.match(line):
            structs.append(current)
            current = None
            continue
        if not line.strip():
            continue
        m = FIELD_RE.match(line)
        if not m:
            raise SchemaError(f"{rel_path or path}:{lineno}: malformed field: {line.strip()}")
        size = type_size(m.group(2))
        if size is None:
            raise SchemaError(f"{rel_path or path}:{lineno}: unknown type: {m.group(2)}")
        current.fields.append(
            Field(
                name=m.group(3),
                type_repr=m.group(2),
                offset=int(m.group(1), 0),
                size=size,
                provenance=m.group(4),
                line=lineno,
                trailing=m.group(5).strip(),
            )
        )

    if current is not None:
        raise SchemaError(f"{rel_path or path}: unterminated struct {current.name}")
    return structs


def _collect_unks(struct: Struct, comment: str, lineno: int) -> None:
    for unk in UNK_ID_RE.findall(comment):
        struct.unk_refs.setdefault(unk, lineno)


def load_schema(root: Path) -> tuple[List[Struct], List[str]]:
    """Parse every .idl under schema/. Returns (structs, errors)."""
    structs: List[Struct] = []
    errors: List[str] = []
    schema_dir = root / "schema"
    for path in sorted(schema_dir.glob("*.idl")):
        rel = path.relative_to(root).as_posix()
        try:
            structs.extend(parse_idl(path, rel))
        except SchemaError as exc:
            errors.append(str(exc))
    if not structs and not errors:
        errors.append("schema: no struct definitions found")
    names = [s.name for s in structs]
    for name in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"schema: duplicate struct name {name}")
    return structs, errors


def load_registry(root: Path) -> List[Dict[str, str]]:
    return _load_tsv(root / "invariants" / "registry.tsv")


def load_unknowns(root: Path) -> List[Dict[str, str]]:
    return _load_tsv(root / "invariants" / "unknowns.tsv")


def _load_tsv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise SchemaError(f"missing registry file: {path.name}")
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        raise SchemaError(f"{path.name}: empty")
    header = lines[0].split("\t")
    rows: List[Dict[str, str]] = []
    for i, ln in enumerate(lines[1:], start=2):
        cells = ln.split("\t")
        if len(cells) != len(header):
            raise SchemaError(
                f"{path.name}:{i}: expected {len(header)} columns, found {len(cells)}"
            )
        rows.append(dict(zip(header, cells)))
    return rows


def valid_provenance(tag: str, unknown_ids: Optional[set] = None) -> bool:
    if tag in PROVENANCE_TAGS:
        return True
    m = UNK_RE.match(tag)
    if not m:
        return False
    return unknown_ids is None or tag in unknown_ids
