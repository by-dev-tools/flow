#!/usr/bin/env python3
"""Keep the project a lesson came from out of the public pull request it becomes (`/flow:retro` § 7).

    where [--repo DIR]     may a lesson from this project go to flow in public? `PR` (exit 0, flow itself), or `PAGE` or `ASK` (exit 1)
    checkout DIR --brief FILE [--repo DIR] [--name N]... [--allow W]... [--upstream FILE]
                           asks that again, checks the brief, then clones flow into DIR with a guard on every push
    push              the guard: git's pre-push hook in that clone
    pr --title T      the pull request's title, and its text on stdin, from `pr-body.py`

A project with a profile keeps its lessons on the profile's page. Anywhere else but in flow itself, and when any remote is in doubt, someone has
to say so first. `checkout` refuses until then. `--upstream` is the way past that: a file with the page's own line that allows it, or what the
person said.

What it looks for comes from `--repo`, the project the lesson came from: its owner, name and host, its main folder, the full
names of the other people in its log, and the domain of the work email. Public hosts and mail providers, the person's own full
git name and flow's own name are left out, because flow's history already shows them. `--name` adds what git can't know: a
product, a customer. Nothing cancels one of those. `--allow` lets one ordinary word through, and only the person may decide that.

It also looks for shapes: paths, links with or without their `https://`, email addresses, design tokens. The brief may hold none. Commits and the pull
request may hold one that flow's main already has, or a link into flow's own repo. A commit's author may have a name or address
that flow's history already shows. A new one is searched for names too, and a new address has to be a GitHub noreply one.

It reads names and shapes, not meaning. This file holds no project's name.

Exit 0 = clean. 1 = something has to come out. 2 = it could not check, which is never a yes. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

SHAPES = [
    ("home path", re.compile(r"(?:/Users/|/home/|/root/|/workspaces?/|~/|\b[A-Za-z]:\\)[^\s\"'`)]+")),
    # The system's own folders name nobody. A letter, dot or variable before the slash makes it part of something else.
    ("absolute path", re.compile(r"(?<![\w./~$})\]*?+-])/(?!(?:usr|bin|sbin|dev|etc|proc|tmp|home|root|Users|workspaces?)/)[\w.@-]+(?:/[\w.@-]+)+")),
    ("link", re.compile(r"[a-z][a-z0-9+.-]{0,20}://[^\s\"'`)]+|(?<![\w./@-])(?://)?(?:[a-z0-9-]+\.)+(?!(?:py|sh|md|js|ts|json|html|yml|yaml|txt)[:/])[a-z]{2,}(?::\d+)?/[^\s\"'`)]+", re.I)),
    ("email address", re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    # At least one inner hyphen, so ordinary flags like --mode don't match.
    ("design token", re.compile(r"--[a-z][a-z0-9]*-[a-z0-9\-]+")),
]
# Parts of a host or an email domain that name nobody. Never used on an owner, a repo or a folder: one can be called `live`.
GENERIC = set("""git gh gl bb ghe enterprise gitlab github bitbucket codeberg azure visualstudio ssh www code source scm dev corp internal local localhost
    com net org edu gov io co ai app info biz xyz tech gmail googlemail onmicrosoft icloud me mac outlook hotmail live yahoo proton protonmail pm
    fastmail hey users noreply work personal""".split())
FORGE = r"(?:com|org|github|gitlab|bitbucket|codeberg|azure|visualstudio|gh|gl|bb|ghe)"
GUARD = "flow-guard"


class CantCheck(Exception):
    pass


def git(repo, *args, stdin=None, ok=(0,)):
    try:
        p = subprocess.run(["git", "-C", str(repo), "-c", "i18n.logOutputEncoding=UTF-8", *args], input=None if stdin is None else stdin.encode(), capture_output=True)
    except OSError as exc:
        raise CantCheck(f"git could not run: {exc}")
    if p.returncode not in ok:
        raise CantCheck(f"git {args[0]} failed: {p.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return p.stdout.decode("utf-8", "replace")       # not text mode, which would turn a lone carriage return into a new line


def squash(name):
    return re.sub(r"[\W_]", "", name).lower()


def pattern(name):
    """Finds the name inside longer words, and however it is spaced: `acmepay` also catches `AcmePayCore` and `acme-pay`.
    A short name only gets the gaps it was written with, or `web` would match "we build"."""
    letters = squash(name)
    parts = letters if len(letters) >= 6 else re.findall(r"[^\W_]+", name)
    return re.compile(r"[\W_]*".join(map(re.escape, parts)), re.I)


def remote_parts(url):
    """(host, [path segments]) of a remote, in its https, ssh or plain-path form, without the port and Azure's own `v3` and `_git`."""
    m = re.match(r"(?:[a-z][a-z0-9+.-]*://)?(?:[^@/]*@)?([^:/]*)[:/](.*)$", url.strip(), re.I)
    host, path = m.groups() if m else ("", url.strip())
    parts = [re.sub(r"\.git$", "", p) for p in re.sub(r"^\d+/", "", path).split("/") if p and p not in ("v3", "_git")]
    return host.lower(), parts if host else parts[-1:]


