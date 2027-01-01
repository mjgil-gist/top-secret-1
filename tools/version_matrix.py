"""Tier C: version/build feature matrix.

`schema/version_matrix.json` lists each supported header version (major,
minor) and the feature identifiers it declares. `rows` returns the entries,
`supports` answers whether a version declares a feature, and `requires`
raises when asked about a feature the matrix does not know.
"""

from __future__ import annotations

import json
from pathlib import Path

MATRIX_REL = "schema/version_matrix.json"


class VersionError(KeyError):
    """Raised when a version or feature is not present in the matrix."""


def _load(root: Path) -> list[dict]:
    path = root / MATRIX_REL
    if not path.exists():
        raise VersionError(f"{MATRIX_REL} is missing")
    return json.loads(path.read_text(encoding="utf-8")).get("versions", [])


def rows(root: Path) -> list[dict]:
    return _load(root)


def _entry(root: Path, major: int, minor: int) -> dict:
    for entry in _load(root):
        if entry.get("major") == major and entry.get("minor") == minor:
            return entry
    raise VersionError(f"version {major}.{minor} is not declared")


def _known_features(root: Path) -> set[str]:
    return {f for entry in _load(root) for f in entry.get("features", [])}


def supports(root: Path, major: int, minor: int, feature: str) -> bool:
    """Return True when the declared version lists the feature.

    An undeclared version supports nothing.
    """
    for entry in _load(root):
        if entry.get("major") == major and entry.get("minor") == minor:
            return feature in set(entry.get("features", []))
    return False


def struct_supported(root: Path, major: int, minor: int, struct_name: str) -> bool:
    """Return True when the declared version lists the struct."""
    for entry in _load(root):
        if entry.get("major") == major and entry.get("minor") == minor:
            return struct_name in set(entry.get("structs", []))
    return False


def builds(root: Path) -> list[dict]:
    """Return the build table declared by the version matrix."""
    path = root / MATRIX_REL
    if not path.exists():
        raise VersionError(f"{MATRIX_REL} is missing")
    return json.loads(path.read_text(encoding="utf-8")).get("builds", [])


def build_version(root: Path, build: int) -> tuple[int, int] | None:
    """Return (major, minor) for a build number, or None when unknown."""
    for entry in builds(root):
        if entry.get("build") == build:
            return int(entry["major"]), int(entry["minor"])
    return None


def resolve(root: Path, major: int, minor: int) -> tuple[str, ...]:
    """Return the features of a declared version, or an empty tuple."""
    for entry in _load(root):
        if entry.get("major") == major and entry.get("minor") == minor:
            return tuple(entry.get("features", []))
    return ()


def resolve_by_build(root: Path, build: int) -> tuple[str, ...]:
    """Return the features for a build number, or an empty tuple."""
    version = build_version(root, build)
    if version is None:
        return ()
    return resolve(root, version[0], version[1])


def requires(root: Path, major: int, minor: int, feature: str) -> None:
    """Raise VersionError when the feature is not known or not supported."""
    if feature not in _known_features(root):
        raise VersionError(f"feature {feature!r} is not in the version matrix")
    if not supports(root, major, minor, feature):
        raise VersionError(f"version {major}.{minor} does not support {feature!r}")


def build_traits(root: Path, build: int) -> tuple[str, ...]:
    """Return the declared behaviour traits of a build, or an empty tuple."""
    for entry in builds(root):
        if entry.get("build") == build:
            return tuple(entry.get("traits", []))
    return ()


def behaviour(root: Path, build: int, trait: str) -> bool:
    """Return True when the declared build carries the trait.

    A build that is not declared in the build table carries no traits.
    """
    return trait in set(build_traits(root, build))
