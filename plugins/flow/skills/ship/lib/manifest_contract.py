"""What flow writes into a pull request body and later looks for there, defined once.

`manifest-triage.py` writes the not-ready block and `render-test-plan.py` the test plan; `pr-coherence.py` checks both. Two copies
of a marker would let the writer and the checker drift apart with nothing to notice. Stdlib only, no side effects on import.
"""

from __future__ import annotations

import hashlib
import re

# The literal emoji, not an escape, so a search for the text finds this line too.
MANIFEST_HEADING = "🚫 NOT READY TO MERGE"
MANIFEST_OPEN = "<!-- flow:not-ready-manifest -->"
MANIFEST_CLOSE = "<!-- /flow:not-ready-manifest -->"

# The stamp says the renderer wrote the test plan. The digest says nobody ticked a box afterwards.
PROVENANCE_MARKER = "<!-- flow:test-plan-rendered -->"
PROVENANCE_DIGEST_PREFIX = "<!-- flow:test-plan-digest "
_CHECKBOX_RE = re.compile(r"^\s*-\s\[([ x~])\]\s?(.*)$")


def checkbox_digest(block: str) -> str:
    """Over the boxes' states, their count and order, and not their text: filling in "how to verify" by hand is allowed."""
    states = [m.group(1) for m in map(_CHECKBOX_RE.match, block.replace("\r\n", "\n").split("\n")) if m]
    return hashlib.sha256(f"{len(states)}:{''.join(states)}".encode("utf-8")).hexdigest()[:16]


def slug(branch: str) -> str:
    """A branch name as part of a file name, for the files kept per branch in `.flow/`."""
    return re.sub(r"[^A-Za-z0-9_.-]", "-", branch or "detached")


def extract_manifest_region(text: str) -> str:
    """The text between the not-ready block's fences, or all of it when they aren't there.

    Every choice here leans one way: reading too much shows an extra blocker, and reading too little hides one.

    - A fence counts only alone on its line. A finding can quote the closing marker, and matching it anywhere once ended the
      block early and lost every blocker after it.
    - The LAST closing fence counts, so an example quoted above the real block can't cut it short.
    - Lines end at "\n" only. `splitlines()` breaks on eight more characters, and each let a quoted marker stand alone.
      `parse_entries` in manifest-triage.py needs the opposite and reads lines both ways, so don't make the two agree.
    - A real newline before a bare marker still ends the block in a body somebody edited by hand. `clean_text` keeps that out
      of what flow writes.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    marks = [ln.strip() for ln in lines]
    start = marks.index(MANIFEST_OPEN) if MANIFEST_OPEN in marks else None
    if start is None or MANIFEST_CLOSE not in marks[start:]:
        return text
    return "\n".join(lines[start + 1:len(marks) - 1 - marks[::-1].index(MANIFEST_CLOSE)])
