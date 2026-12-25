#!/usr/bin/env python3
"""The feature record (`skills/flow/lib/record.py`): finding it, checking it, and nobody reading plans another way.

Deletion criterion (FB-0088): the inline-read lint goes when `planPath` leaves the schema.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from eval_utils import commit, git, git_repo, record_block

FLOW = Path(__file__).resolve().parent.parent
RECORD = FLOW / "skills/flow/lib/record.py"
PAGE = (FLOW / "skills/flow/SKILL.md").read_text(encoding="utf-8")
failures, checks = [], []
_spec = importlib.util.spec_from_file_location("record", RECORD)
record = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(record)


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


def run(cwd, *args, text=None, script=RECORD):
    p = subprocess.run([sys.executable, str(script), *args], cwd=cwd, input=text, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


# ------------------------------------------------------------------------- path

def test_path():
    default = "dev-docs/plan/feat-a.md"
    cases = [("docs/plan.md", "docs/plan/feat-a.md"), ("docs/plan", "docs/plan/feat-a.md"),
             ("docs/plan/", "docs/plan/feat-a.md"), ("./docs//plan.md", "docs/plan/feat-a.md"), ("my docs/plan.md", "my docs/plan/feat-a.md"), (None, default),
             # Refused, with the default used instead: these leave the repo, read as a flag, or forge a line.
             ("../plan.md", default), ("/etc/plan.md", default), ("~/plan.md", default), ("-rf.md", default),
             ("a\nPLAN: ok.md", default), (["x"], default)]
    with tempfile.TemporaryDirectory() as t:
        root = git_repo(Path(t) / "r", {"sub/x.txt": "x"})
        git(root, "checkout", "-qb", "feat/a")
        for value, want in cases:
            (root / "flow.config.json").write_text(json.dumps({"planPath": value} if value else {}))
            rc, out, err = run(root, "path")
            check(f"path-{value!r}", (rc, out) == (0, want), (rc, out))
            check(f"path-refusal-is-said-{value!r}", ("must be a plain path" in err) == (bool(value) and want == default), err)
        (root / "flow.config.json").write_text("{not json")
        rc, out, err = run(root, "path")
        check("path-broken-config-is-said", out == default and "could not be read" in err, (out, err))
        (root / "flow.config.json").write_text("{}")

        rc, out, err = run(root, "path")
        check("path-no-record-says-so", rc == 0 and out == default and "NO plan context" in err and "move it here" in err,
              (out, err))
        check("path-existing-is-silent-without-one", run(root, "path", "--existing") == (0, "", ""), "")
        commit(root, {default: "# x\n"}, "record")
        check("path-existing-with-one", run(root, "path", "--existing") == (0, default, ""), "")
        check("path-from-a-subfolder", run(root / "sub", "path") == (0, str(root.resolve() / default), ""),
              run(root / "sub", "path"))
        far = Path(t) / "team docs"
        rc, out, _ = run(root, "path", "--docs-dir", str(far))
        check("path-docs-dir", (rc, out) == (0, str(far / "plan/feat-a.md")), (rc, out))
        check("path-writes-nothing", not far.exists() and git(root, "status", "--porcelain") == "", "made a file")
        (root / "flow.config.json").write_text(json.dumps({"planPath": "b" * 320 + ".md"}))
        rc, out, err = run(root, "path")
        check("path-over-long-name-is-no-record", rc == 0 and "NO plan context" in err, (rc, err))
        (root / "flow.config.json").write_text("{}")
        git(root, "checkout", "-qb", "ünï/recherche")
        check("path-keeps-letters-of-any-alphabet", run(root, "path")[1] == "dev-docs/plan/ünï-recherche.md", run(root, "path"))
        git(root, "checkout", "-qb", "+++")
        check("path-names-an-unusable-branch", "has no letters" in run(root, "path")[2], run(root, "path"))
        git(root, "checkout", "-q", "--detach")
        rc = run(root, "path")
        check("path-without-a-branch-cannot-be-asked", rc[0] == 2 and "no branch is checked out" in rc[2], rc)


def test_stands_alone():
    """The page and its script are copied to other hosts, so the script may not need the rest of flow."""
    with tempfile.TemporaryDirectory() as t:
        lone = Path(t) / "lone"
        lone.mkdir()
        shutil.copy(RECORD, lone)
        root = git_repo(Path(t) / "r", {"x": "x"})
        rc = run(root, "path", script=lone / "record.py")
        check("stands-alone-and-asks", rc[:2] == (2, "") and "nobody has said" in rc[2], rc)
        (root / "flow.config.json").write_text("{}")
        rc = run(root, "path", script=lone / "record.py")
        check("stands-alone", rc[:2] == (0, "dev-docs/plan/main.md"), rc)


# ------------------------------------------------------------------------ check

def good(sha):
    """The page's own template, filled in. If the page's format drifts from the script, this fails."""
    text = re.search(r"```\n(# <feature>.*?)```", PAGE, re.S).group(1)
    for a, b in (("# <feature>", "# Search"), ("Branch: <branch>", "Branch: feat/a"),
                 ("<what they asked for>", "a PR"), ("<step> | waiting for <person>: <question>", "build"),
                 ('"<their exact words>", <who>, <YYYY-MM-DD>', '"yes, go", Sam, 2026-01-05'),
                 ("- [ ] <what someone can see happen>. *Verify:* <how>",
                  "- [x] `app search milk` prints two tasks. *Verify:* run it and count the lines."),
                 ("- <what you decided, and why>", "- Match on the name; tasks have no other text.")):
        assert a in text, f"the page's template no longer has {a!r}"
        text = text.replace(a, b)
    rows = [("plan", "fresh read"), ("build", "tests"), ("verify", "behavior")]
    rows += [("review", p) for p in ("correctness", "security", "coverage", "plan match")]
    table = "".join(f"| {s} | {p} | pass | {sha} | 12 tests, output in the PR |\n" for s, p in rows)
    table += "".join(f"| review | {p} | not needed | {sha} | no UI changed |\n" for p in ("accessibility", "design"))
    return text.replace("|---|---|---|---|---|\n", "|---|---|---|---|---|\n" + table)


def sub(pattern, repl):
    def edit(text):
        out = re.sub(pattern, lambda m: repl, text, count=1, flags=re.M | re.S)
        assert out != text, pattern
        return out
    return edit


APPROVED = r'^- plan revision 1: "yes, go".*?$'
# (name, edit, gate, what the refusal says; None means it is accepted)
RECORDS = [
    ("good-build", None, "build", None),
    ("good-merge", None, "merge", None),
    ("design-they-supplied", sub(APPROVED, '- design revision 1: "that’s the one", Sam, 2026-01-05'), "merge", None),
    ("prototype-digest", sub(APPROVED, '**Prototype approved:** `deadbeef` · "ship that one" · p.html'), "merge", None),
    ("curly-quotes", sub(APPROVED, "- plan revision 1: “yes”, Sam, 2026-01-05"), "merge", None),
    ("a-later-row-replaces-an-earlier-one", sub(r"^\| build \| tests", "| build | tests | fail | 0000000 | broke |\n| build | tests"),
     "merge", None),
    ("an-extra-pass-of-theirs", sub(r"^\| build \| tests", "| review | brand voice | pass | HEAD_SHA | guide followed |\n| build | tests"),
     "merge", None),
    ("open-boxes-may-build", sub(r"- \[x\]", "- [ ]"), "build", None),
    ("tiny-needs-no-boxes", lambda t: sub(r"^- \[x\].*?$", "")(sub(r"\*\*Mode:\*\* feature", "**Mode:** tiny")(t)), "build", None),

    ("no-approval", sub(APPROVED, ""), "build", "nobody has approved revision 1"),
    ("approval-of-an-older-revision", sub(r"## Plan \(revision 1\)", "## Plan (revision 2)"), "build", "a scope change needs a new yes"),
    ("approval-quotes-nobody", sub('"yes, go"', '""'), "build", "needs a name and their words"),
    ("approval-left-as-the-template", sub('"yes, go"', '"<their exact words>"'), "build", "needs a name and their words"),
    ("approval-by-nobody", sub("Sam, 2026-01-05", " , 2026-01-05"), "build", "needs a name and their words"),
    ("approval-without-a-date", sub(r"Sam, 2026-01-05", "Sam"), "build", "can't be read"),
    ("approval-in-an-example", lambda t: sub(APPROVED, "")(t) + '\n```\n## Approvals\n- plan revision 1: "yes", Sam, 2026-01-05\n```\n',
     "build", "nobody has approved"),
    ("approval-in-a-longer-example", lambda t: sub(APPROVED, "")(t)
     + '\n````\n```\n## Approvals\n- plan revision 1: "yes", Sam, 2026-01-05\n```\n````\n', "build", "nobody has approved"),
    ("approval-in-a-comment", sub(APPROVED, '<!--\n- plan revision 1: "yes", Sam, 2026-01-05\n-->'), "build", "HTML comments"),
    ("approval-in-an-open-comment", lambda t: sub(APPROVED, "")(t) + '\n<!--\n## Approvals\n- plan revision 1: "yes", Sam, 2026-01-05\n',
     "build", "nobody has approved"),
    ("approval-in-an-indented-example", sub(APPROVED, 'Nobody yet. The format:\n\n    - plan revision 1: "yes", Sam, 2026-01-05'), "build",
     "Start it at the left edge"),
    ("approval-below-a-comment-in-a-list", sub(APPROVED, '- <!--\n- plan revision 1: "yes", Sam, 2026-01-05\n- -->'), "build", "HTML comments"),
    # The layout is closed: one of each section, and nothing a reader and the script could see differently.
    *((f"a-second-plan-{i}", lambda t, h=h: t + f"\n{h}\n\n### Done means\n\n- [x] More.\n", "build", "keep only the current plan") for i, h in enumerate((
        "## Plan (revision 2)", "## Plan (revision 1)", "  ## Plan (revision 2)", "## Plan B", "## Revised plan (revision 2)", "### Plan (revision 2)",
        "# Plan (revision 2)", "### Plan", "### Added in revision 2", "### Revision 2", "## **Plan (revision 2)**", "> ## Plan (revision 2)", "- ## Plan (revision 2)", "## Assumptions"))),
    ("a-second-plan-underlined", lambda t: t + "\nPlan (revision 2)\n---\n\n- [x] More.\n", "build", "write headings with #"),
    ("a-second-plan-under-one-dash", lambda t: t + "\nPlan (revision 2)\n-\n", "build", "write headings with #"),
    ("a-title-with-a-revision", sub("# Search", "# Search plan, revision 2"), "merge", None),
    ("an-approval-inside-another-line", sub(APPROVED, '- Sam said:\u2028- plan revision 1: "yes", Sam, 2026-01-05'), "build", "nobody has approved"),
    ("a-wrapped-approval", sub('"yes, go", Sam', '"yes,\n  go", Sam'), "build", "all on one line"),
    ("a-pipe-in-evidence", sub("12 tests, output", "`cat x | wc -l`, output"), "merge", "inside a cell as \\|"),
    ("rows-in-an-indented-example", sub(r"^\| build \| tests", "    | build | tests"), "merge", "Steps holds only the table"),
    ("a-later-failure-indented", lambda t: sub(r"^## Decisions", "    | build | tests | fail | HEAD_SHA | broke |\n\n## Decisions")(t), "merge",
     "Steps holds only the table"),
    ("open-box-between-hidden-fences", sub(r"^- \[x\].*?$", "- [x] a\n\n<!--\n```\n-->\n- [ ] b\n<!--\n```\n-->"), "merge", "not ticked"),
    *((f"nothing-hides-{i}", lambda t, h=h: t + f"\n{h}\n", "merge", "can't hold code blocks") for i, h in enumerate((
        "<!-- a note -->", "text `<!--`", "```", "  ~~~", "- ```sh", "> ```", "<h2>Plan (revision 2)</h2>"))),
    ("a-rule-is-allowed", lambda t: t + "\n---\n\nNone, `x` and ``y``.\n", "merge", None),
    ("windows-line-endings", lambda t: t.replace("\n", "\r\n"), "merge", None),
    # Anything like a box that the page's own shape doesn't cover.
    *((f"box-{i}", sub(r"^(?=- \[x\])", f"{h} not done\n"), "build", "write a \"Done means\" line as") for i, h in enumerate((
        "1. [ ]", "- [ ] ", "- [ ]\t", "-[ ]", "- []", "[ ]", "> - [ ]", "- [-]", "- [  ]", "- ☐"))),
    ("a-nested-open-box", sub(r"^(?=### Assumptions)", "  - [ ] not done\n\n"), "merge", "not ticked"),
    ("a-link-is-not-a-box", sub(r"^(?=### Assumptions)", "- [x](https://example.com)\n\n"), "merge", None),
    *((f"failing-{s}-{p}", sub(r"^\| build \| tests", f"| {s} | {p} | fail | HEAD_SHA | no |\n| build | tests"), g, "is fail")
      for s, p, g in (("merge", "ci", "merge"), ("approval", "legal", "merge"), ("approval", "legal", "build"), ("approval", "the person", "build"))),
    ("the-person-said-no-in-their-own-word", sub(r"^\| build \| tests", "| approval | the person | rejected | - | - |\n| build | tests"), "build", "use one of"),
    ("only-the-person's-row-may-be-unknown", sub(r"^\| build \| tests", "| approval | legal | unknown | - | - |\n| build | tests"), "build", "is unknown"),
    ("a-row-for-the-person", sub(r"^\| build \| tests", "| approval | the person | pass | HEAD_SHA~1 | yes |\n| merge | the person | unknown | - | - |\n"
                                 "| build | tests"), "merge", None),
    ("their-own-early-step-doesn't-age", sub(r"^\| build \| tests", "| kickoff | call | pass | FIRST_SHA | notes |\n| build | tests"), "merge", None),
    *((f"low-{i}", sub(r"^- \*\*HIGH.*?$", h), "build", "LOW-confidence") for i, h in enumerate((
        "- **LOW** · x", "- LOW: x", "Confidence: LOW", "confidence: low", "- Db scales (**LOW**)", "**LOW** · db", "| db scales | LOW |",
        "- **LOW→HIGH** · Sam confirmed", "1. low · x", "- **HIGH** · x\n1. Low: y", "> low · x", "1. **Low** · x", "**Low** · x"))),
    *((f"low-under-another-heading-{i}", sub(r"^(?=### Assumptions)", h + "\n\n"), "build", "LOW-confidence") for i, h in enumerate((
        "**Assumptions**\n\n- **LOW** · x", "Confidence: low", "### Risks\n\n- **LOW** · nobody checked"))),
    ("low-in-an-open-question", lambda t: t + "\nConfidence: LOW\n", "build", "LOW-confidence"),
    ("nothing-is-assumed", sub(r"^- \*\*HIGH.*?$", "- none"), "build", None),
    ("none-is-the-whole-item", sub(r"^- \*\*HIGH.*?$", "- None of the APIs is rate limited, I think"), "build", "needs a rating"),
    ("low-is-a-risk's-size", sub(r"^### Assumptions", "A **low** stock badge reads **LOW STOCK**.\n\n### Risks\n\n- **Low** · slow\n\n| slow | **Low** |\n\n### Assumptions"),
     "build", None),
    ("a-wrapped-line-may-start-with-low", sub(r"^(- \*\*HIGH.*?)$", "- **HIGH** · traffic stays\n  low: under 5 rps"), "build", None),
    ("assumptions-under-bold-text", sub(r"^### Assumptions\n\n- \*\*HIGH\*\*", "**Assumptions**\n\n1. low"), "build", "no `### Assumptions` heading"),
    ("a-numbered-assumption-with-no-rating", sub(r"- \*\*HIGH\*\*", "1. it"), "build", "needs a rating"),
    ("a-spike-needs-neither-list", lambda t: sub(r"^### Done means.*?(?=^## Steps)", "")(sub(r"\*\*Mode:\*\* feature", "**Mode:** spike")(t)), "build", None),
    ("low-in-another-assumptions-list", sub(r"^### Assumptions\n\n- \*\*HIGH", "### Assumptions and risks\n\n- **LOW"), "build", "LOW-confidence"),
    ("an-assumption-with-no-rating", sub(r"- \*\*HIGH\*\*", "- it"), "build", "needs a rating"),
    ("low-is-a-word-elsewhere", lambda t: sub(r"- \*\*HIGH\*\*", "- **HIGH**, LOW-risk")(sub("What's in", "\n- LOW stock shows a badge\n- **Low stock** too\n\n| risk | low |\n\nWhat's in")(t)), "build", None),
    ("another-branch", sub("Branch: feat/a", "Branch: feat/b"), "build", "this record is for branch"),
    ("no-next-line", sub(r"^Next: build$", ""), "build", "where to continue"),
    ("no-plan", sub(r"## Plan \(revision 1\)", "## Plan"), "build", "no `## Plan (revision N)`"),
    ("no-checkboxes", sub(r"^- \[x\].*?$", "It works."), "build", "no \"Done means\" checkboxes"),
    ("a-spike-needs-none", lambda t: sub(r"^- \[x\].*?$", "It works.")(sub(r"^\*\*Mode:\*\* feature", "**Mode:** `spike`")(t)), "build", None),
    ("two-modes-excuse-nothing", lambda t: sub(r"^- \[x\].*?$", "It works.")(sub(r"^\*\*Mode:\*\* feature", "**Mode:** spike\n**Mode:** feature")(t)),
     "build", "no \"Done means\" checkboxes"),
    ("missing-pass", sub(r"^\| review \| security.*?\n", ""), "merge", "review: no row for `security`"),
    ("fail", sub(r"tests \| pass", "tests | fail"), "merge", "`tests` is fail"),
    ("unknown", sub(r"tests \| pass", "tests | unknown"), "merge", "`tests` is unknown"),
    ("fail-in-a-step-of-theirs", sub(r"^\| build \| tests", "| brand | voice | fail | HEAD_SHA | two notes |\n| build | tests"),
     "merge", "brand: `voice` is fail"),
    ("a-failing-prototype", sub(r"^\| build \| tests", "| prototype | design | fail | HEAD_SHA | no empty state |\n| build | tests"),
     "build", "prototype: `design` is fail"),
    ("a-word-of-their-own", sub(r"tests \| pass", "tests | looks good"), "merge", "use one of"),
    ("no-evidence", sub(r"(?<=tests \| pass \| HEAD_SHA \| )12 tests, output in the PR", "-"), "merge", "counts as unknown"),
    ("not-needed-without-a-reason", sub("no UI changed", ""), "merge", "no reason"),
    ("commit-nobody-has", sub(r"(?<=tests \| pass \| )HEAD_SHA", "0123456"), "merge", "can't be compared"),
    ("short-row", sub(r"^\| build \| tests.*?$", "| build | tests | pass |"), "merge", "5 cells a row"),
    ("open-boxes-may-not-merge", sub(r"- \[x\]", "- [ ]"), "merge", "not ticked"),
]


def test_check():
    with tempfile.TemporaryDirectory() as t:
        root = git_repo(Path(t) / "r", {"app.py": "1\n", "docs/history/README.md": "h\n",
                                        "flow.config.json": '{"planPath": "docs/plan.md", "historyPath": "docs/history"}'})
        git(root, "checkout", "-qb", "feat/a")
        first = git(root, "rev-parse", "--short", "HEAD")
        commit(root, {"app.py": "2\n"}, "build")
        sha = git(root, "rev-parse", "--short", "HEAD")
        path = root / "docs/plan/feat-a.md"
        path.parent.mkdir()

        os.chdir(root)              # record.py asks git about the folder it runs in
        for name, edit, gate, want in RECORDS:
            text = good("HEAD_SHA")
            text = (edit(text) if edit else text).replace("HEAD_SHA", sha).replace("FIRST_SHA", first)
            got = record.check(text, gate)
            check(f"check-{name}", any(want in g for g in got) if want else not got, got)
        for name, text, want in (("good", good(sha), 0), ("no-approval", sub(APPROVED, "")(good(sha)), 1)):
            f = Path(t) / f"{name}.md"
            f.write_text(text, encoding="utf-8")
            as_file, as_text = run(root, "check", str(f), "--for", "build"), run(root, "check", "-", "--for", "build", text=text)
            check(f"check-{name}-same-from-a-file-and-from-text", as_file == as_text and as_file[0] == want, (as_file, as_text))

        # What makes a row old: code does, writing the docs doesn't.
        path.write_text(good(sha), encoding="utf-8")
        check("check-finds-this-branch's-record", run(root, "check", "--for", "merge")[0] == 0, run(root, "check", "--for", "merge"))
        commit(root, {"docs/history/2026-01-05-x.md": "h\n"}, "docs")
        check("docs-do-not-make-a-row-old", run(root, "check", "--for", "merge")[0] == 0, run(root, "check", "--for", "merge"))
        (root / "new.py").write_text("x\n")
        rc, out, _ = run(root, "check", "--for", "merge")
        check("uncommitted-code-makes-rows-old", rc == 1 and "out of date" in out and "new.py" in out, out)
        check("old-rows-do-not-block-building", run(root, "check", "--for", "build")[0] == 0, "")
        # Moving code into a docs folder is still a change to the code.
        (root / "new.py").unlink()
        git(root, "mv", "app.py", "docs/history/app.py")
        rc, out, _ = run(root, "check", "--for", "merge")
        check("a-rename-into-docs-makes-rows-old", rc == 1 and "such as app.py" in out, out)
        git(root, "mv", "docs/history/app.py", "app.py")
        # Docs count as docs in the default places too, with nothing configured.
        far = Path(t) / "docs"
        (far / "plan").mkdir(parents=True)
        shutil.move(str(path), str(far / "plan/feat-a.md"))
        commit(root, {"flow.config.json": "{}"}, "empty config")
        sha = git(root, "rev-parse", "--short", "HEAD")
        (far / "plan/feat-a.md").write_text(good(sha), encoding="utf-8")
        commit(root, {"dev-docs/history/2026-01-06-x.md": "h\n", "changelog/2026-01-06-x.md": "n\n"}, "docs")
        rc = run(root, "check", "--for", "merge", "--docs-dir", str(far))
        check("default-doc-places-and-docs-dir", rc[0] == 0, rc)
        shutil.copytree(far, root / "handbook")
        commit(root, {}, "docs folder in the repo")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("docs-dir-in-the-repo-is-docs", rc[0] == 0, rc)
        # So do the pictures a person decides from, in the folder beside the record. Anywhere else, a picture is part
        # of the app, even in a docs folder.
        commit(root, {"handbook/plan/feat-a/after.png": "p\n"}, "picture")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("ship's-screenshots-do-not-make-a-row-old", rc[0] == 0, rc)
        for other in ("logo.png", "handbook/logo.png", "handbook/plan/nobody/a.png", "handbook/plan/feat-a/after.js"):
            (root / other).parent.mkdir(exist_ok=True)
            (root / other).write_text("p\n")
            rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
            check(f"any-other-file-does:{other}", rc[0] == 1 and other in rc[1], rc)
            (root / other).unlink()
        # The lessons ship saves are its own writing too. A name git would print in quotes is still the file it is.
        (root / ".flow-lessons").mkdir()
        (root / ".flow-lessons/a.json").write_text("{}\n")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("saved-lessons-do-not-make-a-row-old", rc[0] == 0, rc)
        (root / ".flow-lessons/run.py").write_text("x\n")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("a-script-beside-them-does", rc[0] == 1 and ".flow-lessons/run.py" in rc[1], rc)
        (root / ".flow-lessons/run.py").unlink()
        (root / "changelog/index.html").write_text("x\n")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("so-does-a-web-page-in-a-docs-folder", rc[0] == 1 and "changelog/index.html" in rc[1], rc)
        (root / "changelog/index.html").unlink()
        for odd in ('ch"ange.py', "changelog/é \"x\".md"):
            (root / odd).write_text("x\n")
            rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
            check(f"an-odd-name-is-read-as-it-is-{odd}", (rc[0] == 1 and odd in rc[1]) if odd.endswith(".py") else rc[0] == 0, rc)
            (root / odd).unlink()
        # Only doc files count as docs there.
        (root / "changelog/run.py").write_text("x\n")
        rc = run(root, "check", "--for", "merge", "--docs-dir", "handbook")
        check("code-in-a-docs-folder-makes-rows-old", rc[0] == 1 and "changelog/run.py" in rc[1], rc)
        (root / "changelog/run.py").unlink()
        check("list-docs-dir", run(root, "list", "--docs-dir", str(far))[1] == f"feat-a · build · {far}/plan/feat-a.md",
              run(root, "list", "--docs-dir", str(far)))
        rc = run(root, "check", "--for", "merge")
        check("check-without-a-record-says-what-to-do", rc[0] == 2 and "create that file" in rc[2] and "record.py list" in rc[2], rc)
        git(root, "checkout", "-q", "--detach")
        rc = run(root, "check", "--for", "merge")
        check("check-without-a-branch-says-so", rc[0] == 2 and "no branch is checked out" in rc[2], rc)
        rc = run(root, "check", "-", "--for", "build", text=good(sha))
        check("a-record-can't-be-matched-without-a-branch", rc[0] == 1 and "can't be matched" in rc[1], rc)


def test_a_hostile_record():
    """A record can arrive on a branch nobody has read: it may not stall the check, drive the terminal, or point elsewhere."""
    with tempfile.TemporaryDirectory() as t:
        root = git_repo(Path(t) / "r", {"app.py": "1\n", "flow.config.json": "{}"})
        git(root, "checkout", "-qb", "feat/a")
        os.chdir(root)
        ready = good(git(root, "rev-parse", "--short", "HEAD"))
        for name, line in (("spaces", '- plan revision 1: "yes",' + " " * 60000), ("quotes", '- plan revision 1: ' + '"' * 60000),
                           ("commas", '- plan revision 1: ' + '",' * 30000), ("marks", "- 1. > " * 10000), ("hashes", "#" * 60000), ("box", "- [" + " " * 60000), ("plans", "### " + "plan " * 12000)):
            start = time.monotonic()
            got = record.check(sub(APPROVED, line)(ready), "build")
            record.check(sub(r"^- \[x\]", line + "\n- [x]")(ready), "build")
            check(f"hostile-{name}-is-quick", got and time.monotonic() - start < 2, time.monotonic() - start)
        rc, out, _ = run(root, "check", "-", "--for", "merge", text=ready + "\n## \x1b[2Jx\n"
                         + "| \x1b]0;x\x07 | a | fail | b | c |\n")
        rows_ = run(root, "check", "-", "--for", "merge", text=sub(r"^\| build", "| bu\x1b[2Jild | a | fail | b | c |\n| build")(ready))[1]
        check("hostile-control-characters-are-dropped", rc == 1 and "[2Jx" in out and "bu[2jild" in rows_
              and "\x1b" not in out + rows_ and "\x07" not in out, repr(out + rows_))
        away = Path(t) / "away"
        away.mkdir()
        (away / "feat-a.md").write_text(ready, encoding="utf-8")
        (root / "dev-docs").mkdir()
        (root / "dev-docs/plan").symlink_to(away)
        for gate in ("build", "merge"):
            rc, out, err = run(root, "check", "--for", gate)
            check(f"a-record-outside-the-repo-is-refused-{gate}", rc == 2 and out == "" and "somewhere outside" in err, (rc, out, err))
        rc, out, err = run(root, "path")
        check("a-record-outside-the-repo-is-never-named", rc == 2 and out == "" and "somewhere outside" in err, (rc, out, err))
        (away / "plan").mkdir()
        shutil.copy(away / "feat-a.md", away / "plan")
        check("docs-dir-may-be-outside", run(root, "check", "--for", "build", "--docs-dir", str(away))[0] == 0, "")


def test_ship_drafts_when_the_record_says_no():
    """The record's answer has to reach the PR, not only the terminal: "no" is an entry on ship's draft manifest."""
    ship = (FLOW / "skills/ship/SKILL.md").read_text(encoding="utf-8")
    block, triage = record_block(ship), FLOW / "skills/ship/lib/manifest-triage.py"
    other = "- [coverage] retry isn't covered — needs: declare + fence — confidence: LOW — candidate resolutions: none\n"
    with tempfile.TemporaryDirectory() as t:
        root = git_repo(Path(t) / "r", {"app.py": "1\n", "flow.config.json": "{}"})
        git(root, "checkout", "-qb", "feat/a")
        commit(root, {"app.py": "2\n"}, "build")
        ready = good(git(root, "rev-parse", "--short", "HEAD"))
        manifest = Path(run(root, "manifest-path", "--branch", "feat/a", script=triage)[1])

        def ship_says(record_text):
            if record_text:
                (root / "dev-docs/plan").mkdir(parents=True, exist_ok=True)
                (root / "dev-docs/plan/feat-a.md").write_text(record_text, encoding="utf-8")
            p = subprocess.run(["bash", "-c", block], cwd=root, capture_output=True, text=True,
                               env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(FLOW)})
            out = json.loads(run(root, "classify", "--entries-file", str(manifest), "--branch", "feat/a", script=triage)[1])
            return p.returncode, out["verdict"], [(e["kind"], e["finding"]) for e in out["entries"]]
        for name, text, want in (("no-record", None, "no record at"),
                                 ("a-failing-pass", sub(r"tests \| pass", "tests | fail")(ready), "`tests` is fail")):
            for again in ("", "-again"):
                rc, verdict, entries = ship_says(text)
                check(f"ship-drafts-on-{name}{again}", rc == 0 and verdict != "READY" and len(entries) == 1
                      and entries[0][0] == "record" and want in entries[0][1], (rc, verdict, entries))
        manifest.write_text(manifest.read_text(encoding="utf-8") + other, encoding="utf-8")
        rc, verdict, entries = ship_says(ready)
        check("ship-drops-the-record's-old-entry-only", [k for k, _ in entries] == ["coverage"], entries)
        manifest.write_bytes(b"- [record] old\n" + other.encode().replace(b"retry", b"re\0try"))
        rc, verdict, entries = ship_says(ready)
        check("ship-keeps-an-entry-with-odd-bytes", verdict != "READY" and [k for k, _ in entries] == ["coverage"], (rc, verdict, entries))
        # A cloned branch can plant a link where flow writes.
        victim = Path(t) / "victim"
        victim.write_text("keep\n")
        manifest.unlink()
        manifest.symlink_to(victim)
        p = subprocess.run(["bash", "-c", block], cwd=root, capture_output=True, text=True, env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(FLOW)})
        rc = run(root, "init-run", "--branch", "feat/a", script=triage)
        check("ship-doesn't-write-through-a-link", p.returncode == 1 and rc[0] == 2 and "is a symlink" in p.stderr
              and victim.read_text() == "keep\n", (p, rc))
        manifest.unlink()
        manifest.write_text("", encoding="utf-8")
        check("ship-is-ready-when-the-record-is", ship_says(ready) == (0, "READY", []), ship_says(ready))


def test_other_engines_read_the_template():
    """One record, several readers: the criteria extractor and the prototype gate parse the same file."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "r.md"
        f.write_text(good("abc1234").replace("[x]", "[ ]"), encoding="utf-8")
        p = subprocess.run([sys.executable, str(FLOW / "skills/verify-build/lib/extract-criteria.py"), str(f)],
                           capture_output=True, text=True)
        check("criteria-extractor-reads-it", p.returncode == 0 and "app search milk" in p.stdout, p.stdout + p.stderr)
        p = subprocess.run([sys.executable, str(FLOW / "skills/prototype/lib/prototype-gate.py"), "gate-execute",
                            "--plan", str(f)], capture_output=True, text=True)
        check("prototype-gate-reads-it", p.returncode == 0, p.stdout + p.stderr)


