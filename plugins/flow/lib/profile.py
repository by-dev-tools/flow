#!/usr/bin/env python3
"""Find the profile that says how flow works in this repo, and check a profile page for gaps.

A profile is one prose page the user keeps wherever they like, with four fixed lines: `format:`,
`match:`, `docs:` and `commit:`, plus an optional `keep:`. This script reads those and nothing else on the page. Flow finds it
through a user-scope skill, `<claude config>/skills/flow-profile-<name>/SKILL.md`, which holds `match:` and
`page:` (a path or a link), or the four lines themselves. That file also carries `asked:`, flow's own note of
which setup questions were asked. Nothing here writes to the repo.

  find                   CONFIG <path> | PROFILE <name> ... (exit 0), or ASK <why> (exit 3)
  docs-dir               this repo's part of the profile's docs folder (exit 0); 10 when it keeps docs
                         elsewhere, 3 to ask
  slot <name>            what resolve-doc-slot.sh prints when a repo has no flow.config.json. The last line is
                         `PAGE <link> (...)` for docs on an external page, `NOT KEPT <slot>: ...` for a doc the
                         profile skips
  doctor                 /flow:doctor's lines about the config, the profile and in-repo scaffolding
  save --match M [--page P] [--name N]    the pointer is named after its match unless you name it
  draft                  a whole page of suggested answers for this repo
  checklist              the setup questions, with their suggested answers
  check [--page F|-] [--answers F|-]   covered / missing / broken (exit 0 no gaps, 1 gaps, 2 can't check)

`check` never decides what a sentence means. The agent quotes the line that answers each question; the
script proves the quote is on the page, finds every pointer in that whole line, and resolves each one.

Stdlib only. Python 3.7+.
"""
import argparse
import fnmatch
import functools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FORMAT = 1
STEPS = ("plan", "approval", "build", "verify", "review", "merge")
PASSES = ("fresh read", "tests", "behavior", "correctness", "security", "accessibility", "design",
          "experience", "design and experience", "coverage", "plan match")

# id, question, suggested answer (written to the page as is when the user accepts it). The first two are
# fixed lines. Add an item here and nowhere else: setup asks it, and a re-run marks it new.
CHECKLIST = (
    ("docs", "Where do plans, history and feedback go?",
     "docs: `~/flow-docs`, in plan, history and feedback folders"),
    ("commit", "What may be committed to the repo?",
     "commit: code and tests only. No plans, notes, config, or mention of flow or AI tools in the repo, "
     "commits (including co-author lines) or PR."),
    ("review", "Which review guidelines apply, and at which step?", "- review: keep flow's default passes."),
    ("ship", "Which guidelines does a PR follow, and at which step?",
     "- merge: PR text follows the repo's own template, or says what changed, why, and how it was tested."),
    ("test", "Which testing guidelines apply, and at which step?",
     "- verify: flow's default, which tries out each thing the plan promised."),
    ("design", "Which design-system references should design passes and prototypes get?",
     "- Design reference: none. Follow the patterns already in the code."),
    ("passes", "Any extra checks on each change?", "- Extra passes: none."),
    ("gates", "Where should flow stop and wait for you?", "- Gates: I approve the plan before anything is built."),
    ("merge", "Who merges: flow what it can, a person, or the repo's own process (its checks, queue and approvals)?",
     "- Merging: person"),
    ("handoff", "Which agent picks up the work once a plan is approved?",
     "- Hand-off: the agent that wrote the plan builds it."),
)
IDS = tuple(i for i, _, _ in CHECKLIST)
NEEDS_STEP = ("review", "ship", "test")

# What `docs: none` costs, for every place that reports it.
LOST = ("stays in this conversation and is lost when that ends, so nobody else can continue the work. To keep it, change the "
        "page's `docs:` line to a folder and add `keep: plans`")
UNCLEAR = "its keep line must be `plans`, `plans and history`, `plans and feedback`, or left out to keep all three"

FIELD = re.compile(r"^[\s>*_-]*(format|match|docs|keep|commit|page|asked)[*_]*\s*:[*_]*\s*(.+)$", re.I)
EMPTY_KEEP = re.compile(r"^[\s>*_-]*(keep)[*_]*\s*:()$", re.I)      # unclear, not absent
WILD = r"*?!\[\]"
URL = re.compile(r"https?://[^\s<>\"'`\])]+")
PLACEHOLDER = re.compile(r"<(?!https?://)[^<>\n]+>|\{\{|\b(?:TODO|TBD)\b")
TICK = re.compile(r"`([^`\n]+)`(\s+(?:skill|plugin)\b)?", re.I)
NAMED = re.compile(r"(?<![\w/:-])(\w+(?:[:-]\w+)+)\s+(?:skill|plugin)\b", re.I)
MDLINK = re.compile(r"\]\(([^)\s]+)\)")
GUIDE = re.compile(r"\b(guides?|guidelines?|handbook|playbook|checklist|standards?|design system)\b", re.I)
# A repo has no UI when every file is a kind that draws nothing. Anything unfamiliar means flow can't tell.
NO_UI = re.compile(r"\.(pyi?|sh|bash|go|rs|rb|sql|tf|proto|c|h|cc|cpp|hpp|md|rst|txt|json|ya?ml|toml|ini|cfg|lock|csv)$"
                   r"|(^|/)(\.[^/]+|[A-Z][A-Za-z]*)$", re.I)
