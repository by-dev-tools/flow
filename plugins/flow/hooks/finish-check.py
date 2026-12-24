#!/usr/bin/env python3
"""Stop hook: a session that ran /flow:ship doesn't stop with commits unpushed or CI failing.

Claude Code runs this whenever a session is about to stop, in every project flow is installed in. It
acts only when the session ran /flow:ship or /flow:ship-spike. Exit 2 sends the session back, with
stderr as the reason. Everything else exits 0 and lets it stop.

Sending back a session that is waiting on a person is worse than missing an unfinished one, so every
doubt ends in "let it stop":
  - background work or a scheduled wake-up will resume it
  - its last message asks a question, waits on a person, or states a blocker
  - the PR is merged or closed
  - ship already recorded the failing CI by making the PR a draft: the fix now waits on the user's yes
  - gh, the network, or this hook's own notes aren't available (it says so)
No word list knows every way to say "over to you". The cap covers the rest: one send-back per state
(commit + problem), and MAX_SENDS in a session.

It doesn't look at uncommitted edits: it can't tell the agent's from the user's.

Deletion criterion (FB-0088): remove when Claude Code itself won't stop on failing CI or unpushed work.

Python 3.7+, stdlib only.
"""
import json
import os
import re
import sys
# subprocess, pathlib and importlib load where they're used: most sessions never ran ship, and this
# runs at the end of every turn.

MAX_SENDS = 5
SHIP = ("flow:ship", "flow:ship-spike")
PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Not waiting on a person: waiting on a machine, or saying there is no blocker.
NOT_A_WAIT = (
    r"\b(?:wait\w*|await\w*)\s+(?:for|on)\s+(?:the\s+)?(?:ci|checks?|builds?|tests?|github|merge queue)\b"
    r"|\b(?:no|zero|0|without(?:\s+any)?|not)\s+(?:\w+\s+)?block(?:ers?|ed|ing)\b")
WAIT = (
    r"[?\uff1f\u061f]"
    r"|\b(?:wait\w*|await\w*|block(?:ed|er|ers|ing)|paus(?:ed|ing)|on hold|stopp(?:ed|ing))\b"
    r"|\bneeds? (?:you|your|a (?:human|person|decision))\b"
    r"|\byour (?:call|approval|decision|input|answer|go-ahead|okay|ok|turn|choice)\b"
    r"|\bdecisions? for you\b|\b(?:up|over) to you\b|\blet me know\b|\btell me\b|\breply\b"
    r"|\bplease (?:approve|confirm|decide|choose|pick)\b|\bapprove (?:the|this)\b"
    r"|\b(?:can't|cannot|can\u2019t|unable to) (?:continue|proceed|go on|fix|finish)\b")


def waiting(message):
    text = re.sub(r"```.*?(?:```|\Z)|`[^`\n]*`|https?://\S+", " ", message, flags=re.S)
    return bool(re.search(WAIT, re.sub(NOT_A_WAIT, " ", text, flags=re.I), re.I))


def shipped(transcript):
    """Did this session run ship, by the agent's Skill call or by the user typing it?"""
    typed = tuple("<command-name>/%s</command-name>" % s for s in SHIP)
    if not os.path.isfile(transcript):
        return False
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "flow:ship" not in line or not ('"Skill"' in line or "<command-name>" in line):
                continue
            try:
                entry = json.loads(line)
                kind, content = entry.get("type"), (entry.get("message") or {}).get("content")
            except (ValueError, AttributeError):
                continue
            if isinstance(content, str):
                content = [{"type": "text", "text": content}]
            for b in content if isinstance(content, list) else []:
                if not isinstance(b, dict):
                    continue
                if kind == "assistant" and b.get("name") == "Skill" \
                        and str((b.get("input") or {}).get("skill")).lstrip("/") in SHIP:
                    return True
                if kind == "user" and b.get("type") == "text" and any(t in b.get("text", "") for t in typed):
                    return True
    return False


def run(cwd, *cmd):
    import subprocess
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True, timeout=12)


