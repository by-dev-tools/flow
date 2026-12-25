#!/usr/bin/env python3
"""Eval harness for the worker->orchestrator message-label convention (FB-0132).

Pins the prose contract `[w:<short-name>] <STATUS>` -- the opener every worker puts
on a message back to the orchestrator seat -- at EVERY site that states the ping
contract, plus the `/flow:orchestrate` status-only digest path that the same work
added.

Run:  python3 plugins/flow/evals/run_ping_label_evals.py

WHY THE SITE LIST IS DERIVED *AND* PINNED -- it takes both
----------------------------------------------------------
Four files state this one contract, which is the FB-0010 fan-out class: a value in N
files held together by author memory. A hardcoded list of four paths would be the bug
rather than the defense -- a fifth site added later would state the contract without
the label and nothing would notice.

So `contract_sites()` GREPS for the contract's own trigger phrase ("on a blocking
question" -- the middle of the three triggers the brief instructs a worker to report
on) across the three surfaces that DEFINE the contract, and every file it finds must
carry the convention. `dev-docs/` is excluded on purpose: plan, history and feedback
entries quote the contract as a narrative record of a decision, and a record of what
was decided is not a statement of the live rule. Adding a contract surface under
`plugins/flow/` or `research/` is what must fail, and does.

Measured at the COMPOSED layer, not just in a predicate (general.md § Consistency item 4,
third corollary): a throwaway `research/__probe-fifth-site.md` stating only the trigger
phrase was picked up as a fifth site and failed 6 of the 7 per-site checks by name; it goes
back to green on removal. The grep is therefore known to be able to *find* a new site, which
is the half of this design that a mutation of existing text cannot demonstrate.

**But a derived sweep alone is only half a check, and the missing half was MEASURED on this
harness before it shipped.** A grep-derived list protects against a site being ADDED without
the convention. It cannot protect against a site DROPPING OUT, because a file that stops
matching the trigger phrase stops being a site -- and its seven per-site checks leave with it.
Reworded `plugins/flow/docs/workflow.md`'s trigger to "when blocked", deleted the convention
paragraph from it outright, and added one conforming fifth site under `research/`: the harness
printed `passed: 0 failing check(s)` while the shipped consumer doc carried none of the
contract. A `len(sites) >= 4` floor does not catch it either -- the fifth site satisfies the
count -- and that floor is itself the hardcoded number this design claims to avoid.

That is general.md § Consistency item 3 exactly: the sweep passed both when the contract was
honored *and* when a site quietly stopped stating it. So the list is **both** halves, unioned:

  * `KNOWN_SITES` -- the sites that state the contract today, pinned explicitly. Every one must
    still be found by the sweep. A dropout therefore fails as a REMOVAL, loudly, naming the
    path; retiring a site is a deliberate edit to this tuple, not something a reword can do.
  * `contract_sites()` -- the derived sweep, which catches ADDITIONS the pin cannot know about.

Neither half is redundant and neither is sufficient. If you retire a contract site on purpose,
delete it from `KNOWN_SITES` in the same commit, which is the edit that makes the intent legible.

INSTRUMENT VALIDATION (general.md § Consistency item 4)
------------------------------------------------------
Every assertion here is a substring/shape check over shipped prose, so the whole
harness could silently degrade to "clean" -- a typo in a canonical string would make
it unfalsifiable, not failing. Arm 4 therefore runs the same predicates against MUTATED
copies of the real text (template removed, a status renamed, a fifth status added, a trigger
unmapped, a trigger mapped twice, the mapping reworded, uniqueness dropped, the firewall rule
dropped, a digest state renamed, a doc-slot write added) and FAILS if any mutation is still
accepted. It runs on EVERY invocation rather than behind a flag, because CI passes no flags
and a validation step you have to opt into is one that does not run.

DELETION CRITERION
-----------------
Delete this harness when the label convention stops being prose -- i.e. when the dispatch
backend wraps worker messages and the opener is produced mechanically rather than by a worker
following an instruction. At that point the contract is enforced where it happens and pinning
four prose copies is maintaining a shadow of a real mechanism. Also delete if the convention
itself is retired: a harness pinning a withdrawn rule is worse than no harness, because it
makes the rule look live.

WHAT IT COVERS
  sites-derived    -- the sweep is non-vacuous and finds at least every pinned site.
  sites-pinned     -- every KNOWN_SITES path still states the contract (the DROPOUT half;
                      measured bypass without it -- see above).
Every row below is labelled with the check id it actually PRINTS, so a FAIL line can be
grepped straight back to the row that explains it. (The first draft used a second, prettier
naming -- `wall 1`, `store 1` -- which is the FB-0010 fan-out class in a single file.)

  template          -- every site carries the opener's template verbatim.
  mapping           -- every site carries the canonical mapping line VERBATIM; this is what
                       "stated identically at every site" means operationally, and it is also
                       the pin that catches a renamed status.
  status-set-exact  -- the published status set is EXACTLY the four, PARSED OUT OF THE FILE
                       (not out of the MAPPING constant -- the first draft read the constant,
                       which made this check tautological). Adding a fifth fails here.
  no-extra-status   -- paired negative: no `<trigger> -> `STATUS`` pair maps to an unpublished
                       status, and the one token the plan considered and rejected (`STALLED`)
                       appears nowhere. Word-boundary-anchored on the LEFT, because
                       "INSTALLED" ends in "STALLED" and a naive substring check fires on four
                       innocent sentences in this repo.
  triggers          -- all three ping triggers (completion / blocking question / stall) are
                       mapped, each to exactly one status, parsed from the file.
  unique            -- every site states that short-names must be unique across live workers.
  firewall          -- every site states the loopback-in-a-code-span delivery failure.
  orch-skips-5-and-6 -- the status path names steps 5 AND 6 as skipped, with a reason each.
  orch-reuses-0-4   -- it names the derivation it reuses, and adds none of its own.
  orch-stores-no-table -- it keeps no table, writes to no doc slot, and has a deletion criterion.
  orch-states-are-asks-states -- its table defines exactly the states `ask.py digest` accepts, and none
                       of them is a word from the message contract above.
  orch-digest-is-rendered -- `ask.py` draws the digest over every record, and gaps are reported.
                       What the digest looks like is checked on its output, in run_ask_evals.py.
  orch-waiting-or-dead -- the last message is read before git, a session-limit kill is `quiet` whatever
                       was pushed, and not knowing is `can't tell`, never the reassuring state.
  orch-sanitizes-repo-derived-refs -- the three commands that take a branch name quote it, and the
                       section says to reduce it to [A-Za-z0-9._/-] first.
  cross-trigger-surface-stated -- a status request REACHES \u00a78: the frontmatter description
                       advertises the status phrasing, \u00a78 states the boot-is-a-superset
                       tie-break, and `/flow:workflow-help`'s catalog row names it. The entry
                       condition every other \u00a78 check silently assumed.
  cross-step5-precondition-at-step-5 -- step 5 carries its own precondition (and the reason),
                       not only \u00a78's skip rationale -- step 5 is on the BOOT path too, so a
                       \u00a78-scoped pin would let the rule vanish from the step that acts.
  cross-brief-budget-matches-reality -- `/flow:spawn` \u00a73's stated line budget is RECOUNTED
                       against the rendered brief rather than asserted as a literal. Both
                       figures were already wrong by ~75% once.
  orch-0-section-present -- the status section exists at all; a gate, since an absent section
                       makes every orch check above vacuous.

WHAT IT DELIBERATELY DOES NOT COVER -- read this before treating green as coverage
  * **A worker's actual message.** Nothing wraps worker output, so this harness pins the
    four CONTRACT DOCS and nothing observes whether a worker honored the opener. Green here
    means "the contract is stated identically everywhere it is stated", never "the convention
    is followed".
  * **The RENDERED brief.** `/flow:spawn`'s Contract block is transcribed by a model into
    `.flow/brief-<item>.md`; this pins the skill file, not the brief that reaches a worker.
    A paraphrase at write time breaks the convention and leaves this harness green. Tracked
    in the roadmap -- the fix is a shipped partial the brief is built from.
  * **The firewall drop itself.** A message the channel ate is unobservable from the sending
    end, so `firewall` pins the RULE's presence, not the delivery.
  Stated here rather than left to the deletion criterion to imply, because a reader checking
  what green means looks at the coverage list, not at the retirement condition.
"""

