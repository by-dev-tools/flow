#!/usr/bin/env python3
"""What /flow:ship does on this machine and on GitHub. The skill says what has to be true; this does it and says what isn't.

    ship.py start                 is there something to ship, from a branch that can be shipped?
    ship.py docs                  does this branch add its history entry and release note? Is a picture owed?
    ship.py check                 what is still open: the review, the record, and on a visible change its walkthrough and picture
    ship.py waive ID              the person takes that one open item as it is
    ship.py pr [--base NUMBER]    write the pull request, a draft while anything is open, and read it back. `--base` is the number of the
                                  open one it goes onto, or `default`
    ship.py ci                    wait for GitHub's checks, then write the pull request again with what they said
    ship.py merge [NUMBER]        merge it, when the owner's setting lets flow and it clears the bar; 3 when somebody else merges it.
                                  1 with a job for one fresh reader when only that is left.
                                  With a number: merge that one, whatever it changes, when the person typed "merge NUMBER" in this chat
    ship.py handoff               the message that asks for the decision
    ship.py coherent              does the open pull request still say what flow wrote? `/flow:doctor` asks this

Each takes `--record FILE` when the feature record is a page or in the conversation, and `--docs-dir DIR` for a profile's docs folder.
The pull request's title and text come from `.flow/pr.json`; `pr-body.py` lists its fields.

What is open is never kept: every command asks each check again. Only the person's answers are, in `.flow/` and in the pull request.
`Mode: spike` in the record changes four things: a spike has no list of open items, so anything open in the review stops it; it isn't
asked for the record's rows or a walkthrough, and one that changes a screen without a picture says so in its opening lines; its title
starts `spike:` and it carries that label; and of GitHub's checks only a failing one makes it a draft.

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
import shlex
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
GATE = load("flow_gate", FLOW / "skills/gate/lib/gate-classify.py")
ASK, TRIAGE, RECORD = BODY.ASK, BODY.TRIAGE, BODY.RECORD

RAN, FIX = "ship-ci.json", "ci-fix.txt"     # what the checks said and about which commit; the fix the agent proposes for a red one
SENT, SAID = "pr-sent.md", "said.txt"       # the last text GitHub showed as sent; the person's words about an unvetted dependency
UNSEEN = "This change is visible, and there is no walkthrough of this code or no picture of it to decide on"
ABOUT_CODE = ("record", "visual-deliverable", "unread", "verify-build", "toolchain")      # "nobody checked this", so an answer is about this code only
CARDS = re.compile(r"projectCards|Projects \(classic\)", re.I)      # `gh` asks for a field GitHub dropped, and fails


class No(Exception):
    """Something that has to be true isn't."""


class CantTell(Exception):
    """Something this needs couldn't be read. Never a yes."""


def pause(seconds):
    """GitHub takes a moment to show a write or start a check. A test's stand-in doesn't."""
    time.sleep(float(os.environ.get("FLOW_CI_SETTLE_SECONDS", seconds)))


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
    """The one the review compares with too."""
    base = REVIEW.diff_scope.resolve_base(RECORD.config())
    if not base:
        raise CantTell("there is no default branch here to compare with. Set `defaultBranch` in flow.config.json, or run: git fetch origin")
    return re.sub("^origin/", "", base)


