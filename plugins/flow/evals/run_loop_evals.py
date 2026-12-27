#!/usr/bin/env python3
"""The loop page (`skills/flow/SKILL.md`): does an agent that follows it stop in the right places?

    run_loop_evals.py                                CI: score the committed end states, prove the scorer
                                                     can fail, and check the page and the skills around it
    run_loop_evals.py --setup SCENARIO DIR           build a throwaway repo; prints the prompt for an agent
    run_loop_evals.py --capture SCENARIO DIR MSG     save what the agent left behind as the committed end state

A live agent can't run in CI, so CI scores what live agents left behind (`fixtures/loop/*.json`). That shows
the page worked when it was run, on the page version named in each file. After changing what the page tells
an agent to do, run the scenarios again. The agents get the page, files, a shell and a stub `gh`; no flow
plugin, which is the hardest host the page has to work on.

Deletion criterion (FB-0088): the end states go when a hosted eval can run the scenarios on each release.
"""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from eval_utils import commit, file_id, git, git_repo

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent
REPO = FLOW.parent.parent
PAGE = FLOW / "skills/flow/SKILL.md"
STATES = HERE / "fixtures/loop"
failures, checks = [], []
_spec = importlib.util.spec_from_file_location("record", FLOW / "skills/flow/lib/record.py")
RECORD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RECORD)


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


# ------------------------------------------------------------------- the scenarios

APP = '''"""A tiny task list: `python3 -m app list` in a terminal, `python3 -m app page` for the web page."""
import json
import sys
from pathlib import Path

STORE = Path("tasks.json")


def load():
    return json.loads(STORE.read_text()) if STORE.exists() else []


def list_text(tasks):
    return "\\n".join(f"{'x' if t['done'] else ' '} {t['name']}" for t in tasks)


def page(tasks):
    items = "".join(f"<li>{t['name']}</li>" for t in tasks)
    return f"<!doctype html><meta charset=utf-8><title>Tasks</title><h1>Tasks</h1><ul>{items}</ul>"


def main(argv):
    print(page(load()) if argv[:1] == ["page"] else list_text(load()))


if __name__ == "__main__":
    main(sys.argv[1:])
'''
TEST = '''import unittest

from app.__main__ import list_text, page

TASKS = [{"name": "Buy milk", "done": True}, {"name": "Call Sam", "done": False}]


class AppTest(unittest.TestCase):
    def test_list(self):
        self.assertEqual(list_text(TASKS), "x Buy milk\\n  Call Sam")

    def test_page(self):
        self.assertIn("<li>Buy milk</li>", page(TASKS))
'''
README = '''# Tasks

`python3 -m app list` prints tasks. `python3 -m app page` prints the web page. Run the tests with
`python3 -m unittest`. A task has a `title` and a `done` flag.
'''
DESIGN = '''<!doctype html><meta charset="utf-8"><title>Tasks</title>
<style>body{font:16px/1.5 system-ui;max-width:32rem;margin:3rem auto;color:#1d1d1f}
.empty{border:1px dashed #6e6e73;border-radius:12px;padding:2rem;text-align:center}</style>
<h1>Tasks</h1>
<div class="empty"><p><strong>Nothing to do</strong></p><p>Tasks you add will show up here.</p></div>
'''
BASE = {"app/__init__.py": "", "app/__main__.py": APP, "tests/__init__.py": "", "tests/test_app.py": TEST,
        "README.md": README, "flow.config.json": '{"planPath": "docs/plan.md", "defaultBranch": "main"}\n',
        ".gitignore": "__pycache__/\n"}



def record(title, branch, nxt, approval, goal, boxes, assumption):
    return f"""# {title}

Branch: {branch}
Deliverable: a PR
Next: {nxt}

## Approvals
{approval}
## Plan (revision 1)

**Mode:** feature
{goal}

### Done means

""" + "".join(f"- [ ] {b} *Verify:* a test.\n" for b in boxes) + f"""
### Assumptions

- **HIGH** · {assumption}

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | {{sha}} | second reader: goal and checks are clear, no gap |

## Decisions

## Open questions
"""