from __future__ import annotations

import functools
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
PLUGIN = HERE.parent
REPO = PLUGIN.parent.parent

# ---------------------------------------------------------------- the contract text
# These five strings are the convention. They are written ONCE, here, and asserted
# verbatim at every site -- which is what makes "stated identically" checkable rather
# than a thing a reader has to eyeball across four files.
TEMPLATE = "`[w:<short-name>] <STATUS>`"
MAPPING = (
    "completion → `DONE` · blocking question → `BLOCKED` · stall → `BLOCKED` "
    "(same next action; the body carries the distinction) · parked at a plan gate → `GATE` "
    "· no action needed → `FYI`"
)
UNIQUE = ("Short-names must be unique across live workers — two workers on one label defeats "
          "the convention.")
FIREWALL = ("Report a localhost or loopback health check in **plain text, never inside a code "
            "span** — the message channel's firewall silently drops a message carrying a "
            "loopback URL in backticks, and the identical text without them delivers.")

STATUSES = {"GATE", "DONE", "BLOCKED", "FYI"}
TRIGGERS = ("completion", "blocking question", "stall")

# The trigger phrase that identifies a file as STATING the ping contract.
CONTRACT_PHRASE = "on a blocking question"
# Surfaces that DEFINE the contract. dev-docs/ is excluded -- see the module docstring.
#
# The exclusion is drawn as a DIRECTORY but the rule it stands for is a ROLE ("a statement of
# the live rule", not "a record of a decision"), and the two do not coincide perfectly: the
# research plan below is a design doc carrying dogfood checkmarks, i.e. partly a record. It is
# included anyway, and deliberately, because it declares itself canonical -- its own header
# reads "where any older doc disagrees with this one, this one wins" -- which makes it a live
# rule regardless of its genre. Judge a new surface by that test, not by which directory it
# landed in.
CONTRACT_ROOTS = (
    PLUGIN / "skills",
    PLUGIN / "docs",
    REPO / "research",
)