BARE_PATH = re.compile(r"(?<![\w/:.~])(~?/[\w.][^\s,;)\]]*)")


# ---------------------------------------------------------------- the repo

def git(*args):
    try:
        r = subprocess.run(("git",) + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


@functools.lru_cache(maxsize=None)
def repo_root():
    return Path(git("rev-parse", "--show-toplevel") or os.getcwd()).resolve()


@functools.lru_cache(maxsize=None)
def worktrees():
    return [ln[9:] for ln in git("worktree", "list", "--porcelain").splitlines() if ln.startswith("worktree ")]


def in_repo(path):
    """Inside this checkout, or any other worktree of the same repo."""
    return any(inside(path, t) for t in [repo_root()] + worktrees())


def normalize_remote(url, also=""):
    """`host/owner/repo`, lowercased, or '' for anything else. A cloned repo can choose this text, and flow prints it
    to an agent and suggests it for a command, so only plain characters pass and a user or token never does."""
    url = url if len(url) < 500 else ""
    m = (re.match(r"^[a-z][a-z0-9+.-]*://(?:[^/]*@)?([^/:@]+)(?::\d+)?/+(.+)$", url.strip(), re.I)
         or re.match(r"^(?:[^/@:]+@)?([^/:@]+):(?!//)/*(.+)$", url.strip()))
    if not m:
        return ""
    parts = [p for p in re.sub(r"\.git/*$", "", ("%s/%s" % m.groups()).lower()).split("/") if p not in ("", ".")]
    out = "/".join(parts)
    # `..` would climb out of the docs folder, where each repo's folder is named after its address.
    return out if re.fullmatch(r"[a-z0-9._~%%+/%s-]+" % also, out) and ".." not in parts else ""


@functools.lru_cache(maxsize=None)
def origin():
    return normalize_remote(git("remote", "get-url", "origin"))


def pattern_of(match):
    """A `match:` value as `host/owner/repo` with wildcards, however the user wrote it."""
    match = match.strip().strip("`")
    return normalize_remote(match, WILD) or re.sub(r"\.git$", "", match.lower())


def matches(match, remote):
    return bool(remote) and fnmatch.fnmatchcase(remote, pattern_of(match))


def inside(path, folder):
    try:
        Path(path).resolve().relative_to(Path(folder).resolve())
        return True
    except ValueError:
        return False


def draws_nothing():
    """True only when git lists this repo's files, from its top, and none of them could be UI. A submodule could be."""
    files = git("-C", str(repo_root()), "-c", "core.quotePath=false", "ls-files", "-s").splitlines()
    return bool(files) and all(NO_UI.search(f.split("\t")[-1]) and not f.startswith("160000 ") for f in files)


def suggested_match(remote):                       # never a whole host
    return remote if remote.count("/") == 1 else (remote or "<host>/<org>/").rsplit("/", 1)[0] + "/*"


# One page can cover many repos, so the line says which one has no UI and what the others do.
NO_DESIGN = "- Design reference: not applicable in %s, which has no UI files. In other repos, follow the patterns already in the code."


def suggestions():
    """{item: the line a page gets when the user has nothing of their own}."""
    out = {item: default for item, _, default in CHECKLIST}
    if origin() and draws_nothing():
        out["design"] = NO_DESIGN % origin()
    return out


def untouched(item, text):
    """The page's line for this item if it is still one of flow's defaults, whichever repo it was drafted in."""
    start, end = NO_DESIGN.split("%s")
    default = next(d for i, _, d in CHECKLIST if i == item)
    return next((ln for ln in text.splitlines() if squash(ln) == squash(default) or item == "design"
                 and squash(ln).startswith(squash(start)) and ln.rstrip().endswith(end)), "")


# ---------------------------------------------------------------- the profile

def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def fields(text):
    """The fixed lines, first occurrence of each. A `commit:` rule may wrap onto the next lines."""
    out, last = {}, ""
    for line in (text or "").splitlines():
        m = FIELD.match(line) or EMPTY_KEEP.match(line)
        if m:
            last = "" if m.group(1).lower() in out else m.group(1).lower()
            out.setdefault(m.group(1).lower(), m.group(2).strip())
        elif last == "commit" and re.match(r"\s*[^\s#>*+-]", line):
            out[last] += " " + line.strip()
        else:
            last = ""
    return out


class Profile:
    def __init__(self, skill_file):
        self.file = skill_file
        self.name = skill_file.parent.name[len("flow-profile-"):]
        body = read_text(skill_file) or ""
        own = fields(body)
        self.asked = [a.strip() for a in own.get("asked", "").split(",") if a.strip()]
        self.page = own.get("page", "").strip("`<>")
        self.text = body
        if self.page.lower().startswith(("http://", "https://")):
            self.text = None                       # only the agent can open it
        elif self.page:
            p = Path(os.path.expanduser(self.page))
            self.page = str(p if p.is_absolute() else skill_file.parent / p)
            self.text = read_text(self.page)
        self.fields = fields(self.text)
        self.match = own.get("match") or self.fields.get("match", "")

    @property
    def broken_page(self):
        return bool(self.page) and self.text is None and "://" not in self.page

    @property
    def where(self):
        return self.page or str(self.file)


def pointers_saved():
    # User scope only: a cloned repo must not be able to say where flow writes.
    return [Profile(f) for f in sorted(config_dir().glob("skills/flow-profile-*/SKILL.md")) if not in_repo(f)]


def find():
    """-> (state, value, remote). state: 'config' | 'profile' | 'ask'."""
    root = repo_root()
    for d in (Path.cwd(), root):
        if (d / "flow.config.json").is_file():
            return "config", d / "flow.config.json", ""
    remote, found = origin(), pointers_saved()
    hits = [p for p in found if p.match and matches(p.match, remote)]
    if len(hits) == 1:
        return "profile", hits[0], remote
    if hits:
        why = "%d profiles match %s (%s). Narrow or remove one in %s" % (
            len(hits), remote, ", ".join(p.name for p in hits), config_dir() / "skills")
    elif not remote:
        why = "no flow.config.json, and no `origin` remote with a plain host/owner/repo address to match a profile"
    else:
        why = "no flow.config.json, and no flow-profile-* skill in %s matches %s" % (
            config_dir() / "skills", remote)
    unusable = [p.name for p in found if not p.match]
    return "ask", why + (". No `match:` line in: " + ", ".join(unusable) if unusable else ""), remote


# The one wording for who merges. A script reads it, so nothing near it counts. With "in owner/repo" it is about that repo only.
WHO_MERGES = re.compile(r"Merging(?: in ([\w-]+/[\w.-]+(?<!\.git)))?: (flow|person|repo)(?:(?<=flow), code in ([\w./-]+(?:, [\w./-]+)*))?")


def who_merges(settings=None):
    return merge_line(settings)[:2]


def code_merges_in():
    """(the patterns for the files where code may merge itself, what is wrong with that list). This repo's settings say it, else the profile's merge line. No list is no code."""
    try:
        said = json.loads(read_text(os.path.join(repo_root(), "flow.config.json")) or "{}").get("codeMergesIn")
    except (ValueError, AttributeError):
        return [], "flow.config.json can't be read"
    if said is None:
        return ["%s/**" % f.strip("/") for f in re.split(", ", (merge_line() + ("",))[2]) if f.strip("/")], ""
    ok = isinstance(said, list) and all(isinstance(p, str) and p.strip() for p in said)
    return (said, "") if ok else ([], "codeMergesIn isn't a list of patterns")


def merge_line(settings=None):
    """(who merges here, the words that say so or don't, and the folders that line names for code): `flow` what clears its bar, `person` everything, or `repo`, its own process. Every doubt is `person`.
    `settings` is the text of another copy of flow.config.json to go by."""
    state, value, remote = find()
    if settings is not None or state == "config":
        try:
            said = json.loads((read_text(value) if settings is None else settings) or "").get("whoMerges")
        except (ValueError, AttributeError):
            return "person", "flow.config.json can't be read"
        if said is not None:
            return said if said in ("flow", "repo") else "person", "flow.config.json sets whoMerges to %s" % json.dumps(said)[:40]
        remote = origin()
        fits = [p for p in pointers_saved() if p.match and matches(p.match, remote)]
        if len(fits) != 1:
            return "person", "flow.config.json doesn't set whoMerges, and %s says it" % ("more than one profile" if fits else "no profile")
        value = fits[0]
    elif state != "profile":
        return "person", "no profile says who merges here"
    if value.text is None:
        return "person", "the profile is on a page flow's scripts can't open, and only a file can say who merges"
    if in_repo(value.where):
        return "person", "the profile's page is a file in this repo, so a branch could change what it says"
    # A comment or an example isn't said.
    says = lambda lines: [(i, squash(re.sub(r"[*`]", "", ln))) for i, ln in enumerate(lines) if squash(re.sub(r"[*_`]", "", ln)).lower().startswith("merging")]  # noqa: E731
    page = re.sub(r"(?ms)<!--.*?(-->|\Z)|^[ \t]*(```|~~~).*?(^[ \t]*\2|\Z)", "", value.text).splitlines()
    lines = [(i, ln, WHO_MERGES.fullmatch(ln)) for i, ln in says(page)]
    if len(lines) != len(says(value.text.splitlines())):        # it may be the exception for this repo, lost behind a mark nobody closed
        return "person", "the profile has a \"Merging\" line in a comment or an example"
    here = [x for x in lines if x[2] and (x[2][1] or "").lower() == remote.split("/", 1)[-1].lower()] or [x for x in lines if x[2] and not x[2][1]]
    said = "the profile says \"%s\"" % " / ".join(ln for _, ln, _ in lines)[:200] if lines else "the profile has no \"Merging:\" line"
    if len(here) != 1 or not all(m for _, _, m in lines):       # one line nobody can read may be the exception for this repo
        return "person", said
    # What still belongs to that line in markdown: the next one unless it starts something new, or an indented one after a gap.
    after = page[here[0][0] + 1:]
    if after and after[0].strip() and not re.match(r"([-*+]|#+|\d+\.)\s", after[0]) or next((ln for ln in after if ln.strip()), "")[:1].isspace():
        return "person", "the profile's merge line goes on after \"%s\"" % here[0][1]
    return here[0][2][2], said, here[0][2][3] or ""


def docs_kept(page):
    """The kinds of doc a page's fields keep: its `keep:` line, or all three without one. None when that line isn't clear."""
    words = set(re.findall(r"[^\s,`]+", page.get("keep", "plans, history, feedback").lower())) - {"and"}
    return words if "plans" in words and words <= {"plans", "history", "feedback"} else None


def docs_place(line):
    """What a `docs:` line means -> ('folder', path) | ('page', link) | ('none', '') | ('unusable', why).

    A wrong guess here files company notes in the wrong place and says nothing, so a line that could mean two
    things is unusable."""
    links = [u.rstrip(".,;:") for u in URL.findall(line)]
    rest = URL.sub(" ", line)
    folders = [t for t, _ in TICK.findall(rest) if re.match(r"~|\.{0,2}/", t)]
    prose = TICK.sub("`", rest)
    for m in BARE_PATH.finditer(prose):
        if m.group(1)[-1] not in ".:" and re.match(r"\s+\w", prose[m.end():]):
            return "unusable", "flow can't tell where the folder name ends in its docs line. Put it in backticks"
        folders.append(m.group(1).rstrip(".,;:"))
    if not links + folders:
        if re.match(r"(none|nowhere)\b", line, re.I):
            return "none", ""
        folders = re.findall(r"^\.{0,2}[\w.-]*/[^\s,;]*", line)
        if not folders:
            return "unusable", "its docs line names no link or folder flow can open"
    places = sorted(set(links + folders))
    if len(places) > 1:
        return "unusable", "its docs line names more than one place (%s). Keep one" % ", ".join(places)
    if links:
        return "page", links[0]
    p = Path(os.path.expanduser(folders[0]))
    # Relative means "in the repo", and a profile's docs never live there.
    if not p.is_absolute() or in_repo(p):
        return "unusable", "%s is inside the repo, and a profile keeps docs out of it" % folders[0]
    return ("folder", p) if p.is_dir() else ("unusable", "docs go in %s, which is not a folder (ask before "
                                             "creating it)" % folders[0])


def docs_of(profile, remote):
    """docs_place for a whole profile. ('page', its own link) when only the agent can open the profile.

    One profile can cover many repos, so each gets its own folder, named after its address:
    `<docs folder>/github.com/acme/app`. Without it, two repos with the same branch name would share a record, and one
    repo's approval would open the other's gate."""
    if profile.broken_page:
        return "unusable", "its page, %s, does not open" % profile.page
    if docs_kept(profile.fields) is None:
        return "unusable", UNCLEAR
    kind, place = ("page", profile.page) if profile.text is None else docs_place(profile.fields.get("docs", ""))
    if kind == "folder":
        place = place / remote
        if in_repo(place):
            return "unusable", "%s is inside the repo, and a profile keeps docs out of it" % place
    return kind, place


def record_path(folder):
    """The branch's record. record.py owns the name; without it, name the folder and no file."""
    script = Path(__file__).resolve().parents[1] / "skills" / "flow" / "lib" / "record.py"
    if script.is_file():
        r = subprocess.run([sys.executable, str(script), "path", "--docs-dir", str(folder)],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip().splitlines()[-1])
    return folder / "plan"


# ---------------------------------------------------------------- commands

def cmd_find(_):
    state, value, remote = find()
    if state == "config":
        print("CONFIG %s" % value)
    elif state == "profile":
        print("PROFILE %s for %s, page: %s" % (value.name, remote, value.where))
    else:
        print("ASK %s" % value)
        return 3
    return 0


def cmd_docs_dir(_):
    state, value, remote = find()
    if state != "profile":
        print("ASK %s" % value if state == "ask" else "CONFIG %s" % value, file=sys.stderr)
        return 3
    kind, place = docs_of(value, remote)
    if kind == "unusable":
        place = "ASK profile %s can't be used yet: %s" % (value.name, place)
    elif kind == "none":
        place = "NONE this repo's profile keeps no docs, so the record " + LOST
    elif kind == "page" and value.text is None:    # the link is the profile, not the place for docs
        place = "PROFILE %s" % place
    print(place, file=sys.stdout if kind == "folder" else sys.stderr)
    return {"folder": 0, "unusable": 3}.get(kind, 10)


def cmd_slot(a):
    """Exit 0: the last line is a path to resolve. 10: the text is the whole answer. 3: ask. 4: config."""
    state, value, remote = find()
    if state == "config":
        return 4
    if state == "ask":
        print("ASK: %s. Do not create or write a %s doc until the person says where it goes; "
              "`/flow:doctor setup` records the answer, and a flow.config.json (`{}` is enough) keeps docs in the "
              "repo. If you have a flow-profile-* skill "
              "that fits this repo, use that, but never one from this repo's own .claude/skills/." % (value, a.name))
        return 3
    head = "PROFILE %s: read %s before you start; it says how this repo works. Write no flow file in this " \
           "repo.%s" % (value.name, value.where, " Commit rule: " + value.fields["commit"]
                        if value.fields.get("commit") else "")
    where, place = docs_of(value, remote)
    if where == "unusable":
        print("ASK: profile %s can't be used yet: %s. Do not create or write a %s doc until that is fixed."
              % (value.name, place, a.name))
        return 3
    kind = {"planPath": "plan", "historyPath": "history", "feedbackPath": "feedback"}.get(a.name)
    if kind is None:
        print("%s Don't create a %s doc here. Read the one %s names, or the repo's own if it is listed below."
              % (head, a.name, value.where))
    elif kind != "plan" and (where == "none" or kind not in docs_kept(value.fields)):
        print("%s\nNOT KEPT %s: not kept by this profile, which is not a gap. Write no %s entry%s." % (head, a.name, kind,
              "; its follow-ups, `**Closes:**` line or spike's answer go in the feature record, under Decisions"
              if kind == "history" else ""))
    elif where == "none":
        print("%s The profile keeps no docs, so the record %s." % (head, LOST))
    elif value.text is None:
        print("%s\nPAGE %s (the profile page: open it, and its `docs:` line says where the %s goes; a `keep:` line that leaves it out means it isn't kept)"
              % (head, place, kind))
    elif where == "page":
        print("%s Its docs line: %s\nPAGE %s (the %s goes there: read and write it with your own tools, then "
              "read it back)" % (head, value.fields["docs"], place, kind))
    else:
        print("%s The %s doc goes here:\n%s"
              % (head, kind, record_path(place) if kind == "plan" else place / kind))
        return 0
    return 10


def cmd_doctor(_):
    state, value, remote = find()
    root = repo_root()
    boot = "bash <flow-checkout>/template/base/bootstrap.sh --stack <web|swift|tauri-rust-ts>"
    if state == "profile":
        where, place = docs_of(value, remote)
        if where == "unusable":
            print("[FAIL] profile %s: %s" % (value.name, place))
            print("       Fix: correct or restore %s, or run /flow:doctor setup and give the page's new address."
                  % value.where)
        else:
            print("[PASS] profile %s covers %s (page: %s)" % (value.name, remote, value.where))
            if where == "none":
                print("[WARN] this profile keeps no docs: each feature's record %s." % LOST)
            if value.text is None:
                print("[UNCHECKED] whether that page opens. /flow:doctor setup opens it and checks it.")
        print("[SKIP] bootstrap.sh, and the files it copies: it adds files to the repo, and this profile "
              "keeps flow's files out of it.")
        return 0
    if state == "ask":
        print("[FAIL] %s" % value)
        if "profiles match" in value:
            return 0
        print("       Flow asks before it writes a doc here. Fix, either one:")
        print("         - keep flow out of the repo (work): /flow:doctor setup")
        print("         - keep flow's docs in the repo (personal): %s" % boot)
        return 0
    print("[PASS] flow.config.json exists at repo root" if value.parent.resolve() == root else
          "[WARN] flow.config.json is in %s, not at the repo root" % value.parent)
    try:
        verify = json.loads(read_text(value) or "{}").get("verifyEnabled") is not False
    except (ValueError, AttributeError):
        verify = True                              # Check 2.2 reports the parse error
    boot += " copies one in; it never overwrites a file you have."
    for ok, label, fix in (
            ((root / ".claude/rules/safety.md").is_file(), ".claude/rules/safety.md", boot),
            (any((root / "tools/preflight" / n).is_file() for n in ("check.mjs", "check.sh")),
             "a preflight script (tools/preflight/check.mjs or check.sh)", "Optional. " + boot),
            (any((root / ".github/workflows").glob("*")), "a CI workflow", "Optional. " + boot),
            (not verify or any((root / ".claude/skills").glob("run-*")),
             "a run skill for /flow:verify-build (.claude/skills/run-*)" if verify else
             "no run skill needed (verifyEnabled is false)",
             "/run-skill-generator writes one. Needed when the app takes more than one command to start; "
             "or set verifyEnabled to false.")):
        print("[PASS] %s" % label if ok else "[WARN] missing: %s\n       Fix: %s" % (label, fix))
    return 0


def cmd_save(a):
    root = repo_root()
    a.match, page = a.match.strip("` "), a.page or ""
    others = [p for p in pointers_saved() if p.match]
    taken = {p.name: p.match for p in others}
    if not a.name:                                 # the pointer this match already has, or one named after it
        same = [n for n, match in taken.items() if pattern_of(match) == pattern_of(a.match)]
        a.name = same[0] if same else re.sub(r"[^a-z0-9]+", "-", pattern_of(a.match)).strip("-") or "all"
    if page and "://" not in page:
        page = str(Path(os.path.expanduser(page)).resolve())
    target = config_dir() / "skills" / ("flow-profile-" + a.name) / "SKILL.md"
    old = read_text(target)
    problem = None
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.name):
        problem = "--name takes lowercase letters, digits and dashes"
    elif not re.fullmatch(r"[A-Za-z0-9._~%%+/:@%s-]+" % WILD, a.match) or len(page.splitlines()) > 1:
        problem = "--match takes one pattern with no spaces or quotes, such as github.com/acme/*; --page takes one line"
    elif in_repo(target) or (page and "://" not in page and in_repo(page)):
        problem = "the profile would sit inside this repo (%s)" % root
    elif old is None and target.exists():
        problem = "%s exists but can't be read as UTF-8 text" % target
    elif a.name in taken and pattern_of(taken[a.name]) != pattern_of(a.match):
        problem = "%s already covers %s. Pass another --name, or change its `match:` line first" % (target, taken[a.name])
    if problem:
        print("REFUSED: %s. Nothing was written." % problem, file=sys.stderr)
        return 2
    new = {"match": a.match, "page": page, "asked": ", ".join(IDS)}
    head, body = re.match(r"(---\n.*?\n---\n)?(.*)", old or "", re.S).groups()
    kept = []
    for line in body.strip("\n").splitlines():     # keep what the user wrote; replace only these lines
        m = FIELD.match(line)
        key = m.group(1).lower() if m else ""
        if key in new and new[key]:
            line = "%s: %s" % (key, new.pop(key))
        kept.append(line)
    kept = ["%s: %s" % kv for kv in new.items() if kv[1]] + kept
    target.parent.mkdir(parents=True, exist_ok=True)
    head = head or "---\nname: flow-profile-%s\ndescription: Flow profile for repositories under %s.\n---\n" % (
        a.name, a.match)
    target.write_text(head + "\n".join(kept) + "\n", encoding="utf-8")
    print("SAVED %s" % target)
    for p in others:
        if page and p.page == page and p.name != a.name:
            print("NOTE: %s points to this page too, for %s. Delete it if you meant to replace it." % (p.file, p.match))
    if not matches(a.match, origin()):
        print("NOTE: %s doesn't match the repo you're in (%s), so flow won't use this profile here."
              % (a.match, origin() or "no usable `origin` remote"))
    return 0