# ------------------------------------------------------------------------- list

def test_list():
    with tempfile.TemporaryDirectory() as t:
        up = git_repo(Path(t) / "up", {"a": "a\n", "flow.config.json": "{}"})
        for branch, nxt in (("feat/one", "waiting for Sam: approve?"), ("feat/two", "build\x1b[2J"), ("done", "nothing")):
            git(up, "checkout", "-qb", branch, "main")
            commit(up, {f"dev-docs/plan/{branch.replace('/', '-')}.md": f"# x\n\nBranch: {branch}\nNext: {nxt}\n"}, branch)
        git(up, "checkout", "-qb", "no-record", "main")
        commit(up, {"b": "b\n"}, "b")
        git(up, "checkout", "-q", "main")
        git(up, "merge", "-q", "--squash", "done")
        commit(up, {}, "done (squashed)")
        root = Path(t) / "clone"
        git(t, "clone", "-q", str(up), str(root))
        rc, out, _ = run(root, "list")
        check("list", rc == 0 and out.splitlines() == [
            "feat/one · waiting for Sam: approve? · dev-docs/plan/feat-one.md",
            "feat/two · build[2J · dev-docs/plan/feat-two.md"], repr(out))
        # A later revision under a branch name the default branch already has a record for.
        git(up, "checkout", "-q", "done")
        commit(up, {"dev-docs/plan/done.md": "# x\n\nBranch: done\nNext: plan again\n"}, "again")
        git(root, "fetch", "-q")
        check("list-shows-a-record-that-moved-on", "done · plan again" in run(root, "list")[1], run(root, "list"))
        for b in ("feat/one", "feat/two", "done"):
            git(root, "update-ref", "-d", f"refs/remotes/origin/{b}")
        check("list-empty-says-so", "no record is in flight" in run(root, "list")[1], run(root, "list"))
        git(root, "remote", "remove", "origin")
        check("list-without-a-remote-cannot-be-asked", run(root, "list")[0] == 2, run(root, "list"))


