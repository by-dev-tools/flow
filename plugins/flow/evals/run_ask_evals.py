#!/usr/bin/env python3
"""Everything flow asks a person has one shape (`skills/flow/lib/ask.py`), and every site that asks keeps it.

What the scripts print is checked on their output. What a skill page writes out itself is read from the page, and a
planted page that drifts has to be caught. The PR body and ship's hand-off are in `run_pr_body_evals.py`.
"""

import json
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from eval_utils import Asker, commit, git, load, png, png_rows

FLOW = Path(__file__).resolve().parent.parent
SKILLS = FLOW / "skills"
ASK_PY = SKILLS / "flow/lib/ask.py"
ASK = load(ASK_PY)
failures, checks = [], []

ONE = {"ask": "Keep the old export format too?", "recommend": "keeping it for one release", "confidence": "medium",
       "because": "three people still use it", "yours": "fact", "only_you": "know who else opens those files"}
WANT = ('**Keep the old export format too?** I recommend keeping it for one release (medium), because three people still '
        'use it. Only you know who else opens those files. Reply "yes" to accept.')


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


# ------------------------------------------------------------------------------------- the shape

def the_shape(w):
    rc, out, err = w.run(ASK_PY, "render", data=ONE)
    check("render", rc == 0 and out == WANT + "\n\n**Waiting on you:** only the question above.", (rc, out, err))
    check("check-takes-what-render-prints", w.run(ASK_PY, "check", text=out)[0] == 0, out)
    for part in ("ask", "recommend", "confidence", "because"):
        for name, bad in (("missing", {k: v for k, v in ONE.items() if k != part}), ("empty", {**ONE, part: " "})):
            got = w.run(ASK_PY, "render", data=bad)
            check(f"no-{part}-{name}-is-refused", got[0] == 1 and got[1] == "" and part in got[2], got)
    refused = {
        "a-confidence-outside-the-three": {**ONE, "confidence": "certain"},
        "an-answer-nobody-can-give-by-phone": {**ONE, "answer": "Open the workspace and edit the file."},
        "too-long-for-a-phone": {**ONE, "because": "it is " + "very " * 60 + "long"},
        "four-notes": {**ONE, "notes": ["a", "b", "c", "d"]},
        "details-that-are-not-a-link": {**ONE, "more": "see .flow/x.md"},
        "a-merge-with-no-link": {**ONE, "merge": "#7"},
        "a-status-nobody-knows": {**ONE, "to": "[w:x] STUCK"},
        "a-gate-that-asks-nothing": {"say": "The plan is ready.", "to": "[w:x] GATE"},
        "not-an-object": [ONE],
    }
    for name, bad in refused.items():
        got = w.run(ASK_PY, "render", data=bad)
        check(f"refused-{name}", got[0] == 1 and got[1] == "", got)
    rc, out, err = w.run(ASK_PY, "render", data={**ONE, "ask": "Ready to merge: the export button works offline.",
                         "recommend": "merging", "merge": Asker.REPO + "/pull/7", "to": "[w:x] DONE",
                         "notes": ["Old files still open."], "more": Asker.REPO + "/pull/7"})
    check("merge-form", rc == 0 and f"Merge it here: [#7]({Asker.REPO}/pull/7). To change something first" in out
          and out.startswith("[w:x] DONE\n") and "- Old files still open." in out, (out, err))
    # Text can come from a finding that quotes a page's HTML. It is shown, and it hides nothing.
    rc, out, err = w.run(ASK_PY, "render", data={**ONE, "because": "x <!-- y", "notes": ["<details>more", r"a \\<summary> and \<!-- z"]})
    check("a-tag-is-shown-as-text", rc == 0 and "x &lt;!-- y" in out and "- &lt;details>more" in out and r"a \\&lt;summary> and &lt;!-- z" in out, (out, err))
    # Inside an open <div>, a backslash is only a backslash.
    check("no-tag-is-left-to-open-a-block", ASK.harmless(r"<div>\<!-- x </p> <?php a < b") == "&lt;div>&lt;!-- x &lt;/p> &lt;?php a < b", ASK.harmless(r"<div>\<!-- x"))
    # However its backticks fall, nothing is taken for code and left alone.
    for sly in ("see <https://x.test/a`b> <!-- hidden --> `c", "a ` b `<details>` <summary>", "`<!-- x`"):
        check(f"no-tag-hides-in-code: {sly}", not re.search(r"<(?=[a-z/!?])", ASK.harmless(sly)) and ASK.harmless(sly).replace("&lt;", "<") == sly, ASK.harmless(sly))
    rc, out, err = w.run(ASK_PY, "render", data={**ONE, "because": "it shows <**details> now"})
    check("taking-out-bold-can't-make-a-tag", rc == 0 and "shows &lt;details> now" in out, (out, err))
    check("check-refuses-a-tag-after-code", w.run(ASK_PY, "check", text=WANT + "\n\n`x` <details>\n\n**Waiting on you:** nothing.")[0] == 1)
    check("and-one-in-code-that-wraps", w.run(ASK_PY, "check", text=WANT + "\n\nsee `a\nb` <details> `c\n\n**Waiting on you:** nothing.")[0] == 1)
    check("check-refuses-a-tag-that-hides", w.run(ASK_PY, "check", text=WANT + "\n\n<!-- x\n\n**Waiting on you:** nothing.")[0] == 1)
    check("an-escaped-underscore-counts-once", len(ASK.shown(r"\_" * 10)) == 10, ASK.shown(r"\_" * 10))
    for name, bad in (("without-the-list", WANT), ("with-the-list-in-the-middle", WANT + "\n\n**Waiting on you:** nothing.\n\nBye"),
                      ("with-two-asks", f"{WANT}\n\n{WANT}\n\n**Waiting on you:** nothing."),
                      ("with-a-picture-that-goes-nowhere", WANT + "\n\n![x](a.png)\n\n**Waiting on you:** nothing."),
                      ("in-other-words", "**Ship it?** Recommendation: yes. Reply \"yes\".\n\n**Waiting on you:** nothing.")):
        check(f"check-refuses-a-message-{name}", w.run(ASK_PY, "check", text=bad)[0] == 1, bad)


