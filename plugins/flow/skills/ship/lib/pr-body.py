#!/usr/bin/env python3
"""The pull request's body, and the message that hands it over: the decision first, everything else folded.

A library for `ship.py`, which finds the facts. The agent writes the rest, `.flow/pr.json`:
  what        what changed, in a few plain words ("the export button works offline")
  because     why it is ready, or why you recommend what you recommend
  confidence  high, medium or low
  scope       docs-only, new feature, bugfix, refactor, test, chore or mixed. A spike needs none
  detail      a markdown file with `## Summary` and whatever else a reviewer needs
  ask, recommend, answer, notes, picture    as in ask.py, with `yours` and `only_you`. Leave `ask` out when merging is the only thing to decide.
                                            A spike always has one: go on, change course or stop
  skipped     why no behavior check ran, when none did
  verify      how a person can check it by hand, for that case
  title       the PR's title, in plain words. `ship.py` sends this one, after the check on names in a clone `/flow:retro` made,
              and starts a spike's with `spike:`
  plain       a file with the whole body, written by hand, when a profile keeps flow out of the pull request

What is open comes from triage, not from the input, and only this script writes "safe to merge": when triage has nothing open,
the checks passed, and the review is clean or the person answered everything it found. A check nobody ran can't be answered:
the PR stays a draft, whoever says "merge anyway". A spike asks its own question first, and stops before this when anything
is open. The step table is copied from the feature record. Raises `Bad` when the input breaks a rule and `CantAsk` when something
this needs couldn't be read. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ASK = load("flow_ask", SKILLS / "flow/lib/ask.py")
TRIAGE = load("flow_triage", HERE / "manifest-triage.py")
RECORD, Bad, CantAsk = ASK.RECORD, ASK.Bad, ASK.CantAsk

INPUT = "pr.json"
SCOPES = ("docs-only", "new feature", "bugfix", "refactor", "test", "chore", "mixed")
CI = {  # state: (words for the verdict line, what is open when nothing else says it)
    "pass": ("CI green", ""),
    "ci-pending": ("CI still running", "GitHub's checks are still running"),
    "ci-early": ("CI is read again once this is ready", ""),     # nothing red on the draft, and something else is open
    "ci-failing": ("CI failing", "A GitHub check is failing"),
    "ci-unknown": ("CI not confirmed", "Nobody could confirm that GitHub's checks pass"),
}
LEAD = "## What you need to decide"
UNSEEN = "This changes a screen, and there is no picture of it as it is now."
OWNED = re.compile(r"^ {0,3}#{1,6}\s+(What you need to decide|Test plan|Waived at ship|Flow run)\b", re.M | re.I)
SAFE = re.compile(r"\b(?:safe|ready|fine|ok|okay|good)\s+to\s+(?:merge|ship|land)\b", re.I)
FOLD = re.compile(r"<(?=/?(?:details|summary)\b)", re.I)
MADE_BY = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"


def says_safe(text):
    """However it is wrapped or marked up."""
    return SAFE.search(ASK.one_line(re.sub(r"[*_`~]", "", text)))


def run(*cmd, stdin=None):
    return subprocess.run([str(c) for c in cmd], input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=str(RECORD.root()))


class Facts:
    """What `ship.py` found out about this branch. None of it comes from the input."""

    def __init__(self, args, pr, ci, record, spike, items, review, answered, walked=None, fix="", unseen=False):
        """`pr` is the open pull request or None, `items` what triage says, and `review` the finished `review.py verdict`, whose every
        open item the person `answered` or not. `walked` is the commit /flow:verify-build ran, when only docs changed since, and `fix` what the agent
        proposes for a red check. `unseen` is a spike that changes a screen and brings no picture, or one from before the last change."""
        self.walked, self.unseen = walked, unseen
        self.args, self.pr, self.ci, self.record, self.spike, self.triage = args, pr and pr["url"], ci, record, spike, items
        if self.pr:
            ASK.https(self.pr, "the pull request's link")
        self.listed = bool(pr) and LEAD in pr["body"]     # a profile can keep flow's part out of the PR
        first = re.match(r"REVIEW of .*: (.+)", review.stdout)
        self.reviewed = review.returncode == 0 or answered
        self.review = ("Review clean" if review.returncode == 0 else "Review: everything open answered by you" if answered
                       else f"Review: {first.group(1)}" if first else "Review not confirmed")
        self.asks = TRIAGE.open_asks(items)
        self.draft = bool(self.asks) or spike and ci == "ci-failing"
        if CI[ci][1] and not any(e["kind"].startswith("ci-") for e in items["residual"]):
            self.asks.append(TRIAGE.as_ask({**TRIAGE.entry(ci, "re-run", CI[ci][1], fix), "class": "ask"}))

    def verdict(self, scope):
        n = len(self.triage["residual"])
        waived = len(self.triage["waived"])
        return " · ".join(filter(None, [f"Not ready: {n} open" if n else "", self.review,
                                        f"{waived} waived by you" if waived else "", CI[self.ci][0], scope]))


def refuse_safe(name, value):
    """Raises Bad when text the agent wrote says it is safe to merge, however it is wrapped."""
    if isinstance(value, (list, dict)):
        for v in value.values() if isinstance(value, dict) else value:
            refuse_safe(name, v)
    elif says_safe(str(value or "")):
        raise Bad(f"`{name}` says it is safe or ready to merge. Only this script says that, from what triage, the review and "
                  "the checks found")


def own_ask(a):
    """The choice the agent says is theirs besides the merge, or None."""
    for k in ("ask", "recommend", "because", "only_you", "answer", "notes", "what", "picture", "skipped", "verify"):
        refuse_safe(k, a.get(k))
    return {k: a[k] for k in ("ask", "recommend", "confidence", "because", "yours", "only_you", "answer") if k in a} if "ask" in a else None


def the_ask(a, facts, chat):
    """The one thing to decide on a PR with nothing open: a choice the agent names, or the merge."""
    if not facts.pr:
        raise Bad("nothing is open, so the decision is the merge, and there is no pull request to merge yet")
    mine = own_ask(a)
    if mine:
        return mine if "answer" in mine else {**mine, "merge": facts.pr}
    if not facts.reviewed:
        raise Bad(f"{facts.review}, so this can't say it is safe to merge. Run the review again, or say in `ask` what the "
                  "person has to decide")
    what = ASK.text(a.get("what"), "what", 90).rstrip(".")
    return {"ask": f"Ready to merge: {what}." if chat else "Nothing, safe to merge.", "recommend": "merging",
            "confidence": a.get("confidence"), "because": a.get("because"), "merge": facts.pr}


def decisions(a, facts, chat):
    """Everything to decide, the most pressing first."""
    mine = own_ask(a)
    if facts.spike:
        if not mine:
            raise Bad("a spike leaves something to decide: say in `ask` whether to go on, change course or stop")
        return [mine] + facts.asks
    return facts.asks + ([mine] if mine else []) if facts.asks else [the_ask(a, facts, chat)]


# -------------------------------------------------------------------------------------------- the body

def visibility(link):
    """`public` only when GitHub says so about the repo this link is in. Signed out, a private image is a 404."""
    try:
        said = json.loads(run("gh", "repo", "view", *filter(None, [os.environ.get("GH_REPO")]), "--json", "nameWithOwner,isPrivate").stdout)
        return "public" if said["isPrivate"] is False and link.lower().startswith(
            f"https://github.com/{said['nameWithOwner']}/blob/".lower()) else "private"
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown"


def picture(a):
    """The picture for the PR page, small enough to sit under the ask and linked to the full one."""
    p = a.get("picture")
    if not p:
        return ""
    if not isinstance(p, dict):
        raise Bad("`picture` must be an object with `file` and `shows`")
    shows = ASK.text(p.get("shows"), "picture.shows", ASK.NOTE_MAX)
    link = checked_picture(p)
    if not link:
        return f"The picture ({TRIAGE.md_safe.inline(shows)}) is in chat. {ASK.LOCAL_ONLY}"
    if visibility(link) != "public":
        return f"[Picture: {TRIAGE.md_safe.inline(shows)}]({link})"
    alt = html.escape(shows.replace("&lt;", "<"))
    raw = re.sub(r"^https://github\.com/([^/]+/[^/]+)/blob/", r"https://raw.githubusercontent.com/\1/", link)
    return f'<a href="{html.escape(link)}"><img src="{html.escape(raw)}" alt="{alt}" height="160"></a>'


def checked_picture(p):
    """Its lasting link (None when the profile has nowhere to put one). Raises Bad when nobody could decide on it."""
    path = ASK.text(p.get("file"), "picture.file")
    ASK.big_enough(path)
    link = ASK.lasting(path, p.get("link"))
    beside = Path(RECORD.record_dir(RECORD.config())) / RECORD.slug(RECORD.current_branch())
    if ASK.home()[0] == "repo" and (RECORD.root() / beside).resolve() not in Path(path).resolve().parents:
        raise Bad(f"keep the picture beside this branch's record, in {beside}/. Anywhere else it counts as new code, and "
                  "the review goes out of date")
    return link


def detail(a):
    body = Path(ASK.text(a.get("detail"), "detail")).read_text(encoding="utf-8").strip()
    if not re.search(r"^## Summary\b", body, re.M):
        raise Bad("`detail` needs a `## Summary`")
    said = " ".join(re.sub(r'"[^"\n]*"|“[^”\n]*”|`[^`\n]*`', "", body).replace("*", "").split())
    if re.search(r"(?<!not )(?<!n't )(?<!never )(?:\b(?:safe|ready|fine|ok|okay|good) to merge\b|\bsafe to (?:ship|land)\b)", said, re.I):      # quoting the words, or denying them, is fine
        raise Bad("`detail` says it is safe or ready to merge. Only this script says that. Put the words in quotes if you "
                  "are writing about them")
    if OWNED.search(body):
        raise Bad(f"this script writes the `{OWNED.search(body).group().lstrip('# ')}` section. Take it out of `detail`")
    if TRIAGE.MANIFEST_HEADING in body or "<!--" in body or len(re.findall(r"^\s*(?:```|~~~)", body, re.M)) % 2:
        raise Bad("`detail` holds a comment, a not-ready marker or a code block that never closes, which would hide what follows")
    return body


def test_plan(a, facts):
    cfg = RECORD.config()
    out = run(sys.executable, HERE / "render-test-plan.py", cfg.get("verifyFindingsPath") or ".flow/verify-findings.json",
              *(["--head-sha", facts.walked] if facts.walked else ["--skipped", ASK.text(a["skipped"], "skipped")] if a.get("skipped") else [])).stdout.strip()
    if "## Test plan" not in out:
        raise CantAsk("render-test-plan.py printed no test plan")
    todo = re.search(r"<how to verify[^>]*>", out)
    if todo:
        if not a.get("verify"):
            raise Bad("no behavior check ran, so say in `verify` how a person can check this by hand")
        out = out.replace(todo.group(), ASK.text(a["verify"], "verify"))
    return out


def flow_run(facts):
    """The record's own table of passes, and which copy of flow ran them."""
    parts, _ = RECORD.sections(facts.record.replace("\r\n", "\n").split("\n"), [])
    rows, unread = RECORD.rows(parts.get("steps", []), []), []
    for ln in parts.get("steps", []):
        said = []
        RECORD.rows([ln], said)
        unread += [f"- {TRIAGE.md_safe.code_span(TRIAGE.md_safe.one_line(ln, 400))}"] if said else []
    cell = lambda t: ASK.harmless(re.sub(r"(?<!\\)\|", r"\\|", t))  # noqa: E731
    table = ["| Step | Pass | Result | Evidence |", "|---|---|---|---|"] + [
        f"| {cell(step)} | {cell(name)} | {cell(result)} | {cell(evidence)} |" for (step, name), (result, _, evidence) in rows.items()]
    ran = run(sys.executable, HERE / "plugin-provenance.py", "report").stdout.strip().splitlines()
    copies = [ln for ln in ran if ln.startswith("|")] or [
        "| Flow version that ran this pipeline | UNKNOWN | ⚠️ the reporter printed nothing, so which flow ran is not known |"]
    if not rows:
        table = [] if unread else ["No feature record with a step table was found, so its passes aren't shown."]
    if unread:
        table += ["", "These lines of the record's step table can't be read as rows, so here they are as written:", ""] + unread
    return "\n".join(["## Flow run", ""] + table
                     + ["", "| Which flow ran | Came from | What that means |", "|---|---|---|"] + copies
                     + ["", *[ln for ln in ran if not ln.startswith("|")]]).rstrip()


