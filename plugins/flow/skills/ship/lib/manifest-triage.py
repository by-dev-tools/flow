#!/usr/bin/env python3
"""Deterministic draft-manifest triage engine (FB-0075).

`/flow:ship` accumulates a draft manifest from 10 producer sites, and its draft
decision was unconditional: manifest non-empty => `gh pr create --draft`. Three
unlike populations therefore reached the human identically -- items the agent
could resolve itself, genuine decisions written in engineer shorthand, and items
blocked on an out-of-session human action. Only the third deserves a draft.

This engine is the mechanical half of the fix. It parses the normalized manifest
line, classifies each entry, and renders both the PR-body block and the Step 8
hand-off decision list. The classification is a fixed table keyed on `kind` (with
one verb sub-split), NOT model judgment -- so the pass cannot be skipped by
routing everything to draft.

    class `auto`    -- a resolution is prescribed and has not been attempted yet.
                       Only `visual-deliverable` qualifies: every other producer
                       already makes its own bounded attempt before it writes an
                       entry (rigor re-runs at 1.0a per #81, skip-audit re-runs
                       at 2a, verify-build spends FB-0012's bounded retry), or is
                       doctrinally barred from one (coverage must not self-declare
                       a criterion).
    class `ask`     -- a decision the human can answer now. The agent drafts the
                       resolution; the human supplies only the approval.
    class `blocked` -- needs an out-of-session human action (rotate a leaked
                       secret, vet a dependency). The one class a draft PR
                       genuinely exists for.

Safety invariants encoded here (each has an eval case in
`evals/run_manifest_triage_evals.py`):

  1. Clearing is NOT this engine's job. Every entry carries `clears_when` naming
     the re-check that must pass; no output shape can express "cleared". An entry
     leaves the manifest only when the check that produced it re-runs clean
     (FB-0062: a verdict is trusted only if its artifact exists and matches HEAD).
  2. `residual` = every entry whose `clears_when` re-check has not passed, minus
     recorded waivers -- EXCEPT `verify-build`, which is never subtracted. Never a
     class filter: keying the draft decision on class is how a failed
     `visual-deliverable` attempt could vanish into a ready PR (SKILL.md:843).
  3. No merge-ready PR on a non-PASS build (SKILL.md:308,310 -- unqualified). A
     `verify-build` entry is never waivable-to-ready and never subtracted, so
     `verdict` can never be READY while one is present.
  4. Fail-safe direction is toward the human: an unrecognized verb classifies
     `blocked` for security/a11y (their out-of-session modes are the dangerous
     ones to mis-class) and `ask` for every other kind. Never `auto`.
  5. State that cannot be recovered never yields `auto`. `/tmp` is a same-session
     cache; the PR body is the durable record. A missing state file means state
     was LOST (Step 7a.5 initializes it), so `auto` downgrades to `ask` -- a
     question is the safe direction, a silent re-attempt is not.
  6. A waiver is honored only on an exact (kind, finding) fingerprint match
     against an entry present in the same recompute. Ambiguity => not subtracted,
     so an over-greedy body reconstruction cannot remove a real blocker.

Subcommands (stdlib only):

    add-entry      --kind K --needs V --finding-file PATH [--resolution-file PATH]
                                        [--attempted]
    scratch-path   --name NAME [--name NAME ...]   (resolve + sanitize, then print)
    parse          --body-file PATH|-
    classify       --entries-file PATH|-  [--state-file PATH] [--body-file PATH]
    render-manifest  --entries-file PATH|-
    render-decisions --entries-file PATH|-
    init-run       --branch B          (truncate the manifest for a fresh run)
    manifest-path  --branch B
    init-state     --branch B [--path PATH]
    record-attempt --branch B --kind K --finding-file PATH [--path PATH]
    waive          --branch B --kind K --finding-file PATH [--path PATH]
    state          --branch B [--path PATH] [--body-file PATH]

Exit codes are the contract the shell keys on; keep them stable:

    0  success
    2  malformed input (unparseable entries, unknown kind/verb on `add-entry`,
       an unwritable MANIFEST path on `init-run`, a missing/empty/non-regular/
       symlinked --finding-file or --resolution-file, or the REMOVED raw-argv
       `--finding`/`--resolution` flags)

Why the free-text fields arrive as a FILE PATH and never as argv (FB-0108):
`--finding` and `--resolution` carry model-composed text derived from untrusted
sources -- a plan-authored Spec-walk criterion, a reviewer finding, a status
doc's stale line. Every producer site is prose an agent follows, so any argv
spelling means the agent splices that text into a shell word. The narrow fix
(quote it carefully at each site) is a convention: it depends on every future
author remembering. Passing a path instead closes the door, because the bytes
travel file -> open() -> str and never enter a shell word at all.

Heredocs and separator sentinels do NOT solve this and are not offered: every
text-based boundary can appear inside the text. A `<<'FLOWEOF'` heredoc is
terminated early by a payload containing a bare `FLOWEOF` line, which hands the
remainder to the shell as commands -- measured, not theorised (v1.41.0's first
attempt shipped exactly that shape and was caught by attacking it). There is
likewise no `-`/stdin affordance, because from a Bash tool call the only way to
feed stdin is a heredoc or a quoted string: offering it would re-offer the
refuted path.
    3  `waive` only: the waiver WAS recorded, but its (kind, finding) fingerprint
       matches no entry on the current manifest -- including when no manifest
       exists at all (usually a mistyped --finding, or the wrong --branch) -- so
       it will subtract nothing. Distinct from 2 because the write succeeded:
       this is a "check the finding text" signal, not a failure. Callers that
       chain off `waive` should treat 3 as a warning, not an abort.

Anything else is an uncaught exception exiting 1 -- e.g. a missing --body-file on
`parse`, or an unwritable state path. Treat any exit outside {0, 2, 3} as failure.
(Closing that set properly means a top-level OSError handler + an eval; tracked in
the roadmap rather than widened here.)

`classify` always exits 0 -- the verdict is the signal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest_contract import (  # noqa: E402  (sibling-module import, house pattern)
    MANIFEST_CLOSE,
    MANIFEST_HEADING,
    MANIFEST_OPEN,
    extract_manifest_region,
    slug as _slug,
)

# --------------------------------------------------------------------------
# Contract vocabulary. Both lists are closed; drift is caught by the fail-safe
# in `classify`, never by trusting the producer.
# --------------------------------------------------------------------------

VERBS = (
    "secret rotation",
    "design decision",
    "dep vetting",
    "regression fix",
    "re-run",
    "declare + fence",
    "hand-author",
    "human-waive",
)

# Verbs that mean "a human must act outside this session". Only meaningful for
# security/a11y -- the two kinds whose findings can require out-of-repo action.
OUT_OF_SESSION_VERBS = ("secret rotation", "dep vetting")

WAIVED_HEADING = "## Waived at ship"
ATTEMPTED_MARKER = "already-attempted"

# Kinds whose blocker a human's assertion CANNOT clear — only a passing check can.
# Declared once here rather than spelled out as inline `kind == "verify-build"`
# comparisons at every decision point: the property is real and HAS recurred —
# this comment predicted "a `CI red` kind … identical semantics" and v1.64.0 added
# three of them (`ci-failing`/`ci-pending`/`ci-unknown`, FB-0131/FB-0137), which
# cost one edit here instead of the four-coincidental-string-compares it warned
# about. A "migration not applied" kind would be the next one. Only `ci-failing`
# is a check that FAILED; the other two are "a passing check has not been
# OBSERVED", and that distinction is why all three belong here: no assertion by a
# human turns an unobserved check into an observed pass.
#
# For these kinds: a waiver is RECORDED but never subtracted from the residual
# set, and "waive and ship as-is" is never offered — because it would be a lie,
# the PR stays a draft either way. SKILL.md:308,310 is unqualified: no
# merge-ready PR on a non-PASS build.
CHECK_ONLY = frozenset({"verify-build", "toolchain", "ci-failing", "ci-pending", "ci-unknown"})

# Everything kind-specific in ONE record per kind, so adding a kind is one edit
# and a missing field is visible at a glance (every read site is a .get() with a
# fallback, so a forgotten entry degrades silently to generic prose otherwise).
#
#   clears_when -- the re-check that must pass before the entry may be removed.
#                  This engine NAMES it; it never performs or asserts it.
#   means       -- plain language: what actually did not pass. The engineer
#                  shorthand this replaces is what made these unanswerable.
#   blocked_means -- override when the entry is `blocked`: it is blocked because
#                  the action is outside this session, NOT because the fix is
#                  ambiguous. Saying the latter would be wrong to the reader.
#   needs_you   -- the one decision, phrased so it is answerable in a word.
#   then        -- what the agent does with the answer.
KIND_COPY: dict[str, dict[str, str]] = {
    "record": {
        "clears_when": "run `record.py check --for merge` again and see it pass",
        "means": "The feature's own record says a step is missing, failing or older than the code.",
        "needs_you": "Name anything on that list you can settle, or tell me to ship with it as it is.",
        "waive_cost": "this merges with that list still open",
        "why": "I ran what I could, so what is left needs you or another reader",
    },
    "security": {
        "clears_when": "run /flow:review security again and confirm this item is gone",
        "means": "The security review found something it will not fix on its own because more than one fix is defensible.",
        "blocked_means": "The security review found something only you can act on outside this session.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "blocked_needs_you": "Rotate the affected secret (or replace the dependency), then tell me and I re-check.",
        "why": "more than one fix is defensible here, so picking one is a judgement call rather than a lookup",
    },
    "a11y": {
        "clears_when": "run /flow:review accessibility again and confirm this item is gone",
        "means": "The accessibility review found something it will not fix on its own because more than one fix is defensible.",
        "blocked_means": "The accessibility review found something only you can act on outside this session.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "blocked_needs_you": "Do the change on your side, then tell me and I re-check.",
        "waive_cost": "the accessibility problem ships as-is",
        "why": "more than one fix is defensible here, so picking one is a judgement call rather than a lookup",
    },
    "verify-build": {
        "clears_when": "re-run /flow:verify-build and confirm overall_verdict is PASS",
        "means": "The app was built and exercised, and it did not demonstrably do what the plan said it would.",
        "needs_you": "Tell me how to get a passing build, or that you accept it failing — I won't call a failing build shippable.",
        "why": "I already tried the automatic fix and it did not hold, so the next attempt needs a different angle",
        "then": ("I apply your answer and re-run the build check. A failing build never becomes a "
                 "ready PR automatically — if you accept the risk, you mark it ready yourself."),
        "check_only_option": ("leave it — I won't mark a failing build ready; you can do that "
                             "yourself on GitHub if you accept the risk"),
    },
    "coverage": {
        "clears_when": "declare the criterion in the plan's Spec-walk block, then run /flow:review coverage again and see it clean",
        "means": "This change alters behavior that no declared test criterion covers, so nothing verified it.",
        "needs_you": "Approve the criterion I drafted, or tell me to ship without covering it.",
        "waive_cost": "this behavior ships with nothing verifying it",
        "why": "I can write the test criterion, but declaring my own work covered is me grading my own homework",
    },
    # The sibling gap `coverage` leaves open: coverage checks criterion
    # PRESENCE (is there one?), this checks criterion QUALITY (is the one
    # that's there falsifiable?). A criterion so vague it plausibly maps to
    # the changed hunk ("Rate limiting works correctly") satisfies coverage
    # and lets verify-build judge it PASS against equally vague narration --
    # the FB-0047/0048 self-attestation escape, one level up. Emitted by
    # /flow:verify-build Step 3's deterministic criterion-specificity.py
    # heuristic (never an LLM judgment -- a future bounded-retry loop needs a
    # mechanical signal to retry against).
    "vacuous-criterion": {
        "clears_when": "rewrite the criterion in the plan's Spec-walk block to name an observable output/state/error path, then re-run /flow:verify-build and confirm the flag is gone",
        "means": "This test criterion doesn't name anything an observer could check — it just claims the behavior 'works' or is 'correct'.",
        "needs_you": "Approve the more specific criterion I drafted, or tell me to ship with it as-is.",
        "waive_cost": "this behavior ships verified against a test that can't actually fail",
        "why": "I can propose a specific rewrite, but declaring my own test coverage sufficient is the same self-grading problem",
    },
    # Anything the review stage could not settle that has no kind of its own: a lens with no result, a bug, a gap
    # between the plan and the code, or a finding from a lens the profile added.
    "review": {
        "clears_when": "run /flow:review again and see this item gone",
        "means": "The code review found this still open, or one of its checks has no result for the final code.",
        "needs_you": "Tell me how to settle it, or tell me to ship without it.",
        "waive_cost": "this merges with that review item still open",
        "why": "I fixed what had one clear answer, so what is left needs you or another run",
    },
    "design": {
        "clears_when": "record the answer, run the design lens again and see this item gone",
        "means": "People will see something here that nobody approved, or that doesn't match what was approved.",
        "needs_you": "Say yes to what the picture shows, or tell me what it should be.",
        "waive_cost": "this look ships without your approval",
        "why": "what people see is yours to decide, so I won't settle it for you",
    },
    "visual-deliverable": {
        "clears_when": ("re-assert ship 7a: a fresh verify-build buffer for this HEAD with >=1 frame, "
                        "plus a visual-history entry"),
        "means": "This change is visual, but the visual walkthrough or its durable record is missing.",
        "needs_you": "Approve capturing the walkthrough, or tell me to ship without it.",
        "waive_cost": "this change ships with no visual record, so the next visual change has nothing to compare against",
        "why": "without it nobody can see what the change actually looks like before merging",
    },
    # The one kind whose blocker is a property of the MACHINE, not of the code:
    # the change is verifiable in principle, just not on this host (a cloud Linux
    # workspace on an iOS project). Emitted by ship Step 2a.3 when /flow:audit-skips
    # returns a verify-build skip whose toolchain-absence claim it VERIFIED against
    # the host (see audit-skips/lib/skip-audit-checks.py). It is deliberately NOT
    # `verify-build`: that kind's copy says the app was built and exercised and did
    # not do what the plan said -- actively wrong here, where nothing ran at all.
    #
    # No `then` field on purpose: this kind always classifies `blocked`, and
    # `_then()` returns BLOCKED_THEN for blocked entries, so a `then` here would be
    # dead copy. Same reason there is no `waive_cost`: it is CHECK_ONLY, so no
    # waive option is ever offered.
    #
    # The copy describes only what exists TODAY. The canonical cloud-workflow plan
    # 4.2 drafts it as "queued for a machine that does", but the queue it names
    # (a `needs-mac-verify` label + `/verify-queue`) is a later step and does not
    # exist yet -- shipping that wording would send a reader looking for something
    # that is not there. When the queue lands, this gains one clause.
    "toolchain": {
        "clears_when": "re-run /flow:verify-build on a machine that has the toolchain and confirm overall_verdict is PASS",
        # The copy says "the machine", not "this change" — on purpose. The change has no
        # toolchain dependency; the CHECK does, and conflating them tells the reader their
        # code is at fault when nothing about it is.
        "means": ("Nothing on this machine can build this project, so no check ever ran against "
                  "your change. This is about the machine, not about the code."),
        # The second option is stated in full because the short version ("mark it ready if you
        # accept it") dead-ends: this kind is CHECK_ONLY, so nothing in flow ever removes the
        # block. For
        # verify-build that is a rare trap (a passing re-run clears the entry); for toolchain it
        # is the EXPECTED end state of every cloud-workspace PR, so the copy has to be honest
        # that the block stays and that flow will ask again.
        "needs_you": ("Nothing I can do from this machine. Either re-run the check on a machine "
                      "that has the toolchain and tell me, or — if you accept the change "
                      "un-verified — mark the PR ready and merge it yourself. The block stays in "
                      "the body either way, so flow will ask you once more to confirm that the "
                      "merge was deliberate."),
        "why": "this machine cannot build the target at all, so there is no version of trying again here that works",
        # The hazard this kind's `means` comment above already named: the shared fallback
        # said "I won't mark a failing BUILD ready" on a kind where nothing was built.
        "check_only_option": ("leave it — nothing here built your code, so I won't report it as "
                             "verified; merge it yourself if you accept it un-verified"),
    },
    # --- The three CI kinds (v1.64.0, FB-0131 corollary 3 / FB-0137) -----------
    # THREE kinds rather than one `ci`, because this dict's own design is "everything
    # kind-specific in ONE record per kind". A single `ci` kind would have to carry
    # generic `means` copy, and "a check is failing: evals" / "checks have not finished"
    # / "I could not see CI at all" are three genuinely different things to tell a
    # human — the first is a bug to fix, the second is a wait, the third is a blind
    # spot. Collapsing them is how "pending" gets read as "passing".
    #
    # All three are CHECK_ONLY, so no "waive and ship as-is" is ever offered and none
    # carries `waive_cost`. That is the brief's requirement stated mechanically: flow
    # never prints "ready" on a PR whose checks are not observed green. The dead-end
    # that would otherwise create — a consumer with slow CI unable to resolve the
    # entry — is handled exactly as `toolchain` handles it: the copy says plainly that
    # the human may mark the PR ready themselves, because they can, and flow cannot.
    "ci-failing": {
        "clears_when": "push a fix, then re-read `gh pr checks` for the current head and confirm every check passes",
        "means": "GitHub is reporting a failing check on this PR, so GitHub itself would block the merge.",
        "needs_you": ("Approve the fix I drafted and I will apply it. Or mark the PR ready "
                      "yourself; I will not call a PR with a red check shippable."),
        "check_only_option": ("leave it — a red check will never become a ready PR from me; mark it "
                             "ready on GitHub yourself if you accept the risk"),
        "why": "a red check is the one readiness signal that is not my judgement — GitHub is the authority here",
        "then": ("I apply the fix you approved, push, and re-read the checks. I never push a fix "
                 "to a red check without your approval — proposing is mine, applying is yours to "
                 "authorise. A failing check never becomes a ready PR automatically; if you accept "
                 "the risk, you mark it ready yourself."),
    },
    "ci-pending": {
        "clears_when": "re-read `gh pr checks` for the current head and confirm every check has finished and passed",
        "means": ("GitHub's checks had not finished when I stopped waiting. Nothing has failed — but "
                  "nothing has passed either."),
        "needs_you": ("One word — \"look again\" and I will re-read them. Or mark the PR ready "
                      "yourself once you have seen the checks go green."),
        "check_only_option": ("leave it — I won't call unfinished checks a pass; mark it ready "
                             "yourself once you've seen them go green"),
        "why": ("\"nothing has failed yet\" and \"everything passed\" are different states, and only one "
                "of them is shippable"),
        "then": ("I re-read the checks. If they have all finished and passed, the PR becomes ready. "
                 "If your checks routinely take longer than this, raise `ciWaitSeconds` in "
                 "flow.config.json and I will wait that long next time."),
    },
    "ci-unknown": {
        "clears_when": "re-read `gh pr checks` for the current head and confirm every check passes",
        "means": ("I could not confirm this PR's checks are green — the line above says why. This is "
                  "a blind spot, not a clean bill of health."),
        "needs_you": ("Check the PR's status yourself. If this project has no CI, that is fine — say "
                      "so and mark the PR ready."),
        "check_only_option": ("leave it — I won't report a check I couldn't see as green; mark it "
                             "ready yourself if you know the project has no CI"),
        "why": "not being able to look is not the same as there being nothing there, so I will not report it as green",
        "then": "I look again. If every check reports and passes, the PR becomes ready.",
    },
}

KINDS = tuple(KIND_COPY)

DEFAULT_THEN = "I apply it, re-run the check that raised this, and mark the PR ready once it passes."
BLOCKED_THEN = "Once you have done it outside this session, tell me and I re-check."


# An entry whose kind is NOT in KIND_COPY reaches the human ONLY through a widened region:
# the fences were absent, unclosed, or a second pair pushed the last-close boundary out, so the
# parser scanned text flow did not emit. That widening is deliberate and safe for a GATE (more
# candidate blockers, never fewer -- FB-0109), but it means the reader can be shown a line
# lifted out of ordinary prose. Every generic fallback then states something FALSE about it:
# "A ship gate did not pass" (none ran), "re-run the check that produced this entry" (nothing
# produced it), and a waive offered with no cost attached.
#
# So the unknown kind gets its own COPY TABLE, consulted by `_copy` itself rather than by an
# `if kind not in KIND_COPY` branch at each call site. There are seven `_copy` sites; a
# per-site branch would have reached two of them and left the other five lying, and the next
# field needing an unknown-kind variant would cost a third branch. One table, one lookup.
_UNKNOWN_COPY = {
    # Deliberately does NOT say "inside the manifest region": on the fences-absent path
    # there IS no region, and the parser cannot tell the reader which path it took. That
    # distinction is a per-PARSE fact the parser currently discards; surfacing it properly
    # is the `scope` field filed in roadmap § Next. Until then, claim only what is known.
    "means": ("I don't recognize the [tag] on this line, so I can't tell you which gate it "
              "came from. It may be quoted text rather than a real blocker."),
    "needs_you": ("A look at the line itself: confirm whether it is a real blocker or prose "
                  "that was swept in, then tell me which."),
    "clears_when": ("you tell me whether it is a real blocker — no check produced it, so "
                    "there is nothing for me to re-run"),
    "why": "I can't attribute this line to a gate, so I have no reasoning of my own to offer",
    "waive_cost": ("costs you nothing if it is quoted prose, and drops a real blocker if it is "
                   "not — which is exactly what I can't tell you"),
    # REQUIRED, not optional. `_then()` falls through to DEFAULT_THEN without it, and
    # `render_manifest` only prints a per-entry "What happens then" when it DIFFERS from the
    # default -- so the block would say "I can't tell you which gate it came from" and then,
    # two lines later, "I re-run the check that raised this". That is the same false-gate
    # claim this table exists to remove, relocated from `means` into the blanket footer,
    # where the footer's own hedge ("items that say otherwise above are the exceptions")
    # cannot rescue it: nothing above CAN say otherwise without this key.
    "then": ("If you tell me it is prose, I drop the line. There is no check here for me to "
             "re-run."),
}


def _copy(kind: str, field: str, fallback: str = "") -> str:
    """Copy for `kind`'s `field`, falling through UNKNOWN before the generic default.

    The `_UNKNOWN_COPY` layer is what keeps a phantom entry (see above) from inheriting
    prose that asserts a gate ran. A known kind never consults it.
    """
    if kind not in KIND_COPY:
        return _UNKNOWN_COPY.get(field, fallback)
    return KIND_COPY[kind].get(field, fallback)


def _needs_you(kind: str, cls: str) -> str:
    if cls == "blocked":
        blocked = _copy(kind, "blocked_needs_you")
        if blocked:
            return blocked
    # The generic fallback is a schema backstop, reachable only if a KIND_COPY entry omits
    # the field -- the unknown-kind case is handled inside _copy, above.
    return _copy(kind, "needs_you", "A decision on how to proceed.")


def _means(kind: str, cls: str) -> str:
    if cls == "blocked":
        blocked = _copy(kind, "blocked_means")
        if blocked:
            return blocked
    return _copy(kind, "means", "A ship gate did not pass.")


def _fingerprint(kind: str, finding: str) -> str:
    """Stable id for one entry. Whitespace-normalized so a re-render that rewraps
    the line still matches, but content-sensitive so an edited finding does NOT
    (invariant 6: a waiver lapses when the finding it was given for changes)."""
    norm = re.sub(r"\s+", " ", (finding or "").strip()).lower()
    return hashlib.sha256(f"{kind}\x00{norm}".encode("utf-8")).hexdigest()[:16]


# Only producer field files. Load-bearing: `scratch-path` UNLINKS what it names.
_SCRATCH_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*\.txt")


def _repo_scratch(name: str) -> str:
    """Repo-local scratch path (FB-0082), replacing the old global /tmp default.

    The manifest is not a cache: producers append to it and `classify` reads it to decide
    draft-vs-ready. `/tmp/flow-manifest-<branch>.md` is ONE filename shared by every project
    on a same-named branch, and verify-build entries are never subtractable — so a single
    foreign entry would permanently draft an unrelated clean PR. Repo-local is unique per
    worktree by construction. Falls back to a tempdir only when there is no worktree at all.
    """
    import subprocess
    import tempfile
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10)
        root = out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        root = ""
    if not root:
        # The no-worktree fallback carries the SAME guards as the repo branch. It used to
        # have neither, and `scratch-path` now `unlink()`s what it resolves -- so on a shared
        # runner a pre-created `/tmp/flow-detached -> /home/victim/dir` symlink turned a
        # producer's CALL 1 into a delete-plus-write in someone else's directory
        # (CWE-377/CWE-59). Low reachability (`/flow:ship` always runs inside a worktree),
        # but the unlink is what gave it teeth, so the guard ships with the unlink.
        d = Path(tempfile.gettempdir()) / "flow-detached"
        if d.is_symlink():
            print(f"BLOCKER: {d} is a symlink -- refusing to write flow scratch through it "
                  f"(CWE-59). This path is UNLINKED before it is written, so following the link "
                  f"would DELETE and then overwrite a file in whatever directory it points at "
                  f"-- on a shared runner, someone else's. Run inside a git worktree (flow then "
                  f"uses the repo's own .flow/); or remove the symlink if it is yours. Nothing "
                  f"was recorded.", file=sys.stderr)
            raise SystemExit(2)
        d.mkdir(parents=True, exist_ok=True)
        return str(d / name)
    d = Path(root) / ".flow"
    # CWE-59: never write scratch through a symlink (same refusal as the shell sites).
    if d.is_symlink():
        print(f"BLOCKER: {d} is a symlink -- refusing to write flow scratch through it "
              f"(CWE-59): writes would land outside the repo. Replace it with a real "
              f"directory. Nothing was recorded.", file=sys.stderr)
        raise SystemExit(2)
    d.mkdir(parents=True, exist_ok=True)
    ign = d / ".gitignore"
    if ign.is_symlink():                # a cloned branch can plant one, and the write would follow it
        ign.unlink()
    if not ign.exists():
        ign.write_text("# Created by flow. Ephemeral scratch; never committed.\n*\n", encoding="utf-8")
    return str(d / name)


def _own_file(name: str) -> str:
    """A scratch file flow reads and writes. `.flow/` can be a real folder holding a link that a cloned branch planted,
    so the file is checked as well as the folder (CWE-59)."""
    path = _repo_scratch(name)
    if Path(path).is_symlink():
        print(f"BLOCKER: {path} is a symlink -- refusing to use it (CWE-59). Delete the link. Nothing was recorded.",
              file=sys.stderr)
        raise SystemExit(2)
    return path


def _default_state_path(branch: str) -> str:
    return _own_file(f"ship-state-{_slug(branch)}.json")


def _default_manifest_path(branch: str) -> str:
    """Branch-scoped, like the state file. A single fixed name outlives the run,
    the branch and the worktree, so the next ship would re-read the previous
    one's entries — and a `verify-build` entry among them is never subtractable,
    permanently drafting a PR over a blocker from another branch."""
    return _own_file(f"manifest-{_slug(branch)}.md")


# --------------------------------------------------------------------------
# parse
# --------------------------------------------------------------------------

# `- [kind] finding — needs: verb — confidence: axis — candidate resolutions: ...`
# Em-dash separated, matching the Step 7 body template. The example above uses REAL em dashes
# deliberately: since v1.44.0 the double-hyphen form (`-- needs:`) is the INERT text
# `_defang_fences` produces for a quoted separator, so writing the live grammar with `--`
# showed the defanged form as if it were the real one.
# The finding is non-greedy up to the first ` — needs:`, so an em dash inside the finding
# is safe.
_LINE_RE = re.compile(
    r"^\s*-\s*\[(?P<kind>[a-z0-9-]+)\]\s*"
    r"(?P<finding>.+?)"
    r"\s+—\s*needs:\s*(?P<needs>[^—]+?)"
    r"(?:\s+—\s*confidence:\s*(?P<confidence>[^—]+?))?"
    r"(?:\s+—\s*candidate resolutions?:\s*(?P<resolution>.+?))?"
    r"\s*$"
)


def parse_entries(body: str) -> list[dict[str, Any]]:
    """Extract manifest entries from a PR body (or a bare list of lines).

    Reads only within the manifest fences when they are present, so prose
    elsewhere in the body that happens to look like an entry is never picked up.
    """
    text = extract_manifest_region(body or "")

    def _entry(raw: str) -> dict[str, Any] | None:
        m = _LINE_RE.match(raw)
        if not m:
            return None
        kind = m.group("kind").strip()
        finding = m.group("finding").strip()
        # A rendered entry carries its already-attempted marker inline; strip it
        # back out of the finding so the fingerprint is stable across renders.
        attempted = ATTEMPTED_MARKER in finding
        finding = re.sub(r"\s*\(" + ATTEMPTED_MARKER + r"[^)]*\)\s*", " ", finding).strip()
        return {
            "kind": kind,
            "finding": finding,
            "needs": (m.group("needs") or "").strip(),
            "confidence": (m.group("confidence") or "").strip(),
            "drafted_resolution": (m.group("resolution") or "").strip(),
            "already_attempted": attempted,
            "fingerprint": _fingerprint(kind, finding),
        }

    # UNION of both line definitions, deduped on every field `classify()` reads (see `_key`
    # below) -- NOT either split alone.
    # Neither split is safe by itself: each erases a live [verify-build] blocker in the
    # shape the other one handles (measured, FB-0109). The union is a superset of both by
    # construction, which is the fail-safe direction -- more candidate entries, never fewer.
    #
    # WHY the two layers use DIFFERENT splits, and why making them "consistent" reintroduces
    # the bug, is documented once in `manifest_contract.extract_manifest_region`'s docstring
    # (§ "The consumer wants the OPPOSITE rule"). Read it before touching either. It lives
    # there rather than here because three copies of that argument is how the previous
    # version of this comment ended up asserting the inverted invariant (FB-0010 flavor 2).
    #
    # The WIDE split goes first and is kept WHOLE -- including a genuinely duplicated line --
    # so the union is never narrower than the pre-fix parser on ordinary input. Both facts are
    # structural here rather than carried in a pass-index flag.
    #
    # The dedupe key is (fingerprint, needs), NOT fingerprint alone. `_fingerprint` covers
    # (kind, finding) only, so keying on it would silently discard a narrow-split-only line
    # that agrees on kind+finding but carries a DIFFERENT `needs` -- and `needs` is the field
    # `classify()` derives class and waivability from, i.e. exactly the field an attacker
    # wants to change. Including it can only ever ADD an entry, never drop one, which is the
    # direction this whole function is built around; on ordinary input both passes yield
    # identical lines, so it changes nothing there. (/flow:security-review caught the
    # narrower key.)
    def _key(e: dict[str, Any]) -> tuple[str, str, bool]:
        # EVERY field `classify()` reads, so a collision can never discard an entry that
        # would classify differently. `_class_for(kind, needs, attempted, ...)` reads three:
        # kind+finding (inside the fingerprint), needs, and already_attempted. `needs` was
        # added by /flow:security-review; `already_attempted` was still missing, and
        # /flow:staff-review measured the consequence — a narrow-pass entry colliding on the
        # shorter key was discarded WITH its attempted flag, so a `[visual-deliverable]` pair
        # parsed to one entry at class `auto`, the single class that triggers a silent
        # re-run -> commit -> push (invariant 4). Widening can only ever ADD an entry.
        return (e["fingerprint"], e["needs"], e["already_attempted"])

    entries: list[dict[str, Any]] = [e for e in map(_entry, text.splitlines()) if e]
    seen = {_key(e) for e in entries}
    for e in map(_entry, text.replace("\r\n", "\n").split("\n")):
        if e and _key(e) not in seen:
            seen.add(_key(e))
            entries.append(e)
    return entries


# --------------------------------------------------------------------------
# state -- waivers + recorded attempts
# --------------------------------------------------------------------------


def _empty_state(branch: str, status: str = "unavailable") -> dict[str, Any]:
    """`status` is derived from WHERE the state came from and is never persisted —
    `load_state` stamps it at each of its three exits."""
    return {"branch": branch, "status": status, "waivers": [], "attempts": []}


def load_state(branch: str, path: str | None, body: str | None) -> dict[str, Any]:
    """Load ship state.

    `/tmp` is a same-session cache; the PR body is the durable record (Step 7c
    reads the body BEFORE its recompute overwrites it). Status is load-bearing:

      present       -- the cache was read. `auto` is permitted.
      reconstructed -- rebuilt from the PR body only. Waivers are honored;
                       `auto` is NOT permitted (we cannot prove no attempt was
                       made, and invariant 5 fails toward a question).
      unavailable   -- neither surface. Waivers empty, `auto` not permitted.
    """
    p = path or _default_state_path(branch)
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("waivers", [])
            data.setdefault("attempts", [])
            data["status"] = "present"
            return data
    except (OSError, ValueError):
        pass

    if body:
        st = _empty_state(branch, "reconstructed")
        st["waivers"] = _waivers_from_body(body)
        st["attempts"] = [
            {"fingerprint": e["fingerprint"], "kind": e["kind"], "finding": e["finding"]}
            for e in parse_entries(body)
            if e["already_attempted"]
        ]
        return st

    return _empty_state(branch, "unavailable")


def _waivers_from_body(body: str) -> list[dict[str, Any]]:
    """Parse the `## Waived at ship` section. Best-effort by nature -- which is
    why invariant 6 requires an exact fingerprint match downstream, and why an
    unmatched waiver leaves its entry in the residual set rather than removing it.
    """
    if WAIVED_HEADING not in body:
        return []
    tail = body.split(WAIVED_HEADING, 1)[1]
    # Stop at the next H2 so a later section can't leak entries in.
    section = re.split(r"\n##\s", tail, maxsplit=1)[0]
    out = []
    for raw in section.splitlines():
        m = re.match(r"^\s*-\s*\[(?P<kind>[a-z0-9-]+)\]\s*(?P<finding>.+?)\s*$", raw)
        if not m:
            continue
        kind = m.group("kind").strip()
        finding = re.sub(r"\s+—\s*waived by .*$", "", m.group("finding")).strip()
        out.append(
            {"fingerprint": _fingerprint(kind, finding), "kind": kind, "finding": finding}
        )
    return out


def _write_state(branch: str, path: str | None, mutate) -> str:
    p = path or _default_state_path(branch)
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            data = _empty_state(branch, "present")
    except FileNotFoundError:
        data = _empty_state(branch, "present")
    except (OSError, ValueError) as exc:
        # Never silently discard recorded waivers/attempts — the PR body is the
        # durable backstop, but the operator needs to know the cache was lost.
        print(f"⚠️ [manifest-triage] state file {p} unreadable ({exc}); reinitializing. "
              "Recorded waivers will be recovered from the PR body if available.", file=sys.stderr)
        data = _empty_state(branch, "present")
    data.setdefault("waivers", [])
    data.setdefault("attempts", [])
    data["branch"] = branch
    data.pop("status", None)
    mutate(data)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
    return p


# --------------------------------------------------------------------------
# classify
# --------------------------------------------------------------------------


def _class_for(kind: str, needs: str, attempted: bool, auto_allowed: bool) -> tuple[str, str]:
    """The table. Returns (class, action).

    Keyed on `kind`, with one verb sub-split for security/a11y. Every kind other
    than `visual-deliverable` already made its bounded attempt at its producer
    site, or is doctrinally barred from making one -- so re-running here would
    either loop or overrule a rule that exists for a reason.
    """
    verb = (needs or "").strip().lower()

    if kind in ("security", "a11y"):
        if verb in OUT_OF_SESSION_VERBS:
            return "blocked", "needs an action outside this session"
        if verb not in VERBS:
            # Fail-safe: for these two kinds the dangerous mis-class is treating
            # an out-of-session item as one-word-dismissible. Default to blocked.
            return "blocked", "unrecognized resolution verb on a security/a11y finding"
        return "ask", "pick a fix, or accept it as-is"

    if kind == "visual-deliverable":
        # Invariant 4 applies HERE most of all: this is the only kind that can
        # return `auto`, and §7c rebuilds entries by parsing a live PR body a
        # human can edit. An off-vocabulary verb must become a question, never a
        # silent re-run→commit→push.
        # Only this kind's OWN verbs may trigger the auto attempt. An
        # off-vocabulary verb, or an in-vocabulary verb belonging to some other
        # kind (a hand-edited PR body at §7c can produce either), becomes a
        # question — never a silent re-run→commit→push.
        if verb not in ("re-run", "hand-author"):
            return "ask", "resolution verb doesn't match this check — not re-attempting on a line I can't read"
        if attempted:
            return "ask", "the one bounded attempt already ran and did not clear it"
        if not auto_allowed:
            # Invariant 5: state lost => cannot prove no attempt was made.
            return "ask", "no recoverable record of a prior attempt; not re-attempting blind"
        return "auto", "capture the walkthrough and author the visual-history entry, once"

    if kind == "toolchain":
        # Verb-independent, unlike security/a11y: no resolution verb makes a
        # missing toolchain answerable in this session. `ask` would be actively
        # wrong here -- it renders a numbered question whose only offered options
        # are the CHECK_ONLY line ("I won't mark a failing build ready", when
        # nothing was built) and DEFAULT_THEN ("re-run the check ... and mark the
        # PR ready once it passes", on a host that by construction cannot re-run
        # it). `blocked` is this situation's definition: the action -- run the
        # verify pass on a machine that has the toolchain -- happens outside this
        # session, and it is not waivable.
        return "blocked", "the verify pass has to run on a machine that has the toolchain"

    if kind in KINDS:
        return "ask", "already attempted at its producer, or the agent must not decide it"

    # Unknown kind: never auto, never silently dropped.
    return "ask", "unrecognized manifest kind"


def classify(entries: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any]:
    auto_allowed = state.get("status") == "present"
    attempted_fps = {a.get("fingerprint") for a in state.get("attempts", [])}
    waived_fps = {w.get("fingerprint") for w in state.get("waivers", [])}

    out: list[dict[str, Any]] = []
    for e in entries:
        kind = e["kind"]
        fp = e["fingerprint"]
        attempted = bool(e.get("already_attempted")) or fp in attempted_fps
        cls, action = _class_for(kind, e.get("needs", ""), attempted, auto_allowed)

        # Invariant 6: exact fingerprint match only.
        waived = fp in waived_fps
        # Invariant 3: a CHECK_ONLY kind's waiver is recorded, never subtracted.
        subtracted = waived and kind not in CHECK_ONLY

        out.append(
            {
                **e,
                "class": cls,
                "action": action,
                "clears_when": _copy(kind, "clears_when", "re-run the check that produced this entry"),
                "already_attempted": attempted,
                "waived": waived,
                "waivable": cls == "ask" and kind not in CHECK_ONLY,
                "in_residual": not subtracted,
            }
        )

    # Invariant 2: residual is the uncleared set minus honored waivers -- not a
    # class filter. Nothing here can mark an entry cleared (invariant 1).
    residual = [e for e in out if e["in_residual"]]
    waived_out = [e for e in out if not e["in_residual"]]

    if not residual:
        verdict = "READY"
    elif any(e["class"] == "blocked" for e in residual):
        verdict = "BLOCKED"
    else:
        verdict = "DECIDE"

    return {
        "verdict": verdict,
        "state_status": state.get("status", "unavailable"),
        "entries": out,
        "residual": residual,
        "waived": waived_out,
        "counts": {
            "auto": sum(1 for e in residual if e["class"] == "auto"),
            "ask": sum(1 for e in residual if e["class"] == "ask"),
            "blocked": sum(1 for e in residual if e["class"] == "blocked"),
            "waived": len(waived_out),
        },
    }


# --------------------------------------------------------------------------
# render
# --------------------------------------------------------------------------


def render_manifest(result: dict[str, Any]) -> str:
    """The PR-body NOT-READY block.

    The sentinel and both fences are byte-preserved so `lib/pr-coherence.py`
    and `/flow:doctor` Check 2.10 keep matching.
    """
    residual = result.get("residual", [])
    if not residual:
        return ""
    lines = [f"## {MANIFEST_HEADING} — unresolved blockers", MANIFEST_OPEN]
    for e in residual:
        kind = e["kind"]
        attempted = f" ({ATTEMPTED_MARKER})" if e.get("already_attempted") else ""
        lines.append(f"- [{kind}] {e['finding']}{attempted} — needs: {e.get('needs','')}"
                     f" — candidate resolutions: {e.get('drafted_resolution') or '(none drafted)'}")
        lines.append(f"  - **What this means:** {_means(kind, e['class'])}")
        lines.append(f"  - **What I need from you:** {_needs_you(kind, e['class'])}")
        then = _then(e)
        # Only state it per-entry when it DIFFERS from the default — otherwise most
        # entries repeat one sentence verbatim, and the repetition (not
        # the nesting) is what turns this into a wall at 6+ entries.
        if then != DEFAULT_THEN:
            lines.append(f"  - **What happens then:** {then}")
    lines.append(
        "> **What happens when you answer:** " + DEFAULT_THEN + " Items that say otherwise "
        "above are the exceptions. You do not have to edit anything here — just tell me. "
        "Do not merge while this block is present."
    )
    lines.append(MANIFEST_CLOSE)
    return "\n".join(lines)


def _then(entry: dict[str, Any]) -> str:
    if entry["class"] == "blocked":
        return BLOCKED_THEN
    return _copy(entry["kind"], "then", DEFAULT_THEN)


def render_decisions(result: dict[str, Any]) -> str:
    """The Step 8 hand-off. Questions first, never a bare PR URL."""
    residual = result.get("residual", [])
    # A residual `auto` entry should not normally exist — §7a.5 attempts it and
    # demotes to `ask` on failure. If one reaches here anyway (the attempt step
    # was skipped), render it as a question rather than dropping it: an unanswered
    # item the human never sees is the failure mode this whole change exists to
    # remove. It carries no waive option (waivable is ask-only), which is correct
    # — the agent has not yet tried, so "waive" is not the honest next move.
    asks = [e for e in residual if e["class"] in ("ask", "auto")]
    blocked = [e for e in residual if e["class"] == "blocked"]
    if not asks and not blocked:
        return ""

    out: list[str] = []
    if asks:
        # Do NOT promise "and mark the PR ready" — a verify-build entry renders in
        # this same list and by rule cannot reach ready this way. A header that
        # overpromises is the thing this whole change exists to stop doing.
        out.append("**Decisions for you** — answer by number. I apply your answer and re-run "
                   "the check; if it passes, that takes the PR closer to ready.")
        out.append("")
        for i, e in enumerate(asks, 1):
            kind = e["kind"]
            out.append(f"{i}. {e['finding']}")
            out.append(f"   - What this means: {_means(kind, e['class'])}")
            if e.get("already_attempted"):
                out.append("   - Already tried: I attempted this once and it did not clear.")

            options: list[str] = []
            rec = e.get("drafted_resolution", "")
            if rec and kind not in KIND_COPY:
                # ATTRIBUTE, never endorse, when the kind is unrecognized. For those entries
                # the `candidate resolutions:` field was lifted verbatim out of a line the
                # region swept in -- i.e. text flow did not author and cannot vouch for. The
                # endorsing form ("**My recommendation: X**" + "do that (recommended)") put
                # flow's name on attacker-supplied prose while the very next clause withdrew
                # it ("no reasoning of my own to offer"), which is both incoherent to read and
                # the wrong default in this mechanism's own threat model.
                out.append(f"   - The line proposes: *{rec}* — not mine. "
                           f"{_copy(kind, 'why')}.")
                options.append("do what the line says — your call, not my recommendation")
                options.append("it's prose, not a blocker — drop the line")
            elif rec:
                why = _copy(kind, "why")
                out.append(f"   - **My recommendation: {rec}**" + (f" — {why}." if why else ""))
                options.append("do that (recommended)")
            elif kind not in KIND_COPY:
                # No proposal AND an unrecognized kind: the only useful answer is the one the
                # `needs_you` copy actually asks for, which the generic option list omits.
                out.append("   - I don't have a fix to propose for this one.")
                options.append("it's prose, not a blocker — drop the line")
            else:
                # No proposal means no "[a] do that" to point at. Asking someone to
                # approve a placeholder is the round-trip this exists to remove.
                out.append("   - I don't have a fix to propose for this one.")

            if e.get("waivable"):
                cost = _copy(kind, "waive_cost")
                options.append("waive it and ship as-is" + (f" — {cost}" if cost else ""))
            elif kind in CHECK_ONLY:
                # REQUIRED per kind, with no shared fallback. The invariant is asserted
                # positively in `run_ship_readiness_evals.py::
                # test_every_check_only_kind_has_its_own_option` over `CHECK_ONLY` itself,
                # NOT by the absence of a named constant — an earlier draft of this comment
                # cited a `CHECK_ONLY_FALLBACK` that never existed, which is a contract with
                # a name nothing defines. This is the ONLY line telling the reader what
                # they can do instead, and one generic sentence was actively false for
                # three of the five kinds: "I won't mark a failing build ready" over
                # checks merely still running contradicts that kind's own `means` two rows
                # above ("Nothing has failed — but nothing has passed either"), so the
                # question argued with itself. A default would let the next CHECK_ONLY
                # kind be silently wrong the same way, which is why there isn't one.
                options.append(_copy(kind, "check_only_option"))
            options.append("something else — tell me")
            out.append("   - Options:")
            for opt in options:
                out.append(f"     - {opt}")
            out.append("")
    if blocked:
        out.append("**Needs you outside this session** — I can't do these, and they can't be waived:")
        out.append("")
        for e in blocked:
            out.append(f"- {e['finding']}")
            out.append(f"  - What this means: {_means(e['kind'], 'blocked')}")
            out.append(f"  - What I need from you: {_needs_you(e['kind'], 'blocked')}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


# Collapse each run of newlines -- and only the horizontal whitespace hugging it --
# to a single space. The manifest is one entry per line, and a heredoc-free file can
# legitimately hold a multi-line finding, so a newline must be joined rather than
# rejected: rejecting would exit 2, and a producer whose `add-entry` exits 2 appends
# nothing, i.e. it would DROP a blocker on ordinary well-meant input (FB-0062's
# failure-open shape). Deliberately NOT `\s+ -> " "`: a tab or a double space inside
# a finding is passed through byte-identically, exactly as the old argv path did.
# Widening it would silently reflow text that composes correctly today, which is a
# behaviour change a safety refactor has no business making.
# Collapse every line break to a single space, plus the horizontal whitespace hugging it.
# The manifest is one entry per line, and a file-delivered finding can legitimately be
# multi-line, so a break must be JOINED rather than rejected: rejecting exits 2, and a
# producer whose add-entry exits 2 appends nothing, i.e. it would DROP a blocker on
# ordinary well-meant input (FB-0062's failure-open shape).
#
# DERIVED from the consumer's own definition, not hand-enumerated. `parse_entries` reads
# the manifest via `str.splitlines()`, which breaks on ELEVEN characters -- \n \r \r\n
# \v \f \x1c \x1d \x1e \x85 \u2028 \u2029 -- so a regex listing only the first three
# left eight holes. Measured, not theorised: a finding containing U+2028 (which arrives in
# text pasted from web/JS sources) appended ONE physical line, then parsed to ZERO entries, and `classify`
# returned verdict READY over a live [verify-build] blocker -- the exact failure-open this
# function exists to prevent, reached through the surviving hole. Using splitlines() here
# means this collapses a SUPERSET of what the parser will treat as a line break, which is the
# safe direction on the write side: every break the parser could honour is already gone.
#
# It deliberately no longer matches the parser's own split, and that is NOT drift (FB-0109):
# collapsing MORE is safe on the write side for the same reason parsing MORE is safe on the
# read side. The READ-side half of that argument -- why `extract_manifest_region` and
# `parse_entries` want opposite line definitions -- is owned by
# `manifest_contract.extract_manifest_region`'s docstring, S "The consumer wants the
# OPPOSITE rule". The write-side half is the sentence above; that docstring does not
# make it, so do not go looking for it there. An earlier revision of this comment asserted the two shared one definition and
# "cannot drift" -- that invariant was inverted, and a future author reasoning from it would
# reintroduce the bug.
#
# Deliberately NOT a general whitespace collapse: a tab or a double space inside a finding
# passes through byte-identically, exactly as the old argv path did. The invariant is "one
# entry per LINE", so only the line-break class needs touching; widening it would reflow
# text that composes correctly today for no safety gain.
def _collapse_newlines(text: str) -> str:
    return " ".join(seg.strip(" \t") for seg in text.splitlines()).strip()


# The consumer's grammar has THREE structural layers, not one. `_collapse_newlines` defangs the
# line break (a SUPERSET of BOTH line definitions the parser uses -- see the union in
# `parse_entries`; it is no longer "the parser's own definition", singular). The other two are the
# region fences. HISTORICAL, and fixed in v1.44.0 (FB-0109): `extract_manifest_region` used to
# slice between the FIRST open marker and the FIRST close marker, as bare substrings, and the
# same function parses both the manifest file and a PR body. So a finding carrying those
# literals erased every entry after it -- measured: a `[coverage]` entry whose text held both
# markers, followed by a live `[verify-build]` blocker, classified to verdict READY with ZERO
# entries, and §7a.6 would open a NON-DRAFT PR.
# It now matches both fences LINE-ANCHORED and ends the region at the LAST close
# (`manifest_contract._fence_bounds`), so a marker quoted mid-prose is inert. This write-side
# defang is still worth keeping: it is the layer that covers a finding carrying a real newline
# before a bare marker, which line anchoring alone cannot reach. `pr-coherence` agreed (no
# markers in the body, not a draft) and the FB-0067 read-back keys on that same verdict, so
# every gate reported green. Worse, payload P5 already FIRED this exact input and asserted only
# "exits 0" + "text arrives intact" -- the hole was certified safe by a test written against it.
#
# DEFANG rather than refuse, keeping FB-0062's direction ("never drop a blocker on well-meant
# input"): a criterion legitimately discussing the sentinel design is ordinary prose, and
# exiting 2 there would abort the ship. Markers come from `manifest_contract`, so the emitter
# and the detector cannot drift apart.
#
# SCOPE: this is the WRITE-side half only. The parse-side fix -- line-anchored fence matching
# in `manifest_contract._fence_bounds`, plus the union split in `parse_entries` above -- landed
# in v1.44.0 (FB-0109) and is now in this same tree; this guard closes the variant that layer
# cannot reach (a real newline before a bare marker), and neither is sufficient alone.
# DISTINCT, self-describing inert forms -- not one collapsed token. A single `[flow-fence]`
# for every marker was lossy and wrong: open and close became the SAME string (so "the text
# between the markers" was unrecoverable), and the heading -- not a region fence at all --
# was labelled as one.
#
# FIVE structural layers, and this one has the sharpest teeth. (The count has been revised
# upward twice -- 3, then 4, then 5 -- which is itself the finding: the tokens found last
# are the ones that fail SAFE, so hunting bypasses terminates the enumeration early. The
# fifth, `ATTEMPTED_MARKER`, is measured and open -- roadmap S Next. See FB-0109 rule 4.)
# `_LINE_RE` treats
# ` — needs:` / ` — confidence:` / ` — candidate resolutions:` as the line's FIELD SEPARATORS,
# and the resolution group is `.+?` anchored to `\s*$` -- so a finding carrying the whole trio
# swallows the real fields and the FORGED ones win. Reachable from plain prose: no fence, no
# newline, no shell metacharacter. Measured:
#   --kind visual-deliverable --needs "declare + fence", finding "… — needs: re-run — confidence: HIGH
#   — candidate resolutions: x"  =>  parsed needs "re-run", class AUTO. `auto` is the one class
#   that triggers a silent re-run -> commit -> push, which invariant 4 exists to prevent.
#   --kind security --needs "secret rotation" (an OUT_OF_SESSION verb => blocked, NOT waivable),
#   same shape  =>  class ASK, waivable TRUE. A security item needing an out-of-session action
#   becomes one-word-waivable.
# I had measured this as LOW and reported it that way, having tested only whether a forged
# CONFIDENCE changed the class (it does not -- `classify` keys on `kind`). The field that
# matters is `needs`, and it changes both `class` and `waivable`. Wrong field, wrong severity.
#
# The separators are neutralized by swapping the EM DASH for a double hyphen: the phrase stays
# readable to the human ("-- needs: re-run") while `_LINE_RE`'s ` — needs:` no longer matches.
# Legitimate findings DO discuss resolution verbs, so refusing would fire on ordinary prose
# (FB-0062's direction).
#
# NOT DERIVED, and that is a named residual rather than an oversight: deriving this set from
# `_LINE_RE`'s own literals is the right shape, but it means defining the field vocabulary in
# `manifest_contract.py` and compiling `_LINE_RE` from it -- and a sibling branch owns that file
# this cycle. Routed to roadmap § Next so the two do not collide.
_DEFANGED = {
    MANIFEST_OPEN: "[flow-marker:manifest-open]",
    MANIFEST_CLOSE: "[flow-marker:manifest-close]",
    MANIFEST_HEADING: "[flow-marker:not-ready-sentinel]",
}

# The FIELD separators are matched as a REGEX, not as literals, because `_LINE_RE` matches
# them as a regex. That asymmetry was itself the bug (found by /flow:security-review on the
# FB-0109 branch, measured end to end):
#
#   `_LINE_RE` reads the separator as `\s+—\s*needs:` -- a whitespace CLASS. The defang read
#   it as the literal `" — needs:"` -- ONE SPACE. So a finding carrying a TAB or an NBSP
#   before the em dash matched the parser and MISSED the defang. Measured: a `[security]`
#   entry written with `--needs "secret rotation"` (an out-of-session verb => class `blocked`,
#   NOT waivable) parsed as `needs='design decision'` => class `ask`, `waivable: True`, and
#   the verdict moved BLOCKED -> DECIDE. A leaked-secret item became one-word-waivable from
#   bytes the finding text supplied. Two spaces happened to be safe only by accident -- the
#   literal is a substring of it -- which is the kind of coincidence that makes a literal
#   look like it works.
#
# The rule this generalizes to is the one FB-0109 keeps re-learning one layer at a time:
# **a defense must match on the same grammar its consumer parses with.** A literal guarding a
# regex is not a guard, it is a sample of one.
#
# Direction is safe: widening the match defangs MORE prose, never less, and defanging is
# already the chosen behaviour over refusal (FB-0062 -- a finding legitimately discussing a
# resolution verb is ordinary prose and must not abort the ship). The em dash stays an em
# A PROSE em dash stays an em dash (`"a — b"` passes through byte-identically); it is the
# SEPARATOR's em dash that is swapped for a double hyphen, so the phrase stays readable to
# the human ("-- needs: re-run").
#
# One documented side effect: `_FIELD_SEP_RE` matches `\s+` before the separator and emits a
# single space, so a TAB immediately before ` — needs:` is normalized to a space. That is a
# narrow, deliberate exception to the "not a general whitespace collapse" rule stated for
# `_collapse_newlines` below -- it applies ONLY to the whitespace that is part of a matched
# separator, never to whitespace inside the finding's prose.
#
# NOT derived from `_LINE_RE` itself: that means defining the field vocabulary in
# `manifest_contract.py` and compiling `_LINE_RE` from it, which is the roadmapped
# `FIELD_SEPS` item. Note for whoever takes it -- deriving the token SET is necessary but
# NOT sufficient: the derivation must also make both sides agree on WHITESPACE, or the
# compiled regex will keep accepting separators the defang never sees.
_FIELD_SEP_RE = re.compile(r"\s+—\s*(needs|confidence|candidate resolutions?)\s*:")
_DEFANG_NOTE = (" (flow neutralized structural markers your text quoted so they cannot forge "
                "manifest fields; your original wording is in {src})")


def _defang_fences(text: str, source: str = "") -> str:
    """Neutralize every token the CONSUMER treats as structural, and say so if any fired.

    Not a refusal: a criterion legitimately discussing the sentinel design or a resolution verb
    is ordinary prose, and exiting 2 there would abort the ship (FB-0062). But the result is
    rendered verbatim as a human's question headline, so a silent substitution reads as flow
    having eaten their text -- the note turns that into "flow told me what it did, and where
    the original is."
    """
    fired = False
    for marker, inert in _DEFANGED.items():
        if marker in text:
            text = text.replace(marker, inert)
            fired = True
    # Field separators: same grammar the parser uses (see _FIELD_SEP_RE above).
    text, n = _FIELD_SEP_RE.subn(lambda m: " -- " + m.group(1) + ":", text)
    if n:
        fired = True
    if fired:
        text += _DEFANG_NOTE.format(src=source or "the finding file")
    return text


def clean_text(text: str, source: str = "") -> str:
    """Free text made safe for one entry line: one line, with nothing in it that reads as the entry's own structure."""
    return _defang_fences(_collapse_newlines(text.strip()), source=source)


