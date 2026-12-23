#!/usr/bin/env python3
"""Fail when a PR deletes a changelog, history or feedback file and its body does not say so.

    check-doc-deletions.py <base> <head> --body-file <file>
    check-doc-deletions.py --selftest

These files are one per entry and are never meant to go. Twice, resolving a conflict deleted one
that had already shipped (v1.65.0.md in #187, v1.66.0.md in #189); nothing noticed, and #194 had to
restore both. To delete one on purpose, put this on its own line in the PR body:

    Deletes: changelog/v1.65.0.md

A rename counts as a deletion of the old name, because links to it break.

Dev-side only, not shipped. Deletion criterion (FB-0088): remove once this repo's docs move to a
profile sink, or after a quarter with no hit.

Exit 0 = nothing deleted, or every deletion declared. 1 = undeclared. 2 = the check could not run.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

DIRS = ("changelog/", "dev-docs/history/", "dev-docs/feedback/")
# The line has to START with the declaration. "This deletes nothing" and "v1.65.0 notes" are prose.
DECLARATION = re.compile(r"^\s*(?:[-*]\s+)?\**Deletes:\**\s*(.+)$", re.M | re.I)


class Broken(Exception):
    pass


def git(*args, cwd="."):
    p = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if p.returncode:
        raise Broken(f"git {args[0]} failed: {p.stderr.strip()[:200]}")
    return p.stdout


def deleted(base, head, cwd="."):
    # The directories must exist at the base, or a moved directory makes this pass for ever.
    for d in DIRS:
        if not git("ls-tree", "--name-only", base, d, cwd=cwd).strip():
            raise Broken(f"{d} has no files at {base}. If it moved, update DIRS.")
    return [p for p in git("diff", "--name-only", "-z", "--no-renames", "--diff-filter=D",
                           base, head, "--", *DIRS, cwd=cwd).split("\0") if p]


def undeclared(paths, body):
    # HTML comments are invisible to the reader the declaration is for.
    text = re.sub(r"<!--.*?(?:-->|\Z)", "", body.replace("\r", ""), flags=re.S)
    named = {t for line in DECLARATION.findall(text) for t in re.split(r"[\s,`]+", line) if t}
    return [p for p in paths if p not in named]


def run(base, head, body, cwd="."):
    paths = deleted(base, head, cwd)
    missing = undeclared(paths, body)
    for p in missing:
        # Not `{base}`: in CI that is HEAD^1 of a merge commit the author's clone doesn't have.
        print(f"::error::this PR deletes {p} and its body does not say so. To restore it: "
              f"git fetch origin main && git checkout origin/main -- {p}, then commit and push. "
              f"To delete it on purpose: add the line 'Deletes: {p}' to the PR body, then re-run "
              "this job (editing the body does not re-run it).")
    if not missing:
        print(f"[doc-deletions] OK — {len(paths)} deleted"
              + (f", all declared: {', '.join(paths)}" if paths else ""))
    return 1 if missing else 0


def selftest():
    """Replays the two real deletions, each next to its allowed twin."""
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull}
    os.environ.update(env)
    notes = "".join(f"line {i}\n" for i in range(30))
    failures = []
    with tempfile.TemporaryDirectory() as d:
        def commit(change):
            for path, text in change.items():
                full = os.path.join(d, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                if text is None:
                    os.unlink(full)
                else:
                    with open(full, "w") as f:
                        f.write(text)
            git("add", "-A", cwd=d)
            git("commit", "-qm", "c", cwd=d)
            return git("rev-parse", "HEAD", cwd=d).strip()

        git("init", "-q", cwd=d)
        v65, v66 = "changelog/v1.65.0.md", "changelog/v1.66.0.md"
        hist, fb = "dev-docs/history/2026-01-01-a.md", "dev-docs/feedback/FB-0001-a.md"
        base = commit({v65: notes, v66: "v66\n", hist: "h\n", fb: "f\n", "src/x": "x\n"})
        cases = [
            # (name, change, body, want)
            ("#187: v1.65.0 deleted while adding a note", {v65: None, "changelog/n.md": "n\n"},
             "Cheap worker reads (v1.65.0)", 1),
            ("#189: v1.66.0 deleted while adding a note", {v66: None, "changelog/n.md": "n\n"}, "", 1),
            ("declared", {v65: None}, f"Summary\n\nDeletes: {v65}\n", 0),
            ("declared as a list item, in backticks", {v65: None}, f"- **Deletes:** `{v65}`\n", 0),
            ("a different file declared", {v65: None}, f"Deletes: {v66}\n", 1),
            ("only one of two declared", {v65: None, v66: None}, f"Deletes: {v65}\n", 1),
            ("both declared", {v65: None, v66: None}, f"Deletes: {v65}, {v66}\n", 0),
            ("denied in prose", {v65: None}, f"This PR does not touch {v65} at all.\n", 1),
            ("declared in a hidden comment", {v65: None}, f"<!--\nDeletes: {v65}\n-->\n", 1),
            ("declared in a comment that never closes", {v65: None}, f"ok\n<!--\nDeletes: {v65}\n", 1),
            ("renamed", {v65: None, "changelog/2026-01-01-x.md": notes}, "", 1),
            ("history deleted", {hist: None, "dev-docs/history/b.md": "b\n"}, "", 1),
            ("feedback deleted", {fb: None, "dev-docs/feedback/b.md": "b\n"}, "", 1),
            ("a file outside these directories", {"src/x": None}, "", 0),
            ("edited, not deleted", {v65: "changed\n"}, "", 0),
        ]
        for name, change, body, want in cases:
            git("checkout", "-q", base, cwd=d)
            got = run(base, commit(change), body, cwd=d)
            if got != want:
                failures.append(f"{name}: want exit {want}, got {got}")
        git("checkout", "-q", base, cwd=d)
        moved = commit({v65: None, v66: None})
        try:
            deleted(moved, moved, cwd=d)
            failures.append("a missing directory must break the check, not pass it")
        except Broken:
            pass
    for f in failures:
        print(f"[doc-deletions] SELFTEST FAIL — {f}")
    print(f"[doc-deletions] selftest {'FAILED' if failures else 'OK'} — {len(cases) + 1} cases")
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?")
    ap.add_argument("head", nargs="?")
    ap.add_argument("--body-file")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.base and a.head and a.body_file):
        ap.error("need <base> <head> --body-file, or --selftest")
    try:
        with open(a.body_file, encoding="utf-8") as f:
            return run(a.base, a.head, f.read())
    except (Broken, OSError) as exc:
        print(f"::error::the deleted-docs check could not run: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
