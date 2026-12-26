#!/usr/bin/env python3
"""`/flow:ship` from end to end: `skills/ship/lib/ship.py` against a stand-in GitHub, and what the skill tells an agent to do.

The stand-in keeps one pull request in a file and answers the few `gh` calls ship makes. It can refuse the way old project boards
make it refuse, say yes and change nothing, and report any set of checks. Nothing reaches GitHub.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils import Asker, OpenItems, commit, git, git_repo, png

FLOW = Path(__file__).resolve().parent.parent
SHIP, DRIVER = FLOW / "skills/ship/lib/ship.py", FLOW / "evals/ship_with.py"
SKILL = (FLOW / "skills/ship/SKILL.md").read_text(encoding="utf-8")
GREEN, RED, RUNNING = ("SUCCESS", "COMPLETED"), ("FAILURE", "COMPLETED"), ("", "IN_PROGRESS")
NOT_READY = "🚫 NOT READY TO MERGE"
failures, checks = [], []

GH = r'''#!%s
import json, os, sys
from pathlib import Path
at = Path(os.environ["GH_STATE"])
s, a = json.loads(at.read_text()), sys.argv[1:]
with open(str(at) + ".log", "a") as f:
    f.write(json.dumps(a) + "\n")
val = lambda *n: next((x.split("=", 1)[1] if x.startswith(n[0] + "=") else a[i + 1] for i, x in enumerate(a) if x == n[0] or x.startswith(n[0] + "=")), None)
pr = s.get("pr")
def save():
    if not s.get("silent"):
        at.write_text(json.dumps(s))
def cards():
    if s.get("cards"):
        sys.exit("GraphQL: Projects (classic) is being deprecated (repository.pullRequest.projectCards)")
what = a[:2]
if s.get("down"):
    sys.exit("error connecting to api.github.com")
if what == ["pr", "list"]:
    print(json.dumps([{"id": "NODE", **{k: p.get(k) for k in val("--json").split(",") if k != "id"}} for p in s.get("others", []) + ([pr] if pr else [])]))
elif what == ["pr", "create"]:
    s["pr"] = {"number": 7, "url": "https://github.com/acme/app/pull/7", "title": val("--title"), "body": Path(val("--body-file")).read_text(),
               "isDraft": "--draft" in a, "headRefOid": s["head"], "base": val("--base"), "labels": [val("--label")]}
    save(); print(s["pr"]["url"])
elif what == ["pr", "view"] and "statusCheckRollup" in val("--json"):
    seen = s["checks"].pop(0) if len(s.get("checks", [])) > 1 else (s.get("checks") or [[]])[0]
    at.write_text(json.dumps(s))
    print(json.dumps({"statusCheckRollup": [{"__typename": "CheckRun", "name": n, "conclusion": c, "status": st, "detailsUrl": "https://ci.example.com/" + n}
                      for n, (c, st) in seen], "mergeStateStatus": s.get("merge", "BLOCKED"), "headRefOid": s.get("shows", pr["headRefOid"])}))
elif what == ["pr", "edit"]:
    cards()
    pr.update(title=val("--title"), body=Path(val("--body-file")).read_text(), labels=pr["labels"] + [val("--add-label")]); save()
elif what == ["pr", "ready"]:
    cards(); pr["isDraft"] = "--undo" in a; save()
elif what == ["pr", "checks"]:
    sys.exit(1)
elif a[0] == "api" and "graphql" in a:
    pr["isDraft"] = "convertPullRequestToDraft" in " ".join(a) and "id=NODE" in a; save()
elif a[0] == "api" and "PATCH" in a:
    f = dict(x.split("=", 1) for i, x in enumerate(a) if a[i - 1] in ("-f", "-F"))
    pr.update(title=f["title"], body=Path(f["body"][1:]).read_text()); save()
elif what == ["repo", "view"]:
    print('{"nameWithOwner":"acme/app","isPrivate":false}')
else:
    sys.exit("the stand-in doesn't know: %%s" %% a)
''' % sys.executable


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {str(detail)[-1500:]}")


def told(name, result, code, words=""):
    """`check`, on what one run ended with and said."""
    check(name, result[0] == code and words in result[1], result)


RECORD = """# feat-a

