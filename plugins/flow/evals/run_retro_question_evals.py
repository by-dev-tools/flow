#!/usr/bin/env python3
"""The retro's question about flow itself, and the check that keeps the project it came from out of the pull request.

The leak check runs for real: a work repo, a clone of a small flow made by the commands the retro prints, and pushes to
a remote on disk. A refused push must also leave nothing on the remote. The skill text is checked by rules that are first shown to
fail on a copy with the question removed, asked for each PR, or allowed to merge.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from run_pr_body_evals import Ship

FLOW = Path(__file__).resolve().parent.parent
REPO = FLOW.parent.parent
TOOL = FLOW / "scripts/sanitize_tokens.py"
RETRO = (FLOW / "skills/retro/SKILL.md").read_text(encoding="utf-8")
DOCS = (FLOW / "skills/documentation/SKILL.md").read_text(encoding="utf-8")
LOOP = (FLOW / "skills/flow/SKILL.md").read_text(encoding="utf-8")
QUESTION = "Anything about flow itself that should change?"
SEED = (REPO / "README.md", FLOW / "docs/workflow.md", FLOW / "skills/ship/lib/pr-body.py")       # flow's own links, flags and commit trailer
CHECKOUT = 'checkout "$D/flow"'
TRAILER = "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
failures, checks = [], []


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


def section(text, heading):
    return text.partition("\n" + heading)[2].partition("\n## ")[0]


class World:
    """One person's machine: a work repo with a colleague in its log, and the public flow it will send a change to."""

    def __init__(self, tmp):
        self.tmp = Path(tmp)
        (self.tmp / "other-hooks").mkdir()
        self.env = {**os.environ, "HOME": str(self.tmp), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(self.tmp / "gitconfig"),
                    "TMPDIR": str(self.tmp), "CLAUDE_CONFIG_DIR": str(self.tmp / "claude")}
        for k in [k for k in self.env if k.startswith(("GIT_AUTHOR", "GIT_COMMITTER"))] + ["GIT_DIR"]:
            self.env.pop(k, None)
        # A hooks folder set for every repo must not switch the guard off.
        (self.tmp / "gitconfig").write_text(f"[user]\n\tname = Sam Doe\n\temail = sam@users.noreply.github.com\n[core]\n\thooksPath = "
                                            f"{self.tmp}/other-hooks\n[init]\n\tdefaultBranch = main\n")
        self.work = self.tmp / "ledger-web"
        self.repo(self.work, "git@github.com:AcmePay/ledger-web.git")
        self.git(self.work, "commit", "-q", "--allow-empty", "-m", "x", "--author", "Priya Raman <priya@acmepay.com>")
        seed = self.tmp / "seed"
        self.repo(seed)
        for f in SEED:
            (seed / f.name).write_bytes(f.read_bytes())
        (seed / "note.md").write_text("one\n")
        self.git(seed, "add", ".")
        self.git(seed, "-c", "user.email=sam@old.example", "commit", "-qm", "flow")
        self.git(seed, "commit", "-q", "--allow-empty", "-m", "x", "--author", "Ana Lima <ana@users.noreply.github.com>")
        self.remote = self.tmp / "flow.git"
        self.git(self.tmp, "clone", "-q", "--bare", str(seed), str(self.remote))

    def run(self, cwd, *cmd, stdin=None, env=None):
        p = subprocess.run([str(c) for c in cmd], cwd=str(cwd), input=stdin, capture_output=True, text=True, env=env or self.env)
        return p.returncode, p.stdout + p.stderr

    def git(self, cwd, *args):
        rc, out = self.run(cwd, "git", *args)
        assert rc == 0, (args, out)
        return out

    def repo(self, at, remote=None):
        at.mkdir()
        self.git(at, "init", "-q")
        self.git(at, "commit", "-q", "--allow-empty", "-m", "start")
        if remote:
            self.git(at, "remote", "add", "origin", remote)
        (at / "flow.config.json").write_text("{}")
        return at

    def profile(self, name, match, commit="code and tests only, and no mention of flow"):
        f = self.tmp / f"claude/skills/flow-profile-{name}/SKILL.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"---\nname: flow-profile-{name}\n---\nformat: 1\nmatch: {match}\ndocs: none\ncommit: {commit}\n")
        return f

    def brief(self, *args, text="fine\n", cwd=None, env=None, said="yes, send it"):
        """Check a brief and clone flow, into a new folder each time. (exit code, output), and no clone after a no. `said` is the person's yes."""
        self.tries = getattr(self, "tries", 0) + 1
        brief, where = self.tmp / f"brief{self.tries}.md", self.tmp / f"clone{self.tries}"
        brief.write_text(text, encoding="utf-8")
        if said and "--upstream" not in args:
            (self.tmp / "yes.md").write_text(said)
            args += ("--upstream", str(self.tmp / "yes.md"))
        rc, out = self.run(cwd or self.work, sys.executable, TOOL, "checkout", where, "--brief", brief, "--url", self.remote, *args, env=env)
        check(f"a-clone-only-after-a-yes/{self.tries}", where.exists() == (rc == 0 and "nothing to keep out" not in out), (rc, out))
        return rc, out

    def retro(self, brief, said="yes, send it"):
        """The block the retro prints, as printed, with the brief and the person's yes filled in and flow found on disk."""
        (self.tmp / "yes.md").write_text(said)
        block = next(b for b in re.findall(r"```sh\n(.*?)```", section(RETRO, "## 7."), re.S) if CHECKOUT in b)
        block = re.sub(r"(?m)^ {3}", "", block)
        assert CHECKOUT in block and "<the brief>" in block, block
        block = block.replace("<the brief>", brief).replace("${CLAUDE_PLUGIN_ROOT}", str(FLOW)).replace(CHECKOUT, f'{CHECKOUT} --url "{self.remote}"')
        if said:
            block = block.replace("SAID=''", f"SAID='{self.tmp / 'yes.md'}'")
        rc, out = self.run(self.work, "bash", "-c", block)
        return rc, out, Path(out.strip().split("\n")[-1]) / "flow"

    def heads(self):
        return self.git(self.remote, "for-each-ref", "--format=%(refname) %(objectname)")


def commit(w, at, files, message="Say what a refused push means", **who):
    for name, text in files.items():
        f = at / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text) if isinstance(text, bytes) else f.write_text(text, encoding="utf-8")
    w.git(at, "add", "-A")
    w.git(at, *(x for k, v in who.items() for x in ("-c", f"user.{k}={v}")), "commit", "-qm", message + TRAILER)