def host_names(host):
    """The parts of a host that can name someone. Two letters are a country or a region, unless they are its main name: `hp.com`.
    That one counts whatever it is, because a company can be called `bb`. `ghe.com` is GitHub's own."""
    whole = host.split(".")
    country = len(whole) > 1 and len(whole[-1]) == 2
    parts = whole[:-1] if country else whole
    main, own = parts[-2:-1], parts[-1] if country and parts[-1] not in ("co", "com", "org", "net") else "".join(parts[-2:-1])
    # An ssh alias for a forge: github.com-acme, github-acme, gh-acme, acme-github.
    parts = re.sub(rf"[-_]({FORGE})(?=\.|$)", r".\1", re.sub(rf"\b({FORGE})[-_]", r"\1.", ".".join(parts))).split(".")
    named = [own] if own in ("bb", "gl", "ghe", "enterprise") and whole[-2:] != ["ghe", "com"] else []
    parts = [p for p in parts if p and p not in GENERIC and not p.isdigit()]
    return named + [p for p in parts if len(p) > 2 or p in main + parts[-1:]]


def full_name(name):
    """Two words, or one in a script that has no capitals, such as Chinese or Arabic. Any other single word can be an account or a tool."""
    return " " in name or any(unicodedata.category(c) == "Lo" for c in name)


def flow_url():
    manifest = Path(__file__).resolve().parent.parent / ".claude-plugin/plugin.json"
    try:
        return json.loads(manifest.read_text(encoding="utf-8"))["repository"]
    except (OSError, ValueError, KeyError) as exc:
        raise CantCheck(f"flow's own address could not be read from {manifest}: {exc}")


def fits(prof, match, url):
    """"yes" when this profile covers this address, as it is written or with an SSH alias such as `github.com-work` read as its host. "maybe" when
    only the host differs, because an alias can be spelled any way."""
    host, path = remote_parts(url)
    plain = re.sub(r"^(?:ssh|www)\.(?=github\.com$)", "", re.sub(r"(\.[a-z]{2,})-[^.]*$", r"\1", host))
    as_is = prof.normalize_remote(url)
    if prof.matches(match, as_is) or host and prof.matches(match, f"{plain}/{'/'.join(path).lower()}"):
        return "yes"
    owner = prof.pattern_of(match).partition("/")[2]
    named = re.search(r"\w", owner) or "." not in host         # `github.com/*` says nothing about the owner
    return "maybe" if host and named and any(fnmatch.fnmatchcase(r, owner) for r in ("/".join(path).lower(), as_is.partition("/")[2])) else ""