def cmd_checklist(_):
    print("Steps a guideline can plug into: %s\n" % ", ".join(STEPS))
    lines = suggestions()
    for item, question, _ in CHECKLIST:
        print("%-8s %s\n         suggested: %s" % (item, question, lines[item]))
    return 0


def cmd_draft(_):
    print("# How flow works here\n\nformat: %d\nmatch: %s" % (FORMAT, suggested_match(origin())))
    for item, line in suggestions().items():
        print(line + ("\n" if item == "commit" else ""))
    return 0


# ---------------------------------------------------------------- check

def installed_names(root):
    """Every skill and plugin a line could name: user, repo, and enabled plugins."""
    names = {p.parent.name for base in (config_dir() / "skills", root / ".claude/skills")
             for p in base.glob("*/SKILL.md")}

    def load(path):
        try:
            d = json.loads(read_text(path) or "{}")
        except ValueError:
            d = {}
        return d if isinstance(d, dict) else {}

    enabled = load(config_dir() / "settings.json").get("enabledPlugins") or {}
    for key, installs in (load(config_dir() / "plugins/installed_plugins.json").get("plugins") or {}).items():
        if enabled.get(key) is False:
            continue
        plugin = key.split("@")[0]
        names.add(plugin)
        for i in installs if isinstance(installs, list) else []:
            base = Path(i.get("installPath") or "/nonexistent")
            for s in [p.parent.name for p in base.glob("skills/*/SKILL.md")] + \
                     [p.stem for p in base.glob("commands/*.md")]:
                names.update((s, plugin + ":" + s))
    return names