def test_the_brief(w):
    clean = "The coverage reader flags a renamed file twice. It should flag it once.\n"
    rc, out = w.brief(text=clean)
    check("a-clean-brief-passes", rc == 0 and "Every push from it is checked" in out, (rc, out))
    for name, text, sees in (
        ("the-owner", "Seen at AcmePay.", "AcmePay"), ("the-repo", "In ledger-web it stops.", "ledger-web"),
        ("joined-to-another-word", "class AcmePayCore", "AcmePay"), ("spaced-another-way", "at Acme Pay", "AcmePay"),
        ("split-over-two-lines", "at Acme\nPay", "AcmePay"), ("a-colleague", "Priya Raman said so", "Priya Raman"),
        ("a-home-path", "see /Users/sam/x.md", "home path"), ("a-link", "see https://example.com/x", "link"),
        ("an-address", "ask jo@example.com", "email address"), ("a-token", "uses --space-inset-md", "design token"),
        ("roots-home", "see /root/x.md", "home path"), ("a-cloud-workspace", "see /workspace/x.md", "home path"), ("a-path-from-the-root", "see /srv/billing/x.py", "absolute path"),
        ("a-path-after-a-colon", "at:/srv/billing/x.py", "absolute path"), ("a-path-after-a-bracket", "log >/srv/billing/x", "absolute path"),
        ("a-link-with-no-scheme", "see billing.example.com/x", "link"), ("a-link-with-a-port", "see billing.example.com:8443/x", "link"),
        ("an-ssh-link", "clone ssh://billing.example.com/x", "link"), ("a-link-with-half-a-scheme", "see //billing.example.com/x", "link"),
        ("a-link-after-a-colon", "at:billing.example.com/x", "link"), ("a-file-link", "see file:///srv/billing/x.py", "link"), ("a-windows-path", "see C:\\work\\x", "home path"),
    ):
        rc, out = w.brief(text=clean + text + "\n")
        check(f"brief-refuses/{name}", rc == 1 and sees in out and "REFUSED" in out, (rc, out))
    ordinary = "It runs /usr/bin/env, reads plugins/flow/a.md and src/a.py/b, prints 1/2 and/or $HOME/x/y, and calls /flow:ship. It fails at a.py:12/x, with key:a.md/b and 1.2:3/4.\n"
    rc, out = w.brief(text=clean + ordinary)
    check("ordinary-paths-pass", rc == 0, out)
    start = time.monotonic()
    rc, out = w.brief(text=clean + "a" * 60000 + "\n")
    check("one-long-line-doesn't-stall-it", rc == 0 and time.monotonic() - start < 5, (rc, time.monotonic() - start))
    rc, out = w.brief("--name", "Project Falcon", text="The falcon project stopped.\n")
    check("a-name-git-cannot-know/other-order-is-not-it", rc == 0, out)
    rc, out = w.brief("--name", "Project Falcon", text="ProjectFalcon stopped.\n")
    check("a-name-git-cannot-know", rc == 1 and "Project Falcon" in out, out)
    rc, out = w.brief("--name", "Sam Doe", text="Sam Doe said so.\n")
    check("nothing-cancels-a-given-name", rc == 1 and "Sam Doe" in out, out)
    rc, out = w.brief("--name", "***", text="fine\n")
    check("fails-closed/a-name-with-no-letter", rc == 2 and "no letter or digit" in out, (rc, out))
    rc, out = w.brief("--allow", "ledger-web", text="In ledger-web it stops, at AcmePay.\n")
    check("allow-lets-one-word-through", rc == 1 and "ledger-web" not in out and "AcmePay" in out, out)
    rc, out = w.brief(text=clean + "at AcmePay\n")
    check("a-name-says-how-to-let-it-through", "--allow" in out, out)
    rc, out = w.brief(text=clean + "uses --space-inset-md\n")
    check("a-shape-does-not", rc == 1 and "--allow" not in out, out)
    # A name is never cancelled by the person's own, and nobody is too long ago.
    for name, git_name, text, args in (("in-brackets-after-mine", "Sam Doe (AcmePay)", "at AcmePay", ()), ("part-of-mine", "Sam Falcon", "Falcon stops", ("--name", "Falcon"))):
        w.git(w.work, "config", "user.name", git_name)
        rc, out = w.brief(*args, text=text + "\n")
        check(f"brief-refuses/a-name-{name}", rc == 1 and "REFUSED" in out, (rc, out))
    w.git(w.work, "config", "--unset", "user.name")
    old = w.repo(w.tmp / "long-lived", "git@github.com:acmepay/core.git")
    w.git(old, "commit", "-q", "--allow-empty", "-m", "x", "--author", "Priya Raman <p@x.y>")
    many = "".join(f"commit refs/heads/main\ncommitter A B <a@b.c> {1700000000 + i} +0000\ndata 1\nx\n" + ("from refs/heads/main^0\n" if not i else "") for i in range(5001))
    rc, out = w.run(old, "git", "fast-import", "--quiet", stdin=many)
    rc, out = w.brief(cwd=old, text="Priya Raman said so\n")
    check("brief-refuses/a-colleague-from-long-ago", rc == 1 and "Priya Raman" in out, (rc, out))
    # The project's git can write its log in another encoding.
    latin = w.repo(w.tmp / "latin", "git@github.com:acmepay/core.git")
    w.git(latin, "config", "i18n.logOutputEncoding", "ISO-8859-1")
    w.git(latin, "commit", "-q", "--allow-empty", "-m", "x", "--author", "J\u00f6rg M\u00fcller <j@x.y>")
    rc, out = w.brief(cwd=latin, text="J\u00f6rg M\u00fcller said so\n")
    check("brief-refuses/a-colleague-with-an-accent", rc == 1 and "M\u00fcller" in out, (rc, out))
    # A squashed merge names a colleague only in its last lines, next to the tool that helped.
    squashed = w.repo(w.tmp / "squashed", "git@github.com:acmepay/core.git")
    w.git(squashed, "commit", "-q", "--allow-empty", "-m", "x" + TRAILER + "\nCo-authored-by: Priya Raman <p@x.y>")
    rc, out = w.brief(cwd=squashed, text="Priya Raman said so\n")
    check("brief-refuses/a-colleague-who-only-co-wrote", rc == 1 and "Priya Raman" in out, (rc, out))
    # A colleague can be named by other lines, away from the end, or by a name with no space in it.
    for body in ("Reviewed-by: Dana Fox <d@x.y>\n\nMore words after it.", "* fix\n  Signed-off-by: Omar Haddad", "Co-authored-by: \u738b\u5c0f\u660e <w@x.y>",
                 "Co-authored-by: Bash Tool <NoReply@tools.example>\nCo-authored-by: octo[bot] <1+octo[bot]@users.noreply.github.com>\nCo-authored-by: Lint Bot[bot] <l@x.y>\nCo-authored-by: jdoe <j@x.y>",
                 "Co-Authored-By: Lena Moss <l@x.y>\nREVIEWED-BY: Tariq Aziz\nReviewed-by: nadia holt\nReviewed-by: Ines Vogt <i@x.y>, Paul Reyes <p@x.y>\nReviewed-by: Mina Sato and Leo Brandt\nTested-by: Okoro, Ada\nReviewed-by: \uae40 \ubbfc\uc900", "Assisted-by: Claude Code\nFixed-by: the new parser"):
        w.git(squashed, "commit", "-q", "--allow-empty", "-m", "x\n\n" + body)
    w.git(squashed, "-c", "user.name=Kim Berg", "commit", "-q", "--allow-empty", "-m", "x", "--author", "Sam Doe <s@x.y>")
    w.git(squashed, "commit", "-q", "--allow-empty", "-m", "x", "--author", "Release Train[bot] <r@x.y>")
    for name in ("Dana Fox", "Omar Haddad", "\u738b\u5c0f\u660e", "Kim Berg", "Lena Moss", "Tariq Aziz", "nadia holt", "Ines Vogt", "Paul Reyes", "Mina Sato", "Leo Brandt", "Okoro, Ada", "\uae40 \ubbfc\uc900"):
        rc, out = w.brief(cwd=squashed, text=f"{name} said so\n")
        check(f"brief-refuses/a-colleague-called-{name}", rc == 1 and f"`{name}`" in out, (rc, out))
    rc, out = w.brief(cwd=squashed, text="Claude Code, Claude Opus 5.6, the new parser, Bash Tool, Lint Bot[bot], Release Train[bot] and jdoe said so\n")
    check("a-tool-is-no-colleague", rc == 0, (rc, out))
    # `it` ends a country's address and is in every brief. A shortened address still names the owner.
    short = w.repo(w.tmp / "short", "gh:core.git")
    w.git(short, "config", "url.git@github.com:acmepay/.insteadOf", "gh:")
    w.git(short, "config", "user.email", "sam@pagolab.it")
    rc, out = w.brief(cwd=short, text="It should flag it once.\n")
    check("a-country-ending-is-no-name", rc == 0 and "pagolab" in out and "acmepay" in out, (rc, out))
    # A rewrite can also hide the owner. Both addresses count.
    for key in ("url", "pushurl"):
        at = w.repo(w.tmp / f"rewritten-{key}", "https://mirror.example/a1/core.git")
        w.git(at, "config", f"remote.origin.{key}", "https://git.acmepay.com/billing/core.git")
        w.git(at, "config", "url.https://mirror.example/a1/.insteadOf", "https://git.acmepay.com/billing/")
        rc, out = w.brief(cwd=at, text="Seen at AcmePay.\n")
        check(f"brief-refuses/an-owner-a-rewrite-hides/{key}", "acmepay" not in w.git(at, "remote", "-v") and rc == 1 and "acmepay" in out, (rc, out))
    # A repo can be called something that also names a host or a folder.
    for name in ("live", "source", "app"):
        rc, out = w.brief(cwd=w.repo(w.tmp / name, f"git@github.com:acmepay/{name}.git"), text=f"In {name}, billing stops.\n")
        check(f"brief-refuses/a-repo-called-{name}", rc == 1 and f"`{name}`" in out, (rc, out))
    for url, want in (("ssh://git@git.acmepay.com:2222/pay/core.git", {"acmepay", "pay", "core"}),
                      ("https://dev.azure.com/acmepay/pay/_git/core", {"acmepay", "pay", "core"}), ("git@github.com-work:acmepay/2048.git", {"acmepay", "2048"}),
                      ("git@eu.git.acmepay.com:pay/core.git", {"acmepay", "pay", "core"}), ("https://de.acmepay.info/pay/core", {"acmepay", "pay", "core"}),
                      ("git@git.hp.com:pay/core.git", {"hp", "pay", "core"}), ("git@github.com-falcon:pay/core.git", {"falcon", "pay", "core"}),
                      ("gh:pay/core.git", {"pay", "core"}), ("git@github-falcon:pay/core.git", {"falcon", "pay", "core"}),
                      ("git@github.com-hp:pay/core.git", {"hp", "pay", "core"}), ("git@hp.ghe.com:pay/core.git", {"hp", "pay", "core"}), ("git@hp.onmicrosoft.com:pay/core.git", {"hp", "pay", "core"}),
                      ("gl:pay/core.git", {"pay", "core"}), ("bb:pay/core.git", {"pay", "core"}), ("git@acmepay.biz:pay/core.git", {"acmepay", "pay", "core"}),
                      ("git@acmepay.xyz:pay/core.git", {"acmepay", "pay", "core"}), ("git@acmepay.tech:pay/core.git", {"acmepay", "pay", "core"}),
                      ("git@hp.cloud:pay/core.git", {"hp", "cloud", "pay", "core"}),
                      # A company can be called what git hosts are called for short.
                      ("git@git.bb.com:pay/core.git", {"bb", "pay", "core"}), ("git@gl.co:pay/core.git", {"gl", "pay", "core"}), ("git@git.bb.com.br:pay/core.git", {"bb", "pay", "core"}),
                      ("git@ghe.io:pay/core.git", {"ghe", "pay", "core"}), ("https://ghe.com/pay/core", {"pay", "core"}), ("git@bb.acmepay.com:pay/core.git", {"acmepay", "pay", "core"}),
                      ("git@github.enterprise.acmepay.com:pay/core.git", {"acmepay", "pay", "core"}), ("git@git.enterprise.com:pay/core.git", {"enterprise", "pay", "core"}),
                      ("codeberg-acmepay:pay/core.git", {"acmepay", "pay", "core"}), ("acmepay-azure:pay/core.git", {"acmepay", "pay", "core"}),
                      ("visualstudio-hp:pay/core.git", {"hp", "pay", "core"}), ("hp-ghe:pay/core.git", {"hp", "pay", "core"}), ("codeberg-hp:pay/core.git", {"hp", "pay", "core"}), ("azure-hp:pay/core.git", {"hp", "pay", "core"}),
                      ("gh-acmepay:pay/core.git", {"acmepay", "pay", "core"}), ("gh_acmepay:pay/core.git", {"acmepay", "pay", "core"}), ("acmepay_github:pay/core.git", {"acmepay", "pay", "core"}), ("acmepay-github:pay/core.git", {"acmepay", "pay", "core"}), ("bitbucket.org-acmepay:pay/core.git", {"acmepay", "pay", "core"}),
                      ("git@gitlab-acmepay:pay/core.git", {"acmepay", "pay", "core"}), ("git@bitbucket-acmepay:pay/core.git", {"acmepay", "pay", "core"}), ("hp-gh:pay/core.git", {"hp", "pay", "core"})):
        at = w.repo(w.tmp / re.sub(r"\W", "", url), url)
        rc, out = w.brief(cwd=at)
        names = set(re.findall(r"[\w. -]+", out.partition("checked for:")[2].replace(", ", "\n")))
        check(f"names-from/{url}", {n.strip() for n in names if n.strip()} == want | {at.name}, out)
    rc, out, clone = w.retro("It broke at AcmePay.")
    check("the-printed-block-stops-at-a-bad-brief", rc != 0 and "REFUSED" in out and not list(w.tmp.glob("tmp*/flow")), out)


