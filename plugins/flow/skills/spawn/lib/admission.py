#!/usr/bin/env python3
"""May this worker be dispatched? Two checks: the worker cap, and file overlap with open PRs.

    admission.py --globs-file <owned globs, one per line> [--workers <count running now>]

Exit 0 = admitted, 1 = REFUSED, 2 = usage. Each check prints its own line, and a check that could
not run prints "not verified" rather than passing in silence: the dispatch goes ahead, and the
report has to say so.

  cap      Workers share one usage budget and one human reviewer, so a fourth slows the other three.
  overlap  A new worker whose files an open PR already changes will conflict with it at merge.
           A file a PR ADDS under a one-file-per-entry docs directory is exempt: every PR adds its
           own, and two dated names do not collide.

It sees open PRs only. A running worker that has not opened its PR yet is invisible here; compare
its brief's owned globs by hand.

Deletion criterion (FB-0088): delete both checks if the host enforces concurrency and file overlap
itself.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from sensitive_paths import _normalize, expand_globs, is_unreadable_glob  # noqa: E402

CAP = 3
PR_LIMIT = 100
FILES_LIMIT = 3000        # GitHub returns no more than this per PR
# The `new-file` rows of `/flow:ship`'s write table; run_two_pr_evals.py checks they agree.
ENTRY_DOC_SLOTS = ("historyPath", "feedbackPath", "changelogPath")


class CannotLook(Exception):
    """The answer is unknown. Never treated as "no overlap"."""


def _gh(*args: str) -> str:
    try:
        p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CannotLook(f"gh could not run ({type(exc).__name__})") from exc
    if p.returncode:
        raise CannotLook(f"`gh {' '.join(args[:2])}` failed: "
                         f"{(p.stderr.strip().splitlines() or ['no message'])[0][:160]}")
    return p.stdout


def _changed(number: int) -> list[tuple[str, str]]:
    """(status, path) for every file a PR touches. A rename counts at both ends."""
    rows = [json.loads(line) for line in _gh(
        "api", f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100", "--paginate",
        "--jq", ".[] | [.status, .filename, .previous_filename // empty]").split("\n") if line]
    if len(rows) >= FILES_LIMIT:
        raise CannotLook(f"#{number} changes {FILES_LIMIT} files or more, and GitHub lists no more")
    return [(r[0], _normalize(p)) for r in rows for p in r[1:]]


def _entry_dirs() -> tuple[str, ...]:
    try:
        cfg = json.loads(Path("flow.config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    paths = [cfg.get(s) for s in ENTRY_DOC_SLOTS] if isinstance(cfg, dict) else []
    return tuple(_normalize(p).rstrip("/") + "/" for p in paths
                 if isinstance(p, str) and Path(p).is_dir())


def overlaps(globs: list[str]) -> list[tuple[int, list[str]]]:
    prs = [p["number"] for p in json.loads(_gh(
        "pr", "list", "--state", "open", "--limit", str(PR_LIMIT), "--json", "number"))]
    if len(prs) >= PR_LIMIT:
        raise CannotLook(f"{PR_LIMIT} or more PRs are open, so the list may be cut short")
    dirs = _entry_dirs()
    with ThreadPoolExecutor(max_workers=4) as pool:
        changed = list(pool.map(_changed, prs))
    out = []
    for number, files in zip(prs, changed):
        paths = [p for status, p in files if not (status == "added" and p.startswith(dirs))]
        hits = expand_globs(globs, paths)[0]
        if hits:
            out.append((number, hits))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--globs-file", required=True)
    ap.add_argument("--workers", type=int, default=None,
                    help="workers running now, not counting the seat; omit when unknown")
    a = ap.parse_args(argv)
    refused, unverified = [], []

    if a.workers is None or a.workers < 0:
        unverified.append("cap")
        print(f"[spawn-admission] cap: ⚠️ not verified — no worker count was given (limit {CAP})")
    elif a.workers >= CAP:
        refused.append("cap")
        print(f"[spawn-admission] cap: REFUSED — {a.workers} workers are running and the limit is "
              f"{CAP}; wait for one to finish")
    else:
        print(f"[spawn-admission] cap: OK — {a.workers} of {CAP} running")

    try:
        try:
            lines = Path(a.globs_file).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            raise CannotLook(f"{a.globs_file} could not be read") from exc
        globs = [g.strip() for g in lines if g.strip()]
        if not globs:
            raise CannotLook("this worker declares no files")
        found = overlaps(globs)
        odd = [g for g in globs if is_unreadable_glob(g)]
        if odd and not found:
            raise CannotLook(f"{json.dumps(odd[0])[:160]} can't be read as one glob; write one per "
                             "line, with no braces, commas, spaces, quotes, '!' or '..'")
    except (CannotLook, ValueError, KeyError, IndexError, TypeError) as exc:
        unverified.append("overlap")
        why = exc if isinstance(exc, CannotLook) else "gh returned something unexpected"
        print(f"[spawn-admission] overlap: ⚠️ not verified — {why}")
    else:
        if found:
            refused.append("overlap")
        else:
            print("[spawn-admission] overlap: OK — no open PR changes this worker's files")
        for number, hits in found:
            more = f" and {len(hits) - 5} more" if len(hits) > 5 else ""
            # Quoted: a PR author picks these names, and a newline in one could forge a verdict line.
            names = ", ".join(json.dumps(h)[:160] for h in hits[:5])
            print(f"[spawn-admission] overlap: REFUSED — #{number} already changes "
                  f"{names}{more}; wait for it to merge, or narrow the globs")

    if refused:
        print(f"[spawn-admission] REFUSED: {', '.join(refused)}")
    elif unverified:
        print(f"[spawn-admission] ADMITTED, NOT VERIFIED: {', '.join(unverified)}. "
              "Say so in the dispatch report.")
    else:
        print("[spawn-admission] ADMITTED")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
