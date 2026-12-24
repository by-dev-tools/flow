#!/usr/bin/env python3
"""Fail a PR whose review pipeline ran on an old flow, or can't show which flow ran.

    check-flow-drift.py --pr-file <the PR as GitHub's API returns it> [--main REF --head REF]
    check-flow-drift.py --selftest

`/flow:ship` writes a row into the PR body naming the commit of the flow copy that ran. This passes
when that commit is on main and at most MAX_BEHIND plugin commits (commits touching plugins/flow)
older than the point where the branch left main. Anything it can't verify fails: no row, UNKNOWN, a
version with no commit (FB-0062: "not verified" is not a pass).

Two kinds of PR never run the pipeline and pass with a note: `/flow:contribute`'s, on a label only
maintainers can add, and one made by GitHub's Revert button, while it only takes the merged PR back out.

It guards against forgetting, not lying: an author can type any row.

Dev-side only, not shipped. Deletion criterion (FB-0088): remove once installs update themselves with
nothing to remember, so a stale pipeline can't happen.

Exit 0 = pass. 1 = stale or not verified. 2 = the check could not run.
"""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = "plugins/flow"
# Three releases, in the unit that replaced them: each release was one plugin PR (#199 dropped versions).
# Replayed over 25 merged PRs, this fails #193 (102 behind), #172 (26) and #190 (4).
MAX_BEHIND = 3
LABEL = "Flow version that ran this pipeline"
ROW = re.compile(r"^\s*\|\s*" + re.escape(LABEL) + r"\s*\|([^|\n]*)\|", re.M)
COMMIT = re.compile(r"(?<![0-9A-Za-z.])[0-9a-f]{7,40}(?![0-9A-Za-z.])")
FIX = ("To fix it, update flow (claude plugin marketplace update flow && claude plugin update flow@flow), start a "
       "new session, and run /flow:ship again. It rewrites the row. Then re-run this job from the PR's Checks "
       "tab: editing the body doesn't start it. Two kinds of PR pass without a row: a /flow:contribute PR once a "
       "maintainer adds the flow-contribution label, and GitHub's own Revert PR while it holds nothing but the revert.")


class Broken(Exception):
    pass


def load(path):
    """Import a script whose name has a hyphen."""
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / PLUGIN / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(*args, cwd="."):
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if p.returncode:
        raise Broken(f"git {args[0]} failed: {p.stderr.strip()[:200]}")
    return p.stdout.strip()


def undoes(number, left_main, head, cwd):
    """Is this branch PR `number`'s commit on main taken back out, and nothing else? People push more commits
    onto a revert branch, and those are new code. Main moving on, or being merged in, is fine."""
    for line in git("log", "--format=%H %s", left_main, cwd=cwd).split("\n"):
        sha, _, subject = line.partition(" ")
        if subject.endswith(f"(#{number})"):        # how a squash merge names its commit
            try:
                undone = git("merge-tree", "--write-tree", f"--merge-base={sha}", left_main, f"{sha}^", cwd=cwd)
            except Broken:                          # it conflicts, so someone resolved it by hand
                continue
            if undone == git("rev-parse", f"{head}^{{tree}}", cwd=cwd):
                return True
    return False


def exempt(pr, left_main, head_ref, cwd):
    """Why this PR never ran the pipeline, or ''."""
    title, head, base = pr.get("title") or "", pr.get("head") or {}, pr.get("base") or {}
    repo = (head.get("repo") or {}).get("full_name")
    if repo is None or repo != (base.get("repo") or {}).get("full_name"):
        return ""                                   # a fork can copy a title and a branch name
    labels = {x.get("name") for x in pr.get("labels") or []}
    if title.startswith("flow-contribution:") and "flow-contribution" in labels:
        return "a /flow:contribute PR"
    # GitHub cuts a long title short, so the closing quote can be missing.
    number = re.match(r"revert-(\d+)-", head.get("ref") or "")
    if title.startswith('Revert "') and number and undoes(number[1], left_main, head_ref, cwd):
        return f"GitHub's revert of #{number[1]}"
    return ""


