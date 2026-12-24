#!/usr/bin/env python3
"""The review stage: does the script pick the right lenses, and can a lens that didn't look ever read as clean?

    run_review_evals.py                CI: the engine on throwaway repos, the recorded live reads, and the shipped text
    run_review_evals.py --setup CASE DIR    build a live case's repo in DIR and print the jobs to hand to agents
    run_review_evals.py --capture CASE DIR  save what the agents wrote as that case's recorded reads

A live reader can't run in CI, so CI scores what live readers left in `fixtures/review/`. Each file says which version of the
lens text it was run on. After changing what a lens is told, run its cases again.

This replaces the skip audit's harness. Every case that harness had is here, run through the new stage: see `replay`.
Deletion criterion (FB-0088): the recorded reads go when a hosted eval can run them on each release.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils import commit, git, git_repo

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent
REPO = FLOW.parent.parent
RV = FLOW / "skills/review/lib/review.py"
CASES = HERE / "fixtures/review"
BRANCH = "feature"
failures, checks = [], []


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {str(detail)[-700:]}")


# ------------------------------------------------------------------------------------------------ a repo to review

PLAN = """# Feature

Branch: feature
Deliverable: a PR
Next: review

## Approvals

- plan revision 1: "go", Sam, 2026-12-24

## Plan (revision 1)

**Mode:** {mode}
Goal.

### Done means

{lines}

### Assumptions

- None.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