def pointers(text):
    """Every pointer in a line, as (kind, value). Kinds: url, path, skill, name."""
    out = [("url", u.rstrip(".,;:")) for u in URL.findall(text)]
    rest = URL.sub(" ", text)
    out += [("path", p) for p in MDLINK.findall(rest) if not p.startswith("#")]
    rest = MDLINK.sub("] ", rest)
    for value, noun in TICK.findall(rest):
        value = value.strip()
        if value.lower() in PASSES + STEPS:
            continue
        if re.match(r"^/[\w:-]+$", value):
            out.append(("skill", value[1:]))
        elif noun:
            out.append(("skill", value))
        elif not re.search(r"\s", value) and ("/" in value or re.search(r"\.\w{2,4}$", value)):
            out.append(("path", value))
        elif re.search(r"\w[:-]\w", value):       # shaped like a skill; `main` and `CODEOWNERS` are not
            out.append(("name", value))
    rest = TICK.sub(" ", rest)
    out += [("skill", n) for n in NAMED.findall(rest)]
    for p in BARE_PATH.findall(rest):
        p = p.rstrip(".,;:")
        out.append(("skill", p[1:]) if re.match(r"^/[\w:-]+$", p) else ("path", p))
    return list(dict.fromkeys(out))


def resolve(kind, value, root, opened, names):
    """-> what is wrong with this pointer, or ''."""
    note = opened.get(value.rstrip("/"), "")
    if kind == "url":
        return "" if note else "%s has not been opened" % value
    if kind == "path":
        p = Path(os.path.expanduser(value))
        p = p if p.is_absolute() else root / p
        try:
            ok = p.is_dir() or p.stat().st_size > 0
        except OSError:
            ok = False
        return "" if ok else "%s does not exist, or is empty" % value
    if value in names or note:
        return ""
    if kind == "name" and shutil.which(value.split()[0]):
        return ""
    return "`%s` is not installed here" % value


