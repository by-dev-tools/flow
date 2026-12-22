#!/usr/bin/env python3
"""Eval harness for /flow:land (post-merge doc-currency, FB-0061).

Pins the load-bearing SKILL.md contract prose. The narrative reconciliation (Step 3) is
agent judgment and isn't unit-tested; what IS pinned is that the safety steps (merged-gate,
no-match WARN, §5c reuse, never gh pr edit) stay present. Stdlib only.

Run: python3 plugins/flow/evals/run_land_evals.py

Covers:
  skill 1 — SKILL.md: merged-state gate is BLOCKING + fail-loud, edits nothing.
  skill 2 — SKILL.md: no-match discovery is a WARN, not a silent no-op.
  skill 3 — SKILL.md: late visual-history distill reuses §5c / insert-visual-history.py.
  skill 4 — SKILL.md: never merges; uses REST PR-body form, never `gh pr edit --body`.
  skill 5 — SKILL.md: disable-model-invocation: FALSE (FB-0077 — model-invocable so
           /flow:retro §3 can call it); 5b — §0 carries the never-auto-fire intent.
  reg 1 — workflow-help + docs/workflow.md reference /flow:land.
          (This previously also asserted the manifest `description` fields listed the
          skill. Dropped in FB-0078: the /plugin UI generates the component inventory
          from disk — Discover's "Will install", the Installed detail view — so a
          hand-maintained catalog in `description` was redundant and staleable. The
          consumer-facing catalog sites are the docs, which is what this now checks.)
  ci  1 — run_land_evals.py is wired into .github/workflows/ci.yml (not orphaned).
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent.parent.parent  # repo root
SKILL = HERE.parent / "skills" / "land" / "SKILL.md"
WORKFLOW_HELP = HERE.parent / "skills" / "workflow-help" / "SKILL.md"
WORKFLOW_DOC = HERE.parent / "docs" / "workflow.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"

fails = 0


def check(cid, ok, detail=""):
    global fails
    if ok:
        print(f"PASS  [{cid}]")
    else:
        fails += 1
        print(f"FAIL  [{cid}]" + (f"  — {detail}" if detail else ""))


def read(p: Path) -> str:
    return p.read_text() if p.is_file() else ""


def _load_lint():
    """Load skill-composition-lint.py by path (hyphenated name isn't importable).

    Reused rather than re-implemented so the frontmatter parse has ONE definition —
    a second copy here could drift from the shipped one and start agreeing with
    itself (the FB-0010 fan-out class, inside the evals meant to catch it).
    """
    spec = importlib.util.spec_from_file_location(
        "skill_composition_lint",
        HERE.parent / "skills" / "doctor" / "lib" / "skill-composition-lint.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---- SKILL.md contract prose ----
skill = read(SKILL)
_frontmatter = _load_lint()._frontmatter
check("skill 1",
      "Verify the PR is actually MERGED" in skill and "BLOCKING" in skill
      and "fail loudly, edit nothing" in skill and '!= "MERGED"' in skill,
      "merged-state gate must be BLOCKING + fail-loud + edit nothing")
check("skill 2", "WARN" in skill and "silent no-op" in skill.lower(),
      "no-match discovery must WARN, never silent no-op")
check("skill 3", "insert-visual-history.py" in skill and "§5c" in skill,
      "late distill must reuse §5c / insert-visual-history.py")
check("skill 4",
      "Do not merge" in skill and "gh pr edit --body" in skill and "gh api -X PATCH" in skill,
      "must never merge; must use REST PR-body form not gh pr edit")
# FB-0077 flipped this: land is model-invocable so /flow:retro §3 can call it.
# Anchored to the FRONTMATTER block, not a bare substring — the previous form
# (`"disable-model-invocation: true" in skill`) kept passing after the flag was
# flipped, because §0's prose quotes the old value while explaining the change. A
# whole-file substring check cannot tell a declaration from a mention of one.
# Use the lint's _frontmatter (fail-CLOSED: returns "" when the file has no leading
# `---`). A local `skill.split("\n---", 1)[0]` fails OPEN on that same input — it
# returns the entire file, silently restoring the whole-file substring search this
# check was rewritten to eliminate.
check("skill 5",
      bool(re.search(r"^disable-model-invocation:\s*false\s*$",
                     _frontmatter(skill), re.M)),
      "land must be model-invocable (disable-model-invocation: false, FB-0077) so "
      "/flow:retro §3 can call it; the never-auto-fire guard is its §1a merged-PR gate")
# v1.69.0: land takes a GROUP of PRs and opens ONE docs PR for it (retro §3 calls it once).
# Pinned positively from both ends — the list argument, the per-number merged check, and the
# every-number title that retro's idempotency search depends on. Deleting group support must fail.
check("skill group 1", "[<PR#> …]" in skill and "while read -r N" in skill and "for N in $NUMS; do" not in
      "\n".join(re.findall(r"```sh\n(.*?)```", skill, re.S)),
      "land must accept a list and iterate it with while-read (zsh does not word-split `for N in $VAR`)")
check("skill group 2", "refuses the whole call" in skill and "A group lands whole or not at all" in skill,
      "one unmerged number must refuse the whole group (never a half-landed group)")
check("skill group 3", "carries **every** number" in skill and "docs: land #151 #153 #154" in skill,
      "the group PR title must name every number — retro's already-landed search keys on it")
check("skill group 3b", 'TITLE_NUMS=$(' in skill and '--title "docs: land ${TITLE_NUMS}' in skill
      and '--title "docs: land #${N}' not in skill,
      "the shipped gh pr create BLOCK must build the title from the whole list, not from the lowest N")
check("skill group 5", "isCrossRepository | not" in skill and '"$HEADREF" != "$BASE"' in skill,
      "land must not use a fork's (or the base branch's) head ref as a grep pattern")
_blocks = re.findall(r"```sh\n(.*?)```", skill, re.S)
_pr_create = [b for b in _blocks if "TITLE_NUMS=$(" in b]
check("skill group 3c", len(_pr_create) == 1 and "NUMS='" in _pr_create[0] and "BASE=$(" in _pr_create[0]
      and "[ -n \"$TITLE_NUMS\" ]" in _pr_create[0],
      "the gh pr create block must set NUMS and BASE itself (blocks do not share variables) and refuse an empty title list")
check("skill group 4", '${PREFIX}land-${LO}-${HI}' in skill and '${PREFIX}land-${LO}"' in skill,
      "single PR keeps land-<N>; a group gets land-<lowest>-<highest>")
check("skill 5b", "## 0. Invocation precondition" in skill and "§1a" in skill,
      "land must state the never-auto-fire precondition in prose (§0), since the "
      "frontmatter flag no longer carries that intent")
# Guard the two staff-review BLOCKERs so they can't regress green:
check("skill 6", '[ -n "$HEADREF" ] && [ "$HEADREF" != "$BASE" ] && PAT=' in skill and 'HEADREF=$(gh pr view' in skill,
      "Step 2 discovery must assign HEADREF + guard the empty alternative (no `#N|` match-all)")
check("skill 7", 'git show-ref --verify --quiet' in skill and "reusing existing branch" in skill,
      "Step 1b branch creation must be idempotent (reuse existing land branch on re-run)")

# ---- registration fan-out ----
check("reg 1", "/flow:land" in read(WORKFLOW_HELP) and "/flow:land" in read(WORKFLOW_DOC),
      "/flow:land must be in workflow-help + docs/workflow.md")

# ---- CI wiring (the orphaned-eval guard, FB-0056 lesson) ----
check("ci 1", "run_land_evals.py" in read(CI),
      "run_land_evals.py must be wired into ci.yml (an unwired harness gives 0 protection)")

print()
if fails:
    print(f"{fails} FAILED")
    sys.exit(1)
print("all land evals passed")
