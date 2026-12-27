#!/usr/bin/env python3
"""The safety baseline: each deny rule blocks what it names and not its neighbour, this repo carries them all,
and doctor's offer writes only to the user's own settings.

`blocks()` follows Claude Code's documented matching (permissions docs, "Wildcard patterns", "Compound
commands"). It is checked against the docs' own examples first, so a matcher that never matches can't pass.
"""
from __future__ import annotations

import fnmatch
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from arg_placeholders import BANG_SPAN
from eval_utils import git

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
LIB = PLUGIN / "lib" / "safety_baseline.py"
_spec = importlib.util.spec_from_file_location("safety_baseline", LIB)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

fails, total = [], 0


def check(ok, label, detail=""):
    global total
    total += 1
    if not ok:
        fails.append(f"{label} {detail}".strip())


def blocks(rule, call):
    tool, pattern = re.fullmatch(r"(\w+)\((.*)\)", rule).groups()
    want, arg = call
    if tool != want:
        return False
    if tool == "Read":                       # a bare name matches at any depth
        return fnmatch.fnmatchcase(os.path.basename(arg), pattern)
    rx = ".*".join(re.escape(p) for p in pattern.split("*"))
    if pattern.endswith(" *") and pattern.count("*") == 1:
        rx = re.escape(pattern[:-2]) + r"(?: .*)?"
    return any(re.fullmatch(rx, part.strip(), re.S) for part in re.split(r"&&|\|\||[;|&\n]", arg))


def hits(rules, call):
    return [r for r in rules if blocks(r, call)]


def test_matcher_against_the_docs():
    for rule, cmd, want in (
            ("Bash(npm run build)", "npm run build --watch", False), ("Bash(npm run *)", "npm run", True),
            ("Bash(git log * main)", "git log --oneline main", True), ("Bash(git log * main)", "git log main", False),
            ("Bash(ls *)", "lsof", False), ("Bash(* --help *)", "npm --help", False),
            ("Bash(git clean *)", "cd /tmp && git clean -f", True), ("Bash(git push *)", "git -C . push", False)):
        check(blocks(rule, ("Bash", cmd)) is want, f"docs example: {rule} on {cmd!r} should be {want}")


BLOCKED = {
    "Bash(git push --force *)": "git push --force",
    "Bash(git push * --force)": "git push origin main --force",
    "Bash(git push * --force *)": "git push origin --force main",
    "Bash(git push -f *)": "git push -f origin main",
    "Bash(git push * -f)": "git push origin main -f",
    "Bash(git push * -f *)": "git push origin -f main",
    "Bash(git push -uf *)": "git push -uf origin main",
    "Bash(git push -fu *)": "git push -fu origin main",
    "Bash(git push --mirror *)": "git push --mirror origin",
    "Bash(git push +*)": "git push +main",
    "Bash(git push * +*)": "git fetch && git push origin +main",
    "Bash(git reset --hard *)": "git reset --hard origin/main",
    "Bash(git reset * --hard)": "git reset HEAD~1 --hard",
    "Bash(git reset * --hard *)": "git reset -q --hard HEAD~1",
    "Bash(gh pr merge *)": "cd app && gh pr merge 7 --squash",
    "Bash(gh pr -* merge)": "gh pr -R acme/app merge",
    "Bash(gh pr -* merge *)": "gh pr -R acme/app merge 7",
    "Bash(gh -* pr merge*)": "gh -R acme/app pr merge 7",
    "Bash(gh stack merge *)": "gh stack merge",
    "Bash(gh -* stack merge*)": "gh -R acme/app stack merge",
    "Bash(gh api *repos/*/merges*)": "gh api -X POST repos/acme/app/merges -f base=main -f head=x",
    "Bash(gh api *mergeBranch*)": "gh api graphql -f query='mutation{mergeBranch(input:{base:\"main\"}){clientMutationId}}'",
    "Bash(gh api *pulls/*/merge*)": "gh api -X PUT repos/acme/app/pulls/7/merge",
    "Bash(gh api *mergePullRequest*)": "gh api graphql -f query='mutation{mergePullRequest(input:{pullRequestId:\"x\"}){clientMutationId}}'",
    "Bash(gh api *enqueuePullRequest*)": "gh api graphql -f query='mutation{enqueuePullRequest(input:{pullRequestId:\"x\"}){clientMutationId}}'",
    "Bash(gh api *enablePullRequestAutoMerge*)": "gh api graphql -f query='mutation{enablePullRequestAutoMerge(input:{pullRequestId:\"x\"}){clientMutationId}}'",
    "Read(.env)": "app/.env", "Read(.env.local)": ".env.local", "Read(.env.*.local)": ".env.test.local",
    "Read(.env.development)": ".env.development", "Read(.env.staging)": ".env.staging",
    "Read(.env.production)": ".env.production",
}
ALLOWED = [("Bash", c) for c in (
    "git push", "git push -u origin my-force-branch", "git push --force-with-lease origin x",
    "git push origin x --force-with-lease", "git push --follow-tags", "git reset --soft HEAD~1",
    "git reset HEAD a.py", "git commit -m 'deny git push --force'", "gh pr view 7 --json mergeStateStatus", "gh pr list --state merged", "gh pr checks 7", "gh -R acme/app pr view 7", "gh --repo acme/app pr list", "gh pr create --title 'merge it'",
    "gh api repos/acme/app/pulls/7", "gh api graphql -f query='{repository(owner:\"a\",name:\"b\"){mergeQueue{entries{totalCount}}}}'", "python3 ship.py merge", "python3 ship.py merge 7", "git merge origin/main",
    "git add -f x && git push",
)] + [("Read", f) for f in (".env.example", ".env.test", "env.py", "src/environment.ts")]