def test_the_pushes(w):
    rc, out, clone = w.retro("The coverage reader flags a renamed file twice.")
    check("the-printed-block-gives-a-guarded-clone", rc == 0 and (clone / ".git/flow-guard/pre-push").is_file(), out)
    before = w.heads()

    def attempt(name, sees, act, ref=None):
        w.git(clone, "checkout", "-q", "--detach", "origin/main")
        branch = ref or "fix-" + re.sub(r"\W", "-", name)
        w.git(clone, "checkout", "-qb", branch)
        act()
        rc, out = w.run(clone, "git", "push", "origin", "HEAD:refs/heads/" + branch)
        check(f"push-refuses/{name}", rc != 0 and sees in out and "[keep-out]" in out, (rc, out))
        check(f"push-refuses/{name}/nothing-arrived", w.heads() == before, w.heads())

    ok = {"note.md": "one\ntwo\n"}
    attempt("branch", "AcmePay", lambda: commit(w, clone, ok), ref="acmepay-rename")
    attempt("author email", "author", lambda: commit(w, clone, ok, email="sam@acmepay.com"))
    attempt("author name", "Priya Raman", lambda: commit(w, clone, ok, name="Priya Raman"))
    attempt("only the committer", "Priya Raman", lambda: (commit(w, clone, ok), w.git(clone, "-c", "user.name=Priya Raman", "commit", "-q", "--amend", "--no-edit")))
    attempt("message", "a commit message", lambda: commit(w, clone, ok, message="As seen in ledger-web"))
    attempt("file name", "ledger-web", lambda: commit(w, clone, {"docs/ledger-web.md": "x\n"}))
    attempt("an empty file's name", "ledger-web", lambda: commit(w, clone, {"docs/ledger-web.md": ""}))
    attempt("added line", "AcmePay", lambda: commit(w, clone, {"note.md": "one\nclass AcmePayCore\n"}))
    attempt("a line that starts with plus", "AcmePay", lambda: commit(w, clone, {"note.md": "one\n++ acmepay\n"}))
    attempt("a home path", "home path", lambda: commit(w, clone, {"note.md": "one\n/Users/sam/secret/x\n"}))
    attempt("a link", "link", lambda: commit(w, clone, {"note.md": "one\nhttps://intranet.example/x\n"}))
    attempt("a link with no scheme", "link", lambda: commit(w, clone, {"note.md": "one\nintranet.example/x\n"}))
    attempt("an absolute path", "absolute path", lambda: commit(w, clone, {"note.md": "one\n/srv/billing/x.py\n"}))
    attempt("an address", "email address", lambda: commit(w, clone, {"note.md": "one\njo@example.com\n"}))
    attempt("a design token", "design token", lambda: commit(w, clone, {"note.md": "one\n--space-inset-md\n"}))
    attempt("an author's address nobody has seen", "email address", lambda: commit(w, clone, ok, email="sam@elsewhere.example"))
    attempt("an author's address without a dot", "email address", lambda: commit(w, clone, ok, email="sam@build-box"))
    attempt("a company's account", "AcmePay", lambda: commit(w, clone, ok, email="7+sam_acmepay@users.noreply.github.com"))
    attempt("after a carriage return", "AcmePay", lambda: commit(w, clone, {"note.md": b"one\ntwo\racmepay\n"}))
    w.git(clone, "config", "log.diffMerges", "off")

    def merge():
        w.git(clone, "checkout", "-q", "-b", "side", "origin/main")
        commit(w, clone, {"side.md": "x\n"})
        w.git(clone, "checkout", "-q", "-")
        commit(w, clone, {"main.md": "x\n"})
        w.git(clone, "merge", "-q", "--no-commit", "--no-ff", "side")
        commit(w, clone, {"side.md": "x\nacmepay\n"})
    attempt("inside a merge", "AcmePay", merge)

    def submodule():
        w.git(clone, "update-index", "--add", "--cacheinfo", "160000," + w.git(clone, "rev-parse", "HEAD").strip() + ",vendor/acmepay")
        w.git(clone, "commit", "-qm", "x")
    for key, value in (("diff.submodule", "log"), ("diff.ignoreSubmodules", "all")):
        w.git(clone, "config", key, value)
        attempt(f"a submodule's path, with {key}", "AcmePay", submodule)
        w.git(clone, "config", "--unset", key)

    def root():
        w.git(clone, "checkout", "-q", "--orphan", "no-history")
        commit(w, clone, {"note.md": "acmepay\n"})
    w.git(clone, "config", "log.showRoot", "false")
    attempt("a first commit", "AcmePay", root)
    attempt("a file nobody can read", "nobody can read", lambda: commit(w, clone, {"shot.png": b"\x89PNG\0\1\2AcmePay"}))
    attempt("named, then taken out again", "AcmePay", lambda: (commit(w, clone, {"note.md": "AcmePay\n"}), commit(w, clone, ok)))
    w.git(clone, "tag", "v1", "origin/main")
    rc, out = w.run(clone, "git", "push", "origin", "v1")
    check("push-refuses/a-tag", rc != 0 and "not a branch" in out and w.heads() == before, out)

    # The same change without the name, with links and flags flow's main already has, goes through.
    w.git(clone, "checkout", "-q", "-b", "coverage-renames", "origin/main")
    known = "https://github.com/by-dev-tools/flow/blob/main/README.md"
    commit(w, clone, {"note.md": f"one\ntwo, see {known} and github.com/by-dev-tools/flow/pull/1\n"}, email="7+samdoe@users.noreply.github.com")
    commit(w, clone, {"other.md": "x\n"}, email="sam@old.example")       # in flow's history already
    rc, out = w.run(clone, "git", "push", "-u", "origin", "coverage-renames")
    check("a-clean-push-goes-through", rc == 0 and "refs/heads/coverage-renames" in w.heads(), out)
    check("with-the-same-author-in-both", "Sam Doe" in w.git(w.work, "log", "--format=%an") and "Sam Doe" in w.git(clone, "log", "-1", "--format=%an"))
    commit(w, clone, {"note.md": "one\nAcmePay\n"})
    before = w.heads()
    rc, out = w.run(clone, "git", "push")
    check("the-second-push-is-read-too", rc != 0 and "AcmePay" in out and w.heads() == before, out)
    w.git(clone, "reset", "-q", "--soft", "HEAD~1")

    # A person's project can sit under their own account. Only that account's exact name gets through, and only as the author.
    own = w.repo(w.tmp / "own-account", "git@github.com:sdoe42/ledger.git")
    rc, out = w.brief("--name", "Br\u00e4uwerk", "--name", "Ana Lima", cwd=own)
    mine = w.tmp / f"clone{w.tries}"
    w.git(mine, "config", "user.email", "7+sdoe42@users.noreply.github.com")
    commit(w, mine, {"note.md": "one\nfour\n"})
    commit(w, mine, {"note.md": "one\nfour, twice\n"}, name="Ana Lima")       # on the list, and in flow's history already
    rc, out = w.run(mine, "git", "push", "origin", "HEAD:refs/heads/renames-once")
    check("a-clean-push-goes-through/from-their-own-account", rc == 0 and "renames-once" in w.heads(), out)
    before = w.heads()
    commit(w, mine, {"note.md": "one\nsdoe42\n"})
    rc, out = w.run(mine, "git", "push", "origin", "HEAD:refs/heads/renames-once")
    check("push-refuses/that-account-in-a-file", rc != 0 and "a file or its name: the name `sdoe42`" in out and w.heads() == before, out)
    w.git(mine, "reset", "-q", "--hard", "HEAD~1")
    w.git(mine, "config", "i18n.logOutputEncoding", "ISO-8859-1")
    commit(w, mine, {"note.md": "one\nfive\n"}, message="As Br\u00e4uwerk does")
    rc, out = w.run(mine, "git", "push", "origin", "HEAD:refs/heads/renames-once")
    check("push-refuses/a-message-in-another-encoding", rc != 0 and "a commit message" in out and w.heads() == before, out)

    w.git(mine, "reset", "-q", "--hard", "HEAD~1")
    commit(w, mine, {"docs/Br\u00e4uwerk.md": ""})
    rc, out = w.run(mine, "git", "push", "origin", "HEAD:refs/heads/renames-once")
    check("push-refuses/a-file-name-with-an-accent", rc != 0 and "a file or its name" in out and w.heads() == before, out)

    # Whatever it can't check, it refuses.
    kept = clone / ".git/flow-guard"
    names = (kept / "names.json").read_text()
    commit(w, clone, {"note.md": "one\nthree\n"})
    for name, broken in (("a-list-it-cannot-read", "{"), ("an-empty-list", json.dumps({**json.loads(names), "names": []})),
                         ("a-base-it-does-not-have", json.dumps({**json.loads(names), "base": "0" * 40}))):
        (kept / "names.json").write_text(broken)
        if "base" in name:
            commit(w, clone, {"note.md": "one\nsee https://intranet.example/y\n"})
        rc, out = w.run(clone, "git", "push")
        check(f"fails-closed/{name}", rc != 0 and "NOT CHECKED" in out and w.heads() == before, out)
    (kept / "names.json").write_text(names)
    (kept / "sanitize_tokens.py").rename(kept / "gone")
    rc, out = w.run(clone, "git", "push")
    check("fails-closed/the-script-is-gone", rc != 0 and w.heads() == before, out)


