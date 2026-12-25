#!/usr/bin/env python3
"""
Shared UI-file-pattern resolution for the flow reviewers (FB-0079).

ONE source of truth for the question *"which files does THIS reviewer care
about?"* — imported by `visual-significance.py` (same dir) and by
`skills/review/lib/review.py`. The underscore filename is deliberate: a module
named `visual-significance.py` is not importable, which is why the constant this
module now owns used to exist as a hand-synced copy in both consumers — exactly
the FB-0010 fan-out class.

WHY TWO SLOTS AND NOT ONE
-------------------------
Two reviewers gate on file patterns, and they ask **different questions** of the
same diff:

  visual  — /flow:verify-build's visual-significance predicate asks
            "does this change what the app DRAWS?"
  a11y    — the review stage's accessibility lens asks
            "does this change something with an ACCESSIBILITY SURFACE?"

Those sets overlap heavily but are not equal, so a single `uiFilePatterns` slot
forces the consumer to pick which reviewer to answer wrongly. Measured on an
iOS/SwiftUI consumer: a directory that builds the string VoiceOver reads must be
INCLUDED for a11y, which then over-flags its pure-persistence neighbours as
visual; a mock-data file that decides what a chart looks like must be EXCLUDED
for a11y, which then under-flags a real render delta. Neither is expressible
with one slot.

RESOLUTION CHAIN (back-compatible by construction)
--------------------------------------------------
    visualFilePatterns  →  uiFilePatterns  →  DEFAULT_UI_PATTERN
    a11yFilePatterns    →  uiFilePatterns  →  DEFAULT_UI_PATTERN

A project that sets only `uiFilePatterns` — or neither slot — resolves to
exactly what it resolved to before the split, for both consumers. The
per-consumer slots are purely additive; no existing project's behavior changes
without an explicit opt-in.

The same default literal is `uiFilePatterns.default` in the JSON Schema; evals compare the two.
"""

from __future__ import annotations

import re

# Consumer identifiers. Use the constants, not bare strings, so a typo is an
# AttributeError at import rather than a silent fallback to the shared slot.
VISUAL = "visual"
A11Y = "a11y"

#: Per-consumer override slot names.
CONSUMER_SLOT = {VISUAL: "visualFilePatterns", A11Y: "a11yFilePatterns"}

#: The shared fallback slot both consumers honor when their own slot is unset.
SHARED_SLOT = "uiFilePatterns"

#: Reported as the `source` when neither slot supplied a pattern.
DEFAULT_SOURCE = "built-in default"

# The SAME literal is `uiFilePatterns.default` in the JSON Schema.
# (The two per-consumer slots deliberately have NO schema default — they fall back to
# uiFilePatterns, and a stated default would imply otherwise.) Both are compared
# mechanically by run_visual_significance_evals.py; this note points at the check
# rather than asking a reader to keep them in sync by hand.
DEFAULT_UI_PATTERN = r"\.(tsx|jsx|vue|svelte|astro|mdx|css|scss|sass|less|html|njk|hbs|ejs)$"


def resolve(cfg, consumer):
    """Resolve `consumer`'s pattern from `cfg`.

    Returns `(pattern, source, warnings)`. `source` names whichever slot supplied
    the value (or `DEFAULT_SOURCE`) — callers surface it so an operator can see
    *which* slot produced the scoping. `warnings` reports any slot that was
    present but skipped for being the wrong type.

    A slot counts as SET only when it holds a non-empty string. Two reasons, and
    the second is the one that bites:

    1. An empty string falls through to the next link rather than compiling to a
       match-everything regex — matching the pre-split `cfg.get(...) or DEFAULT`
       idiom for every value the schema actually permits.
    2. A non-string (array, object, number, `true`) also falls through, because
       the jq mirror tests `type == "string"` and CANNOT select one. Bare
       truthiness here would accept `["\\.tsx$"]` while jq skipped it, so the two
       runtimes would resolve DIFFERENT slots for one config — the a11y review
       scoping itself with one pattern while the audit confirms that skip with
       another. That is the wrong-ruler failure this whole split exists to
       remove, so the two "is it set?" tests must be the same test.

    Note this is not a back-compat change: pre-split, a non-string slot reached
    `re.compile` and raised an uncaught `TypeError`, so no working configuration
    depended on it.
    """
    cfg = cfg or {}
    own = CONSUMER_SLOT[consumer]
    warnings = []
    for slot in (own, SHARED_SLOT):
        val = cfg.get(slot)
        if isinstance(val, str) and val:
            return val, slot, warnings
        if val is not None and not isinstance(val, str):
            # Skipped, but NEVER silently. Filtering the value out before it can
            # reach re.compile also removed the TypeError that used to make it
            # loud, so the report has to say so here instead — otherwise the
            # operator's setting is ignored with no signal at all.
            warnings.append(
                f"[WARN] flow.config.json.{slot} must be a string, got "
                f"{type(val).__name__} ({val!r}); ignoring it and falling back")
    return DEFAULT_UI_PATTERN, DEFAULT_SOURCE, warnings


def compile_for(cfg, consumer):
    """Resolve + compile `consumer`'s pattern.

    Returns `(compiled_regex, source, warnings)`. An unusable pattern degrades to
    `DEFAULT_UI_PATTERN` with a `[WARN]` that NAMES the offending slot — with two
    override slots plus a shared fallback, "uiFilePatterns is invalid" would point
    at the wrong line as often as the right one.

    Only `re.error` is caught here: `resolve()` already filters non-strings out
    (and warns about them), so nothing but a `str` reaches `re.compile`. A
    `TypeError` arm would be unreachable code.
    """
    pattern, source, warnings = resolve(cfg, consumer)
    try:
        return re.compile(pattern), source, warnings
    except re.error as exc:
        return (
            re.compile(DEFAULT_UI_PATTERN),
            DEFAULT_SOURCE,
            warnings + [f"[WARN] flow.config.json.{source} is not a usable regex "
                        f"({pattern!r}: {exc}); falling back to the built-in default "
                        f"UI pattern"],
        )