# The DROPOUT half of the site list (see the module docstring). Pinned paths, relative to the
# repo root. Retiring a contract site means deleting its line here in the same commit.
KNOWN_SITES = (
    "plugins/flow/skills/spawn/SKILL.md",            # the brief -- the operative copy
    "plugins/flow/docs/workflow.md",                 # the shipped consumer doc
    "research/2026-08-23-flow-cloud-workflow-plan.md",   # canonical design, §4.8 rule 6
    "research/orchestrator-field-manual.md",         # operational residue, S3
)

ORCH = PLUGIN / "skills" / "orchestrate" / "SKILL.md"

_spec = importlib.util.spec_from_file_location("flow_ask", str(PLUGIN / "skills/flow/lib/ask.py"))
ASK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ASK)

# The blind spots, as data rather than prose, so the docstring and the clean-pass footer cannot
# disagree. Printed on every green run -- see main().
DOES_NOT_COVER = (
    "a worker honored the opener (nothing wraps worker messages; this pins the contract docs)",
    "the RENDERED brief carries it (this pins the skill file, not .flow/brief-<item>.md)",
    "a message was delivered (a message the channel ate is unobservable from the sending end)",
)

fails = 0


def check(cid, ok, detail=""):
    global fails
    if ok:
        print(f"PASS  [{cid}]")
    else:
        fails += 1
        print(f"FAIL  [{cid}]" + (f"  — {detail}" if detail else ""))
    return ok


def contract_sites() -> list[Path]:
    """Every file on a contract-defining surface that STATES the ping contract."""
    out = []
    for root in CONTRACT_ROOTS:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*.md")):
            try:
                if CONTRACT_PHRASE in p.read_text(encoding="utf-8"):
                    out.append(p)
            except OSError:
                continue
    return out


# ------------------------------------------------------------------- the predicates
# Each takes raw text and returns (ok, detail). They are the ONLY place a rule is
# expressed, so the selftest arm (4) can run the identical predicate over mutated text.

def p_template(t):
    """The opener's template, verbatim.

    Deliberately does NOT also check that each status token appears: every one of them is a
    substring of MAPPING, so that half could never fail independently of `p_mapping` -- it only
    doubled the FAIL lines for one typo and forced every status-touching mutation below to name
    two keys (which the first draft got wrong). The statuses stay pinned twice over: verbatim by
    `p_mapping`, and parsed-from-the-text by `p_status_set_exact`.
    """
    return TEMPLATE in t, f"missing {TEMPLATE}"


def p_mapping(t):
    """The canonical mapping, compared WHITESPACE-NORMALIZED.

    Not a raw substring test: `MAPPING` is a single-line literal, so a raw test would force
    every site to carry it as one physical line -- and two of the four sites wrap at ~97
    characters, so the pin would have dictated a hard-wrap violation in prose it does not own.
    Normalizing both sides pins the SENTENCE rather than its line breaks, which is the thing
    "stated identically" actually means.
    """
    return _norm(MAPPING) in _norm(t), "canonical mapping line absent or reworded"


# `<trigger> -> `STATUS`` pairs, parsed out of THE FILE -- never out of the MAPPING
# constant above. Reading the constant is what the first draft of this harness did, and
# it made both predicates below tautological: they asserted a property of a literal
# sitting three lines away and would have stayed green over any edit to the shipped
# text. Measured on every site: exactly five pairs, four distinct statuses, so parsing
# the whole normalized file (rather than trying to delimit the clause) is unambiguous.
# BOUNDED repetition, not `[a-z ]*`. The unbounded form is O(n^2) in the length of a
# contiguous lowercase-and-space run, and `mapped_pairs` runs it over a whole file collapsed
# to ONE line. Measured on a pure `[a-z ]` blob: 5KB 118ms / 20KB 1.77s / 80KB 28.1s unbounded,
# against 1ms / 4ms / 16ms bounded. That is reachable in CI -- `ci.yml` runs on `pull_request`,
# and any `.md` under the contract roots containing the trigger phrase becomes a site, so a
# fork PR could burn the runner toward its ceiling on an obviously-failing branch. Five words
# is the cap because the longest real left-hand side is five ("parked at a plan gate");
# verified to parse the IDENTICAL pairs on all four sites before and after.
PAIR = re.compile(r"([a-z]+(?: [a-z]+){0,4}) \u2192 `([A-Z]{2,})`")