# --------------------------------------------- nobody works out the plan's path another way

INLINE = re.compile(r"\.planPath\b(?!`)|[\"']planPath[\"']|resolve-doc-slot\.sh[^\n]*\bplanPath\b|\bsh \"\$R\" planPath\b")
READERS = ("ship", "ship-spike", "verify-build", "audit-coverage", "critique-plan", "autoplan", "prototype",
           "gate", "orchestrate", "general", "plan-discipline", "documentation")


def test_no_inline_plan_reads():
    hits, seen = [], 0
    for p in sorted((FLOW / "skills").rglob("*")):
        if p.suffix not in (".md", ".py", ".sh") or p == RECORD:
            continue
        seen += 1
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            # A slot table row names the slot to a person; it reads nothing.
            if INLINE.search(line) and not line.startswith("| `"):
                hits.append(f"{p.relative_to(FLOW)}:{n}: {line.strip()[:100]}")
    check("lint-looked-at-files", seen > 60, seen)
    check("no-inline-plan-reads", not hits, "\n    " + "\n    ".join(hits))
    for old in ("PLAN=$(jq -r '.planPath // \"dev-docs/plan.md\"' flow.config.json)", 'cfg.get("planPath")',
                '[ -f "$R" ] && sh "$R" planPath dev-docs/plan.md', 'sh lib/resolve-doc-slot.sh planPath dev-docs/plan.md'):
        check(f"lint-detects: {old[:40]}", bool(INLINE.search(old)), "missed")
    for name in READERS:
        text = (FLOW / f"skills/{name}/SKILL.md").read_text(encoding="utf-8")
        check(f"reads-the-record-{name}", "flow/lib/record.py" in text, "doesn't call record.py")


