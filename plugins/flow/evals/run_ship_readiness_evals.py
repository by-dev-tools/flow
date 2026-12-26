#!/usr/bin/env python3
"""Eval harness for what the checks say (FB-0131, FB-0137): `skills/ship/lib/ship-readiness.py`, and the three `ci-*`
kinds that carry its answer to the person. What `ship.py ci` does with it is run_ship_evals.py.

Each state is pinned beside its neighbour: a reader that takes "nothing has failed yet" for "everything passed" also
satisfies "a pending check is not a failure". `pr176` is the known positive: the state flow once shipped green, with
one of six checks red.

Stdlib only. Run:
    python3 plugins/flow/evals/run_ship_readiness_evals.py
"""

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
PLUGIN = HERE.parent
FIX = HERE / "fixtures" / "ship-readiness"

fails = 0
ran = 0


def check(name, ok, detail=""):
    global fails, ran
    ran += 1
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail and not ok else ""))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), PLUGIN / "skills/ship/lib" / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ENGINE, mt = load("ship-readiness"), load("manifest-triage")


def blob(name):
    return json.loads((FIX / f"ci-{name}.json").read_text())


def ci(name, settled=False):
    return ENGINE.ci_condition(blob(name), settled=settled)


print("\n[every state]")
FAIL, PENDING, UNKNOWN = "ci-failing", "ci-pending", "ci-unknown"
STATES = {      # fixture: (kind on the first look, kind after the second look)
    "passing": (None, None),
    "passing-draft": (None, None),              # flow drafts pull requests itself
    "passing-but-blocked": (None, None),        # also what an unreviewed pull request says
    "passing-but-dirty": (UNKNOWN, UNKNOWN),
    "failing-pr176": (FAIL, FAIL),
    "pending": (PENDING, PENDING),
    "no-checks-clean": (UNKNOWN, None),         # the one pass that comes from nothing being there
    "no-checks-dirty": (UNKNOWN, UNKNOWN),
    "unmapped-conclusion": (UNKNOWN, UNKNOWN),
    "unknown-node-type": (UNKNOWN, UNKNOWN),
    "status-context-passing": (None, None),
    "status-context-failing": (FAIL, FAIL),
    "status-context-pending": (PENDING, PENDING),
    "vocab-pass-neutral": (None, None),
    "vocab-pass-skipped": (None, None),
    "vocab-fail-cancelled": (FAIL, FAIL),       # over, so never pending: waiting would hang
    "vocab-fail-stale": (FAIL, FAIL),
    "vocab-fail-timed-out": (FAIL, FAIL),
    "vocab-fail-action-required": (FAIL, FAIL),
    "vocab-fail-startup-failure": (FAIL, FAIL),
    "vocab-pending-queued": (PENDING, PENDING),
    "vocab-unknown-empty-conclusion": (UNKNOWN, UNKNOWN),
}
for name, want in STATES.items():
    got = ci(name)["kind"], ci(name, settled=True)["kind"]
    check(name, got == want, f"got {got}, want {want}")
check("every fixture has a row", {f.stem[3:] for f in FIX.glob("ci-*.json")} == set(STATES))
none = ENGINE.ci_condition(None)
check("GitHub couldn't be asked", none["kind"] == UNKNOWN and "unknown" in none["reason"], none)
check("a check that isn't one", ENGINE.ci_condition({"statusCheckRollup": ["?"], "mergeStateStatus": "CLEAN"}, settled=True)["kind"] == UNKNOWN)

print("\n[what it says]")
red = ci("failing-pr176")
check("names the red check", [f["name"] for f in red["failing"]] == ["evals"] and "evals" in red["reason"], red)
check("nothing pending is called failing", ci("pending")["failing"] == [] and "not passing" in ci("pending")["reason"])
check("a red check in another CI", "ci/circleci: test" in ci("status-context-failing")["reason"])
check("why it isn't ready", all("DIRTY" in ci(n)["reason"] for n in ("no-checks-dirty", "passing-but-dirty")))
check("no checks at all, said as such", "no checks are configured" in ci("no-checks-clean", settled=True)["reason"])


