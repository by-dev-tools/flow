#!/usr/bin/env python3
"""What the checks on a pull request say. A library: `ship.py ci` and hooks/finish-check.py read it.

"Nothing has failed yet" is not "everything passed", and "I couldn't look" is not "there was nothing there". So the
answer is passing, failing, pending or unknown, and only the first is ready.

It reads `gh pr view --json statusCheckRollup,mergeStateStatus`, not `gh pr checks`: that command exits 1 for a red
check, for no checks at all and for no such pull request, and prints no JSON for the last two.

Python 3.7+, stdlib only.
"""

# GitHub Actions reports CheckRun nodes, every other CI reports StatusContext nodes, and the fields differ. Reading only
# the first would make a CircleCI project look like one with no checks.
PASSING = {"SUCCESS", "NEUTRAL", "SKIPPED"}
# Cancelled and stale are over and didn't pass. Calling them pending would wait for something that never comes.
FAILING = {"FAILURE", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "CANCELLED", "STALE"}
STATUS = {"SUCCESS": "pass", "PENDING": "pending", "EXPECTED": "pending", "FAILURE": "fail", "ERROR": "fail"}

# Merge states that contradict a green check list. BLOCKED isn't one: it is also what a pull request nobody has reviewed
# yet says. Nor is DRAFT, which flow sets itself, nor UNKNOWN, which passes in a moment.
CONTRADICTS = {"DIRTY", "BEHIND"}
_MERGE_STATE_MEANING = {
    "BLOCKED": "GitHub reports the PR as BLOCKED (a required check or review is not satisfied)",
    "DIRTY": "GitHub reports the PR as DIRTY (it conflicts with the base branch, so checks may never run)",
    "BEHIND": "GitHub reports the PR as BEHIND (the base branch moved and an update is required)",
    "UNKNOWN": "GitHub has not finished working out whether this PR can merge",
}


def _bucket(node):
    """(pass, fail, pending or unknown; its name). A word GitHub adds tomorrow is unknown, never a pass."""
    if not isinstance(node, dict):
        return "unknown", "(malformed check)"
    kind = node.get("__typename") or ""
    if kind == "StatusContext":
        return STATUS.get((node.get("state") or "").upper(), "unknown"), node.get("context") or "(unnamed status)"
    name = node.get("name") or node.get("context") or f"(unknown kind of check {kind!r})"
    if kind != "CheckRun":
        return "unknown", name
    if (node.get("status") or "").upper() != "COMPLETED":
        return "pending", name
    end = (node.get("conclusion") or "").upper()
    return "pass" if end in PASSING else "fail" if end in FAILING else "unknown", name


def ci_condition(blob, *, unreadable_reason=None, settled=False):
    """{state, kind, reason, failing}. `kind` is the not-ready entry it owes: None only when the checks passed.

    `blob` is None when GitHub couldn't be asked. `settled` says the caller waited and looked again: a new pull request
    has no checks for some seconds, and so does a project that has none, and only waiting tells them apart."""
    def said(state, kind, reason, failing=()):
        return {"state": state, "kind": kind, "reason": reason, "failing": list(failing)}

    if blob is None:
        return said("unknown", "ci-unknown", unreadable_reason or "CI status unknown — could not read it from GitHub.")
    checks = blob.get("statusCheckRollup") or []
    merge = (blob.get("mergeStateStatus") or "").upper()
    meaning = _MERGE_STATE_MEANING.get(merge, "GitHub did not report whether this PR can merge")
    found = {"pass": [], "fail": [], "pending": [], "unknown": []}
    for node in checks:
        bucket, name = _bucket(node)
        found[bucket].append({"name": name, "url": bucket == "fail" and (node.get("detailsUrl") or node.get("targetUrl")) or ""})
    names = {bucket: ", ".join(n["name"] for n in nodes) for bucket, nodes in found.items()}

    # The order is the point: a pass comes last, so it is reached only when nothing else is outstanding.
    if found["fail"]:
        return said("failing", "ci-failing", f"CI is failing: {names['fail']}.", found["fail"])
    if found["pending"]:
        return said("pending", "ci-pending", f"checks pending ({len(found['pending'])} of {len(checks)} still running: "
                                             f"{names['pending']}). Not failing — not passing either.")
    if found["unknown"]:
        return said("unknown", "ci-unknown", f"CI status unknown — {len(found['unknown'])} check(s) reported a state this "
                                             f"version of flow cannot classify: {names['unknown']}.")
    if not checks and merge == "CLEAN" and settled:
        return said("no-checks-clean", None, "no checks are configured or required for this PR, and GitHub reports it as "
                                             "CLEAN after a second look — nothing to wait for.")
    if not checks and merge == "CLEAN":
        return said("no-checks-unsettled", "ci-unknown", "no checks have been reported yet, and a PR created moments ago "
                                                         "looks exactly like a project with no CI.")
    if not checks:
        return said("unknown", "ci-unknown", f"CI status unknown — no checks have been reported, and {meaning}. "
                                             "An absent check is not a passing check.")
    if merge in CONTRADICTS:
        return said("unknown", "ci-unknown", f"every reported check passed, but {meaning}. Flow will not call a PR ready "
                                             "while GitHub says otherwise.")
    return said("passing", None, f"all {len(checks)} reported check(s) passed.")