def test_fails_closed(w):
    nameless = w.repo(w.tmp / "flow")
    rc, out = w.brief(cwd=nameless)
    check("fails-closed/no-name-to-look-for", rc == 2 and "no name to look for" in out, (rc, out))
    rc, out = w.brief("--name", "Falcon", cwd=nameless, text="fine\n")
    check("until-one-is-given", rc == 0, out)
    rc, out = w.brief("--repo", str(w.tmp / "nowhere"), text="fine\n")
    check("fails-closed/no-such-repo", rc == 2 and "NOT CHECKED" in out, (rc, out))
    rc, out = w.run(w.work, sys.executable, TOOL, "checkout", w.tmp / "x3", "--brief", w.tmp / "nowhere.md", "--url", w.remote, "--upstream", REPO / "README.md")
    check("fails-closed/no-such-brief", rc == 2 and "NOT CHECKED" in out, (rc, out))
    fake = w.tmp / "bin"
    fake.mkdir()
    for name, body in (("broken", "#!/bin/sh\nexit 1\n"), ("missing", None)):
        if body:
            (fake / "git").write_text(body)
            (fake / "git").chmod(0o755)
        else:
            (fake / "git").unlink()
        rc, out = w.brief(text="fine\n", env={**w.env, "PATH": str(fake)})
        check(f"fails-closed/git-is-{name}", rc == 2 and "NOT CHECKED" in out, (rc, out))


