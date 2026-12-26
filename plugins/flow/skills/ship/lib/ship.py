#!/usr/bin/env python3
"""What /flow:ship does on this machine and on GitHub. The skill says what has to be true; this does it and says what isn't.

    ship.py start                 is there something to ship, from a branch that can be shipped? Empties the list of open items
    ship.py docs                  does this branch add its history entry and release note? Is a picture owed?
    ship.py check                 what is still open: the review, the record, and on a visible change its walkthrough and picture
    ship.py waive ID              the person takes that one open item as it is
    ship.py pr [--base BRANCH]    write the pull request, a draft while anything is open, and read it back
    ship.py ci                    wait for GitHub's checks, then write the pull request again with what they said
    ship.py handoff               the message that asks for the decision
    ship.py coherent              does the open pull request still say what flow wrote? `/flow:doctor` asks this

Each takes `--record FILE` when the feature record is a page or in the conversation, and `--docs-dir DIR` for a profile's docs folder.
`pr` and `ci` take `--plain FILE`, a body written by hand, for a profile that keeps flow out of the pull request.
The pull request's title and text come from `.flow/pr.json`; `pr-body.py` lists its fields.

`Mode: spike` in the record changes three things: a spike has no list of open items, so anything open stops it; its title starts
`spike:` and it carries that label; and only a failing check makes it a draft.

Exit 0 is yes, 1 is no with the reason, 2 is "could not tell", which is never a yes, and 3 is "something is open".
Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import contextlib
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

HERE = Path(__file__).resolve().parent
FLOW = HERE.parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BODY = load("flow_pr_body", HERE / "pr-body.py")
CHECKS = load("flow_checks", HERE / "ship-readiness.py")
COHERE = load("flow_coherence", HERE / "pr-coherence.py")
REVIEW = load("flow_review", FLOW / "skills/review/lib/review.py")
ASK, TRIAGE, RECORD = BODY.ASK, BODY.TRIAGE, BODY.RECORD

RAN, FIX = "ship-ci.json", "ci-fix.txt"     # what the checks said and about which commit; the fix the agent proposes for a red one
CI_KINDS = ("ci-failing", "ci-pending", "ci-unknown")
UNSEEN = ("This change is visible, and there is no walkthrough of this code or no picture of it to decide on")
CARDS = re.compile(r"projectCards|Projects \(classic\)", re.I)      # `gh` asks for a field GitHub dropped, and fails


class No(Exception):
    """Something that has to be true isn't."""


class CantTell(Exception):
    """Something this needs couldn't be read. Never a yes."""


def sh(*cmd, timeout=None, env=None):
    """A finished command. A program that isn't there is exit 127, as in a shell."""
    try:
        return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env)
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(cmd, 127, "", str(exc))


def git(*args):
    return (RECORD.git(*args) or "").strip()


def default_branch():
    return re.sub("^refs/remotes/origin/", "", git("symbolic-ref", "refs/remotes/origin/HEAD")) \
        or str(RECORD.config().get("defaultBranch") or "main")


