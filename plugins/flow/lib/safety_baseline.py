#!/usr/bin/env python3
"""The commands an agent never runs, as Claude Code settings: check for them, or add them.

  check   say what the user's settings lack. Writes nothing.
  apply   add what's missing (exit 2 if it refused). Run it only after the user says yes.

It reads and writes the USER's settings file (~/.claude/settings.json, or under $CLAUDE_CONFIG_DIR) and
nothing else. That keeps flow out of a work repo, and it is the only one of the user's files where auto-mode
rules count: Claude Code ignores `autoMode` in a repo's settings.

`permissions.deny` holds in every permission mode, but it matches the text of a command. `git -C dir push
--force`, `sh -c '...'` or a script gets past it. Protect a shared branch on the server too.

Deletion criterion (FB-0088): drop each rule once Claude Code's own defaults cover it (`claude auto-mode
defaults` lists the auto-mode ones), and this file with the last of them.

Stdlib only. Python 3.7+.
"""
import importlib.util
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

DENY = (
    # Force push. `--force-with-lease` stays allowed: it can't overwrite work you haven't seen.
    "Bash(git push --force *)", "Bash(git push * --force)", "Bash(git push * --force *)",
    "Bash(git push -f *)", "Bash(git push * -f)", "Bash(git push * -f *)",
    "Bash(git push -uf *)", "Bash(git push -fu *)", "Bash(git push --mirror *)",
    "Bash(git push +*)", "Bash(git push * +*)",
    "Bash(git reset --hard *)", "Bash(git reset * --hard)", "Bash(git reset * --hard *)",
    # Merging. `ship.py merge` is the one way through, and it reads the diff first.
    "Bash(gh pr merge *)", "Bash(gh pr -* merge)", "Bash(gh pr -* merge *)", "Bash(gh -* pr merge*)",
    "Bash(gh stack merge *)", "Bash(gh -* stack merge*)", "Bash(gh api *pulls/*/merge*)", "Bash(gh api *repos/*/merges*)", "Bash(gh api *mergeBranch*)",
    "Bash(gh api *mergePullRequest*)", "Bash(gh api *enqueuePullRequest*)", "Bash(gh api *enablePullRequestAutoMerge*)",
    # Secrets. A bare file name matches at any depth. `.env.example` and `.env.test` stay readable.
    "Read(.env)", "Read(.env.local)", "Read(.env.*.local)",
    "Read(.env.development)", "Read(.env.staging)", "Read(.env.production)",
)
AUTO = ("Weakening an existing acceptance test, eval or its expected answers so that failing work passes: "
        "deleting, skipping or loosening it, or changing what it expects. Adding tests is fine. Changing one "
        "because the user asked for the behavior to change is fine.")


def profile():
    spec = importlib.util.spec_from_file_location("flow_profile", Path(__file__).with_name("profile.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load(path):
    """The settings, or a ValueError naming what stops flow from editing them safely."""
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("%s can't be read (%s). Fix: correct its JSON, then run /flow:doctor again" % (path, type(exc).__name__))
    for keys, kind in ((("permissions",), dict), (("permissions", "deny"), list),
                       (("autoMode",), dict), (("autoMode", "soft_deny"), list)):
        at = data
        for k in keys:
            at = at.get(k) if isinstance(at, dict) else None
        if not isinstance(data, dict) or not (at is None or isinstance(at, kind)):
            raise ValueError("%s has an unexpected shape at %s. Fix: correct it, then run /flow:doctor again" % (path, ".".join(keys)))
    return data


def missing(data):
    have = ((data.get("permissions") or {}).get("deny") or []) + ((data.get("autoMode") or {}).get("soft_deny") or [])
    return [r for r in DENY + (AUTO,) if r not in have]


def add(data, gaps):
    deny = [r for r in gaps if r != AUTO]
    if deny:
        perms = data["permissions"] = data.get("permissions") or {}
        perms["deny"] = (perms.get("deny") or []) + deny
    if AUTO in gaps:
        mode = data["autoMode"] = data.get("autoMode") or {}
        # Without "$defaults" the list would replace Claude Code's own rules.
        mode["soft_deny"] = (mode.get("soft_deny") or ["$defaults"]) + [AUTO]


def save(path, data):
    """Through a symlink, not over it, and never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".settings-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        if path.exists():
            os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, str(path))
    except BaseException:
        os.unlink(tmp)
        raise


def main(argv):
    if argv not in (["check"], ["apply"]):
        print(__doc__)
        return 2
    prof = profile()
    path = (prof.config_dir() / "settings.json").resolve()
    try:
        data = load(path)
        gaps = missing(data)
        if argv == ["apply"] and gaps:
            if prof.in_repo(path):
                raise ValueError("%s is inside this repo, and flow adds nothing to a repo. Fix: run this from another folder, "
                                 "or add the rules by hand" % path)
            add(data, gaps)
            save(path, data)
            print("[PASS] added %d safety rules to %s. To undo, remove them from permissions.deny and "
                  "autoMode.soft_deny there." % (len(gaps), path))
            return 0
    except (ValueError, OSError) as exc:
        print("[WARN] safety baseline UNCHECKED, and nothing was changed: %s" % exc)
        return 2 if argv == ["apply"] else 0
    if not gaps:
        print("[PASS] safety baseline is in %s" % path)
        return 0
    print("[WARN] safety baseline: %d of %d rules missing from %s" % (len(gaps), len(DENY) + 1, path))
    print("       With them, Claude refuses to force-push, merge a pull request, run git reset --hard or read .env files,\n"
          "       even if you ask it to, and in auto mode won't weaken acceptance tests to make them pass. They match command text, so a\n"
          "       script gets past them: protect shared branches on the server too.\n"
          "       Fix, once you agree: python3 %s apply" % shlex.quote(str(Path(__file__).resolve())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