def test_flow_itself(w):
    for n, url in enumerate(("git@github.com:by-dev-tools/flow.git", "https://github.com/By-Dev-Tools/flow", "git@github.com-personal:by-dev-tools/flow.git",
                             "ssh://git@ssh.github.com:443/by-dev-tools/flow.git", "https://www.github.com/by-dev-tools/flow")):
        own = w.repo(w.tmp / f"own{n}", url)
        rc, out = w.brief(cwd=own)
        check(f"flow-itself-has-nothing-to-hide/{n}", rc == 0 and "nothing to keep out" in out, (rc, out))
    for name, url in (("a-private-fork", "git@github.com:AcmePay/flow.git"), ("a-project-with-flow-beside-it", "git@github.com:AcmePay/ledger.git"),
                      ("the-same-name-on-another-host", "git@git.acmepay.com:by-dev-tools/flow.git"),
                      ("a-host-that-starts-like-github", "git@github.com-acmepay.com:by-dev-tools/flow.git")):
        at = w.repo(w.tmp / name, url)
        w.git(at, "remote", "add", "upstream", "https://github.com/by-dev-tools/flow.git")
        rc, out = w.brief(cwd=at, text="at AcmePay\n")
        check(f"not-flow-itself/{name}", rc == 1 and "acmepay" in out.lower(), (rc, out))