def entry_line(kind: str, needs: str, finding: str, resolution: str = "",
               confidence: str = "decision-required") -> str:
    """The one place that owns the line shape. Its text must already be `clean_text`."""
    if kind not in KINDS or needs not in VERBS:
        raise ValueError(f"not a manifest entry: kind {kind!r}, needs {needs!r}")
    return (f"- [{kind}] {finding} — needs: {needs} — confidence: {confidence}"
            f" — candidate resolutions: {resolution or '(none drafted)'}")


def _read_text_arg(path: str, flag: str) -> str:
    """Read a free-text field from a file, refusing every unsafe shape LOUDLY.

    Every refusal here exits 2 rather than degrading, and the producer templates
    pair their `add-entry` call with `|| exit 1` so a refusal cannot be mistaken
    for "no entry was owed" (FB-0062). The guard lives in the ENGINE and not in
    shell prose because a shell guard can be stranded in the wrong Bash tool call
    -- the Write that creates this file happens between two Bash calls, so shell
    variables do not survive to the call that runs `add-entry`.
    """
    p = Path(path)
    # CONFINEMENT, before any other check. The write side (`scratch-path`) confines to
    # `_repo_scratch`, refuses path-shaped `--name`, and unlinks plants pre-Write; the read
    # side confined nothing, so `--finding-file /etc/passwd` read it and spliced the content
    # into the manifest -> the PR body. That is the same outcome the symlink refusal below
    # exists to prevent, reachable by naming the file directly instead of linking to it.
    # `resolve()` closes three holes at once: arbitrary-path read, `..` traversal, and a
    # PARENT-directory symlink (`p.is_symlink()` is only one component deep, so
    # `.flow/evil/ -> ~/.ssh` walked straight through it).
    try:
        rp = p.resolve()
    except OSError:
        rp = p
    allowed = Path(_repo_scratch("x")).parent.resolve()
    # NAME as well as directory. `.flow/` is not only producer scratch -- it also parks
    # `verify-findings.json` (verify-build's captured run output, which can carry app stdout
    # and env), `sec-diff.patch` / `staff-diff.patch` (the entire diff), and the rendered
    # report. A directory-level check let a producer publish a NEIGHBOUR into the PR body by
    # naming it -- the same outcome the symlink and confinement guards exist to stop, reached
    # without leaving the trusted directory. The write side already restricts `--name` to this
    # pattern; the read side must agree, or one contract has two disagreeing halves (FB-0074).
    if rp.parent != allowed or not _SCRATCH_NAME_RE.fullmatch(rp.name):
        # `{path!r}` not `{path}`: caller-controlled, may carry control characters that would
        # print straight to the terminal. Matches the --name refusal's convention.
        print(f"BLOCKER: {flag} {path!r} is not a producer field file. Call "
              f"`scratch-path --name <slug>` and pass the path it prints -- e.g. "
              f"`--name security-finding.txt`. It must sit in {allowed} with a name matching "
              f"{_SCRATCH_NAME_RE.pattern}. Reading any other path -- INCLUDING a neighbour in "
              f"that same directory, such as verify-findings.json or sec-diff.patch -- would "
              f"splice its contents into the PR body. Nothing was recorded.", file=sys.stderr)
        raise SystemExit(2)
    # CWE-59, read side. `.flow/` is git-checkout-plantable, so `finding.txt` can be
    # a symlink to ~/.ssh/id_rsa or .git/config; reading through it would splice that
    # content into a PR body. Mirrors the write-side refusal in `_repo_scratch`.
    # Checked BEFORE any read, and the message never echoes the file's content --
    # a BLOCKER message that interpolated the offending bytes would leak while
    # reporting the leak (FB-0004: assert on what would leak, not on a proxy).
    if p.is_symlink():
        print(f"BLOCKER: {flag} {path} is a symlink -- refusing to read flow scratch "
              f"through it (CWE-59). Write the text to a real file.", file=sys.stderr)
        raise SystemExit(2)
    if not p.exists():
        print(f"BLOCKER: {flag} {path} does not exist. Write the text there with the "
              f"Write tool FIRST, then run this command. Nothing was recorded.",
              file=sys.stderr)
        raise SystemExit(2)
    if not p.is_file():
        print(f"BLOCKER: {flag} {path} is not a regular file. Nothing was recorded.",
              file=sys.stderr)
        raise SystemExit(2)
    raw = p.read_text(encoding="utf-8", errors="replace")
    if not raw.strip():
        # An empty file is the signature of "the Write tool never ran" -- the one
        # failure a shell `[ -n "$VAR" ]` guard cannot see at all.
        print(f"BLOCKER: {flag} {path} is empty. The text was never written, so there "
              f"is nothing to record -- and an empty finding would reach the human as "
              f"a blank question. Nothing was recorded.", file=sys.stderr)
        raise SystemExit(2)
    return clean_text(raw, source=path)