def test_every_rule_blocks_its_case():
    repo = json.loads((REPO / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    check(set(BLOCKED) == set(base.DENY), "every deny rule needs a planted case", set(BLOCKED) ^ set(base.DENY))
    check(set(base.DENY) <= set(repo), "this repo's settings carry every rule", set(base.DENY) - set(repo))
    for rule, arg in BLOCKED.items():
        call = (rule.split("(")[0], arg)
        check(hits(base.DENY, call) == [rule], f"{rule}, and only it, must block {arg!r}", hits(base.DENY, call))
    for cmd in ("gh --repo=acme/app pr merge 7 --squash", "gh --repo acme/app pr merge", "gh pr merge"):
        check(hits(base.DENY, ("Bash", cmd)) != [], f"{cmd!r} must be blocked")
    for call in ALLOWED:
        check(hits(repo, call) == [], f"{call} must stay allowed", hits(repo, call))


def cli(home, *args, cwd=None, **env):
    keep = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    p = subprocess.run([sys.executable, str(LIB), *args], capture_output=True, text=True, cwd=cwd or home,
                       env={**keep, "HOME": str(home), **env})
    return p.returncode, p.stdout + p.stderr


def test_offer_writes_only_to_user_scope():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        home, repo = t / "home", t / "work"
        home.mkdir()
        git(t, "init", "-q", "work")
        git(repo, "remote", "add", "origin", "https://github.com/acme/app.git")
        skill = home / ".claude/skills/flow-profile-acme/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: flow-profile-acme\n---\nmatch: github.com/acme/*\npage: https://x.test/p\n")
        found = subprocess.run([sys.executable, str(PLUGIN / "lib/profile.py"), "find"], cwd=repo, text=True,
                               capture_output=True, env={**os.environ, "HOME": str(home), "CLAUDE_CONFIG_DIR": ""})
        check("PROFILE acme" in found.stdout, "the fixture repo must really be under a profile", found.stdout)
        settings = home / ".claude/settings.json"
        rc, out = cli(home, "check", cwd=repo)
        check(rc == 0 and f"{len(base.DENY) + 1} of {len(base.DENY) + 1} rules missing" in out and not settings.exists(), "check reports, and writes nothing", out)
        mine = {"model": "x", "permissions": {"allow": ["Bash(ls *)"], "deny": ["Bash(rm *)", base.DENY[0]]},
                "autoMode": {"environment": ["$defaults", "é"]}}
        settings.write_text(json.dumps(mine, ensure_ascii=False), encoding="utf-8")
        settings.chmod(0o600)
        rc, out = cli(home, "apply", cwd=repo)
        got = json.loads(settings.read_text(encoding="utf-8"))
        check(rc == 0 and "[PASS]" in out, "apply says it worked", out)
        check(got["model"] == "x" and got["permissions"]["allow"] == ["Bash(ls *)"]
              and got["autoMode"]["environment"] == ["$defaults", "é"], "what was there stays", got)
        check(got["permissions"]["deny"][0] == "Bash(rm *)"
              and sorted(got["permissions"]["deny"][1:]) == sorted(base.DENY), "each deny rule is there once", got)
        check(got["autoMode"]["soft_deny"] == ["$defaults", base.AUTO],
              "the auto-mode rule sits beside Claude Code's own", got["autoMode"])
        check(settings.stat().st_mode & 0o777 == 0o600, "the file keeps its permissions")
        before = settings.read_bytes()
        cli(home, "apply", cwd=repo)
        check(settings.read_bytes() == before, "applying twice changes nothing")
        check("[PASS]" in cli(home, "check", cwd=repo)[1], "check passes once it is applied")
        check(git(repo, "status", "--porcelain") == "", "the work repo stays clean")

        got["autoMode"]["soft_deny"] = ["mine only"]
        settings.write_text(json.dumps(got))
        cli(home, "apply", cwd=repo)
        check(json.loads(settings.read_text())["autoMode"]["soft_deny"] == ["mine only", base.AUTO],
              "a user who dropped $defaults on purpose doesn't get them back")
        for bad in ("{ nope", "[]", '{"permissions": []}', '{"permissions": {"deny": "x"}}', '{"autoMode": 1}'):
            settings.write_text(bad)
            rc, out = cli(home, "apply", cwd=repo)
            check(rc == 2 and settings.read_text() == bad and "nothing was changed" in out, f"refuses {bad!r}", out)
            check("UNCHECKED" in cli(home, "check", cwd=repo)[1], f"check can't tell on {bad!r}")
        rc, out = cli(home, "apply", cwd=repo, CLAUDE_CONFIG_DIR=str(repo / ".claude"))
        check(rc == 2 and git(repo, "status", "--porcelain") == "", "refuses a settings file inside the repo", out)
        real = t / "dotfiles.json"
        real.write_text("{}")
        settings.unlink()
        settings.symlink_to(real)
        cli(home, "apply", cwd=repo)
        check(settings.is_symlink() and "permissions" in json.loads(real.read_text()), "writes through a symlink")


def test_doctor_asks_first():
    doctor = (PLUGIN / "skills/doctor/SKILL.md").read_text(encoding="utf-8")
    part = doctor[doctor.index("**Check 1.6"):doctor.index("### Section 2")]
    shell = BANG_SPAN.search(part).group(1)
    check("safety_baseline.py" in shell and " check" in shell, "doctor runs the check")
    check("apply" not in shell, "what doctor runs never applies by itself")
    ask = " ".join(part[part.index('"Add '):part.index("I suggest yes")].split())
    check("flow's own safety rules (`lib/safety_baseline.py`)" in ask, "the question says whose rules they are", ask)
    check(all(w in ask for w in ("force-pushing", "git reset --hard", ".env", "weakening tests")), "it lists what they block", ask)
    check("global settings, `<path>`" in ask and "every project on this machine" in ask, "it says they are global", ask)
    check("`apply` command" in part and "Only on a yes" in part, "doctor offers, and waits for a yes")
    with tempfile.TemporaryDirectory() as t:
        p = subprocess.run(["bash", "-c", shell], cwd=t, capture_output=True, text=True,
                           env={**os.environ, "HOME": t, "CLAUDE_PLUGIN_ROOT": str(PLUGIN), "CLAUDE_CONFIG_DIR": ""})
        check("rules missing" in p.stdout and "safety_baseline.py apply" in p.stdout and not (Path(t) / ".claude").exists(),
              "running it reports, prints the fix, and changes nothing", p.stdout + p.stderr)


for name, fn in list(globals().items()):
    if name.startswith("test_"):
        fn()
for f in fails:
    print(f"FAIL: {f}")
print(f"[safety-baseline] {'FAIL' if fails else 'PASS'}: {total - len(fails)}/{total} checks")
sys.exit(1 if fails else 0)
