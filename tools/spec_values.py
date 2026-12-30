"""Machine-readable spec constants shared by generators and invariant checks.

These values are the concrete working surface of the abstract format: the
marker is the fixed signature declared on HEADER.marker and the entry prefix
is the inferred entry bytes. Both generator and checks import this module so
there is one definition of each constant.
"""

from __future__ import annotations

HEADER_STRUCT = "HEADER"

# Fixed signature stored in HEADER.marker.
MARKER = b"ABSTRACT"

# Leading bytes of HEADER.entry before the seed-derived suffix.
ENTRY_PREFIX = b"hdr"

# Fixed signature stored in VOLUME_INFO.signature.
VOLUME_MARKER = b"VOLABSTR"

# Upper bound on the logical unit size described by a volume header.
MAX_UNIT_SIZE = 65536

# Fixed signature stored in SYS_INFO.signature.
SYS_MARKER = b"SYSABSTR"