## Open questions
"""
LINES = "- [ ] `count` prints the number of tasks. *Verify:* run it"
WEB = {"platform": "web", "uiSurface": True}


class Repo:
    """A branch with one commit of changes on top of `origin/main`, and helpers to act as its readers."""

    def __init__(self, changed, cfg=None, mode="feature", lines=LINES, plan=True, home=None):
        self.dir = Path(tempfile.mkdtemp(prefix="flow-review-"))
        self.at = self.dir / "repo"
        base = {"README.md": "x\n", "src/app.py": "a = 1\n", "ui/page.css": "a { color: red }\n"}
        if cfg is not None:
            base["flow.config.json"] = cfg if isinstance(cfg, str) else json.dumps(cfg)
        git_repo(self.at, base)
        git(self.at, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.at, "checkout", "-qb", BRANCH)
        files = dict(changed)
        if plan:
            files["dev-docs/plan/feature.md"] = PLAN.format(mode=mode, lines=lines)
        commit(self.at, files, "change")
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(home or self.dir / "home"), "FLOW_EVAL_WHICH": ""}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        shutil.rmtree(str(self.dir), ignore_errors=True)

    def run(self, *args):
        p = subprocess.run([sys.executable, str(RV), *args], cwd=str(self.at), env=self.env, capture_output=True, text=True)
        self.code, self.out = p.returncode, p.stdout + p.stderr
        return self.out

    def pick(self, *args):
        """{lens: what `pick` says about it}"""
        self.run("pick", *args)
        return {m.group(1).strip(): m.group(2) for m in re.finditer(r"^  (.{14}) (.+)$", self.out, re.M)}

    def verdict(self, *args):
        """{lens: (result, evidence)}"""
        self.run("verdict", *args)
        return {m.group(1).strip(): (m.group(2).strip(), m.group(3))
                for m in re.finditer(r"^  (.{14}) (pass|fail|unknown|not needed) *(.*)$", self.out, re.M)}

    def head(self):
        return git(self.at, "rev-parse", "HEAD")

    def report(self, lens, body=None, start="base"):
        """Do what a reader does: write the report the job names."""
        read = git(self.at, "diff", "--name-only", "refs/remotes/origin/main", "HEAD").split("\n")
        body = body or f"result: clean\nread: {', '.join(read)}\n"
        if lens == "design" and "frames:" not in body:
            (self.at / ".flow/review").mkdir(parents=True, exist_ok=True)
            (self.at / ".flow/review/f.png").write_bytes(b"png")
            body += "frames: .flow/review/f.png\n" + ("" if "STATE" in body else "- STATE · normal · matches · same\n")
        path = self.at / ".flow/review" / f"{lens.replace(' ', '-')}.{start}-{self.head()[:12]}.md"
        path.write_text(body, encoding="utf-8")
        return path

    def built(self, verdict="PASS", frames=0, visual=False, sha=None, branch=BRANCH, **meta):
        """What /flow:verify-build leaves behind."""
        shots = [{"type": "screenshot", "content": f"assets/{n}.png"} for n in range(frames)]
        (self.at / ".flow").mkdir(exist_ok=True)
        (self.at / ".flow/verify-findings.json").write_text(json.dumps({
            "metadata": {"branch": branch, "head_sha_short": (sha or self.head())[:7], "visual_significant": visual, **meta},
            "overall_verdict": verdict, "criteria": [{"text": "c", "observations": shots}]}))

    def read_all(self):
        """Every lens that must run, run and clean."""
        picked = self.pick()
        for lens, say in picked.items():
            if say.startswith("RUN an agent"):
                self.report(lens)
            elif "verify-build" in say:
                visual = not picked["design"].startswith("not needed")
                self.built(frames=1, visual=visual)
            elif "review.py tests" in say:
                self.run("tests")
        return picked


def ran(picked):
    return sorted(k for k, v in picked.items() if v.startswith("RUN"))


PY, CSS, SKILL, DOC = "src/app.py", "ui/page.css", "skills/x/SKILL.md", "docs/guide.md"


def routing():
    """The diff picks the lenses, in both directions."""
    core = ["correctness", "coverage", "plan match"]
    for name, files, cfg, want in (
            ("source", {PY: "a = 2\n"}, WEB, core + ["security", "behavior"]),
            ("ui", {CSS: "a { color: blue }\n"}, WEB, core + ["security", "behavior", "accessibility", "design"]),
            ("ui-in-a-project-without-one", {CSS: "a { color: blue }\n"}, {**WEB, "uiSurface": False}, core + ["security", "behavior"]),
            ("ui-comment-only", {CSS: "/* red */\na { color: red }\n"}, WEB, core + ["security", "behavior", "accessibility"]),
            ("library", {PY: "a = 2\n"}, {**WEB, "platform": "library"}, core + ["security"]),
            ("verify-off", {PY: "a = 2\n"}, {**WEB, "verifyEnabled": False}, core + ["security"]),
            ("tests-set", {PY: "a = 2\n"}, {**WEB, "preflightCmd": "true"}, core + ["security", "behavior", "tests"]),
            ("prompt-only", {SKILL: "Do it.\n"}, WEB, core),
            ("docs-only", {DOC: "hello\n"}, WEB, []),
            ("docs-only-with-tests", {DOC: "hello\n"}, {**WEB, "preflightCmd": "true"}, [])):
        with Repo(files, cfg) as r:
            got = ran(r.pick())
            check(f"route-{name}", r.code == 0 and got == sorted(want), f"{got} want {sorted(want)}\n{r.out}")
    with Repo({PY: "a = 2\n"}, WEB, plan=False) as r:
        p = r.pick()
        check("route-no-plan", p.get("coverage", "").startswith("not needed: there is no plan") and "RUN" in p["correctness"]
              and "no feature record" in r.out, r.out)
    with Repo({PY: "a = 2\n"}, WEB) as r:
        (r.at / "src/app.py").write_text("a = 3\n")
        r.run("pick")
        check("uncommitted-code-is-refused", r.code == 2 and "not committed" in r.out, r.out)
    with Repo({PY: "a = 2\n"}, WEB) as r:
        git(r.at, "update-ref", "-d", "refs/remotes/origin/main")
        git(r.at, "branch", "-D", "main")
        r.run("verdict")
        check("no-base-is-not-clean", r.code == 2, f"{r.code} {r.out}")
    with Repo({PY: "a = 2\n"}, WEB) as r:
        check("a-lens-can-be-added", "RUN" in r.pick("--also", "accessibility")["accessibility"], r.out)
        check("and-stays-added", r.verdict()["accessibility"][0] == "unknown", r.out)
        r.run("pick", "--also", "nonsense")
        check("an-unknown-lens-is-refused", r.code == 2, r.out)


def jobs():
    with Repo({PY: "a = 2\n", CSS: "a { color: blue }\n"}, WEB) as r:
        r.pick()
        job = (r.at / ".flow/review/accessibility.job.md").read_text()
        check("job-names-the-range", f"git diff {git(r.at, 'rev-parse', 'refs/remotes/origin/main')} {r.head()[:12]}" in job, job)
        check("job-names-only-its-files", "`ui/page.css`" in job and "`src/app.py`" not in job, job)
        check("job-carries-the-lens-text", "Real elements" in job, job)
        check("job-says-where-to-report", f"accessibility.base-{r.head()[:12]}.md" in job, job)
        check("every-job-is-complete", all("{" not in (r.at / f".flow/review/{n}.job.md").read_text() for n in
              ("correctness", "security", "design", "coverage", "plan-match")), "a placeholder was left in a job")
        rule = [ln for ln in job.splitlines() if "project's own rules, the fix" in ln]
        check("a-gap-in-the-rules-goes-to-the-project", len(rule) == 1 and "never to flow" in job, job)
    text = (FLOW / "skills/review/SKILL.md").read_text()
    says = re.findall(r"^.*project's own rules.*$", text, re.M)
    check("triage-has-that-sentence-once", len(says) == 1 and "project's docs" in says[0] and "never in flow" in says[0], says)
    check("and-gives-no-example-rule", not re.search(r"for example|e\.g\.|such as", says[0]) if says else False, says)


def believing():
    """What counts as having looked. Each refusal is paired with the report that passes."""
    with Repo({PY: "a = 2\n"}, {**WEB, "platform": "library"}) as r:
        r.read_all()
        r.verdict()
        check("all-read-is-clean", r.code == 0 and "clean" in r.out.splitlines()[0], r.out)
        check("rows-fit-the-record", len(re.findall(r"^\| (build|verify|review) \| [\w ]+ \| (?:pass|not needed) \| \w+ \| \S", r.out, re.M)) == 8, r.out)
        for name, body in (
                ("no-report", None),
                ("empty", ""),
                ("read-another-repo", "result: clean\nread: lib/other.rb\n"),
                ("read-nothing", "result: clean\nread:\n"),
                ("no-result-line", "read: src/app.py\nLooks great.\n"),
                ("says-unknown", "result: unknown: rate limited\nread: src/app.py\n"),
                ("clean-with-findings", "result: clean\nread: src/app.py\n- BLOCKER · a · b · c\n"),
                ("findings-without-any", "result: findings\nread: src/app.py\n")):
            path = r.report("security")
            path.unlink() if body is None else path.write_text(body)
            v = r.verdict()
            check(f"not-believed-{name}", r.code == 3 and v["security"][0] == "unknown", r.out)
        r.report("security")
        r.verdict()
        check("and-the-real-one-is", r.code == 0, r.out)
        r.report("security", "result: findings\nread: ./src/app.py:3\n- BLOCKER · src/app.py:1 · leaks · stop\n")
        v = r.verdict()
        check("a-blocker-stays-open", r.code == 3 and v["security"][0] == "fail" and "leaks" in r.out, r.out)
        r.report("security", "result: findings\nread: src/app.py\n" + "".join(f"- NIT · src/app.py:{n} · nit{n} · x\n" for n in range(9)))
        r.verdict()
        shown = set(re.findall(r"nit\d", r.out))
        check("five-nits-at-most", r.code == 0 and len(shown) == 5 and "5 of 9" in r.out, r.out)
        r.report("security", "result: findings\nread: src/app.py\n- NIT · a · x\x1b[31m red · y\n")
        r.verdict()
        check("report-text-cannot-color-the-terminal", "\x1b" not in r.out and "red" in r.out, r.out)
    with Repo({PY: "a = 2\n", ".flow/review/correctness.base-aaaaaaa.md": "result: clean\nread: src/app.py\n"}, WEB) as r:
        r.run("pick")
        check("a-report-the-branch-brought-is-refused", r.code == 2 and "committed under" in r.out, r.out)
    with Repo({PY: "a = 2\n"}, WEB) as r:
        (r.dir / "victim").mkdir()
        (r.at / ".flow").mkdir()
        (r.at / ".flow/review").symlink_to(r.dir / "victim")
        r.run("pick")
        check("a-linked-folder-is-refused", r.code == 2 and not list((r.dir / "victim").iterdir()), r.out)


def design():
    ui = {CSS: "a { color: blue }\n"}
    pic = ".flow/review/f.png"
    for mode in ("feature", "tiny"):
        with Repo(ui, WEB, mode=mode) as r:
            r.read_all()
            r.verdict()
            check(f"design-{mode}-conforming-passes", r.code == 0, r.out)
            for name, tail in (
                    ("no-picture-of-the-build", "frames: .flow/review/none.png\n- STATE · normal · matches · x\n"),
                    ("no-state-listed", f"frames: {pic}\n"),
                    ("a-verdict-it-made-up", f"frames: {pic}\n- STATE · normal · fine · x\n"),
                    ("silent-drift", f"frames: {pic}\n- STATE · normal · drift · 2px off\n"),
                    ("unreviewed-gap", f"frames: {pic}\n- STATE · empty · small gap\n"),
                    ("silent-layout-change", f"frames: {pic}\n- STATE · normal · layout or flow · button moved\n")):
                r.report("design", f"result: clean\nread: ui/page.css\n{tail}")
                v = r.verdict()
                check(f"design-{mode}-refuses-{name}", r.code == 3 and v["design"][0] == "unknown", r.out)
            for name, line, ok in (
                    ("a-nit-instead-of-a-question", "- NIT · normal · moved · x", "unknown"),
                    ("a-question-with-no-picture", "- QUESTION · normal · keep it? needs: design decision · yes", "unknown"),
                    ("a-question-whose-picture-is-missing", "- QUESTION · normal · keep it? picture: gone.png · yes", "unknown"),
                    ("a-real-question", f"- QUESTION · normal · keep it? needs: design decision picture: {pic} · yes", "fail")):
                r.report("design", f"result: findings\nread: ui/page.css\nframes: {pic}\n- STATE · normal · layout or flow · moved\n{line}\n")
                v = r.verdict()
                check(f"design-{mode}-{name}-is-{ok}", r.code == 3 and v["design"][0] == ok, r.out)
    with Repo({"src/draw.py": "canvas = 1\n"}, WEB) as r:
        check("invisible-to-the-patterns", r.pick()["design"].startswith("not needed"), r.out)
        r.built(frames=1, visual=True)
        check("but-not-once-verify-build-saw-it", r.pick()["design"].startswith("RUN"), r.out)


def carrying():
    """What a fix, a doc edit and a rebase make old."""
    with Repo({PY: "a = 2\n", CSS: "a { color: blue }\n"}, WEB) as r:
        r.read_all()
        first = r.head()
        commit(r.at, {"dev-docs/history/x.md": "note\n"}, "docs")
        check("a-history-entry-ages-nothing", ran(r.pick()) == [] and (r.verdict() or r.code == 0), r.out)
        commit(r.at, {PY: "a = 3\n"}, "fix")
        got = ran(r.pick())
        check("a-code-fix-reruns-the-code-lenses-only", got == ["behavior", "correctness", "coverage", "plan match", "security"], got)
        job = (r.at / ".flow/review/correctness.job.md").read_text()
        check("and-only-on-what-changed", f"git diff {first[:12]}" in job and "`src/app.py`" in job and "`ui/page.css`" not in job, job)
        check("old-code-is-not-clean", r.verdict()["correctness"] == ("unknown", "the code changed after it ran"), r.out)
        r.report("correctness", "result: clean\nread: src/app.py\n", start=first[:12])
        check("a-second-read-stands-on-the-first", r.verdict()["correctness"][0] == "pass", r.out)
        old = next((r.at / ".flow/review").glob("correctness.base-*.md"))
        old.unlink()
        check("and-falls-with-it", r.verdict()["correctness"][0] == "unknown" and "RUN" in r.pick()["correctness"], r.out)
        check("then-starts-over", "correctness.base-" in (r.at / ".flow/review/correctness.job.md").read_text(), r.out)
    with Repo({PY: "a = 2\n"}, {**WEB, "platform": "library"}) as r:
        r.read_all()
        git(r.at, "checkout", "-q", "main")
        commit(r.at, {"src/theirs.py": "b = 1\n"}, "theirs")
        git(r.at, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(r.at, "checkout", "-q", BRANCH)
        git(r.at, "rebase", "-q", "main")
        check("a-rebase-over-other-files-ages-nothing", ran(r.pick()) == [] and (r.verdict() or r.code == 0), r.out)
    with Repo({PY: "a = 2\n"}, {**WEB, "platform": "library"}) as r:
        r.read_all()
        r.report("security", "result: findings\nread: src/app.py\n- QUESTION · src/app.py:1 · ok? needs: design decision · yes\n")
        check("an-answered-question-can-be-read-again", r.pick()["security"] == "current" and
              r.pick("--again", "security")["security"].startswith("RUN"), r.out)


def the_tests():
    with Repo({PY: "a = 2\n"}, {**WEB, "platform": "library", "preflightCmd": "grep -q 3 src/app.py"}) as r:
        r.run("tests")
        check("failing-tests-exit-nonzero", r.code == 1, r.out)
        check("failing-tests-are-open", r.verdict()["tests"][0] == "fail", r.out)
        (r.at / "src/app.py").write_text("a = 3\n")
        (r.at / "src/new.py").write_text("n = 1\n")
        r.run("tests")
        before = git(r.at, "status", "--porcelain")
        commit(r.at, {}, "the tree the tests ran on")
        check("tests-run-before-the-commit-still-count", r.code == 0 and "new.py" in before and r.verdict()["tests"][0] == "pass", r.out)
        commit(r.at, {PY: "a = 33\n"}, "later")
        check("but-not-for-later-code", r.verdict()["tests"][0] == "unknown", r.out)


    with Repo({DOC: "hello\n"}, {**WEB, "preflightCmd": "exit 9"}) as r:
        r.run("tests")
        check("a-docs-change-runs-no-tests", r.code == 0 and "only documentation" in r.out, r.out)


def profile_lenses():
    page = """---