def waived(facts):
    return "\n".join([TRIAGE.WAIVED_HEADING] + [f"- [{e['kind']}] {ASK.harmless(e['finding'])} — waived by you" + (f': "{ASK.harmless(e["said"])}"' if e.get("said") else "") for e in facts.triage["waived"]]) \
        if facts.triage["waived"] else ""


def notes(a):
    said = a.get("notes") or []
    if not isinstance(said, list) or len(said) > ASK.NOTES:
        raise Bad(f"`notes` is a list of at most {ASK.NOTES} lines")
    return [ASK.text(n, "notes", ASK.NOTE_MAX) for n in said]


def body(a, facts):
    scope = "spike" if facts.spike else a.get("scope")
    if not facts.spike and scope not in SCOPES:
        raise Bad(f"`scope` must be one of: {', '.join(SCOPES)}. It is a spike only when the record's plan says `Mode: spike`")
    lines = [ASK.ask_line(x) for x in decisions(a, facts, chat=False)]
    asked = "\n".join(f"{n}. {ln}" for n, ln in enumerate(lines, 1)) if len(lines) > 1 else lines[0]
    shown = UNSEEN if facts.unseen else picture(a)
    lead = ["This is a draft, not ready to merge. Answer in chat, by number."] if facts.draft else []
    lead += [shown, asked] if len(lines) > 1 else [asked, shown]        # below several questions it would fall off a phone's first screen
    said, on_top = "\n".join(f"- {n}" for n in notes(a)), facts.spike or not facts.asks
    lead += [said] if on_top else []
    # The list's own markers start a line. Any other tag in it was quoted by a finding.
    open_items = "\n".join(ln if ln.startswith("<!--") else ASK.harmless(ln) for ln in TRIAGE.render_manifest(facts.triage).split("\n"))
    inside = [open_items, f"## Also worth knowing\n\n{said}" if said and not on_top else "", detail(a), test_plan(a, facts), waived(facts), flow_run(facts)]
    folded = FOLD.sub("&lt;", "\n\n".join(filter(None, inside)))
    return "\n\n".join(filter(None, [LEAD, *lead, f"<details>\n<summary>{html.escape(facts.verdict(scope))}</summary>",
                                     folded, "</details>", MADE_BY]))