def test_where_a_lesson_goes(w):
    """The question the retro asks first, as it prints it, and the clone that asks it again."""
    first = re.search(r"```sh\n(.*?)```", section(RETRO, "## 7."), re.S).group(1).replace("${CLAUDE_PLUGIN_ROOT}", str(FLOW))

    def allow(words):
        f = w.tmp / "said.md"
        f.write_text(words + "\n")
        return "--upstream", str(f)

    def says(at, word, *sees, ok=()):
        rc, out = w.run(at, "bash", "-c", first)
        check(f"where/{at.name}/{word}", out.startswith(word + " ") and (rc == 0) == (word == "PR") and all(s in out for s in sees), (rc, out))
        rc, out = w.brief(*ok, cwd=at, said=None)
        want = word == "PR" or ok
        check(f"clone/{at.name}/{word}/{bool(ok)}", (rc == 0) == bool(want) and ("STAYS HERE" in out) != bool(want) and (not ok or Path(ok[1]).read_text().strip() in out), (rc, out))

    rc, out, _ = w.retro("fine", said="")
    check("clone/the-page's-command-as-printed-needs-a-yes", rc == 1 and "STAYS HERE" in out, (rc, out))
    # Only flow itself goes out unasked. A repo's own config says how flow works there, not that its lessons are public.
    home = w.repo(w.tmp / "home", "git@github.com:samdoe/garden.git")
    says(home, "ASK", "no saved profile surely covers github.com/samdoe/garden")
    says(home, "ASK", ok=allow("yes, that one can be public"))                       # one yes, and it goes as before
    bare = w.repo(w.tmp / "bare", "git@github.com:acmepay/bare.git")
    (bare / "flow.config.json").unlink()
    says(bare, "ASK", "no saved profile surely covers github.com/acmepay/bare")
    page = w.profile("acme", "github.com/acmepay/*")
    says(bare, "PAGE", str(page), "Its commit rule: code and tests only")            # at work
    says(w.work, "PAGE", str(page))                                                  # and a config beside the profile changes nothing
    says(home, "ASK", "github.com/samdoe/garden")
    says(bare, "PAGE", ok=allow("yes, `send` that one to flow"))
    rc, out = w.brief(*allow(" "), cwd=bare)
    check("clone/empty-words-are-no-words", rc == 1 and "STAYS HERE" in out, (rc, out))
    rc, out = w.brief(*allow("send it"), cwd=bare, text="Seen at AcmePay.\n")
    check("clone/their-words-don't-switch-the-leak-check-off", rc == 1 and "REFUSED" in out and "acmepay" in out, (rc, out))
    rc, out = w.brief("--upstream", str(w.tmp / "nowhere.md"), cwd=bare)
    check("clone/words-nobody-can-read-are-no-words", rc == 2 and "NOT CHECKED" in out, (rc, out))
    # The work repo isn't always `origin`, nor written with the host's own name.
    for name, origin in (("alias", "git@github.com-work:acmepay/x.git"), ("ssh-host", "ssh://git@ssh.github.com:443/AcmePay/x.git")):
        says(w.repo(w.tmp / name, origin), "PAGE", str(page))
    fork = w.repo(w.tmp / "fork", "https://sam:t0ken@github.com/samdoe/app.git")
    w.git(fork, "remote", "add", "upstream", "git@github.com:acmepay/app.git")
    says(fork, "ASK", "surely covers github.com/samdoe/app", str(page))              # it names the page that covers the other one
    check("where/a-token-in-an-address-is-not-printed", "t0ken" not in w.run(fork, "bash", "-c", first)[1])
    # The page's own line can name the host the way the remote does, as setup suggests it. Anything else is a question.
    for n, (origin, match, word) in enumerate((("git@github.com-work:lumen/x.git", "github.com-work/lumen/*", "PAGE"), ("https://dev.azure.com/lumen/proj/_git/x", "dev.azure.com/lumen/proj/_git/*", "PAGE"),
                                               ("git@ssh.dev.azure.com:v3/lumen/proj/x", "ssh.dev.azure.com/v3/lumen/proj/*", "PAGE"), ("ssh://git@ssh.github.com:443/lumen/x.git", "ssh.github.com/lumen/*", "PAGE"),
                                               ("git@git.acme-corp:lumen/x.git", "git.acme-corp/lumen/*", "PAGE"), ("git@github.com:4242/x.git", "github.com/4242/*", "PAGE"),
                                               ("work:lumen/x.git", "github.com/lumen/*", "ASK"), ("git@gh.work:lumen/x.git", "github.com/lumen/*", "ASK"), ("work:lumen/x.git", "github.com/*", "ASK"),
                                               ("git@gitlab.com:lumen/x.git", "github.com/*", "ASK"), ("git@github.com:other/x.git", "github.com/lumen/*", "ASK"))):
        mine = w.profile("lumen", match)
        at = w.repo(w.tmp / f"host{n}", origin)
        says(at, word, *([str(mine)] if word == "PAGE" else []))
        if word == "PAGE":
            (at / "flow.config.json").unlink()
            says(at, "PAGE", str(mine))
        mine.unlink()
    # Spellings that once counted as public, and one no list here has ever held. Each is a question alone, and beside a remote a page surely covers.
    sam = w.profile("sam", "github.com/samdoe/*")
    for name, url, match in (("azure-over-ssh", "git@ssh.dev.azure.com:v3/lumen/proj/x", "dev.azure.com/lumen/proj/_git/*"),
                             ("azure-over-https", "https://dev.azure.com/lumen/proj/_git/x", "ssh.dev.azure.com/v3/lumen/proj/*"),
                             ("scm-in-the-address", "https://git.lumen.example/scm/pay/x.git", "git.lumen.example/pay/*"),
                             ("alias-with-a-dot", "git@gh.work:lumen/x.git", "github.com/*"),
                             ("only-a-folder", "/srv/git/lumen/x.git", "github.com/lumen/*"),
                             ("never-seen", "codecommit::eu-west-1://ledger", "git.lumen.example/pay/*")):
        mine = w.profile("lumen", match)
        says(w.repo(w.tmp / name, url), "ASK")
        mine.write_text(mine.read_text().replace(match, "git.lumen.example/pay/*"))      # so that only sam's page fits the first remote
        at = w.repo(w.tmp / f"beside-{name}", "git@github.com:samdoe/app.git")
        says(at, "PAGE", str(sam))
        w.git(at, "remote", "add", "upstream", url)
        says(at, "ASK", str(sam))
        mine.unlink()
    # One profile's yes doesn't settle another one's doubt, also not when the owner and the name are the same.
    for name, url, match in (("same-name", "work:samdoe/app.git", "git.corp.example/samdoe/*"), ("two-remotes", "work:lumen/app.git", "github.com/lumen/*")):
        at = w.repo(w.tmp / name, "git@github.com:samdoe/app.git")
        says(at, "PAGE", str(sam))
        theirs = w.profile(name, match)
        w.git(at, "remote", "add", "upstream", url)
        says(at, "ASK", str(theirs))
        if name == "same-name":
            theirs.unlink()
    w.git(at, "config", "url.git@github.com:lumen/.insteadOf", "work:lumen/")
    w.git(at, "remote", "remove", "origin")
    says(at, "PAGE", str(theirs))                                   # git itself says where that alias goes, so it is no doubt
    sam.unlink()
    theirs.unlink()
    wide, theirs = w.profile("wide", "github.com/*"), w.profile("lumen", "github.com-work/lumen/*")
    says(w.repo(w.tmp / "wide", "https://github.com/lumen/app.git"), "ASK", str(theirs))     # a page for all of a host doesn't outweigh one that fits the owner
    wide.unlink()
    theirs.unlink()
    says(w.repo(w.tmp / "away"), "ASK", "no remote")
    pointer = w.tmp / "claude/skills/flow-profile-moved/SKILL.md"
    pointer.parent.mkdir(parents=True)
    pointer.write_text("---\nname: x\n---\npage: /nowhere/page.md\n")
    for at in (home, w.work):
        says(at, "ASK", "no `match:` line can be read in /nowhere/page.md")          # it could cover this one too
    pointer.unlink()
    says(w.work, "PAGE", str(page))
    ours = w.repo(w.tmp / "ours", "git@github.com:by-dev-tools/flow.git")
    says(ours, "PR", "flow itself")
    w.profile("mine", "github.com/by-dev-tools/*")
    says(ours, "PR", "flow itself")
    w.git(ours, "remote", "add", "private", "/srv/git/flow.git")
    says(ours, "ASK", "surely covers /srv/git/flow.git")
    w.profile("other", "github.com/acmepay/b*")
    says(bare, "ASK", "more than one profile")
    lone = w.tmp / "lone"                                                            # a flow without its lookup can't tell, which is a no
    (lone / "scripts").mkdir(parents=True)
    (lone / ".claude-plugin").mkdir()
    (lone / "scripts/sanitize_tokens.py").write_bytes(TOOL.read_bytes())
    (lone / ".claude-plugin/plugin.json").write_bytes((FLOW / ".claude-plugin/plugin.json").read_bytes())
    rc, out = w.run(home, sys.executable, lone / "scripts/sanitize_tokens.py", "where")
    check("where/no-lookup-is-no-yes", rc == 2 and "NOT CHECKED" in out, (rc, out))