def profiles_of(repo):
    """(what `profile.py find` says, every saved profile that covers any of this repo's remotes, why flow can't tell which page is this repo's or
    None, why a lesson from here can't be placed without asking or None).
    `find` reads `origin` and lets a repo's own config win. That is right for how flow works there, and not for whose project it is."""
    spec = importlib.util.spec_from_file_location("flow_profile", str(Path(__file__).resolve().parent.parent / "lib/profile.py"))
    prof, here = importlib.util.module_from_spec(spec), os.getcwd()
    spec.loader.exec_module(prof)
    os.chdir(repo)              # it reads the repo it is run in
    try:
        found, saved, used, wrote = prof.find(), prof.pointers_saved(), remotes_of("."), written(".")
    finally:
        os.chdir(here)
    says = {u: {p: fits(prof, p.match, u) for p in saved if p.match} for u in used + wrote}
    pages = [p for p in saved if any(said.get(p) == "yes" for said in says.values())]
    near = sorted({p.where for said in says.values() for p, fit in said.items() if fit == "maybe" and p not in pages})
    lost = [p.where for p in saved if not p.match]
    unread = "no `match:` line can be read in " + ", ".join(lost) if lost else None
    why = "more than one profile covers this project: " + ", ".join(p.where for p in pages) if len(pages) > 1 else \
        "the owner and name of one of this repo's remotes fit a profile, and its host doesn't: " + ", ".join(near) if near else \
        None if pages else unread or \
        ("this repo has no remote with a host, so no profile can be matched to it" if saved and not any(remote_parts(u)[0] for u in says) else None)
    # Every address git really uses has to be covered. One that nothing recognizes is a doubt, however it is spelled.
    bare = sorted({shown(u) for u in used if "yes" not in says[u].values()})
    ask = why or unread or ("this repo has no remote, so nothing says whose project it is" if not used else
                            f"no saved profile surely covers {', '.join(bare)}" + "".join(f". {p.where} covers this repo's other remote" for p in pages) if bare else None)
    return found, pages, why, ask


def where(repo, flow):
    """("PR" | "PAGE" | "ASK", why). Only flow itself is public without a question: a wrong guess can't be taken back."""
    if flow_itself(map(remote_parts, remotes_of(repo)), flow):
        return "PR", "this is flow itself"
    _, pages, _, ask = profiles_of(repo)
    if ask:
        return "ASK", ask
    rule = pages[0].fields.get("commit")
    return "PAGE", f"profile {pages[0].name} covers this project: {pages[0].where}." + (f" Its commit rule: {rule}" if rule else "")


def shown(url):
    """An address without the name or token someone put in it."""
    host, path = remote_parts(url)
    return re.sub(r"[^/]*@", "", f"{host}/{'/'.join(path)}" if host else url)


def remotes_of(repo):
    git(repo, "rev-parse", "--git-dir")
    # `remote -v` prints where a shortened address really goes: "origin<tab>address (fetch)", then "(push)".
    return [ln.partition("\t")[2].rpartition(" (")[0] for ln in git(repo, "remote", "-v").splitlines()]


def written(repo):
    """The remotes as the person wrote them: their git settings can rewrite an address, and this one can be the one with the name in it."""
    kept = git(repo, "config", "-z", "--get-regexp", r"^remote\..*\.(url|pushurl)$", ok=(0, 1)).split("\0")
    return [entry.partition("\n")[2] for entry in kept if entry]


def flow_itself(remotes, flow):
    # Every remote, on flow's own host: a private repo or fork can have flow as a second remote.
    github = re.compile(r"(?:ssh\.|www\.)?github\.com(?:-[^.]*)?")
    remotes = list(remotes)
    return bool(remotes) and all(github.fullmatch(host) and "/".join(path).lower() == flow.lower() for host, path in remotes)


def project_names(repo, flow, extra=(), allow=()):
    """Every name to keep out, or None when `repo` is flow itself and there is nothing to hide."""
    remotes = list(map(remote_parts, remotes_of(repo)))
    if flow_itself(remotes, flow):
        return None
    remotes += map(remote_parts, written(repo))
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    found = [common.parent.name if common.name == ".git" else re.sub(r"\.git$", "", common.name)]
    email = git(repo, "config", "user.email", ok=(0, 1)).strip()
    for host, path in remotes + [(email.rpartition("@")[2].lower(), [])]:
        found += path + host_names(host)
    people = git(repo, "log", "--all", "--format=%an%n%cn").splitlines()
    # Co-authored-by, Reviewed-by, Signed-off-by: a squashed merge keeps people only here, and not always in the last paragraph. An address
    # that starts with `noreply` is a tool's, not a colleague's.
    helped = re.findall(r"^[ \t>*-]*[A-Za-z-]+-by:[ \t]*(.+?)[ \t]*$", git(repo, "log", "--all", "--format=%B"), re.M | re.I)
    # One line can hold several people, and "Haddad, Omar" is one. "Fixed-by: the new parser" names nobody. Anything else might, whatever its letters.
    helped = [one for line in helped for one in (*re.findall(r"^([^<]+)(?:<([^>]*)>)?", line), *re.findall(r"([^<>,;&]+)(?:<([^>]*)>)?", re.sub(r"\s(?:and|&)\s", ",", line)))]
    people += [name for name, address in helped if (address or not re.match(r"\s*(?:the|a) ", name)) and not address.lower().startswith("noreply@")]
    found += {p.strip() for p in people if full_name(p.strip()) and "[bot]" not in p}
    me = git(repo, "config", "user.name", ok=(0, 1)).strip()
    known = {squash(w) for w in [me, "Claude Code", *flow.split("/"), *allow]}
    names = sorted({n for n in found if squash(n) and squash(n) not in known} | set(extra))
    if not all(map(squash, extra)):
        raise CantCheck("one of the names has no letter or digit in it, so there is no way to look for it")
    if not names:
        raise CantCheck("there is no name to look for, so nothing was checked. Say what the project is called with `--name`")
    return names


