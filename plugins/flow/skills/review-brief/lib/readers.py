#!/usr/bin/env python3
"""Who reads a plan or a brief before it is built. One list, two users: /flow:review-brief starts these readers, and
/flow:autoplan's gate refuses a pass when one of them is missing. Only the config can take a reader off it.

    readers.py            one line per reader: name, agent, what it checks

Stdlib only, Python 3.7+.
"""

import json
import subprocess
import sys
from pathlib import Path

READERS = (
    ("auditor", "flow:auditor", "unverified assumption, unverified recall (plan-audit categories only)"),
    ("plan-critic", "flow:plan-critic", "scope drift (absent elements the user asked for included), spec violation against the "
                                        "loaded reference docs, internal incoherence"),
    ("experience", "flow:lens-experience", "right problem, ambition ceiling, experience gaps"),
    ("staff-engineer", "flow:lens-staff-engineer", "whether the approach holds: edge cases, data shape, failure, reach, proof"),
    ("ux-designer", "flow:lens-ux-designer", "the path, states nobody planned, words, keyboard and screen reader"),
    ("design-engineer", "flow:lens-design-engineer", "existing parts, hierarchy, consistency, interaction states"),
    ("push-further", "flow:lens-push-further", "whether what is already promised could be done better; never blocks"),
)
OPTIONAL = {"staff-engineer", "ux-designer", "design-engineer", "push-further"}     # what `reviewLenses` chooses between
UI_ONLY = {"ux-designer", "design-engineer"}


def expected(cfg):
    """(the readers this project uses, warnings). Anything unclear keeps every reader and says so."""
    warnings, chosen = [], cfg.get("reviewLenses", sorted(OPTIONAL))
    if not isinstance(chosen, list):
        warnings.append("reviewLenses is not a list, so all four lenses run")
        chosen = OPTIONAL
    unknown = sorted(str(c) for c in chosen if c not in OPTIONAL | {"uncommon-care"})
    if unknown:
        warnings.append(f"reviewLenses names {', '.join(unknown)}, which flow doesn't have, so all four lenses run")
        chosen = OPTIONAL
    off = OPTIONAL - set(map(str, chosen)) | (UI_ONLY if cfg.get("uiSurface") is False else set())
    return [r for r in READERS if r[0] not in off], warnings


def here():
    """The same, for the repo this runs in."""
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    try:
        cfg = json.loads((Path(root or ".") / "flow.config.json").read_text(encoding="utf-8"))
        if not isinstance(cfg, dict):
            raise ValueError("it is not an object")
    except FileNotFoundError:
        cfg = {}
    except (OSError, ValueError) as e:
        readers, _ = expected({})
        return readers, [f"flow.config.json can't be read ({e}), so every reader runs"]
    return expected(cfg)


def missing(roster):
    """The readers that should be in `{name: "returned" | why not}` and aren't there at all."""
    have = {str(k).replace("flow:", "").replace("lens-", "") for k in roster}
    return [r[0] for r in here()[0] if r[0] not in have]


if __name__ == "__main__":
    rows, warned = here()
    for w in warned:
        print(f"⚠️ [review-brief] {w}", file=sys.stderr)
    for name, agent, checks in rows:
        print(f"{name} | {agent} | {checks}")
    print(f"{len(rows)} readers")