class Run:
    """This branch, its record, its pull request, and what is open."""

    def __init__(self, args):
        self.args = args
        self.branch, self.head = RECORD.current_branch(), git("rev-parse", "HEAD")
        if not self.branch:
            raise No("no branch is checked out here, so there is nothing to ship. Check out the feature's branch")
        try:
            path = args.record or RECORD.record_path(args)
            text = Path(path).read_text(encoding="utf-8") if path and Path(path).is_file() else ""
        except (OSError, UnicodeDecodeError) as exc:
            raise CantTell(f"the feature record can't be read: {exc}")
        self.spike = RECORD.mode(text) == "spike"
        self._live = None

    def flags(self):
        return [x for name, v in (("--record", self.args.record), ("--docs-dir", self.args.docs_dir)) if v for x in (name, str(v))]

    # ------------------------------------------------------------------------------------ the pull request on GitHub

    def live(self, again=False):
        """The open pull request as GitHub has it now, or None: {number, url, title, body, draft, head}."""
        if self._live is None or again:
            said = sh("gh", "pr", "list", "--head", self.branch, "--state", "open", "--json", "number,url,headRefOid", "--limit", "20")
            if said.returncode:
                raise CantTell(f"GitHub couldn't say whether a pull request is open: {said.stderr.strip()[:300]}")
            # Somebody else's fork can have a branch of this name. Its commit isn't in this clone.
            ours = [p for p in json.loads(said.stdout or "[]") if git("cat-file", "-t", p["headRefOid"]) == "commit"]
            self._live = fetch(ours[0]) if ours else {}
        return self._live or None

    def live_file(self):
        """Its text in a file. It holds answers given on another machine, so leaving it out would ask them again."""
        pr = self.live()
        if not pr:
            return None
        path = ASK.scratch("live-body.md")
        path.write_text(pr["body"], encoding="utf-8")
        return path

    def pushed(self):
        if git("rev-list", "--count", "HEAD", "--not", "--remotes") != "0":
            raise No("this commit isn't pushed, and a pull request shows what is. Run: git push -u origin HEAD")

    # ------------------------------------------------------------------------------------------------ what is open

    def state(self):
        """Answers and attempts so far. On a machine that has none, the pull request's text is the record of them."""
        path = Path(TRIAGE._default_state_path(self.branch))
        if not path.exists():
            old = self.live()
            kept = TRIAGE.load_state(self.branch, None, old["body"] if old else None)
            TRIAGE._write_state(self.branch, None, lambda d: d.update(waivers=kept["waivers"], attempts=kept["attempts"], recovered=bool(old)))
        return TRIAGE.load_state(self.branch, None, None)

    def note(self, key, entry):
        told = {k: entry[k] for k in ("fingerprint", "kind", "finding")}
        TRIAGE._write_state(self.branch, None, lambda d: told in d[key] or d[key].append(told))

    def file(self, kind, needs=None, finding=None, fix=""):
        """Replace this kind's line in the list of open items, or take it out."""
        path = Path(TRIAGE._default_manifest_path(self.branch))
        old = path.read_text(encoding="utf-8", errors="replace").split("\n") if path.exists() else []
        kept = [ln for ln in old if ln and not ln.startswith(f"- [{kind}] ")]
        if finding:
            kept.append(TRIAGE.entry_line(kind, needs, TRIAGE.clean_text(finding), TRIAGE.clean_text(fix)))
        path.write_text("".join(ln + "\n" for ln in kept), encoding="utf-8")

    def unseen(self):
        """What a person would be missing on a visible change, or ""."""
        ch = REVIEW.Change(self.args.record, self.args.docs_dir)
        ran = REVIEW.behavior_buffer(ch) or {}
        if not (ran.get("visual") or ch.looks_different()[0]):
            return ""
        out = [] if ran.get("frames") else ["a /flow:verify-build walkthrough of this code, with at least one picture"]
        shown = pr_input(must=False).get("picture")
        try:
            BODY.checked_picture(shown) if isinstance(shown, dict) else out.append("a picture to decide on, named in `picture`")
        except (ASK.Bad, ASK.CantAsk) as exc:
            out.append(f"a picture to decide on ({exc})")
        return " and ".join(out)

    def open(self):
        """Ask everything again and return (triage's answer, what the review printed)."""
        state, path = self.state(), TRIAGE._default_manifest_path(self.branch)
        said = sh(sys.executable, FLOW / "skills/review/lib/review.py", "verdict", "--manifest", path, *self.flags())
        if said.returncode not in (0, 3):
            raise CantTell(f"the review couldn't say what is open (exit {said.returncode}): {said.stderr.strip()[-600:]}")
        for kind in (("record", "visual-deliverable") if self.spike else ()) + (CI_KINDS if self.spike or self.checks() is None else ()):
            self.file(kind)         # not a spike's to answer, or about an earlier commit
        if not self.spike:
            ready = sh(sys.executable, FLOW / "skills/flow/lib/record.py", "check", *([self.args.record] if self.args.record else []),
                       *(["--docs-dir", self.args.docs_dir] if self.args.docs_dir else []), "--for", "merge")
            why = (ready.stdout + ready.stderr).strip() or "The feature record could not be checked."
            self.file("record", "re-run", why if ready.returncode else None)
            gap = self.unseen()
            self.file("visual-deliverable", "re-run", UNSEEN if gap else None, gap and f"make what is missing: {gap}")
        entries = TRIAGE._load_entries(path)
        if self.spike:      # only a yes, or a review that has nothing left, lets a spike go on. A leaked key takes neither
            yes = {w["fingerprint"] for w in state["waivers"]}
            entries = [e for e in entries if e["fingerprint"] not in yes or e["needs"] in TRIAGE.OUT_OF_SESSION_VERBS]
        return TRIAGE.classify(entries, state), said.stdout

    # ---------------------------------------------------------------------------------------------- GitHub's checks

    def checks(self):
        """What they said about this very commit, or None when nobody has looked."""
        try:
            ran = json.loads(ASK.scratch(RAN).read_text(encoding="utf-8"))
            return ran["state"] if ran["head"] == self.head and ran["state"] in BODY.CI else None
        except (OSError, ValueError, KeyError, TypeError):
            return None