def _norm(s):
    """Collapse all whitespace runs to one space.

    Every prose pin below runs through this, so a site is free to wrap a pinned sentence at
    its own file's width. One definition, because a second copy would be the fan-out class.
    """
    return re.sub(r"\s+", " ", s)


# Memoized: three predicates ask the same site's text for the same pairs, and one site is
# 127 KB collapsed to a single line, where PAIR's `[a-z ]*` backtracks hard. Measured 18 calls
# per run, 11 of them on text already seen -- 220ms -> 87ms, same verdict. The decorator rather
# than hoisting the call into test_per_site deliberately: predicates must keep taking RAW TEXT
# so the selftest can run the identical predicate over a mutated copy.
@functools.lru_cache(maxsize=None)
def mapped_pairs(t):
    return PAIR.findall(_norm(t))


def p_status_set_exact(t):
    """The published set is exactly the four -- parsed from the text, not assumed."""
    pairs = mapped_pairs(t)
    if not pairs:
        return False, "no `<trigger> -> `STATUS`` pair found to parse a status set out of"
    found = {s for _, s in pairs}
    return found == STATUSES, f"text publishes {sorted(found)}, expected {sorted(STATUSES)}"


def p_no_extra_status(t):
    """Paired negative, two ways.

    (a) no pair maps a trigger to an unpublished status; (b) the one status the plan
    considered and rejected appears nowhere. (b) is word-boundary-anchored on the LEFT
    because `INSTALLED` ends in `STALLED` -- four innocent sentences in this repo say
    "INSTALLED" and a naive substring check fires on all of them.
    """
    # KNOWN CONSEQUENCE, deliberate: because the scan is over the whole file, a contract site
    # cannot *document* the rejected token either -- writing "a fifth status such as `STALLED`
    # was considered and rejected" into one of the four sites fails this check. That is the
    # intended trade (the four sites state the contract; the reasoning lives in the plan, the
    # history entry and FB-0132), but it is recorded here so the next editor reads the FAIL as
    # the rule working rather than as a contract breach.
    stray_pairs = sorted({s for _, s in mapped_pairs(t)} - STATUSES)
    rejected = sorted({m.group(0) for m in re.finditer(r"(?<![A-Z])STALLED\b", t)})
    bad = stray_pairs + rejected
    return not bad, f"unpublished status token(s): {bad}"


def p_triggers(t):
    """Each of the three ping triggers maps to exactly one status, in the text."""
    pairs = mapped_pairs(t)
    detail = []
    for trig in TRIGGERS:
        # `endswith`, not `==`: at one site the mapping is mid-sentence, so the first
        # pair's left side legitimately carries the leading prose with it.
        hits = {s for lhs, s in pairs if lhs == trig or lhs.endswith(" " + trig)}
        if len(hits) != 1:
            detail.append(f"{trig!r}->{sorted(hits) or 'unmapped'}")
    return not detail, f"trigger(s) not mapped to exactly one status: {detail}"


def p_unique(t):
    # Normalized for the same reason as p_mapping: pin the sentence, not its line breaks.
    return _norm(UNIQUE) in _norm(t), "short-name uniqueness rule absent"


def p_firewall(t):
    return _norm(FIREWALL) in _norm(t), "loopback-in-a-code-span delivery rule absent"


SITE_PREDICATES = {
    "template": p_template,
    "mapping": p_mapping,
    "status-set-exact": p_status_set_exact,
    "no-extra-status": p_no_extra_status,
    "triggers": p_triggers,
    "unique": p_unique,
    "firewall": p_firewall,
}


def status_section(t: str) -> str:
    """The `## 8. status` section of orchestrate/SKILL.md, to end of file or next `## `."""
    # No `(?!#)` guard: `^## ` already requires a space in column 2, so `### ` cannot match it.
    m = re.search(r"^## 8\. `status`.*?$(.*?)(?=^## |\Z)", t, re.M | re.S)
    return m.group(1) if m else ""


def p_orch_skips(sec):
    ok = ("Step 5" in sec and "Step 6" in sec
          and "Skip steps 5 and 6" in sec
          and "points live workers at" in sec
          and "boot setup" in sec)
    return ok, "steps 5/6 not both named as skipped with a reason each"


def p_orch_reuse(sec):
    ok = "Run steps 0 to 4, then stop" in sec and "no second derivation" in sec
    return ok, "does not name the derivation it reuses"


def p_orch_nostore(sec):
    bad = re.findall(r">\s*\$?\{?(?:planPath|roadmapPath)|>>?\s*dev-docs/|tee\s+dev-docs/", sec)
    ok = "Keep no table of your own" in sec and "Deletion criterion" in sec and not bad
    return ok, f"missing 'keep no table' or a deletion criterion, or it writes to a doc slot: {bad}"