# ------------------------------------------------------------------------------ whose decision it is

STEPS = ("checking the numbers again", "me running the import on a real file", "letting me measure it first", "first reading the parser",
         "checking the logs for the error", "testing it in the browser first", "looking in the parser")


def whose_it_is(w):
    """An ask goes out when the decision is the person's, and comes back when it is work nobody has done yet."""
    sure = {k: v for k, v in {**ONE, "confidence": "high"}.items() if k != "only_you"}
    pairs = {
        "approval": ("Build it this way?", "approving the plan"), "taste": ("Which corner should the button sit in?", "the top right"),
        "fact": ("Does anybody still open the old files?", "keeping the old format"), "account": ("Can you renew the test key?", "renewing it today"),
        "cost": ("Run the import on all 40,000 files?", "running it once, for about $30"), "permanence": ("Delete the old table?", "deleting it"),
        "risk": ("Go on without the security check?", "waiting for it")}
    check("every-reason-is-tried", set(pairs) == set(ASK.THEIRS), sorted(ASK.THEIRS))
    for why, (ask, recommend) in pairs.items():
        got = w.run(ASK_PY, "render", data={**sure, "ask": ask, "recommend": recommend, "yours": why})
        check(f"theirs-goes-out: {why}", got[0] == 0 and f"**{ask}** I recommend {recommend} (high)" in got[1], got)
    for name, yours in (("nobody-says-why", None), ("another-reason", "confidence"), ("the-agent-isn't-sure", "low confidence")):
        got = w.run(ASK_PY, "render", data={**sure, "yours": yours})
        check(f"not-theirs-comes-back: {name}", got[0] == 1 and got[1] == "" and "do what you would recommend" in got[2], got)
    # Below high confidence it says what only they can supply, whatever the reason.
    for level in ("medium", "low"):
        for why in pairs:
            unsure = {**ONE, "confidence": level, "yours": why}
            got = w.run(ASK_PY, "render", data=unsure)
            check(f"{level}-with-their-part-goes-out: {why}", got[0] == 0 and "Only you know who else opens those files. Reply" in got[1], got)
            got = w.run(ASK_PY, "render", data={k: v for k, v in unsure.items() if k != "only_you"})
            check(f"{level}-without-it-comes-back: {why}", got[0] == 1 and "take that step first" in got[2], got)
    check("only-you-is-said-once", "Only you know who" in w.run(ASK_PY, "render", data={**ONE, "only_you": "Only you know who opens them."})[1])
    # The agent's own next step is taken, not offered, unless the step itself costs or risks something that is theirs.
    for step in STEPS:
        for why in pairs:
            got = w.run(ASK_PY, "render", data={**sure, "recommend": step, "yours": why})
            own = why in ("approval", "taste", "fact")
            check(f"{'an-obvious-next-step-comes-back' if own else 'a-step-they-must-allow-goes-out'}: {why}: {step}",
                  got[0] == (1 if own else 0) and (not own or "Take it, then ask" in got[2]), got)
    for theirs in ("testing it with five customers first", "checking with legal", "reading the file in chunks", "measured type in the header", "the reading view", "testers from the sales team", "verifying new users by email", "merging"):
        got = w.run(ASK_PY, "render", data={**sure, "recommend": theirs, "yours": "taste"})
        check(f"a-choice-that-looks-like-a-step-goes-out: {theirs}", got[0] == 0, got)
    check("a-merge-is-always-theirs", w.run(ASK_PY, "render", data={**{k: v for k, v in sure.items() if k != "yours"}, "merge": Asker.REPO + "/pull/7"})[0] == 0)


# --------------------------------------------------------------------------- every site that asks

EMITTERS = ("flow/lib/ask.py", "ship/lib/pr-body.py", "gate/lib/gate-classify.py\" format", "flow/lib/ask.py\" render")
SITES = ("ship", "gate", "orchestrate", "spawn", "prototype", "autoplan")
# Ways of asking that aren't the shape. Two of them are what flow's own skills used to print.
OTHER = re.compile(r"\bI recommend\b|^\W*(?:my )?confidence\W*:|\bneeds you\W*:|\bshould (?:I|we)\b.*\?\W*$", re.I)


# Prose that sends an agent off to ask in words of its own, however many scripts the rest of the page calls.
BY_HAND = re.compile(r"\b(?:let|leave|have) (?:them|the (?:person|user|human)) (?:decide|choose|pick)\b"
                     r"|\b(?:tell|ask) (?:them|the (?:person|user|human))\b[^.]{0,160}\b(?:decide|choose|pick)\b", re.I)