def squash(s):
    return " ".join(re.sub(r"^[\s>*+-]+", "", s).split())


def locate(page, quote):
    """-> (block, context, problem). The whole line(s) quoted plus their sub-lines, and what they sit under."""
    lines = page.splitlines()
    indent = [len(ln) - len(ln.lstrip()) if ln.strip() else None for ln in lines]
    block, context = [], []
    for q in filter(None, map(squash, quote.splitlines())):
        hits = [i for i, ln in enumerate(lines) if squash(ln) == q] or \
               [i for i, ln in enumerate(lines) if q in squash(ln)]
        if not hits:
            return "", "", "the quoted line is not on the page"
        if len(hits) > 1:
            return "", "", "the quote fits %d lines on the page; quote a whole one" % len(hits)
        i = hits[0]
        block.append(lines[i])
        j = i + 1
        while j < len(lines) and (indent[j] is None or indent[j] > indent[i]):
            block += [lines[j]] if lines[j].strip() else []
            j += 1
        level = indent[i]
        for k in range(i - 1, -1, -1):             # parents by indent, then the nearest heading
            if lines[k].startswith("#"):
                context.append(lines[k])
                break
            if indent[k] is not None and indent[k] < level:
                context.append(lines[k])
                level = indent[k]
    return "\n".join(dict.fromkeys(block)), "\n".join(context), ""