def verdict(pr, main, head, cwd="."):
    """-> (ok, message). `main` is main as it is now, not the PR's base: a re-run keeps the old base, and a
    stacked PR's base is another branch. Either can lack the commit of a flow that's up to date."""
    left_main = git("merge-base", main, head, cwd=cwd)
    why = exempt(pr, left_main, head, cwd)
    if why:
        return True, f"skipped: {why}, which never runs the pipeline."
    body = re.sub(r"<!--.*?(?:-->|\Z)", "", (pr.get("body") or "").replace("\r", ""), flags=re.S)
    cells = [c.strip() for c in ROW.findall(body)]
    if not cells:
        return False, f"the PR body has no '{LABEL}' row, so which flow reviewed it is not verified."
    for cell in cells:
        m = COMMIT.search(cell)
        if not m:
            return False, "the version row names no commit, so which flow reviewed this PR is not verified."
        ran = m.group()
        try:
            full = git("rev-parse", "--verify", f"{ran}^{{commit}}", cwd=cwd)
            if not full.startswith(ran):            # a tag can have a hash for its name
                raise Broken(ran)
            git("merge-base", "--is-ancestor", full, main, cwd=cwd)
        except Broken:
            return False, f"flow {ran} ran, and that commit is not on main, so its age is not verified."
        behind = int(git("rev-list", "--count", f"{full}..{left_main}", "--", PLUGIN, cwd=cwd))
        if behind > MAX_BEHIND:
            return False, (f"flow {ran} reviewed this PR, and it is {behind} plugin commits behind the "
                           f"code the branch started from (limit {MAX_BEHIND}).")
    return True, f"flow {ran} ran, {behind} plugin commits behind (limit {MAX_BEHIND})."


def real_row(sha):
    """The row as flow's own reporter writes it, so a reworded label breaks this check loudly."""
    mod = load("skills/ship/lib/plugin-provenance.py")
    return mod._row(mod.L_INSTALLED, mod._label(sha[:12], sha), "✓ same code as this branch.")


def ci_wiring():
    """The step must sit in a job a merge requires, skip the merge queue, and have full history."""
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = re.search(r"^  security:\n(.*?)(?=^  \S|\Z)", text, re.M | re.S)
    job = job.group(1) if job else ""
    step = next((s for s in re.split(r"^      - ", job, flags=re.M) if "check-flow-drift.py" in s), "")
    return [msg for ok, msg in (
        (step, "no check-flow-drift.py step in the security job"),
        ("if: github.event_name == 'pull_request'" in step, "the step must run on pull_request only"),
        (re.search(r"check-flow-drift\.py --pr-file", step), "the step never checks a real PR"),
        ("fetch-depth: 0" in job, "the job must fetch full history, or no commit can be counted"),
    ) if not ok]


