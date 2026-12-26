#!/usr/bin/env python3
"""The pull request's body, and the message that hands it over: the decision first, everything else folded.

    pr-body.py path                           where to write the input, cleared of anything a cloned branch planted
    pr-body.py picture                        0 when there is a picture good enough to decide on, 1 and why not
    pr-body.py body    --ci STATE [--pr URL]  write the whole PR body to a file, and print its path
    pr-body.py handoff --ci STATE --pr URL    the chat message that asks for the decision

The agent writes the input, a JSON file:
  what        what changed, in a few plain words ("the export button works offline")
  because     why it is ready, or why you recommend what you recommend
  confidence  high, medium or low
  scope       docs-only, new feature, bugfix, refactor, test, chore, mixed or spike
  detail      a markdown file with `## Summary` and whatever else a reviewer needs
  ask, recommend, answer, notes, picture    as in ask.py. Leave `ask` out when merging is the only thing to decide.
                                            A spike always has one: go on, change course or stop
  skipped     why no behavior check ran, when none did
  verify      how a person can check it by hand, for that case
  title       the PR's title, needed only in a clone `/flow:retro` made: there, nothing may name the project the lesson came from

What is open comes from triage, not from the input, and only this script writes "safe to merge": when triage has nothing open,
the checks passed, and the review is clean or the person answered everything it found. A check nobody ran can't be answered:
the PR stays a draft, whoever says "merge anyway". A spike's PR isn't held by triage: it asks
its own question first. The step table is copied from the feature record.

Exit 1 means the input breaks a rule; 2 means something this needs couldn't be read. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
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
SCOPES = ("docs-only", "new feature", "bugfix", "refactor", "test", "chore", "mixed", "spike")
CI = {  # state: (words for the verdict line, what is open when nothing else says it)
    "pass": ("CI green", ""),
    "ci-pending": ("CI still running", "GitHub's checks are still running"),
    "ci-failing": ("CI failing", "A GitHub check is failing"),
    "ci-unknown": ("CI not confirmed", "Nobody could confirm that GitHub's checks pass"),
}
LEAD = "## What you need to decide"
OWNED = re.compile(r"^#{1,6}\s+(What you need to decide|Test plan|Waived at ship|Flow run)\b", re.M | re.I)
SAFE = re.compile(r"\b(?:safe|ready|fine|ok|okay|good)\s+to\s+(?:merge|ship|land)\b", re.I)
FOLD = re.compile(r"<(?=/?(?:details|summary)\b)", re.I)
MADE_BY = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"


def run(*cmd, stdin=None):
    return subprocess.run([str(c) for c in cmd], input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=str(RECORD.root()))


class Facts:
    """What the pipeline knows about this branch. None of it comes from the input."""

    def __init__(self, args, spike=False):
        branch = RECORD.current_branch()
        if not branch:
            raise CantAsk("no branch is checked out, so there is nothing to describe")
        if args.pr:
            ASK.https(args.pr, "--pr")
        self.pr, self.ci = args.pr, args.ci
        old = Path(args.pr_body).read_text(encoding="utf-8") if args.pr_body else None
        self.listed = bool(old) and LEAD in old     # a profile can keep flow's part out of the PR
        state = TRIAGE.load_state(branch, None, old)
        # The list of open items is ship's. On a spike, whatever is in it was left by an earlier ship of this branch.
        self.triage = TRIAGE.classify([] if spike else TRIAGE._load_entries(TRIAGE._default_manifest_path(branch)), state)
        found = ASK.scratch("review-open.md")
        found.write_text("", encoding="utf-8")
        said = run(sys.executable, SKILLS / "review/lib/review.py", "verdict", "--list", found,
                   *(["--record", args.record] if args.record else []))
        first = re.match(r"REVIEW of .*: (.+)", said.stdout)
        items = TRIAGE._load_entries(found) if said.returncode == 3 else []
        answered = bool(items) and TRIAGE.classify(items, state)["verdict"] == "READY"
        self.reviewed = said.returncode == 0 or answered
        self.review = ("Review clean" if said.returncode == 0 else "Review: everything open answered by you" if answered
                       else f"Review: {first.group(1)}" if said.returncode == 3 and first else "Review not confirmed")
        path = args.record or RECORD.record_path(args)
        self.record = Path(path).read_text(encoding="utf-8") if path and Path(path).is_file() else ""
        self.asks = TRIAGE.open_asks(self.triage)
        self.draft = bool(self.asks) or spike and self.ci == "ci-failing"
        if CI[self.ci][1] and not any(e["kind"].startswith("ci-") for e in self.triage["residual"]):
            self.asks.append(TRIAGE.as_ask({"kind": self.ci, "class": "ask", "finding": CI[self.ci][1]}))
        if self.triage["verdict"] != "READY" and not self.draft:
            raise CantAsk(f"triage says {self.triage['verdict']} and names nothing open")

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
    elif SAFE.search(ASK.one_line(str(value or "").replace("*", ""))):
        raise Bad(f"`{name}` says it is safe or ready to merge. Only this script says that, from what triage, the review and "
                  "the checks found")


def own_ask(a):
    """The choice the agent says is theirs besides the merge, or None."""
    for k in ("ask", "recommend", "because", "answer", "notes", "what", "picture", "skipped", "verify"):
        refuse_safe(k, a.get(k))
    return {k: a[k] for k in ("ask", "recommend", "confidence", "because", "answer") if k in a} if "ask" in a else None


def the_ask(a, facts, chat):
    """The one thing to decide on a PR with nothing open: a choice the agent names, or the merge."""
    if not facts.pr:
        raise Bad("nothing is open, so the decision is the merge: pass the pull request's link as `--pr`")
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
    if a.get("scope") == "spike":
        if not mine:
            raise Bad("a spike leaves something to decide: say in `ask` whether to go on, change course or stop")
        return [mine] + facts.asks
    return facts.asks + ([mine] if mine else []) if facts.asks else [the_ask(a, facts, chat)]


# -------------------------------------------------------------------------------------------- the body

def visibility(link):
    """`public` only when GitHub says so about the repo this link is in. Signed out, a private image is a 404."""
    try:
        said = json.loads(run("gh", "repo", "view", "--json", "nameWithOwner,isPrivate").stdout)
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


def test_plan(a):
    cfg = RECORD.config()
    out = run(sys.executable, HERE / "render-test-plan.py", cfg.get("verifyFindingsPath") or ".flow/verify-findings.json",
              *(["--skipped", ASK.text(a["skipped"], "skipped")] if a.get("skipped") else [])).stdout.strip()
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
    return "\n".join([TRIAGE.WAIVED_HEADING] + [f"- [{e['kind']}] {ASK.harmless(e['finding'])} — waived by you" for e in facts.triage["waived"]]) \
        if facts.triage["waived"] else ""


def body(a, args):
    if a.get("scope") not in SCOPES:
        raise Bad(f"`scope` must be one of: {', '.join(SCOPES)}")
    facts = Facts(args, a["scope"] == "spike")
    lines = [ASK.ask_line(x) for x in decisions(a, facts, chat=False)]
    lead = (["This is a draft, not ready to merge. Answer in chat, by number."] if facts.draft else []) + (
        ["\n".join(f"{n}. {ln}" for n, ln in enumerate(lines, 1))] if len(lines) > 1 else lines)
    notes = [ASK.text(n, "notes", ASK.NOTE_MAX) for n in a.get("notes") or []]
    if len(notes) > ASK.NOTES:
        raise Bad(f"`notes` is a list of at most {ASK.NOTES} lines")
    lead += ["\n".join(f"- {n}" for n in notes)] if notes and not facts.asks else []
    lead.insert(2 if facts.draft else 1, picture(a))
    # The list's own markers start a line. Any other tag in it was quoted by a finding.
    open_items = "\n".join(ln if ln.startswith("<!--") else ASK.harmless(ln) for ln in TRIAGE.render_manifest(facts.triage).split("\n"))
    inside = [open_items, detail(a), test_plan(a), waived(facts), flow_run(facts)]
    folded = FOLD.sub("&lt;", "\n\n".join(filter(None, inside)))
    return "\n\n".join(filter(None, [LEAD, *lead, f"<details>\n<summary>{html.escape(facts.verdict(a['scope']))}</summary>",
                                     folded, "</details>", MADE_BY]))


def keep_out(a, whole):
    """In a clone the retro made, the PR's title and text get the same check as every push."""
    guard = Path(ASK.git("rev-parse", "--path-format=absolute", "--git-common-dir")) / "flow-guard"       # the clone's worktrees share it
    if guard.is_dir() or Path(ASK.git("config", "--local", "--get", "core.hooksPath")).name == guard.name:      # either one can go missing
        said = run(sys.executable, "-I", guard / "sanitize_tokens.py", "pr", "--title", ASK.text(a.get("title"), "title"), stdin=whole)
        if said.returncode:
            raise Bad(said.stderr.strip() or "the check on names could not run")