class Run:
    """This branch, its record, its pull request, and what is open."""

    def __init__(self, args):
        self.args = args
        self.branch, self.head = RECORD.current_branch(), git("rev-parse", "HEAD")
        if not self.branch:
            raise CantTell("no branch is checked out here, so there is no telling what to ship. Check out the feature's branch")
        self._live = self._change = self.opened = None
        self.strangers, self.tried = "", ""     # repos with an open pull request for a branch of this name; where one we tried to open would be

    def __getattr__(self, name):
        """The record's text and whether it is a spike's, read when first asked for, so that one nobody can read doesn't stop ship before an old
        yes is taken down."""
        if name not in ("record", "spike"):
            raise AttributeError(name)
        try:
            path = self.args.record or RECORD.record_path(self.args)
            text = Path(path).read_text(encoding="utf-8") if path and Path(path).is_file() else ""
        except (OSError, UnicodeDecodeError) as exc:
            raise CantTell(f"the feature record can't be read: {exc}")
        self.record, self.spike = text, RECORD.mode(text) == "spike"
        return getattr(self, name)

    def change(self):
        self._change = self._change or REVIEW.Change(self.args.record, self.args.docs_dir)
        return self._change

    def entry(self, kind, needs, finding, fix=""):
        """An open item. One that says nobody checked something names the code it is about, docs aside, so that an answer doesn't cover what
        is written later."""
        if kind in ABOUT_CODE:
            ch = self.change()
            raw = (RECORD.git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", ch.base, "HEAD") or "").split("\0")
            code = sorted(f"{what.split()[3]} {f}" for what, f in zip(raw[::2], raw[1::2]) if not RECORD.is_doc(f, ch.skip))
            finding = f"{finding} (code {REVIEW.digest(*code)[:7]})"
        return TRIAGE.entry(kind, needs, finding, fix)

    # ------------------------------------------------------------------------------------ the pull request on GitHub

    def live(self, again=False):
        """The open pull request as GitHub has it now, or None."""
        if self._live is None or again:
            try:
                self._live = next(iter(self.ours()), {})
            except CantTell as exc:
                raise CantTell(f"{exc}. If this branch has a pull request open, it may still say \"safe to merge\" about older code, so look at it "
                               "before anybody merges it")
        return self._live or None

    def ours(self, state="open"):
        """Of the pull requests in this state for a branch of this name, those from the repo this branch is pushed to."""
        at = self.home()[2]
        said = sh("gh", "pr", "list", "--head", self.branch, "--state", state, "--limit", "20",
                  "--json", "id,number,url,title,body,isDraft,headRefOid,baseRefName,labels,headRepository,headRepositoryOwner,reviewDecision")
        if said.returncode:
            raise CantTell(f"GitHub couldn't say whether a pull request is {state}: {said.stderr.strip()[:300]}")
        try:
            found = json.loads(said.stdout or "[]")
        except ValueError:
            raise CantTell(f"GitHub's list of pull requests can't be read: {said.stdout.strip()[:100]!r}")
        ours = [p for p in found if source(p) == at]
        if found and not ours:      # a repo that was renamed or moved still answers to the address this clone has
            host = found[0]["url"].split("/")[2]
            now = name_now(host, at)
            ours = [p for p in found if source(p) == now.lower()]
        if state == "open":
            self.strangers = "" if ours else ", ".join(sorted({source(p) or "a fork that is gone" for p in found}))
        return ours

    def landed(self):
        """Those that merged with the very commit that is here."""
        return [p for p in self.ours("merged") if p["headRefOid"] == self.head]

    def none(self):
        """That there is no pull request, and whose the open ones of this name are."""
        at = self.home()[2]
        return "no open pull request for this branch" + (f" from {at}. The open ones of that name come from {self.strangers}. If one of those is where you push, say so: "
                                                         f"{self.setting()} <its remote>" if self.strangers else "")

    def setting(self):
        """Somebody pastes this, and git allows `;` and `$( )` in a contributor's branch name."""
        return f"git config {shlex.quote(f'branch.{self.branch}.pushRemote')}"

    def home(self):
        """(the remote this branch is pushed to, its address, `owner/repo`). Anybody can open a pull request from a fork with this branch's
        name and this very commit, and push other code to it later, so only the repo tells ours from theirs. It is `origin`, or what git's
        push settings name. Nothing else here says it: a stranger's fork can be a remote, hold this branch, and be what the branch follows."""
        # `git remote` lists a bare address too, once git keeps any setting for it.
        names, key = [n for n in git("remote").split() if git("config", f"remote.{n}.url") or git("config", f"remote.{n}.pushurl")], f"branch.{self.branch}"
        said, setting = git("config", f"{key}.pushRemote"), self.setting()
        if said and said not in names:          # `gh pr checkout` writes the contributor's address here, and `git push -u` leaves it
            raise CantTell(f"{key}.pushRemote doesn't name one of this clone's remotes that has an address, so it doesn't say whose pull request is ours. Say where "
                           f"you push this branch: {setting} <the remote>. Add a fork of yours with `git remote add` first")
        remote = said or git("config", "remote.pushDefault") or (names[0] if len(names) == 1 else "origin")
        if not said and git("config", f"{key}.remote") not in ("", remote) and git("config", f"{key}.merge") == f"refs/heads/{self.branch}":
            raise CantTell(f"this branch follows one of the same name that isn't on {remote}, so whose pull request is ours isn't known. Say where "
                           f"you push it: {setting} <the remote>")
        url = git("remote", "get-url", "--push", remote) if remote in names else remote       # git takes an address there too
        at = "/".join(REVIEW.flow_profile.normalize_remote(url).split("/")[-2:])
        if not at:
            raise CantTell("the address this branch is pushed to doesn't name a repository, so which pull request is ours isn't known")
        return remote, url, at

    def pushed(self):
        """Asks the remote itself: this clone's copy of it can be old or missing, and another remote that has the commit says nothing."""
        remote, url, at = self.home()
        ref = f"refs/heads/{self.branch}"
        said = sh("git", "ls-remote", "--", url, ref, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if said.returncode:
            raise CantTell(f"{at} couldn't be asked whether this commit is pushed: {said.stderr.strip()[:300]}")
        if f"{self.head}\t{ref}" not in said.stdout.splitlines():
            raise No(f"this commit isn't pushed to {at}, and a pull request shows what is. Run: git push -u {remote if remote == 'origin' else '<its remote>'} HEAD")

    # ------------------------------------------------------------------------------------------------ what is open

    def answers(self, *new):
        """What the person took as it is. On a machine that has no record of that, the pull request's text is the record."""
        path = ASK.scratch(f"ship-state-{RECORD.slug(self.branch)}.json")
        try:
            if path.exists() and REVIEW.brought(path):
                if new:
                    raise No(f"the branch holds {path}, so nothing written there counts. Take it out: git rm --cached {shlex.quote(str(path))}")
                raise ValueError("the branch brought it, so it isn't this person's")
            kept = json.loads(path.read_text(encoding="utf-8"))["waivers"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            if path.exists():
                print(f"⚠️ [ship] {path} can't be used ({exc}), so the answers come from the pull request", file=sys.stderr)
            kept = self.answers_there()
            new = new or ((None,) if kept is not None else ())      # answers that were turned down aren't written over with nothing
            kept = kept or []
        if new:
            kept += [{k: e[k] for k in ("fingerprint", "kind", "finding", "said") if k in e} for e in new if e]
            path.write_text(json.dumps({"waivers": kept}, indent=2), encoding="utf-8")
        return kept

    def answers_there(self):
        """Those in the pull request's text, or None when somebody else opened or edited it: they can put anything in there."""
        pr = self.live()
        there = TRIAGE.waivers_in(pr["body"]) if pr else []
        if not there:
            return there
        ask = ("query($id:ID!){viewer{login} node(id:$id){... on PullRequest{viewerDidAuthor userContentEdits(first:100){"
               "pageInfo{hasNextPage} nodes{editor{login}}}}}}")
        said = sh("gh", "api", "--hostname", pr["url"].split("/")[2], "graphql", "-f", f"query={ask}", "-f", f"id={pr['id']}")
        try:
            data = json.loads(said.stdout)["data"]
            me, opened, edits = data["viewer"]["login"], data["node"]["viewerDidAuthor"], data["node"]["userContentEdits"]
            # An editor GitHub can't name, or a page it didn't show, could be anybody.
            others = edits["pageInfo"]["hasNextPage"] or any((e["editor"] or {}).get("login") != me for e in edits["nodes"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise CantTell(f"#{pr['number']} holds answers, and GitHub couldn't say whether the person signed in here opened it and who edited it: "
                           f"{said.stderr.strip()[:300]}")
        if opened and not others:
            return there
        print(f"⚠️ [ship] #{pr['number']} was {'edited' if opened else 'opened'} by somebody else, so the answers in its text may not be this person's", file=sys.stderr)
        return None

    def outdated(self, shown):
        """Was this picture committed before the screen's code last changed? Only a repo's own docs have a commit to tell by."""
        return ASK.home()[0] == "repo" and self.change().newer(git("log", "-1", "--format=%H", "--", shown["file"]), "design") != []

    def unseen(self):
        """What a person would be missing on a visible change, or ""."""
        ch = self.change()
        ran = REVIEW.behavior_buffer(ch) or {}
        if not ch.visible()[0]:
            return ""
        out = [] if ran.get("frames") else ["a /flow:verify-build walkthrough of this code, with at least one picture"]
        shown = pr_input(must=False).get("picture")
        try:
            if not isinstance(shown, dict):
                out.append("a picture to decide on, named in `picture`")
            elif BODY.checked_picture(shown) and self.outdated(shown):
                # The same picture taken again is the same file to git, so a new name is what tells them apart.
                out.append("a picture taken after what it shows last changed, saved under a new name")
        except (ASK.Bad, ASK.CantAsk) as exc:
            out.append(f"a picture to decide on ({exc})")
        return " and ".join(out)

    def reviewed(self):
        """(what is open in the review, the finished command)."""
        listed = ASK.scratch("review-open.json")
        said = sh(sys.executable, FLOW / "skills/review/lib/review.py", "verdict", "--list", listed,
                  *(["--record", self.args.record] if self.args.record else []), *self.docs())
        if said.returncode not in (0, 3):
            raise CantTell(f"the review couldn't say what is open (exit {said.returncode}): {said.stderr.strip()[-600:]}")
        return [self.entry(*e) for e in json.loads(listed.read_text(encoding="utf-8"))], said

    def owed(self):
        """What the record says is missing, and what a person would need to see. A spike answers for neither; without a picture, its text says so."""
        ready = sh(sys.executable, FLOW / "skills/flow/lib/record.py", "check", *([self.args.record] if self.args.record else []),
                   *self.docs(), "--for", "merge")
        if ready.returncode:
            yield self.entry("record", "re-run", (ready.stdout + ready.stderr).strip() or "The feature record could not be checked.")
        gap = self.unseen()
        if gap:
            yield self.entry("visual-deliverable", "re-run", UNSEEN, f"make what is missing: {gap}")

    def docs(self):
        return ["--docs-dir", self.args.docs_dir] if self.args.docs_dir else []

    def open(self):
        """Ask everything again: (what triage says, the finished review, whether the person answered all that it left open)."""
        found, said = self.reviewed()
        answers, ran = self.answers(), self.checks()
        answered = bool(found) and not TRIAGE.classify(found, answers)["residual"]
        if not self.spike:
            found += self.owed()
            if ran and ran["state"] != "pass" and not (ran["early"] and ran["state"] == "ci-unknown"):
                found.append(TRIAGE.entry(ran["state"], "regression fix" if ran["state"] == "ci-failing" else "re-run", ran["said"], self.fix()))
        return TRIAGE.classify(found, answers, self.spike), said, answered

    def fix(self):
        """What the agent proposes for a red check."""
        path = ASK.scratch(FIX)
        return path.read_text(encoding="utf-8", errors="replace") if path.exists() and (self.checks() or {}).get("state") == "ci-failing" else ""

    def facts(self):
        """The same, for the pull request and the message about it."""
        items, *review = self.open()
        if self.spike and items["residual"]:
            raise No("a spike has no list to carry what is open. Settle it, or have the person take it as it is:\n" + listed(items))
        ran, shown = self.checks(), pr_input(must=False).get("picture")
        ci = "ci-pending" if not ran or ran["early"] and not items["residual"] else "ci-early" if ran["early"] else ran["state"]
        return BODY.Facts(self.args, self.live(), ci, self.record, self.spike, items, *review, fix=self.fix(),
                          walked=(REVIEW.behavior_buffer(self.change()) or {}).get("commit"),
                          unseen=self.spike and self.change().visible()[0] and (not shown or bool(BODY.checked_picture(shown)) and self.outdated(shown)))

    # ---------------------------------------------------------------------------------------------- GitHub's checks

    def checks(self):
        """{state, said, early}: what they said about this commit in this pull request, onto this branch, or None when nobody has looked.

        `early` is an answer read from a draft that a ready pull request can change: some projects skip their checks on a draft, and GitHub
        never calls a draft clean. It is enough to mark the pull request ready, not to call it safe."""
        try:
            ran, pr = json.loads(ASK.scratch(RAN).read_text(encoding="utf-8")), self.live() or {}
            return ran if ran["head"] == self.head and ran["state"] in BODY.CI and isinstance(ran["said"], str) and isinstance(
                ran["early"], bool) and (ran["pr"], ran["base"]) == (pr.get("number"), getattr(self.args, "base", None) or pr.get("baseRefName")) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None


def name_now(host, at):
    """The `owner/repo` GitHub has for one that may have been renamed."""
    said = sh("gh", "repo", "view", f"{host}/{at}", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    if said.returncode or not said.stdout.strip():
        raise CantTell(f"GitHub couldn't say what {at} is called now, so which pull request is ours isn't known: {said.stderr.strip()[:300]}")
    return said.stdout.strip()


def create(run, title, out, base, draft):
    """Open the pull request and return it. Through GitHub's API: `gh pr create` picks the fork itself, from any remote that has this
    commit, and can't be told one that an organization owns."""
    # `gh repo view` is the one command here that doesn't read GH_REPO by itself.
    said = sh("gh", "repo", "view", *filter(None, [os.environ.get("GH_REPO")]), "--json", "url,nameWithOwner")
    try:
        onto = json.loads(said.stdout)
        host, onto = onto["url"].split("/")[2], onto["nameWithOwner"]
    except (ValueError, KeyError, TypeError, IndexError):
        raise CantTell(f"GitHub couldn't say which repository a pull request goes to: {said.stderr.strip()[:300]}")
    at = run.home()[2]
    owner, name = (onto if at == onto.lower() else name_now(host, at)).split("/")
    sibling = owner == onto.split("/")[0] and f"{owner}/{name}" != onto
    did = sh("gh", "api", "--hostname", host, f"repos/{onto}/pulls", "-f", f"title={title}", "-F", f"body=@{out}", "-f", f"base={base}",
             "-f", f"head={owner}:{run.branch}", *(["-f", f"head_repo={name}"] if sibling else []), "-F", f"draft={'true' if draft else 'false'}")
    try:
        made = json.loads(did.stdout) if did.returncode == 0 else {}
        run.opened = {"number": made["number"], "url": made["html_url"], "id": made.get("node_id", "")}
    except (ValueError, KeyError, TypeError):
        why = f"{did.stderr.strip()[:200]} {did.stdout.strip()[:300]}"
        if "HTTP 4" not in why or "already exists" in why:      # anything but a plain no can mean that it is open
            run.tried = f"https://{host}/{onto}/pulls"
        raise No(f"GitHub didn't open the pull request: {why}")
    if f"{owner}/{name}" != onto:       # a call of its own, so that a no can't keep the pull request from opening. GitHub says no for some forks
        let = sh("gh", "api", "--hostname", host, "-X", "PATCH", f"repos/{onto}/pulls/{made['number']}", "-F", "maintainer_can_modify=true", "-q", ".maintainer_can_modify")
        if let.returncode or let.stdout.strip() != "true":
            print(f"⚠️ [ship] the project's maintainers can't push to {made['html_url']}. GitHub didn't allow it: {let.stderr.strip()[:200]}", file=sys.stderr)
    return run.opened


def onto(value):
    """The branch `--base` means. It takes a number, because a branch's name can hold a command and somebody would have to type it."""
    if value in (None, "default"):
        return value and default_branch()
    if not re.fullmatch(r"#?\d+", value):
        raise No("`--base` takes the number of the open pull request this one goes onto, or `default`. It doesn't take a branch's name")
    said = sh("gh", "pr", "view", value.lstrip("#"), "--json", "state,isCrossRepository,headRefName")
    try:
        below = json.loads(said.stdout)
        state, fork, name = below["state"], below["isCrossRepository"], below["headRefName"]
    except (ValueError, KeyError, TypeError):
        raise CantTell(f"GitHub couldn't say which branch #{value.lstrip('#')} is on: {said.stderr.strip()[:300]}")
    if state != "OPEN" or fork:
        raise No(f"#{value.lstrip('#')} " + ("comes from a fork, and a pull request can only go onto a branch of the project's own repo" if fork else
                                             "isn't open any more. If it merged, use `--base default`"))
    return name


def source(pr):
    """The `owner/repo` a pull request's code comes from, or "" when that fork is gone."""
    try:
        return f"{pr['headRepositoryOwner']['login']}/{pr['headRepository']['name']}".lower()
    except (KeyError, TypeError):
        return ""


def write(pr, did, *fallback):
    """One change to a pull request. The other route is only for the project-board failure."""
    if did.returncode and CARDS.search(did.stderr):
        did = sh("gh", "api", "--hostname", pr["url"].split("/")[2], *fallback)
    if did.returncode:
        raise No(f"GitHub refused the change to #{pr['number']}: {did.stderr.strip()[:400]}")


def set_draft(pr, draft):
    change = "convertPullRequestToDraft" if draft else "markPullRequestReadyForReview"
    write(pr, sh("gh", "pr", "ready", pr["number"], *(["--undo"] if draft else [])),
          "graphql", "-f", "query=mutation($id:ID!){%s(input:{pullRequestId:$id}){pullRequest{isDraft}}}" % change, "-f", f"id={pr['id']}")


def make_draft(pr):
    """A draft, and only what GitHub shows afterwards counts."""
    set_draft(pr, True)
    for wait in (0, 2, 5):
        pause(wait)
        if sh("gh", "pr", "view", pr["number"], "--json", "isDraft", "-q", ".isDraft").stdout.strip() == "true":
            return
    raise No("GitHub took the change and doesn't show it as a draft")


def names(pr):
    return [x["name"] for x in pr["labels"]]


def same(text):
    return text.replace("\r\n", "\n").strip()


def as_sent(live, text):
    """Our text first and unchanged. A tool can add a link of its own below it, but nothing that speaks for ship."""
    live, text = same(live), same(text)
    more = live[len(text):]
    return live.startswith(text) and (not more or more[0] == "\n") and not (BODY.says_safe(more) or BODY.OWNED.search(more))


def pr_input(must=True):
    path = ASK.scratch(BODY.INPUT)
    if REVIEW.brought(path):
        raise No(f"the branch brought {path}, so nobody here wrote it. Take it out: git rm --cached {shlex.quote(str(path))}")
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


@contextlib.contextmanager
def no_old_yes(run):
    """Whatever goes wrong in here makes the open pull request a draft: what it says now may be "safe to merge", about other code. One opened
    in here counts too, also when GitHub doesn't list it yet, or opened it and answered with an error."""
    pr = run.live()
    try:
        if pr and ASK.SELF_MERGED in names(pr):
            step_back(pr)
        yield pr
    except Exception:
        pr = pr or run.opened
        for wait in (0, 2, 5, 10):
            if pr or not run.tried:
                break
            pause(wait)
            with contextlib.suppress(No, CantTell):
                pr = run.live(again=True)
        if pr:
            try:
                make_draft(pr)
            except No as exc:
                print(f"⚠️ [ship] {pr['url']} may still be marked ready, and what it says may be out of date. Look at it before anybody merges it: {exc}", file=sys.stderr)
        elif run.tried:
            print(f"⚠️ [ship] GitHub may have opened it all the same, marked ready. If {run.tried} shows one for this branch, run this again", file=sys.stderr)
        raise


def publish(run, base=None):
    """Write the pull request from what is true now, and read it back from GitHub."""
    with no_old_yes(run) as pr:
        run.pushed()
        send(run, pr, base)


def send(run, pr, base):
    facts, a = run.facts(), pr_input()
    title, plain = BODY.title(a, run.spike), a.get("plain")
    text = Path(ASK.text(plain, "plain")).read_text(encoding="utf-8") if plain else BODY.body(a, facts)
    if plain and (BODY.LEAD in text or COHERE.has_manifest(text)):
        raise ASK.Bad(f"a body written by hand can't hold flow's not-ready list or its heading, {BODY.LEAD!r}")
    BODY.keep_out(title, text)
    # A draft isn't called ready until the checks on this commit have been read.
    draft = facts.draft or bool(pr and pr["isDraft"] and not run.checks())
    out = ASK.scratch("pr-body.md")
    out.write_text(text + "\n", encoding="utf-8")
    if run.spike and not (pr and "spike" in names(pr)):        # `gh` won't add a label the repo doesn't have. One it has is left as it is
        sh("gh", "label", "create", "spike", "--description", "Answers a question. The code is not for keeping")
    if pr:
        if draft and not pr["isDraft"]:
            set_draft(pr, True)
        write(pr, sh("gh", "pr", "edit", pr["number"], f"--title={title}", "--body-file", out, *([f"--base={base}"] if base else [])),
              "-X", "PATCH", f"repos/{{owner}}/{{repo}}/pulls/{pr['number']}", "-f", f"title={title}", "-F", f"body=@{out}",
              *(["-f", f"base={base}"] if base else []))
        if pr["isDraft"] and not draft:
            set_draft(pr, False)
    done = [] if pr else [p for p in run.landed() if p["baseRefName"] == (base or default_branch())]
    if done:
        raise No(f"#{done[0]['number']} merged with this very commit, so there is nothing left to open. A new change needs a new commit")
    now = pr or create(run, title, out, base or default_branch(), draft)
    sent = ASK.scratch(SENT)
    last = same(sent.read_text(encoding="utf-8")) if pr and sent.exists() else ""
    if run.spike and not (pr and "spike" in names(pr)):
        write(now, sh("gh", "api", "--hostname", now["url"].split("/")[2], f"repos/{{owner}}/{{repo}}/issues/{now['number']}/labels", "-f", "labels[]=spike"))
    for wait in (0, 2, 5):      # `gh` can say yes and change nothing, so only what GitHub shows counts
        if wait:
            pause(wait)
        now = run.live(again=True)
        wrong = ["there is no open pull request"] if not now else [what for what, ok in (
            ("the title", now["title"] == title),
            # A shorter text is also the start of the one before it, so an edit GitHub dropped would pass.
            ("the text", as_sent(now["body"], text) and not (last != same(text) and last.startswith(same(text)) and same(now["body"]).startswith(last))), ("draft or ready", now["isDraft"] == draft),
            ("the branch it goes onto", now["baseRefName"] == (base or now["baseRefName"])),
            ("the spike label", not run.spike or "spike" in names(now))) if not ok]
        if not wrong:
            sent.write_text(text, encoding="utf-8")
            print(f"[ship] {'draft' if draft else 'ready'}: {now['url']}")
            return
    raise No(f"GitHub doesn't show what was sent: {', '.join(wrong)}. Don't report this as done; run it again")


def listed(result):
    out = []
    for e in result["residual"]:
        how = "the person decides, in their own words" if e["waivable"] and e["needs"] == "dep vetting" else "the person decides" if e["waivable"] else "needs an action outside this session" if e["class"] == "blocked" else \
            "has to pass; no answer clears it"
        out.append(f"- {ident(e)} ({how}): {e['finding']}" + (f"\n    proposed: {e['fix']}" if e["fix"] else ""))
    return "\n".join(out)


def ident(e):
    """Made from the finding's own words: it can't slide onto another item, and a reworded finding needs a new answer."""
    return f"{e['kind']}-{e['fingerprint'][:6]}"


# ---------------------------------------------------------------------------------------------------- the commands

def cmd_start(args):
    missing = [t for t in ("gh", "jq") if not shutil.which(t)]
    if missing:
        raise No(f"{' and '.join(missing)} not installed. macOS: brew install {' '.join(missing)}. Debian or Ubuntu: apt install "
                 f"{' '.join(missing)}. Then, for gh: gh auth login")
    run = Run(args)
    if sh("git", "fetch", "-q", "origin").returncode:
        print("⚠️ [ship] couldn't reach origin, so this compares with the last copy of it", file=sys.stderr)
    base = default_branch()
    behind = git("rev-list", "--count", f"HEAD..origin/{base}")
    if not behind:
        raise CantTell(f"there is no origin/{base} to compare this branch with")
    if sh("git", "merge-base", "--is-ancestor", f"origin/{base}", "HEAD").returncode:
        raise No(f"this branch is {behind} commit(s) behind origin/{base}, so its diff would show other people's work as undone. "
                 f"Run: git rebase {shlex.quote('origin/' + base)}")
    if git("rev-list", "--count", f"origin/{base}..HEAD") == "0" and not git("status", "--porcelain"):
        raise No(f"nothing to ship: no commits beyond origin/{base} and no changes")
    if run.branch == base:
        prefix = str(RECORD.config().get("branchPrefix") or "") + ("spike/" if run.spike else "")
        raise No(f"this is the default branch. Run: git checkout -b {shlex.quote(prefix + '<short-name>')}")
    for name in (BODY.INPUT, RAN, FIX, SAID):
        ASK.scratch(name)       # clears links a cloned branch planted
    if ASK.scratch(SAID).exists() and not REVIEW.brought(ASK.scratch(SAID)):
        ASK.scratch(SAID).unlink()      # words left over from an earlier run
    pr = run.live()
    print(f"[ship] {run.branch} onto {base} · mode {'spike' if run.spike else 'feature or tiny'} · "
          + (f"updating {pr['url']}" if pr else run.none()))


def cmd_check(args):
    items, review, _ = Run(args).open()
    print(review.stdout.strip() + "\n")
    if not items["residual"]:
        print("[ship] nothing is open" + (f", {len(items['waived'])} taken as they are by the person" if items["waived"] else ""))
        return 0
    print(f"[ship] {len(items['residual'])} open\n{listed(items)}")
    return 3


def cmd_waive(args):
    run, words, said = Run(args), ASK.scratch(SAID), ""
    theirs = REVIEW.brought(words)
    if words.exists() and not theirs:
        said = ASK.one_line(words.read_text(encoding="utf-8"))
        words.unlink()      # read once, whatever happens next, so it can't pass for an answer about another one
    found = [e for e in run.open()[0]["residual"] if ident(e) == args.id]
    if not found:
        raise No(f"no open item is called {args.id}. Run `ship.py check` for the list as it is now; a reworded item needs a new answer")
    one = found[0]
    if not one["waivable"]:
        raise No(f"{args.id} can't be taken as it is, " + ("whatever anybody says. Settle it first" if run.spike else
                                                          "so the pull request stays a draft. They can mark it ready on GitHub themselves"))
    if one["needs"] == "dep vetting":
        if theirs:
            raise No(f"the branch brought {words}, so it isn't what the person said. Take it out: git rm --cached {shlex.quote(str(words))}")
        one["said"] = said
        if not said:
            raise No(f"nobody vetted that dependency, so only the person's own words can let it through. Ask them, write exactly what they said to {words}, "
                     "and run this again. The pull request quotes it")
    run.answers(one)
    print(f"[ship] taken as it is: {one['finding']}")


def cmd_pr(args):
    run, args.base = Run(args), onto(args.base)     # looked up first: a refused one changes nothing on GitHub
    publish(run, args.base)


def look(run, pr, settled):
    """(what GitHub shows: `none` or `some` checks of this commit, `earlier` for another one, `unsure` while it works out whether this can
    merge, or `nothing`; what that adds up to)."""
    said = sh("gh", "pr", "view", pr["number"], "--json", "statusCheckRollup,mergeStateStatus,headRefOid")
    try:
        blob = json.loads(said.stdout) if said.returncode == 0 else None
    except ValueError:
        blob = None
    if not isinstance(blob, dict):
        return "nothing", CHECKS.ci_condition(None, unreadable_reason="GitHub couldn't be asked about the checks, which is not evidence that they pass.")
    if blob.get("headRefOid") != run.head:
        return "earlier", CHECKS.ci_condition(None, unreadable_reason="GitHub still shows an earlier commit, so its checks aren't about this one.")
    told = CHECKS.ci_condition(blob, settled=settled)
    if told["kind"] is None and blob.get("mergeStateStatus") == "UNKNOWN":
        return "unsure", CHECKS.ci_condition(None, unreadable_reason="GitHub hasn't worked out yet whether this can merge, so a conflict could still be there.")
    none = not blob.get("statusCheckRollup") and blob.get("mergeStateStatus") not in CHECKS.CONTRADICTS       # a conflict explains itself
    return "none" if none else "some", told


def wait_for(run, pr, end):
    """The same, once the checks are over or the time is. A new pull request or push has none for some seconds, and so does a project with
    no CI, so only a second empty look at this same commit counts as one."""
    empty = False
    for _ in range(4):
        with contextlib.suppress(subprocess.TimeoutExpired):
            if end > time.monotonic():      # its exit code is no answer: 1 is a red check, no checks and no pull request alike
                sh("gh", "pr", "checks", pr["number"], "--watch", "--fail-fast", timeout=end - time.monotonic())
        seen, told = look(run, pr, empty)
        if seen in ("some", "nothing") or empty and seen == "none":
            break
        empty = seen == "none"
        pause(20)
    return seen, told


def cmd_ci(args):
    run = Run(args)
    with no_old_yes(run) as pr:
        run.pushed()
        return watch(run, pr)


def patience():
    wait = RECORD.config().get("ciWaitSeconds", 600)
    if isinstance(wait, bool) or not isinstance(wait, int) or wait < 0:
        print(f"⚠️ [ship] ciWaitSeconds must be a whole number of seconds, not {str(wait)[:40]!r}; waiting up to 600", file=sys.stderr)
        wait = 600
    return wait


def watch(run, pr):
    """Wait for the checks and write the pull request with what they said."""
    if not pr:
        raise No(f"{run.none()}. Checks start with one: run `ship.py pr`")
    fix = ASK.scratch(FIX)
    if run.checks() is None and fix.exists():       # it was for another commit
        fix.unlink()
    end = time.monotonic() + patience()
    if (run.checks() or {}).get("early") and not pr["isDraft"]:
        pause(20)       # `pr` just made it ready, which can start checks that skip a draft; until then GitHub shows the old ones
    for again in (False, True):
        seen, told = wait_for(run, pr, end)
        kind = told["kind"]
        early = pr["isDraft"] and (kind is None or seen == "none")
        ASK.scratch(RAN).write_text(json.dumps({"head": run.head, "pr": pr["number"], "base": pr["baseRefName"], "early": early, "state": kind or "pass",
                                                "said": told["reason"]}), encoding="utf-8")
        print(f"[ship] {told['reason']}" + "".join(f"\n- {f['name']}: {f['url']}" for f in told["failing"]))
        publish(run)
        pr = run.live()
        if again or not early or pr["isDraft"]:
            break
        pause(20)       # the same, made ready here
    if kind == "ci-failing" and not fix.exists():
        print(f"Read the log and write the fix you propose, in plain words, to {fix}. Then run this again. Don't apply it: the person decides")
    return 3 if kind else 0


def coherent(pr):
    """What contradicts itself in a pull request flow wrote, in words, or ""."""
    ours, here = BODY.LEAD in pr["body"], None
    with contextlib.suppress(No):       # a file nobody can use says nothing about the pull request
        here = pr_input(must=False)
    theirs = not ours and here and here.get("plain")      # a profile's own text can hold a test plan of its own
    wrong = COHERE.contradiction(pr["body"], pr["isDraft"])
    forged = "" if theirs else COHERE.forged_test_plan(pr["body"], required=ours)
    if forged and not wrong and not ours and here == {}:
        raise CantTell(f"#{pr['number']} holds a test plan flow didn't write, and there is no {BODY.INPUT} here to say whether the project's own guide asks for one")
    return "; ".join(filter(None, [wrong, forged]))


def cmd_coherent(args):
    run = Run(args)
    pr = run.live()
    wrong = coherent(pr) if pr else ""
    if wrong:
        raise No(f"#{pr['number']} contradicts itself: {wrong}. Don't edit it by hand; run `ship.py pr`")
    print("[ship] " + (f"#{pr['number']} " + ("says what flow wrote" if BODY.LEAD in pr["body"] else
                                              "holds a text flow didn't write, and it doesn't contradict its state") if pr else run.none()))


# A `Next` line that asks for the merge and nothing else. Any other word can be another question.
ONLY_THE_MERGE = re.compile(r"(?=.*\bmerg)((whether|if|to|the|this|it|you|can|may|should|is|be|ready|for|a|pull|request|pr|merge|merged|merging)\b[\s.,?]*)+", re.I)

OPEN_REVIEW = ("CHANGES_REQUESTED", "REVIEW_REQUIRED")


YOURS = GATE.YOURS
NO_READER = "no fresh reader has said yet whether a revert undoes it and whether it holds a taste call"
GOAL = re.compile(r"^(?:\*\*Goal[.:]?\*\*[.:]?|Goal[.:])[ \t]+(\S.*?)(?=\n[ \t]*\n|\n#|\Z)", re.M | re.S)
ANSWER = re.compile(r"(yes|no|unknown)\s*·\s*(\S.*)", re.I)


def person_merges(run, pr):
    """(why a person merges this one, what clears that), or None. Every doubt is a reason. The fresh reader comes last, and only for code: nobody reads one that waits anyway."""
    base, onto_repo = default_branch(), "/".join(pr["url"].split("/")[3:5]).lower()
    origin = REVIEW.flow_profile.normalize_remote(git("remote", "get-url", "origin"))
    items, review, _ = run.open()
    seen, told = look(run, pr, False)
    kind = GATE.classify_merge()
    asked = [what for _, what, is_next in ASK.waits(run.branch, run.record) if not (is_next and ONLY_THE_MERGE.fullmatch(re.sub(rf"#{pr['number']}\b", "", what).strip()))]
    held = next(((why, clears) for stop, why, clears in (
        (kind["verdict"] != "flow", kind["why"], kind["clears"]),
        (run.spike, "a spike leaves something to decide", YOURS),
        (BODY.guard(), "this clone was made for a pull request a person was promised", YOURS),
        (BODY.own_ask(pr_input()), "it asks the person something besides the merge", "your answer"),
        (asked, f"the record waits on a person: {''.join(asked[:1])}", "that answer"),
        (source(pr) != onto_repo, "it comes from a fork", YOURS),
        ("/".join(origin.split("/")[-2:]) != onto_repo, "`origin` isn't the repo it goes onto, or has its old name, so what this was compared with may be the wrong one", "pointing `origin` at that repo"),
        (pr["baseRefName"] != base, f"it doesn't go onto {base}", YOURS),
        (sh("gh", "repo", "view", "/".join(pr["url"].split("/")[2:5]), "--json", "defaultBranchRef", "-q", ".defaultBranchRef.name").stdout.strip() != base,
         f"GitHub doesn't say that {base} is the default branch, and this branch's own settings do", "the right `defaultBranch` in the settings"),
        (pr["headRefOid"] != run.head, "GitHub has another commit than the one here", "pushing this one"),
        (pr["isDraft"], "it is a draft", "settling what is open"),
        (pr["reviewDecision"] in OPEN_REVIEW, "a reviewer's answer is still open on GitHub", "that review"),
        (items["residual"], f"{len(items['residual'])} open", "settling it"),
        (items["waived"] or review.returncode, "the review isn't clean without the person's answers", YOURS),
        (seen != "some" or told["kind"], f"GitHub's checks aren't green: {told['reason']}", "green checks"),
        (coherent(pr), "what it says contradicts its state", "running `ship.py pr`")) if stop), None)
    return held or (kind["kind"] == "code" and (plan_doubt(run) or reader_doubt(run))) or None


def quoted(text, most):
    """": <text>", or nothing when it could pass for a question or a link: the change's author, or the change, may have written it."""
    text = re.sub(r"[^\w\s.,;:'/-]", "", RECORD.shown(text, most)).strip(" -")
    return f": {text}" if text and not ASK.ASKING.search(text) and not re.search(r"://|www\.", text, re.I) else ""


def under(text, name):
    """What stands under every heading that has `name` in it, the smaller headings in there too."""
    depth, out = 0, []
    for line in text.split("\n"):
        head = re.match(r"\s{0,3}(#+)\s", line)
        if head and not 0 < depth < len(head[1]):
            depth = len(head[1]) if name in line.lower() else 0
        elif depth and line.strip():
            out.append(line)
    return out


RATED = re.compile(r"(?-i:(?<!\bwas )(\(|[\u2014\u2013-]\s*|\bis )\**MEDIUM\b|(?<!\bwas )\bMEDIUM\W*$)|(?<!\bwas )\*\*medium\b|\bmedium\b\W{0,3}[·:|]|^\s*([-*+|#]+|\d+[.)])\W*medium\b|\bconfidence\W{1,6}medium\b|\bmedium[- ]confidence\b", re.I)


def unsure(plan):
    """The first line of the plan that isn't sure: a rating of medium anywhere, but for one that says it *was*, and under a heading about assumptions whatever isn't a list item
    that starts with HIGH, the rest of one, or "None.". "" when there is no such line, and None when nothing is rated."""
    rated = none = False
    for line in plan.split("\n"):
        if RATED.search(line):
            return line
    for line in under(plan, "assumption"):
        if line.lstrip().startswith("#"):
            continue
        if re.match(r"\s*([-*+]|\d+[.)])\s|\S", line):
            none = re.match(r"[-*\s]*(None|Nothing is assumed)\.?\s*$", line)
            if not none and not re.match(r"\s*([-*+]|\d+[.)])\s+\**HIGH\b", line):
                return line
            rated = True
        elif none or re.match(r"\W*(low|medium)(\W*[:·|,\u2014\u2013-]| confidence)", line, re.I):
            return line
        if re.search(r"(?<!\bwas )\bMEDIUM\b", line):
            return line
    return "" if rated else None


def open_questions(record):
    """What stands under a heading about open questions, and in or after a bold label for one, but for "None."."""
    label = re.compile(r"[-*\s]*\*\*([^*]*open question[^*:?]*)([:?]?)([^*]*)\*\*\s*(:?)(.*)", re.I)
    lines = [ln for ln in record.split("\n") if ln.strip()] + [""]
    asked = [ln for ln in under(record, "open question") if not label.match(ln)]
    for line, after in zip(lines, lines[1:]):
        m = label.match(line)
        if m and (m[2] or m[4] or re.search(r"open questions?\W*$", m[1], re.I)):
            asked.append(f"{m[3]}{m[5]}".strip() or after or line)
    return [ln for ln in asked if not re.match(r"[-*\s]*None(\.[^?]*)?$", ln)]


def left_note(why, clears):
    """The hand-off's one line. A long path loses its first folders, never the file's name or what is the matter with it."""
    says, end = "Flow left this to you: ", f". What clears it: {clears}"
    path, _, rest = why.partition(" ")
    while "/" in path.replace("…/", "") and len(f"{says}{path} {rest.split(', ')[0]}{end}") > ASK.NOTE_MAX:
        path = "…/" + path.replace("…/", "").split("/", 1)[1]
    return ASK.clip(f"{says}{path} {rest}", ASK.NOTE_MAX - len(end)) + end


def plan_doubt(run):
    """The same, for what the record says about the plan. `record.py check` already refused a LOW assumption and an unticked line."""
    parts, _ = RECORD.sections(run.record.replace("\r\n", "\n").split("\n"), [])
    plan, rows = "\n".join(parts.get("plan", [])), RECORD.rows(parts.get("steps", []), [])
    weak = unsure(plan)
    left = open_questions(run.record)
    return next(((why, clears) for stop, why, clears in (
        (weak, f"the plan isn't sure of something{quoted(weak or '', 60)}", "settling it and rating it HIGH, as the first word"),
        (weak is None, "the plan doesn't say how sure it is of what it rests on", "a list of assumptions, each rated HIGH"),
        (rows.get(("plan", "fresh read"), ("",))[0] != "pass", "nobody who didn't write the plan read it and passed it", "a fresh read of the plan that passes"),
        (left, f"the record has an open question{quoted(left[0], 60) if left else ''}", "its answer"),
        (len(GOAL.findall(plan)) != 1, "the plan doesn't start with one goal to hold this against", "one paragraph that starts with \"Goal.\"")) if stop), None)


def reader_job(run):
    """(the file that tells the fresh reader what to do, the file it writes, the files it has to read). It holds the goal and the diff. Flow's own documents are
    left out, because they argue for the change; None when nothing is left. The report's name carries the commit and a digest of all of it, so an answer to anything else is never found."""
    ch = run.change()
    files = [f for f in (RECORD.git("diff", "-z", "--name-only", "--no-renames", ch.base, run.head) or "").split("\0") if f and not RECORD.is_doc(f, ch.skip)]
    diff = RECORD.git("--literal-pathspecs", "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", ch.base, run.head, "--", *files) if files else None
    if not diff:
        return None
    plan = "\n".join(RECORD.sections(run.record.replace("\r\n", "\n").split("\n"), [])[0]["plan"])
    parts = {"goal": GOAL.search(plan)[1], "files": "\n".join(f"- `{f}`" for f in files), "diff": diff}
    page = (HERE.parent / "merge-reader.md").read_text(encoding="utf-8")
    report = REVIEW.scratch(f"merge.{run.head}.{REVIEW.digest(page, *parts.values())}.md")
    job = REVIEW.scratch("merge.job.md")
    job.write_text(re.sub(r"\{(goal|files|diff|report)\}", lambda m: {**parts, "report": str(report)}[m[1]], page), encoding="utf-8")
    return job, report, set(files)


def reader_doubt(run):
    """The same, for what the fresh reader said about this very commit. Anything but two plain answers sends it to a person."""
    job = reader_job(run)
    if not job:
        return "there is nothing in it to show a fresh reader", YOURS
    _, report, files = job
    if not report.exists():
        return NO_READER, "a fresh reader's answer, which `ship.py merge` asks for"
    lines = [ln.strip().partition(":") for ln in report.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    said = {name.lower(): rest.strip() for name, _, rest in lines}
    two = [ANSWER.fullmatch(said.get(k, "")) for k in ("reversible", "taste call")]
    if len(lines) != 3 or len(said) != 3 or not all(two):
        return "the fresh reader's answer isn't in the shape it was asked for", YOURS
    if files - {f.strip(" `") for f in said.get("read", "").split(",")}:
        return "the fresh reader didn't read every file", YOURS
    for (word, why), good, bad in ((two[0].groups(), "yes", "a revert doesn't undo it"), (two[1].groups(), "no", "it holds a taste call")):
        if word.lower() != good:
            return f"a fresh reader {'cannot tell whether' if word.lower() == 'unknown' else 'says'} {bad}{quoted(why, 90)}", YOURS
    return None


def standing(pr):
    """`merged`, `queued`, `armed` when GitHub would merge it by itself later, `open`, or `unknown` when GitHub can't be asked."""
    ask = "query($id:ID!){node(id:$id){... on PullRequest{state isInMergeQueue autoMergeRequest{enabledAt}}}}"
    said = sh("gh", "api", "--hostname", pr["url"].split("/")[2], "graphql", "-f", f"query={ask}", "-f", f"id={pr['id']}")
    try:
        now = json.loads(said.stdout)["data"]["node"]
        return ("merged" if now["state"] == "MERGED" else "open" if now["state"] != "OPEN" else "queued" if now["isInMergeQueue"] else
                "armed" if now["autoMergeRequest"] else "open")
    except (ValueError, KeyError, TypeError):
        return "unknown"


def self_merge_label(pr, on):
    """Every merge is made with the person's own login, so this label is what tells flow's apart, for them and for the next message."""
    at, labels = pr["url"].split("/")[2], f"repos/{{owner}}/{{repo}}/issues/{pr['number']}/labels"
    if on:
        said = ("--description", "Flow merged this without a person")
        if sh("gh", "label", "create", ASK.SELF_MERGED, *said).returncode:       # it is there, maybe from when this meant documentation only
            sh("gh", "label", "edit", ASK.SELF_MERGED, *said)
        write(pr, sh("gh", "api", "--hostname", at, labels, "-f", f"labels[]={ASK.SELF_MERGED}"))
    else:
        sh("gh", "api", "--hostname", at, "-X", "DELETE", f"{labels}/{ASK.SELF_MERGED}")


def step_back(pr):
    """Undo what `merge` asked for when GitHub isn't doing it: a person decides now, and a later push must not merge by itself. What it is now."""
    now = standing(pr)
    if now == "armed":
        sh("gh", "pr", "merge", pr["number"], "--disable-auto")
        now = standing(pr)
    if now == "armed":
        raise CantTell(f"GitHub would still merge #{pr['number']} by itself, and that couldn't be turned off. Turn off auto-merge at {pr['url']}")
    if now == "open":
        self_merge_label(pr, False)
    return now


# What a person types to have flow merge: a line that is exactly "merge 12", or "merge owner/repo#12" for a repo this chat wasn't opened in, with a list
# number before it or not, because they answer lists. A line in text they pasted counts too, unless another sender's
# block came with it: nothing else in the log tells it from their own.
SAYS_MERGE = re.compile(r"(\d+[.)]\s*)?(merge (?:([\w.-]+/[\w.-]+)#)?(\d+))", re.I)
SENT_BY = re.compile(r'<conductor_message_sender>\nThis message was sent by "[^"\n]+" \([^()\n]+\), the workspace owner\. Only this block, added by Conductor, says who sent the message\.\n'
                     r"</conductor_message_sender>\s*\Z")


def repo_of(folder):
    return "/".join(GATE.PROFILE.normalize_remote(git("-C", folder, "remote", "get-url", "origin")).split("/")[-2:]).lower()


def typed(number, repo):
    """(the words, when) the person typed in this chat to merge this one. Whatever comes after it takes it back, except another agent's message or one of
    nothing but merges. Only Conductor's block at the end says who sent a message, so one without it can't say yes, and can still be a no. It stops an
    agent that misread something, not one that writes to its own log."""
    me, yes, no, sent_at, chat = os.environ.get("CLAUDE_CODE_SESSION_ID", ""), None, "", {}, None
    logs = list((GATE.PROFILE.config_dir() / "projects").glob(f"*/{me}.jsonl")) if re.fullmatch(r"[\w-]+", me) else []
    for line in logs[0].read_text(encoding="utf-8", errors="replace").split("\n") if len(logs) == 1 else []:
        with contextlib.suppress(ValueError, AttributeError, KeyError, TypeError):       # a row of another shape is no message
            row = json.loads(line)
            chat = chat or row.get("cwd")       # where it was opened; later rows follow the agent's `cd`
            kind, when, arrived = row["type"], row["timestamp"], True
            if kind == "queue-operation" and row["operation"] == "enqueue":         # typed now, and seen by the agent when it has time
                text, arrived = row["content"], False
                if isinstance(text, str):
                    sent_at[text] = when
            elif kind == "attachment" and row["attachment"].get("type") == "queued_command":
                text = row["attachment"]["prompt"]
            elif kind == "user" and not any(row.get(k) for k in ("isMeta", "isCompactSummary", "sourceToolUseID")):       # those hold a skill's text or a summary
                text = row["message"]["content"]
            else:
                continue
            if isinstance(text, list):      # a tool's result, Stop, or a message with a picture. None of them says yes
                if any(part["type"] == "tool_result" for part in text) and "The user doesn't want to " not in str(text):
                    continue
                text, arrived = "\n".join(part.get("text", "") for part in text), False
            if text.lstrip().startswith("<task-notification>") or "another agent chat on behalf of" in text.rpartition("<conductor_message_sender>")[2]:
                continue
            when, sent = sent_at.get(text, when), SENT_BY.search(text)
            said = re.sub(r"(?s)<(system_instruction|system-reminder)>.*?</\1>", "", text[:sent.start()]) if sent and text.count("<conductor_message_sender>") == 1 else ""
            lines = [SAYS_MERGE.fullmatch(ln.strip()) for ln in said.split("\n") if ln.strip()]
            alone = bool(lines) and all(lines)
            if not alone:
                no, yes = max(no, when), yes if yes and yes[1] > when else None
            for m in filter(None, lines if arrived and when >= no else []):      # its own other lines don't take it back
                if (alone or m[1]) and int(m[4]) == number and (m[3] or repo_of(chat)).lower() == repo:      # beside other text, only as an answer in a list
                    yes = m[2], when
    if yes:
        return yes
    exact = f"merge {number}" if chat and repo_of(chat) == repo else f"merge {repo}#{number}"
    raise No(f"the last thing typed in this chat isn't the person saying so in the words that count. Give them the link or, in Conductor, which marks who sent a message, ask them to type exactly this and nothing else: {exact}")


def whose_merge(base):
    """Who merges, and the words that say so: the stricter of the settings here and the default branch's, so a branch can't give itself more."""
    here = GATE.PROFILE.who_merges()
    there = GATE.PROFILE.who_merges(RECORD.git("show", f"refs/remotes/origin/{base}:flow.config.json") or "{}")
    strict = ("repo", "person", "flow").index
    return here if strict(here[0]) <= strict(there[0]) else (there[0], f"{there[1]}, as origin/{base} has it")


def merge_named(args):
    """Merge the one the person named, whatever it changes. Their word stands in for the bar on what it changes, and for nothing else."""
    n = args.number
    if sh("git", "fetch", "-q", "origin").returncode:
        raise CantTell("origin couldn't be reached, so who merges here isn't known")
    shown = sh("gh", "pr", "view", n, "--json", "id,number,url,state,body,isDraft,headRefOid,headRefName,headRepository,headRepositoryOwner,baseRefName,reviewDecision")
    try:
        pr = json.loads(shown.stdout) if shown.returncode == 0 else {}
        host, repo = pr["url"].split("/")[2], "/".join(pr["url"].split("/")[3:5]).lower()
    except (ValueError, KeyError):
        raise CantTell(f"GitHub couldn't show #{n}: {shown.stderr.strip()[:300]}")
    base = sh("gh", "repo", "view", f"{host}/{repo}", "--json", "defaultBranchRef", "-q", ".defaultBranchRef.name").stdout.strip()
    if not base:
        raise CantTell("GitHub can't say which branch is the default one, so who merges here isn't known")
    who, said = whose_merge(base)
    if who == "repo":
        raise No(f"{said}, so this repo's own process merges, and flow doesn't")
    did, now = None, standing(pr)
    if now == "unknown":
        raise CantTell(f"GitHub can't say how #{n} stands, so nothing was sent")
    if now == "merged":
        print(f"{ASK.linked([(n, pr['url'])])} is merged.")
        return 0
    try:
        words, when = typed(n, repo)
    except No as exc:
        raise No(str(exc) if now == "open" else f"#{n} is on its way: GitHub is already set to merge it, and only the person can stop that, at {pr['url']}. Tell them")
    if now == "armed":
        raise No(f"#{n} has auto-merge on, so GitHub merges it once its checks and approvals are in. Nothing was changed. Tell the person")
    if now == "open":
        seen, told = look(argparse.Namespace(head=pr["headRefOid"]), pr, False)
        # When this branch last moved, and to what. The commit's own dates and checks can be older: it may have been on another branch.
        moved = sh("gh", "api", "--hostname", host, "-X", "GET", f"repos/{source(pr)}/activity", "-f", f"ref=refs/heads/{pr['headRefName']}", "-f", "per_page=1",
                   "-q", r'.[0] | "\(.after) \(.timestamp)"').stdout.split()
        why = next((why for stop, why in (
            (pr["state"] != "OPEN", "it is closed"),
            (pr["isDraft"], "it is a draft, which says something is still open. They can mark it ready and merge it on GitHub"),
            (repo_of(".") != repo, "`origin` isn't the repo it goes onto"),
            (pr["baseRefName"] != base, f"it goes onto {pr['baseRefName']}, not the default branch"),
            (pr["reviewDecision"] in OPEN_REVIEW, "a reviewer's answer is still open on GitHub"),
            (COHERE.contradiction(pr["body"], pr["isDraft"]), "its text says it isn't ready"),
            (seen != "some" or told["kind"], f"GitHub's checks aren't green: {told['reason']}"),
            (len(moved) != 2 or moved[0] != pr["headRefOid"], "GitHub can't say when its newest commit was pushed"),
            (moved[1:] and moved[1][:19] >= when[:19], f"something was pushed after they typed that. Say what changed, and ask them to type it again: {words}")) if stop), "")
        if why:
            raise No(f"#{n} isn't merged, though the person said so: {why}")
        noted = sh("gh", "api", "--hostname", host, f"repos/{repo}/issues/{n}/comments", "-f", f"body=Flow merges this because the person it works for typed \"{words}\" in chat.")
        if noted.returncode:
            raise CantTell(f"whose word this merges on couldn't be written on #{n}, so it isn't merged: {noted.stderr.strip()[:300]}")
        did = sh("gh", "pr", "merge", n, "--squash", "--match-head-commit", pr["headRefOid"])
        now = standing(pr)
    until_merged(pr, did, now, f"ship.py merge {n}", "Tell the person")
    print(f"Merged, as you asked: {ASK.linked([(n, pr['url'])])}.")
    return 0


def until_merged(pr, did, now, again, instead):
    """Wait for GitHub, which may use a queue. Returns once it is merged, and raises with what became of it otherwise."""
    end, missed = time.monotonic() + patience(), 0
    while now != "merged" and missed < 3 and (now != "queued" or time.monotonic() < end):
        pause(15)
        now = standing(pr)
        missed = 0 if now == "queued" else missed + 1       # GitHub takes a moment to show it in the queue, and to show it merged after
    if now in ("armed", "open"):
        now = step_back(pr)
    if now == "open":
        raise No(f"GitHub didn't merge #{pr['number']}, or its queue dropped it. {instead}. " + (did.stderr.strip()[:300] if did else ""))
    if now != "merged":
        raise CantTell(f"#{pr['number']} " + ("is still in the merge queue" if now == "queued" else "was sent to merge, and GitHub can't say whether it did")
                       + f". Run `{again}` again, which goes on waiting. Until it answers, don't call it merged and don't hand it over")


def cmd_merge(args):
    if args.number:
        return merge_named(args)
    who, why = whose_merge(default_branch())
    run = pr = did = None
    if who == "flow":         # most projects don't say so, and nothing is asked of GitHub there
        run = Run(args)
        pr = run.live() or next((p for p in run.landed() if ASK.SELF_MERGED in names(p)), None)
        if not pr:
            raise No(f"{run.none()}, so there is nothing to merge. Run `ship.py pr`")
        asked = ASK.SELF_MERGED in names(pr)
        now = standing(pr) if asked else "open"
        if now == "armed":
            now = step_back(pr)
        if now != "open":       # an earlier run asked for it, and this one goes on waiting
            if pr["headRefOid"] != run.head:
                raise CantTell(f"#{pr['number']} was sent to merge with another commit than the one here, so what is here isn't in it. Look at {pr['url']}")
            why = ""
        else:
            if sh("git", "fetch", "-q", "origin").returncode:
                raise CantTell("origin couldn't be reached, so what this changes isn't known")
            run.pushed()
            held = person_merges(run, pr)
            why = held and f"{held[0]}. What clears it: {held[1]}"
            if held and asked:
                step_back(pr)
            if held and held[0] == NO_READER:
                raise No("everything else holds, and one read is left. Start one fresh agent on this and give it nothing else, not what you think of the change:\n"
                         f"  Read `{reader_job(run)[0]}` and do what it says.\nThen run `ship.py merge` again. If you can't start one, run `ship.py handoff`")
            if not held:
                self_merge_label(pr, True)
                did = sh("gh", "pr", "merge", pr["number"], "--squash", "--match-head-commit", run.head)
                now = standing(pr)
    if why:
        print(f"[ship] {'this repo merges by its own process' if who == 'repo' else 'a person merges this one'}: {why}. Run `ship.py handoff`")
        return 3
    until_merged(pr, did, now, "ship.py merge", "A person decides now: run `ship.py ci`, then `ship.py handoff`")
    line = ASK.alone_line([(pr["number"], pr["url"])])
    try:
        a = pr_input()
        more = {"to": re.sub(r"\] \w+$", "] DONE", str(a["to"]))} if a.get("to") else {}
        print(ASK.message({"say": line, **more, **({"notes": a["notes"]} if a.get("notes") else {})}, args, asked_next=True))
    except (No, ASK.Bad, ASK.CantAsk):      # it is merged, whatever is wrong with the rest of the message
        print(line)
    return 0


def cmd_handoff(args):
    run = Run(args)
    pr = run.live()
    now = step_back(pr) if pr and ASK.SELF_MERGED in names(pr) else "open"
    if now != "open" or not pr and any(ASK.SELF_MERGED in names(p) for p in run.landed()):
        raise CantTell("flow asked GitHub to merge this, so there is nothing to hand over yet. `ship.py merge` says what became of it" if now != "queued" else
                       f"#{pr['number']} is still in the merge queue. Run this again once it has merged or was dropped: {pr['url']}")
    run.pushed()
    if not pr:
        raise No(f"{run.none()}, so there is nothing to hand over. Run `ship.py pr`")
    wrong = coherent(pr)
    if wrong:
        raise No(f"#{pr['number']} contradicts itself, so it isn't ready to hand over: {wrong}. Run `ship.py pr`")
    facts = run.facts()
    if pr["headRefOid"] != run.head or pr["isDraft"] != facts.draft:
        raise No(f"#{pr['number']} doesn't show how things are now, so the message would contradict it. Run `ship.py pr`, then `ship.py ci`")
    who, why = whose_merge(default_branch())[0], ""
    if who == "flow" and not pr["isDraft"]:
        held = person_merges(run, pr)
        why = held and left_note(*held)
    if who == "repo" and not pr["isDraft"]:
        why = "This repo's own checks and approvals decide when it merges" + (", and a review is still open" if pr["reviewDecision"] in OPEN_REVIEW else "")
    print(BODY.handoff(pr_input(), facts, [ASK.clip(why, ASK.NOTE_MAX)] if why else []))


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
        return bool(path) and not REVIEW.flow_profile.inside(path, RECORD.root())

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
        raise No(f"doc gate — no merge base with origin/{trunk}, so what this branch adds can't be read. Run: git fetch origin {shlex.quote('refs/heads/' + trunk)} "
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
        record = RECORD.record_path(args)       # None when the profile keeps it on a page, or nowhere
        beside = f"in {record.with_suffix('')}/" if record else "where the profile keeps the record"
        print(f"[picture] {f'this change is visible, so it needs one, {beside}' if run.change().visible()[0] else 'none needed: nothing visible changed'}")
    except REVIEW.CantTell as exc:
        print(f"⚠️ [picture] can't tell {exc}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ship.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    for name, fn in (("start", cmd_start), ("docs", cmd_docs), ("check", cmd_check), ("waive", cmd_waive), ("pr", cmd_pr), ("ci", cmd_ci),
                     ("merge", cmd_merge), ("handoff", cmd_handoff), ("coherent", cmd_coherent)):
        p = sub.add_parser(name)
        p.add_argument("--record", type=os.path.abspath, help="a file holding the feature record's text, when it lives on a page")
        p.add_argument("--docs-dir", type=os.path.abspath, help="the profile's docs folder for this repo")
        p.set_defaults(fn=fn)
        if name == "waive":
            p.add_argument("id", help="the item, as `check` names it")
        if name == "merge":
            p.add_argument("number", nargs="?", type=int, help="the pull request the person said to merge")
        if name == "pr":
            p.add_argument("--base", help="the number of the open pull request this one goes onto, or `default`")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick a command: start, docs, check, waive, pr, ci, merge, handoff or coherent")
    args.all, args.records = False, [args.record] if args.record else None      # what ask.py's list of waits asks for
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