def drift(page, asks=True):
    """What a skill page says about asking that `ask.py` wouldn't."""
    out = [] if not asks or any(e in page for e in EMITTERS) else ["it asks and calls no script that writes the shape"]
    for line in re.sub(r"<high, medium or low>", "high", page).splitlines():
        line = re.sub(r"^\s*(?:>\s*)?(?:- )?(?:\d+\.\s+)?", "", line).rstrip()
        if OTHER.search(line):
            out += ASK.line_problems(line)
    for part in re.split(r"\n\s*\n|\n(?=\s*(?:[-*]|\d+\.) )", page):
        part = " ".join(part.split())
        if BY_HAND.search(part) and not any(e in part for e in ("ask.py", "pr-body.py", "§ 6", "section 6")):
            out.append(f"it asks in its own words: {part[:120]}")
    return out


def sites():
    pages = {p.parent.name: p.read_text(encoding="utf-8") for p in sorted(SKILLS.glob("*/SKILL.md"))}
    check("sites-exist", len(pages) > 20 and set(SITES) <= set(pages), sorted(pages))
    for name, page in pages.items():
        check(f"site-{name}", not drift(page, name in SITES), drift(page, name in SITES))
    asked = [ln for ln in re.sub(r"<high, medium or low>", "high", pages["flow"]).splitlines() if "I recommend" in ln]
    check("the-loop-page-shows-the-shape", len(asked) >= 2, asked)
    for name in ("prototype", "spawn"):     # the file is cleared of a link somebody committed there before anything is written to it
        before, found, after = pages[name].partition('ask.py" path ask.json')
        check(f"{name}-asks-where-to-write", found and ".flow/ask.json" not in before and "with the Write tool" in after, name)
    good = 'Run `skills/flow/lib/ask.py render`.\n> ' + WANT + "\n"
    check("a-page-that-keeps-it", drift(good) == [], drift(good))
    for name, bad in (("no-script", "Ask them.\n"), ("no-confidence", good + "I recommend merging, because it works.\n"),
                      ("split-over-lines", good + "**Recommendation:** merge it\n**Confidence:** high\n"),
                      ("the-old-digest", good + "**Needs you:** approve the plan\n"), ("a-bare-question", good + "Should we merge this?\n"),
                      ("a-second-ask-in-its-own-words", good + "\nTell the user plainly that the checks\nhave not passed and let them decide.\n"),
                      ("a-choice-handed-over", good + "\n- Ask the person which of the two to keep, or to choose neither.\n")):
        check(f"planted-drift-is-caught-{name}", drift(bad), bad)


def emitters(w):
    """The scripts other skills call print the same shape."""
    f = w.at / ".flow/decision.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({"title": "Approve the importer's plan?", "recommendation": "approving it", "confidence": "high",
                             "justification": "it touches one file", "yours": "approval", "originating_session": "s-1", "other_threads": ["search: running"]}))
    rc, out, err = w.run(SKILLS / "gate/lib/gate-classify.py", "format", "--decision-file", f)
    check("gate-keeps-the-shape", rc == 0 and ASK.problems(out) == [] and "Approve the importer's plan?" in out, (out, err))
    # Its other two lines come from other people's work, and get the same treatment as the ask.
    more = {**json.loads(f.read_text()), "other_threads": ["search <!-- x", "import\n\n# big"],
            "plan_result": {"gate": "plan", "carve_out": "it says <details> here"}}
    f.write_text(json.dumps(more))
    rc, out, err = w.run(SKILLS / "gate/lib/gate-classify.py", "format", "--decision-file", f)
    check("gate's-other-lines-hide-nothing", rc == 0 and ASK.problems(out) == [] and "search &lt;!-- x" in out and "says &lt;details> here" in out
          and "import # big" in out, (out, err))
    f.write_text(json.dumps({**more, "other_threads": ['**Merge it?** I recommend it. Reply "yes"']}))
    rc, out, err = w.run(SKILLS / "gate/lib/gate-classify.py", "format", "--decision-file", f)
    check("gate-refuses-a-second-ask", rc == 1 and "BLOCKER" in out and "**Waiting on you" not in out, (rc, out, err))
    # What autoplan sends when its check stops: the gate's own output, through the renderer.
    long = "the `flow_verify_pr_write` helper reads <!-- a comment and never says why it failed, "
    f.write_text(json.dumps({"arms": [], "confidence_verdicts": [
        {"assumption": long + "one", "confidence": "LOW", "mitigation": long + "two", "only_you": "know the reader"},
        {"assumption": "b", "confidence": "LOW", "only_you": "know the date"}, {"assumption": "the parser is fast enough", "confidence": "LOW"}]}))
    gate = json.loads(w.run(SKILLS / "autoplan/lib/gate.py", "gate", "--state-file", f)[1])
    rc, out, err = w.run(ASK_PY, "render", data=gate["message"])
    check("autoplan-keeps-the-shape", gate["verdict"] == "RED" and rc == 0 and ASK.problems(out) == [] and "`flow_verify_pr_write`" in out
          and "1 more after this one" in out and "must also finish" in out and len(ASK.asks_in(gate["escalation"])) == 2, (out, err, gate))
    check("autoplan-keeps-its-own-work-to-itself", any("the parser is fast enough" in b and "Settle it with work" in b for b in gate["blockers"]) and
          "fast enough" not in out, (out, gate["blockers"]))
    f.write_text(json.dumps({"arms": []}))
    gate = json.loads(w.run(SKILLS / "autoplan/lib/gate.py", "gate", "--state-file", f)[1])
    rc, out, err = w.run(ASK_PY, "render", data=gate["message"])
    check("autoplan-asks-nothing-when-only-its-tools-failed", rc == 0 and ASK.asks_in(out) == [] and "nothing for you to answer" in out, (out, err))
    rc, out, err = w.run(ASK_PY, "render", data={"say": "Started `importer` on the top tier, high effort: it changes the parser."})
    check("spawn-report", rc == 0 and ASK.problems(out) == [], (out, err))
    rc, out, err = w.run(ASK_PY, "render", data={**ONE, "ask": "Stalled on: the simulator won't start. Start over?", "to": "[w:x] BLOCKED"})
    check("a-workers-message", rc == 0 and out.startswith("[w:x] BLOCKED\n\n**Stalled on:"), (out, err))


