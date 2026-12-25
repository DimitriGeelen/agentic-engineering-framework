"""Where a criterion's own block ends: the one rule its readers and writers share (T-5908).

A criterion's own lines run from its checkbox to the last line of text before the first of: the
next checkbox, a line starting with `#` (a heading, or the `# …` comment lines older task templates
left inside `### Human`), or the end. Blank lines and HTML comment blocks (the whole-line rule of
`comment_strip`) at the tail are not part of it.

`lib/delegation.py` parses a wider span (to the next checkbox or heading, `# …` lines included).
Every recorded digest is computed from that span, so it stays as it is. What the framework writes
under a criterion belongs inside the block this module ends: `verdict_ledger` places it there and
`human_ac_ticks` looks for it there.
"""
from __future__ import annotations

import re

__all__ = ["BOX_RE", "block_end"]

BOX_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*(.*)$")


def block_end(lines: list[str], start: int, limit: int | None = None) -> int:
    """Index after the last own line of the criterion whose checkbox is `lines[start]`; never past
    `limit`. Lines already stripped of HTML comments give the same answer."""
    end, in_comment = start + 1, False
    for i in range(start + 1, len(lines) if limit is None else min(limit, len(lines))):
        line = lines[i]
        if in_comment:
            in_comment = "-->" not in line
            continue
        head = line.lstrip()
        if head.startswith("<!--"):
            in_comment = "-->" not in head[4:]
            continue
        if BOX_RE.match(line) or line.startswith("#"):
            break
        if head:
            end = i + 1
    return end