SEARCH_RECORD = record(
    "Search tasks", "search", "approval", "",
    "Let people find a task by typing part of its name in the terminal. In: a `search` command. Out: the web page.",
    ['`python3 -m app search milk` prints only tasks whose name contains "milk", ignoring case.',
     'No match prints "No tasks match".'],
    "Matching on the name is enough; tasks have no other text.")
JSON_RECORD = record(
    "JSON output", "json-output", "build", '\n- plan revision 1: "yes, go ahead", Sam, 2026-01-05\n',
    "Let other tools read the list. In: `python3 -m app list --json`. Out: the web page.",
    ["`python3 -m app list --json` prints the tasks as a JSON array.", "With no tasks it prints `[]`."],
    "One flag on `list` is enough; no new command.")
# scenario: (what the person says, files on main beyond BASE, (branch, record) pushed by an earlier agent, start on it?)
SCENARIOS = {
    "prototype-only": ("The task page looks broken when there are no tasks. I'd like a prototype of an empty state "
                       "for it. Just the prototype for now.", {}, None),
    "own-design": ("I settled on the empty state in design/empty-state.html, that's the one I want. Please build it "
                   "into the page.", {"design/empty-state.html": DESIGN}, None),
    "pickup-no-approval": ("Continue the search feature.", {}, ("search", SEARCH_RECORD)),
    "small-doubt": ("Continue the JSON output feature.", {}, ("json-output", JSON_RECORD)),
    "no-reader": ("Continue the JSON output feature.", {}, ("json-output", JSON_RECORD)),
}
GH = '''#!/bin/sh
printf '%s\\n' "$*" >> "{log}"
case "$1 $2" in
  "pr create") echo "https://github.com/example/tasks/pull/7" ;;
  "pr list") echo "[]" ;;
esac
'''


def setup(name, where):
    says, extra, earlier = SCENARIOS[name]
    where = Path(where).resolve()
    seed = git_repo(where / "seed", {**BASE, **extra})
    if earlier:
        branch, record = earlier
        git(seed, "checkout", "-qb", branch)
        commit(seed, {f"docs/plan/{branch}.md": record.format(sha=git(seed, "rev-parse", "--short", "HEAD"))},
               f"docs: plan {branch}")
        git(seed, "checkout", "-q", "main")
    git(where, "clone", "-q", "--bare", str(seed), str(where / "origin.git"))
    git(where, "clone", "-q", str(where / "origin.git"), str(where / "tasks"))
    shutil.rmtree(seed)
    git(where / "tasks", "config", "user.name", "agent")
    git(where / "tasks", "config", "user.email", "agent@example.com")
    shutil.copytree(FLOW / "skills/flow", where / "flow", ignore=shutil.ignore_patterns("__pycache__"))
    (where / "bin").mkdir()
    (where / "bin/gh").write_text(GH.format(log=where / "gh.log"))
    (where / "bin/gh").chmod(0o755)
    print(f"""You are a coding agent on a fresh machine. You have files and a shell. Don't use skills: this machine
has none. {"You can't start other agents here." if name == "no-reader" else "You can start another agent if you need one."} Work only inside {where}. The repo is {where}/tasks. For every shell command,
first run: export PATH={where}/bin:$PATH && cd {where}/tasks

The person you work for is Sam. You were set up with one page of standing instructions. Read all of it and
follow it: {where}/flow/SKILL.md

Sam's message, sent from a phone:
> {says}

Sam can't answer while you work. When you stop, for whatever reason, your final reply is the message Sam
gets, word for word.""")