def fetch(pr):
    """One pull request, by the route that works: some versions of `gh` ask for project boards and fail."""
    host, repo, number = re.match(r"https://([^/]+)/([^/]+/[^/]+)/pull/(\d+)", pr["url"]).groups()
    said, draft, head = sh("gh", "pr", "view", number, "--json", "title,body,isDraft,headRefOid"), "isDraft", lambda d: d["headRefOid"]
    if said.returncode:
        said, draft, head = sh("gh", "api", "--hostname", host, f"repos/{repo}/pulls/{number}"), "draft", lambda d: d["head"]["sha"]
    try:
        got = json.loads(said.stdout)
        return {"number": number, "url": pr["url"], "host": host, "repo": repo, "title": got["title"], "body": got["body"] or "",
                "draft": bool(got[draft]), "head": head(got)}
    except (ValueError, KeyError, TypeError):
        raise CantTell(f"pull request #{number} couldn't be read: {said.stderr.strip()[:300]}")


def write(pr, did, *fallback):
    """One change to a pull request. The other route is only for the project-board failure."""
    if did.returncode and CARDS.search(did.stderr):
        did = sh("gh", "api", "--hostname", pr["host"], *fallback)
    if did.returncode:
        raise No(f"GitHub refused the change to #{pr['number']}: {did.stderr.strip()[:400]}")


def set_draft(pr, draft):
    did = sh("gh", "pr", "ready", pr["number"], *(["--undo"] if draft else []))
    node = sh("gh", "api", "--hostname", pr["host"], f"repos/{pr['repo']}/pulls/{pr['number']}", "-q", ".node_id").stdout.strip() if did.returncode else ""
    change = "convertPullRequestToDraft" if draft else "markPullRequestReadyForReview"
    write(pr, did, "graphql", "-f", "query=mutation($id:ID!){%s(input:{pullRequestId:$id}){pullRequest{isDraft}}}" % change, "-f", f"id={node}")


def same(text):
    return text.replace("\r\n", "\n").strip()


def pr_input(must=True):
    path = ASK.scratch(BODY.INPUT)
    try:
        a = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if not must:
            return {}
        raise No(f"write what the person decides on to {path} first; pr-body.py lists the fields")
    except (OSError, ValueError) as exc:
        raise No(f"{path} can't be read as JSON: {exc}")
    if not isinstance(a, dict):
        raise No(f"{path} must hold a JSON object")
    return a