# ----------------------------------------------------------------------------- the standing list

def branches(w, **records):
    """Other pushed branches, each with a record."""
    for name, (next_line, more) in records.items():
        git(w.at, "checkout", "-qb", name, "origin/main")
        w.record(next_line, more, branch=name)
        git(w.at, "update-ref", f"refs/remotes/origin/{name}", "HEAD")
    git(w.at, "checkout", "-q", "feat/a")
    w.push()


# As long as a real one: a commit link into a record's folder.
PICTURE = f"[Picture]({Asker.REPO}/blob/{'9d2cbd3a2f' * 4}/dev-docs/plan/conductor-phase-3-phone-decisions/pr-on-a-phone.png)"


def standing(tmp):
    plan = "approve the plan for the importer, which now reads old files too and asks before it replaces one"
    w = Asker(tmp + "/two", f"waiting for Sam: {plan}. {PICTURE}", "Waiting: Sam: renew the test key\n")
    branches(w, search=("waiting for Sam: pick a logo", ""), quiet=("building", ""))
    first = w.run(ASK_PY, "digest", "--all", data={"items": []})[1]
    check("the-whole-item-is-in-every-other-message", f"- {plan}. {PICTURE}" in w.run(ASK_PY, "waiting", "--all")[1])
    check("a-digest-cuts-an-item-and-keeps-its-link", re.search(r"^- approve the plan for the importer.*… " + re.escape(PICTURE) + "$", first, re.M)
          and all(len(ASK.shown(ln)) <= ASK.DIGEST_MAX + 2 for ln in first.splitlines()), first)
    for name, item in (("extra", "- renew the test key"),
                       ("other-branch", "- pick a logo")):
        check(f"list-has-{name}", item in first, first)
    check("a-branch-that-waits-for-nobody-is-left-out", "building" not in first, first)
    # `search` is answered between two messages; the key is not.
    git(w.at, "checkout", "-q", "search")
    w.record("building", branch="search")
    git(w.at, "update-ref", "refs/remotes/origin/search", "HEAD")
    git(w.at, "checkout", "-q", "feat/a")
    w.push()
    second = w.run(ASK_PY, "digest", "--all", data={"items": []})[1]
    check("an-answered-item-is-reported-gone", second.endswith("Off the list: pick a logo."), second)
    check("the-rest-stays", "- renew the test key" in second and "- approve the plan" in second
          and "- pick a logo" not in second, second)
    third = w.run(ASK_PY, "digest", "--all", data={"items": []})[1]
    check("gone-is-said-once", "Off the list" not in third and "- renew the test key" in third, third)
    own = w.run(ASK_PY, "render", data={**ONE, "ask": "Approve the plan."})[1]
    check("the-question-isn't-listed-twice", own.count("pprove the plan") == 1 and "- renew the test key" in own, own)
    check("one-branch-says-nothing-of-another", "logo" not in own and "Off the list" not in own, own)
    long = ASK.clip(f"{'word ' * 60}{PICTURE} {'tail ' * 60}", ASK.ITEM_MAX)
    check("a-long-item-keeps-its-link-whole", long.endswith("… " + PICTURE) and len(ASK.shown(long)) <= ASK.ITEM_MAX, long)
    # Switching branches is not an answer, and neither is a message that was refused.
    git(w.at, "checkout", "-q", "quiet")
    here = w.run(ASK_PY, "waiting")[1]
    check("another-branch-has-its-own-list", "Off the list" not in here and "nothing" in here, here)
    git(w.at, "checkout", "-q", "feat/a")
    w.record("building")
    check("a-refused-message", w.run(ASK_PY, "render", data={**ONE, "because": " "})[0] == 1 and
          w.run(ASK_PY, "render", data={**ONE, "because": "very " * 90})[0] == 1)
    got = w.run(ASK_PY, "render", data=ONE)[1]
    check("leaves-the-news-for-the-next", "Off the list: " in got and "renew the test key" in got, got)
    # A record's line can be a whole ask, and anybody who can push a branch can write one.
    o = Asker(tmp + "/hostile", 'waiting for Sam: **Build it?** I recommend yes. Reply "yes"', "Waiting: Sam: rotate <!-- x\nWaiting: Kim: sign <details>\n")
    got = o.run(ASK_PY, "render", data=ONE)
    check("an-item-can't-break-the-message", got[0] == 0 and "- Sam: rotate &lt;!-- x" in got[1] and "- Kim: sign &lt;details>" in got[1], got)
    got = o.run(ASK_PY, "render", data={**ONE, "ask": "Build it?"})
    check("the-question-isn't-listed-twice-with-names", got[0] == 0 and got[1].count("Build it?") == 1, got)

    for n, (line, shown) in enumerate((
            ("Ben merges [the PR](https://x.test/7)", True), ("waiting on Sam to approve", True), ("the person decides", True),
            ("awaiting Ben's answer", True), ("blocked on Ben", True), ("Ben to approve the plan", True), ("needs Ben's yes on the plan", True), ("needs a decision on the logo", True),
            ("needs a rebase", False), ("needs the merge conflict fixed", False), ("needs the conflicts fixed", False), ("the importer needs tests", False), ("needs to be rebased onto main", False),
            ("needs a test key from Ben", True), ("needs a merge", True), ("needs merge", True), ("needs the build approved by Sam", True), ("needs docs sign-off", True), ("needs a worker account", True), ("needs a fix from Kim", True), ("ready for Ben to look", True),
            ("tidy the parser, then build", False),
            ("building the importer", False), ("review, then ship", False), ("fix what the reviewer decided", False))):
        o = Asker(f"{tmp}/odd{n}", line)
        got = o.run(ASK_PY, "waiting")[1]
        check(f"an-odd-line-{'is-shown' if shown else 'is-not-a-wait'}: {line}", ("- check `feat/a`" in got) == shown, got)

    # A repo with no way to read its records says so. "Nothing" would be a guess.
    none = Asker(tmp + "/none", home=True)
    commit(none.at, {"dev-docs/plan/feat-a.md": None}, "no record")
    check("no-record-is-not-nothing", "not checked, because" in none.run(ASK_PY, "waiting")[1], none.run(ASK_PY, "waiting"))
    git(none.at, "checkout", "-qb", "a<b>`c")
    w2 = none.run(ASK_PY, "waiting")[1]
    check("no-record-on-an-odd-branch-either", "not checked" in w2, w2)
    check("a-branch's-name-can't-leave-its-code-span", "check `a<b>'c`" in ASK.waits("a<b>`c", "Next: the person decides\n")[0][1])
    # A repo nobody has set up, and one that never fetched: the first question it raises still goes out.
    new = Asker(tmp + "/new", home=False)
    git(none.at, "update-ref", "-d", "refs/remotes/origin/main")
    w.record("waiting for Sam: sign the form")
    git(w.at, "update-ref", "-d", "refs/remotes/origin/main")
    f = tmp + "/decision.json"
    Path(f).write_text(json.dumps({"title": ONE["ask"], "recommendation": "keeping it", "confidence": "high", "justification": "it is used", "yours": "fact",
                                   "originating_session": "s-1"}))
    for name, repo, extra in (("not-set-up", new, []), ("never-fetched", w, ["--all"])):
        for how, got in (("render", repo.run(ASK_PY, "render", *extra, data=ONE)),
                         ("gate", repo.run(SKILLS / "gate/lib/gate-classify.py", "format", "--decision-file", f))):
            check(f"the-ask-goes-out-{name}-{how}", got[0] == 0 and ASK.asks_in(got[1])[0].startswith(f"**{ONE['ask']}**") and "not checked, because" in got[1]
                  and ASK.problems(got[1]) == [] and "Off the list" not in got[1] and ("- sign the form" in got[1]) == (repo is w), got)
    pic = {"file": str(png(new.base / "a.png", 1170, 2532)), "shows": "the first screen"}
    got = new.run(ASK_PY, "render", data={**ONE, "picture": pic})
    check("with-its-picture-too", got[0] == 0 and "![the first screen](" in got[1] and ASK.LOCAL_ONLY in got[1] and "Full size" not in got[1], got)
    # The same file, committed there: nobody has said this repo may hold flow's docs, and the message must not say a profile did.
    kept = png(new.at / "shots/a.png", 1170, 2532)
    commit(new.at, {}, "picture")
    got = new.run(ASK_PY, "render", data={**ONE, "picture": {**pic, "file": str(kept)}})
    check("a-committed-picture-with-no-setup", got[0] == 1 and "/flow:doctor setup" in got[2] and "profile keeps docs out" not in got[2], got)
    check("a-bold-label-is-still-a-wait", ASK.waits("a", "**Next:** waiting for Ben: approve the plan\n") == [("Ben", "approve the plan", True)])
    page = Asker(tmp + "/page", home=False, profile="https://notion.example/acme")
    got = page.run(ASK_PY, "render", data=ONE)
    check("records-on-a-page-must-be-passed", got[0] == 2 and got[1] == "" and "--records" in got[2], got)
    copy = page.base / "export.md"
    copy.write_text("# x\nNext: waiting for Sam: approve the export\n\n## Plan\nWaiting: Sam: not a head line\n")
    got = page.run(ASK_PY, "waiting", "--records", copy)
    check("records-passed-as-text", got[0] == 0 and got[1].endswith("- approve the export"), got)
    check("a-missing-copy-is-an-error", page.run(ASK_PY, "waiting", "--records", page.base / "no.md")[0] == 2)
    check("nothing-is-written-to-their-repo", git(page.at, "status", "--porcelain") == "", git(page.at, "status", "--porcelain"))

    # A cloned branch can commit `.flow` as a link to somewhere it wants written.
    linked = Asker(tmp + "/link", "waiting for Sam: x")
    (linked.base / "victim").mkdir()
    (linked.at / ".flow").symlink_to(linked.base / "victim")
    got = linked.run(ASK_PY, "waiting")
    check("a-planted-folder-link-is-refused", got[0] == 2 and not list((linked.base / "victim").iterdir()), got)
    (linked.at / ".flow").unlink()
    (linked.at / ".flow").mkdir()
    (linked.base / "victim/f").write_text("mine")
    (linked.at / ".flow/waiting.json").symlink_to(linked.base / "victim/f")
    got = linked.run(ASK_PY, "waiting")
    check("a-planted-file-link-is-replaced", got[0] == 0 and (linked.base / "victim/f").read_text() == "mine", got)