def p_orch_sanitizes_refs(sec):
    """The injection fix is pinned, not just present.

    Measured during review: removing the single quotes from all three classification commands
    AND deleting the reduce-to-[A-Za-z0-9._/-] instruction were BOTH accepted by every other
    predicate here. It was the one claim in this section with a security consequence and the
    only one with no pin -- which is the inverse of how the pins should be distributed.
    """
    fence = re.search(r"```sh\n([^`]*git ls-remote[\s\S]*?)```", sec)
    cmds = fence.group(1) if fence else ""
    quoted = cmds.count("'<") >= 2 and "'origin/<branch>'" in cmds
    ok = (quoted
          and "grep -F --" in cmds
          and "[A-Za-z0-9._/-]" in sec
          and "Branch names are untrusted" in sec)
    return ok, ("the classification commands do not sanitize+quote repository-derived refs "
                f"(quoted={quoted} grep-F={'grep -F --' in cmds} "
                f"reduction-stated={'[A-Za-z0-9._/-]' in sec})")


def p_orch_states(sec):
    """The table defines exactly the states `ask.py digest` accepts, and none is a word a worker may send.

    A worker that has died can't report it, so what the seat concludes and what a worker says have to stay two sets.
    Read from the script and the table, not from a sentence about them.
    """
    table = [m.strip() for m in re.findall(r"^\| ([a-z' ]+) \|", sec, re.M)]
    return (table == list(ASK.STATES) and not {t.upper() for t in table} & STATUSES,
            f"the table has {table}; ask.py has {list(ASK.STATES)}; a worker sends {sorted(STATUSES)}")


def p_orch_renders(sec):
    """The digest is what the script prints, over every record, with what couldn't be read said out loud."""
    n = _norm(sec)
    ok = "ask.py\" digest .flow/digest.json --all" in n and "Send what it prints as it is" in n \
        and "Put what you couldn't read in `gaps`" in n
    return ok, "the digest isn't rendered by ask.py over every record, or gaps aren't reported"


def p_orch_waiting_or_dead(sec):
    """Git alone can't tell a worker parked at its plan from one a session limit killed after it pushed the plan: that
    was read as "parked, fine" for two days once. The last message comes first, and not knowing is its own state."""
    n = _norm(sec)
    parts = {"last message first": 0 <= n.find("Read the worker's last message first") < n.find("Otherwise look at git"),
             "limit kill wins over git": "the session limit was hit, the worker is `quiet`, regardless of what it pushed" in n,
             "can't read": "If you can't read its last message, or neither fits, it's `can't tell`" in n,
             "no reassuring default": "Never pick the reassuring state by default" in n,
             "dead example": "A session-limited worker whose last commit is `plan:` is `quiet`" in n,
             "parked example": "A worker whose last message hands over its plan is `waiting on you`" in n,
             "no opener": "reported no status" in n and "not from its prose" in n}
    return all(parts.values()), f"missing: {[k for k, v in parts.items() if not v]}"


ORCH_PREDICATES = {
    "skips-5-and-6": p_orch_skips,
    "reuses-0-4": p_orch_reuse,
    "stores-no-table": p_orch_nostore,
    "states-are-asks-states": p_orch_states,
    "digest-is-rendered": p_orch_renders,
    "waiting-or-dead": p_orch_waiting_or_dead,
    "sanitizes-repo-derived-refs": p_orch_sanitizes_refs,
}


# ------------------------------------------------------------------------ the arms
def test_sites() -> list[Path]:
    print("\n1. SITES -- a derived sweep UNIONED with a pinned set (both halves, see docstring)")
    sites = contract_sites()
    rel = [str(p.relative_to(REPO)) for p in sites]
    for r in rel:
        print(f"      site: {r}{'' if r in KNOWN_SITES else '   (not pinned -- a NEW site)'}")

    # The ADDITIONS half. Non-vacuity is asserted against the pin rather than a literal count:
    # `>= 4` would be the hardcoded number this design exists to avoid, and it passes when one
    # site drops out and another appears.
    check("sites-derived-nonvacuous", len(sites) >= len(KNOWN_SITES),
          f"grep for {CONTRACT_PHRASE!r} across "
          f"{[str(r.relative_to(REPO)) for r in CONTRACT_ROOTS]} found {len(sites)} site(s): "
          f"{rel} -- fewer than the {len(KNOWN_SITES)} pinned, so the sweep is under-reading "
          "and every per-site check below is weaker than it looks.")

    # The DROPOUT half, and the one that was measured missing. A pinned site that the sweep no
    # longer finds has stopped stating the contract -- which the derived list reports as
    # "nothing to check" rather than as a failure.
    for known in KNOWN_SITES:
        found = known in rel
        on_disk = (REPO / known).is_file()
        check(f"sites-pinned:{known}", found,
              ("file is MISSING from disk" if not on_disk else
               f"file exists but no longer contains {CONTRACT_PHRASE!r}, so it dropped out of "
               "the sweep and its per-site checks did NOT run. Either restore the contract "
               "statement, or retire the site by deleting it from KNOWN_SITES -- do not let a "
               "reword silently remove a contract surface."))

    # Union: the pinned sites are checked even when the sweep missed them, so a dropout fails
    # its per-site predicates too rather than only this one line.
    for known in KNOWN_SITES:
        pk = REPO / known
        if pk.is_file() and pk not in sites:
            sites.append(pk)
    return sites