def ci(pr):
    """ship's own reading of the checks, so there is one definition of failing."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("readiness", PLUGIN + "/skills/ship/lib/ship-readiness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.ci_condition(pr)


def clean(text):
    """A check's name comes from the repo. Keep it on one line."""
    return re.sub(r"[^\w .,:/()#-]", "", str(text))[:60]


def recorded(pr):
    """Did ship already hand this failing CI over? /flow:ship drafts the PR and lists it in the not-ready
    block. /flow:ship-spike drafts the PR and has no such block."""
    body = pr.get("body") or ""
    return bool(pr.get("isDraft")) and ("[ci-failing]" in body or "flow:not-ready-manifest" not in body)


def problem(cwd, head):
    """-> (what is unfinished, why nothing could be checked). At most one is non-empty."""
    from subprocess import SubprocessError
    try:
        r = run(cwd, "gh", "pr", "view", "--json",
                "number,state,isDraft,body,headRefOid,statusCheckRollup,mergeStateStatus")
    except FileNotFoundError:
        return "", "gh isn't installed"
    except (OSError, SubprocessError):
        return "", "GitHub didn't answer"
    pr = None
    if r.returncode == 0:
        try:
            pr = json.loads(r.stdout)
        except ValueError:
            return "", "GitHub's answer couldn't be read"
    elif "no pull requests found" not in r.stderr:
        return "", "gh couldn't read this branch's PR"
    if pr and pr.get("state") != "OPEN":
        return "", ""
    if not pr or pr.get("headRefOid") != head:
        ahead = run(cwd, "git", "rev-list", "--count", "HEAD", "--not", "--remotes").stdout.strip()
        if ahead.isdigit() and int(ahead):
            return "%s commit%s not pushed" % (ahead, " is" if ahead == "1" else "s are"), ""
    if pr and not recorded(pr):
        result = ci(pr)
        if result["state"] == "failing":
            return "CI is failing on PR #%s (%s)" % (
                clean(pr.get("number")), ", ".join(sorted({clean(f["name"]) for f in result["failing"]}))), ""
    return "", ""


def notes_file(session):
    from pathlib import Path
    base = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or Path.home() / ".claude/plugins/data/flow-flow")
    return base / "finish-check" / (re.sub(r"[^\w-]", "", session)[:80] + ".json")


def tell_user(why):
    print(json.dumps({"systemMessage": "[flow] " + why}))
    return 0


def main():
    event = json.load(sys.stdin)
    cwd, session = event.get("cwd") or "", str(event.get("session_id") or "")
    if event.get("background_tasks") or event.get("session_crons") or not session:
        return 0
    if not shipped(event.get("transcript_path") or "") or waiting(event.get("last_assistant_message") or ""):
        return 0
    branch = run(cwd, "git", "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    head = run(cwd, "git", "rev-parse", "HEAD").stdout.strip()
    if not branch or not head:
        return 0
    found, unchecked = problem(cwd, head)
    if unchecked:
        return tell_user("Didn't check whether this ship finished: %s. Check the PR's CI yourself." % unchecked)
    if not found:
        return 0
    state, notes = "%s %s" % (head, found), notes_file(session)
    try:
        sent = json.loads(notes.read_text(encoding="utf-8")) if notes.exists() else []
        if state in sent or len(sent) >= MAX_SENDS:
            return tell_user("Stopped with this unfinished: %s." % found)
        notes.parent.mkdir(parents=True, exist_ok=True)
        notes.write_text(json.dumps(sent + [state]), encoding="utf-8")
    except (OSError, ValueError, TypeError):
        return tell_user("Stopped with this unfinished: %s. (flow couldn't save its notes, so it didn't "
                         "send the session back.)" % found)
    print("[flow] This ship isn't finished: %s. Pick the ship up from there: push the commits, or for failing CI "
          "work out the fix, record it on the PR and ask before pushing it. If you're waiting on the user, or "
          "can't go on, say what you need from them and stop. You won't be sent back for this again." % found,
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001  a broken hook must never trap a session
        sys.exit(tell_user("Didn't check whether this ship finished (%s)." % type(exc).__name__))