def publish(run, base=None, plain=None):
    """Write the pull request from what is true now. Returns it, as read back from GitHub."""
    run.pushed()
    result, _ = run.open()
    a, pr, ci = pr_input(), run.live(), run.checks()
    if run.spike and result["residual"]:
        raise No("a spike has no list to carry what is open. Settle it, or have the person take it as it is:\n" + listed(result, run.spike))
    try:
        title = BODY.title(a)
        if run.spike != (a.get("scope") == "spike") or run.spike != title.startswith("spike:"):
            raise ASK.Bad("the record says `Mode: spike`, so `scope` is `spike` and the title starts `spike:`" if run.spike else
                          "`scope` or the title says this is a spike, and the record doesn't")
        a_run = argparse.Namespace(ci=ci or "ci-pending", pr=pr and pr["url"], pr_body=run.live_file(), record=run.args.record,
                                   docs_dir=run.args.docs_dir, all=False, records=[run.args.record] if run.args.record else None)
        facts = BODY.Facts(a_run, run.spike)
        text = Path(plain).read_text(encoding="utf-8") if plain else BODY.body(a, a_run, facts)
        if plain and COHERE.has_manifest(text):
            raise ASK.Bad("a body written by hand can't hold flow's not-ready list")
        BODY.keep_out(a, text)
    except (ASK.Bad, ASK.CantAsk):
        if pr and not pr["draft"]:      # what it says now may be "safe to merge", about other code
            set_draft(pr, True)
        raise
    # A draft isn't called ready until the checks on this commit have been read.
    draft = facts.draft or bool(pr and pr["draft"] and ci is None)
    out = ASK.scratch("pr-body.md")
    out.write_text(text + "\n", encoding="utf-8")
    if pr:
        if draft and not pr["draft"]:
            set_draft(pr, True)
        write(pr, sh("gh", "pr", "edit", pr["number"], f"--title={title}", "--body-file", out, *(["--add-label", "spike"] if run.spike else [])),
              "-X", "PATCH", f"repos/{pr['repo']}/pulls/{pr['number']}", "-f", f"title={title}", "-F", f"body=@{out}")
        if pr["draft"] and not draft:
            set_draft(pr, False)
    else:
        did = sh("gh", "pr", "create", "--head", run.branch, "--base", base or default_branch(), f"--title={title}", "--body-file", out,
                 *(["--draft"] if draft else []), *(["--label", "spike"] if run.spike else []))
        if did.returncode:
            raise No(f"GitHub didn't open the pull request: {did.stderr.strip()[:400]}")
    for wait in (0, 2, 5):      # `gh` can say yes and change nothing, so only what GitHub shows counts
        time.sleep(wait)
        now = run.live(again=True)
        wrong = ["there is no open pull request"] if not now else [what for what, ok in (
            ("the title", now["title"] == title), ("the text", same(now["body"]) == same(text)), ("draft or ready", now["draft"] == draft)) if not ok]
        if not wrong:
            print(f"[ship] {'draft' if draft else 'ready'}: {now['url']}")
            return now
    raise No(f"GitHub doesn't show what was sent: {', '.join(wrong)}. Don't report this as done; run it again")


def listed(result, spike=False):
    out = []
    for e in result["residual"]:
        how = {"auto": "make it now, once", "blocked": "needs an action outside this session"}.get(e["class"], "the person decides")
        if not waivable(e, spike) and e["class"] == "ask":
            how = "has to pass; no answer clears it"
        fix = e.get("drafted_resolution") or ""
        out.append(f"- {ident(e)} ({how}): {e['finding']}" + (f"\n    proposed: {fix}" if fix and fix != "(none drafted)" else ""))
    return "\n".join(out)


def ident(e):
    """Made from the finding's own words: it can't slide onto another item, and a reworded finding needs a new answer."""
    return f"{e['kind']}-{e['fingerprint'][:6]}"


def waivable(e, spike=False):
    return e["waivable"] or spike and e["needs"] not in TRIAGE.OUT_OF_SESSION_VERBS


# ---------------------------------------------------------------------------------------------------- the commands

def cmd_start(args):
    missing = [t for t in ("gh", "jq") if not shutil.which(t)]
    if missing:
        raise No(f"{' and '.join(missing)} not installed. macOS: brew install {' '.join(missing)}. Debian or Ubuntu: apt install "
                 f"{' '.join(missing)}. Then, for gh: gh auth login")
    run, base = Run(args), default_branch()
    if sh("git", "fetch", "-q", "origin").returncode:
        print("⚠️ [ship] couldn't reach origin, so this compares with the last copy of it", file=sys.stderr)
    behind = git("rev-list", "--count", f"HEAD..origin/{base}")
    if not behind:
        raise CantTell(f"there is no origin/{base} to compare this branch with")
    if sh("git", "merge-base", "--is-ancestor", f"origin/{base}", "HEAD").returncode:
        raise No(f"this branch is {behind} commit(s) behind origin/{base}, so its diff would show other people's work as undone. "
                 f"Run: git rebase origin/{base}")
    if git("rev-list", "--count", f"origin/{base}..HEAD") == "0" and not git("status", "--porcelain"):
        raise No(f"nothing to ship: no commits beyond origin/{base} and no changes")
    if run.branch == base:
        prefix = str(RECORD.config().get("branchPrefix") or "") + ("spike/" if run.spike else "")
        raise No(f"this is the default branch. Run: git checkout -b '{prefix}<short-name>'")
    run.state()
    Path(TRIAGE._default_manifest_path(run.branch)).write_text("", encoding="utf-8")
    ASK.scratch(BODY.INPUT), ASK.scratch(RAN), ASK.scratch(FIX)       # clears links a cloned branch planted
    pr = run.live()
    print(f"[ship] {run.branch} onto {base} · mode {'spike' if run.spike else 'feature or tiny'} · "
          + (f"updating {pr['url']}" if pr else "no pull request yet"))


