#!/usr/bin/env python3
"""The feature record: where it is, whether it allows the next gate, and what is in flight.

    record.py path  [--existing]                 print this branch's record path
    record.py check [FILE|-] --for build|merge   exit 0 when the gate may open, 1 with reasons
    record.py list                               records in flight, and what each is waiting for

Each takes `--docs-dir DIR` when docs live in a folder of their own.

One record per branch, so two pull requests never edit the same file. It lives in the repo at
`<planPath without .md>/<branch>.md`, or under `DIR/plan/` for a docs folder, or on any page the agent can read:
`check -` takes the text on stdin and gives the same answer. With no `flow.config.json`, flow's profile lookup says
where; if nobody has said, or the lookup isn't here to ask, this asks instead of picking a place.

`check` holds a record to the layout on the loop page (`../SKILL.md`) and refuses what it can't read, by name.
It proves what the record says, not that the record is true.

Exit 2 means the question could not be asked. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

DEFAULT_PLAN = "dev-docs/plan.md"
DOC_SLOTS = {"historyPath": "dev-docs/history", "feedbackPath": "dev-docs/feedback", "changelogPath": "changelog",
             "roadmapPath": "dev-docs/roadmap.md", "specPath": "dev-docs/spec.md",
             "visualHistoryPath": "dev-docs/visual-history.html"}
RESULTS = ("pass", "fail", "unknown", "not needed")
# Step names and default pass names are public: profiles and other agents use them. Rename with an alias.
PASSES = {
    "plan": ("fresh read",),
    "build": ("tests",),
    "verify": ("behavior",),
    "review": ("correctness", "security", "accessibility", "design", "coverage", "plan match"),
}
BEFORE_BUILD = ("prototype", "plan", "approval")    # the only rows judged at the build gate
AGES = ("build", "verify", "review")                # new code makes these old
GATES = {"build": ("plan",), "merge": ("plan", "build", "verify", "review")}

# What opens a gate must match the page's layout exactly. What should close one counts however it is written.
APPROVAL = re.compile(r'[-*] (plan|prototype|design) revision (\d+):\s*["“](.*)["”]\s*,([^,]+),\s*\d{4}-\d{2}-\d{2}\b', re.I)
# What `/flow:prototype` pastes after a prototype is approved. It carries no revision, so it covers the first.
DIGEST = re.compile(r'\*\*Prototype approved:\*\*\s*`[0-9a-f]{8,64}`\s*·\s*"([^"\n]*)"')
SECTIONS = ("approvals", "plan", "steps", "decisions", "open questions")
MARK = r"[\s>]*(?:(?:[-*+]|\d+[.)])\s*)*"      # whatever can stand before the first word of a line
HIDDEN = re.compile(rf"<!--|<h[1-6]\b|^{MARK}(?:```|~~~)", re.I)
HEADING = re.compile(rf"^({MARK})(#{{1,6}})\s+(.*)")
BOX = re.compile(r"\s*[-*+] \[([ xX])\] \S")
BOXLIKE = re.compile(rf"{MARK}(?:\[(?:\s*|\s*\S\s*)\](?!\()|☐)")
# A LOW rating anywhere in the plan, then what else reads as one in the list of assumptions.
LOW = re.compile(r"\b[Cc]onfidence\W{1,6}(?i:low)\b|\*\*LOW\*\*")
LOW_HERE = re.compile(r"\bLOW\b(?!-)|\*\*Low\*\*|\*\*low\*\*|^[\s>]*(?:[-*+]|\d+[.)])\s+[Ll]ow\b(?!-)|^[\s>]*[Ll]ow\s*[·|]|\|\s*[Ll]ow\s*\|")
PICTURES = ("visual-history-assets", "pr-frames")       # beside the visual history page
LESSONS = ".flow-lessons"


def warn(msg):
    print(f"⚠️ [record] {msg}", file=sys.stderr)


def shown(text, size=80):
    """A piece of the record, safe to print: a record can come from a branch nobody has read yet."""
    return "".join(c for c in text.strip() if c.isprintable())[:size]


def git(*args):
    try:
        p = subprocess.run(["git", "-c", "core.quotePath=false", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except OSError:
        return None
    return p.stdout if p.returncode == 0 else None


@lru_cache(maxsize=None)
def root():
    top = (git("rev-parse", "--show-toplevel") or "").strip()
    return Path(top or os.environ.get("CLAUDE_PROJECT_DIR") or ".").resolve()


def config():
    f = root() / "flow.config.json"
    if not f.is_file():
        return {}
    try:
        cfg = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(cfg, dict):
            return cfg
    except (OSError, ValueError):
        pass
    warn("flow.config.json could not be read as a JSON object; using the default locations.")
    return {}


def record_dir(cfg):
    """The folder of records, relative to the repo root."""
    raw = cfg.get("planPath") or DEFAULT_PLAN
    if not isinstance(raw, str) or not raw.isprintable() or raw.startswith(("-", "/", "~")) \
            or ".." in Path(raw).parts:
        warn(f"planPath must be a plain path inside the repo; using {DEFAULT_PLAN} instead.")
        raw = DEFAULT_PLAN
    raw = posixpath.normpath(raw)       # `./docs/plan.md`: git prints paths without the `./`
    return raw[:-3] if raw.endswith(".md") else raw


def mode(text):
    """`spike`, `tiny` or `feature`. A plan that names two modes, or none, gets `feature`, which excuses nothing."""
    said = {m.lower() for m in re.findall(r"^[\s>*-]*\*\*Mode:\*\*\s*`?(\w+)", text, re.M)}
    return said.pop() if len(said) == 1 else "feature"


def slug(branch):
    return re.sub(r"[^\w.-]", "", branch.replace("/", "-"))


def follow_profile(args):
    """Fill in the profile's docs folder when the repo has no config. Returns why there is no place for a record, or None.

    A record that sits in the repo anyway is not read: whoever pushed the branch wrote it, and nobody said it goes there."""
    flow = Path(os.path.realpath(__file__)).parent / "../../.."
    if args.docs_dir or (root() / "flow.config.json").is_file():
        return None
    code, said = 3, "no flow.config.json, and flow's profile lookup isn't beside this script"
    if (flow / ".claude-plugin/plugin.json").is_file():
        p = subprocess.run([sys.executable, str(flow / "lib/profile.py"), "docs-dir"], cwd=root(), capture_output=True, text=True)
        code, said = p.returncode, re.sub("^ASK ", "", shown(p.stderr, 400))
    if code == 0:
        args.docs_dir = p.stdout.strip()
        return None
    if said.startswith("PROFILE "):
        return (f"only you can open this repo's profile, {said[8:]}. Its `docs:` line says where the record goes. If that is a "
                "folder, run this again with `--docs-dir <folder>/<host>/<owner>/<repo>`, all lowercase. If not, pipe the "
                "record's text to `check -`.")
    if code == 10:
        return (f"this repo's profile keeps the record on a page: {said}. Read and write it there with your own tools, and "
                "pipe its text to `check -`." if said else "this repo's profile keeps no docs, so the record stays in this "
                "conversation and is lost when that ends: nobody else can continue the work. Tell the person once. Pipe its "
                "text to `check -`. To keep it, change the page's `docs:` line to a folder and `plans only`.")
    if not said.startswith("no flow.config.json"):
        return f"no record is read or created until this is fixed: {said}. Fix it, or run `/flow:doctor setup`."
    return (f"nobody has said where this repo's docs go, so no record is read and none may be created yet ({said}). Ask the "
            "person: should flow's docs stay out of this repo (run `/flow:doctor setup`), or live in it (add a "
            "flow.config.json containing `{}`)?")


@lru_cache(maxsize=None)
def current_branch():
    return (git("branch", "--show-current") or "").strip()


def record_path(args):
    """This branch's record, or None (said out loud) when no branch is checked out."""
    name = slug(current_branch())
    if not name:
        warn(f"the branch name {current_branch()!r} has no letters or digits to name a record after. Rename the "
             "branch." if current_branch() else
             "no branch is checked out here, so there is no record to name. Check out the feature's branch.")
        return None
    why = follow_profile(args)
    if why:
        warn(why)
        return None
    if args.docs_dir:
        return Path(args.docs_dir) / "plan" / f"{name}.md"
    rel = Path(record_dir(config())) / f"{name}.md"
    if root() not in Path(os.path.realpath(root() / rel)).parents:
        warn(f"{rel} is a link to somewhere outside this repo, so it isn't used. Replace it with a real file, or pass "
             "`--docs-dir` for docs kept elsewhere.")
        return None
    return rel if Path.cwd().resolve() == root() else root() / rel


