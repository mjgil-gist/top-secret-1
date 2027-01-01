"""Unified invariant API: every registry invariant id is executable by id.

`all_checks()` maps each `INV-...` identifier to the check function that
implements it, discovered from the `check_*_invariants.py` modules. `check`
runs one invariant against the fixture pinned by its registry row;
`check_with_data` runs it against caller-supplied bytes.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import idl  # noqa: E402
from layout import View  # noqa: E402

_MODULE_NAMES = [
    "check_header_invariants",
    "check_index_invariants",
    "check_run_invariants",
    "check_record_invariants",
    "check_volume_invariants",
    "check_mft_invariants",
    "check_log_invariants",
    "check_sys_invariants",
    "check_attribute_invariants",
    "check_resident_invariants",
    "check_nonresident_invariants",
    "check_naming_invariants",
    "check_index_grammar_invariants",
    "check_index_root_invariants",
    "check_meta_bitmap_invariants",
    "check_mft_header_invariants",
    "check_tierc_invariants",
    "check_tierc_features_invariants",
]


class UnknownInvariant(KeyError):
    """Raised when an identifier has no registered check."""


def _modules() -> list:
    return [importlib.import_module(name) for name in _MODULE_NAMES]


def all_checks(root: Path | None = None) -> dict[str, object]:
    """Return a mapping of invariant id to its check function.

    A check function is exposed only once the registry declares its identifier:
    an unregistered check is an annotation of a tool module, not a claim of the
    specification surface.
    """
    checks: dict[str, object] = {}
    for module in _modules():
        for ident, fn in getattr(module, "CHECKS", {}).items():
            checks.setdefault(ident, fn)
    root = root or Path(__file__).resolve().parent.parent
    try:
        declared = {row.get("id") for row in idl.load_registry(root)}
    except idl.SchemaError:
        return checks
    return {ident: fn for ident, fn in checks.items() if ident in declared}


def _owner(ident: str):
    for module in _modules():
        if ident in getattr(module, "CHECKS", {}):
            return module
    raise UnknownInvariant(ident)


def _registry_row(root: Path, ident: str) -> dict:
    try:
        rows = idl.load_registry(root)
    except idl.SchemaError as exc:
        raise UnknownInvariant(str(exc))
    for row in rows:
        if row.get("id") == ident:
            return row
    raise UnknownInvariant(ident)


def _struct_for(root: Path, fixture_ref: str) -> idl.Struct:
    import json

    manifest = json.loads((root / fixture_ref).read_text(encoding="utf-8"))
    structure = manifest.get("structure")
    structs, errors = idl.load_schema(root)
    if errors:
        raise UnknownInvariant("; ".join(errors))
    struct = next((s for s in structs if s.name == structure), None)
    if struct is None:
        raise UnknownInvariant(f"fixture structure {structure!r} is not declared")
    return struct


def check_with_data(root: Path, ident: str, data: bytes) -> list[str]:
    """Run one invariant against caller-supplied bytes."""
    module = _owner(ident)
    row = _registry_row(root, ident)
    struct = _struct_for(root, row.get("fixture", ""))
    view = View(struct, data, root=root)
    return module.CHECKS[ident](view)


def check(root: Path, ident: str) -> list[str]:
    """Run one invariant against the fixture pinned by its registry row."""
    module = _owner(ident)
    row = _registry_row(root, ident)
    fixture_ref = row.get("fixture", "")
    struct = _struct_for(root, fixture_ref)
    data = module.reproduce(root, root / fixture_ref, getattr(module, "PARAM_FLAGS", {}))
    view = View(struct, data, root=root)
    return module.CHECKS[ident](view)