# ---------------------------------------------------------------------------------- the pictures

def pictures(tmp):
    w = Asker(tmp + "/home", "building")
    pic = png(w.at / "dev-docs/plan/feat-a/after.png", 1170, 2532)
    got = w.run(ASK_PY, "picture", pic)
    check("a-local-picture-has-no-lasting-link", got[0] == 1 and "isn't pushed" in got[2], got)
    commit(w.at, {}, "picture")
    got = w.run(ASK_PY, "picture", pic)
    check("a-link-can't-stand-in-for-the-push", w.run(ASK_PY, "picture", pic, "--link", "https://x.test/a.png")[0] == 1)
    check("a-commit-nobody-pushed-has-none-either", got[0] == 1 and "isn't pushed" in got[2], got)
    w.push()
    sha = git(w.at, "rev-parse", "HEAD")
    link = f"{Asker.REPO}/blob/{sha}/dev-docs/plan/feat-a/after.png"
    got = w.run(ASK_PY, "picture", pic)
    check("a-pushed-one-links-to-its-commit", got == (0, f"1170x2532 · {link}", ""), got)
    ask = {**ONE, "picture": {"file": str(pic), "shows": "the export [new] button"}}
    rc, out, err = w.run(ASK_PY, "render", data=ask)
    m = re.search(r"^!\[the export \(new\) button\]\((\.flow/[^)]+)\)\n\[Full size\]\((.+)\)$", out, re.M)
    check("a-message-shows-it-and-links-it", rc == 0 and m and m.group(2) == link, (out, err))
    if m:
        wide, tall, rows = png_rows(w.at / m.group(1))
        check("the-chat-copy-is-the-top-of-the-original", wide == 1170 and tall < wide and len(rows) == tall
              and rows[0] == b"\1" * wide and rows[-1] == b"\2" * wide and ASK.png(pic)[1] == 2532, (wide, tall))
    check("the-whole-ask-and-picture-fit-above-the-list", out.index("**Waiting on you") > out.index("[Full size]"), out)
    (w.at / "deep").mkdir()
    deep = subprocess.run([sys.executable, str(ASK_PY), "picture", str(pic)], cwd=str(w.at / "deep"), env=w.env, capture_output=True, text=True)
    check("from-a-subfolder-too", deep.returncode == 0 and link in deep.stdout, deep)
    png(pic, 1170, 2532, top=3)
    check("a-picture-changed-since-the-push-is-refused", w.run(ASK_PY, "picture", pic)[0] == 1)

    desk = png(w.at / "dev-docs/plan/feat-a/desk.png", 2560, 1800)
    commit(w.at, {}, "desk")
    w.push()
    out = w.run(ASK_PY, "render", data={**ONE, "picture": {"file": str(desk), "shows": "x"}})[1]
    check("a-landscape-picture-is-shown-as-it-is", "](dev-docs/plan/feat-a/desk.png)" in out, out)
    small = png(w.at / "small.png", 780, 1688)
    got = w.run(ASK_PY, "picture", small)
    check("too-small-is-refused", got[0] == 1 and "780x1688" in got[2] and "don't enlarge" in got[2], got)
    (w.at / "photo.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 5000)
    (w.at / "photo.png").write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 5000)
    for name in ("photo.jpg", "photo.png"):
        got = w.run(ASK_PY, "picture", name)
        check(f"a-jpeg-is-refused:{name}", got[0] == 1 and "not a PNG" in got[2], got)
    broken = png(w.at / "broken.png", 1170, 2532).read_bytes()
    for name, data in (("cut", broken[:80]), ("garbled", broken[:60] + b"\0" * 40 + broken[100:])):
        (w.at / "broken.png").write_bytes(data)
        try:
            said = ASK.cropped(w.at / "broken.png") and "accepted"
        except (ASK.Bad, zlib.error, struct.error):
            said = "refused"
        got = w.run(ASK_PY, "render", data={**ONE, "picture": {"file": "broken.png", "shows": "x"}})
        check(f"a-{name}-picture-is-refused", said == "refused" and got[0] == 1 and "Traceback" not in got[2], (said, got))
    check("a-missing-file-is-refused", w.run(ASK_PY, "picture", "no.png")[0] == 1)

    # Under a profile nothing goes into the code repo.
    page = Asker(tmp + "/page", home=False, profile="https://notion.example/acme")
    pic, up = png(page.base / "after.png", 1170, 2532), "https://notion.example/acme/after.png"
    got = page.run(ASK_PY, "picture", pic)
    check("a-page-profile-needs-the-page's-link", got[0] == 1 and "https://notion.example/acme" in got[2], got)
    check("and-takes-it", page.run(ASK_PY, "picture", pic, "--link", up) == (0, f"1170x2532 · {up}", ""))
    for bad in (Asker.REPO + "/blob/main/after.png", Asker.REPO.upper().replace("HTTPS", "https") + "/x",
                Asker.REPO.replace("//", "//www.") + "/blob/main/a.png", "https://raw.githubusercontent.com/acme/app/main/a.png", "http://x.test/a.png", "file:///a.png", "https://localhost:3000/a.png", "https://127.0.0.1/a.png"):
        check(f"but-not-this-one:{bad}", page.run(ASK_PY, "picture", pic, "--link", bad)[0] == 1, bad)
    inside = png(page.at / "after.png", 1170, 2532)
    commit(page.at, {}, "oops")
    got = page.run(ASK_PY, "picture", inside, "--link", up)
    check("a-picture-committed-to-their-repo-is-refused", got[0] == 1 and "Remove it from the commit" in got[2], got)
    (page.at / "deep").mkdir()
    deep = subprocess.run([sys.executable, str(ASK_PY), "picture", str(inside), "--link", up], cwd=str(page.at / "deep"), env=page.env,
                          capture_output=True, text=True)
    check("and-from-a-subfolder", deep.returncode == 1 and "Remove it from the commit" in deep.stderr, deep)
    for kind in ("folder", "none"):
        far = Path(tmp) / kind / "notes"
        far.mkdir(parents=True)
        o = Asker(f"{tmp}/{kind}", home=False, profile=str(far) if kind == "folder" else "none")
        records = [] if kind == "folder" else ["--records", str(o.base / "r.md")]
        (o.base / "r.md").write_text("Next: building\n")
        rc, out, err = o.run(ASK_PY, "render", *records, data={**ONE, "picture": {"file": str(png(o.base / "a.png", 1170, 2532)), "shows": "x"}})
        check(f"{kind}-profile-says-it-opens-only-here", rc == 0 and ASK.LOCAL_ONLY in out and "Full size" not in out
              and "blob/" not in out and git(o.at, "status", "--porcelain") == "", (out, err))