def warn_missing(path):
    warn(f"no record at {path}, so this run has NO plan context: that is not the same as a plan with no criteria. "
         "For a new feature, create that file with the layout in /flow:flow. To continue one, `record.py list` "
         "shows the branches that carry a record. If this branch's plan is still in a shared plan file, move it here.")


def cmd_path(args):
    path = record_path(args)
    if path is None:
        return 2
    if not os.path.isfile(path):        # not path.is_file(), which raises on an over-long name
        if args.existing:
            return 0
        warn_missing(path)
    print(path)
    return 0


# ------------------------------------------------------------------------------------------ check

def sections(lines, problems):
    """{name: its lines}, for the page's sections; "" is everything above the first. Anything a reader and this
    script could see differently is refused, so nobody has to work out what markdown would do with it."""
    out, at, revision = {"": []}, "", None
    for n, line in enumerate(lines, 1):
        quote = f"line {n}: {shown(line)}"
        if HIDDEN.search(line):
            problems.append(f"a record can't hold code blocks, HTML comments or HTML headings; remove it or link to it ({quote})")
        if re.match(r"\s*(=+|-+)\s*$", line) and n > 1 and lines[n - 2].strip():
            problems.append(f"write headings with #, and leave a blank line above a rule ({quote})")
        m = HEADING.match(line)
        if not m:
            out[at].append(line)
            continue
        indent, level, title = m.group(1), len(m.group(2)), m.group(3).rstrip("# \t").lower()
        plan = re.fullmatch(r"plan \(revision (\d+)\)", title)
        name = "plan" if plan else title
        if not indent and level == 2 and name in SECTIONS and (plan or name != "plan") and name not in out:
            at, out[name] = name, []
            revision = int(plan.group(1)) if plan else revision
        elif indent or level == 2 or (level == 1) == bool(at) or at and re.search(r"\brevision \d|^\W*plan\W*$", title):
            problems.append(f"the sections are Approvals, Plan (revision N), Steps, Decisions and Open questions, once "
                            f"each, at the left edge. Merge this into one of them, and keep only the current plan ({quote})")
        else:
            out[at].append(line)
    return out, revision


