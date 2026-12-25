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

from eval_utils import Asker, commit, git, load, png, rest_from

FLOW = Path(__file__).resolve().parent.parent
SHIP = FLOW / "skills/ship"
BODY = SHIP / "lib/pr-body.py"
TRIAGE = SHIP / "lib/manifest-triage.py"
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
        self.gh("true")
        self.detail = self.base / "detail.md"
        self.detail.write_text("## Summary\n\nExports open offline.\n\n### Net lines\n\n-40\n", encoding="utf-8")
        self.input = {"what": "exports open offline", "because": "the review is clean and the checks pass", "confidence": "high",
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
        rc, path, err = self.run(BODY, "path")
        assert rc == 0, err
        Path(path).write_text(json.dumps({k: v for k, v in {**self.input, **changes}.items() if v is not None}))
        if cmd == "picture":
            rc, out, err = self.run(BODY, cmd)
            return rc, out + err
        rc, out, err = self.run(BODY, cmd, "--ci", ci, *(["--pr", pr] if pr else []), *args)
        return rc, Path(out).read_text(encoding="utf-8") if cmd == "body" and rc == 0 else out + err

    def open(self, kind, needs, finding, fix=None):
        for name, text in (("f.txt", finding), ("r.txt", fix)):
            (self.at / ".flow").mkdir(exist_ok=True)
            if text:
                (self.at / ".flow" / name).write_text(text, encoding="utf-8")
        got = self.run(TRIAGE, "add-entry", "--kind", kind, "--needs", needs, "--finding-file", self.at / ".flow/f.txt",
                       *(["--resolution-file", self.at / ".flow/r.txt"] if fix else []))
        path = Path(self.run(TRIAGE, "manifest-path", "--branch", "feat/a")[1])
        with path.open("a", encoding="utf-8") as f:
            f.write(got[1] + "\n")
        assert got[0] == 0, got

    def fresh(self):
        assert self.run(TRIAGE, "init-run", "--branch", "feat/a")[0] == 0
        assert self.run(TRIAGE, "init-state", "--branch", "feat/a")[0] == 0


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
          and body.endswith("\n</details>\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"), body)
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
    rc, out = w.say("handoff")
    check("handoff-asks-for-the-merge", rc == 0 and out.startswith("**Ready to merge: exports open offline.** I recommend merging (high)")
          and ASK.problems(out) == [], out)
    rc, out = w.say("handoff", to="[w:x] DONE")
    check("handoff-to-another-chat", rc == 0 and out.startswith("[w:x] DONE\n"), out)
    rc, out = w.say("body", ask="Turn it on for everybody?", recommend="turning it on for a tenth first", answer='Reply "yes" to accept.',
                    notes=["Old exports still open."])
    check("a-choice-of-theirs-comes-first", rc == 0 and before_fold(out).count("**") == 2 and "Turn it on for everybody?" in out.splitlines()[2]
          and "- Old exports still open." in before_fold(out), out[:500])


