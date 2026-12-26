#!/usr/bin/env python3
"""Keep the project a lesson came from out of the public pull request it becomes (`/flow:retro` § 7).

    scan     [--repo DIR] [--name N]... [--allow W]... [--file F]   check the brief (a file, or stdin)
    checkout DIR [--repo DIR] [--name N]... [--allow W]...          clone flow into DIR, with a guard on every push
    push                                                            the guard: git's pre-push hook in that clone
    pr       --title T --file F                                     the pull request's own words, from `pr-body.py`

What it looks for comes from `--repo`, the project the lesson came from: its owner, name and host, its main folder, the full
names of the other people in its log, and the domain of the work email. Public hosts and mail providers, the person's own git
name and flow's own name are left out, because flow's history already shows them. `--name` adds what git can't know: a product,
a customer. `--allow` lets one ordinary word through, and only the person may decide that.

It also looks for shapes: home paths, links, email addresses, design tokens. The brief may hold none. Commits and the pull
request may hold one that flow's main already has, or a link into flow's own repo.

It reads names and shapes, not meaning. This file holds no project's name.

Exit 0 = clean. 1 = something has to come out. 2 = it could not check, which is never a yes. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHAPES = [
    ("home path", re.compile(r"(?:/Users/|/home/|~/)[^\s\"'`)]+")),
    ("link", re.compile(r"https?://[^\s\"'`)]+")),
    ("email address", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    # At least one inner hyphen, so ordinary flags like --mode don't match.
    ("design token", re.compile(r"--[a-z][a-z0-9]*-[a-z0-9\-]+")),
]
# Parts of a host, a remote's path or an email domain that name nobody.
GENERIC = set("""git gitlab github bitbucket codeberg azure visualstudio ssh www code source scm dev corp internal local localhost
    com net org io co uk eu de app ai _git v3 gmail googlemail icloud me mac outlook hotmail live yahoo proton protonmail pm
    fastmail hey users noreply""".split())
GUARD = "flow-guard"


class CantCheck(Exception):
    pass


def git(repo, *args, stdin=None, ok=(0,)):
    try:
        p = subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise CantCheck(f"git could not run: {exc}")
    if p.returncode not in ok:
        raise CantCheck(f"git {args[0]} failed: {p.stderr.strip()[:200]}")
    return p.stdout


def squash(name):
    return re.sub(r"[\W_]", "", name).lower()


def pattern(name):
    """Finds the name inside longer words, and however it is spaced: `acmepay` also catches `AcmePayCore` and `acme-pay`.
    A short name only gets the gaps it was written with, or `web` would match "we build"."""
    letters = squash(name)
    parts = letters if len(letters) >= 6 else re.findall(r"[^\W_]+", name)
    return re.compile(r"[\W_]*".join(map(re.escape, parts)), re.I)


def remote_parts(url):
    """(host, [path segments]) of a remote, in its https, ssh or plain-path form."""
    m = re.match(r"(?:[a-z][a-z0-9+.-]*://)?(?:[^@/]*@)?([^:/]*)[:/](.*)$", url.strip(), re.I)
    host, path = m.groups() if m else ("", url.strip())
    parts = [re.sub(r"\.git$", "", p) for p in path.split("/") if p and not p.isdigit()]
    return host.lower().replace("com-", "com."), parts if host else parts[-1:]     # an ssh alias: github.com-acme


def flow_url():
    manifest = Path(__file__).resolve().parent.parent / ".claude-plugin/plugin.json"
    try:
        return json.loads(manifest.read_text(encoding="utf-8"))["repository"]
    except (OSError, ValueError, KeyError) as exc:
        raise CantCheck(f"flow's own address could not be read from {manifest}: {exc}")


def project_names(repo, flow, extra=(), allow=()):
    """Every name to keep out, or None when `repo` is flow itself and there is nothing to hide."""
    git(repo, "rev-parse", "--git-dir")
    urls = git(repo, "config", "--get-regexp", r"^remote\..*\.url$", ok=(0, 1)).splitlines()
    remotes = [remote_parts(u.split(" ", 1)[1]) for u in urls if " " in u]
    if any("/".join(path).lower() == flow.lower() for _, path in remotes):
        return None
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    found = [common.parent.name if common.name == ".git" else re.sub(r"\.git$", "", common.name)]
    email = git(repo, "config", "user.email", ok=(0, 1)).strip()
    for host, path in remotes + [(email.rpartition("@")[2].lower(), [])]:
        found += path + host.split(".")
    found = [n for n in found if n.lower() not in GENERIC and not n.isdigit()]
    people = git(repo, "log", "--all", "-n", "5000", "--format=%an%n%cn").splitlines()
    found += {p.strip() for p in people if " " in p.strip() and "[bot]" not in p}
    me = git(repo, "config", "user.name", ok=(0, 1)).strip()
    known = {squash(w) for w in [me, *me.split(), *flow.split("/"), *allow]}
    names = sorted({n for n in [*found, *extra] if squash(n) and squash(n) not in known})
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
        ours = tuple(f"https://{h}/{self.flow}/".lower() for h in ("github.com", "raw.githubusercontent.com"))
        return (s + "/").lower().startswith(ours) or bool(git(".", "grep", "-lF", "-e", s, self.base, ok=(0, 1)))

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
            show = ["-c", "core.quotePath=false", "log", "--no-walk", "--stdin", "--no-color", "--no-show-signature"]
            who = git(".", *show, "-s", "--format=%an <%ae>%n%cn <%ce>", stdin=commits)
            hits += [f"a commit's author or committer: {h}" for h in look(who, self.names, lambda s: True)]
            said = git(".", *show, "-s", "--format=%B", stdin=commits)
            hits += [f"a commit message: {h}" for h in look(said, self.names, self.known)]
            added = []
            for ln in git(".", *show, "-p", "-m", "-U0", "--no-renames", "--no-ext-diff", "--no-textconv", "--format=",
                          stdin=commits).split("\n"):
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
    for cmd in ("scan", "checkout"):
        p = sub.add_parser(cmd)
        p.add_argument("--repo", default=".", help="the project the lesson came from")
        p.add_argument("--name", action="append", default=[], help="a product, customer or person git can't know about")
        p.add_argument("--allow", action="append", default=[], help="an ordinary word the person let through")
        if cmd == "scan":
            p.add_argument("--file")
        else:
            p.add_argument("dir")
            p.add_argument("--url", help="where flow is, when it isn't where plugin.json says")
    sub.add_parser("push")
    p = sub.add_parser("pr")
    p.add_argument("--title", required=True)
    p.add_argument("--file", required=True)
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick one of: scan, checkout, push, pr")
    try:
        if args.cmd == "push":
            hits = Guard().push(sys.stdin.read())
        elif args.cmd == "pr":
            g = Guard()
            hits = [f"{w}: {h}" for w, t in (("the title", args.title), ("the text", Path(args.file).read_text(encoding="utf-8")))
                    for h in look(t, g.names, g.known)]
        else:
            url = flow_url()
            flow = "/".join(remote_parts(url)[1])
            names = project_names(args.repo, flow, args.name, args.allow)
            if names is None:
                print("This project is flow itself, so there is nothing to keep out. Work on a branch here.")
                return 0
            if args.cmd == "scan":
                hits = look(Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read(), names)
            else:
                checkout(args.dir, args.url or url, flow, names)
                print(f"flow is in {args.dir}. Every push from it is checked for: {', '.join(names)}")
                return 0
    except (CantCheck, OSError, ValueError) as exc:
        print(f"⚠️ [keep-out] NOT CHECKED, so nothing goes out: {exc}", file=sys.stderr)
        return 2
    if hits:
        print("[keep-out] REFUSED. This would show which project the lesson came from:", file=sys.stderr)
        print("\n".join(f"  - {h}" for h in dict.fromkeys(hits)), file=sys.stderr)
        print("Say it without that. If a name here is an ordinary word, ask the person, and only on their yes start again with "
              "`--allow <word>`.", file=sys.stderr)
        return 1
    print("[keep-out] clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
