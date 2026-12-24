#!/usr/bin/env python3
"""
Deterministic engine behind the CI part of `/flow:ship`'s ready/draft decision (roadmap R1 +
`dev-docs/research/2026-10-agentic-graphs.md` R1; FB-0131 corollary 3; FB-0137).

    ci       Map a `gh pr view --json` blob to the CI condition's state.
             Tri-state by construction: passing / failing / PENDING.

THE RULE THE WHOLE FILE EXISTS TO HOLD, stated once:

    "Nothing has failed yet" is NOT "everything passed", and "I could not
    look" is NOT "there was nothing there". Neither is ever `ready`.

That is FB-0121's contract, and it is the entire reason this engine is keyed on
a three-valued per-condition verdict (`PASS` / `FAIL` / `UNDECLARED`) rather
than a boolean. A boolean has nowhere to put "I could not tell", so every
implementation of it eventually puts that case in `True` -- which is precisely
the defect measured on #176: four pushes, six red CI runs, every flow gate
green, the manifest READY, the PR body saying "ready", and GitHub reporting
`BLOCKED`.

WHY THE EXIT CODE IS NOT THE INSTRUMENT (measured, 2026-10-05, gh 2.100.0).

`.claude/rules/general.md` item 4's corollary says to prefer a tool's own exit
code over a grep of its output, and that corollary is right in general. It does
not apply to `gh pr checks`, because that command's exit code is STRICTLY LESS
informative than its structured output -- measured, exit 1 is returned for at
least three unlike worlds:

    a failing check         (#176's shape)
    no checks reported      (#183 -- and it emits no JSON at all, even with --json)
    the PR does not exist   (#99999 -- a GraphQL error)

Collapsing those into one value is how "pending" becomes "passing". So this
engine reads the STRUCTURED rollup, which gh's authors maintain against their
own schema, and uses process failure only to separate "I read it" from "I could
not look". The exit code is still preferred for every OTHER tool in the
pipeline; this is a measured exception, not a licence.

WHY ONE `gh pr view` CALL AND NOT `gh pr checks` (measured).

`gh pr checks --json` fails outright (exit 1, no JSON) when a PR has no checks,
so the no-checks case would arrive as a parse error indistinguishable from a
network failure. `gh pr view --json statusCheckRollup,mergeStateStatus,isDraft`
always yields valid JSON for an existing PR -- an empty rollup is `[]`, which is
a readable fact rather than an error -- and carries `mergeStateStatus` in the
same call, which is GitHub's OWN answer to "would this be blocked".

Whether the rest of the work is ready is `skills/flow/lib/record.py check --for merge`.

Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# The CI condition.
# ---------------------------------------------------------------------------
# gh's rollup carries TWO node types and they do not share field names. Handling
# only `CheckRun` would make every non-Actions CI (CircleCI, Buildkite, any
# commit-status reporter) read as "no checks" -- which, combined with a CLEAN
# merge state, would resolve to "nothing to check, go ahead". That is the
# measured `#183` trap arriving by a second route, so both are mapped.
#
# `CheckRun` is measured (this repo, 6 checks). `StatusContext` field names are
# transcribed from GitHub's documented GraphQL schema and are NOT measured here --
# this repo has no non-Actions CI to produce one. The fixtures exercise this
# mapper's handling of that shape; they cannot and do not prove GitHub emits it.
# Flagged rather than implied, per FB-0131.

# Terminal conclusions that mean "this check is content". NEUTRAL and SKIPPED are
# passes: a skipped required check is GitHub's business, not flow's, and gh's own
# `pr checks` buckets both as non-failing.
_PASSING_CONCLUSIONS = frozenset({"SUCCESS", "NEUTRAL", "SKIPPED"})
# CANCELLED and STALE are deliberately FAILING, not pending: they are terminal
# (nothing further will arrive) and they are not a pass. Calling them pending
# would make the blocking wait hang until timeout on a cancelled run; calling
# them passing is the bug this file exists to prevent.
_FAILING_CONCLUSIONS = frozenset(
    {"FAILURE", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "CANCELLED", "STALE"}
)
_PASSING_STATES = frozenset({"SUCCESS"})
_PENDING_STATES = frozenset({"PENDING", "EXPECTED"})
_FAILING_STATES = frozenset({"FAILURE", "ERROR"})

# Merge states that mean something is wrong with the BRANCH, used only as a cross-check
# on the all-checks-passed path. Three deliberate exclusions, each one a measured or
# reasoned decision rather than an oversight:
#
# `DRAFT` is excluded and must stay excluded: flow drafts PRs, so it is the expected
# state for exactly the PRs this engine is asked about, and it says nothing about checks.
#
# `UNKNOWN` is excluded: GitHub has not finished computing mergeability. Transient, and
# when every reported check has passed an un-computed merge state is no reason to
# withhold ready. It withholds a pass only on the EMPTY-rollup path, where it is handled
# as "could not confirm" (see `ci_condition`).
#
# `BLOCKED` is excluded, and this one was a real bug found by review and REPRODUCED
# before fixing. GitHub returns `BLOCKED` both when a required CHECK is missing and when
# a required REVIEW has not been given, and the enum cannot distinguish them. The second
# is the ordinary state of every freshly opened PR in a branch-protected repo — i.e.
# precisely the state at the moment ship 7a.7 runs. Including it meant a PR with every
# check green was reported `ci-unknown` and drafted because a human had not reviewed it
# yet, in exactly the repos whose CI discipline is strictest. A pending review is not a
# CI failure, and drafting a PR for not-yet-being-reviewed inverts what the PR is for.
# This does NOT weaken the #176 regression: that shape carries a FAILING check, so
# `failing` wins the precedence ladder and this cross-check is never reached (asserted).
_BLOCKING_MERGE_STATES = frozenset({"DIRTY", "BEHIND"})
_MERGE_STATE_MEANING = {
    "BLOCKED": "GitHub reports the PR as BLOCKED (a required check or review is not satisfied)",
    "DIRTY": "GitHub reports the PR as DIRTY (it conflicts with the base branch, so checks may never run)",
    "BEHIND": "GitHub reports the PR as BEHIND (the base branch moved and an update is required)",
    # UNKNOWN is glossed even though it is NOT in _BLOCKING_MERGE_STATES, and that is the
    # point: ship 7a.7 runs immediately after the PR is created, which is precisely when
    # the rollup is empty and GitHub has not finished computing mergeability. So this is
    # the most likely `ci-unknown` a consumer ever sees, and it renders as the first line
    # of a numbered question. Leaving it to the fallback leaked a raw GraphQL field name
    # into that line.
    "UNKNOWN": "GitHub has not finished working out whether this PR can merge",
}

KIND_FAILING = "ci-failing"
KIND_PENDING = "ci-pending"
KIND_UNKNOWN = "ci-unknown"


def _bucket(node: dict) -> tuple[str, str]:
    """One rollup node -> (bucket, display-name).

    Buckets: pass / fail / pending / unknown. An unrecognised node type, status,
    or conclusion returns `unknown` -- never `pass`. There is no default-to-fine
    branch in this function on purpose: a vocabulary GitHub adds tomorrow must
    arrive as "I could not classify this", which blocks, rather than as silence.
    """
    typename = node.get("__typename") or ""
    if typename == "CheckRun":
        name = node.get("name") or "(unnamed check)"
        status = (node.get("status") or "").upper()
        if status != "COMPLETED":
            # QUEUED / IN_PROGRESS / WAITING / PENDING / REQUESTED -- all "not yet".
            return "pending", name
        conclusion = (node.get("conclusion") or "").upper()
        if conclusion in _PASSING_CONCLUSIONS:
            return "pass", name
        if conclusion in _FAILING_CONCLUSIONS:
            return "fail", name
        # COMPLETED with an empty or unrecognised conclusion: not classifiable.
        return "unknown", name
    if typename == "StatusContext":
        name = node.get("context") or "(unnamed status)"
        state = (node.get("state") or "").upper()
        if state in _PASSING_STATES:
            return "pass", name
        if state in _PENDING_STATES:
            return "pending", name
        if state in _FAILING_STATES:
            return "fail", name
        return "unknown", name
    return "unknown", node.get("name") or node.get("context") or f"(unknown node type {typename!r})"


def _node_url(node: dict) -> str:
    return node.get("detailsUrl") or node.get("targetUrl") or ""


def _ci_result(
    *,
    state: str,
    verdict: str,
    kind: str | None,
    reason: str,
    failing: list[dict] | None = None,
    pending: list[str] | None = None,
    unmapped: list[str] | None = None,
    merge_state: str | None = None,
    counts: dict[str, int] | None = None,
) -> dict:
    """The ONE definition of a CI-condition result.

    It was written out three times (the unreadable path, the timeout path, and the
    body of `ci_condition`), which made adding a key a three-edit change with a
    KeyError in the harness as the failure mode for missing one.
    """
    return {
        "state": state,
        "verdict": verdict,
        "kind": kind,
        "reason": reason,
        "failing": failing if failing is not None else [],
        "pending": pending if pending is not None else [],
        "unmapped": unmapped if unmapped is not None else [],
        "merge_state": merge_state,
        "counts": counts if counts is not None else {"pass": 0, "fail": 0, "pending": 0, "unknown": 0},
    }


def _ci_verdict(
    *,
    rollup: list,
    failing: list[dict],
    pending: list[str],
    unmapped: list[str],
    merge_state: str | None,
    counts: dict[str, int],
    settled: bool,
) -> tuple[str, str, str | None, str]:
    """The precedence ladder, as a PURE function returning (state, verdict, kind, reason).

    Separated from result-assembly for one safety reason, not for tidiness: the
    previous shape was seven `result.update(...)` + `return result` pairs, where a
    branch that forgot its `return` fell through to the all-checks-passed case --
    the single outcome this entire file exists to prevent. A function whose every
    branch must produce a value cannot fail that way.

    PRECEDENCE, and it is the heart of the tri-state:

        fail > pending > unknown > pass

    `pass` is LAST, so it is reachable only when nothing else is outstanding. Any
    other order lets "nothing has failed yet" win.
    """
    if failing:
        names = ", ".join(f["name"] for f in failing)
        return "failing", "FAIL", KIND_FAILING, f"CI is failing: {names}."

    if pending:
        return (
            "pending",
            "UNDECLARED",
            KIND_PENDING,
            f"checks pending ({len(pending)} of {len(rollup)} still running: "
            f"{', '.join(pending)}). Not failing — not passing either.",
        )

    if unmapped:
        return (
            "unknown",
            "UNDECLARED",
            KIND_UNKNOWN,
            f"CI status unknown — {len(unmapped)} check(s) reported a state this "
            f"version of flow cannot classify: {', '.join(unmapped)}.",
        )

    if not rollup:
        # The #183 disambiguation. An empty rollup is TWO different worlds, and the
        # difference is not in the rollup -- it is in whether GitHub itself considers
        # the PR blocked. Measured: #183 was an open PR with an empty rollup and
        # DIRTY, where `pull_request` checks could never arrive.
        if merge_state == "CLEAN":
            if not settled:
                # Not a pass: indistinguishable from a PR created moments ago whose
                # checks have not registered. See `ci_condition`'s docstring.
                return (
                    "no-checks-unsettled",
                    "UNDECLARED",
                    KIND_UNKNOWN,
                    "no checks have been reported yet. GitHub reports the PR as CLEAN, "
                    "but a PR created moments ago looks exactly like a project with no "
                    "CI at all — so this is not yet evidence that there is nothing to "
                    "wait for.",
                )
            return (
                "no-checks-clean",
                "PASS",
                None,
                "no checks are configured or required for this PR, and GitHub reports "
                "it as CLEAN after a second look — nothing to wait for.",
            )
        detail = _MERGE_STATE_MEANING.get(
            merge_state or "", "GitHub did not report whether this PR can merge")
        return (
            "unknown",
            "UNDECLARED",
            KIND_UNKNOWN,
            f"CI status unknown — no checks have been reported, and {detail}. "
            "An absent check is not a passing check.",
        )

    # Every check passed. One last cross-check against GitHub's own verdict: if it
    # still reports the PR as blocked, something outside the check list does (a
    # required review, a conflict). `DRAFT` is excluded by construction -- see
    # `_BLOCKING_MERGE_STATES`.
    if merge_state in _BLOCKING_MERGE_STATES:
        detail = _MERGE_STATE_MEANING.get(
            merge_state, "GitHub did not report whether this PR can merge")
        return (
            "unknown",
            "UNDECLARED",
            KIND_UNKNOWN,
            f"every reported check passed, but {detail}. Flow will not call a PR "
            "ready while GitHub says otherwise.",
        )

    return "passing", "PASS", None, f"all {counts['pass']} reported check(s) passed."


def ci_condition(
    blob: dict | None,
    *,
    unreadable_reason: str | None = None,
    settled: bool = False,
) -> dict:
    """The CI condition, as a pure function of a `gh pr view --json` blob.

    `blob is None` means the call could not be made or its output could not be
    parsed -- `gh` absent, unauthenticated, offline, PR missing. That is
    `UNDECLARED`/`ci-unknown`, never `PASS`. FB-0121: "couldn't see" is not
    "nothing there".

    `settled` is the caller's POSITIVE ASSERTION that it gave checks a chance to
    appear before this read. It gates exactly one branch -- empty rollup with a
    `CLEAN` merge state -- and defaults to False, because that branch is the only
    place in this engine where `PASS` is derived from an ABSENCE.

    Why it has to exist (found by review, reproduced before fixing). Ship 7a.7 runs
    immediately after `gh pr create`, and `gh pr checks --watch` does NOT wait for
    checks to *appear* -- with zero reported it exits at once. So for the seconds
    between creating a PR and Actions registering its run, the rollup is `[]`; and on
    a repo with no branch protection `mergeStateStatus` is already `CLEAN`. Without
    this flag the engine answered `PASS` / "no checks are configured" there --
    #176's exact shape ("nothing has failed") re-entering through the one branch
    that reasons from absence of evidence. Flow's own repo masked it, because
    required checks make a fresh PR `BLOCKED`.

    So "this project has no CI" and "this PR is two seconds old" are two states, and
    only a caller that waited can tell them apart. Same rule as
    `autoplan/lib/gate.py`: a green verdict requires the arm to have RUN.
    """
    if blob is None:
        return _ci_result(
            state="unknown",
            verdict="UNDECLARED",
            kind=KIND_UNKNOWN,
            reason=unreadable_reason or "CI status unknown — could not read it from GitHub.",
        )

    rollup = blob.get("statusCheckRollup")
    if rollup is None:
        rollup = []
    merge_state = (blob.get("mergeStateStatus") or "").upper() or None

    counts = {"pass": 0, "fail": 0, "pending": 0, "unknown": 0}
    failing: list[dict] = []
    pending: list[str] = []
    unmapped: list[str] = []
    for node in rollup:
        if not isinstance(node, dict):
            counts["unknown"] += 1
            unmapped.append("(malformed rollup entry)")
            continue
        bucket, name = _bucket(node)
        counts[bucket] += 1
        if bucket == "fail":
            failing.append({"name": name, "url": _node_url(node)})
        elif bucket == "pending":
            pending.append(name)
        elif bucket == "unknown":
            unmapped.append(name)

    state, verdict, kind, reason = _ci_verdict(
        rollup=rollup,
        failing=failing,
        pending=pending,
        unmapped=unmapped,
        merge_state=merge_state,
        counts=counts,
        settled=settled,
    )
    # ONE terminal return. Nothing can fall through to a pass.
    return _ci_result(
        state=state, verdict=verdict, kind=kind, reason=reason,
        failing=failing, pending=pending, unmapped=unmapped,
        merge_state=merge_state, counts=counts,
    )


def ci_timeout_condition(waited_seconds: int) -> dict:
    """A blocking wait that hit its ceiling reports PENDING, never a pass.

    The budget exists to bound wall-clock, not to manufacture a verdict. This is a
    separate entry point so the timeout path cannot accidentally fall through to the
    all-passing branch in `_ci_verdict`.
    """
    return _ci_result(
        state="pending",
        verdict="UNDECLARED",
        kind=KIND_PENDING,
        reason=(
            f"checks pending — stopped waiting after {waited_seconds}s (the ciWaitSeconds "
            "setting in flow.config.json). Still running is not passing."
        ),
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _read_blob(path: str | None) -> tuple[dict | None, str | None]:
    """Read a `gh pr view --json` blob from a file or stdin.

    Returns `(blob, unreadable_reason)`. Unparseable input is NOT an exception --
    it is the `ci-unknown` state, which is the whole point.
    """
    try:
        raw = sys.stdin.read() if not path or path == "-" else Path(path).read_text(encoding="utf-8")
    except Exception as exc:
        return None, f"CI status unknown — could not read the gh output ({exc})."
    if not raw.strip():
        return None, (
            "CI status unknown — gh produced no output. Measured: `gh pr checks` emits "
            "nothing parseable when a PR has no checks, and an empty read is also what a "
            "missing or unauthenticated gh looks like."
        )
    try:
        blob = json.loads(raw)
    except Exception as exc:
        return None, f"CI status unknown — gh output was not valid JSON ({exc})."
    if not isinstance(blob, dict):
        return None, "CI status unknown — gh output was not a JSON object."
    return blob, None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="What CI says about a PR (FB-0131, FB-0137).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ci = sub.add_parser("ci", help="gh pr view --json blob (stdin) -> the CI condition")
    p_ci.add_argument("--blob", help="path to the blob; default stdin")
    p_ci.add_argument("--gh-failed", action="store_true", help="gh could not be run at all")
    p_ci.add_argument("--timed-out", type=int, metavar="SECONDS", help="the blocking wait hit its ceiling")
    p_ci.add_argument(
        "--settled",
        action="store_true",
        help="assert the caller gave checks a chance to appear before this read; "
             "required before an EMPTY check list may count as 'no CI configured'",
    )

    args = ap.parse_args(argv)

    if args.timed_out is not None:
        out = ci_timeout_condition(args.timed_out)
    elif args.gh_failed:
        out = ci_condition(
            None,
            unreadable_reason=(
                "CI status unknown — gh could not be run (absent, unauthenticated, or "
                "offline). This is not evidence that checks pass."
            ),
        )
    else:
        blob, why = _read_blob(args.blob)
        out = ci_condition(blob, unreadable_reason=why, settled=args.settled)
    print(json.dumps(out, indent=2, sort_keys=True))
    # Exit 0 whenever the mapping SUCCEEDED, whatever it concluded. The caller
    # reads `verdict`; a non-zero exit here would be indistinguishable from the
    # engine itself failing -- the exact ambiguity this file was written to avoid.
    return 0


if __name__ == "__main__":
    sys.exit(main())