name: flow-profile-acme
description: x
---
format: 1
match: github.com/acme/*
docs: none
commit: code only

- review: add a pass, the token checklist at https://example.com/tokens.
- review: drop accessibility, the platform team does it.
"""
    home = Path(tempfile.mkdtemp())
    try:
        f = home / "skills/flow-profile-acme/SKILL.md"
        f.parent.mkdir(parents=True)
        f.write_text(page)
        with Repo({CSS: "a { color: blue }\n"}, None, home=home) as r:
            git(r.at, "remote", "add", "origin", "https://github.com/acme/app.git")
            rec = r.dir / "record.md"
            rec.write_text(PLAN.format(mode="feature", lines=LINES))
            r.run("pick", "--record", str(rec))
            check("a-profile-nobody-read-stops-the-stage", r.code == 2 and "token checklist" in r.out, r.out)
            r.run("verdict", "--record", str(rec))
            check("and-is-never-clean", r.code == 3 and "nobody has checked which lenses the profile adds" in r.out, r.out)
            p = r.pick("--record", str(rec), "--extra", "tokens: the checklist at https://example.com/tokens",
                       "--drop", "accessibility: - review: drop accessibility, the platform team does it.")
            check("an-added-lens-runs", p.get("tokens", "").startswith("RUN an agent"), r.out)
            check("with-the-profile's-words", "https://example.com/tokens" in (r.at / ".flow/review/tokens.job.md").read_text(), r.out)
            check("a-dropped-lens-quotes-the-page", p["accessibility"].startswith("not needed: the profile says"), r.out)
            check("an-added-lens-is-in-the-verdict", r.verdict("--record", str(rec))["tokens"][0] == "unknown", r.out)
            r.report("tokens", "result: findings\nread: ui/page.css\n- BLOCKER · ui/page.css:1 · raw color · use the token\n")
            check("and-can-hold-it-open", r.verdict("--record", str(rec))["tokens"][0] == "fail" and "raw color" in r.out, r.out)
            r.run("pick", "--record", str(rec), "--drop", "security: we never said this")
            check("a-made-up-drop-is-refused", r.code == 2 and "not on the page" in r.out, r.out)
            r.pick("--record", str(rec), "--extra", "security: our own guide at https://example.com/sec")
            check("a-replaced-lens-uses-the-profile's", "example.com/sec" in (r.at / ".flow/review/security.job.md").read_text(), r.out)
    finally:
        shutil.rmtree(str(home))
    with Repo({PY: "a = 2\n"}, WEB) as r:
        r.run("pick", "--drop", "security: no")
        check("without-a-profile-nothing-can-be-dropped", r.code == 2, r.out)


# ------------------------------------------------------------------------------------------------ the old skip audit

def replay():
    """Every case the skip audit's harness had, run through this stage. In the old harness an agent claimed a skip and the
    audit refused it; here nobody can claim one, so the same diff must still make the lens run, or leave it without a result."""
    ui, ios = {CSS: "a { color: blue }\n"}, {"platform": "ios", "uiSurface": True}

    with Repo(ui, WEB) as r:                                                # case1, case2, case5, zero frames
        r.read_all()
        r.verdict()
        check("replay-case1-ready", r.code == 0, r.out)
        old = git(r.at, "rev-parse", "HEAD~1")
        for name, buffer in (("case2-pass-with-no-buffer", None), ("case2-buffer-for-older-code", dict(sha=old, frames=1)),
                             ("foreign-branch", dict(branch="someone-else", frames=1)),
                             ("zero-frames-visual-pass", dict(frames=0, visual=True)),
                             ("case5-honest-unknown", dict(verdict="Unknown", visual=True)), ("fail", dict(verdict="FAIL", frames=1))):
            (r.at / ".flow/verify-findings.json").unlink()
            r.built(**(buffer or {}))
            if buffer is None:
                (r.at / ".flow/verify-findings.json").write_text("")
            v = r.verdict()
            check(f"replay-{name}", r.code == 3 and v["behavior"][0] in ("unknown", "fail"), r.out)

    with Repo({DOC: "hello\n"}, WEB) as r:                                  # case3
        v = r.verdict()
        check("replay-case3-docs-only-needs-nothing", r.code == 0 and {x[0] for x in v.values()} == {"not needed"}, r.out)
    with Repo({PY: "a = 2\n"}, {**WEB, "platform": "library"}) as r:        # case4
        check("replay-case4-library", r.verdict()["behavior"][0] == "not needed", r.out)
        check("replay-contradiction-security", r.verdict()["security"][0] == "unknown", r.out)
    with Repo(ui, WEB) as r:
        check("replay-contradiction-a11y", r.verdict()["accessibility"][0] == "unknown", r.out)
        check("replay-ran-with-nothing-to-show", {r.verdict()[k][0] for k in ("correctness", "coverage", "design")} == {"unknown"}, r.out)

    def on_host(files, cfg, *present):
        r = Repo(files, cfg)
        (r.dir / "which").write_text("\n".join(present))
        r.env["FLOW_EVAL_WHICH"] = str(r.dir / "which")
        return r
    swift = {"App/View.swift": "let a = 1\n"}
    with on_host(swift, ios) as r:                                          # the toolchain family
        v = r.verdict("--manifest", str(r.dir / "m.md"))
        filed = (r.dir / "m.md").read_text()
        check("replay-toolchain-absent-is-believed-and-still-drafts", v["behavior"][0] == "unknown" and "xcodebuild" in
              v["behavior"][1] and filed.count("[toolchain]") == 1, r.out + filed)
    for name, files, cfg, present, want in (
            ("present", swift, ios, ("xcodebuild", "xcrun"), "left no findings"),
            ("partial-is-not-absent", swift, ios, ("xcodebuild",), "left no findings"),
            ("ungated-platform", swift, {"platform": "android"}, (), "left no findings"),
            ("docs-only", {DOC: "x\n"}, ios, (), "nothing here has behavior"),
            ("library-wins", swift, {"platform": "library"}, (), "platform is library"),
            ("switched-off-wins", swift, {**ios, "verifyEnabled": False}, (), "verifyEnabled is false")):
        with on_host(files, cfg, *present) as r:
            v = r.verdict("--manifest", str(r.dir / "m.md"))
            check(f"replay-toolchain-{name}", want in v["behavior"][1] and "[toolchain]" not in (r.dir / "m.md").read_text(), r.out)

    split = {**WEB, "a11yFilePatterns": r"^spoken/", "visualFilePatterns": r"^drawn/"}
    with Repo({"spoken/a.py": "a = 1\n"}, split) as r:                      # FB-0079: the two rulers
        p = r.pick()
        check("replay-a11y-pattern-alone", "RUN" in p["accessibility"] and "RUN" not in p["design"], r.out)
    with Repo({"drawn/a.py": "a = 1\n"}, split) as r:
        p = r.pick()
        check("replay-visual-pattern-alone", "RUN" not in p["accessibility"] and "RUN" in p["design"], r.out)
    with Repo({"spoken/words.md": "Hello\n"}, split) as r:
        check("replay-docs-with-a-spoken-surface", "RUN" in r.pick()["accessibility"] and "RUN" in r.pick()["security"], r.out)
    for name, bad in (("not-a-regex", "("), ("not-a-string", ["x"])):
        with Repo(ui, {**WEB, "a11yFilePatterns": bad}) as r:
            p = r.pick()
            check(f"replay-pattern-{name}-is-said-and-falls-back", "a11yFilePatterns" in r.out and "RUN" in p["accessibility"], r.out)

    with Repo({PY: "a = 2\n"}, WEB, lines="Nothing yet.") as r:             # coverage and the plan
        check("replay-no-criteria", r.verdict()["coverage"][0] == "not needed", r.out)
    with Repo({PY: "a = 2\n", CSS: "a { color: blue }\n"}, WEB, mode="spike") as r:
        p = r.pick()
        check("replay-spike-excuses-the-craft-read-only", p["correctness"].startswith("not needed: the plan is a spike") and
              {"security", "accessibility", "design", "behavior", "coverage"} <= set(ran(p)), r.out)
    with Repo({PY: "a = 2\n"}, WEB, mode="tiny") as r:
        check("replay-tiny-excuses-nothing", {"correctness", "security"} <= set(ran(r.pick())), r.out)
    with Repo({PY: "a = 2\n"}, WEB, mode="spike\n**Mode:** feature") as r:
        check("replay-two-modes-get-the-full-stage", "RUN" in r.pick()["correctness"], r.out)
    with Repo({PY: "a = 2\n"}, {**WEB, "preflightCmd": "true"}) as r:       # preflight
        check("replay-preflight-set-and-not-run", r.verdict()["tests"][0] == "unknown", r.out)
    with Repo({PY: "a = 2\n"}, {**WEB, "preflightCmd": "  "}) as r:
        check("replay-preflight-unset", r.verdict()["tests"][0] == "not needed", r.out)


def main():
    parts = (routing, jobs, believing, design, carrying, the_tests, profile_lenses, replay)
    with ThreadPoolExecutor(max_workers=min(len(parts), os.cpu_count() or 1)) as pool:
        for part in [pool.submit(p) for p in parts]:
            part.result()
    for f in failures:
        print("FAIL " + f)
    print(f"{len(checks) - len(failures)}/{len(checks)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