def test_the_pull_request(tmp):
    """`pr-body.py`, in a clone with the guard."""
    s = Ship(tmp)
    title = "Say what a refused push means"
    check("without-a-guard-any-name-passes", s.say("body", title="As LedgerWeb does it")[0] == 0)

    def git(*args, stdin=None):
        return subprocess.run(["git", *map(str, args)], cwd=str(s.at), input=stdin, capture_output=True, text=True, env=s.env, check=True).stdout

    base = git("mktree", stdin="".join(f"100644 blob {git('hash-object', '-w', f).strip()}\t{f.name}\n" for f in SEED)).strip()
    kept = s.at / ".git/flow-guard"
    kept.mkdir()
    git("config", "core.hooksPath", kept)
    (kept / "sanitize_tokens.py").write_bytes(TOOL.read_bytes())
    owner = Ship.REPO.split("github.com/")[1]
    (kept / "names.json").write_text(json.dumps({"names": ["LedgerWeb"], "flow": owner, "base": base}))
    rc, out = s.say("body", title=title)
    check("a-clean-pull-request-passes", rc == 0 and "Exports open offline" in out, (rc, out))
    clean, named = s.detail.read_text(encoding="utf-8"), "## Summary\n\nledger web opens offline.\n"
    for name, sees, text, change in (("title", "the title", clean, {"title": "As LedgerWeb does it"}), ("text", "the text", named, {"title": title}),
                                     ("no-title", "title", clean, {"title": None}),
                                     ("an-address", "email address", "## Summary\n\nAsk jo@example.com.\n", {"title": title})):
        s.detail.write_text(text, encoding="utf-8")
        rc, out = s.say("body", **change)
        check(f"pull-request-refuses/{name}", rc != 0 and sees in out and "## Summary" not in out, (rc, out))
    git("config", "core.hooksPath", ".husky")
    s.detail.write_text(named, encoding="utf-8")
    rc, out = s.say("body", title=title)
    check("pull-request-refuses/when-the-hooks-setting-moved", rc != 0 and "LedgerWeb" in out and "## Summary" not in out, (rc, out))
    git("config", "core.hooksPath", kept)
    s.detail.write_text(clean, encoding="utf-8")
    (kept / "names.json").write_text("{")
    rc, out = s.say("body", title=title)
    kept.rename(s.at / ".git/gone")
    check("pull-request-refuses/the-guard-is-gone", s.say("body", title=title)[0] != 0)
    check("pull-request-fails-closed", rc != 0 and "NOT CHECKED" in out and "## Summary" not in out, (rc, out))


def question_faults(text):
    """What is wrong with how the retro asks. Every "never" stands beside the thing it protects."""
    seven, six, flat = section(text, "## 7."), section(text, "## 6."), " ".join(section(text, "## 7.").split())
    block = "".join(re.findall(r"```sh\n(.*?)```", seven, re.S))
    rules = {
        "the question is asked": f"> {QUESTION}" in seven,
        "at the end of the hand-off": "End with §7's question" in " ".join(six.split()) and "as the last line of the hand-off" in flat,
        "once": "Ask it once, for the whole group, never per PR" in flat and not re.search(r"for (each|every) PR", flat),
        "no answer is a no": "No answer is a no: don't ask again, and save nothing for later" in flat,
        "a yes becomes one PR through ship": "**Make one short PR against flow.**" in flat and "Open the PR with `/flow:ship`" in flat,
        "with the title that was checked": 'which sends `gh` the title it checked' in flat,
        "and never merges": "Never merge it." in flat and not re.search(r"gh pr merge|(?<!Never )(?i:merge it)\b", text),
        "the brief is checked before the clone": 'checkout "$D/flow" --brief "$D/brief.md"' in block,
        "the builder gets the brief and nothing else": "Give it the path to the brief and the clone, and nothing else from this conversation" in flat,
        "the person sees the brief": "the PR link with the brief under it" in flat,
        "the check stays on": "Never pass `--no-verify`, and never turn the hook off" in flat,
        "only the person lets a word through": "use it only when the person says that word is fine" in flat,
        "where it goes comes first": -1 < seven.find('sanitize_tokens.py" where') < seven.find("### On the profile's page") < seven.find("### A pull request against flow"),
        "at work it stays on the page": "the lesson stays on the profile's page, below, and there is no PR" in flat and "In doubt, it stays." in flat,
        "flow asks when it can't be certain": "flow can't be certain whose project this is. Give the reason and ask" in flat and "Never decide it yourself" in flat
                                              and "**`PR`:** this is flow itself." in flat,
        "one heading, by the rule": 'under one heading, `## Adjustments`, by the rule in `documentation` § "Consolidate before you add"' in flat
                                    and "sharpen a line that is there before you add one" in flat and "`## Adjustments` on a profile's page" in DOCS,
        "a bug is a known issue with a way round it": "- Known issue: <what goes wrong>. Until it's fixed: <the workaround>." in flat,
        "a line that wasn't saved is said": "give them the line to paste and say it isn't saved" in flat,
        "they can send it later": "now or at a later retro, make the PR, with their words as the allowance" in flat and "with that line as the allowance" in flat
                                    and "never on a command line, and put its path in `SAID`" in flat and '--upstream "$SAID"' in block,
        "a low rate is put to them once": "When it recommends cutting back, that is §7's recommendation, unless they already said to keep it" in " ".join(six.split()),
        "the second looks are counted": 'review.py" looks' in six and "put what it prints in the detail block" in six and 'report "not counted", never "none"' in " ".join(six.split()),
    }
    return [k for k, ok in rules.items() if not ok]


def consolidation_faults(docs, retro, loop):
    rule, flat = section(docs, "## Consolidate before you add"), " ".join(section(retro, "## 3.").split())
    order = [rule.find(f"**{w}") for w in ("Apply it", "Broaden it", "Replace it", "Add an entry")]
    rules = {
        "apply, broaden, replace, and only then add": -1 < order[0] < order[1] < order[2] < order[3],
        "an added rule says why": "Say why in the entry" in rule,
        "a deletion needs a yes": "needs the person's yes" in rule and "**The person approves every deletion.**" in flat,
        "the retro uses the rule": 'by the rule in `documentation` § "Consolidate before you add"' in flat,
        "the retro prunes": "Propose them in the hand-off" in flat,
        "a deferred item is raised, not absorbed": "raise any that names a file you touched. Don't widen the change for one without a yes" in docs,
        "the loop looks for deferred items": "look for deferred items that name a file you touched (`documentation` § \"Follow-ups that wait for a file\")" in loop,
    }
    return [k for k, ok in rules.items() if not ok]