def differ(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in set(a) | set(b) for x in differ(a.get(k), b.get(k), f"{path}.{k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in differ(p, q, f"{path}[{i}]")]
    return [] if a == b else [path]


# A pair proves something only while its two files differ in that one thing.
for one, two, fields in (("passing", "pending", (".status", ".conclusion", ".completedAt")),
                         ("status-context-passing", "status-context-pending", (".state",))):
    d = differ(blob(one), blob(two))
    check(f"{one} and {two} differ only in the check", d and all(f.endswith(fields) for f in d), d)

print("\n[the kinds that carry it]")
CI_KINDS = ("ci-failing", "ci-pending", "ci-unknown")
for k in CI_KINDS:
    check(f"test_three_ci_kinds_are_check_only[{k}]",
          k in mt.KIND_COPY and k in mt.CHECK_ONLY, f"{k} missing from KIND_COPY or CHECK_ONLY")
    # CHECK_ONLY kinds are never offered "waive and ship as-is", so a waive_cost
    # would be dead copy that a renderer could still reach.
    check(f"test_ci_kind_offers_no_waive[{k}]",
          "waive_cost" not in mt.KIND_COPY.get(k, {}), "carries a waive_cost")

# The per-kind CHECK_ONLY option, paired: the three CI kinds must each carry their own,
# and `verify-build` must still fall through to the shared default. Without the second
# half, deleting the default would pass.
for k in CI_KINDS:
    check(f"test_ci_kind_has_its_own_check_only_option[{k}]",
          "check_only_option" in mt.KIND_COPY[k]
          and "failing build" not in mt.KIND_COPY[k]["check_only_option"],
          "missing, or still says 'failing build' for a non-failing state")
# REQUIRED for every CHECK_ONLY kind, with no shared default. Applied to only the three
# new kinds, it left `toolchain` printing "I won't mark a failing build ready" on a kind
# where nothing was built — the hazard that kind's own comment already named. A fallback
# is what let that be silently wrong, so there isn't one.
for k in sorted(mt.CHECK_ONLY):
    check(f"test_every_check_only_kind_has_its_own_option[{k}]",
          "check_only_option" in mt.KIND_COPY[k],
          "a CHECK_ONLY kind with no option line — _copy() would return the generic "
          "schema backstop, which says nothing a reader can act on")
check("test_check_only_options_are_all_distinct",
      len({mt.KIND_COPY[k]["check_only_option"] for k in mt.CHECK_ONLY}) == len(mt.CHECK_ONLY),
      "two CHECK_ONLY kinds share an option line, so one of them is describing the other")
check("test_only_the_build_kind_mentions_a_failing_build",
      [k for k in sorted(mt.CHECK_ONLY)
       if "failing build" in mt.KIND_COPY[k]["check_only_option"]] == ["verify-build"],
      "a non-build kind tells the reader the refusal is about a failing build")

# Non-generic copy, PAIRED with the positive that the records exist at all. A
# "copy is not generic" assertion alone passes if the kind is deleted.
generic = {mt.KIND_COPY[k]["means"] for k in CI_KINDS}
check("test_ci_kinds_have_distinct_means_copy", len(generic) == 3, str(sorted(generic)))
check("test_ci_kinds_mention_their_own_state",
      "failing" in mt.KIND_COPY["ci-failing"]["means"].lower()
      and "not finish" in mt.KIND_COPY["ci-pending"]["means"].lower()
      and "could not confirm" in mt.KIND_COPY["ci-unknown"]["means"].lower(),
      "a kind's plain-language copy does not describe its own state")

emitted = {k for row in STATES.values() for k in row if k}
check("every kind it can say has an entry", emitted == set(CI_KINDS) <= set(mt.KINDS), emitted)
check("a red check's words promise no push without a yes", "apply the fix you approved" in mt.KIND_COPY["ci-failing"]["then"]
      and "Approve the fix I drafted" in mt.KIND_COPY["ci-failing"]["needs_you"])

print("\n[one definition of ready]")

_gen = (PLUGIN / "skills" / "general" / "SKILL.md").read_text()
_wf = (PLUGIN / "docs" / "workflow.md").read_text()
_s8 = _wf.partition("## 8. Present")[2].partition("\n## 9.")[0]
check("test_rule_skill_points_at_the_stop_list_and_keeps_no_copy",
      "skills/flow/SKILL.md" in _gen and "CI checks" not in _gen,
      "general/SKILL.md must name the loop page and not restate the readiness conditions")
check("test_step_8_asks_the_record", "check --for merge" in _s8 and "record.py" in _s8, _s8[:200])
check("test_step_8_says_pending_ci_is_not_passing", "still running" in _s8, _s8[:200])

print("\n[schema]")

schema = json.loads((PLUGIN / "schema" / "flow.config.schema.json").read_text())
props = schema["properties"]
check("test_ci_wait_slot_declared", "ciWaitSeconds" in props, "slot missing from the schema")
check("test_ci_wait_slot_default_is_600", props.get("ciWaitSeconds", {}).get("default") == 600,
      str(props.get("ciWaitSeconds", {}).get("default")))
check("test_ci_wait_slot_is_a_non_negative_integer",
      props.get("ciWaitSeconds", {}).get("type") == "integer"
      and props.get("ciWaitSeconds", {}).get("minimum") == 0,
      json.dumps(props.get("ciWaitSeconds", {})))
check("test_ci_wait_description_says_timeout_is_not_a_pass",
      "never a pass" in props.get("ciWaitSeconds", {}).get("description", ""),
      "the slot description does not state that a timeout is not a pass")

# The fan-out: the shipped surfaces must agree with the live count. Delegated to
# the shared wrap-tolerant scanner, not a local line-oriented grep (FB-0079).
from slot_count_scan import scan_paths
root = PLUGIN.parent.parent
stale, scanned = scan_paths(
    [root / "plugins", root / "template", root / "README.md"], expected=len(props),
    exclude_substrings=("evals/", "plan-critic.md"), root=root)
check("test_slot_count_sweep_measured_something", scanned > 0,
      f"the sweep scanned {scanned} files — it measured nothing")
check("test_no_stale_slot_count_after_adding_ci_wait", not stale, "; ".join(stale))

print(f"\n{ran - fails}/{ran} checks passed")
if fails:
    print(f"\nFAILED: {fails} check(s)")
    sys.exit(1)
print("\nAll ship-readiness evals passed.")
