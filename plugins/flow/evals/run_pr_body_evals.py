#!/usr/bin/env python3
"""The PR body and ship's hand-off (`skills/ship/lib/pr-body.py`): the decision first, one fold for the rest, and nothing
that says "safe to merge" before the facts do. Every reader of a PR body still finds what it looks for.

Run on what the script prints, in throwaway repos, with a stand-in `gh`. Nothing reaches GitHub.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils import Asker, OpenItems, commit, git, load, png

FLOW = Path(__file__).resolve().parent.parent
SHIP = FLOW / "skills/ship"
DRIVER = FLOW / "evals/ship_with.py"
PR = Asker.REPO + "/pull/7"
ASK = load(FLOW / "skills/flow/lib/ask.py")
failures, checks = [], []


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


class Ship(Asker):
    """A docs-only branch, whose review is clean because no lens has anything to read."""

    def __init__(self, tmp, changed=None, **kw):
        super().__init__(tmp, **kw)
        commit(self.at, changed or {"docs/guide.md": "hello\n"}, "change")
        self.push()
        self.items = OpenItems(self.at)
        self.gh("true")
        self.detail = self.base / "detail.md"
        self.detail.write_text("## Summary\n\nExports open offline.\n\n### Net lines\n\n-40\n", encoding="utf-8")
        self.input = {"title": "Exports open offline", "what": "exports open offline", "because": "the review is clean and the checks pass", "confidence": "high",
                      "scope": "docs-only", "detail": str(self.detail), "skipped": "only documentation changed",
                      "verify": "Open the guide."}

    def gh(self, private):
        """A stand-in `gh`: it knows whether the repo is private and nothing else."""
        fake = self.base / "bin/gh"
        fake.parent.mkdir(exist_ok=True)
        fake.write_text('#!/bin/sh\n[ "$1 $2" = "repo view" ] && echo \'{"nameWithOwner":"acme/app","isPrivate":%s}\' && exit 0\nexit 1\n'
                        % private)
        fake.chmod(0o755)
        self.env["PATH"] = f"{fake.parent}:{os.environ['PATH']}"

    def say(self, cmd, *args, ci="pass", pr=PR, **changes):
        """(exit code, what it wrote or said)"""
        (self.at / ".flow").mkdir(exist_ok=True)
        (self.at / ".flow/pr.json").write_text(json.dumps({k: v for k, v in {**self.input, **changes}.items() if v is not None}))
        rc, out, err = self.run(DRIVER, cmd, "--ci", ci, *(["--pr", pr] if pr else []), *args)
        return rc, out + err

    def open(self, kind, needs, finding, fix=None):
        self.items.add(kind, needs, finding, fix or "")

    def fresh(self):
        self.items.fresh()


def before_fold(body):
    return body.split("<details>")[0]


STEPS = """## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| build | tests | pass | abc1234 | 40 of 40 <b> |
| review | coverage | fail | abc1234 | 2 gaps \\| <!-- one open |
"""


def ready(w):
    w.fresh()
    record = w.at / "dev-docs/plan/feat-a.md"
    commit(w.at, {"dev-docs/plan/feat-a.md": record.read_text(encoding="utf-8").replace("## Steps\n", STEPS)}, "steps")
    w.push()
    rc, body = w.say("body")
    top = before_fold(body)
    for row in ("| build | tests | pass | 40 of 40 &lt;b> |", "| review | coverage | fail | 2 gaps \\| &lt;!-- one open |"):
        check(f"the-record's-row-is-there: {row[:28]}", row in body, body)
    check("ready-opens-with-the-decision", rc == 0 and body.startswith("## What you need to decide\n\n**Nothing, safe to merge.** I recommend merging (high), "
          f"because the review is clean and the checks pass. Merge it here: [#7]({PR})."), body[:400])
    check("ready-has-one-fold", body.count("<details>") == body.count("</details>") == 1 and "\n<summary>Review clean · CI green · docs-only</summary>\n" in body
          and body.endswith("\n</details>\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"), body)
    check("ready-top-is-short", len(top.strip().splitlines()) <= 4 and "Exports open offline" not in top, top)
    fold = body.split("<details>")[1]
    odd = "| build | types | fail | abc1234 | grep a|b <!-- found 2 |"
    for name, steps in (("among-others", STEPS + odd), ("alone", STEPS.split("| build")[0] + odd)):
        copy = w.base / "record.md"
        copy.write_text(record.read_text(encoding="utf-8").split("## Steps")[0] + steps + "\n", encoding="utf-8")
        shown = w.say("body", "--record", copy)[1]
        check(f"a-row-that-can't-be-read-is-shown-as-written-{name}", "can't be read as rows" in shown and "grep a|b" in shown and "| fail |" in shown
              and "<!-- found" not in shown.replace("`" + odd + "`", "") and "No feature record with a step table" not in shown
              and ("| review | coverage |" in shown) == (name == "among-others"), shown)
    check("and-nothing-is-said-of-a-table-that-reads", "can't be read as rows" not in body, body)
    for part in ("## Summary", "### Net lines", "## Test plan", "- [ ] Open the guide.", "## Flow run", "| Flow version that ran this pipeline |"):
        check(f"the-fold-has-{part}", part in fold, fold)
    check("ready-has-no-not-ready-block", "NOT READY" not in body, body)
    rc, out = w.say("message")
    check("handoff-asks-for-the-merge", rc == 0 and out.startswith("**Ready to merge: exports open offline.** I recommend merging (high)")
          and ASK.problems(out) == [], out)
    rc, out = w.say("message", to="[w:x] DONE")
    check("handoff-to-another-chat", rc == 0 and out.startswith("[w:x] DONE\n"), out)
    rc, out = w.say("body", ask="Turn it on for everybody?", recommend="turning it on for a tenth first", answer='Reply "yes" to accept.', yours="risk",
                    notes=["Old exports still open."])
    rc, said = w.say("message", ask="Turn it on for everybody?", recommend="turning it on for a tenth first", answer='Reply "yes" to accept.', yours="risk",
                     notes=["One.", "Two.", "Three."])
    check("a-message-with-room-names-every-note", rc == 0 and all(f"- {n}" in said for n in ("One.", "Two.", "Three.")) and "more to know" not in said, said)
    check("a-choice-of-theirs-comes-first", rc == 0 and before_fold(out).count("**") == 2 and "Turn it on for everybody?" in out.splitlines()[2]
          and "- Old exports still open." in before_fold(out) and "Also worth knowing" not in out, out[:500])
    # A merge the agent isn't sure of goes out only with what the person can add to it.
    rc, out = w.say("body", confidence="medium", because="nobody has opened a real export")
    check("an-unsure-merge-comes-back", rc == 1 and "take that step first" in out and "write your own `ask`" in out, out[:500])
    rc, out = w.say("body", confidence="medium", because="nobody has opened a real export", ask="Merge the offline export?", recommend="merging",
                    only_you="have a file from the old app")
    check("and-goes-out-with-their-part", rc == 0 and "Only you have a file from the old app. Merge it here: [#7](" in out, out[:500])


def not_safe(w):
    """The words come from the facts, whatever the input says."""
    w.fresh()
    # Ship renders twice: while the checks run, and again once they pass. A new push goes back to the first.
    for ci, safe in (("ci-pending", False), ("pass", True), ("ci-pending", False)):
        check(f"rendered-again-with-{ci}", ("**Nothing, safe to merge.**" in w.say("body", ci=ci)[1]) == safe)
    for ci, words in (("ci-pending", "still running"), ("ci-failing", "failing"), ("ci-unknown", "confirm")):
        for cmd in ("body", "message"):
            rc, out = w.say(cmd, ci=ci)
            check(f"{cmd}-with-{ci}", rc == 0 and "safe to merge" not in out.lower() and "Ready to merge" not in out and words in out
                  and "Merge it here" not in out, out[:600])
    choice = {"ask": "Go ahead with the cache?", "recommend": "going ahead", "yours": "risk"}
    rc, out = w.say("body", ci="ci-unknown", **choice)
    check("their-choice-is-still-asked", rc == 0 and "\n2. **Go ahead with the cache?** I recommend going ahead (high)" in before_fold(out)
          and "Merge it here" not in out, out[:700])
    check("and-counted-in-the-handoff", "1 more after this one" in w.say("message", ci="ci-unknown", **choice)[1])
    rc, out = w.say("body", ask="It is safe to merge.", recommend="merging")
    check("the-agent-can't-write-the-words", rc == 1 and "Only this script" in out and w.say("message", ask="Ready to merge: x.")[0] == 1, out)
    for field, words in (("recommend", "merging, it is safe to merge"), ("because", "it is good to ship"), ("notes", ["Ready to land"]),
                         ("only_you", "can confirm this is safe to merge"),
                         ("because", "it is safe\nto  merge"), ("verify", "Nothing to do: ready **to** merge.")):
        for ci in ("ci-failing", "pass"):
            rc, out = w.say("body", ci=ci, **{**choice, field: words})
            check(f"nor-in-{field}-with-{ci}", rc == 1 and f"`{field}`" in out, out[:300])
    before = w.detail.read_text(encoding="utf-8")
    for words, code in (("It is safe\nto merge.", 1), ('It refuses to say "safe to merge", or `ready to merge`.', 0),
                        ("This marks orders ready to ship. It is not ready to merge until Kim signs.", 0),
                        ("This isn't ready to merge.", 0), ("It is good to merge.", 1), ("It is safe to land.", 1)):
        w.detail.write_text("## Summary\n\n" + words + "\n", encoding="utf-8")
        rc, out = w.say("body", ci="ci-failing")
        check(f"nor-in-detail-unless-quoted-{code}", rc == code and (rc == 0 or "`detail`" in out), out[:300])
    w.detail.write_text(before, encoding="utf-8")
    w.open("coverage", "declare + fence", "the retry has no criterion", "add one: a failed save is retried once")
    w.open("security", "secret rotation", "a key is in the history")
    rc, out = w.say("body")
    top = before_fold(out)
    check("a-draft-asks-instead", rc == 0 and "safe to merge" not in out.lower() and "This is a draft, not ready to merge." in top
          and re.search(r"^1\. \*\*the retry has no criterion\.\*\* I recommend this: add one", top, re.M) and "\n2. **a key is in the history.**" in top
          and "<summary>Not ready: 2 open · Review clean · CI green · docs-only</summary>" in out, out[:1200])
    check("a-draft's-asks-keep-the-shape", len(ASK.asks_in(top)) == 2 and not any(ASK.line_problems(a) for a in ASK.asks_in(top)), top)
    live = w.base / "draft-live.md"
    live.write_text(out, encoding="utf-8")
    rc, said = w.say("message", "--pr-body", live)
    check("a-draft's-handoff-asks-the-first", rc == 0 and ASK.problems(said) == [] and "the retry has no criterion" in said
          and "a key is in" not in said and "1 more after this one, listed in the pull request" in said and "stays a draft" in said, said)
    # What the agent wants known is said once: on top when nothing is open, and else below, where a phone still opens on the question.
    told = {"notes": ["Old exports still open.", "The guide is new."]}
    rc, out = w.say("body", **told)
    check("notes-go-under-a-draft's-questions", rc == 0 and "Old exports" not in before_fold(out) and out.count("Old exports still open.") == 1
          and "\n## Also worth knowing\n\n- Old exports still open.\n- The guide is new.\n" in out, out[:1500])
    rc, said = w.say("message", "--pr-body", live, **told)
    check("and-all-of-them-fit-or-are-counted", rc == 0 and ASK.problems(said) == [] and "stays a draft" in said and "1 more after this one" in said
          and "- 2 more to know, in the pull request" in said and "Old exports" not in said, said)
    pic = {"picture": {"file": str(png(w.at / "dev-docs/plan/feat-a/after.png", 1170, 2532)), "shows": "the new button"}}
    commit(w.at, {}, "picture")
    w.push()
    top = before_fold(w.say("body", **pic)[1])
    check("a-picture-comes-before-several-questions", 0 < top.find("after.png") < top.find("1. **"), top)
    # `Next` can be about something else than what this message asks. Then it has to be on the list.
    w.record("waiting for Kim: sign off the legal text")
    rc, said = w.say("message", "--pr-body", live)
    check("a-Next-line-about-something-else-is-listed", rc == 0 and "- sign off the legal text" in said and "only the question above" not in said, said)
    w.fresh()
    said = w.say("message", "--pr-body", live)[1]
    check("and-the-merge-is-asked-once", said.startswith("**Ready to merge") and said.endswith("only the question above."), said)
    return out


def spike(w):
    """A spike asks its own question first, whatever the checks say, and is a draft only when a check failed."""
    w.fresh()
    q = {"scope": None, "ask": "Go ahead with the cache?", "recommend": "going ahead", "yours": "risk", "answer": 'Reply "yes" to accept.'}
    for ci, words in (("pass", None), ("ci-pending", "still running"), ("ci-failing", "failing"), ("ci-unknown", "confirm")):
        rc, out = w.say("body", "--spike", ci=ci, **q)
        top = before_fold(out)
        check(f"a-spike's-body-with-{ci}", rc == 0 and ASK.asks_in(top)[0].startswith("**Go ahead with the cache?**") and " · spike</summary>" in out
              and "NOT READY" not in out and ("This is a draft" in top) == (ci == "ci-failing") and (words is None or words in top)
              and "safe to merge" not in out.lower(), out[:700])
        rc, out = w.say("message", "--spike", ci=ci, **q)
        check(f"a-spike's-handoff-with-{ci}", rc == 0 and ASK.problems(out) == [] and ASK.asks_in(out)[0].startswith("**Go ahead with the cache?**")
              and (words is None or f"- " in out and words in out), out)
    check("a-spike-with-no-question-is-refused", w.say("body", "--spike")[0] == 1)
    check("a-feature-can't-call-itself-one", w.say("body", scope="spike")[0] == 1)


def refused(w):
    w.fresh()
    long = "## Summary\n\nx\n\n"
    for name, text in (("no-summary", "It works.\n"), ("its-own-test-plan", long + "## Test plan\n- [x] all of it\n"),
                       ("its-own-table", long + "## Flow run\n"), ("a-comment", long + "<!-- hide\n"), ("an-open-fence", long + "```sh\nls\n"),
                       ("a-forged-block", long + "🚫 NOT READY TO MERGE\n")):
        w.detail.write_text(text, encoding="utf-8")
        rc, out = w.say("body")
        check(f"refused-detail-{name}", rc == 1, out[:200])
    w.detail.write_text(long + "A `<details>` tag and </details><details><summary>x\n", encoding="utf-8")
    rc, out = w.say("body")
    check("a-tag-can't-open-another-fold", rc == 0 and out.count("<details>") == 1 and out.count("</details>") == 1, out)
    for name, change in (("another-scope", {"scope": "huge"}), ("no-reason", {"because": None}), ("no-words-for-it", {"what": None}),
                         ("no-way-to-check-it", {"verify": None}), ("a-list-of-notes-too-long", {"notes": list("abcd")})):
        rc, out = w.say("message" if name == "no-words-for-it" else "body", **change)
        check(f"refused-{name}", rc == 1, out[:200])
    check("no-link-no-merge", w.say("body", pr=None)[0] == 1)


def unreviewed(tmp):
    """Code nobody read is never safe to merge, whoever says so. What a reader found can be answered, and then it is."""
    w = Ship(tmp, {"src/app.py": "a = 2\n", "flow.config.json": '{"platform": "library"}\n'})
    w.fresh()
    review, live = FLOW / "skills/review/lib/review.py", w.base / "answered.md"
    body = load(SHIP / "lib/pr-body.py")
    half = body.Facts(None, {"url": PR, "body": ""}, "pass", "", False, {"residual": [], "waived": []},
                      subprocess.CompletedProcess([], 3, "REVIEW of x at y: 1 to fix\n", ""), False)
    try:
        said = body.body(w.input, half)
    except body.Bad as exc:
        said = str(exc)
    check("a-review-that-isn't-done-is-never-safe-even-with-nothing-listed", "can't say it is safe to merge" in said, said)

    def file_and_answer():
        """The person says "ship" to everything the review has open."""
        w.run(review, "verdict", "--list", w.base / "open.json")
        filed = [(kind, finding) for kind, _, finding, _ in json.loads((w.base / "open.json").read_text(encoding="utf-8"))]
        before = w.say("body")[1]
        for kind, finding in filed:
            w.items.waive(kind, finding)
        return [kind for kind, _ in filed], before, w.say("body"), w.say("message")

    kinds, before, (rc, out), (handed, said) = file_and_answer()
    first = ASK.asks_in(said)
    check("nobody-read-it", kinds == ["unread", "unread"], kinds)
    for name, text in (("the-body", before_fold(out)), ("the-handoff", said)):
        check(f"{name}-asks-that-first", ASK.asks_in(text)[0].startswith("**Merge this without a second reader?** I recommend getting one first (high)")
              and "correctness, security" in ASK.asks_in(text)[0] and 'Reply "merge anyway"' in text and '"ship"' not in ASK.asks_in(text)[0], text)
    check("no-answer-makes-unread-code-safe", rc == handed == 0 and len(first) == 1 and "This is a draft" in out and "stays a draft" in said
          and not any(w in (out + said).lower() for w in ("nothing, safe to merge", "ready to merge:", "review clean", "answered by you")), out[:600])
    # The loop page shows the same question, and says what follows the reply.
    page = (FLOW / "skills/flow/SKILL.md").read_text(encoding="utf-8")
    asked = first[0].split("fresh for: ")[0]
    check("the-loop-page-shows-that-ask", asked in page and first[0].split(". Reply ")[1] in page and 'On "merge anyway", quote it under Decisions' in page
          and "they mark it ready and merge it themselves" in page, first)

    # Now two readers read it, and one has a question.
    w.run(review, "pick")
    for lens, report in (("security", "result: clean\nread: src/app.py\n"),
                         ("correctness", "result: findings\nread: src/app.py\n- QUESTION · src/app.py:1 · is 2 right? needs: design decision · yes, medium\n")):
        job = next(w.at.glob(f".flow/review/*/{lens}.job.md")).read_text(encoding="utf-8")
        Path(re.search(r"^Write `([^`]+)`", job, re.M).group(1)).write_text(report, encoding="utf-8")
    kinds, before, (rc, out), handed = file_and_answer()
    check("one-question-is-a-draft", kinds == ["review"] and "This is a draft" in before and 'or "ship"' in before_fold(before), (kinds, before[:500]))
    live.write_text(out, encoding="utf-8")
    check("answered-everywhere-is-ready", rc == 0 and "Nothing, safe to merge" in out and "1 waived by you" in out and "Review clean" not in out
          and "answered by you" in out and handed[0] == 0, out[:700])
    # The answer was about that code. Docs don't undo it, and code nobody has read does.
    for name, change, safe in (("a-docs-commit", {"docs/more.md": "x\n"}, True), ("new-code", {"src/app.py": "a = 3\n"}, False)):
        commit(w.at, change, name)
        w.push()
        w.items.state.unlink() if w.items.state.exists() else None      # another machine: only the pull request knows what was answered
        rc, out = w.say("body", "--pr-body", live)
        handed = w.say("message", "--pr-body", live)
        check(f"answers-after-{name}", ("safe to merge.**" in out) == safe and ("Ready to merge" in handed[1]) == safe, (out[:500], handed))
    kinds, before, (rc, out), handed = file_and_answer()
    check("and-that-is-unread-again", "unread" in kinds and "This is a draft" in out and "Nothing, safe" not in out, (kinds, out[:500]))


def readers(w, draft):
    """Everything that reads a PR body today, on a body in this layout."""
    w.fresh()
    body = w.say("body")[1]
    files = {}
    for name, text in (("ready", body), ("draft", draft)):
        files[name] = w.base / f"{name}.md"
        files[name].write_text(text, encoding="utf-8")
    check("no-step-table-is-said", "No feature record with a step table was found" in body, body)
    check("one-fold", body.count("<details>") == 1, body)
    cohere = load(SHIP / "lib/pr-coherence.py")
    check("pr-coherence", [bool(cohere.contradiction(*x)) for x in ((body, False), (draft, True), (draft, False))] == [False, False, True])
    check("test-plan-provenance", cohere.forged_test_plan(body, True) == "", cohere.forged_test_plan(body, True))
    check("a-box-ticked-by-hand-is-caught", "changed by hand" in cohere.forged_test_plan(body.replace("- [ ] Open", "- [x] Open")))
    drift = FLOW.parents[1] / "dev-docs/check-flow-drift.py"
    if drift.is_file():     # this repo's own CI check, not shipped
        row = load(drift).ROW.search(body)
        check("ci-drift-check-finds-the-row", bool(row) and row.group(1).strip() != "", body)
    # The waiver a person gave is read back out of the body, on a machine that never saw it given.
    w.open("coverage", "declare + fence", "the retry has no criterion", "add one")
    w.items.waive("coverage", "the retry has no criterion")
    rc, waived = w.say("body")
    check("a-waived-item-is-ready", rc == 0 and "safe to merge" in waived and "1 waived by you" in waived and "## Waived at ship" in waived, waived[:700])
    w.items.state.unlink()
    alone = w.say("body")
    check("the-same-item-alone-is-a-draft", alone[0] == 0 and "This is a draft" in alone[1], alone)
    live = w.base / "live.md"
    live.write_text(waived, encoding="utf-8")
    w.items.state.unlink()
    rc, again = w.say("body", "--pr-body", live)
    check("the-body-carries-the-waiver", rc == 0 and "1 waived by you" in again and "This is a draft" not in again, again[:700])
    rc, said = w.say("message", "--pr-body", live)
    check("so-does-the-handoff", rc == 0 and said.startswith("**Ready to merge: ") and "retry" not in said, said)
    # A finding can quote a tag. It is shown, it hides nothing, and an answer to it still counts when read back.
    w.fresh()
    quoted = "the page prints <!-- token and <details> to visitors, from flow_verify_pr_write and head_sha_short_of_the_branch"
    w.open("coverage", "declare + fence", quoted, "escape <summary> in flow_assert_pr_coherent, flow_fetch_pr_state and head_sha_short")
    rc, out = w.say("body")
    check("a-finding-with-a-tag-is-asked", rc == 0 and "This is a draft" in out and "&lt;!-- token" in before_fold(out)
          and out.split("<details>\n<summary>")[1].count("<details>") == 0 and "- [coverage] the page prints &lt;!-- token" in out, out[:900])
    check("and-handed-over", w.say("message")[0] == 0)
    w.items.waive("coverage", quoted)
    rc, waived = w.say("body")
    fold = waived.split("## Waived at ship")[1]
    check("a-waived-tag-hides-nothing", "&lt;!-- token and &lt;details>" in fold.splitlines()[1], fold[:300])
    live.write_text(waived, encoding="utf-8")
    w.items.state.unlink()
    rc, again = w.say("body", "--pr-body", live)
    check("and-its-answer-is-read-back", rc == 0 and "This is a draft" not in again, again[:500])


def pictures(tmp):
    w = Ship(tmp + "/home")
    w.fresh()
    pic = png(w.at / "dev-docs/plan/feat-a/after.png", 1170, 2532)
    commit(w.at, {}, "picture")
    w.push()
    shown = {"picture": {"file": str(pic), "shows": 'the "export" button <b>'}}
    link = f"{Asker.REPO}/blob/{git(w.at, 'rev-parse', 'HEAD')}/dev-docs/plan/feat-a/after.png"
    raw = link.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    w.gh("false")
    top = before_fold(w.say("body", **shown)[1])
    check("it-comes-after-one-question", 0 < top.find("**Nothing, safe to merge.**") < top.find("<img"), top)
    check("a-public-repo-shows-the-picture", f'<a href="{link}"><img src="{raw}" alt="the &quot;export&quot; button &lt;b&gt;" height="160"></a>' in top, top)
    for private in ("true", "null"):
        w.gh(private)
        top = before_fold(w.say("body", **shown)[1])
        check(f"any-other-repo-links-it-{private}", "<img" not in top and f"]({link})" in top, top)
    # `gh repo view` ignores GH_REPO, so the repo is named to it. Here only the named one is public.
    fake = w.base / "bin/gh"
    fake.write_text('#!/bin/sh\n[ "$3" = acme/app ] && P=false || P=true\necho "{\\"nameWithOwner\\":\\"acme/app\\",\\"isPrivate\\":$P}"\n')
    for repo, seen in (("acme/app", True), ("", False)):
        w.env["GH_REPO"] = repo
        top = before_fold(w.say("body", **shown)[1])
        check(f"it-asks-about-the-repo-ship-uses-{repo or 'unset'}", ("<img" in top) is seen, top)
    del w.env["GH_REPO"]
    w.gh("null")
    out = w.say("message", **shown)[1]
    (w.at / ".flow/verify-report.html").write_text("<p>walkthrough</p>")
    whole = w.say("body", **shown)[1]
    check("the-local-walkthrough-isn't-named", "verify-report" not in whole and "file://" not in whole and "after.png" in whole, whole)
    check("the-handoff-shows-it", ASK.problems(out) == [] and f"[Full size]({link})" in out and "![the \"export\" button &lt;b>](.flow/chat-" in out, out)
    # What `ship.py check` says is missing, on a change that is visual.
    def owed(o, frames=1, record=None, **changes):
        o.say("body", **changes)
        (o.at / ".flow/verify-findings.json").write_text(json.dumps({"overall_verdict": "PASS", "metadata": {
            "visual_significant": True, "branch": "feat/a", "head_sha_short": git(o.at, "rev-parse", "--short", "HEAD")},
            "criteria": [{"observations": [{"type": "screenshot"}] * frames}]}))
        rc, out, err = o.run(SHIP / "lib/ship.py", "check", *(["--record", record] if record else []))
        assert rc in (0, 3), err
        return "\n".join(re.findall(r"^- visual-deliverable-.*\n.*", out, re.M))

    said = owed(w, **shown)
    check("nothing-owed-with-both", said == "", said)
    said = owed(w, frames=0, **shown)
    check("a-walkthrough-is-owed", "walkthrough of this code, with" in said and "a picture to" not in said, said)
    loose = png(w.at / "docs/after.png", 1170, 2532)
    commit(w.at, {}, "loose")
    w.push()
    said = owed(w, picture={"file": str(loose), "shows": "x"})
    check("a-picture-away-from-the-record-is-refused", "a picture to decide on (" in said and "dev-docs/plan/feat-a/" in said, said)
    said = owed(w)
    check("a-picture-is-owed", "make what is missing: a picture to decide on" in said, said)
    # A profile can keep flow's text out of the PR. Then the message names what the PR doesn't.
    base = Path(tmp) / "kept-out"
    base.mkdir()
    o = Ship(str(base), home=False, profile="none")
    o.fresh()
    o.open("coverage", "declare + fence", "the retry has no criterion", "add one")
    o.open("coverage", "declare + fence", "the cache has none either", "add one")
    o.open("security", "secret rotation", "a live key is in the history")
    copy, live = o.base / "r.md", o.base / "live.md"
    copy.write_text("Next: building\n", encoding="utf-8")
    live.write_text("Exports open offline.\n", encoding="utf-8")
    rc, said = o.say("message", "--record", copy, "--pr-body", live)
    check("nothing-open-is-left-out", rc == 0 and ASK.problems(said) == [] and "- the retry has no criterion.\n- the cache has none either." in said and "- a live key is in the history." in said
          and "listed in the pull request" not in said and "3 more after this one, in the list below" in said, said)
    for kind, docs, link in (("page", "https://notion.example/acme", "https://notion.example/acme/a.png"), ("folder", None, None), ("none", "none", None)):
        base = Path(tmp) / kind
        (base / "notes").mkdir(parents=True)
        o = Ship(str(base), home=False, profile=docs or str(base / "notes"))
        pic = {"file": str(png(o.base / "a.png", 1170, 2532)), "shows": "x"}
        o.fresh()
        copy = o.base / "r.md"
        copy.write_text("# x\n\nNext: building\n", encoding="utf-8")
        said = owed(o, record=copy, picture={**pic, **({"link": link} if link else {})})
        check(f"{kind}-nothing-owed-with-one", said == "", said)
        said = owed(o, record=copy, picture=pic if kind == "page" else None)
        check(f"{kind}-owed-without", "a picture to decide on" in said, said)
        check(f"{kind}-nothing-committed", git(o.at, "status", "--porcelain") == "", git(o.at, "status", "--porcelain"))


def escaping():
    """`md_safe`: escape in text, contain in code, and never cut an escape in half."""
    sys.path.insert(0, str(SHIP / "lib"))
    import md_safe
    nasty = "frames/[a]_b*c<!--x-->.png"
    text, code = md_safe.inline(nasty), md_safe.code_span(md_safe.one_line(nasty))
    check("text-is-escaped", "\\[" in text and re.search(r"(?<!\\)<", text) is None, text)
    check("code-is-contained", "\\" not in code and code[0] == code[-1] == "`", code)
    cut = md_safe.inline("[" * 300, 50)
    check("a-cut-leaves-no-loose-escape", cut.startswith("\\[") and not cut.endswith("\\") and len(cut) <= 100, cut)
    check("plain-text-stays-at-the-limit", len(md_safe.inline("y" * 300, 50)) <= 50)


# Everything this renderer replaced. `doctor`'s one line is the setup worker's to change.
GONE = re.compile(r"capture_frames|preview_backend|serve-preview|insert-visual-history|visual-history|artifact-handoff|visualHistoryPath|"
                  r"captureBackend|chatImagePath|previewBackend|FLOW_CAPTURED_FRAMES|pr-frames|\{\{rendered by|\{\{provenance")


def nothing_left():
    seen, hits = 0, []
    for p in sorted(FLOW.rglob("*")):
        if p.is_file() and p.suffix in (".md", ".py", ".sh", ".json") and "evals" not in p.relative_to(FLOW).parts:
            seen += 1
            hits += [f"{p.relative_to(FLOW)}: {ln.strip()[:120]}" for ln in p.read_text(encoding="utf-8").splitlines() if GONE.search(ln)
                     and not ln.startswith("Not checked on purpose:")]
    check("the-search-looked", seen > 80 and GONE.search('"captureBackend": {') and GONE.search("lib/insert-visual-history.py"), seen)
    check("nothing-names-what-was-deleted", not hits, "\n  " + "\n  ".join(hits))


def drafts(t):
    readers(Ship(t + "/readers"), not_safe(Ship(t + "/not-safe")))


def main():
    escaping()
    nothing_left()
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor() as pool:
        for job in [pool.submit(part, Ship(f"{t}/{part.__name__}")) for part in (ready, spike, refused)] + [
                pool.submit(drafts, t), pool.submit(unreviewed, t + "/code"), pool.submit(pictures, t + "/pics")]:
            job.result()
    for f in failures:
        print(f"[pr-body-evals] FAIL {f}")
    print(f"[pr-body-evals] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