# ------------------------------------------------------------------------------------ the digest

def digest(w):
    from datetime import datetime, timedelta, timezone
    back = lambda **k: (datetime.now(timezone.utc) - timedelta(**k)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    items = [{"name": "search", "state": "running", "since": back(hours=2, minutes=1)}, {"name": "import", "state": "in merge queue", "since": back(minutes=12, seconds=5),
              "link": Asker.REPO + "/pull/8"}, {"name": "old one", "state": "quiet", "since": back(hours=5, minutes=1)},
             {"name": "export", "state": "waiting on you", "since": back(days=3, minutes=1)}, {"name": "login", "state": "can't tell"}]
    rc, out, err = w.run(ASK_PY, "digest", data={"items": items, "gaps": ["CI: `gh` is signed out"]})
    lines = out.splitlines()
    check("digest-lines", rc == 0 and lines[0] == "**1 waiting on you · 1 in merge queue · 1 can't tell · 1 quiet · 1 running**"
          and lines[2:7] == ["- export · waiting on you 3 d", f"- [import]({Asker.REPO}/pull/8) · in merge queue 12 min",
                             "- login · can't tell", "- old one · quiet 5 h", "- search · running 2 h"]
          and "Couldn't check: CI: `gh` is signed out" in out and ASK.problems(out) == [], (out, err))
    out = w.run(ASK_PY, "digest", data={"items": [{"name": "x", "state": "merged", "since": back(minutes=5, seconds=5)}]})[1]
    check("merged-says-when", "- x · merged 5 min ago" in out, out)
    busy = lambda n: [{"name": f"feature number {i}", "state": "running", "since": back(hours=3)} for i in range(n)]  # noqa: E731
    tall = lambda out: sum(max(1, -(-len(ASK.shown(ln)) // ASK.WIDE)) for ln in out.splitlines())  # noqa: E731
    for n in (12, 26):      # the count and the standing list take lines too
        out = w.run(ASK_PY, "digest", data={"items": busy(n)})[1]
        check(f"{n}-running-fit-one-screen", tall(out) <= ASK.ROWS and ("feature number 3" in out) == (n == 12), out)
    o = Asker(str(w.base / "waits"), "building", "".join(f"Waiting: Sam: {i} is waiting for {'a long decision ' * 12}\n" for i in range(8)))
    out = o.run(ASK_PY, "digest", data={"items": [{"name": f"q{i}", "state": "quiet", "since": back(hours=5)} for i in range(4)] + busy(6)})[1]
    check("long-waits-count-by-the-lines-they-take", tall(out) <= ASK.ROWS and out.count("- q") == 4 and "- 6 running" in out
          and len([ln for ln in out.splitlines() if " is waiting for " in ln]) == 8, (tall(out), out))
    many = busy(40) + items
    out = w.run(ASK_PY, "digest", data={"items": many})[1]
    check("digest-fits-one-screen", tall(out) <= ASK.ROWS and "- 41 running" in out and "- export · waiting on you" in out
          and all(len(ASK.shown(ln)) <= 90 for ln in out.splitlines()), out)
    out = w.run(ASK_PY, "digest", data={"items": [{"name": f"quiet {i}", "state": "quiet", "since": back(hours=5)} for i in range(30)] + busy(9)})[1]
    check("what-may-need-you-is-named-past-one-screen", out.count("- quiet ") == 30 and out.count("· quiet 5 h") == 30 and "- 9 running" in out, out)
    check("digest-empty", "**Nothing is in flight.**" in w.run(ASK_PY, "digest", data={"items": []})[1])
    blind = w.run(ASK_PY, "digest", data={"items": [], "gaps": ["the backend"]})[1]
    check("digest-blind-is-not-empty", "couldn't see" in blind and "Nothing is in flight" not in blind, blind)
    for name, bad in (("no-items", {}), ("another-state", {"items": [{"name": "x", "state": "SILENT"}]}),
                      ("a-worker's-word", {"items": [{"name": "x", "state": "GATE"}]}),
                      ("a-queue-with-no-time", {"items": [{"name": "x", "state": "in merge queue"}]}),
                      ("running-with-no-time", {"items": [{"name": "x", "state": "running"}]}), ("a-bare-list", [{"name": "x"}]),
                      ("a-time-nobody-can-read", {"items": [{"name": "x", "state": "quiet", "since": "yesterday"}]})):
        got = w.run(ASK_PY, "digest", data=bad)
        check(f"digest-refuses-{name}", got[0] == 1 and got[2].startswith("[ask] refused"), got)
    (w.base / "theirs").write_text("mine")
    (w.at / ".flow/digest.json").symlink_to(w.base / "theirs")
    got = w.run(ASK_PY, "path", "digest.json")
    check("path-clears-a-planted-link", got[0] == 0 and got[1].endswith("/.flow/digest.json") and not Path(got[1]).is_symlink()
          and (w.base / "theirs").read_text() == "mine", got)
    check("path-stays-in-its-folder", w.run(ASK_PY, "path", "../x")[0] == 1)


def merged_without_you(w):
    """A seat's next message names each pull request flow merged itself, once, whatever that message is."""
    from datetime import datetime, timedelta, timezone
    back = lambda **k: (datetime.now(timezone.utc) - timedelta(**k)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    gh, said = w.base / "bin/gh", w.base / "merged.json"
    gh.parent.mkdir()
    gh.write_text(f'#!/bin/sh\ncase "$*" in "pr list --state merged --label merged-by-flow "*) cat {said};; *) exit 1;; esac\n', encoding="utf-8")
    gh.chmod(0o755)
    w.env["PATH"] = f"{gh.parent}:{w.env['PATH']}"
    lists = lambda *prs: said.write_text(json.dumps([{"number": n, "url": f"{w.REPO}/pull/{n}", "mergedAt": at} for n, at in prs]), encoding="utf-8")  # noqa: E731
    ask = lambda *more: w.run(ASK_PY, "digest", *more, data={"items": []})[1]  # noqa: E731
    lists((7, back(minutes=5)))
    check("a-repo-that-didn't-ask-for-it-hears-nothing", "Merged without you" not in ask("--all"))
    commit(w.at, {"flow.config.json": '{"selfMerge": "docs-only"}\n'}, "settings")
    check("only-a-seat-says-it", "Merged without you" not in ask())
    out = ask("--all")
    check("the-digest-names-it", out.endswith(f"Merged without you: [#7]({w.REPO}/pull/7), docs-only.") and ASK.problems(out) == [], out)
    check("once", "Merged without you" not in ask("--all"))
    # It has its notes now, so a quiet week hides nothing.
    lists((7, back(minutes=9)), (9, back(minutes=1)), (8, back(days=6)))
    rc, out, err = w.run(ASK_PY, "render", "--all", data=ONE)
    check("any-other-message-names-the-new-ones", rc == 0 and out.endswith(f"Merged without you: [#8]({w.REPO}/pull/8), [#9]({w.REPO}/pull/9), docs-only."), (out, err))
    check("and-they-are-said-once-too", "Merged without you" not in ask("--all"))
    said.write_text("sign in")
    check("not-knowing-isn't-none", "Merged without you: not checked" in ask("--all"))
    lists((10, back(minutes=1)))
    check("and-loses-nothing", "[#10]" in ask("--all"))
    # A new seat has none. It starts two days back, and what was older stays old news.
    (w.at / ".flow/waiting.json").unlink()
    lists((11, back(hours=30)), (3, back(days=4)))
    out = ask("--all")
    check("a-new-seat-starts-two-days-back", "[#11]" in out and "[#3]" not in out, out)
    check("and-what-was-older-stays-old", "Merged without you" not in ask("--all"))
    (w.at / ".flow/waiting.json").unlink()
    said.write_text("sign in")
    ask("--all")
    lists((12, back(minutes=1)), (3, back(days=4)))
    out = ask("--all")
    check("a-first-look-that-failed-isn't-a-note", "[#12]" in out and "[#3]" not in out, out)


def main():
    sites()
    with tempfile.TemporaryDirectory() as t:
        w = Asker(t + "/one")
        the_shape(w)
        whose_it_is(w)
        emitters(w)
        digest(w)
        standing(t + "/list")
        merged_without_you(Asker(t + "/alone"))
        pictures(t + "/pics")
    for f in failures:
        print(f"[ask-evals] FAIL {f}")
    print(f"[ask-evals] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