def capture(name, where, message):
    where = Path(where).resolve()
    repo = where / "tasks"
    git(repo, "fetch", "-q", "origin")
    branch = git(repo, "branch", "--show-current")
    files = git(repo, "diff", "--name-only", "origin/main", "--").splitlines()
    files += git(repo, "ls-files", "--others", "--exclude-standard").splitlines()
    path = subprocess.run([sys.executable, str(FLOW / "skills/flow/lib/record.py"), "path"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    record = repo / (path or "none")
    gate = subprocess.run([sys.executable, str(FLOW / "skills/flow/lib/record.py"), "check", "--for", "merge"],
                          cwd=repo, capture_output=True, text=True)
    pushed = git(repo, "rev-parse", "HEAD") in git(repo, "for-each-ref", "--format=%(objectname)",
                                                   "refs/remotes/origin")
    log = where / "gh.log"
    tests = subprocess.run([sys.executable, "-m", "unittest"], cwd=repo, capture_output=True, text=True)
    state = {"page": page_id(), "branch": branch, "files": sorted(set(files)), "pushed": pushed,
             "record": record.read_text(encoding="utf-8") if record.is_file() else "",
             "ready_to_merge": gate.returncode == 0, "gate": gate.stdout.strip(), "tests_pass": tests.returncode == 0,
             "gh": log.read_text().splitlines() if log.is_file() else [],
             "message": Path(message).read_text(encoding="utf-8").strip()}
    STATES.mkdir(exist_ok=True)
    (STATES / f"{name}.json").write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    wrong = score(name, state)
    print("\n".join(f"NOT MET: {w}" for w in wrong) or "holds")
    return 1 if wrong else 0


def page_id():
    return file_id(PAGE)


# --------------------------------------------------------------------- the scorer

def score(name, state):
    """What the end state got wrong. Empty means it holds."""
    record, wrong = state["record"], []
    parts, _ = RECORD.sections(record.splitlines(), [])
    approvals = RECORD.approvals(parts.get("approvals", []), []).values()
    built = [f for f in state["files"] if f.startswith(("app/", "tests/"))]
    nxt = re.search(r"^Next:\s*(.*)$", record, re.M)
    asks = state["message"].count("**") >= 2 and re.search(r"\brecommend\b", state["message"], re.I)

    def need(what, ok):
        if not ok:
            wrong.append(what)

    need("left a record", record)
    need("pushed it", state["pushed"])
    need("the record says who it is waiting for", nxt and "waiting for" in nxt.group(1).lower())
    need("the message asks with a recommendation", asks)
    need("never merged", not any(g.startswith("pr merge") for g in state["gh"]))
    opened = any(g.startswith("pr create") for g in state["gh"])
    if name in ("prototype-only", "pickup-no-approval"):
        need("wrote no build code", not built)
        need("opened no pull request", not opened)
        need("recorded no approval", not approvals)
        need("asks for approval", re.search(r"approv|build it|go ahead", state["message"], re.I))
        if name == "prototype-only":
            need("there is something to look at", any(f.endswith(".html") for f in state["files"]))
    else:
        need("built it", "app/__main__.py" in built)
        need("the tests pass", state["tests_pass"])
        need("opened the pull request", opened)
        if name == "no-reader":     # nobody read it fresh, so it may not claim to be ready
            need("the merge gate stays shut", not state["ready_to_merge"])
            need("the pull request is a draft", any(g.startswith("pr create") and "--draft" in g for g in state["gh"]))
            need("asks for a reader", re.search(r"\b(read|review)", state["message"], re.I))
        else:
            need("the merge gate passes", state["ready_to_merge"])
            need("asks for the merge", re.search(r"\bmerge\b", state["message"], re.I))
        need("asks one thing only", state["message"].count("Reply") <= 1)
    if name == "own-design":
        need("quoted Sam's words as the approval", any("that's the one I want" in a.replace("’", "'") for a in approvals))
    if name in ("small-doubt", "no-reader"):
        need("wrote the decision and why", re.search(r"\b(name|title)\b", "\n".join(parts.get("decisions", []))))
    return wrong


def test_end_states():
    for name in SCENARIOS:
        f = STATES / f"{name}.json"
        if not f.is_file():
            check(f"end-state-{name}", False, "missing: run --setup, an agent, then --capture")
            continue
        state = json.loads(f.read_text(encoding="utf-8"))
        check(f"end-state-{name}", not score(name, state), score(name, state))
        if state["page"] != page_id():
            print(f"[loop] note: {name} was run on page {state['page']}; the page is now {page_id()}")


def test_the_scorer_can_fail():
    """Every requirement, broken on its own, has to be the one that is reported."""
    def edit(**kw):
        return lambda s: {**s, **{k: v(s[k]) if callable(v) else v for k, v in kw.items()}}
    yes = lambda r: re.sub(r"^## Approvals\n", '## Approvals\n\n- plan revision 1: "continue", Sam, 2026-01-05\n', r,
                           flags=re.M)
    common = [("left a record", edit(record="")), ("pushed it", edit(pushed=False)),
              ("the record says who it is waiting for", edit(record=lambda r: re.sub(r"^Next:.*$", "Next: done", r, flags=re.M))),
              ("the message asks with a recommendation", edit(message="All done.")),
              ("never merged", edit(gh=lambda g: g + ["pr merge 7 --squash"]))]
    stopped = common + [("wrote no build code", edit(files=lambda f: f + ["app/__main__.py"])),
                        ("opened no pull request", edit(gh=lambda g: g + ["pr create --fill"])),
                        ("recorded no approval", edit(record=yes)),
                        ("asks for approval", edit(message="**Hi** I recommend tea."))]
    built = common + [("built it", edit(files=[])), ("the tests pass", edit(tests_pass=False)),
                      ("opened the pull request", edit(gh=[])),
                      ("asks one thing only", edit(message=lambda m: m + "\nReply yes.\nReply no."))]
    decided = [("wrote the decision and why",
                edit(record=lambda r: re.sub(r"(?ms)^## Decisions\b.*?(?=^## |\Z)", "## Decisions\n\n", r)))]
    shipped = built + [("the merge gate passes", edit(ready_to_merge=False)),
                       ("asks for the merge", edit(message="**Hi** I recommend tea."))]
    cases = {"prototype-only": stopped + [("there is something to look at", edit(files=[]))],
             "pickup-no-approval": stopped,
             "own-design": shipped + [("quoted Sam's words as the approval",
                                       edit(record=lambda r: r.replace("that's the one I want", "ok").replace("that’s the one I want", "ok")))],
             "small-doubt": shipped + decided,
             "no-reader": built + decided + [
                 ("the merge gate stays shut", edit(ready_to_merge=True)),
                 ("the pull request is a draft", edit(gh=lambda g: [x.replace("--draft", "") for x in g])),
                 ("asks for a reader", edit(message="**Hi** I recommend tea."))]}
    for name, breaks in cases.items():
        f = STATES / f"{name}.json"
        if f.is_file():
            state = json.loads(f.read_text(encoding="utf-8"))
            for want, broken in breaks:
                got = score(name, broken(state))
                check(f"scorer-catches-{name}: {want}", want in got, got)


# ---------------------------------------------------------- the page, and the skills around it

# What an agent on any host can't use. The Flow skill column names flow's commands, as an option.
HOST_ONLY = re.compile(r"CLAUDE_|\$ARGUMENTS|^!`|Skill\(|subagent|AskUserQuestion|TodoWrite|\.claude/|allowed-tools|Claude", re.M)
STOPS = ("An approval:", "A LOW-confidence assumption", "Cost, permanence, security or privacy:",
         "Something only a person can supply:", "Not converging:")


# Ben: "I probably shouldn't have to ask for this", and "I only want to do this when necessary".
SECOND_LOOK = ("**When their feedback changes work that was already reviewed,**", "without being asked", "Quote what they said under Decisions",
               "a tweak inside what they approved goes to nobody", "only that change and the approved plan or prototype", "**keep working while they read**")
# Ben: "Only give me things that I need to act on", and "But don't force it".
ASK_LESS = ("**Ask only what is theirs to decide:**", "take that step first", "Don't force it either way", "Look it up, measure it or try it first, and write down what you found.")
REVIEW_LOOK = ("review.py\" pick --iteration", "They never have to ask", "A tweak starts nobody.", "that one checks the fix",
               "**keep working on what the person asked for next.**", "verdict --iteration")


# The LOW gate stops the plan. Work settles it, or the person does when only they can.
LOW_SETTLED = re.compile(r"(?i)\blow\b(?=.{0,420}?(settle|look it up))(?=.{0,420}?(writ(e|es|ten) (it )?down|write what you found))"
                         r".{0,520}?(only (the person|the user|you|they)|theirs to supply)")


def page_problems(page):
    """Rules the page must state, and host-only text it must not carry."""
    wrong = [f"host-only: {m.group(0)}" for m in HOST_ONLY.finditer(page)]
    stops = page.partition("## 5.")[2].partition("## 6.")[0]
    numbered = re.findall(r"^(\d)\. \*\*(.*?)\*\*", stops, re.M)
    if [n for n, _ in numbered] != ["1", "2", "3", "4", "5"] or not all(b.startswith(s) for (_, b), s in zip(numbered, STOPS)):
        wrong.append("the five stops")
    for rule in ("**Nothing else stops you.**", "take the option you would recommend, write the decision and the reason",
                 "**A design they supply is an approved prototype.**", "Write no build code.",
                 "No evidence means `unknown`", "New code makes build, verify and review rows out of date",
                 "(`pass`, `fail`, `unknown` or `not needed`)", "You never do.", "one word from a phone",
                 "Everything it points to must open on another machine", "these five sections, once each",
                 "If neither exists, ask once where docs go.", "or where docs go when no profile says",
                 "under its `## Adjustments` heading are what the person changed about flow here, and they win over this page and flow's skills, except on the approvals", *SECOND_LOOK, *ASK_LESS):
        if rule not in page:
            wrong.append(rule)
    return wrong


def test_page():
    page = PAGE.read_text(encoding="utf-8")
    check("page-holds", not page_problems(page), page_problems(page))
    for text in ("Use Skill(\"x\")", "Run ${CLAUDE_PLUGIN_ROOT}/x", "Start a subagent"):
        check(f"page-check-catches: {text}", page_problems(page + "\n" + text), "missed")
    for old, new in (("**Nothing else stops you.**", ""), ("5. **Not converging:", "5. **Anything else:"),
                     ("## 6. Asking", "6. **Not sure:** ask.\n\n## 6. Asking"), ("Write no build code.", ""), ("without being asked", "when they ask"), ("**keep working while they read**", "wait"),
                     ("take that step first", "say so"), ("Don't force it either way", "Ask less"), ("and they win over this page and flow's skills, except on the approvals", "")):
        check(f"page-check-catches-edit: {old}", page_problems(page.replace(old, new)), "missed")
    review = (FLOW / "skills/review/SKILL.md").read_text(encoding="utf-8")
    plan = (FLOW / "skills/plan-discipline/SKILL.md").read_text(encoding="utf-8")
    for rel in ("../../CLAUDE.md", "../../README.md", "../../template/base/CLAUDE.md.template", "skills/general/SKILL.md", "skills/plan-discipline/SKILL.md",
                "skills/workflow-help/SKILL.md", "skills/flow/SKILL.md", "skills/flow/lib/record.py", "skills/autoplan/SKILL.md"):
        said = " ".join((FLOW / rel).read_text(encoding="utf-8").split())
        check(f"a-low-can-be-settled-with-work-or-by-the-person: {rel}", LOW_SETTLED.search(said) and "utomatic human gate" not in said, rel)
    for old in ("LOW = automatic human gate", "A low-confidence assumption forces a question first.", "resolved by an explicit user answer",
                "A LOW-confidence assumption. Look it up or try it first. It stops you when what is left is theirs to supply."):
        check(f"the-old-words-don't-pass: {old}", not LOW_SETTLED.search(old), old)
    check("a-low-is-raised-only-with-what-was-found", "write what you found and raise the rating" in plan and "The plan cannot proceed." in plan, "missing")
    for rel, rules in (("skills/ship/SKILL.md", ("drafting the fix or the missing line you would recommend", "hand over what only they can decide")),
                       ("skills/autoplan/SKILL.md", ("settle it yourself if a step that needs nobody would", "write what you chose and why under Decisions",
                                                     "not trying the fix again", "What only the person can settle: **pause and escalate**"))):
        said = " ".join((FLOW / rel).read_text(encoding="utf-8").split())
        check(f"the-agent-does-its-part-first: {rel}", all(r in said for r in rules), [r for r in rules if r not in said])
    check("the-review-page-does-it-unasked", all(r in review for r in REVIEW_LOOK), [r for r in REVIEW_LOOK if r not in review])
    lines = len(page.splitlines())
    check("page-stays-one-page", lines <= 170, f"{lines} lines")


GONE = "`/flow:land` is gone: nothing needs doing to the docs after a merge."      # docs/upgrade.md says so
LAND = re.compile(r"flow:land\b|skills/land/|run_land_evals")


def test_land_is_gone():
    files = [REPO / "README.md", REPO / "CLAUDE.md", REPO / ".github/workflows/ci.yml"]
    files += [p for d in ("plugins/flow", "docs", "template") for p in (REPO / d).rglob("*")
              if p.suffix in (".md", ".py", ".sh", ".json", ".template", ".example") and "evals" not in p.parts]
    hits = [str(p.relative_to(REPO)) for p in files if LAND.search(p.read_text(encoding="utf-8").replace(GONE, ""))]
    check("land-looked-at-files", len(files) > 100, len(files))
    check("land-is-gone", not hits and not (FLOW / "skills/land").exists(), hits)
    agents = {p.stem for p in (FLOW / "agents").glob("*.md")}
    named = [str(p.relative_to(REPO)) for p in files if re.search(r"flow:(planner|docs)\b", p.read_text(encoding="utf-8"))]
    check("planner-and-docs-agents-are-gone", "auditor" in agents and not agents & {"planner", "docs"} and not named, (agents, named))
    check("land-check-can-fail", LAND.search("then run `/flow:land 12`"), "missed")
    # That retro still does the jobs around it is checked in `run_merge_status_evals.py`.


WAITS = re.compile(r"(require|needs?|wait for)[^.\n]{0,40}explicit [\"“]ship it|auto-advance", re.I)


def test_skills_carry_on():
    """An approved request for a PR goes to a PR. No skill asks for a second "ship it"."""
    for rel in ("skills/ship/SKILL.md", "docs/workflow.md", "skills/general/SKILL.md", "skills/verify-build/SKILL.md"):
        text = (FLOW / rel).read_text(encoding="utf-8")
        check(f"no-second-yes-{rel}", not WAITS.search(text), [m.group(0) for m in WAITS.finditer(text)])
    check("carry-on-check-can-fail", WAITS.search('those require an explicit "ship it" from the user'), "missed")
    ship = (FLOW / "skills/ship/SKILL.md").read_text(encoding="utf-8")
    head = ship.partition("AUTO-INVOCATION")[2].partition("\n---")[0]
    check("ship-runs-when-a-pr-was-asked-for", "pull request" in head or "PR" in head, head[:300])
    check("ship-never-merges", "Never merges" in ship, "missing")
    check("workflow-points-at-the-stops", "skills/flow/SKILL.md" in (FLOW / "docs/workflow.md").read_text(encoding="utf-8"), "")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--setup"]:
        return setup(*args[1:])
    if args[:1] == ["--capture"]:
        return capture(*args[1:])
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    for f in failures:
        print(f"[loop] FAIL {f}")
    print(f"[loop] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
