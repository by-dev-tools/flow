#!/usr/bin/env python3
"""Shared helpers for eval harnesses that need to extract and execute a SKILL.md's
fenced shell blocks (as opposed to grepping its prose). One home, like
every other shared predicate here (`skill-composition-lint.py`, `slot_count_scan.py`).

Also home to the fixture builders: `git_repo()` / `commit()` for throwaway repos, and
`installed_registry()` for the host's `installed_plugins.json` shape (hoisted here because
that shape is host-private state with no stability contract and two harnesses stage it). Those are the
HOIST TARGET for a debt this repo has recorded rather than paid: five eval harnesses each
define their own temp-git-repo helper (`run_coverage_source_mode_evals.py` added the fifth
and said so in its PR rather than quietly fanning out a sixth). Deleting those five copies
touches four harnesses outside any one PR's scope, so the copies stay for now -- but new
harnesses import from here, so the eventual hoist is a deletion instead of a rewrite.

Stdlib only.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess


def file_id(path):
    """Which version of a prompt a live run was recorded on."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def rest_from(text, heading_substr):
    """Slice `text` from `heading_substr` onward, or None if absent."""
    idx = text.find(heading_substr)
    return None if idx == -1 else text[idx:]


def fenced_block(text, heading_substr):
    """The first ```sh fenced block after `heading_substr` — the executable shell,
    not the surrounding prose. Used to actually RUN a doctor check rather than grep
    its text (a check whose text merely mentions the right thing is not the same as
    a check that DOES the right thing)."""
    rest = rest_from(text, heading_substr)
    if rest is None:
        return None
    m = re.search(r"```sh\n(.*?)\n```", rest, re.DOTALL)
    return m.group(1) if m else None


def record_block(ship):
    """/flow:ship Step 7a.5's second shell block, the one that asks the feature record. The first asks the review
    stage, and run_review_evals.py runs both."""
    rest = rest_from(ship, "### 7a.5.")
    return next(b for b in re.findall(r"```sh\n(.*?)\n```", rest, re.DOTALL) if "record.py" in b)


# The host's BANG-span shape (`!` + backtick ... backtick), as distinct from a ```sh fence.
# Five harnesses had independently spelled this; four agreed and one (added by CV1) did not --
# a looser non-greedy form that needed a content filter where the anchored form indexes
# directly. The divergence is the hazard: add one inline bang-span to a SKILL.md and you get
# one hard failure, one harness silently testing the WRONG block, and one still correct.
#
# NOTE the host cannot nest these: its own span regex is `[^`+]`-shaped, so a span ends at the
# first backtick inside it. `run_arg_safety_evals.py::test_no_backtick_in_bang_span` enforces
# that across every shipped skill; this function only finds the spans.
def bang_blocks(text):
    """Every `!`-span body in `text`, outermost-first, in document order."""
    return re.findall(r"^!`\n(.*?)^`$", text, re.MULTILINE | re.DOTALL)


def git(cwd, *args, check=True):
    """Run git in `cwd`, isolated from the machine's git config. Returns stdout, and RAISES on
    failure: a scaffold that half-built its repo makes the assertions about it meaningless.
    `check=False` returns the CompletedProcess instead, for a test whose subject is the exit code."""
    p = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
         "-c", "init.defaultBranch=main", "-C", str(cwd), *args], capture_output=True, text=True,
        env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})
    if not check:
        return p
    if p.returncode:
        raise RuntimeError(f"git {args}: {p.stderr}")
    return p.stdout.strip()


def git_repo(path, files, branch="main"):
    """A throwaway git repo with one commit. Returns `path`."""
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=path, capture_output=True)
    return commit(path, files, "init")


def commit(path, files, message):
    """Write `files` into `path` and commit them; a body of None deletes the file. Returns `path`.

    Separate from `git_repo` because a single-commit repo cannot exercise anything that
    depends on commit ORDER -- and the ordering of plan edits against source edits is
    exactly what `change-inventory.py`'s POST-PLAN tier is computed from. A helper that
    can only build one commit forces a harness to either shell out by hand or skip the
    case, and skipping it is how the tier would have shipped unmeasured.
    """
    for rel, body in files.items():
        f = path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if body is None:
            f.unlink()
        else:
            f.write_text(body, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=path, capture_output=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", message], cwd=path, capture_output=True)
    return path

def installed_registry(version, install_path="/nonexistent", *, scope="user"):
    """A fake `installed_plugins.json` payload, in the host's shape.

    Hoisted here because that shape is HOST-PRIVATE state with no stability contract
    (`"version": 2` today) and two harnesses now stage it. Two spellings means a host
    change updates one and leaves the other testing the retired shape while printing
    PASS -- the fan-out class, on the one structure flow cannot control.
    """
    return {"version": 2, "plugins": {"flow@flow": [
        {"scope": scope, "installPath": str(install_path), "version": version,
         "gitCommitSha": "abcdef1234567890"}]}}

