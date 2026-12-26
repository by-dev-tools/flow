#!/usr/bin/env python3
"""Print the file a skill's argument is written to: `arg_path.py <skill-name>`.

A program prints the name so nobody composes it by hand. A wrong name raises no error: the skill that reads the file
finds nothing, falls back to its default input, and reviews something else. The shell in `audit-coverage` and
`review-brief` derives the same name itself, and `evals/run_arg_safety_evals.py` compares the two ways.
"""

import re
import subprocess
import sys
from pathlib import Path


def git(root, *args):
    try:
        p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    except OSError:
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


def slug(branch):
    """The same as `tr -c 'A-Za-z0-9._-' '-'`, which works on bytes: an accented letter becomes two dashes."""
    return re.sub(rb"[^A-Za-z0-9._-]", b"-", branch.encode("utf-8", "surrogatepass")).decode("ascii")


def arg_path(skill, root=None):
    """Named after the branch and commit, so a file left by an earlier run is never picked up (FB-0116)."""
    root = root or git(None, "rev-parse", "--show-toplevel")
    if not root:
        raise RuntimeError("not inside a git repository, and the argument file belongs to one")
    branch = slug(git(root, "branch", "--show-current")) or "nobranch"
    return str(Path(root) / ".flow" / f"{skill}-arg.{branch}.{git(root, 'rev-parse', '--short', 'HEAD') or 'nohead'}.txt")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: arg_path.py <skill-name>")
    try:
        print(arg_path(sys.argv[1]))
    except RuntimeError as exc:
        print(f"[arg-path] {exc}", file=sys.stderr)
        sys.exit(2)