def rows(body, problems):
    """{(step, pass): (result, commit, evidence)}. A later row for the same pass replaces an earlier one."""
    out = {}
    for line in filter(str.strip, body):
        cells = [c.strip().strip("`*").strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if line[0] != "|" or len(cells) != 5:
            problems.append(f"Steps holds only the table, with 5 cells a row (step, pass, result, commit, evidence). "
                            f"Write a | inside a cell as \\|: "
                            f"{shown(line)}")
        elif not set("".join(cells)) <= set("-: ") and cells[0].lower() != "step":
            step, name, result, commit, evidence = shown(cells[0]), shown(cells[1]), *cells[2:]
            out[step.lower(), name.lower()] = (result.lower(), commit, evidence)
    return out


def boxes(plan, problems):
    """Whether each "Done means" line is ticked."""
    out = []
    for line in plan:
        m = BOX.match(line)
        if m:
            out.append(m.group(1) != " ")
        elif BOXLIKE.match(line):
            problems.append(f"write a \"Done means\" line as `- [ ] what someone can see`: {shown(line)}")
    return out


def open_assumptions(plan, problems):
    """Refuses a LOW rating, an assumption with no rating, and a plan with no list of them."""
    inside = found = False
    for line in plan:
        m = HEADING.match(line)
        if m:
            inside = "assumption" in m.group(3).lower()
            found = found or inside
        if LOW.search(line) or inside and LOW_HERE.search(line):
            problems.append(f"a LOW-confidence assumption is still open. Get an answer, then write only the new rating: "
                            f"{shown(line)}")
        elif inside and re.match(r"(?:[-*+]|\d+[.)]) ", line) and not re.search(r"\b(HIGH|MEDIUM)\b|^\S+ (?i:none|nothing is assumed)\.?\s*$", line):
            problems.append(f"an assumption needs a rating, HIGH, MEDIUM or LOW: {shown(line)}")
    return found


@lru_cache(maxsize=None)
def untracked():
    return git("ls-files", "-z", "--others", "--exclude-standard")


@lru_cache(maxsize=None)
def differing(commit):
    """Every file that differs between `commit` and the working tree, or None when git can't say."""
    diff = git("diff", "-z", "--name-only", "--no-renames", "--ignore-submodules=dirty", commit, "--") if re.fullmatch(r"[0-9a-f]{7,40}", commit) else None
    new = untracked()
    return None if diff is None or new is None else [f for f in (diff + new).split("\0") if f]


def is_doc(f, skip):
    """What flow itself writes after its reviews: text in the docs slots, the visual history page, the pictures beside it, and
    saved lessons. Anything else in those folders, such as a web page or a script, is part of the build."""
    if posixpath.dirname(f) == LESSONS:
        return f.endswith(".json")
    slots = [s for s in skip if f == s or f.startswith(s + "/")]
    return bool(slots) and (f.endswith(".md") or f in skip and f.endswith(".html") or
                            f.endswith((".png", ".jpg")) and any(posixpath.basename(s) in PICTURES for s in slots))


def changed_since(commit, skip):
    """The same, docs aside: writing the record or the history entry doesn't make a review old."""
    files = differing(commit)
    return files and [f for f in files if not is_doc(f, skip)]


def approvals(body, problems):
    """{revision: the person's words}."""
    out = {}
    for line in body:
        m, d = APPROVAL.match(line), DIGEST.match(line)
        words, rev = (m.group(3), int(m.group(2))) if m else (d.group(1), 1) if d else (None, None)
        if words is None:
            if re.match(rf"{MARK}(plan|prototype|design) revision\b", line, re.I) or "Prototype approved" in line:
                problems.append(f"an approval line can't be read. Start it at the left edge, all on one line: "
                                f"`- plan revision N: \"their words\", who, YYYY-MM-DD`. Found: "
                                f"{shown(line)}")
        elif not re.search(r"\w", words) or m and not re.search(r"\w", m.group(4)) or re.fullmatch(r"\s*<.*>\s*", words):
            problems.append(f"the approval of revision {rev} needs a name and their words")
        else:
            out[rev] = words
    return out


def check(text, gate, skip=()):
    problems = []
    parts, revision = sections(text.replace("\r\n", "\n").split("\n"), problems)
    head = "\n".join(parts[""])
    field = lambda name: re.search(rf"^{name}:[ \t]*(\S.*)$", head, re.M)

    branch, here = field("Branch"), current_branch()
    if not branch:
        problems.append("no `Branch:` line")
    elif not here:
        problems.append("no branch is checked out here, so this can't be matched to the code it describes")
    elif branch.group(1).strip("` ") != here:
        problems.append(f"this record is for branch {branch.group(1)[:80]!r}, not {here!r}")
    if not field("Next"):
        problems.append("no `Next:` line, so another agent can't tell where to continue")

    plan = parts.get("plan", [])
    ticks = boxes(plan, problems)
    if revision is None:
        problems.append("no `## Plan (revision N)` section")
    listed = open_assumptions(plan, problems)
    open_assumptions(parts.get("open questions", []), problems)
    if revision is not None and mode("\n".join(plan)) not in ("tiny", "spike"):
        if not ticks:
            problems.append("the plan has no \"Done means\" checkboxes")
        if not listed:
            problems.append("the plan has no `### Assumptions` heading. List what the plan rests on, each with a rating, "
                            "or `- None.`")

    approved = approvals(parts.get("approvals", []), problems)
    if revision is not None and revision not in approved:
        older = f" (revision {max(approved)} was approved; a scope change needs a new yes)" if approved else ""
        problems.append(f"nobody has approved revision {revision}{older}")

    table = rows(parts.get("steps", []), problems)
    for step in GATES[gate]:
        for name in PASSES[step]:
            if (step, name) not in table:
                problems.append(f"{step}: no row for `{name}`")
    for (step, name), (result, commit, evidence) in table.items():
        if gate == "build" and step not in BEFORE_BUILD:
            continue
        if step in ("approval", "merge") and name == "the person" and result in RESULTS and result != "fail":       # `## Approvals` and the merge itself say this
            continue
        where = f"{step}: `{name}`"
        if result not in RESULTS:
            problems.append(f"{where} has result {result[:40]!r}; use one of: {', '.join(RESULTS)}")
        elif result in ("fail", "unknown"):
            problems.append(f"{where} is {result}")
        elif not re.search(r"\w", evidence):
            problems.append(f"{where} says {result} with no {'reason' if result == 'not needed' else 'evidence'}, "
                            "which counts as unknown")
        elif step in AGES:
            late = changed_since(commit, skip)
            if late is None:
                problems.append(f"{where} covers commit {commit[:40]!r}, which can't be compared with the code here")
            elif late:
                problems.append(f"{where} is out of date: {len(late)} file(s) changed since {commit}, "
                                f"such as {late[0]}")
    if gate == "merge" and False in ticks:
        problems.append(f"{ticks.count(False)} \"Done means\" line(s) are not ticked")
    return problems


def doc_places(cfg, docs_dir=None):
    """Where docs live. A change there never makes a review old."""
    places = {s: posixpath.normpath(str(cfg.get(s) or default)) for s, default in DOC_SLOTS.items()}
    skip = {record_dir(cfg)} | {p for s, p in places.items() if s == "visualHistoryPath" or not p.endswith(".html")}
    # The screenshots ship commits after its reviews sit beside the visual history page.
    pictures = posixpath.dirname(places["visualHistoryPath"])
    skip |= {posixpath.join(pictures, d) for d in PICTURES}
    if docs_dir:
        skip.add(os.path.relpath(os.path.realpath(docs_dir), str(root())))
    return skip


def cmd_check(args):
    skip = doc_places(config(), args.docs_dir)
    name = args.file or record_path(args)
    if name is None:
        return 2
    if not args.file and not os.path.isfile(name):
        warn_missing(name)
        return 2
    try:
        text = sys.stdin.read() if name == "-" else Path(name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        warn(f"can't read the record: {exc}")
        return 2
    os.chdir(root())
    problems = check(text, args.gate, skip)
    if problems:
        print(f"[record] NOT ready to {args.gate}:\n" + "\n".join(f"- {p}" for p in problems))
        return 1
    print(f"[record] ready to {args.gate}")
    return 0


# ------------------------------------------------------------------------------------------- list

def read_blobs(names):
    """{name: text} for each `<ref>:<path>` that exists, in one git call however many branches there are."""
    p = subprocess.run(["git", "cat-file", "--batch"], input="".join(n + "\n" for n in names).encode(),
                       capture_output=True)
    out, at = {}, 0
    for name in names:
        end = p.stdout.index(b"\n", at)
        head, at = p.stdout[at:end], end + 1
        if not head.endswith(b" missing"):
            size = int(head.rsplit(b" ", 1)[1])
            out[name] = p.stdout[at:at + size].decode("utf-8", "replace")
            at += size + 1
    return out


def cmd_list(args):
    why = follow_profile(args)
    if why:
        warn(why)
        return 2
    if args.docs_dir:
        records = [(p.stem, p.read_text(encoding="utf-8", errors="replace"), p)
                   for p in sorted((Path(args.docs_dir) / "plan").glob("*.md")) if p.name != "README.md"]
    else:
        base = (git("symbolic-ref", "refs/remotes/origin/HEAD") or "").strip() or "refs/remotes/origin/main"
        refs = git("for-each-ref", "--no-merged", base, "--format=%(refname)", "refs/remotes/origin")
        if refs is None:
            warn(f"can't list branches against {base}. Run `git fetch origin` first; this is not an empty list.")
            return 2
        where = record_dir(config())
        paths = {r: f"{where}/{slug(r[len('refs/remotes/origin/'):])}.md" for r in refs.split()}
        blobs = read_blobs([f"{ref}:{p}" for r, p in paths.items() for ref in (r, base)])
        # A squash merge leaves the branch unmerged in git's eyes, but the default branch has the same record.
        records = [(r[len("refs/remotes/origin/"):], blobs[f"{r}:{p}"], p) for r, p in paths.items()
                   if f"{r}:{p}" in blobs and blobs[f"{r}:{p}"] != blobs.get(f"{base}:{p}")]
    for name, text, path in records:
        m = re.search(r"^Next:[ \t]*(\S.*)$", text, re.M)
        nxt = "".join(c for c in (m.group(1) if m else "(no Next line)") if c.isprintable())[:300]
        print(f"{name} · {nxt} · {path}")
    if not records:
        print("[record] no record is in flight" + ("." if args.docs_dir else " on a pushed branch (as of the last `git fetch`)."))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="record.py", description=__doc__.split("\n")[0])
    where = argparse.ArgumentParser(add_help=False)
    where.add_argument("--docs-dir", help="the folder a profile keeps docs in; records go in its plan/ folder")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("path", parents=[where])
    p.add_argument("--existing", action="store_true", help="print nothing when there is no record yet")
    p.set_defaults(fn=cmd_path)
    c = sub.add_parser("check", parents=[where])
    c.add_argument("file", nargs="?", help="a file, or - for text on stdin (default: this branch's record)")
    c.add_argument("--for", dest="gate", choices=sorted(GATES), required=True)
    c.set_defaults(fn=cmd_check)
    sub.add_parser("list", parents=[where]).set_defaults(fn=cmd_list)
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick one of: path, check, list")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