def title(a, spike=False):
    """The PR's title, on one line. GitHub shows a title as it is, so no tag in it needs hiding."""
    if not isinstance(a.get("title"), str) or not ASK.one_line(a["title"]):
        raise Bad("`title` is missing or empty")
    said = ASK.one_line(a["title"])
    return f"spike: {said}" if spike and not said.lower().startswith("spike:") else said


def guard():
    """The folder of checks in a clone `/flow:retro` made, or None anywhere else."""
    at = Path(ASK.git("rev-parse", "--path-format=absolute", "--git-common-dir")) / "flow-guard"       # the clone's worktrees share it
    return at if at.is_dir() or Path(ASK.git("config", "--local", "--get", "core.hooksPath")).name == at.name else None      # either one can go missing


def keep_out(title, whole):
    """In a clone the retro made, the PR's title and text get the same check as every push."""
    at = guard()
    if at:
        said = run(sys.executable, "-I", at / "sanitize_tokens.py", "pr", "--title", title, stdin=whole)
        if said.returncode:
            raise Bad(said.stderr.strip() or "the check on names could not run")


def handoff(a, facts, who_merges=()):
    spike = facts.spike
    one, *rest = decisions(a, facts, chat=True)
    # What the PR doesn't list has to be named here, or nobody ever sees it.
    unlisted = [] if spike or facts.listed else [r["ask"] for r in rest]
    if spike:       # the only thing besides its own question is what the checks say, and nothing here should sound like a pass
        own = [CI[facts.ci][1]] if rest else []
    else:
        own = ((["The pull request stays a draft until this is settled"] if facts.draft else [])
               + ([f"{len(rest)} more after this one, " + ("listed in the pull request" if facts.listed else "in the list below")] if rest else []))
    told = ([UNSEEN] if facts.unseen else []) + own + list(who_merges) + notes(a)
    if len(told) > ASK.NOTES:
        left = len(told) - ASK.NOTES + 1
        told = told[:-left] + [f"{left} more to know, " + ("in the pull request" if facts.listed else "left out here and not in the pull request: ask for them")]
    # When nothing is open, this branch's `Next` line holds this same question, in whatever words it had when it was pushed.
    return ASK.message({**one, **{k: a[k] for k in ("to", "picture") if a.get(k) and not (k == "picture" and facts.unseen)}, "notes": told,
                        "more": facts.pr}, facts.args, asked_next=spike or not facts.asks, also=unlisted)