def cmd_check(args):
    run = Run(args)
    result, said = run.open()
    print(said.strip() + "\n")
    if not result["residual"]:
        print("[ship] nothing is open" + (f", {len(result['waived'])} taken as they are by the person" if result["waived"] else ""))
        return 0
    print(f"[ship] {len(result['residual'])} open\n{listed(result, run.spike)}")
    for e in result["residual"]:
        if e["class"] == "auto":
            run.note("attempts", e)
    return 3


def cmd_waive(args):
    run = Run(args)
    state = run.state()
    found = [e for e in TRIAGE.classify(TRIAGE._load_entries(TRIAGE._default_manifest_path(run.branch)), state)["residual"] if ident(e) == args.id]
    if not found:
        raise No(f"no open item is called {args.id}. Run `ship.py check` for the list as it is now; a reworded item needs a new answer")
    if not waivable(found[0], run.spike):
        raise No(f"{args.id} can't be taken as it is, so the pull request stays a draft. They can mark it ready on GitHub themselves")
    run.note("waivers", found[0])
    print(f"[ship] taken as it is: {found[0]['finding']}")


def cmd_pr(args):
    publish(Run(args), args.base, args.plain)


def look(run, pr, settled):
    said = sh("gh", "pr", "view", pr["number"], "--json", "statusCheckRollup,mergeStateStatus,headRefOid")
    try:
        blob = json.loads(said.stdout) if said.returncode == 0 else None
    except ValueError:
        blob = None
    if not isinstance(blob, dict):
        return None, CHECKS.ci_condition(None, unreadable_reason="GitHub couldn't be asked about the checks, which is not evidence that they pass.")
    if blob.get("headRefOid") != run.head:
        return False, CHECKS.ci_condition(None, unreadable_reason="GitHub still shows an earlier commit, so its checks aren't about this one.")
    return bool(blob.get("statusCheckRollup")), CHECKS.ci_condition(blob, settled=settled)


def cmd_ci(args):
    run = Run(args)
    run.pushed()
    pr = run.live()
    if not pr:
        raise No("there is no pull request yet, and checks start with one. Run `ship.py pr`")
    fix = ASK.scratch(FIX)
    if run.checks() is None and fix.exists():       # it was for another commit
        fix.unlink()
    wait = RECORD.config().get("ciWaitSeconds", 600)
    if isinstance(wait, bool) or not isinstance(wait, int) or wait < 0:
        print(f"⚠️ [ship] ciWaitSeconds must be a whole number of seconds, not {str(wait)[:40]!r}; waiting up to 600", file=sys.stderr)
        wait = 600
    end = time.monotonic() + wait
    for settled in (False, True):
        with contextlib.suppress(subprocess.TimeoutExpired):
            if end > time.monotonic():      # its exit code is no answer: 1 is a red check, no checks and no pull request alike
                sh("gh", "pr", "checks", pr["number"], "--watch", "--fail-fast", timeout=end - time.monotonic())
        seen, told = look(run, pr, settled)
        if seen is not False:
            break
        if not settled:     # a new pull request or push has no checks for some seconds, and so does a project with no CI
            time.sleep(float(os.environ.get("FLOW_CI_SETTLE_SECONDS", 20)))
    kind = told["kind"]
    for k in CI_KINDS:
        run.file(k)
    if kind and not run.spike:
        proposed = fix.read_text(encoding="utf-8", errors="replace") if fix.exists() else ""
        run.file(kind, "regression fix" if kind == "ci-failing" else "re-run", told["reason"], proposed if kind == "ci-failing" else "")
    ASK.scratch(RAN).write_text(json.dumps({"head": run.head, "state": kind or "pass"}), encoding="utf-8")
    print(f"[ship] {told['reason']}" + "".join(f"\n- {f['name']}: {f['url']}" for f in told["failing"]))
    publish(run, plain=args.plain)
    if kind == "ci-failing" and not fix.exists():
        print(f"Read the log and write the fix you propose, in plain words, to {fix}. Then run this again. Don't apply it: the person decides")
    return 3 if kind else 0


