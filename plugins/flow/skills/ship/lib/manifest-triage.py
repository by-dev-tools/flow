#!/usr/bin/env python3
"""What stands between a branch and a ready pull request: the open items, and what each asks of the person.

A library. `ship.py` gathers the items (`review.py` lists the ones from the review), and `pr-body.py` renders them. Each kind and
verb comes from a fixed table, never from judgment, so nothing can be talked out of the list. An item is one of two things:

    ask      somebody can settle it now
    blocked  only a person acting outside this session can: replace a leaked key, build on a Mac

What must stay true (evals/run_manifest_triage_evals.py):

  1. Nothing here clears an item. Every command asks each check again, and an item is gone when its check no longer names it.
  2. An item leaves the residual only through a waiver for that exact finding. An edited finding needs a new answer.
  3. A CHECK_ONLY or blocked item is never waived to ready: no yes turns a check nobody saw pass into a pass. A spike never says
     it is ready to merge, so there a person can go on without one, and only a leaked key stays. A dependency nobody vetted goes
     only with the person's own words, which the pull request quotes.

Python 3.7+, stdlib only.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest_contract import MANIFEST_CLOSE, MANIFEST_HEADING, MANIFEST_OPEN  # noqa: E402
import md_safe  # noqa: E402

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
OUT_OF_SESSION_VERBS = ("secret rotation", "dep vetting")

WAIVED_HEADING = "## Waived at ship"

# Only a passing check settles these. Their waiver is kept and never subtracted, and "ship it as it is" is never offered.
CHECK_ONLY = frozenset({"verify-build", "toolchain", "unread", "ci-failing", "ci-pending", "ci-unknown"})

# Everything about a kind, in one place:
#   means, needs_you, why   what went wrong, the one decision, and why it isn't flow's. `blocked_*` when only an action outside
#                           this session helps
#   then                    what happens with the answer, when it isn't DEFAULT_THEN
#   waive_cost              what shipping it as it is costs
#   check_only_option       the same for a CHECK_ONLY kind, which has no waiver to offer
KIND_COPY: dict[str, dict[str, str]] = {
    "record": {
        "means": "The feature's own record says a step is missing, failing or older than the code.",
        "needs_you": "Name anything on that list you can settle, or tell me to ship with it as it is.",
        "waive_cost": "this merges with that list still open",
        "why": "I ran what I could, and what is left needs you or another reader",
    },
    "security": {
        "means": "The security review found something it will not fix on its own because more than one fix is defensible.",
        "blocked_means": "The security review found something only you can act on outside this session.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "blocked_needs_you": "Rotate the affected secret (or replace the dependency), then tell me and I re-check.",
        "why": "more than one fix is defensible, so it is a judgement call",
    },
    "a11y": {
        "means": "The accessibility review found something it will not fix on its own because more than one fix is defensible.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "waive_cost": "the accessibility problem ships as-is",
        "why": "more than one fix is defensible, so it is a judgement call",
    },
    "verify-build": {
        "means": "The app was built and exercised, and it did not demonstrably do what the plan said it would.",
        "needs_you": "Tell me how to get a passing build, or that you accept it failing — I won't call a failing build shippable.",
        "why": "my own fix did not hold, so the next one needs a different angle",
        "then": ("I apply your answer and re-run the build check. A failing build never becomes a "
                 "ready PR automatically — if you accept the risk, you mark it ready yourself."),
        "check_only_option": ("leave it — I won't mark a failing build ready; you can do that "
                             "yourself on GitHub if you accept the risk"),
    },
    "coverage": {
        "means": "This change alters behavior that no declared test criterion covers, so nothing verified it.",
        "needs_you": "Approve the criterion I drafted, or tell me to ship without covering it.",
        "waive_cost": "this behavior ships with nothing verifying it",
        "why": "calling my own work covered would be grading my own homework",
    },
    "vacuous-criterion": {
        "means": "This test criterion doesn't name anything an observer could check — it just claims the behavior 'works' or is 'correct'.",
        "needs_you": "Approve the more specific criterion I drafted, or tell me to ship with it as-is.",
        "waive_cost": "this behavior ships verified against a test that can't actually fail",
        "why": "a test I wrote and then called good enough proves nothing",
    },
    "review": {
        "means": "The code review found this, and it is still open.",
        "needs_you": "Tell me how to settle it, or tell me to ship without it.",
        "waive_cost": "this merges with that review item still open",
        "why": "I fixed what had one clear answer, and this did not",
    },
    "unread": {
        "means": "Nobody has run this check on the code as it is now, so whatever it looks for could be in there.",
        "needs_you": "Open a new agent session on this branch to run it, or merge without it yourself.",
        "why": "nobody has checked this code for it",
        "then": "Once the check has a result I file what it found, and the PR becomes ready when nothing is open.",
        "check_only_option": ("say \"merge anyway\". I quote you in the feature record, the PR stays a draft that says what is "
                             "unread, and you mark it ready and merge it yourself"),
    },
    "design": {
        "means": "People will see something here that nobody approved, or that doesn't match what was approved.",
        "needs_you": "Say yes to what the picture shows, or tell me what it should be.",
        "waive_cost": "this look ships without your approval",
        "why": "what people see is yours to decide",
    },
    "visual-deliverable": {
        "means": "This change is visual, but the walkthrough or the picture you would decide on is missing.",
        "needs_you": "Approve taking the picture, or tell me to ship without it.",
        "waive_cost": "you decide without seeing it, and the next visual change has nothing to compare against",
        "why": "without it nobody can see the change before merging",
    },
    "toolchain": {
        "means": ("Nothing on this machine can build this project, so no check ever ran against "
                  "your change. This is about the machine, not about the code."),
        "needs_you": ("Nothing I can do from this machine. Either re-run the check on a machine "
                      "that has the toolchain and tell me, or — if you accept the change "
                      "un-verified — mark the PR ready and merge it yourself. The block stays in "
                      "the body either way, so flow will ask you once more to confirm that the "
                      "merge was deliberate."),
        "why": "this machine can't build the project, so trying again here can't work",
        "check_only_option": ("leave it — nothing here built your code, so I won't report it as "
                             "verified; merge it yourself if you accept it un-verified"),
    },
    "ci-failing": {
        "means": "GitHub is reporting a failing check on this PR, so GitHub itself would block the merge.",
        "needs_you": ("Approve the fix I drafted and I will apply it. Or mark the PR ready "
                      "yourself; I will not call a PR with a red check shippable."),
        "check_only_option": ("leave it — a red check will never become a ready PR from me; mark it "
                             "ready on GitHub yourself if you accept the risk"),
        "why": "GitHub blocks a merge over a failing check",
        "then": ("I apply the fix you approved, push, and re-read the checks. I never push a fix "
                 "to a red check without your approval — proposing is mine, applying is yours to "
                 "authorise. A failing check never becomes a ready PR automatically; if you accept "
                 "the risk, you mark it ready yourself."),
    },
    "ci-pending": {
        "means": ("GitHub's checks had not finished when I stopped waiting. Nothing has failed — but "
                  "nothing has passed either."),
        "needs_you": ("One word — \"look again\" and I will re-read them. Or mark the PR ready "
                      "yourself once you have seen the checks go green."),
        "check_only_option": ("leave it — I won't call unfinished checks a pass; mark it ready "
                             "yourself once you've seen them go green"),
        "why": "nothing has failed, but nothing has passed yet either",
        "then": ("I re-read the checks. If they have all finished and passed, the PR becomes ready. "
                 "If your checks routinely take longer than this, raise `ciWaitSeconds` in "
                 "flow.config.json and I will wait that long next time."),
    },
    "ci-unknown": {
        "means": ("I could not confirm this PR's checks are green — the line above says why. This is "
                  "a blind spot, not a clean bill of health."),
        "needs_you": ("Check the PR's status yourself. If this project has no CI, that is fine — say "
                      "so and mark the PR ready."),
        "check_only_option": ("leave it — I won't report a check I couldn't see as green; mark it "
                             "ready yourself if you know the project has no CI"),
        "why": "I could not look, and that is not the same as green",
        "then": "I look again. If every check reports and passes, the PR becomes ready.",
    },
}

KINDS = tuple(KIND_COPY)

DEFAULT_THEN = "I apply it, re-run the check that raised this, and mark the PR ready once it passes."
BLOCKED_THEN = "Once you have done it outside this session, tell me and I re-check."


def _copy(kind: str, field: str, cls: str = "ask") -> str:
    told = KIND_COPY[kind]
    return cls == "blocked" and told.get(f"blocked_{field}") or told.get(field, "")


def _fingerprint(kind: str, finding: str) -> str:
    """The same for a rewrapped line and different for an edited one. The PR body writes `<` as `&lt;`, and that is no edit."""
    norm = re.sub(r"\s+", " ", (finding or "").strip()).lower().replace("&lt;", "<").replace("\\<", "<")
    return hashlib.sha256(f"{kind}\x00{norm}".encode("utf-8")).hexdigest()[:16]


def entry(kind: str, needs: str, finding: str, fix: str = "") -> dict[str, str]:
    """One open item. Its text can quote anything, so it is kept as fields and never read back out of a line of text."""
    if kind not in KINDS or needs not in VERBS:
        raise ValueError(f"not an open item: kind {kind!r}, needs {needs!r}")
    # The heading marks a body as not ready (pr-coherence.py), so a finding that quotes it loses the sign in front.
    finding, fix = (" ".join(t.replace(MANIFEST_HEADING, MANIFEST_HEADING[2:]).split()) for t in (finding, fix))
    return {"kind": kind, "needs": needs, "finding": finding, "fix": fix, "fingerprint": _fingerprint(kind, finding)}


def waivers_in(body: str) -> list[dict[str, str]]:
    """What `## Waived at ship` in a pull request says. A line that matches no open item takes nothing off the list."""
    section = re.search(rf"^{WAIVED_HEADING}[ \t\r]*$(.*?)(?=^##\s|\Z)", body, re.M | re.S)      # a finding can quote the heading mid-line
    out = []
    for m in filter(None, (re.match(r"\s*-\s*\[([a-z0-9-]+)\]\s*(.+?)(?:\s+—\s*waived by [^:]*(?::\s*\"(.*)\")?.*)?\s*$", raw)
                           for raw in (section[1] if section else "").splitlines())):
        kind, finding, said = m.groups()
        out.append({"fingerprint": _fingerprint(kind, finding), "kind": kind, "finding": finding, **({"said": said} if said else {})})
    return out


def classify(entries: list[dict[str, str]], waivers: list[dict[str, str]], spike: bool = False) -> dict[str, Any]:
    """{residual: still open, waived: what the person took as it is}"""
    said = {w.get("fingerprint"): w.get("said") for w in waivers}
    out: dict[str, Any] = {"residual": [], "waived": []}
    for e in entries:
        outside = e["needs"] in OUT_OF_SESSION_VERBS
        blocked = outside or e["kind"] == "toolchain"
        waivable = e["needs"] != "secret rotation" if spike else not blocked and e["kind"] not in CHECK_ONLY
        words = said.get(e["fingerprint"])
        gone = waivable and e["fingerprint"] in said and (words or e["needs"] != "dep vetting")
        out["waived" if gone else "residual"].append(
            {**e, "class": "blocked" if blocked else "ask", "waivable": waivable, **({"said": words} if gone and words else {})})
    return out


# ------------------------------------------------------------------------------------------------ render

def render_manifest(result: dict[str, Any]) -> str:
    """The not-ready block of a pull request body. pr-coherence.py looks for its heading and its two fences."""
    residual = result["residual"]
    if not residual:
        return ""
    lines = [f"## {MANIFEST_HEADING} — unresolved blockers", MANIFEST_OPEN]
    for e in residual:
        kind, cls = e["kind"], e["class"]
        lines.append(f"- [{kind}] {e['finding']} — needs: {e['needs']} — candidate resolutions: {e['fix'] or '(none drafted)'}")
        lines.append(f"  - **What this means:** {_copy(kind, 'means', cls)}")
        lines.append(f"  - **What I need from you:** {_copy(kind, 'needs_you', cls)}")
        then = BLOCKED_THEN if cls == "blocked" else _copy(kind, "then")
        if then:
            lines.append(f"  - **What happens then:** {then}")
        if e["waivable"] and _copy(kind, "waive_cost"):
            lines.append(f"  - **If you ship it as it is:** {_copy(kind, 'waive_cost')}")
        elif kind in CHECK_ONLY:
            lines.append(f"  - **If you would rather not:** {_copy(kind, 'check_only_option')}")
    lines.append(
        "> **What happens when you answer:** " + DEFAULT_THEN + " Items that say otherwise "
        "above are the exceptions. You do not have to edit anything here — just tell me. "
        "Do not merge while this block is present."
    )
    lines.append(MANIFEST_CLOSE)
    return "\n".join(lines)


# What to recommend when nobody drafted a fix, whose the decision is, and what only they can supply. Holding the merge needs nobody's yes;
# merging over an open item is the risk that is theirs to take.
NEXT_MOVE = {
    "ci-failing": ("holding the merge while I read the log and draft a fix", "risk", "can approve a fix to a failing check"),
    "ci-pending": ("holding the merge until they finish", "risk", "can choose not to wait"),
    "ci-unknown": ("holding the merge while I look again", "risk", "can say whether this project has checks"),
    "toolchain": ("running the check on a machine that can build this", "account", "have such a machine"),
    "visual-deliverable": ("holding the merge while I take the picture", "risk", "can decide without seeing it"),
    "verify-build": ("holding the merge while I try a different fix", "risk", "can accept it as it is"),
    "record": ("holding the merge while I finish that list", "risk", "can accept what is left"),
    "security": ("holding the merge while I draft the safest fix", "risk", "can accept this risk"),
    "a11y": ("holding the merge until it works by keyboard and screen reader", "risk", "can say this can wait"),
    "coverage": ("holding the merge while I draft the missing line", "approval", "can say it should do this"),
    "vacuous-criterion": ("holding the merge while I draft a line somebody can check", "approval", "can say what done means"),
    "unread": ("running it first", "risk", "can go on without it"),
    "review": ("holding the merge while I draft a fix", "risk", "can say which way this goes"),
    "design": ("holding the merge while I follow the project's design rules", "taste", "can say it looks right"),
    "secret rotation": ("replacing it at the service it belongs to, now", "account", "can replace it there"),
    "dep vetting": ("swapping that dependency for one you trust", "risk", "can vouch for it"),
}


def as_ask(e: dict[str, Any]) -> dict[str, str]:
    """One open item as an ask, in the fields `ask.py` renders. The full text stays in the manifest."""
    kind = e["kind"]
    fix = e.get("fix")
    answer = 'Reply "yes" to accept.'
    if e["class"] == "blocked":
        answer = 'Reply "done" once you have, and I check again.'
    elif e.get("waivable"):
        answer = 'Reply "yes" to accept, or "ship" to merge it as it is.'
    because = _copy(kind, "why")
    # An ask has to fit above a picture on a phone (ask.py's ASK_MAX), so the finding and the fix share what is left.
    # A cut loses only words the manifest still has. `*` would close the bold early.
    move, yours, only = NEXT_MOVE[e["needs"] if e["class"] == "blocked" and kind != "toolchain" else kind]
    room = (270 - len(because) - len(answer) - (len(only) + 11 if fix else 0)) // 2
    plain = lambda t: md_safe.inline(str(t).replace("*", ""), room)  # noqa: E731
    asked = _copy(kind, "means") if kind == "record" else e["finding"]      # that one is a checklist, and the manifest shows it
    return {"ask": plain(asked).rstrip(".") + ".", "recommend": "this: " + plain(fix) if fix else move, "yours": yours,
            **({"confidence": "medium", "only_you": only} if fix else {"confidence": "high"}), "because": because, "answer": answer}


def unread_ask(unread: list[dict[str, Any]]) -> dict[str, str]:
    """One ask for every check with no result. "ship" isn't an answer to it: that settles a finding, and there is none."""
    names = [(re.match(r"The (.+?) check has", e["finding"]) or [None, "one check"])[1] for e in unread]
    listed = ", ".join(names)
    if len(listed) > 84:        # what is left on a phone. The default passes a reader does fit; a profile can add any number
        some = [md_safe.one_line(names[0], 60)]
        for name in names[1:]:
            if len(", ".join(some + [name])) > 70:
                break
            some.append(name)
        listed = ", ".join(some + ([f"{len(names) - len(some)} more"] if len(some) < len(names) else []))
    if set(names) <= {"tests", "behavior", "profile"}:      # nothing a second reader would do
        return {"ask": "Merge this before its checks have run?", "recommend": "running them first", "confidence": "high", "yours": "risk",
                "because": f"there is no result for this code yet from: {listed}",
                "answer": 'Reply "yes" and I try them again, or "merge anyway" to skip that.'}
    return {"ask": "Merge this without a second reader?", "recommend": "getting one first", "confidence": "high", "yours": "risk",
            "because": f"nobody has checked this code fresh for: {listed}",
            "answer": 'Reply "merge anyway" to skip that, or open a new agent session on this branch and say "Continue this feature".'}


def open_asks(result: dict[str, Any]) -> list[dict[str, str]]:
    """Every open item as an ask: whether to go on unread, then what can be answered now, then what needs the person elsewhere."""
    unread = [e for e in result["residual"] if e["kind"] == "unread"]
    rest = [e for e in result["residual"] if e["kind"] != "unread"]
    return ([unread_ask(unread)] if unread else []) + [as_ask(e) for e in rest if e["class"] != "blocked"] + \
        [as_ask(e) for e in rest if e["class"] == "blocked"]