def test_per_site(sites: list[Path]) -> None:
    print("\n2. PER SITE -- the convention, stated identically")
    for p in sites:
        rel = str(p.relative_to(REPO))
        t = p.read_text(encoding="utf-8")
        for name, pred in SITE_PREDICATES.items():
            ok, detail = pred(t)
            check(f"{name}:{rel}", ok, detail)


# ---------------------------------------------------- 6. CROSS-SITE / WHOLE-FILE CHECKS
# These three take whole FILES rather than the §8 section, so they cannot be ORCH_PREDICATES
# (which are handed `sec`). Each closes an "undeclared behaviour" `/flow:audit-coverage` found
# after the first round of declarations -- i.e. each was a real behaviour with no pin.

SPAWN = PLUGIN / "skills" / "spawn" / "SKILL.md"
WORKFLOW_HELP = PLUGIN / "skills" / "workflow-help" / "SKILL.md"


def c_trigger_surface():
    """A status request actually REACHES §8 — the precondition every other §8 check assumes.

    Declared criteria all pinned what the digest renders *once the path is reached*; nothing
    pinned the entry condition. Three surfaces have to agree: the frontmatter description (what
    the model routes on), §8's own tie-break, and the printed command catalog a human reads.
    """
    orch = ORCH.read_text(encoding="utf-8")
    fm = orch.split("---", 2)[1] if orch.startswith("---") else ""
    desc_advertises = "status" in fm and "where do things stand" in fm
    sec = status_section(orch)
    tie_break = _norm(sec).count("do the full boot") >= 1 and "superset" in _norm(sec)
    catalog = "status" in WORKFLOW_HELP.read_text(encoding="utf-8")
    ok = desc_advertises and tie_break and catalog
    return ok, (f"the status path's entry condition is not stated at all three surfaces "
                f"(description={desc_advertises} tie-break={tie_break} catalog={catalog})")


def c_step5_precondition():
    """Step 5's precondition lives AT STEP 5, not only in §8's skip rationale.

    §8's pin is scoped to §8's text, so deleting the blockquote at step 5 left that pin green
    while the rule vanished from the step that performs the action. Step 5 is on the BOOT path
    too, so this is not a status-path behaviour.
    """
    orch = _norm(ORCH.read_text(encoding="utf-8"))
    at_step_5 = ("Precondition \u2014 run this ONLY from the session that is becoming the addressee"
                 in orch)
    says_why = "points the whole fleet at" in orch
    ok = at_step_5 and says_why
    return ok, (f"step 5 does not carry its own precondition (stated={at_step_5} "
                f"reason={says_why}) -- the rule would survive only in the caller")


def c_brief_budget_matches():
    """`/flow:spawn` §3's stated line budget matches the ACTUAL rendered contract block.

    Counted, not asserted as a literal: the two figures were already wrong by ~75% once (the
    fixed part alone exceeded the stated total) and the only durable pin is one that recounts.
    """
    t = SPAWN.read_text(encoding="utf-8")
    m = re.search(r"```markdown\n([\s\S]*?)```", t)
    if not m:
        return False, "the brief template fence could not be found"
    tmpl = m.group(1).rstrip()
    total = len(tmpl.splitlines())
    if "## Contract" not in tmpl:
        return False, "the template has no '## Contract' block to measure"
    contract = len(tmpl[tmpl.index("## Contract"):].rstrip().splitlines())
    stated_total = re.search(r"keep it under ~(\d+) lines", t)
    stated_fixed = re.search(r"contract block below is \*\*~(\d+) lines\*\*", t)
    if not (stated_total and stated_fixed):
        return False, "the stated budget figures could not be parsed from §3"
    st, sf = int(stated_total.group(1)), int(stated_fixed.group(1))
    ok = total <= st and abs(contract - sf) <= 2
    return ok, (f"§3's stated budget does not match the rendered brief: actual total={total} "
                f"(stated cap ~{st}), actual contract block={contract} (stated ~{sf})")


CROSS_SITE = {
    "trigger-surface-stated": c_trigger_surface,
    "step5-precondition-at-step-5": c_step5_precondition,
    "brief-budget-matches-reality": c_brief_budget_matches,
}


def test_cross_site() -> None:
    print("\n6. CROSS-SITE -- whole-file behaviours the \u00a78 section checks cannot reach")
    for name, fn in sorted(CROSS_SITE.items()):
        ok, detail = fn()
        check(f"cross-{name}", ok, detail)