Branch: feat/a
Deliverable: a PR
Next: waiting for Ana: whether to merge

## Approvals

- plan revision 1: "yes", Ana, 2026-01-02

## Plan (revision 1)

**Mode:** {mode}

- [x] It works. *Verify:* read it.

### Assumptions

- None.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
{rows}
"""
ROWS = [("plan", "fresh read"), ("build", "tests"), ("verify", "behavior")] + [
    ("review", p) for p in ("correctness", "security", "accessibility", "design", "coverage", "plan match")]


class Work(Asker):
    """A docs-only branch whose record allows the merge, so nothing is open until a test opens something."""

    def __init__(self, tmp, mode="feature", files=None, config=None):
        super().__init__(tmp)
        commit(self.at, {"flow.config.json": json.dumps({"platform": "library", **(config or {})}) + "\n"}, "settings")
        git(self.at, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.mode = mode
        commit(self.at, files or {"docs/guide.md": "hello\n"}, "change")
        self.ready()
        self.file, fake = self.base / "gh.json", self.base / "bin/gh"
        fake.parent.mkdir()
        fake.write_text(GH, encoding="utf-8")
        fake.chmod(0o755)
        self.env.update(PATH=f"{fake.parent}:{os.environ['PATH']}", GH_STATE=str(self.file), FLOW_CI_SETTLE_SECONDS="0")
        self.github(checks=[[("test", GREEN)]])
        self.detail = self.base / "detail.md"
        self.detail.write_text("## Summary\n\nExports open offline.\n", encoding="utf-8")
        self.input()

    def ready(self, **results):
        """Write a record that lets the merge happen, but for the passes named in `results`."""
        sha = git(self.at, "rev-parse", "--short", "HEAD")
        rows = "\n".join(f"| {s} | {p} | {results.get(p.replace(' ', '_'), 'not needed')} | {sha} | only documentation changed |" for s, p in ROWS)
        commit(self.at, {"dev-docs/plan/feat-a.md": RECORD.format(mode=self.mode, rows=rows)}, "record")
        self.push()

    def input(self, **more):
        spike = {"scope": None, "title": "files open offline", "ask": "Go on with files?", "recommend": "going on"} if self.mode == "spike" else {}
        a = {"title": "Exports open offline", "what": "exports open offline", "because": "the review is clean and the checks pass", "confidence": "high",
             "scope": "docs-only", "detail": str(self.detail), "skipped": "only documentation changed", "verify": "Open the guide.", **spike, **more}
        (self.at / ".flow").mkdir(exist_ok=True)
        (self.at / ".flow/.gitignore").write_text("*\n")
        (self.at / ".flow/pr.json").write_text(json.dumps({k: v for k, v in a.items() if v is not None}), encoding="utf-8")

    def github(self, **change):
        now = json.loads(self.file.read_text()) if self.file.exists() else {}
        now.update(change, head=git(self.at, "rev-parse", "HEAD"))
        if now.get("pr"):
            now["pr"]["headRefOid"] = now["head"]
        self.file.write_text(json.dumps(now))

    @property
    def pr(self):
        return json.loads(self.file.read_text()).get("pr")

    def calls(self):
        log = Path(str(self.file) + ".log")
        return [json.loads(ln) for ln in log.read_text().splitlines()] if log.exists() else []

    def ship(self, *args):
        rc, out, err = self.run(DRIVER, *args)
        return rc, out + "\n" + err

    def ask(self, kind, needs, finding):
        """Leave something open, by the route a review pass takes."""
        OpenItems(self.at).add(kind, needs, finding, "add one")

    def open_id(self, kind="coverage"):
        return re.search(rf"\b{kind}-[0-9a-f]{{6}}\b", self.ship("check")[1]).group()


def nothing_open(w):
    rc, out = w.ship("pr")
    check("nothing-open-opens-a-ready-pr", rc == 0 and w.pr["isDraft"] is False and "ready: https://github.com/acme/app/pull/7" in out, out)
    check("it-goes-onto-the-default-branch-under-the-title-given", (w.pr["base"], w.pr["title"], w.pr["labels"]) == ("main", "Exports open offline", [None]), w.pr)
    check("its-first-text-says-the-checks-are-running", "CI still running" in w.pr["body"] and "safe to merge" not in w.pr["body"], w.pr["body"])
    rc, out = w.ship("handoff")
    check("handing-over-before-the-checks-were-read-doesn't-say-safe", "Ready to merge" not in out and "still running" in out, out)
    rc, out = w.ship("ci")
    check("green-checks-ask-for-the-merge", rc == 0 and w.pr["body"].startswith("## What you need to decide\n\n**Nothing, safe to merge.**")
          and w.pr["isDraft"] is False, out + w.pr["body"][:300])
    rc, out = w.ship("handoff")
    check("handoff-asks-for-the-merge", rc == 0 and out.startswith("**Ready to merge: exports open offline.**"), out)
    told("a-good-pr-is-coherent", w.ship("coherent"), 0)
    # New code: what the checks said was about the old commit.
    commit(w.at, {"docs/guide.md": "hello again\n"}, "more")
    w.ready()
    w.github()
    rc, out = w.ship("handoff")
    check("an-answer-about-another-commit-isn't-reused", "Ready to merge" not in out, out)


def something_open(w):
    w.ask("coverage", "declare + fence", "Nothing says what happens to an empty file")
    rc, out = w.ship("check")
    check("check-lists-it-with-an-id-and-the-proposal", rc == 3 and re.search(r"coverage-[0-9a-f]{6} \(the person decides\): Nothing says", out)
          and "proposed: add one" in out, out)
    rc, out = w.ship("pr")
    check("an-open-item-makes-a-draft-that-lists-it", rc == 0 and w.pr["isDraft"] and NOT_READY in w.pr["body"]
          and "Nothing says what happens to an empty file" in w.pr["body"], out)
    one = w.open_id()
    # The list changes after it was shown: another item lands above it.
    items, empty = OpenItems(w.at), ("coverage", "declare + fence", "Nothing says what happens to an empty file", "add one")
    items.put(("design", "design decision", "The button is off the grid", ""), empty)
    rc, out = w.ship("waive", one)
    check("an-answer-lands-on-the-item-it-was-given-for", rc == 0 and "empty file" in out, out)
    left = w.ship("check")[1]
    check("and-only-that-one-leaves", "coverage-" not in left and "design-" in left, left)
    items.put(("coverage", "declare + fence", "Nothing says what happens to a missing file", "add one"))
    rc, out = w.ship("waive", one)
    check("a-reworded-item-needs-a-new-answer", rc == 1 and "new answer" in out and w.ship("check")[0] == 3, out)
    items.put(empty)
    w.ship("pr"), w.ship("ci")
    check("once-answered-the-pr-is-ready-and-says-so", w.pr["isDraft"] is False and "waived by you" in w.pr["body"] and NOT_READY not in w.pr["body"], w.pr["body"])
    # Another machine: no scratch, only what GitHub has.
    for f in (w.at / ".flow").glob("ship-state-*"):
        f.unlink()
    told("an-answer-survives-another-machine", w.ship("check"), 0)


def cannot_be_waived(w):
    for kind, needs in (("verify-build", "regression fix"), ("security", "secret rotation")):
        w.ask(kind, needs, f"The {kind} one")
        rc, out = w.ship("waive", w.open_id(kind))
        check(f"{kind}-can't-be-waived", rc == 1 and "stays a draft" in out, out)
    w.ship("pr")
    check("so-it-stays-a-draft", w.pr["isDraft"] and NOT_READY in w.pr["body"], w.pr)


def record_not_ready(w):
    w.ready(coverage="unknown")
    rc, out = w.ship("check")
    check("a-record-that-says-no-is-open", rc == 3 and "record-" in out and "coverage" in out, out)
    w.ready()
    told("and-leaves-when-the-record-says-yes", w.ship("check"), 0)
    commit(w.at, {"dev-docs/plan/feat-a.md": None}, "no record")
    for again in ("", "-again"):
        rc, out = w.ship("check")
        check(f"no-record-is-open-too{again}", rc == 3 and "no record at" in out and len(re.findall(r"^- record-", out, re.M)) == 1, out)
    # A cloned branch can plant a link where flow writes.
    victim = w.base / "victim"
    victim.write_text("keep\n")
    state = OpenItems(w.at).state
    state.unlink()
    state.symlink_to(victim)
    w.ship("check")
    check("a-planted-link-is-replaced-not-written-through", victim.read_text() == "keep\n" and not state.is_symlink() and state.is_file(), state)
    state.write_text("{")
    rc, out = w.ship("check")
    check("a-damaged-answer-file-is-said", rc == 3 and "can't be read" in out and json.loads(state.read_text()) == {"waivers": []}, out)


def skipping_check(w):
    """`pr` asks for itself, so leaving `check` out changes nothing."""
    w.ready(security="fail")
    w.ship("pr")
    check("pr-asks-for-itself", w.pr["isDraft"] and "[record]" in w.pr["body"], w.pr)


def writes(w):
    w.ship("pr")
    w.github(silent=True)
    w.input(title="Another title")
    rc, out = w.ship("pr")
    check("a-write-that-changed-nothing-is-an-error", rc == 1 and "doesn't show what was sent: the title" in out, out)
    w.github(silent=False, cards=True)
    rc, out = w.ship("pr")
    check("the-project-board-error-takes-the-other-route", rc == 0 and w.pr["title"] == "Another title", out)
    w.ask("coverage", "declare + fence", "Nothing says why")
    rc, out = w.ship("pr")
    check("and-so-does-the-draft", rc == 0 and w.pr["isDraft"] and NOT_READY in w.pr["body"], out)
    w.github(cards=False, down=True)
    told("no-github-is-can't-tell", w.ship("pr"), 2)
    told("nor-is-it-coherent", w.ship("coherent"), 2)


def refused_text(w):
    w.ship("pr"), w.ship("ci")
    check("it-was-ready", w.pr["isDraft"] is False and "safe to merge" in w.pr["body"], w.pr)
    w.input(because="it is safe to merge")
    rc, out = w.ship("pr")
    check("text-that-is-refused-takes-the-old-yes-down", rc == 1 and w.pr["isDraft"] and "Only this script says that" in out, out)
    w.input()
    pr = {**w.pr, "isDraft": False, "body": w.pr["body"] + "\n## 🚫 NOT READY TO MERGE\n"}
    w.github(pr=pr)
    told("a-contradiction-is-named", w.ship("coherent"), 1, "still says")
    told("and-stops-the-handoff", w.ship("handoff"), 1, "still says")
    w.github(pr={**pr, "body": pr["body"].replace("- [ ] Open the guide.", "- [x] Open the guide.").split("\n## 🚫")[0]})
    told("so-is-a-box-ticked-by-hand", w.ship("coherent"), 1)


def titles(w):
    odd = '--draft $(touch pwned) `id` "quoted" <b>'
    w.input(title=odd)
    w.ship("pr")
    check("a-title-arrives-as-it-was-checked", w.pr["title"] == odd and w.pr["isDraft"] is False and not (w.at / "pwned").exists(), w.pr["title"])
    w.input(title=None)
    told("no-title-no-pr", w.ship("pr"), 1, "`title` is missing")
    # A clone `/flow:retro` made carries the names to keep out.
    guard = w.at / ".git/flow-guard"
    guard.mkdir()
    (guard / "sanitize_tokens.py").write_text("import sys\nsys.exit('it names acmepay' if 'acmepay' in ' '.join(sys.argv) + sys.stdin.read() else 0)\n")
    w.input(title="Faster exports for acmepay")
    before = len(w.calls())
    rc, out = w.ship("pr")
    sent = [c for c in w.calls()[before:] if "acmepay" in " ".join(c)]
    check("a-private-name-in-the-title-never-leaves", rc == 1 and "acmepay" in out and not sent, (out, sent))


def red(w):
    w.ship("pr")
    w.github(checks=[[("lint", GREEN), ("evals", RED)]])
    rc, out = w.ship("ci")
    check("a-red-check-makes-a-draft-that-names-it", rc == 3 and w.pr["isDraft"] and "CI is failing: evals" in w.pr["body"]
          and "https://ci.example.com/evals" in out, out)
    path = re.search(r"to (\S+ci-fix\.txt)\. Then", out)
    check("and-asks-for-a-proposal-not-a-push", path and "Don't apply it" in out, out)
    Path(path.group(1)).write_text("Sort the names before comparing.\nTwo lines.", encoding="utf-8")
    w.ship("ci")
    check("the-proposed-fix-reaches-the-pr", "Sort the names before comparing. Two lines." in w.pr["body"] and w.pr["isDraft"], w.pr["body"])
    commit(w.at, {"docs/guide.md": "fixed\n"}, "fix")
    w.ready()
    w.github(checks=[[("evals", RED)]])
    w.ship("pr")
    check("a-new-commit-starts-over-but-stays-a-draft", w.pr["isDraft"] and "ci-failing" not in w.pr["body"], w.pr["body"])
    w.ship("ci")
    check("an-old-proposal-isn't-reused", "Sort the names" not in w.pr["body"] and "CI is failing" in w.pr["body"], w.pr["body"])
    w.github(checks=[[("evals", GREEN)]])
    rc, out = w.ship("ci")
    check("green-again-is-ready", rc == 0 and w.pr["isDraft"] is False and "safe to merge" in w.pr["body"], out)


def not_green(w):
    w.ship("pr")
    for name, state, says in (("running", {"checks": [[("evals", RUNNING)]]}, "still running"),
                              ("none-and-blocked", {"checks": [[]]}, "no checks have been reported"),
                              ("another-commit", {"checks": [[("evals", GREEN)]], "shows": "0" * 40}, "earlier commit")):
        w.github(**state)
        rc, out = w.ship("ci")
        check(f"{name}-is-a-draft-that-says-so", rc == 3 and w.pr["isDraft"] and says in out and NOT_READY in w.pr["body"], out)
    w.github(shows=w.pr["headRefOid"], checks=[[]], merge="CLEAN")
    rc, out = w.ship("ci")
    check("no-ci-at-all-passes-on-the-second-look", rc == 0 and not w.pr["isDraft"], out)
    w.github(checks=[[], [("evals", RED)]], merge="CLEAN")
    check("checks-that-start-late-are-seen", w.ship("ci")[0] == 3 and "CI is failing: evals" in w.pr["body"], w.pr["body"])


def before_there_is_a_pr(w):
    told("ci-needs-a-pr", w.ship("ci"), 1)
    commit(w.at, {"docs/more.md": "x\n"}, "unpushed")
    rc, out = w.ship("pr")
    check("an-unpushed-commit-is-refused", rc == 1 and "git push" in out and not w.pr, out)
    w.push()
    w.github(others=[{"number": 3, "url": "https://github.com/acme/app/pull/3", "headRefOid": "1" * 40}])
    w.ship("pr")
    check("a-stranger's-branch-of-the-same-name-is-left-alone", w.pr and w.pr["number"] == 7, w.calls())


def stacked_and_plain(w):
    text = w.base / "mine.md"
    text.write_text("Exports open offline.\n", encoding="utf-8")
    w.input(plain=str(text))
    w.ship("pr", "--base", "feat/below")
    check("a-stacked-pr-goes-onto-the-one-below", w.pr["base"] == "feat/below", w.pr)
    check("a-profile's-own-text-is-sent-as-written", w.pr["body"].strip() == "Exports open offline.", w.pr["body"])
    w.github(checks=[[("evals", RED)]])
    w.ship("ci")
    check("and-is-still-a-draft-when-something-is-open", w.pr["isDraft"] and w.pr["body"].strip() == "Exports open offline.", w.pr)
    rc, out = w.ship("handoff")
    check("then-the-message-says-what-is-open", rc == 0 and "CI is failing: evals" in out, out)


def visible(w):
    w.ship("start")
    rc, out = w.ship("docs")
    rc, out = w.ship("check")
    check("a-visible-change-owes-a-walkthrough-and-a-picture", rc == 3 and "visual-deliverable" in out and "(the person decides)" in out
          and "walkthrough" in out and "a picture to decide on" in out, out)
    # A walkthrough of this code and a picture beside the record, pushed. What the walkthrough found is the review's to judge.
    shot = png(w.at / "dev-docs/plan/feat-a/decision.png", 1170, 2532)
    commit(w.at, {}, "picture")
    w.push()
    (w.at / ".flow/verify-findings.json").write_text(json.dumps({"overall_verdict": "PASS", "criteria": [
        {"text": "It works.", "aggregated_verdict": "PASS", "verdicts": {}, "observations": [{"type": "screenshot", "content": str(shot)}]}],
        "metadata": {"branch": "feat/a", "head_sha_short": git(w.at, "rev-parse", "--short", "HEAD"), "visual_significant": True}}))
    w.input(picture={"file": str(shot), "shows": "the new button"})
    out = w.ship("check")[1]
    check("with-both-nothing-is-owed", "visual-deliverable" not in out, out)
    commit(w.at, {"dev-docs/history/2026-01-02-x.md": "words\n"}, "docs")
    w.push()
    out = w.ship("check")[1]
    check("a-docs-commit-doesn't-make-them-old", "visual-deliverable" not in out, out)
    commit(w.at, {"src/App.tsx": "export const A = () => <button>later</button>\n"}, "code")
    w.push()
    told("new-code-does", w.ship("check"), 3, "visual-deliverable")


def spike(w):
    rc, out = w.ship("start")
    check("start-says-it-is-a-spike", "mode spike" in out, out)
    rc, out = w.ship("pr")
    check("a-spike-is-ready-titled-and-labelled", rc == 0 and w.pr["title"].startswith("spike:") and w.pr["labels"] == ["spike"]
          and not w.pr["isDraft"], (out, w.pr))
    check("its-own-question-comes-first", "**Go on with files?**" in w.pr["body"].split("<details>")[0], w.pr["body"])
    for name, state, draft in (("running", RUNNING, False), ("red", RED, True), ("green", GREEN, False)):
        w.github(checks=[[("evals", state)]])
        w.ship("ci")
        check(f"a-spike-with-{name}-checks", w.pr["isDraft"] is draft and NOT_READY not in w.pr["body"], w.pr)
    w.input(title="Spike: files open offline")
    w.ship("pr")
    check("a-title-that-says-so-isn't-marked-twice", w.pr["title"] == "Spike: files open offline", w.pr["title"])
    w.input()
    w.ship("pr")
    before = w.pr
    w.ask("review", "regression fix", "It can't answer the question")
    rc, out = w.ship("pr")
    check("anything-open-stops-a-spike", rc == 1 and "review-" in out and w.pr["body"] == before["body"], out)
    w.ship("waive", w.open_id("review"))
    told("until-the-person-answers", w.ship("pr"), 0)
    w.ask("unread", "re-run", "The security check has no result for this code")
    w.ship("waive", w.open_id("unread"))
    told("they-can-go-on-without-a-check", w.ship("check"), 0)
    w.ship("pr")
    OpenItems(w.at).state.unlink()
    told("a-spike's-answers-survive-another-machine", w.ship("check"), 0, "2 taken as they are")
    w.ask("security", "secret rotation", "A key is in the code")
    told("but-never-with-a-leaked-key", w.ship("waive", w.open_id("security")), 1)
    told("so-it-stops-there", w.ship("pr"), 1, "security-")
    OpenItems(w.at).waive("security", "A key is in the code")       # as an edited pull request could claim
    told("whoever-says-so", w.ship("pr"), 1, "security-")


def feature_dressed_as_spike(w):
    w.input(scope="spike")
    rc, out = w.ship("pr")
    check("a-feature-can't-pass-as-a-spike", rc == 1 and not w.pr and "only when the record's plan says" in out, out)


def start():
    with tempfile.TemporaryDirectory() as t:
        up = git_repo(Path(t) / "up", {"a.txt": "a\n", "flow.config.json": '{"branchPrefix": "me/"}'})
        root = Path(t) / "clone"
        git(t, "clone", "-q", str(up), str(root))
        bin_, state = Path(t) / "bin", Path(t) / "gh.json"
        bin_.mkdir()
        (bin_ / "gh").write_text(GH, encoding="utf-8")
        (bin_ / "gh").chmod(0o755)
        state.write_text("{}")

        def said(path=f"{bin_}:{os.environ['PATH']}"):
            p = subprocess.run([sys.executable, str(SHIP), "start"], cwd=str(root), capture_output=True, text=True,
                               env={**os.environ, "PATH": path, "GH_STATE": str(state), "GIT_CONFIG_GLOBAL": os.devnull})
            return p.returncode, p.stdout + p.stderr
        told("nothing-to-ship", said(), 1, "nothing to ship")
        (root / "b.txt").write_text("b\n")
        git(root, "update-ref", "refs/remotes/origin/trunk", "HEAD")
        (root / "flow.config.json").write_text('{"defaultBranch": "trunk", "branchPrefix": "me/"}')
        git(root, "checkout", "-qb", "trunk")
        told("the-default-branch-is-the-one-the-settings-name", said(), 1, "this is the default branch")
        git(root, "checkout", "-q", "main")
        git(root, "checkout", "-q", "--", "flow.config.json")
        told("not-from-the-default-branch", said(), 1, "git checkout -b 'me/<short-name>'")
        git(root, "checkout", "-qb", "work")
        told("an-uncommitted-change-is-something", said(), 0, "work onto main")
        commit(up, {"c.txt": "c\n"}, "theirs")
        told("behind-is-refused", said(), 1, "1 commit(s) behind")
        git(root, "checkout", "-q", "--detach")
        told("a-detached-head-is-refused", said(), 1, "no branch")
        only = Path(t) / "only"
        only.mkdir()
        (only / "git").symlink_to("/usr/bin/git" if Path("/usr/bin/git").exists() else __import__("shutil").which("git"))
        told("missing-tools-are-named", said(str(only)), 1, "gh and jq not installed")
        planted = root / ".flow"
        __import__("shutil").rmtree(planted)
        planted.symlink_to(Path(t))
        git(root, "checkout", "-q", "work")
        git(root, "merge", "-q", "--no-edit", "origin/main")
        told("a-linked-scratch-folder-is-refused", said(), 2, "link")


def skill():
    """What the skill tells an agent to run is what exists, and the rules only prose can hold are in it."""
    lines = SKILL.splitlines()
    check("ship-is-under-600-lines", len(lines) < 600, len(lines))
    helped = subprocess.run([sys.executable, str(SHIP), "--help"], capture_output=True, text=True).stdout
    real = set(re.search(r"\{([\w,]+)\}", helped).group(1).split(","))
    prose = SKILL + (FLOW / "skills/doctor/SKILL.md").read_text(encoding="utf-8")
    named = set(re.findall(r'ship\.py"? (\w+)', prose))
    check("every-command-named-exists-and-every-one-that-exists-is-named", named == real and len(real) == 8, (named, real))
    flat = " ".join(SKILL.split())
    for name, says in {
            "never-merges": "**Never merge.**",
            "consolidates": 'skills/documentation/SKILL.md` § "Consolidate before you add"',
            "a-secret-stays-here": "**A secret never leaves this machine.**",
            "three-tries": "at most 3 runs",
            "no-cheating-the-tests": "disable a test",
            "proposes-a-ci-fix": "propose the fix; don't apply it",
            "a-spike's-entry-is-the-deliverable": "the history entry is the deliverable",
            "no-model-name-pinned": "the co-author line your session gives you"}.items():
        check(f"skill-{name}", says in flat, "missing")
    check("skill-names-no-model", not re.search(r"\b(Opus|Sonnet|Haiku|Fable) \d", SKILL), "")
    check("skill-leaves-shell-to-the-script", not re.search(r"\bgh pr (create|edit|ready|merge)\b(?!`)", re.sub(r"`gh pr merge`|`gh pr create`", "", SKILL)), "")


def main():
    works = [nothing_open, something_open, cannot_be_waived, record_not_ready, skipping_check, writes, refused_text, titles, red, not_green,
             before_there_is_a_pr, stacked_and_plain, feature_dressed_as_spike]

    def one(test):
        try:
            if test in (start, skill):
                return test()
            kw = {"mode": "spike"} if test is spike else {"files": {"src/App.tsx": "export const A = () => <button>go</button>\n"}, "config": {
                "platform": "web", "sourceFilePatterns": [r"\.tsx$"]}} if test is visible else {}
            with tempfile.TemporaryDirectory() as t:
                test(Work(t, **kw))
        except Exception as exc:  # noqa: BLE001
            import traceback
            failures.append(f"{test.__name__} raised {type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}")
    only = sys.argv[1:]
    todo = [t for t in works + [spike, visible, start, skill] if not only or t.__name__ in only]
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as pool:
        list(pool.map(one, todo))
    for f in failures:
        print(f"[ship] FAIL {f}")
    print(f"[ship] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