def look(text, names, known=lambda s: False):
    """What has to come out of this text."""
    hits = [f"the name `{n}`" for n in names if pattern(n).search(text)]
    for label, rx in SHAPES:
        hits += [f"{label} `{s[:80]}`" for s in sorted(set(rx.findall(text))) if not known(s)]
    return hits


class Guard:
    """The list this clone was made with. It sits in `.git`, beside a copy of this script, so the pull request can't edit it."""

    def __init__(self):
        try:
            kept = json.loads((Path(__file__).resolve().parent / "names.json").read_text(encoding="utf-8"))
            self.names, self.flow, self.base = kept["names"], kept["flow"], kept["base"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise CantCheck(f"the list of names could not be read: {exc}")
        if not self.names:
            raise CantCheck("the list of names is empty")

    def known(self, s):
        s = s.rstrip(".,;:!?|<>*\\")
        whole = s if "://" in s else f"https://{s.lstrip('/')}"
        ours = tuple(f"https://{h}/{self.flow}/".lower() for h in ("github.com", "raw.githubusercontent.com"))
        return (whole + "/").lower().startswith(ours) or bool(git(".", "grep", "-lF", "-e", s, self.base, ok=(0, 1)))

    def authors(self, commits, show):
        """Names and addresses, read one by one. What flow's history already shows is no news."""
        people = ["-s", "--format=%an%n%ae%n%cn%n%ce"]
        seen = set(git(".", *show, *people, self.base).split("\n"))
        lines = git(".", *show, *people, "--no-walk", "--stdin", stdin=commits).split("\n")
        hits = [h for name in lines[0::2] if name not in seen for h in look(name, self.names)]
        for address in set(lines[1::2]) - seen:
            account = re.fullmatch(r"(?:\d+\+)?([^@+]+)@users\.noreply\.github\.com", address, re.I)
            if not account:
                hits.append(f"email address `{address}`")
            # The pull request shows the person's account anyway, and their project can sit under it. A longer one can hold a company.
            hits += [f"the name `{n}`" for n in self.names if pattern(n).search(address) and not (account and squash(n) == squash(account[1]))]
        return hits

    def push(self, refs):
        hits = []
        for line in refs.splitlines():
            _, new, ref, _ = line.split()
            hits += [f"the branch name: {h}" for h in look(ref, self.names)]
            if not ref.startswith("refs/heads/"):
                hits.append(f"`{ref}` is not a branch, and only a branch is read here")
            commits = git(".", "rev-list", new, "--not", "--remotes") if set(new) != {"0"} else ""
            if not commits:
                continue
            # Said out loud, because the person's own git settings can switch each of these off.
            show = ["-c", "core.quotePath=false", "-c", "log.showRoot=true", "log", "--no-color", "--no-show-signature"]
            hits += [f"a commit's author or committer: {h}" for h in self.authors(commits, show)]
            show += ["--no-walk", "--stdin"]
            said = git(".", *show, "-s", "--format=%B", stdin=commits)
            hits += [f"a commit message: {h}" for h in look(said, self.names, self.known)]
            added = []
            for ln in git(".", *show, "-p", "--diff-merges=separate", "--ignore-submodules=none", "--submodule=short", "-U0", "--no-renames",
                          "--no-ext-diff", "--no-textconv", "--format=", stdin=commits).split("\n"):
                if ln.startswith("Binary files ") and not ln.endswith(" and /dev/null differ"):
                    hits.append(f"a file nobody can read here: {ln}")
                elif ln.startswith(("+", "diff --git ")):
                    added.append(ln.lstrip("+") if ln[0] == "+" else ln)
            hits += [f"a file or its name: {h}" for h in look("\n".join(added), self.names, self.known)]
        return hits


def checkout(where, url, flow, names):
    git(".", "clone", "--quiet", "--", url, str(where))
    kept = Path(git(where, "rev-parse", "--path-format=absolute", "--git-path", GUARD).strip())
    kept.mkdir()
    shutil.copy(__file__, kept / "sanitize_tokens.py")
    base = git(where, "rev-parse", "HEAD").strip()
    (kept / "names.json").write_text(json.dumps({"names": names, "flow": flow, "base": base}), encoding="utf-8")
    hook = kept / "pre-push"
    hook.write_text('#!/bin/sh\nexec python3 -I "${0%/*}/sanitize_tokens.py" push\n', encoding="utf-8")
    hook.chmod(0o755)
    git(where, "config", "--local", "core.hooksPath", str(kept))      # a hooks path set for every repo would win otherwise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("checkout")
    p.add_argument("dir")
    p.add_argument("--brief", required=True)
    p.add_argument("--repo", default=".", help="the project the lesson came from")
    p.add_argument("--name", action="append", default=[], help="a product, customer or person git can't know about")
    p.add_argument("--allow", action="append", default=[], help="an ordinary word the person let through")
    p.add_argument("--upstream", metavar="FILE", help="a file with the profile page's line that lets lessons go to flow, or what the person said")
    p.add_argument("--url", help="where flow is, when it isn't where plugin.json says")
    p = sub.add_parser("where")
    p.add_argument("--repo", default=".", help="the project the lesson came from")
    sub.add_parser("push")
    p = sub.add_parser("pr")
    p.add_argument("--title", required=True)
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick one of: where, checkout, push, pr")
    try:
        if args.cmd == "push":
            hits = Guard().push(sys.stdin.read())
        elif args.cmd == "pr":
            g = Guard()
            hits = [f"{w}: {h}" for w, t in (("the title", args.title), ("the text", sys.stdin.read()))
                    for h in look(t, g.names, g.known)]
        else:
            url = flow_url()
            flow = "/".join(remote_parts(url)[1])
            place, why = where(args.repo, flow)
            if args.cmd == "where":
                print(f"{place} {why}")
                return 0 if place == "PR" else 1
            said = " ".join(Path(args.upstream).read_text(encoding="utf-8").split()) if args.upstream else ""
            if place != "PR" and not said:
                print(f"[keep-out] STAYS HERE: {why}\nWrite the lesson on the profile's page, or ask. To send it to flow all the same, pass `--upstream` with "
                      "a file that holds the page's line that allows it, or what the person said.", file=sys.stderr)
                return 1
            if place != "PR":
                print(f'Going to flow in public because of these words: "{said}"')
            names = project_names(args.repo, flow, args.name, args.allow)
            if names is None:
                print("This project is flow itself, so there is nothing to keep out. Work on a branch here.")
                return 0
            hits = look(Path(args.brief).read_text(encoding="utf-8"), names)
            if not hits:
                checkout(args.dir, args.url or url, flow, names)
                print(f"flow is in {args.dir}. Every push from it is checked for: {', '.join(names)}")
                return 0
    except (CantCheck, OSError, ValueError, ImportError) as exc:
        print(f"⚠️ [keep-out] NOT CHECKED, so nothing goes out: {exc}", file=sys.stderr)
        return 2
    if hits:
        print("[keep-out] REFUSED. This would show which project the lesson came from:", file=sys.stderr)
        print("\n".join(f"  - {h}" for h in dict.fromkeys(hits)), file=sys.stderr)
        print("Say it without that.", file=sys.stderr)
        if any("the name `" in h for h in hits):
            print("If a name here is an ordinary word, ask the person, and only on their yes start again with `--allow <word>`.", file=sys.stderr)
        return 1
    print("[keep-out] clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