def plain_line(text):
    """The answer without its label, so "Design system: none" doesn't read as naming one."""
    return re.sub(r"^[^:\n]*:", "", text, count=1)


def judge(item, text, context, root, opened, names):
    """-> (state, reason) for the text that answers an item."""
    if not text.strip() or re.match(r"^[^:]*:\W*$", text):
        return "MISSING", ""
    hole = PLACEHOLDER.search(TICK.sub(" ", text) if item == "commit" else text)
    if hole:
        return "BROKEN", "`%s` was never filled in" % hole.group(0)
    if item == "commit":                           # it names things NOT to write, so nothing to resolve
        return "COVERED", ""
    if item == "docs":
        kind, value = docs_place(text.split(":", 1)[-1].strip())
        if kind != "page":
            return ("BROKEN", value) if kind == "unusable" else ("COVERED", "")
    plain = URL.sub(" ", TICK.sub(" ", text + "\n" + context))
    if item in NEEDS_STEP and not re.search(r"\b(%s)\b" % "|".join(STEPS), plain, re.I):
        return "BROKEN", "it names no step to plug into (%s)" % ", ".join(STEPS)
    found = pointers(text)
    if item in NEEDS_STEP + ("design", "passes") and not found and GUIDE.search(plain_line(text)) and squash(text) != squash(untouched(item, text)):
        return "BROKEN", "it names a guide but not where it is"
    bad = [b for b in (resolve(k, v, root, opened, names) for k, v in found) if b]
    return ("BROKEN", "; ".join(bad)) if bad else ("COVERED", "")