class _RemovedTextFlag(argparse.Action):
    """Refuse a REMOVED raw-argv free-text flag, at the DECLARATION site.

    Kept declared rather than deleted so a stale copy-paste -- flow's own
    dev-docs/history/ entries carry literal invocations in the old argv spelling, and
    agents read history docs -- is told the new spelling instead of handed an argparse
    usage dump. This is NOT an equal-status path: there is no flag, env var or fallback
    by which argv text reaches the manifest.

    An Action rather than a manual check in each handler, because the manual form needed
    three coordinated special cases -- a call at every handler, a `default=None` sentinel,
    and a hand-rolled re-implementation of `required=True` (the real one had to be dropped
    so argparse's required-check could not pre-empt the teaching message). All three
    collapse here: the Action fires DURING parsing, before the required-check, so
    `--finding-file` goes back to `required=True`. It also fails CLOSED for a future
    subcommand that declares the flag and forgets to call a rejector -- which the manual
    shape did not.
    """

    def __init__(self, option_strings, dest, **kw):
        kw["nargs"] = "?"
        kw["help"] = argparse.SUPPRESS
        super().__init__(option_strings, dest, **kw)

    def __call__(self, parser, namespace, values, option_string=None):
        name = (option_string or "").lstrip("-")
        print(
            f"BLOCKER: --{name} was REMOVED (FB-0108). Free text must arrive as a "
            f"FILE PATH, not a shell argument: untrusted text spliced into a shell "
            f"word can break out of it, and no quoting convention survives every "
            f"future author. Use --{name}-file PATH instead -- write the raw text "
            f"there with the Write tool (never a heredoc: a payload containing the "
            f"delimiter escapes it), then pass the path. "
            f"`scratch-path --name <slug>` resolves a safe path for you.",
            file=sys.stderr)
        raise SystemExit(2)


