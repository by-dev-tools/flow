#!/usr/bin/env python3
"""Does a pull request body still say what flow wrote? A library for `ship.py`; each question returns what is wrong, or "".

- `contradiction`: a pull request that is ready and still carries the not-ready list. A draft with or without one is fine.
- `forged_test_plan`: a `## Test plan` that didn't come from `render-test-plan.py`, or whose boxes changed afterwards. The boxes
  stand for what a check saw, so one ticked by hand is a claim nobody tested. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest_contract import (MANIFEST_HEADING, MANIFEST_OPEN, PROVENANCE_DIGEST_PREFIX, PROVENANCE_MARKER,  # noqa: E402
                               checkbox_digest)

TEST_PLAN = "## test plan"
_DIGEST_RE = re.compile(re.escape(PROVENANCE_DIGEST_PREFIX) + r"([0-9a-f]+) -->")


def has_manifest(body: str) -> bool:
    """Either mark is enough, so an edit that took one out doesn't hide the other."""
    return MANIFEST_OPEN in body or MANIFEST_HEADING in body


def contradiction(body: str, is_draft: bool) -> str:
    return "" if is_draft or not has_manifest(body) else f'it is marked ready, and its text still says "{MANIFEST_HEADING}"'


def strip_fenced(body: str) -> tuple[str, bool]:
    """(the text outside code fences, whether one was left open). A body can quote a test plan as an example.

    Four spaces before the backticks make an indented block and not a fence, on GitHub too: taking it for a fence once hid a
    forged plan from this check and not from its readers."""
    out, fence = [], None
    for line in body.splitlines():
        text = line.lstrip()
        opens = len(line) - len(text) < 4 and text.startswith(("```", "~~~"))
        if fence is None and not opens:
            out.append(line)
        elif fence is None:
            fence = text[:3]
        elif opens and text.startswith(fence):
            fence = None
    return "\n".join(out), fence is not None


def test_plan_sections(body: str) -> tuple[list[str], bool]:
    """(every `## Test plan` outside a fence, up to the next `## `; whether a fence was left open)."""
    text, unclosed = strip_fenced(body)
    parts, inside = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("## "):
            inside = line.strip().lower().startswith(TEST_PLAN)
            if inside:
                parts.append([])
        if inside:
            parts[-1].append(line)
    return ["\n".join(p) for p in parts], unclosed


def forged_test_plan(body: str, required: bool = False) -> str:
    sections, unclosed = test_plan_sections(body)
    if unclosed:
        return "it has a code fence that never closes, so everything after it can't be checked"
    if len(sections) > 1:
        return f"it has {len(sections)} test plans, so a reader may trust one that nothing checked"
    if not sections:
        return "it has no test plan, and flow always writes one" if required else ""
    stamped = _DIGEST_RE.search(sections[0])
    if PROVENANCE_MARKER not in sections[0] or not stamped:
        return "its test plan wasn't written by flow, so its boxes are somebody's word and not what a check saw"
    if stamped.group(1) != checkbox_digest(sections[0]):
        return "a box in its test plan was changed by hand after flow wrote it"
    return ""