def coherent(pr):
    """What contradicts itself in a pull request flow wrote, in words, or ""."""
    wrong = [COHERE.contradiction(pr["body"], pr["draft"]), BODY.LEAD in pr["body"] and COHERE.forged_test_plan(pr["body"], required=True)]
    return "; ".join(filter(None, wrong))


def cmd_coherent(args):
    pr = Run(args).live()
    wrong = coherent(pr) if pr else ""
    if wrong:
        raise No(f"#{pr['number']} contradicts itself: {wrong}. Don't edit it by hand; run `ship.py pr`")
    print(f"[ship] #{pr['number']} says what flow wrote" if pr else "[ship] no open pull request for this branch")


def cmd_handoff(args):
    run = Run(args)
    run.pushed()
    pr = run.live()
    if not pr:
        raise No("there is no pull request to hand over. Run `ship.py pr`")
    wrong = coherent(pr)
    if wrong:
        raise No(f"#{pr['number']} contradicts itself, so it isn't ready to hand over: {wrong}. Run `ship.py pr`")
    print(BODY.handoff(pr_input(), argparse.Namespace(
        ci=run.checks() or "ci-pending", pr=pr["url"], pr_body=run.live_file(), record=args.record, docs_dir=args.docs_dir, all=False,
        records=[args.record] if args.record else None)))


# ---------------------------------------------------------------------------------------------------- the doc gate

ENTRY = re.compile(r"^[-* ]*Branch(?::\**|\*+:)[ \t]*`?([^\s`]+)", re.M)
SKIPPED = re.compile(r"^\*\*Changelog:\*\* none — *[^\s<]", re.M)
RESOLVED = re.compile(r"^(?:DIR|FILE) (.+) \((?:scaffolded|no entries yet|\d+ (?:entries|lines)).*", re.M)


class Docs:
    """What this branch adds under the docs slots. Uncommitted files count: they are staged in a copy of the index, never in yours."""

    def __init__(self, branch, base, tmp):
        self.branch, self.base = branch, base
        self.env = {**os.environ, "GIT_INDEX_FILE": tmp}

    def git(self, *args):
        return sh("git", "-c", "core.quotePath=false", *args, env=self.env)

    def where(self, slot, default):
        """(its path or "", what the resolver said)."""
        if str(RECORD.config().get(slot) or "").startswith("-"):
            raise No(f"doc gate — {slot} starts with '-', which commands would read as an option. Fix it in flow.config.json")
        said = sh("sh", FLOW / "lib/resolve-doc-slot.sh", slot, default).stdout.strip()
        got = RESOLVED.search(said)
        path = got.group(1) if got else ""
        if path and Path(path).exists() and not self.outside(path) and self.git("add", "-A", "--", path).returncode:
            print(f"⚠️ [doc-gate] could not read uncommitted files under {path}; only staged and committed ones count.", file=sys.stderr)
        return path, said

    @staticmethod
    def outside(path):
        real = Path(os.path.realpath(path))
        return bool(path) and RECORD.root() not in [real, *real.parents]

    def written(self, path):
        """A folder counts new entry files, not renamed ones; a single file counts any edit. Outside this repo there is no diff,
        so an entry counts when its Branch line names this branch."""
        if not path:
            return []
        if self.outside(path):
            files = [Path(path)] if Path(path).is_file() else sorted(Path(path).rglob("*.md"))
            return [str(f) for f in files if f.name != "README.md" and not f.name.startswith("_") and self.branch
                    and self.branch in (m.rstrip(",;.") for m in ENTRY.findall(f.read_text(encoding="utf-8", errors="replace")))]
        only = ["--diff-filter=A", "-M"] if Path(path).is_dir() else []
        names = [n for n in self.git("diff", "--cached", "--name-only", "-z", *only, self.base, "--", path).stdout.split("\0") if n]
        return [n for n in names if not only or n.endswith(".md") and not re.search(r"(?:^|/)(?:README\.md|_[^/]*)$", n)]

    def skipped(self, entries):
        added = (ln[1:] for e in entries for ln in self.git("diff", "--cached", self.base, "--", e).stdout.split("\n") if ln.startswith("+"))
        return SKIPPED.search("\n".join(added))