def not_safe(w):
    """The words come from the facts, whatever the input says."""
    w.fresh()
    # Ship renders twice: while the checks run, and again once they pass. A new push goes back to the first.
    for ci, safe in (("ci-pending", False), ("pass", True), ("ci-pending", False)):
        check(f"rendered-again-with-{ci}", ("**Nothing, safe to merge.**" in w.say("body", ci=ci)[1]) == safe)
    ship = (SHIP / "SKILL.md").read_text(encoding="utf-8")
    check("ship-renders-both-times", "render the body again with §7a.6's block, `CI=pass`" in ship and "`CI=ci-pending` and `PR` set" in ship)
    for ci, words in (("ci-pending", "still running"), ("ci-failing", "failing"), ("ci-unknown", "confirm")):
        for cmd in ("body", "handoff"):
            rc, out = w.say(cmd, ci=ci)
            check(f"{cmd}-with-{ci}", rc == 0 and "safe to merge" not in out.lower() and "Ready to merge" not in out and words in out
                  and "Merge it here" not in out, out[:600])
    choice = {"ask": "Go ahead with the cache?", "recommend": "going ahead"}
    rc, out = w.say("body", ci="ci-unknown", **choice)
    check("their-choice-is-still-asked", rc == 0 and "\n2. **Go ahead with the cache?** I recommend going ahead (high)" in before_fold(out)
          and "Merge it here" not in out, out[:700])
    check("and-counted-in-the-handoff", "1 more after this one" in w.say("handoff", ci="ci-unknown", **choice)[1])
    rc, out = w.say("body", ask="It is safe to merge.", recommend="merging")
    check("the-agent-can't-write-the-words", rc == 1 and "Only this script" in out and w.say("handoff", ask="Ready to merge: x.")[0] == 1, out)
    for field, words in (("recommend", "merging, it is safe to merge"), ("because", "it is good to ship"), ("notes", ["Ready to land"]),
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
    rc, said = w.say("handoff", "--pr-body", live)
    check("a-draft's-handoff-asks-the-first", rc == 0 and ASK.problems(said) == [] and "the retry has no criterion" in said
          and "a key is in" not in said and "1 more after this one, listed in the pull request" in said and "stays a draft" in said, said)
    # `Next` can be about something else than what this message asks. Then it has to be on the list.
    w.record("waiting for Kim: sign off the legal text")
    rc, said = w.say("handoff", "--pr-body", live)
    check("a-Next-line-about-something-else-is-listed", rc == 0 and "- sign off the legal text" in said and "only the question above" not in said, said)
    w.fresh()
    said = w.say("handoff", "--pr-body", live)[1]
    check("and-the-merge-is-asked-once", said.startswith("**Ready to merge") and said.endswith("only the question above."), said)
    return out


def spike(w):
    """A spike asks its own question first, whatever the checks say, and is a draft only when ship-spike makes it one."""
    w.fresh()
    w.open("coverage", "declare + fence", "left over from an earlier ship", "x")
    q = {"scope": "spike", "ask": "Go ahead with the cache?", "recommend": "going ahead", "answer": 'Reply "yes" to accept.'}
    for ci, words in (("pass", None), ("ci-pending", "still running"), ("ci-failing", "failing"), ("ci-unknown", "confirm")):
        rc, out = w.say("body", ci=ci, **q)
        top = before_fold(out)
        check(f"a-spike's-body-with-{ci}", rc == 0 and ASK.asks_in(top)[0].startswith("**Go ahead with the cache?**") and "left over" not in out
              and "NOT READY" not in out and ("This is a draft" in top) == (ci == "ci-failing") and (words is None or words in top)
              and "safe to merge" not in out.lower(), out[:700])
        rc, out = w.say("handoff", ci=ci, **q)
        check(f"a-spike's-handoff-with-{ci}", rc == 0 and ASK.problems(out) == [] and ASK.asks_in(out)[0].startswith("**Go ahead with the cache?**")
              and (words is None or f"- " in out and words in out), out)
    check("a-spike-with-no-question-is-refused", w.say("body", scope="spike")[0] == 1)
    check("the-same-list-holds-a-feature", "This is a draft" in w.say("body")[1])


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
        rc, out = w.say("handoff" if name == "no-words-for-it" else "body", **change)
        check(f"refused-{name}", rc == 1, out[:200])
    check("no-link-no-merge", w.say("body", pr=None)[0] == 1)


def unreviewed(tmp):
    """Code nobody read is never safe to merge, whoever says so. What a reader found can be answered, and then it is."""
    w = Ship(tmp, {"src/app.py": "a = 2\n", "flow.config.json": '{"platform": "library"}\n'})
    w.fresh()
    review, live = FLOW / "skills/review/lib/review.py", w.base / "answered.md"
    manifest = Path(w.run(TRIAGE, "manifest-path", "--branch", "feat/a")[1])
    for cmd in ("body", "handoff"):
        rc, out = w.say(cmd)
        check(f"unreviewed-{cmd}-is-refused", rc == 1 and "can't say it is safe to merge" in out, out[:300])

    def file_and_answer():
        """What ship does: file what the review has open. Then the person says "ship" to every line of it."""
        manifest.write_text("", encoding="utf-8")
        w.run(review, "verdict", "--manifest", manifest)
        filed = re.findall(r"^- \[([\w-]+)\] (.+?) — needs:", manifest.read_text(encoding="utf-8"), re.M)
        before = w.say("body")[1]
        for kind, finding in filed:
            (w.at / ".flow/f.txt").write_text(finding, encoding="utf-8")
            w.run(TRIAGE, "waive", "--branch", "feat/a", "--kind", kind, "--finding-file", w.at / ".flow/f.txt")
        return [kind for kind, _ in filed], before, w.say("body"), w.say("handoff")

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
        w.fresh()
        rc, out = w.say("body", "--pr-body", live)
        handed = w.say("handoff", "--pr-body", live)
        check(f"answers-after-{name}", ("safe to merge.**" in out) == safe and (handed[0] == 0) == safe, (out[:500], handed))
    kinds, before, (rc, out), handed = file_and_answer()
    check("and-that-is-unread-again", "unread" in kinds and "This is a draft" in out and "Nothing, safe" not in out, (kinds, out[:500]))


def readers(w, draft):
    """Everything that reads a PR body today, on a body in this layout."""
    w.fresh()
    lessons = "<!-- flow:lesson-flush:begin -->\n<details><summary>1 lesson</summary>\n\n| a |\n\n</details>\n<!-- flow:lesson-flush:end -->"
    (w.at / ".flow/lesson-manifest.md").write_text(lessons)
    body = w.say("body")[1]
    (w.at / ".flow/lesson-manifest.md").unlink()
    files = {}
    for name, text in (("ready", body), ("draft", draft)):
        files[name] = w.base / f"{name}.md"
        files[name].write_text(text, encoding="utf-8")
    check("no-step-table-is-said", "No feature record with a step table was found" in body, body)
    check("lesson-marker", "<!-- flow:lesson-flush:begin -->" in body and body.count("<details>") == 1, body)
    coherent = lambda f, is_draft: w.run(SHIP / "lib/pr-coherence.py", "coherence", "--body-file", files[f], "--is-draft", is_draft)[0]  # noqa: E731
    check("pr-coherence", (coherent("ready", "false"), coherent("draft", "true"), coherent("draft", "false")) == (0, 0, 1))
    got = w.run(SHIP / "lib/pr-coherence.py", "test-plan-provenance", "--body-file", files["ready"])
    check("test-plan-provenance", got[0] == 0, got)
    files["ready"].write_text(body.replace("- [ ] Open", "- [x] Open"), encoding="utf-8")
    got = w.run(SHIP / "lib/pr-coherence.py", "test-plan-provenance", "--body-file", files["ready"])
    check("a-box-ticked-by-hand-is-caught", got[0] != 0, got)
    drift = FLOW.parents[1] / "dev-docs/check-flow-drift.py"
    if drift.is_file():     # this repo's own CI check, not shipped
        row = load(drift).ROW.search(body)
        check("ci-drift-check-finds-the-row", bool(row) and row.group(1).strip() != "", body)
    # The waiver a person gave is read back out of the body, on a machine that never saw it given.
    w.open("coverage", "declare + fence", "the retry has no criterion", "add one")
    w.run(TRIAGE, "waive", "--branch", "feat/a", "--kind", "coverage", "--finding-file", w.at / ".flow/f.txt")
    rc, waived = w.say("body")
    check("a-waived-item-is-ready", rc == 0 and "safe to merge" in waived and "1 waived by you" in waived and "## Waived at ship" in waived, waived[:700])
    Path(w.run(TRIAGE, "manifest-path", "--branch", "feat/a")[1]).with_name("ship-state-feat-a.json").unlink()
    alone = w.say("body")
    check("the-same-item-alone-is-a-draft", alone[0] == 0 and "This is a draft" in alone[1], alone)
    live = w.base / "live.md"
    live.write_text(waived, encoding="utf-8")
    rc, again = w.say("body", "--pr-body", live)
    check("the-body-carries-the-waiver", rc == 0 and "1 waived by you" in again and "This is a draft" not in again, again[:700])
    rc, said = w.say("handoff", "--pr-body", live)
    check("so-does-the-handoff", rc == 0 and said.startswith("**Ready to merge: ") and "retry" not in said, said)
    block = next(b for b in re.findall(r"```sh\n(.*?)\n```", rest_from((SHIP / "SKILL.md").read_text(encoding="utf-8"), "## 8. Hand off"), re.S)
                 if " handoff " in b)
    check("ship's-own-step-passes-the-live-body", '--pr-body "$FLOW_PR_BODY_FILE"' in block and "flow_fetch_pr_state" in block, block)
    # A finding can quote a tag. It is shown, it hides nothing, and an answer to it still counts when read back.
    w.fresh()
    quoted = "the page prints <!-- token and <details> to visitors, from flow_verify_pr_write and head_sha_short_of_the_branch"
    w.open("coverage", "declare + fence", quoted, "escape <summary> in flow_assert_pr_coherent, flow_fetch_pr_state and head_sha_short")
    rc, out = w.say("body")
    check("a-finding-with-a-tag-is-asked", rc == 0 and "This is a draft" in out and "&lt;!-- token" in before_fold(out)
          and out.split("<details>\n<summary>")[1].count("<details>") == 0 and "- [coverage] the page prints &lt;!-- token" in out, out[:900])
    check("and-handed-over", w.say("handoff")[0] == 0)
    (w.at / ".flow/f.txt").write_text(quoted, encoding="utf-8")
    w.run(TRIAGE, "waive", "--branch", "feat/a", "--kind", "coverage", "--finding-file", w.at / ".flow/f.txt")
    rc, waived = w.say("body")
    fold = waived.split("## Waived at ship")[1]
    check("a-waived-tag-hides-nothing", "&lt;!-- token and &lt;details>" in fold.splitlines()[1], fold[:300])
    live.write_text(waived, encoding="utf-8")
    Path(w.run(TRIAGE, "manifest-path", "--branch", "feat/a")[1]).with_name("ship-state-feat-a.json").unlink()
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
    check("a-public-repo-shows-the-picture", f'<a href="{link}"><img src="{raw}" alt="the &quot;export&quot; button &lt;b&gt;" height="160"></a>' in top, top)
    for private in ("true", "null"):
        w.gh(private)
        top = before_fold(w.say("body", **shown)[1])
        check(f"any-other-repo-links-it-{private}", "<img" not in top and f"]({link})" in top, top)
    out = w.say("handoff", **shown)[1]
    (w.at / ".flow/verify-report.html").write_text("<p>walkthrough</p>")
    whole = w.say("body", **shown)[1]
    check("the-local-walkthrough-isn't-named", "verify-report" not in whole and "file://" not in whole and "after.png" in whole, whole)
    check("the-handoff-shows-it", ASK.problems(out) == [] and f"[Full size]({link})" in out and "![the \"export\" button &lt;b>](.flow/chat-" in out, out)
    check("a-picture-is-there", w.say("picture", **shown) == (0, link), w.say("picture", **shown))
    rc, out = w.say("picture")
    check("no-picture-is-said", rc == 1 and "no `picture`" in out, out)
    loose = png(w.at / "docs/after.png", 1170, 2532)
    commit(w.at, {}, "loose")
    w.push()
    rc, out = w.say("picture", picture={"file": str(loose), "shows": "x"})
    check("a-picture-away-from-the-record-is-refused", rc == 1 and "dev-docs/plan/feat-a/" in out, out)

    # The gate in ship itself: its own shell block, on a change that is visual.
    block = next(b for b in re.findall(r"```sh\n(.*?)\n```", rest_from((SHIP / "SKILL.md").read_text(encoding="utf-8"), "### 7a. "), re.S) if "MISSING=" in b)

    def gate(o, frames=1):
        (o.at / ".flow/verify-findings.json").write_text(json.dumps({"metadata": {
            "visual_significant": True, "branch": "feat/a", "head_sha_short": git(o.at, "rev-parse", "--short", "HEAD")},
            "criteria": [{"observations": [{"type": "screenshot"}] * frames}]}))
        return subprocess.run(["bash", "-c", block], cwd=str(o.at), env={**o.env, "CLAUDE_PLUGIN_ROOT": str(FLOW)},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

    w.say("picture", **shown)
    check("visual-gate-with-a-picture", "[visual-deliverable] OK" in gate(w) and link in gate(w), gate(w))
    check("visual-gate-without-a-walkthrough", "walkthrough" in gate(w, frames=0), gate(w, frames=0))
    w.say("picture")
    check("visual-gate-without-a-picture", "a picture to decide on" in gate(w), gate(w))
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
    rc, said = o.say("handoff", "--record", copy, "--pr-body", live)
    check("nothing-open-is-left-out", rc == 0 and ASK.problems(said) == [] and "- the cache has none either." in said and "- a live key is in the history." in said
          and "listed in the pull request" not in said and "2 more after this one, in the list below" in said, said)
    for kind, docs, link in (("page", "https://notion.example/acme", "https://notion.example/acme/a.png"), ("folder", None, None), ("none", "none", None)):
        base = Path(tmp) / kind
        (base / "notes").mkdir(parents=True)
        o = Ship(str(base), home=False, profile=docs or str(base / "notes"))
        pic = {"file": str(png(o.base / "a.png", 1170, 2532)), "shows": "x"}
        o.say("picture", picture={**pic, **({"link": link} if link else {})})
        check(f"visual-gate-{kind}-with", "[visual-deliverable] OK" in gate(o), gate(o))
        o.say("picture", picture=pic if kind == "page" else None)
        check(f"visual-gate-{kind}-without", "a picture to decide on" in gate(o), gate(o))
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
