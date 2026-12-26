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