def cmd_check(a):
    state, prof, remote = find()
    prof = prof if state == "profile" else None
    text = sys.stdin.read() if a.page == "-" else read_text(os.path.expanduser(a.page)) if a.page else \
        prof.text if prof else None
    if not (text or "").strip():
        print("CAN'T CHECK: %s" % (
            "%s is empty or does not open" % a.page if a.page else
            "open %s with your own tools and pass its text with --page -" % prof.where if prof else
            "no profile matches this repo; pass the page with --page"))
        return 2
    try:
        given = json.loads((sys.stdin.read() if a.answers == "-" else read_text(a.answers)) or "null") \
            if a.answers else {}
        quotes = {k: str(v) for k, v in given.get("quotes", {}).items() if v}
        opened = {k.rstrip("/"): str(v).strip() for k, v in given.get("opened", {}).items() if v}
    except (ValueError, AttributeError):
        print('CAN\'T CHECK: --answers takes {"quotes": {"<item>": "<line>"}, "opened": {"<link>": "<what opened>"}}')
        return 2
    if set(quotes) - set(IDS):
        print("CAN'T CHECK: not in the checklist: %s" % ", ".join(sorted(set(quotes) - set(IDS))))
        return 2

    root, names, fixed = repo_root(), installed_names(repo_root()), fields(text)
    rows = []                                      # state, item, detail
    fmt = fixed.get("format", "")
    if not fmt:
        rows.append(("MISSING", "format", "Suggested: format: %d" % FORMAT))
    elif fmt != str(FORMAT):
        rows.append(("BROKEN", "format", "this flow reads format %d and the page says %s. Update flow, or "
                     "let it rewrite the page" % (FORMAT, fmt)))
    pattern = fixed.get("match", "")
    if not pattern:
        rows.append(("MISSING", "match", "Suggested: match: " + suggested_match(remote)))
    elif prof and pattern_of(prof.match) != pattern_of(pattern):
        rows.append(("BROKEN", "match", "the page says %s and %s says %s" % (pattern, prof.file, prof.match)))
    elif remote and not matches(pattern, remote):
        rows.append(("BROKEN", "match", "%s does not fit this repo, %s" % (pattern, remote)))
    lines = suggestions()
    for item, question, _ in CHECKLIST:
        default, own, problem, context = lines[item], untouched(item, text), "", ""
        if item in ("docs", "commit"):
            line = "%s: %s" % (item, fixed[item]) if item in fixed else ""
        else:
            line, context, problem = locate(text, quotes.get(item) or own)
        if item == "docs" and docs_kept(fixed) is None:
            line, problem = "keep: " + fixed["keep"], UNCLEAR
        got, why = ("BROKEN", problem) if problem else judge(item, line, context, root, opened, names)
        if got == "MISSING":
            new = " (new in flow since your last setup)" if prof and prof.asked and item not in prof.asked else ""
            why = "%s%s Suggested: %s" % (question, new, default)
        elif got == "BROKEN":
            why += '. Line: "%s"' % squash(line or quotes.get(item, ""))
        else:
            seen = ["%s = %s" % (v, opened[v.rstrip("/")]) for _k, v in pointers(line) if v.rstrip("/") in opened]
            why = '"%s"%s' % (squash(line), " (the agent opened: %s)" % "; ".join(seen) if seen else
                              " (flow's default)" if own and squash(line) == squash(own) else "")
            if item == "docs" and "keep" in fixed:
                why += ' "keep: %s"' % fixed["keep"]
            if item == "docs" and docs_place(fixed["docs"])[0] == "none":
                why += " BUT each feature's record %s." % LOST
        rows.append((got, item, why))
    for got, item, why in rows:
        print("%-8s %-8s %s" % (got, item, why))
    count = {s: sum(r[0] == s for r in rows) for s in ("COVERED", "MISSING", "BROKEN")}
    print("%(COVERED)d covered, %(MISSING)d missing, %(BROKEN)d broken" % count)
    return 1 if count["MISSING"] or count["BROKEN"] else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="profile.py")
    sub = ap.add_subparsers(dest="cmd")
    sub.required = True
    for name, fn in (("find", cmd_find), ("docs-dir", cmd_docs_dir), ("doctor", cmd_doctor),
                     ("checklist", cmd_checklist), ("draft", cmd_draft), ("slot", cmd_slot), ("save", cmd_save), ("check", cmd_check)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        if name == "slot":
            p.add_argument("name")
        elif name == "save":
            p.add_argument("--name")
            p.add_argument("--match", required=True)
            p.add_argument("--page")
        elif name == "check":
            p.add_argument("--page")
            p.add_argument("--answers")
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