def test_plan_reviews_read_the_record():
    """`extract_session.py --mode plan` is what every plan reviewer runs. No document named: this branch's record."""
    script = FLOW / "scripts/extract_session.py"

    def extract(cwd, *args):
        p = subprocess.run([sys.executable, str(script), "--mode", "plan", *args], cwd=cwd, capture_output=True, text=True,
                           env={**os.environ, "HOME": str(cwd), "CLAUDE_CODE_SESSION_ID": ""})
        return p.returncode, p.stdout + p.stderr
    with tempfile.TemporaryDirectory() as t:
        root = git_repo(Path(t) / "r", {"sub/x": "x", "other.md": "# other plan\n", "flow.config.json": "{}"})
        rc, out = extract(root)
        check("review-without-a-record-uses-the-session", "Session file not found" in out, (rc, out[:200]))
        commit(root, {"dev-docs/plan/main.md": "# the record's plan\n"}, "record")
        for where in (root, root / "sub"):
            rc, out = extract(where)
            check(f"review-reads-the-record-from-{where.name}", rc == 0 and "the record's plan" in out, (rc, out[:300]))
        rc, out = extract(root, "--plan-file", "other.md")
        check("a-named-document-wins", rc == 0 and "other plan" in out and "the record's plan" not in out, (rc, out[:300]))
        (root / "dev-docs/plan/main.md").unlink()
        (Path(t) / "secret.md").write_text("secret\n")
        (root / "dev-docs/plan/main.md").symlink_to(Path(t) / "secret.md")
        rc, out = extract(root)
        check("a-record-linked-out-of-the-repo-is-refused", "somewhere outside this repo, so it isn't used" in out and "secret\n" not in out, (rc, out[:300]))


def main():
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{name} raised {type(exc).__name__}: {exc}")
    for f in failures:
        print(f"[record-evals] FAIL {f}")
    print(f"[record-evals] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