def test_docstring_covers_every_check() -> None:
    """Every predicate this file RUNS must have a row in WHAT IT COVERS.

    The docstring claims, in its own words, that "every row below is labelled with the check id
    it actually PRINTS, so a FAIL line can be grepped straight back to the row that explains
    it." That claim had already gone false once: four ORCH predicates were added and the block
    was not, so a third of the orch ids printed with nothing explaining them -- the FB-0010
    fan-out class inside a single file, in the file whose docstring names that class.

    Asserting it mechanically is the only version of this that stays true, because the
    alternative is remembering. Keyed on the predicate REGISTRIES, so adding a predicate without
    documenting it fails here rather than drifting.
    """
    print("\n5. DOCSTRING -- every check that prints has a row explaining it")
    doc = __doc__ or ""
    for name in sorted(SITE_PREDICATES):
        check(f"documented:{name}", f"  {name}" in doc or f"\n  {name} " in doc,
              f"predicate {name!r} runs but WHAT IT COVERS has no row for it")
    for name in sorted(ORCH_PREDICATES):
        check(f"documented:orch-{name}", f"orch-{name}" in doc,
              f"predicate orch-{name!r} runs but WHAT IT COVERS has no row for it")
    for name in sorted(CROSS_SITE):
        check(f"documented:cross-{name}", f"cross-{name}" in doc,
              f"check cross-{name!r} runs but WHAT IT COVERS has no row for it")
    check("documented:orch-0-section-present", "orch-0-section-present" in doc,
          "the section-present gate prints but is undocumented")


def test_orchestrate() -> None:
    print("\n3. ORCHESTRATE -- the status-only digest path")
    t = ORCH.read_text(encoding="utf-8")
    sec = status_section(t)
    if not check("orch-0-section-present", bool(sec.strip()),
                 "no '## 8. `status`' section found -- every check below is vacuous"):
        return
    for name, pred in ORCH_PREDICATES.items():
        ok, detail = pred(sec)
        check(f"orch-{name}", ok, detail)
    # A worker that died asked for nothing, so only the first message can say so, also when it asks something.
    first = re.search(r"^## 7\. .*?$(.*?)(?=^## )", t, re.M | re.S)
    first = first.group(1) if first else ""
    check("first-message-names-quiet-workers", "**Name every worker that has gone quiet, whatever you're asking.**" in first
          and "`other_threads`" in first and "`notes`" in first, first)
    check("first-message-has-no-lost-reference", "ready line" not in t and "`pattern_source` is in a note" in t, "")


# --------------------------------------------------------------------- SELFTEST
MUTATIONS = {
    # (label, mutate-fn, the predicate keys that MUST reject the mutation)
    "label-template-removed": (lambda t: t.replace(TEMPLATE, "`<worker>/<state>`"),
                               ["template"]),
    # Keyed on `mapping` ALONE now that p_template no longer re-checks the status tokens --
    # the verbatim mapping line is what a renamed status actually breaks.
    "a-status-deleted": (lambda t: t.replace("`FYI`", "`INFO`"), ["mapping"]),
    # BOTH detectors named on purpose: the stray PAIR trips status-set-exact, and the one
    # token the plan considered and rejected trips the word-boundary scan. They are not the
    # same assertion, and a mutation only one of them caught would be a coverage hole.
    "fifth-status-added": (
        lambda t: t.replace(MAPPING, MAPPING + " · stalled → `STALLED`"),
        ["status-set-exact", "no-extra-status"]),
    # The rewording leaves every pair intact, so the IDENTITY check is its only honest
    # detector -- listing status-set-exact/triggers here was the first draft's error and
    # the selftest caught it.
    "mapping-reworded": (
        lambda t: t.replace("(same next action; the body carries the distinction)", "(see above)"),
        ["mapping"]),
    "a-trigger-unmapped": (
        lambda t: t.replace("\u00b7 stall \u2192 `BLOCKED` ", ""),
        ["mapping", "triggers"]),
    "trigger-mapped-twice": (
        lambda t: t.replace("\u00b7 stall \u2192 `BLOCKED` ",
                            "\u00b7 stall \u2192 `BLOCKED` \u00b7 stall \u2192 `GATE` "),
        ["mapping", "triggers"]),
    "uniqueness-dropped": (lambda t: t.replace(UNIQUE, ""), ["unique"]),
    "firewall-dropped": (lambda t: t.replace(FIREWALL, ""), ["firewall"]),
}