def _load_entries(path: str) -> list[dict[str, Any]]:
    # A missing manifest file is the COMMON case — no producer fired, so there is
    # nothing to triage. That is an empty manifest, not an error. (`parse` keeps
    # failing loud on a missing file; the two commands have different contracts.)
    if path != "-" and not Path(path).exists():
        return []
    raw = _read(path)
    try:
        data = json.loads(raw)
    except ValueError:
        return parse_entries(raw)
    if isinstance(data, dict):
        data = data.get("entries", [])
    if not isinstance(data, list):
        print("malformed entries input", file=sys.stderr)
        raise SystemExit(2)
    for e in data:
        e.setdefault("fingerprint", _fingerprint(e.get("kind", ""), e.get("finding", "")))
        e.setdefault("already_attempted", False)
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("parse")
    p.add_argument("--body-file", required=True)

    for name in ("classify", "render-manifest", "render-decisions"):
        p = sub.add_parser(name)
        p.add_argument("--entries-file", required=True)
        p.add_argument("--state-file")
        p.add_argument("--body-file")
        p.add_argument("--branch", default="")

    p = sub.add_parser("init-state")
    p.add_argument("--branch", required=True)
    p.add_argument("--allow-detached", action="store_true")
    p.add_argument("--path")

    p = sub.add_parser("manifest-path")
    p.add_argument("--branch", required=True)
    # Opt-in for a deliberate detached-HEAD read. Producers never pass it, so an unset
    # variable still fails loud; a caller that means it can still resolve the path.
    p.add_argument("--allow-detached", action="store_true")

    p = sub.add_parser("state-path")
    p.add_argument("--branch", required=True)
    p.add_argument("--allow-detached", action="store_true")

    p = sub.add_parser("init-run")
    p.add_argument("--branch", required=True)
    p.add_argument("--allow-detached", action="store_true")

    for name in ("record-attempt", "waive"):
        p = sub.add_parser(name)
        p.add_argument("--branch", required=True)
        p.add_argument("--allow-detached", action="store_true")
        p.add_argument("--kind", required=True)
        p.add_argument("--finding-file", required=True)
        # REMOVED (FB-0108) -- same rejection arm as `add-entry`. These two take the
        # SAME untrusted finding text (it must fingerprint-match a manifest entry), so
        # leaving argv here would leave the hazard at the site that needs the exact
        # same bytes. No --resolution/--resolution-file: neither subcommand has ever
        # had a resolution field, and the record they write carries only
        # fingerprint/kind/finding.
        p.add_argument("--finding", action=_RemovedTextFlag)
        p.add_argument("--path")

    p = sub.add_parser("add-entry")
    p.add_argument("--kind", required=True)
    p.add_argument("--needs", required=True)
    # required=True is safe again: the removed flags reject during PARSING (see
    # _RemovedTextFlag), so argparse's required-check can no longer pre-empt the
    # teaching message.
    p.add_argument("--finding-file", required=True)
    p.add_argument("--resolution-file")
    # REMOVED (FB-0108), declared only to reject with a message that teaches.
    p.add_argument("--finding", action=_RemovedTextFlag)
    p.add_argument("--resolution", action=_RemovedTextFlag)
    p.add_argument("--confidence", default="decision-required")
    p.add_argument("--attempted", action="store_true")

    # Resolve + sanitize scratch paths, then print one per line. Repeated --name so a
    # producer gets its finding and resolution paths from ONE call: two calls would
    # invite the agent to reuse one path for both, and `record-attempt`/`add-entry` at
    # the visual-deliverable site pass deliberately DIFFERENT text whose fingerprints
    # must not collapse (classify() reads `fp in attempted_fps` to pick the entry's
    # class, so a shared path would silently change a verdict).
    p = sub.add_parser("scratch-path")
    p.add_argument("--name", action="append", required=True)

    p = sub.add_parser("state")
    p.add_argument("--branch", required=True)
    p.add_argument("--allow-detached", action="store_true")
    p.add_argument("--path")
    p.add_argument("--body-file")

    args = ap.parse_args(argv)

    if args.cmd == "scratch-path":
        # Unlink each target BEFORE printing. Order is load-bearing: the caller's
        # Write happens after this returns, so unlinking here removes a planted
        # symlink instead of writing THROUGH it. A read-time check cannot help --
        # by then the victim file has already been clobbered, and the Write tool is
        # not flow's to gate. Unconditional `unlink` is safe because every path here
        # is engine-computed ephemeral scratch the caller is about to rewrite; it is
        # never caller-supplied (only a --name slug is). Same idiom as ship-spike's
        # `rm -f "$STAGES" "$STAGES.tmp"`, for the same CWE-59 sub-case.
        # ALLOWLIST, not a denylist. The first version enumerated bad shapes ("/", "..")
        # and therefore accepted `--name .gitignore` and `--name manifest-<branch>.md` --
        # and since this subcommand UNLINKS its target before printing, either would have
        # deleted flow's own self-ignore or the run manifest. A denylist in the PR whose
        # thesis is "encode the rule, not the exceptions" (FB-0100). This pattern admits
        # only producer field files, so anything added later fails closed.
        for name in args.name:
            if not _SCRATCH_NAME_RE.fullmatch(name):
                print(f"BLOCKER: --name {name!r} is not a producer field file. Pass a bare "
                      f"slug matching {_SCRATCH_NAME_RE.pattern} -- e.g. "
                      f"--name security-finding.txt. (This subcommand CLEARS the file it "
                      f"names, so the pattern is an allowlist, not a style rule.)",
                      file=sys.stderr)
                return 2
            target = Path(_repo_scratch(name))
            try:
                target.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print(f"BLOCKER: could not clear {target}: {exc}", file=sys.stderr)
                return 2
            print(target)
        return 0

    if args.cmd == "add-entry":
        # One place owns the line shape. Producers name their values; they never
        # hand-compose the em-dash format, so there is nothing for a parser to
        # defensively un-mangle later. Validate against the closed vocabularies
        # at WRITE time rather than fail-safing at classify time.
        #
        if args.kind not in KINDS:
            print(f"unknown kind {args.kind!r}; expected one of {', '.join(KINDS)}", file=sys.stderr)
            return 2
        if args.needs not in VERBS:
            print(f"unknown needs verb {args.needs!r}; expected one of {', '.join(VERBS)}", file=sys.stderr)
            return 2
        finding = _read_text_arg(args.finding_file, "--finding-file")
        resolution = (_read_text_arg(args.resolution_file, "--resolution-file")
                      if args.resolution_file else "")
        if args.attempted:
            finding = f"{finding} ({ATTEMPTED_MARKER})"
        # `--confidence` is the one text field that is neither vocabulary-validated (like
        # --kind/--needs) nor file-delivered (like the two free-text fields), so it went in raw.
        # Only literal values ship today, but it is one call away from the same rule.
        confidence = _defang_fences(_collapse_newlines(args.confidence), source="--confidence")
        print(entry_line(args.kind, args.needs, finding, resolution, confidence))
        return 0

    if args.cmd == "parse":
        print(json.dumps({"entries": parse_entries(_read(args.body_file))}, indent=2))
        return 0

    if args.cmd in ("classify", "render-manifest", "render-decisions"):
        entries = _load_entries(args.entries_file)
        body = _read(args.body_file) if args.body_file else None
        state = load_state(args.branch, args.state_file, body)
        result = classify(entries, state)
        if args.cmd == "classify":
            print(json.dumps(result, indent=2))
        elif args.cmd == "render-manifest":
            print(render_manifest(result))
        else:
            print(render_decisions(result))
        return 0

    # The empty-branch guard applies to EVERY branch-taking subcommand, not just manifest-path.
    # `init-run` is the one that made this more than tidiness: it TRUNCATES, so an unset $BRANCH
    # clears the detached manifest while producers append to the real one, leaving last run's
    # entries in place. The rest mostly fail safe (a lost waiver is not subtracted), but one
    # contract should not hold at one of seven call sites (FB-0010 fan-out).
    if getattr(args, "branch", None) is not None and not args.branch.strip() \
            and not getattr(args, "allow_detached", False):
        print(f"BLOCKER: {args.cmd} --branch is empty. This is almost always an unset shell "
              f'variable read across a Bash-call boundary. Pass --branch "$(git branch '
              f'--show-current)". To tell the two cases apart, RUN that command: if it prints a '
              f"branch name your variable was empty and your HEAD is fine -- fix the variable. "
              f"Only if it prints nothing are you genuinely detached, and only then does "
              f"--allow-detached apply.", file=sys.stderr)
        return 2

    if args.cmd == "manifest-path":
        # FAIL CLOSED on an empty branch. It used to return `manifest-detached.md` at exit
        # 0, which is precisely what converted a `--branch "$BRANCH"` read across a Bash-call
        # boundary from a loud error into a silent gate bypass: the producer appended to a
        # file Step 7a.5 never reads, `|| exit 1` passed, the real manifest stayed empty, and
        # the verdict came back READY over an unresolved blocker.
        print(_default_manifest_path(args.branch))
        return 0

    if args.cmd == "state-path":
        # Resolve WITHOUT creating. Readers (§7a.6 render, §8 hand-off, §7c
        # reconcile) must use this, never `init-state`: materializing an empty
        # record makes a LOST state look `present`, which re-enables `auto` and
        # silently defeats invariant 5 on exactly the cross-session/fresh-host
        # reconcile it exists to protect. Only a fresh run (§7a.5) may init.
        print(_default_state_path(args.branch))
        return 0

    if args.cmd == "init-run":
        # Truncate the manifest for a FRESH run. Called once at pre-flight, before
        # any producer appends. Deliberately separate from `init-state`, which is
        # called again later and must preserve recorded waivers/attempts.
        mp = _default_manifest_path(args.branch)
        try:
            open(mp, "w", encoding="utf-8").close()
        except OSError as exc:
            print(f"⚠️ [manifest-triage] could not reset {mp}: {exc}", file=sys.stderr)
            return 2
        print(mp)
        return 0

    if args.cmd == "init-state":
        path = _write_state(args.branch, args.path, lambda d: None)
        print(path)
        return 0

    if args.cmd in ("record-attempt", "waive"):
        finding = _read_text_arg(args.finding_file, "--finding-file")
        # Fingerprint stability across this change is load-bearing: a waiver the
        # human gave BEFORE it must still subtract its entry after. It holds
        # mechanically, not by luck -- `_fingerprint` already normalises with
        # `re.sub(r"\s+", " ", ...).lower()`, so it is newline- and case-insensitive
        # and `_collapse_newlines` cannot move it. Pinned against a literal hex
        # value captured from the pre-change tree in the eval harness.
        rec = {
            "fingerprint": _fingerprint(args.kind, finding),
            "kind": args.kind,
            "finding": finding,
        }
        key = "attempts" if args.cmd == "record-attempt" else "waivers"

        def mutate(d, rec=rec, key=key):
            if not any(x.get("fingerprint") == rec["fingerprint"] for x in d[key]):
                d[key].append(rec)

        path = _write_state(args.branch, args.path, mutate)
        print(path)
        if args.cmd == "waive":
            # A waiver keyed to a finding that is not on the current manifest can
            # never subtract anything (invariant 6). Fail-safe, but the caller
            # deserves a signal rather than a silent no-op + a still-drafted PR.
            mp = _default_manifest_path(args.branch)
            # An ABSENT manifest has zero entries, so it matches nothing — the same
            # signal, not a reason to stay silent. The likeliest real trigger is a
            # wrong --branch (which resolves a different manifest path), and exiting
            # 0 there is the FB-0010 silent-skip shape.
            if Path(mp).exists():
                fps = {e["fingerprint"] for e in parse_entries(_read(mp))}
                missing_note = ""
            else:
                fps = set()
                missing_note = " (no manifest file at that path — check --branch)"
            if rec["fingerprint"] not in fps:
                print(f"⚠️ [manifest-triage] no entry on {mp} matches [{args.kind}] "
                      f"{finding!r}{missing_note} — the waiver was recorded but will "
                      "subtract nothing. Check the finding text matches verbatim.",
                      file=sys.stderr)
                return 3
        return 0

    if args.cmd == "state":
        body = _read(args.body_file) if args.body_file else None
        print(json.dumps(load_state(args.branch, args.path, body), indent=2))
        return 0

    # Unreachable: the subparser is required and every command is handled above.


if __name__ == "__main__":
    raise SystemExit(main())
