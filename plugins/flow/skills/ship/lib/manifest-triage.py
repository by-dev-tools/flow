#!/usr/bin/env python3
"""What stands between a branch and a ready pull request: one line per open item, and what each asks of the person.

A library. `ship.py` files the items, `review.py` files the ones from the review, and `pr-body.py` renders them. The class
comes from a fixed table, never from judgment, so nothing can be talked out of the list:

    ask      somebody can settle it now
    auto     flow has a prescribed fix it hasn't tried yet. Only a missing picture is one
    blocked  only a person acting outside this session can: replace a leaked key, build on a Mac

What must stay true (evals/run_manifest_triage_evals.py):

  1. Nothing here clears an item. It leaves the list when the check that filed it runs again clean.
  2. An item leaves the residual only through a waiver for that exact finding. An edited finding needs a new answer.
  3. A CHECK_ONLY or blocked item is never waived to ready: no yes turns a check nobody saw pass into a pass.
  4. When in doubt it asks. An unknown verb is never `auto`, and on a security or accessibility item it is `blocked`.
  5. `auto` needs a record that shows the fix wasn't tried. Lost state, or state rebuilt from a pull request, asks instead.

Python 3.7+, stdlib only.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest_contract import (  # noqa: E402
    MANIFEST_CLOSE,
    MANIFEST_HEADING,
    MANIFEST_OPEN,
    extract_manifest_region,
    slug as _slug,
)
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
ATTEMPTED_MARKER = "already-attempted"

# Only a passing check settles these. Their waiver is kept and never subtracted, and "ship it as it is" is never offered.
CHECK_ONLY = frozenset({"verify-build", "toolchain", "unread", "ci-failing", "ci-pending", "ci-unknown"})

# Everything about a kind, in one place:
#   clears_when                what has to pass before the item goes
#   means, needs_you, why      what went wrong, the one decision, and why it isn't flow's. `blocked_*` when only an action
#                              outside this session helps
#   then                       what happens with the answer, when it isn't DEFAULT_THEN
#   waive_cost                 what shipping it as it is costs
#   check_only_option          the same for a CHECK_ONLY kind, which has no waiver to offer
KIND_COPY: dict[str, dict[str, str]] = {
    "record": {
        "clears_when": "run `record.py check --for merge` again and see it pass",
        "means": "The feature's own record says a step is missing, failing or older than the code.",
        "needs_you": "Name anything on that list you can settle, or tell me to ship with it as it is.",
        "waive_cost": "this merges with that list still open",
        "why": "I ran what I could, and what is left needs you or another reader",
    },
    "security": {
        "clears_when": "run /flow:review security again and confirm this item is gone",
        "means": "The security review found something it will not fix on its own because more than one fix is defensible.",
        "blocked_means": "The security review found something only you can act on outside this session.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "blocked_needs_you": "Rotate the affected secret (or replace the dependency), then tell me and I re-check.",
        "why": "more than one fix is defensible, so it is a judgement call",
    },
    "a11y": {
        "clears_when": "run /flow:review accessibility again and confirm this item is gone",
        "means": "The accessibility review found something it will not fix on its own because more than one fix is defensible.",
        "blocked_means": "The accessibility review found something only you can act on outside this session.",
        "needs_you": "Pick a fix, or tell me to ship as-is and accept it.",
        "blocked_needs_you": "Do the change on your side, then tell me and I re-check.",
        "waive_cost": "the accessibility problem ships as-is",
        "why": "more than one fix is defensible, so it is a judgement call",
    },
    "verify-build": {
        "clears_when": "re-run /flow:verify-build and confirm overall_verdict is PASS",
        "means": "The app was built and exercised, and it did not demonstrably do what the plan said it would.",
        "needs_you": "Tell me how to get a passing build, or that you accept it failing — I won't call a failing build shippable.",
        "why": "my own fix did not hold, so the next one needs a different angle",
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
        "why": "calling my own work covered would be grading my own homework",
    },
    "vacuous-criterion": {
        "clears_when": "rewrite the criterion in the plan's Spec-walk block to name an observable output/state/error path, then re-run /flow:verify-build and confirm the flag is gone",
        "means": "This test criterion doesn't name anything an observer could check — it just claims the behavior 'works' or is 'correct'.",
        "needs_you": "Approve the more specific criterion I drafted, or tell me to ship with it as-is.",
        "waive_cost": "this behavior ships verified against a test that can't actually fail",
        "why": "a test I wrote and then called good enough proves nothing",
    },
    "review": {
        "clears_when": "run /flow:review again and see this item gone",
        "means": "The code review found this, and it is still open.",
        "needs_you": "Tell me how to settle it, or tell me to ship without it.",
        "waive_cost": "this merges with that review item still open",
        "why": "I fixed what had one clear answer, and this did not",
    },
    "unread": {
        "clears_when": "run /flow:review where a fresh reader can start, and see this check get a result",
        "means": "Nobody has run this check on the code as it is now, so whatever it looks for could be in there.",
        "needs_you": "Open a new agent session on this branch to run it, or merge without it yourself.",
        "why": "nobody has checked this code for it",
        "then": "Once the check has a result I file what it found, and the PR becomes ready when nothing is open.",
        "check_only_option": ("say \"merge anyway\". I quote you in the feature record, the PR stays a draft that says what is "
                             "unread, and you mark it ready and merge it yourself"),
    },
    "design": {
        "clears_when": "record the answer, run the design lens again and see this item gone",
        "means": "People will see something here that nobody approved, or that doesn't match what was approved.",
        "needs_you": "Say yes to what the picture shows, or tell me what it should be.",
        "waive_cost": "this look ships without your approval",
        "why": "what people see is yours to decide",
    },
    "visual-deliverable": {
        "clears_when": ("a fresh verify-build buffer for this HEAD with >=1 frame, "
                        "plus a decision picture beside the record"),
        "means": "This change is visual, but the walkthrough or the picture you would decide on is missing.",
        "needs_you": "Approve taking the picture, or tell me to ship without it.",
        "waive_cost": "you decide without seeing it, and the next visual change has nothing to compare against",
        "why": "without it nobody can see the change before merging",
    },
    "toolchain": {
        "clears_when": "re-run /flow:verify-build on a machine that has the toolchain and confirm overall_verdict is PASS",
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
        "clears_when": "push a fix, then re-read `gh pr checks` for the current head and confirm every check passes",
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
        "clears_when": "re-read `gh pr checks` for the current head and confirm every check has finished and passed",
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
        "clears_when": "re-read `gh pr checks` for the current head and confirm every check passes",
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


# A line whose tag flow doesn't know can be quoted text a widened region swept in, so its copy claims no gate ran.
_UNKNOWN_COPY = {
    "means": ("I don't recognize the [tag] on this line, so I can't tell you which gate it "
              "came from. It may be quoted text rather than a real blocker."),
    "needs_you": ("A look at the line itself: confirm whether it is a real blocker or prose "
                  "that was swept in, then tell me which."),
    "clears_when": ("you tell me whether it is a real blocker — no check produced it, so "
                    "there is nothing for me to re-run"),
    "why": "I can't tell which check it came from, so it may be quoted text",
    "waive_cost": ("costs you nothing if it is quoted prose, and drops a real blocker if it is "
                   "not — which is exactly what I can't tell you"),
    "then": ("If you tell me it is prose, I drop the line. There is no check here for me to "
             "re-run."),
}


def _copy(kind: str, field: str, fallback: str = "") -> str:
    return KIND_COPY.get(kind, _UNKNOWN_COPY).get(field, fallback)


def _needs_you(kind: str, cls: str) -> str:
    return cls == "blocked" and _copy(kind, "blocked_needs_you") or _copy(kind, "needs_you", "A decision on how to proceed.")


def _means(kind: str, cls: str) -> str:
    return cls == "blocked" and _copy(kind, "blocked_means") or _copy(kind, "means", "A ship gate did not pass.")


def _fingerprint(kind: str, finding: str) -> str:
    """The same for a rewrapped line and different for an edited one. The PR body writes `<` as `&lt;`, and that is no edit."""
    norm = re.sub(r"\s+", " ", (finding or "").strip()).lower().replace("&lt;", "<").replace("\\<", "<")
    return hashlib.sha256(f"{kind}\x00{norm}".encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ files

def _refuse(path: Path) -> None:
    """A cloned branch can plant a link, and following it would write outside the repository (CWE-59)."""
    if path.is_symlink():
        print(f"BLOCKER: {path} is a symlink -- refusing to use it (CWE-59). Delete the link. Nothing was recorded.", file=sys.stderr)
        raise SystemExit(2)


def _repo_scratch(name: str) -> str:
    """A file in this worktree's `.flow/`. Shared /tmp once let another project's entry draft an unrelated pull request."""
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        root = out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        root = ""
    d = Path(root) / ".flow" if root else Path(tempfile.gettempdir()) / "flow-detached"
    _refuse(d)
    d.mkdir(parents=True, exist_ok=True)
    ign = d / ".gitignore"
    if ign.is_symlink():
        ign.unlink()
    if not ign.exists():
        ign.write_text("# Created by flow. Ephemeral scratch; never committed.\n*\n", encoding="utf-8")
    return str(d / name)


def _own_file(name: str) -> str:
    path = _repo_scratch(name)
    _refuse(Path(path))
    return path


def _default_state_path(branch: str) -> str:
    return _own_file(f"ship-state-{_slug(branch)}.json")


def _default_manifest_path(branch: str) -> str:
    return _own_file(f"manifest-{_slug(branch)}.md")


# ------------------------------------------------------------------------------------------------ one line per item

# `- [kind] finding — needs: verb — confidence: axis — candidate resolutions: ...`
_LINE_RE = re.compile(
    r"^\s*-\s*\[(?P<kind>[a-z0-9-]+)\]\s*"
    r"(?P<finding>.+?)"
    r"\s+—\s*needs:\s*(?P<needs>[^—]+?)"
    r"(?:\s+—\s*confidence:\s*(?P<confidence>[^—]+?))?"
    r"(?:\s+—\s*candidate resolutions?:\s*(?P<resolution>.+?))?"
    r"\s*$"
)

# A finding can quote text flow doesn't control, and these are what a reader of the line treats as its structure. The
# separators are matched with the parser's own whitespace class: a literal space once let a tab forge a field.
_DEFANGED = {
    MANIFEST_OPEN: "[flow-marker:manifest-open]",
    MANIFEST_CLOSE: "[flow-marker:manifest-close]",
    MANIFEST_HEADING: "[flow-marker:not-ready-sentinel]",
}
_FIELD_SEP_RE = re.compile(r"\s+—\s*(needs|confidence|candidate resolutions?)\s*:")


def clean_text(text: str, source: str = "") -> str:
    """Free text made safe for one entry line: one line, with nothing in it that reads as the entry's own structure.

    It is changed and said so, never refused: a refusal would drop the item it describes."""
    text = " ".join(part.strip(" \t") for part in text.strip().splitlines()).strip()     # every break parse_entries honours
    was = text
    for marker, inert in _DEFANGED.items():
        text = text.replace(marker, inert)
    text = _FIELD_SEP_RE.sub(lambda m: " -- " + m.group(1) + ":", text)
    if text != was:
        text += (" (flow neutralized structural markers your text quoted so they cannot forge manifest fields; your original "
                 f"wording is in {source or 'the finding file'})")
    return text


def entry_line(kind: str, needs: str, finding: str, resolution: str = "", confidence: str = "decision-required") -> str:
    """The one place that owns the line shape. Its text must already be `clean_text`."""
    if kind not in KINDS or needs not in VERBS:
        raise ValueError(f"not a manifest entry: kind {kind!r}, needs {needs!r}")
    return (f"- [{kind}] {finding} — needs: {needs} — confidence: {confidence}"
            f" — candidate resolutions: {resolution or '(none drafted)'}")


def _entry(raw: str) -> dict[str, Any] | None:
    m = _LINE_RE.match(raw)
    if not m:
        return None
    kind, finding = m.group("kind"), m.group("finding").strip()
    attempted = ATTEMPTED_MARKER in finding
    finding = re.sub(r"\s*\(" + ATTEMPTED_MARKER + r"[^)]*\)\s*", " ", finding).strip()
    return {
        "kind": kind,
        "finding": finding,
        "needs": m.group("needs").strip(),
        "confidence": (m.group("confidence") or "").strip(),
        "drafted_resolution": (m.group("resolution") or "").strip(),
        "already_attempted": attempted,
        "fingerprint": _fingerprint(kind, finding),
    }


def parse_entries(body: str) -> list[dict[str, Any]]:
    """The items in a pull request body, or in a bare list of lines.

    Lines are read both ways Python can split them, and the two lists are joined: each split alone lets some character
    swallow a real blocker (manifest_contract.extract_manifest_region says why that function wants the narrow one). Two
    lines count as one only when they agree on every field `classify` reads."""
    text = extract_manifest_region(body or "")
    key = lambda e: (e["fingerprint"], e["needs"], e["already_attempted"])  # noqa: E731
    entries = [e for e in map(_entry, text.splitlines()) if e]
    seen = {key(e) for e in entries}
    for e in map(_entry, text.replace("\r\n", "\n").split("\n")):
        if e and key(e) not in seen:
            seen.add(key(e))
            entries.append(e)
    return entries


def _load_entries(path: str) -> list[dict[str, Any]]:
    """No file means nothing was filed."""
    p = Path(path)
    return parse_entries(p.read_text(encoding="utf-8")) if p.exists() else []


# ------------------------------------------------------------------------------------------------ answers and tries

def _empty_state(branch: str, status: str) -> dict[str, Any]:
    return {"branch": branch, "status": status, "waivers": [], "attempts": []}


def load_state(branch: str, path: str | None, body: str | None) -> dict[str, Any]:
    """`present`: this machine's own record. `reconstructed`: rebuilt from the pull request, so its waivers count and `auto`
    doesn't. `unavailable`: neither."""
    try:
        data = json.loads(Path(path or _default_state_path(branch)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    if isinstance(data, dict):
        return {"waivers": [], "attempts": [], **data, "status": "reconstructed" if data.get("recovered") else "present"}
    if not body:
        return _empty_state(branch, "unavailable")
    tried = [{k: e[k] for k in ("fingerprint", "kind", "finding")} for e in parse_entries(body) if e["already_attempted"]]
    return {**_empty_state(branch, "reconstructed"), "waivers": _waivers_from_body(body), "attempts": tried}


def _waivers_from_body(body: str) -> list[dict[str, Any]]:
    """What `## Waived at ship` says. A line that matches no open item takes nothing off the list."""
    section = re.split(r"\n##\s", body.partition(WAIVED_HEADING)[2], maxsplit=1)[0]
    out = []
    for m in filter(None, (re.match(r"\s*-\s*\[([a-z0-9-]+)\]\s*(.+?)\s*$", raw) for raw in section.splitlines())):
        kind, finding = m[1], re.sub(r"\s+—\s*waived by .*$", "", m[2]).strip()
        out.append({"fingerprint": _fingerprint(kind, finding), "kind": kind, "finding": finding})
    return out


def _write_state(branch: str, path: str | None, mutate) -> str:
    p = Path(path or _default_state_path(branch))
    data = None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print(f"⚠️ [manifest-triage] state file {p} unreadable ({exc}); starting it again. Answers already on the pull "
              "request are read back from there.", file=sys.stderr)
    data = {**_empty_state(branch, ""), **(data if isinstance(data, dict) else {}), "branch": branch}
    data.pop("status")
    mutate(data)
    p.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    return str(p)


# ------------------------------------------------------------------------------------------------ classify

def _class_for(kind: str, needs: str, attempted: bool, auto_allowed: bool) -> str:
    verb = (needs or "").strip().lower()
    if kind in ("security", "a11y"):
        return "blocked" if verb in OUT_OF_SESSION_VERBS or verb not in VERBS else "ask"
    if kind == "toolchain":
        return "blocked"
    if kind == "visual-deliverable" and verb in ("re-run", "hand-author") and auto_allowed and not attempted:
        return "auto"
    return "ask"


def classify(entries: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any]:
    tried = {a.get("fingerprint") for a in state.get("attempts", [])}
    waivers = {w.get("fingerprint") for w in state.get("waivers", [])}
    out = []
    for e in entries:
        kind, attempted = e["kind"], bool(e.get("already_attempted")) or e["fingerprint"] in tried
        cls = _class_for(kind, e.get("needs", ""), attempted, state.get("status") == "present")
        waived = e["fingerprint"] in waivers
        out.append({
            **e,
            "class": cls,
            "clears_when": _copy(kind, "clears_when", "re-run the check that produced this entry"),
            "already_attempted": attempted,
            "waived": waived,
            "waivable": cls == "ask" and kind not in CHECK_ONLY,
            "in_residual": not (waived and kind not in CHECK_ONLY and cls != "blocked"),
        })
    residual = [e for e in out if e["in_residual"]]
    return {
        "verdict": "READY" if not residual else "BLOCKED" if any(e["class"] == "blocked" for e in residual) else "DECIDE",
        "state_status": state.get("status", "unavailable"),
        "entries": out,
        "residual": residual,
        "waived": [e for e in out if not e["in_residual"]],
    }


# ------------------------------------------------------------------------------------------------ render

def render_manifest(result: dict[str, Any]) -> str:
    """The not-ready block of a pull request body. pr-coherence.py looks for its heading and its two fences."""
    residual = result.get("residual", [])
    if not residual:
        return ""
    lines = [f"## {MANIFEST_HEADING} — unresolved blockers", MANIFEST_OPEN]
    for e in residual:
        kind = e["kind"]
        attempted = f" ({ATTEMPTED_MARKER})" if e.get("already_attempted") else ""
        lines.append(f"- [{kind}] {e['finding']}{attempted} — needs: {e.get('needs', '')}"
                     f" — candidate resolutions: {e.get('drafted_resolution') or '(none drafted)'}")
        lines.append(f"  - **What this means:** {_means(kind, e['class'])}")
        lines.append(f"  - **What I need from you:** {_needs_you(kind, e['class'])}")
        if _then(e) != DEFAULT_THEN:
            lines.append(f"  - **What happens then:** {_then(e)}")
        if e.get("waivable") and _copy(kind, "waive_cost"):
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


def _then(entry: dict[str, Any]) -> str:
    return BLOCKED_THEN if entry["class"] == "blocked" else _copy(entry["kind"], "then", DEFAULT_THEN)


# What to recommend when nobody drafted a fix, and how sure flow is: (recommendation, confidence).
NEXT_MOVE = {
    "ci-failing": ("letting me read the log and propose a fix", "high"),
    "ci-pending": ("letting me read them again", "high"),
    "ci-unknown": ("letting me look once more", "medium"),
    "toolchain": ("running the check on a machine that can build this", "high"),
    "visual-deliverable": ("letting me take the picture", "high"),
    "verify-build": ("letting me try a different fix", "low"),
    "record": ("letting me work through that list once more, then ask about each thing left", "medium"),
    "security": ("letting me draft the safest fix for you to approve", "medium"),
    "a11y": ("letting me draft a fix that works by keyboard and screen reader", "medium"),
    "coverage": ("letting me draft the missing line for you to approve", "medium"),
    "vacuous-criterion": ("letting me draft a line somebody can check", "medium"),
    "unread": ("running it first", "high"),
    "review": ("letting me draft a fix for you to approve", "medium"),
    "design": ("following the project's design rules here", "medium"),
    "secret rotation": ("replacing it at the service it belongs to, now", "high"),
    "dep vetting": ("swapping that dependency for one you trust", "medium"),
}


def as_ask(e: dict[str, Any]) -> dict[str, str]:
    """One open item as an ask, in the fields `ask.py` renders. The full text stays in the manifest."""
    kind = e["kind"]
    fix = (e.get("drafted_resolution") or "").replace("(none drafted)", "").strip()
    answer = 'Reply "yes" to accept.'
    if e["class"] == "blocked":
        answer = 'Reply "done" once you have, and I check again.'
    elif e.get("waivable"):
        answer = 'Reply "yes" to accept, or "ship" to merge it as it is.'
    because = ("my one try did not clear it, and " if e.get("already_attempted") else "") + _copy(kind, "why")
    # An ask has to fit above a picture on a phone (ask.py's ASK_MAX), so the finding and the fix share what is left.
    # A cut loses only words the manifest still has. `*` would close the bold early.
    room = (270 - len(because) - len(answer)) // 2
    plain = lambda t: md_safe.inline(str(t).replace("*", ""), room)  # noqa: E731
    if kind not in KIND_COPY:
        # Text flow didn't write and can't vouch for, so it is never what flow recommends.
        recommend, confidence = "leaving this PR a draft until you have read that line", "low"
    elif fix:
        recommend, confidence = "this: " + plain(fix), "medium"
    else:
        recommend, confidence = NEXT_MOVE.get(e.get("needs") if e["class"] == "blocked" and kind != "toolchain" else kind, ("keeping this PR a draft until it is settled", "medium"))
    return {"ask": plain(e["finding"]).rstrip(".") + ".", "recommend": recommend, "confidence": confidence,
            "because": because, "answer": answer}


def unread_ask(unread: list[dict[str, Any]]) -> dict[str, str]:
    """One ask for every check with no result. "ship" isn't an answer to it: that settles a finding, and there is none."""
    names = [(re.match(r"The (.+?) check has", e["finding"]) or [None, "one check"])[1] for e in unread]
    some = [md_safe.one_line(names[0], 60)]     # a profile can add any number, and the ask has to fit a phone
    for name in names[1:]:
        if len(", ".join(some + [name])) > 70:
            some.append(f"{len(names) - len(some)} more")
            break
        some.append(name)
    listed = ", ".join(some)
    if set(names) <= {"tests", "behavior", "profile"}:      # nothing a second reader would do
        return {"ask": "Merge this before its checks have run?", "recommend": "running them first", "confidence": "high",
                "because": f"there is no result for this code yet from: {listed}",
                "answer": 'Reply "yes" and I try them again, or "merge anyway" to skip that.'}
    return {"ask": "Merge this without a second reader?", "recommend": "getting one first", "confidence": "high",
            "because": f"nobody has checked this code fresh for: {listed}",
            "answer": 'Reply "merge anyway" to skip that, or open a new agent session on this branch and say "Continue this feature".'}


def open_asks(result: dict[str, Any]) -> list[dict[str, str]]:
    """Every open item as an ask: whether to go on unread, then what can be answered now, then what needs the person elsewhere.

    A leftover `auto` item is shown too. It means the attempt was skipped, and an item nobody sees is the failure this
    exists to prevent."""
    unread = [e for e in result.get("residual", []) if e["kind"] == "unread"]
    rest = [e for e in result.get("residual", []) if e["kind"] != "unread"]
    return ([unread_ask(unread)] if unread else []) + [as_ask(e) for e in rest if e["class"] != "blocked"] + \
        [as_ask(e) for e in rest if e["class"] == "blocked"]