ORCH_MUTATIONS = {
    "skip-rationale-dropped": (lambda s: s.replace("Skip steps 5 and 6", "Also run 5 and 6"), ["skips-5-and-6"]),
    "reuse-claim-dropped": (lambda s: s.replace("no second derivation", "a fresh derivation"), ["reuses-0-4"]),
    "store-rule-dropped": (lambda s: s.replace("Keep no table of your own", "Keep a table"), ["stores-no-table"]),
    "writes-a-doc-slot": (lambda s: s + "\npython3 ask.py digest > dev-docs/status.md\n", ["stores-no-table"]),
    "a-state-the-script-refuses": (lambda s: s.replace("| quiet |", "| silent |"), ["states-are-asks-states"]),
    "a-state-dropped": (lambda s: re.sub(r"^\| can't tell \|.*\n", "", s, flags=re.M), ["states-are-asks-states"]),
    "drawn-by-hand": (lambda s: s.replace("Send what it prints as it is", "Write it up as a table"), ["digest-is-rendered"]),
    "gaps-hidden": (lambda s: s.replace("Put what you couldn't read in `gaps`", "Leave out what you couldn't read"),
                    ["digest-is-rendered"]),
    "git-first": (lambda s: s.replace("Read the worker's last message first", "Look at git first"), ["waiting-or-dead"]),
    "limit-kill-dropped": (lambda s: s.replace("regardless of what it pushed", "unless it pushed a plan"), ["waiting-or-dead"]),
    "cannot-read-dropped": (lambda s: s.replace("it's `can't tell`", "it's `running`"), ["waiting-or-dead"]),
    "reassuring-default": (lambda s: s.replace("Never pick the reassuring state by default", "Otherwise assume it's fine"),
                           ["waiting-or-dead"]),
    "dead-example-dropped": (lambda s: s.replace("whose last commit is `plan:` is `quiet`", "is fine"), ["waiting-or-dead"]),
    "parked-example-dropped": (lambda s: s.replace("hands over its plan is `waiting on you`", "is long is fine"), ["waiting-or-dead"]),
    "status-read-from-prose": (lambda s: s.replace("not from its prose", "or from its prose"), ["waiting-or-dead"]),
    "quotes-stripped": (lambda s: s.replace("'<branch>'", "<branch>").replace("'origin/<branch>'", "origin/<branch>")
                        .replace("'<slug>'", "<slug>"), ["sanitizes-repo-derived-refs"]),
    "reduction-instruction-dropped": (lambda s: s.replace("[A-Za-z0-9._/-]", "whatever you like"),
                                      ["sanitizes-repo-derived-refs"]),
}


def test_selftest(sites: list[Path]) -> None:
    print("\n4. SELFTEST -- every predicate must REJECT a mutated copy of the real text")
    # `sites` is PASSED IN, not re-derived: a second call to contract_sites() would be a
    # second independent derivation of the one list this module argues must have a single
    # source, and it re-read every markdown file to produce the same answer.
    if not check("selftest-0-have-a-site", bool(sites), "nothing to mutate"):
        return
    # Mutate the richest site: the one carrying every canonical string.
    base = base_rel = None
    for p in sites:
        t = p.read_text(encoding="utf-8")
        if all(pred(t)[0] for pred in SITE_PREDICATES.values()):
            base, base_rel = t, str(p.relative_to(REPO))
            break
    if not check("selftest-0-clean-baseline", base is not None,
                 "no site currently satisfies every predicate, so a mutation run cannot "
                 "distinguish 'the mutation was caught' from 'it was already failing'"):
        return
    print(f"      baseline: {base_rel}")
    for label, (mutate, must_reject) in sorted(MUTATIONS.items()):
        mutated = mutate(base)
        check(f"selftest-mutation-changed-text:{label}", mutated != base,
              "the mutation was a no-op -- it proves nothing about the predicate")
        for key in must_reject:
            ok, _ = SITE_PREDICATES[key](mutated)
            check(f"selftest:{label}->{key}-rejects", not ok,
                  f"predicate {key!r} ACCEPTED mutation {label!r} -- it cannot fail, so its "
                  "green result above is not evidence")

    sec = status_section(ORCH.read_text(encoding="utf-8"))
    # Same guard the site arm gets above, and for the same reason: with an empty section every
    # ORCH predicate returns False, so every `not ok` rejection below would pass VACUOUSLY --
    # "the mutation was caught" and "there was nothing to mutate" would render identically.
    if not check("selftest-0-orch-baseline", bool(sec.strip()),
                 "no status section to mutate, so the rejections below would prove nothing"):
        return
    for label, (mutate, must_reject) in sorted(ORCH_MUTATIONS.items()):
        mutated = mutate(sec)
        check(f"selftest-mutation-changed-text:{label}", mutated != sec, "no-op mutation")
        for key in must_reject:
            ok, _ = ORCH_PREDICATES[key](mutated)
            check(f"selftest:{label}->{key}-rejects", not ok,
                  f"predicate {key!r} ACCEPTED mutation {label!r}")


def main() -> int:
    sites = test_sites()
    test_per_site(sites)
    test_orchestrate()
    # The selftest runs ALWAYS, never behind a flag. A validation step you have to remember
    # to pass a flag for is a validation step that does not run in CI -- and CI passes no
    # flags. Hence no `--selftest` option: it would have been a flag whose only effect was
    # to say it had no effect.
    test_cross_site()
    test_docstring_covers_every_check()
    test_selftest(sites)
    print(f"\n{'passed' if fails == 0 else 'FAILED'}: {fails} failing check(s)")
    if fails == 0:
        # The docstring's blind-spot list reaches only a reader who opens this file; green
        # reaches everyone, in a CI log. One definition, both readers.
        print("green means: the convention is stated identically at every contract site.")
        for line in DOES_NOT_COVER:
            print(f"  it does NOT mean: {line}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
