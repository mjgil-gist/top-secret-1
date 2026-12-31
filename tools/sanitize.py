#!/usr/bin/env python3
"""Abstract-format gate for the public repository surface.

Scans repository files (default: everything outside ignored build/output
directories) and reports files that look like they carry identifying,
confidential, or raw binary detail instead of an abstract description.

Findings never echo the matched text: the location and the rule name are
reported only, so the gate itself cannot leak what it caught.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SKIP_DIRS = {".git", "target", "tmp", "scratch", "__pycache__", ".venv"}
MAX_TEXT_BYTES = 1_000_000

_AT = "@"

# Rules are assembled from fragments so this file does not match itself.
RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "email-address",
        re.compile("[A-Za-z0-9._%+-]+" + re.escape(_AT) + "[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)+"),
    ),
    (
        "absolute-user-path",
        re.compile("(?:/(?:home|Users)/[A-Za-z0-9._-]+|[A-Za-z]:\\\\[A-Za-z0-9._-]+)"),
    ),
    (
        "ipv4-literal",
        re.compile("(?:\\d{1,3}\\.){3}\\d{1,3}"),
    ),
    (
        "credential-token",
        re.compile("(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,})"),
    ),
    (
        "private-key-block",
        re.compile("BEGIN [A-Z ]*PRIVATE KEY"),
    ),
    (
        "long-encoded-blob",
        re.compile("[A-Za-z0-9+/=]{" + str(160) + ",}"),
    ),
    (
        "hosted-url",
        re.compile("https?://", re.IGNORECASE),
    ),
]


def iter_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            out.append(Path(dirpath) / name)
    return out


EXEMPT_FILES = {"LICENSE", "reports/tdd-evidence.json", "claims/claims.tsv", "docs/tdd.md"}


def check_file(path: Path, root: Path) -> list[str]:
    rel = path.relative_to(root).as_posix()
    data = path.read_bytes()
    findings: list[str] = []
    if b"\x00" in data:
        findings.append(f"{rel}: binary-content")
        return findings
    if len(data) > MAX_TEXT_BYTES:
        findings.append(f"{rel}: oversized-text")
        return findings
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        findings.append(f"{rel}: non-utf8-content")
        return findings
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern in RULES:
            if rel in EXEMPT_FILES and name == "hosted-url":
                continue
            if pattern.search(line):
                findings.append(f"{rel}:{lineno}: {name}")
    return findings


def check(root: Path) -> list[str]:
    findings: list[str] = []
    for path in iter_files(root):
        findings.extend(check_file(path, root))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    findings = check(Path(args.root).resolve())
    if findings:
        for item in findings:
            print(f"FAIL {item}")
        print(f"sanitize: {len(findings)} finding(s)")
        return 1
    print("sanitize: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