def handoff(a, args):
    spike = a.get("scope") == "spike"
    facts = Facts(args, spike)
    if not args.pr:
        raise Bad("the message needs the pull request's link: `--pr`")
    one, *rest = decisions(a, facts, chat=True)
    # What the PR doesn't list has to be named here, or nobody ever sees it.
    unlisted = [] if spike or facts.listed else [r["ask"] for r in rest]
    if spike:       # the only thing besides its own question is what the checks say, and nothing here should sound like a pass
        notes = [CI[facts.ci][1]] if rest else []
    else:
        notes = ((["The pull request stays a draft until this is settled"] if facts.draft else [])
                 + ([f"{len(rest)} more after this one, " + ("listed in the pull request" if facts.listed else "in the list below")] if rest else []))
    # When nothing is open, this branch's `Next` line holds this same question, in whatever words it had when it was pushed.
    return ASK.message({**one, **{k: a[k] for k in ("to", "picture") if a.get(k)}, "notes": notes or a.get("notes") or [],
                        "more": args.pr}, args, asked_next=spike or not facts.asks, also=unlisted)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pr-body.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("path")
    sub.add_parser("picture")
    for name in ("body", "handoff"):
        p = sub.add_parser(name)
        p.add_argument("--ci", choices=sorted(CI), required=True, help="what the CI gate said")
        p.add_argument("--pr", help="the pull request's link")
        p.add_argument("--pr-body", help="the PR's body as it is now, so an answer given earlier still counts")
        p.add_argument("--record", help="a file holding the feature record's text, when it lives on a page")
        p.add_argument("--docs-dir", help="the profile's docs folder for this repo")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick one of: path, picture, body, handoff")
    try:
        source = ASK.scratch(INPUT)
        if args.cmd == "path":
            print(source)
            return 0
        a = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(a, dict):
            raise Bad(f"{source} must hold a JSON object")
        if args.cmd == "picture":
            if not isinstance(a.get("picture"), dict):
                raise Bad("this change has no `picture`, so there is nothing to look at before deciding")
            print(checked_picture(a["picture"]) or ASK.LOCAL_ONLY)
        else:
            args.all, args.records = False, [args.record] if args.record else None
            if args.cmd == "handoff":
                print(handoff(a, args))
                return 0
            out = ASK.scratch("pr-body.md")
            if out.exists():
                out.unlink()
            whole = body(a, args)
            keep_out(a, whole)
            out.write_text(whole + "\n", encoding="utf-8")
            print(out)
    except Bad as exc:
        print(f"[pr-body] refused: {exc}", file=sys.stderr)
        return 1
    except (CantAsk, OSError, ValueError) as exc:
        print(f"⚠️ [pr-body] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