def test_the_words():
    check("the-question", not question_faults(RETRO), question_faults(RETRO))
    check("the-rule", not consolidation_faults(DOCS, RETRO, LOOP), consolidation_faults(DOCS, RETRO, LOOP))
    seven = "\n## 7." + section(RETRO, "## 7.")
    for old, new, fault in (
        (f"> {QUESTION}", "> Done.", "the question is asked"), (seven, "", "the question is asked"),
        ("Ask it once, for the whole group, never per PR", "Ask it for each PR", "once"), ("End with §7's question", "Stop", "at the end of the hand-off"),
        ("Never merge it.", "Merge it.", "and never merges"), ("Never merge it.", "Never merge it. Run `gh pr merge`.", "and never merges"),
        ("save nothing for later", "save it for later", "no answer is a no"), ("Open the PR with `/flow:ship`", "Open the PR", "a yes becomes one PR through ship"),
        (' --brief "$D/brief.md"', "", "the brief is checked before the clone"),
        ("nothing else from this conversation", "this conversation", "the builder gets the brief and nothing else"),
        ("the title it checked", "a title", "with the title that was checked"),
        ("the PR link with the brief under it", "the PR link", "the person sees the brief"),
        ('sanitize_tokens.py" where', 'sanitize_tokens.py" pr', "where it goes comes first"), ("and there is no PR", "beside a PR", "at work it stays on the page"),
        ("Give the reason and ask", "Pick", "flow asks when it can't be certain"), ("this is flow itself.", "a public project.", "flow asks when it can't be certain"),
        ("Never decide it yourself", "Decide it yourself", "flow asks when it can't be certain"), ("under one heading, `## Adjustments`", "at the end", "one heading, by the rule"),
        ("sharpen a line that is there before you add one", "add a line", "one heading, by the rule"), ("Until it's fixed: <the workaround>.", "", "a bug is a known issue with a way round it"),
        ("and say it isn't saved", "", "a line that wasn't saved is said"), ("now or at a later retro", "now", "they can send it later"),
        ('review.py" looks', 'review.py" tests', "the second looks are counted"), ("put what it prints in the detail block", "read it", "the second looks are counted"),
        ("that is §7's recommendation, unless they already said to keep it", "say so", "a low rate is put to them once"), ("never on a\n   command line", "on the command line", "they can send it later"), (' --upstream "$SAID"', "", "they can send it later"),
        ("Never pass `--no-verify`", "Pass `--no-verify`", "the check stays on"), ("use it only\n   when the person says", "use it when", "only the person lets a word through"),
    ):
        bad = RETRO.replace(old, new)
        check(f"question-rule-can-fail/{fault}/{new[:20]!r}", old in RETRO and fault in question_faults(bad), question_faults(bad))
    for old, new, fault in (
        ("**Apply it", "**Add it", "apply, broaden, replace, and only then add"), ("Say why in the entry", "Write it", "an added rule says why"),
        ("**The person approves every deletion.**", "", "a deletion needs a yes"), ("by the rule in `documentation`", "beside `documentation`", "the retro uses the rule"),
        ("raise any that names", "act on any that names", "a deferred item is raised, not absorbed"),
        ("look for deferred items", "forget deferred items", "the loop looks for deferred items"),
        ("Propose them in", "Delete them, then say so in", "the retro prunes"),
    ):
        check(f"consolidation-rule-can-fail/{fault}", old in DOCS + RETRO + LOOP and fault in consolidation_faults(*(t.replace(old, new) for t in (DOCS, RETRO, LOOP))))


FILES = ("skills/contribute", "skills/log-disagreement", "skills/exploration", "tools/memory", "DISAGREE.md", "lib/arg_placeholders.py",
         "scripts/harvest_lesson.py", "scripts/contribution_store.py", "scripts/log_disagreement.py")
GONE = tuple(f.replace("scripts/", "") for f in FILES) + ("flow:contribute", "flow:log-disagreement", "flow:exploration", "lesson-manifest", "pushback will be logged", "memoryHardCap",
                                                          "flowRepoPath", "contributionsQueuePath", "lastHarvestedPath", "contributionThreshold")
# What records the past, or what someone wrote before this. The roadmap is a backlog: a history entry's `Closes` line ends an item.
PAST = ("dev-docs/history/", "dev-docs/feedback/", "dev-docs/plan", "dev-docs/handoffs/", "dev-docs/research/", "dev-docs/roadmap.md",
        "dev-docs/contributions-rescue/", ".flow-lessons/", "changelog/", "CHANGELOG.md", "research/2026-08-22-", "tools/coverage-recall/runs/",
        "tools/rule-activation/", "plugins/flow/evals/run_retro_question_evals.py")


def test_after_the_merge(tmp):
    """A finished feature leaves the person's list, in the words the retro gives, also where no merge can take it off."""
    want = "set the `Next:` line to `Next: merged in #<number>`"
    check("the-retro-takes-it-off-the-list", want in RETRO and want.split("`")[3].startswith("Next: merged in #"), want)
    docs = Path(tmp) / "docs"
    (docs / "plan").mkdir(parents=True)
    git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q")
    for line, waits in (("waiting for Sam: approve the plan", True), ("merged in #7", False)):
        (docs / "plan/feat-a.md").write_text(f"# a\n\nBranch: feat/a\nNext: {line}\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(FLOW / "skills/flow/lib/ask.py"), "waiting", "--all", "--docs-dir", str(docs)], cwd=tmp, capture_output=True, text=True)
        check(f"on-their-list/{line}", p.returncode == 0 and ("approve the plan" in p.stdout) == waits, p.stdout + p.stderr)
    orchestrate = " ".join((FLOW / "skills/orchestrate/SKILL.md").read_text(encoding="utf-8").split())
    check("an-orchestrator-finds-finished-items-without-a-history", "When the profile says history is not kept, that line is in the feature records" in orchestrate)
    mine, here = section(DOCS, "## Recorded rejections"), section((REPO / ".claude/rules/documentation.md").read_text(encoding="utf-8"), "## Recorded rejections")
    paragraph = next((p for p in here.split("\n\n") if "out of reach" in p), "")
    check("both-copies-say-to-look-again", len(paragraph) > 100 and paragraph.strip() in mine, (paragraph, mine))


def test_nothing_is_left():
    p = subprocess.run(["git", "grep", "--untracked", "-nIF", *(x for g in GONE for x in ("-e", g))], cwd=str(REPO), capture_output=True, text=True)
    hits = p.stdout.splitlines()
    for g in GONE:
        check(f"the-search-can-find/{g}", any(g in h for h in hits), "found nowhere, not even in history: is the search right?")
    left = [h[:160] for h in hits if not h.startswith(PAST)]
    check("nothing-points-at-what-is-gone", not left, left)
    for f in FILES:
        check(f"gone/{f}", not (FLOW / f).exists())


def main():
    for test in (test_the_brief, test_the_pushes, test_fails_closed, test_flow_itself, test_where_a_lesson_goes):
        with tempfile.TemporaryDirectory() as tmp:
            test(World(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        test_the_pull_request(tmp)
    test_the_words()
    with tempfile.TemporaryDirectory() as tmp:
        test_after_the_merge(tmp)
    test_nothing_is_left()
    for f in failures:
        print("FAIL", f)
    print(f"{len(checks) - len(failures)}/{len(checks)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