def selftest():
    os.environ.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                       "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull})
    failures = [f"ci.yml: {m}" for m in ci_wiring()]
    with tempfile.TemporaryDirectory() as d:
        def commit(path, subject=""):
            f = Path(d, path)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text((f.read_text() if f.exists() else "") + "x\n")
            git("add", "-A", cwd=d)
            git("commit", "-qm", subject or path, cwd=d)
            return git("rev-parse", "HEAD", cwd=d)

        git("init", "-qb", "main", cwd=d)
        commit("README.md")
        merged = commit(f"{PLUGIN}/d", "A merged\u2028change (#7)")      # not a line break to git
        followed = commit("w", "Follow up (#7) (#17)")
        commit("v", "The same number, later (#7)")      # taking this one out conflicts
        commit("v")
        commit("u", "The same number again (#7)")       # and this one gives another tree
        commit("z", "Changed again since (#8)")
        commit("z")
        # Six plugin commits, each followed by a docs commit that must not count.
        plugin = []
        for _ in range(6):
            plugin.append(commit(f"{PLUGIN}/a"))
            fork = commit("dev-docs/x")
        branches = {}
        for name, path in (("code", f"{PLUGIN}/b"), ("docs", "dev-docs/plan.md")):
            git("checkout", "-qb", name, fork, cwd=d)
            branches[name] = commit(path)
        git("checkout", "-qb", "stacked", branches["code"], cwd=d)
        for _ in range(5):                          # a parent PR's own plugin commits aren't on main
            branches["stacked"] = commit(f"{PLUGIN}/c")
        git("checkout", "-qb", "revert", fork, cwd=d)
        git("revert", "--no-edit", merged, cwd=d)
        branches["revert"] = git("rev-parse", "HEAD", cwd=d)
        branches["revert and more"] = commit(f"{PLUGIN}/e")
        git("checkout", "-qb", "revert-17", fork, cwd=d)
        git("revert", "--no-edit", followed, cwd=d)
        branches["revert of 17"] = git("rev-parse", "HEAD", cwd=d)
        git("checkout", "-qb", "by-hand", fork, cwd=d)
        branches["by hand"] = commit("z")
        git("checkout", "-q", "main", cwd=d)
        for _ in range(5):                          # main moves on after the branch left
            later = commit(f"{PLUGIN}/a")

        git("checkout", "-qb", "updated", branches["revert"], cwd=d)
        git("merge", "-q", "--no-edit", "main", cwd=d)
        branches["revert, main merged in"] = git("rev-parse", "HEAD", cwd=d)

        row = lambda v: f"## Flow run\n| {LABEL} | {v} | note |\n"  # noqa: E731
        good = row(plugin[5][:12])
        me = {"repo": {"full_name": "o/r"}}
        contrib = {"title": "flow-contribution: harvested lessons"}
        undo = {"title": 'Revert "A merged change"', "head": {**me, "ref": "revert-7-some/branch"}, "body": "Reverts o/r#7"}
        tag = {"labels": [{"name": "flow-contribution"}]}
        cases = [
            # (name, branch, PR fields, should pass, text the message must hold)
            ("current", "code", {"body": good}, True, "0 plugin commits"),
            ("exactly 3 behind", "code", {"body": row(plugin[2][:12])}, True, "3 plugin commits"),
            ("4 behind", "code", {"body": row(plugin[1][:12])}, False, "4 plugin commits"),
            ("newer than the branch", "code", {"body": row(later)}, True, "0 plugin commits"),
            ("stacked on another PR", "stacked", {"body": good}, True, "0 plugin commits"),
            ("an old numbered install", "code", {"body": row(f"1.70.0 (`{plugin[5][:7]}`)")}, True, ""),
            ("flow's own rendering", "code", {"body": real_row(plugin[5])}, True, "0 plugin commits"),
            ("no row", "code", {"body": "Summary\n"}, False, "no 'Flow version"),
            ("no body", "code", {"body": None}, False, "no 'Flow version"),
            ("UNKNOWN", "code", {"body": row("UNKNOWN")}, False, "names no commit"),
            ("a version with no commit", "code", {"body": row("1.29.0")}, False, "names no commit"),
            ("a commit this repo lacks", "code", {"body": row("0123456789ab")}, False, "not on main"),
            ("a commit only on the branch", "code", {"body": row(branches["code"][:12])}, False, "not on main"),
            ("the row hidden in a comment", "code", {"body": f"<!--\n{good}-->"}, False, "no 'Flow version"),
            ("a good row, then a stale one", "code", {"body": good + row(plugin[0][:12])}, False, "5 plugin"),
            ("a docs: land PR", "docs", {"title": "docs: land #1", "head": {**me, "ref": "land-1"}}, False,
             "no 'Flow version"),
            ("contribute", "code", {**contrib, **tag}, True, "a /flow:contribute PR"),
            ("contribute without the label", "code", contrib, False, "no 'Flow version"),
            ("GitHub's revert", "revert", undo, True, "GitHub's revert of #7"),
            ("a revert with its title cut short", "revert", {**undo, "title": 'Revert "A merged ch…'}, True, "revert of #7"),
            ("a revert with main merged in", "revert, main merged in", undo, True, "revert of #7"),
            ("a revert with more code pushed on", "revert and more", undo, False, "no 'Flow version"),
            ("a revert's title and branch on other code", "code", undo, False, "no 'Flow version"),
            ("a revert of a PR main doesn't have", "revert", {**undo, "head": {**me, "ref": "revert-9-x"}}, False,
             "no 'Flow version"),
            ("a revert of another PR that mentions this one", "revert of 17", undo, False, "no 'Flow version"),
            ("a revert that conflicts, resolved by hand", "by hand", {**undo, "head": {**me, "ref": "revert-8-x"}}, False,
             "no 'Flow version"),
            ("a revert from a deleted fork", "revert", {**undo, "head": {"repo": None, "ref": "revert-7-x"}}, False,
             "no 'Flow version"),
            ("a revert on an ordinary branch", "revert", {"title": undo["title"]}, False, "no 'Flow version"),
            ("a revert under another title", "revert", {**undo, "title": "Tidy up"}, False, "no 'Flow version"),
            ("a revert from a fork", "revert",
             {**undo, "head": {"repo": {"full_name": "x/r"}, "ref": "revert-7-x"}}, False, "no 'Flow version"),
            ("any other docs PR", "docs", {"title": "docs: tidy"}, False, "no 'Flow version"),
        ]
        for name, branch, fields, want, text in cases:
            pr = {"title": "a change", "head": {**me, "ref": "feature"}, "base": me, **fields}
            ok, msg = verdict(pr, "main", branches[branch], cwd=d)
            if ok != want or text not in msg:
                failures.append(f"{name}: want {want} with {text!r}, got {ok}: {msg}")
        # Tags that pose as main, and as the commit in the row.
        git("update-ref", "refs/remotes/origin/main", "main", cwd=d)
        git("tag", "origin/main", plugin[0], cwd=d)
        git("checkout", "-q", branches["code"], cwd=d)
        Path(d, "tag.json").write_text(json.dumps({"body": row(plugin[1][:12])}))
        p = subprocess.run([sys.executable, __file__, "--pr-file", "tag.json", "--head", "HEAD"], cwd=d,
                           capture_output=True, text=True)
        if p.returncode != 1 or "4 plugin commits" not in p.stdout:
            failures.append(f"a tag named origin/main: want exit 1, got {p.returncode}: {p.stdout}{p.stderr}")
        git("tag", plugin[0][:12], plugin[5], cwd=d)
        ok, msg = verdict({"body": row(plugin[0][:12])}, "main", branches["code"], cwd=d)
        if ok:
            failures.append(f"a tag named like the row's commit: want a failure, got {msg}")
        bad = Path(d, "pr.json")
        for name, text, args in (("a file that isn't a PR", "[]", []), ("not JSON", "{", []),
                                 ("no main to compare with", '{"body": ""}', ["--main", "nope"])):
            bad.write_text(text)
            p = subprocess.run([sys.executable, __file__, "--pr-file", str(bad), "--head", "HEAD", *args], cwd=d,
                               capture_output=True, text=True)
            if p.returncode != 2 or "could not run" not in p.stdout:
                failures.append(f"{name}: want exit 2 and 'could not run', got {p.returncode}: {p.stdout}{p.stderr}")
    for f in failures:
        print(f"[flow-drift] SELFTEST FAIL: {f}")
    print(f"[flow-drift] selftest {'FAILED' if failures else 'OK'}, {len(cases) + 9} cases")
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr-file")
    # In full, because a tag named origin/main would win over the short name.
    ap.add_argument("--main", default="refs/remotes/origin/main")
    # In CI, HEAD is GitHub's trial merge, and its second parent is the PR.
    ap.add_argument("--head", default="HEAD^2")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.pr_file:
        ap.error("need --pr-file, or --selftest")
    try:
        pr = json.loads(Path(a.pr_file).read_text(encoding="utf-8"))
        if not isinstance(pr, dict) or "body" not in pr:
            raise Broken("the PR file is not a pull request")
        ok, msg = verdict(pr, a.main, a.head)
        print(f"[flow-drift] OK: {msg}" if ok else f"::error::{msg} {FIX}")
        return 0 if ok else 1
    except (Broken, OSError, ValueError) as exc:
        print(f"::error::the flow-drift check could not run: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