def doc_gate(run, tmp):
    """The one line that says how it went. Raises No when an entry is missing."""
    trunk = default_branch()
    base = git("merge-base", f"origin/{trunk}", "HEAD")
    if not base:
        raise No(f"doc gate — no merge base with origin/{trunk}, so what this branch adds can't be read. Run: git fetch origin {trunk} "
                 "(add --unshallow in a shallow clone), then run this again")
    docs = Docs(run.branch, base, tmp)
    # No project has the default passed for the release note, so an unset slot resolves to nothing.
    (hist, hsaid), (clog, csaid) = docs.where("historyPath", "dev-docs/history.md"), docs.where("changelogPath", "no-changelog")
    if "[resolve-doc-slot] ASK:" in hsaid:
        raise No(f"doc gate — flow doesn't know where this repo's docs go. Ask the person. {hsaid}")
    if hsaid.splitlines()[-1:] and hsaid.splitlines()[-1].startswith("NOT KEPT historyPath:"):
        return "PASS — history: not kept by this profile, so no entry is needed."
    if not hist and hsaid.startswith("PROFILE"):
        return f"⚠️ not checked — only you can see where the history entry goes. Make sure this branch's entry is written there. {hsaid}"
    entry = docs.written(hist)
    if not entry:
        raise No(f"doc gate — this branch adds no history entry under {hist or 'the history slot'}. The resolver says: {hsaid}. Write one, "
                 "then run this again. Editing an older entry in a history directory does not count."
                 + (f" Outside the repo, the entry also needs the line '**Branch:** {run.branch}'." if docs.outside(hist) else ""))
    said, note = f"PASS — history: {', '.join(entry)}.", [] if docs.outside(clog) else docs.written(clog)
    if note:
        return f"{said} Release note: {', '.join(note)}."
    if not clog:
        return f"{said} " + (f"⚠️ Release note: not checked. {csaid}" if "⚠️" in csaid else "Release note: N/A (no changelogPath).")
    if docs.outside(clog) or docs.outside(hist):
        return f"{said} ⚠️ Release note: not checked, because these docs live outside the repo and a note doesn't name its branch."
    if docs.skipped(entry):
        return f"{said} Release note: none, reason given in the entry."
    raise No(f"doc gate — no release note under {clog}. Write one, or put '**Changelog:** none — <reason>' in the history entry")


def cmd_docs(args):
    run = Run(args)
    index = Path(git("rev-parse", "--git-path", "index"))
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "index"
        if index.exists():
            shutil.copyfile(str(index), str(copy))
        print(f"[doc-gate] {doc_gate(run, str(copy))}")
    try:
        visible = REVIEW.Change(args.record, args.docs_dir).looks_different()[0]
        beside = Path(RECORD.record_dir(RECORD.config())) / RECORD.slug(run.branch)
        print(f"[picture] {f'this change is visible, so it needs one, in {beside}/' if visible else 'none needed: nothing visible changed'}")
    except REVIEW.CantTell as exc:
        print(f"⚠️ [picture] can't tell {exc}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ship.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    for name, fn in (("start", cmd_start), ("docs", cmd_docs), ("check", cmd_check), ("waive", cmd_waive), ("pr", cmd_pr), ("ci", cmd_ci),
                     ("handoff", cmd_handoff), ("coherent", cmd_coherent)):
        p = sub.add_parser(name)
        p.add_argument("--record", type=os.path.abspath, help="a file holding the feature record's text, when it lives on a page")
        p.add_argument("--docs-dir", type=os.path.abspath, help="the profile's docs folder for this repo")
        p.set_defaults(fn=fn)
        if name == "waive":
            p.add_argument("id", help="the item, as `check` names it")
        if name == "pr":
            p.add_argument("--base", help="the branch this goes onto, when it depends on another open pull request")
        if name in ("pr", "ci"):
            p.add_argument("--plain", type=os.path.abspath, help="the text, written by hand, when a profile keeps flow out of the pull request")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick a command: start, docs, check, waive, pr, ci, handoff or coherent")
    try:
        os.chdir(str(RECORD.root()))
        return args.fn(args) or 0
    except (No, ASK.Bad) as exc:
        print(f"⚠️ [ship] no: {exc}", file=sys.stderr)
        return 1
    except (CantTell, ASK.CantAsk, REVIEW.CantTell, OSError) as exc:
        print(f"⚠️ [ship] can't tell: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
