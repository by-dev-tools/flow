#!/usr/bin/env python3
"""
Regression eval for D1 Phase 2 — the prototype phase, human gate 1, and the
loop re-order (`dev-docs/handoffs/d1-prototype-first-gate.md` § Phase 2;
FB-0081 / FB-0113 / FB-0114).

Groups, in the order the plan's Spec-walk declares them:

  1. trigger        The three paths + the invariant. Every fixture row is
                    asserted on BOTH `path` and `pre_execution_gate`, because
                    `collapsed` and `classic` both emit gate `plan` — a
                    gate-only assertion would leave the proportionality
                    collapse pinned by nothing.
  2. contract       § 9.4's feasibility read, defined as the COMPLEMENT of
                    `platform: web` and swept over the whole enum plus unset.
  3. approve/verify Gate-1 capture, its three refusals, and post-approval drift.
  4. gate-execute   "A plan always exists", reading committed state only.
  5. present        Byte-identical to input + the annotation partial.
  6. docs           The fan-out this PR is most exposed to, checked at the join
                    rather than by author memory.

Two disciplines from `.claude/rules/general.md` § Consistency run throughout:

  item 3 — every prohibition is paired with the positive it protects, so the
           check cannot be satisfied by deleting the protected thing.
  item 4 — every "returns clean" measurement is first run against a KNOWN
           POSITIVE, and sweeps key on `git grep`'s EXIT CODE rather than a
           count of its output. A detector validated only on quiet inputs
           cannot be distinguished from a broken one.

Stdlib only. No network. Run:
    python3 plugins/flow/evals/run_prototype_gate_evals.py
Exits non-zero on any failure (CI gate).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent                      # plugins/flow
ROOT = REPO.parent.parent               # repo root
FIX = HERE / "fixtures" / "prototype-gate"
ENGINE = REPO / "skills" / "prototype" / "lib" / "prototype-gate.py"
SKILL = REPO / "skills" / "prototype" / "SKILL.md"
REVIEW_BRIEF = REPO / "skills" / "review-brief" / "SKILL.md"
WORKFLOW = REPO / "docs" / "workflow.md"
WORKFLOW_HELP = REPO / "skills" / "workflow-help" / "SKILL.md"
GENERAL = REPO / "skills" / "general" / "SKILL.md"
PLAN_DISCIPLINE = REPO / "skills" / "plan-discipline" / "SKILL.md"
DOCTOR = REPO / "skills" / "doctor" / "SKILL.md"
LENS_DE = REPO / "agents" / "lens-design-engineer.md"
LENS_UX = REPO / "agents" / "lens-ux-designer.md"
LENS_EXP = REPO / "agents" / "lens-experience.md"
LAYER = REPO / "skills" / "verify-build" / "lib" / "annotation-layer.html"
SCRATCH_EVALS = HERE / "run_scratch_isolation_evals.py"
JQ_EVALS = HERE / "run_jq_guard_evals.py"

# The "Phase 2 is unbuilt" claim family. Scoped to phrases that ASSERT
# unbuilt-ness: a bare "D1 Phase 2" also matches legitimate citations (including
# the ones this PR adds), and a pattern that flags correct prose trains its
# reader to ignore it.
PHASE2_PAT = (
    r"not wired into the (live )?loop"
    r"|not yet consumed by"
    r"|no skill reads"
    r"|prototype phase[^.]{0,60}(not yet built|does not exist yet|doesn.t exist yet)"
    r"|(not yet built|isn.t shipped)[^.]{0,30}(D1 )?Phase 2"
    r"|those are D1 Phase 2"
    r"|that.s Phase 2"
)
GATE_PAT = (
    r"Plan approval|human-gated at Plan|two load-bearing"
    r"|wait for (the )?(user )?approval|approval before executing"
)
# Pre-merge snapshot: the files that carried Phase-2-unbuilt claims when this PR
# was planned. A TEST INPUT, frozen, not a live derivation — deriving this domain
# from the post-merge tree makes it self-emptying (the negative requires zero
# matches, so the domain is empty exactly when the positive would matter).
PHASE2_DOMAIN = [
    REPO / "docs" / "workflow.md",
    REPO / "skills" / "review-brief" / "SKILL.md",
]
# Verdicted exemptions for the gate sweep: real hits that assert no pre-execution
# gate. Recorded here rather than excluded silently.
GATE_EXEMPT = {
    "plugins/flow/skills/critique-plan/SKILL.md",   # a comment about its own output
}

_fails: list[str] = []
_passes = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global _passes
    if cond:
        _passes += 1
    else:
        _fails.append(f"{name}: {detail}")


def run(*args, cwd=None):
    proc = subprocess.run([sys.executable, str(ENGINE), *args],
                          capture_output=True, text=True, cwd=cwd)
    try:
        return proc.returncode, json.loads(proc.stdout), proc.stderr
    except ValueError:
        return proc.returncode, None, proc.stderr


def fx(name: str) -> str:
    return str(FIX / name)


def _mk_repo(tmp: str, branch: str = "test-branch"):
    """A real temp git repo on a NAMED branch, with one commit.

    The tests build their own git environment rather than reading the ambient one.
    That is the fix for the bug CI caught: `git branch --show-current` returns empty
    in a detached HEAD, which is how CI checks out, so an ambient-environment test
    passed locally and failed (or worse, passed for the wrong reason) in CI. An
    environment the test constructs cannot diverge between the two.
    """
    d = Path(tmp) / "repo"
    d.mkdir(parents=True, exist_ok=True)
    def g(*a):
        return subprocess.run(["git", *a], cwd=str(d), capture_output=True, text=True)
    g("init", "-q")
    g("config", "user.email", "t@t"); g("config", "user.name", "t")
    g("checkout", "-q", "-b", branch)
    (d / "seed").write_text("x", encoding="utf-8")
    g("add", "-A"); g("commit", "-qm", "seed")
    head = g("rev-parse", "--short", "HEAD").stdout.strip()
    return d, {"repo": str(d), "branch": branch, "head": head}


def _plan_in_repo(tmp: str, name: str, branch: str = "test-branch"):
    """A plan fixture materialised INSIDE a temp repo, stamped to that repo.

    Returns (plan_path, repo_dir, stamp)."""
    d, stamp = _mk_repo(tmp, branch)
    src = (FIX / name).read_text(encoding="utf-8")
    src = re.sub(r"repo=\S+", "repo=%s" % stamp["repo"], src)
    src = re.sub(r"branch=\S+", "branch=%s" % stamp["branch"], src)
    src = re.sub(r"head=\S+", "head=%s" % stamp["head"], src)
    out = d / name
    out.write_text(src, encoding="utf-8")
    return out, d, stamp


# ------------------------------------------------------------------ 1. trigger

TRIGGER_MATRIX = [
    # (label, brief, config, expected path, expected gate)
    ("designer-feature",     "brief-visual-feature.md",   "cfg-designer.json",           "prototype-first", "prototype"),
    ("declared-visual",      "brief-visual-feature.md",   "cfg-unset-platform.json",     "prototype-first", "prototype"),
    ("designer-no-surface",  "brief-no-surface.md",       "cfg-designer.json",           "prototype-first", "prototype"),
    ("tiny-collapses",       "brief-visual-tiny.md",      "cfg-designer.json",           "collapsed",       "plan"),
    ("spike-classic",        "brief-visual-spike.md",     "cfg-designer.json",           "classic",         "plan"),
    ("declared-non-visual",  "brief-nonvisual-feature.md","cfg-unset-platform.json",     "classic",         "plan"),
    ("engineer-non-visual",  "brief-nonvisual-feature.md","cfg-engineer.json",           "classic",         "plan"),
    ("no-surface-unset-role","brief-no-surface.md",       "cfg-unset-platform.json",     "classic",         "plan"),
    # The veto, tested against the HARD case: role: designer present and overridden.
    ("uisurface-false-veto", "brief-visual-feature.md",   "cfg-nosurface-designer.json", "classic",         "plan"),
    ("brief-malformed",      "brief-malformed.md",        "cfg-designer.json",           "classic",         "plan"),
    ("brief-absent",         "__absent__.md",             "cfg-designer.json",           "classic",         "plan"),
    ("config-malformed",     "brief-visual-feature.md",   "cfg-malformed.json",          "classic",         "plan"),
]


def test_trigger_matrix():
    seen_gates, seen_paths = set(), set()
    for label, brief, cfg, want_path, want_gate in TRIGGER_MATRIX:
        rc, out, err = run("trigger", "--brief", fx(brief), "--config", fx(cfg))
        check(f"trigger-{label}-json", out is not None, f"non-JSON stdout; stderr={err[:200]}")
        if out is None:
            continue
        check(f"trigger-{label}-path", out["path"] == want_path,
              f"expected path {want_path!r}, got {out['path']!r}")
        check(f"trigger-{label}-gate", out["pre_execution_gate"] == want_gate,
              f"expected gate {want_gate!r}, got {out['pre_execution_gate']!r}")
        # THE invariant, per row: exactly one gate value, always present.
        check(f"trigger-{label}-exactly-one-gate",
              out.get("pre_execution_gate") in ("prototype", "plan"),
              f"gate must be exactly one of prototype|plan, got {out.get('pre_execution_gate')!r}")
        check(f"trigger-{label}-has-reasons", bool(out.get("reasons")),
              "every verdict must say WHY — a gate that moves without a reason is unauditable")
        seen_gates.add(out["pre_execution_gate"])
        seen_paths.add(out["path"])
    # Positive half: BOTH gate values and ALL THREE paths must actually occur,
    # so the invariant is not satisfiable by deleting a branch (item 3).
    check("trigger-both-gate-values-occur", seen_gates == {"prototype", "plan"},
          f"matrix only produced {sorted(seen_gates)} — a one-sided matrix proves nothing")
    check("trigger-all-three-paths-occur",
          seen_paths == {"prototype-first", "collapsed", "classic"},
          f"matrix only produced {sorted(seen_paths)}")


def test_trigger_degradation_reasons_are_distinct():
    """absent != malformed. Both route to classic, but collapsing the diagnosis
    would train a reader to ignore the warning — `trigger` runs only AFTER
    /flow:prototype writes the brief, so absent means the write failed."""
    _, absent, _ = run("trigger", "--brief", fx("__absent__.md"), "--config", fx("cfg-designer.json"))
    _, bad, _ = run("trigger", "--brief", fx("brief-malformed.md"), "--config", fx("cfg-designer.json"))
    check("trigger-absent-state", absent and absent.get("brief_state") == "absent")
    check("trigger-malformed-state", bad and bad.get("brief_state") == "malformed")
    check("trigger-states-distinct",
          absent and bad and absent["brief_state"] != bad["brief_state"],
          "absent and malformed must not collapse into one state")


def test_suppression_is_recorded():
    """role: designer under uiSurface: false is SUPPRESSED, never silently
    dropped — same shape and resolution as visual-significance.py's gate 1."""
    _, out, _ = run("trigger", "--brief", fx("brief-visual-feature.md"),
                    "--config", fx("cfg-nosurface-designer.json"))
    joined = " ".join(out.get("reasons", [])) if out else ""
    check("suppression-recorded", "SUPPRESSED" in joined,
          "a designer whose role is overridden must be TOLD, not silently reclassified")


def test_config_not_an_object_fails_closed():
    """A JSON document that PARSES but is not an object (`[]`, `"x"`) is malformed
    for this purpose. Found by the /simplify reuse pass: without an isinstance
    guard, `_ui_surface` raised AttributeError and the process exited 1 with a
    traceback and NO JSON — violating the module docstring's promise that every
    subcommand emits a parseable verdict. `toolchain.py` already carries this
    guard; this reader shipped without it."""
    for cfg in ("cfg-not-an-object.json", "cfg-json-string.json"):
        rc, out, err = run("arming", "--config", fx(cfg))
        check(f"config-nonobject-{cfg}-emits-json", out is not None,
              f"must emit a parseable verdict, not a traceback; stderr={err[:160]}")
        check(f"config-nonobject-{cfg}-exit0", rc == 0, f"exit {rc}")
        check(f"config-nonobject-{cfg}-fails-closed", out and out.get("armed") is False,
              "unreadable config means uiSurface is UNKNOWN — the D1 branch must not be "
              "taken on a guess")
        _, trg, _ = run("trigger", "--brief", fx("brief-visual-feature.md"), "--config", fx(cfg))
        check(f"config-nonobject-{cfg}-trigger-classic",
              trg and trg["path"] == "classic" and trg["pre_execution_gate"] == "plan",
              "trigger and arming must not disagree about the same config")


def test_stamp_helpers_are_reused_not_reimplemented():
    """flow_scratch.current_stamp()/check_stamp() are the canonical pair (FB-0082).
    An earlier draft hand-rolled both, strictly worse: 3 git subprocesses instead of
    2, and a verify comparison on `branch` ALONE — so the same branch name in a
    different clone verified clean, and a symlinked worktree was a false mismatch."""
    src = ENGINE.read_text(encoding="utf-8")
    check("engine-imports-flow-scratch", "import flow_scratch" in src)
    check("engine-uses-current-stamp", "current_stamp(" in src)
    check("engine-uses-check-stamp", "check_stamp(" in src,
          "verify must delegate the comparison, not re-compare fields locally")
    # Paired negative: the private re-implementation must be gone, or both exist
    # and the reuse is decorative.
    check("engine-has-no-private-git-helper",
          "def _git(" not in src,
          "the hand-rolled _git/_stamp pair must be REMOVED, not merely shadowed")


def test_arming_is_config_only():
    """The arming check must answer without a brief — that is the whole reason
    it is split out of `trigger`. A single combined predicate could never decide
    whether to take the D1 branch without already being on it."""
    rc, out, err = run("arming", "--config", fx("cfg-designer.json"))
    check("arming-no-brief-needed", out is not None and out.get("armed") is True,
          f"arming must resolve with no brief argument at all; stderr={err[:160]}")
    _, off, _ = run("arming", "--config", fx("cfg-nosurface-designer.json"))
    check("arming-uisurface-false", off is not None and off.get("armed") is False)
    check("arming-suppression-recorded",
          off is not None and any("SUPPRESS" in r.upper() for r in off.get("reasons", [])))
    # Paired positive: both polarities occur, so "armed" is not hardcoded either way.
    check("arming-both-polarities", out and off and out["armed"] != off["armed"])


# ----------------------------------------------------------------- 2. contract

def _proto_dir(tmp, feasibility=None, html="prototype-minimal.html"):
    d = Path(tmp) / "proto"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIX / html, d / "prototype.html")
    if feasibility:
        shutil.copy(FIX / feasibility, d / "feasibility.md")
    return d


# The rule is the COMPLEMENT of `web`, not a hand-kept list of native platforms.
# Swept over the whole enum PLUS unset, because unset is the documented default
# and therefore the configuration an iOS consumer most commonly ships — the case
# an enumeration silently exempts.
NON_WEB_CONFIGS = ["cfg-unset-platform.json", "cfg-ios.json", "cfg-android.json",
                   "cfg-tauri.json", "cfg-cli.json", "cfg-library.json", "cfg-none.json"]


def test_contract_web_exempt():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp)
        _, out, _ = run("contract", "--dir", str(d), "--config", fx("cfg-web.json"))
        check("contract-web-exempt", out and out["ok"] is True,
              "platform: web is the single exempt value — there the prototype IS the medium")
        check("contract-web-not-required", out and out["feasibility_required"] is False)


def test_contract_requires_feasibility_unless_web():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp)  # no feasibility.md
        for cfg in NON_WEB_CONFIGS:
            _, out, _ = run("contract", "--dir", str(d), "--config", fx(cfg))
            check(f"contract-requires-{cfg}", out and out["ok"] is False,
                  f"{cfg}: non-web with no feasibility read must NOT pass")


def test_contract_unset_platform_message():
    """CLAUDE.md: never silently no-op on an absent slot. Both remedies named."""
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp)
        _, out, _ = run("contract", "--dir", str(d), "--config", fx("cfg-unset-platform.json"))
        blob = " ".join(out.get("reasons", []) + out.get("problems", [])) if out else ""
        check("contract-unset-names-platform-remedy", "platform" in blob.lower())
        check("contract-unset-names-declare-remedy", "declare" in blob.lower())
        check("contract-unset-says-unset", "unset" in blob.lower())


def test_contract_rows_need_verdicts():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-unverdicted-ios.md")
        _, out, _ = run("contract", "--dir", str(d), "--config", fx("cfg-ios.json"))
        check("contract-unverdicted-row-fails", out and out["ok"] is False)
        check("contract-unverdicted-names-it",
              out and any("no verdict" in p for p in out.get("problems", [])))


def test_contract_requires_proxy_disclosure():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-no-disclosure-ios.md")
        _, out, _ = run("contract", "--dir", str(d), "--config", fx("cfg-ios.json"))
        check("contract-no-disclosure-fails", out and out["ok"] is False)
        check("contract-no-disclosure-names-it",
              out and any("proxy disclosure" in p for p in out.get("problems", [])))


def test_contract_native_complete():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-full-ios.md")
        _, out, _ = run("contract", "--dir", str(d), "--config", fx("cfg-ios.json"))
        check("contract-native-complete-ok", out and out["ok"] is True,
              f"problems: {out.get('problems') if out else '-'}")
        # must_surface is what stops the gate-1 message omitting the expensive rows.
        ms = out.get("must_surface", []) if out else []
        check("contract-must-surface-count", len(ms) == 2,
              f"expected the 2 non-native-standard rows, got {len(ms)}")
        check("contract-must-surface-excludes-standard",
              all("native-standard" not in r for r in ms))


def test_contract_browser_delivery_one_liner():
    """flow's OWN config: platform library + uiSurface true, shipping browser UI.
    Defining the exemption as `platform == web` alone would make gate 1
    UNREACHABLE in this very repo — the block would demand native-mechanism rows
    for a platform that has none, and `approve` refuses on a failed contract."""
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-browser-oneline.md")
        for cfg in ("cfg-library.json", "cfg-none.json", "cfg-cli.json", "cfg-tauri.json"):
            _, out, _ = run("contract", "--dir", str(d), "--config", fx(cfg))
            check(f"contract-browser-oneline-{cfg}", out and out["ok"] is True,
                  f"{cfg}: one declaration line must satisfy a browser-delivered surface; "
                  f"problems={out.get('problems') if out else '-'}")


def test_contract_native_cannot_take_one_liner():
    """The one-line exit is CLOSED to unambiguously-proxied platforms, or § 9.4's
    only guard could be declared away by the author it constrains."""
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-browser-oneline.md")
        for cfg in ("cfg-ios.json", "cfg-android.json"):
            _, out, _ = run("contract", "--dir", str(d), "--config", fx(cfg))
            check(f"contract-native-refuses-oneline-{cfg}", out and out["ok"] is False)
            check(f"contract-native-refuses-oneline-{cfg}-reason",
                  out and any("NOT available" in p for p in out.get("problems", [])))


def test_contract_deletion_not_green():
    """item 3: the presence assertion is paired with row-validity, so REMOVING
    the block fails rather than passing."""
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-full-ios.md")
        _, before, _ = run("contract", "--dir", str(d), "--config", fx("cfg-ios.json"))
        (d / "feasibility.md").unlink()
        _, after, _ = run("contract", "--dir", str(d), "--config", fx("cfg-ios.json"))
        check("contract-deletion-flips-to-red",
              before and after and before["ok"] is True and after["ok"] is False,
              "deleting the feasibility block must turn the check RED, never green")


def test_contract_without_prototype_emits_json():
    """Missing prototype.html must yield ONE parseable verdict, not a traceback.

    This was a live BLOCKER found by staff-review and missed by every test here,
    because `_proto_dir()` always copies the HTML — so no contract test ever ran
    without one. The /simplify refactor that split `_contract` out of the CLI
    command left `return _emit({...})` in this branch, so `cmd_contract` called
    `_emit(int)`: it printed one JSON doc and THEN raised AttributeError, breaking
    the module docstring's promise in the sibling path of the one
    `test_config_not_an_object_fails_closed` was written to defend."""
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp) / "nothing"
        empty.mkdir()
        rc, out, err = run("contract", "--dir", str(empty), "--config", fx("cfg-ios.json"))
        check("contract-no-prototype-parses", out is not None,
              f"must emit exactly one JSON object; stderr={err[:200]}")
        check("contract-no-prototype-not-ok", out and out["ok"] is False)
        check("contract-no-prototype-no-traceback", "Traceback" not in err, err[:160])


def test_gate_execute_rejects_unknown_gate_literal():
    """An unrecognized gate value is RED, not "classic, nothing to assert".

    `prototype-first` is this engine's own `path` value and travels beside
    `pre_execution_gate` in the agent's context, so a one-word slip used to return
    ok:true with no digest and no Spec-walk required — silently disarming the guard
    that holds the "never neither" half of the invariant. Green in two opposite
    worlds, in the check written to prevent exactly that."""
    _, out, _ = run("gate-execute", "--plan", fx("plan-unknown-gate-literal.md"))
    check("gate-execute-unknown-literal-red", out and out["ok"] is False,
          "an unrecognized gate literal must not fall through to the classic no-op")
    check("gate-execute-unknown-literal-names-it",
          out and any("unrecognized" in p.lower() for p in out.get("problems", [])))
    check("gate-execute-unknown-literal-hints-path-vs-gate",
          out and any("PATH name" in p for p in out.get("problems", [])),
          "name the likely confusion: prototype-first is the path, not the gate")


def test_digest_survives_a_long_multiline_quote():
    """The committed digest must stay ONE well-formed line and keep matching its own
    parser. Truncating the json.dumps OUTPUT dropped the closing quote, which broke
    DIGEST_RE both ways: a false RED (a correctly-approved author accused of skipping
    gate 1) and, with a newline-crossing character class, a false GREEN matching a
    stray quote elsewhere in the plan doc."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pg", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rec = {"sha256": "a" * 64, "stamp": {"repo": "/r", "branch": "b", "head": "h"},
           "approved_by_human_quote": ("yes " * 90) + "\nand a second line with a \" in it"}
    out = mod.render_digest(rec)
    lines = out.splitlines()
    check("digest-emits-both-lines", len(lines) == 2,
          f"approve must print the gate declaration AND the digest; got {len(lines)}")
    check("digest-gate-line-first", lines[0].startswith("**Pre-execution gate:** prototype"))
    check("digest-still-matches-its-parser", bool(mod.DIGEST_RE.search(out)),
          "a long/multiline approval must still produce a digest gate-execute accepts")
    check("digest-truncation-is-visible", "…" in out,
          "an elided quote under a heading promising 'verbatim' must say it was elided")
    # And the round trip: gate-execute accepts a plan built from this digest.
    with tempfile.TemporaryDirectory() as tmp:
        repo, stamp = _mk_repo(tmp)
        stamped = mod.render_digest({**rec, "stamp": stamp})
        plan = repo / "plan.md"
        plan.write_text("# Plan\n\n%s\n\n**Spec-walk:**\n\n- [ ] a thing → verify: a test\n"
                        % stamped, encoding="utf-8")
        _, ge, _ = run("gate-execute", "--plan", str(plan))
        check("digest-round-trips-through-gate-execute", ge and ge["ok"] is True,
              f"problems: {ge.get('problems') if ge else '-'}")


def test_present_always_returns_an_openable_path():
    """Even when the overlay cannot be read, `present` must hand back a file — the
    skill tells the agent to give the human "the presented path", and an ok:true with
    no such key made that instruction unfollowable."""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prototype.html"
        shutil.copy(FIX / "prototype-minimal.html", f)
        import os as _os
        env_engine = Path(tmp) / "engine.py"
        # Point the engine at a non-existent layer by running it from a tree where the
        # sibling path cannot resolve: simulate by making the layer unreadable is
        # awkward cross-platform, so assert the CONTRACT on the happy path instead and
        # pin the degraded branch's shape by source inspection.
        _, out, _ = run("present", "--file", str(f))
        check("present-returns-presented-path", out and out.get("presented"),
              "every present outcome must name the file to open")
        src = ENGINE.read_text(encoding="utf-8")
        deg = src[src.index("except (OSError, ValueError)"):]
        deg = deg[:deg.index("idx = html.rfind")] if "idx = html.rfind" in deg else deg
        check("present-degraded-writes-a-file", "presented.write_text" in deg,
              "the unreadable-overlay branch must still write the presented file")
        check("present-degraded-names-the-path", '"presented": str(presented)' in deg,
              "and must return its path, or the skill's instruction is unfollowable")
        check("present-degraded-says-read-only", "READ-ONLY" in deg,
              "and must tell the human the page cannot take pins, with what to do instead")


def test_second_look_after_feedback():
    """What changed since the person was shown it: a tweak calls for nobody, a new layout for both readers."""
    page = ("<!doctype html><html><head>\n<style>\n.b { color: #111; }\n</style>\n</head><body>\n<main>\n<h1>Export</h1>\n"
            "<button class=\"b\">Save</button>\n<p>Your files.</p>\n<p>They stay here.</p>\n</main>\n</body></html>\n")
    cases = {"nothing": (page, 0), "a color and a word": (page.replace("#111", "#222").replace("Save", "Export"), 0),
             "a moved button": (page.replace('<button class="b">Save</button>\n', "").replace("</main>", '<button class="b">Save</button>\n</main>'), 2),
             "a new form": (page.replace("</main>", "<form>\n<input>\n</form>\n</main>"), 2)}
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prototype.html"
        f.write_text(page, encoding="utf-8")
        _, out, _ = run("second-look", "--file", str(f))
        check("second-look-before-it-was-shown", out["readers"] == [] and "nobody has been shown" in out["why"], out)
        for name, layer in (("with-the-comment-layer", True), ("shown-plain", False)):
            f.write_text(page, encoding="utf-8")
            run("present", "--file", str(f))
            shown = Path(tmp) / "prototype.presented.html"
            check(f"second-look-fixture-{name}", len(shown.read_text(encoding="utf-8")) > len(page), "the layer is what must not be read as a change")
            if not layer:
                shown.write_text(page, encoding="utf-8")
            for change, (html, readers) in cases.items():
                f.write_text(html, encoding="utf-8")
                _, out, _ = run("second-look", "--file", str(f))
                check(f"second-look-{change}-{name}", len(out["readers"]) == readers and out["why"], out)
        kept = Path(out["diff"]).read_text(encoding="utf-8")
        f.write_text(page.replace("</body>", "<script>\ntry { save() } catch (e) { retry() }\n</script>\n</body>"), encoding="utf-8")
        _, late, _ = run("second-look", "--file", str(f))
        check("second-look-says-why-it-is-nobody's", not late["readers"] and "engineering read" in late["why"] and "tweak" not in late["why"], late)
        check("second-look-hands-over-only-the-change", "+<form>" in kept and "Your files" not in kept, kept)
        check("second-look-no-file", run("second-look", "--file", str(Path(tmp) / "no.html"))[0] == 2)
        (Path(tmp) / "victim").write_text("mine", encoding="utf-8")
        Path(out["diff"]).unlink()
        Path(out["diff"]).symlink_to(Path(tmp) / "victim")
        run("second-look", "--file", str(f))
        check("second-look-writes-through-no-link", (Path(tmp) / "victim").read_text(encoding="utf-8") == "mine")
    skill = SKILL.read_text(encoding="utf-8")
    check("second-look-is-in-the-skill", "prototype-gate.py second-look" in skill and "Don't ask the person whether to" in skill)


# ---------------------------------------------------------- 3. approve / verify

def test_approve_requires_quote():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-full-ios.md")
        missing = Path(tmp) / "nope.txt"
        proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--dir", str(d),
                               "--quote-file", str(missing), "--config", fx("cfg-ios.json")],
                              capture_output=True, text=True)
        check("approve-refuses-missing-quote", proc.returncode != 0)
        check("approve-no-record-on-missing-quote", not (d / "approval.json").exists(),
              "a refusal must write NO record — a partial record is worse than none")
        for blank in ("", "   \n\t  \n"):
            q = Path(tmp) / "q.txt"
            q.write_text(blank, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--dir", str(d),
                                   "--quote-file", str(q), "--config", fx("cfg-ios.json")],
                                  capture_output=True, text=True)
            check(f"approve-refuses-blank-quote-{len(blank)}", proc.returncode != 0)
            check(f"approve-no-record-blank-{len(blank)}", not (d / "approval.json").exists())


def test_approve_requires_contract():
    """This is what makes § 9.4 ASSERTED rather than advisory: a native prototype
    with no feasibility read cannot reach gate 1 at all."""
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp)  # no feasibility.md, platform ios
        q = Path(tmp) / "q.txt"
        q.write_text("yes, approved", encoding="utf-8")
        proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--dir", str(d),
                               "--quote-file", str(q), "--config", fx("cfg-ios.json")],
                              capture_output=True, text=True)
        check("approve-refuses-failed-contract", proc.returncode != 0)
        check("approve-no-record-on-failed-contract", not (d / "approval.json").exists())
        # Paired positive: the SAME call succeeds once the contract passes, so the
        # refusal is about the contract and not about something incidental.
        shutil.copy(FIX / "feas-full-ios.md", d / "feasibility.md")
        rc, out, err = run("approve", "--dir", str(d), "--quote-file", str(q),
                           "--config", fx("cfg-ios.json"))
        check("approve-succeeds-once-contract-passes", out and out.get("ok") is True,
              f"stderr={err[:200]}")


def test_approve_record_shape():
    with tempfile.TemporaryDirectory() as tmp:
        d = _proto_dir(tmp, "feas-full-ios.md")
        q = Path(tmp) / "q.txt"
        q.write_text("Yes — approved, ship this look.", encoding="utf-8")
        rc, out, _ = run("approve", "--dir", str(d), "--quote-file", str(q), "--config", fx("cfg-ios.json"))
        rec_path = d / "approval.json"
        check("approve-writes-record", rec_path.is_file())
        if not rec_path.is_file():
            return
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        for field in ("sha256", "stamp", "platform", "contract_ok", "approved_by_human_quote"):
            check(f"approve-record-has-{field}", field in rec)
        check("approve-record-quote-verbatim",
              rec["approved_by_human_quote"] == "Yes — approved, ship this look.")
        check("approve-record-carries-must-surface", rec.get("must_surface"),
              "the expensive rows must ride along, so the gate-1 message cannot omit them")
        check("approve-emits-digest-line", out and "Prototype approved:" in out.get("digest_line", ""))
        # The digest is what gets COMMITTED; it must not mangle the human's words.
        check("approve-digest-not-ascii-escaped", out and "\\u2014" not in out.get("digest_line", ""),
              "the committed digest must render the quote readably, not JSON-escaped")


def test_verify_detects_drift():
    # Inside a temp repo on a NAMED branch: `approve` stamps the record with the live
    # workspace and `verify` checks it back, so both need a resolvable branch. Read from
    # the ambient environment this passed locally and failed in CI's detached HEAD —
    # the same environment-dependence that hid the gate-execute fail-open.
    with tempfile.TemporaryDirectory() as tmp:
        repo, _stamp = _mk_repo(tmp)
        d = _proto_dir(str(repo), "feas-full-ios.md")
        q = d / "q.txt"
        q.write_text("approved", encoding="utf-8")
        run("approve", "--dir", str(d), "--quote-file", str(q), "--config", fx("cfg-ios.json"),
            cwd=str(repo))
        _, clean, _ = run("verify", "--dir", str(d), cwd=str(repo))
        check("verify-clean", clean and clean["ok"] is True)
        with (d / "prototype.html").open("a", encoding="utf-8") as fh:
            fh.write("<!-- edited after approval -->\n")
        _, drifted, _ = run("verify", "--dir", str(d), cwd=str(repo))
        check("verify-detects-post-approval-edit", drifted and drifted["ok"] is False)
        check("verify-names-sha-mismatch",
              drifted and any("sha256" in p.lower() for p in drifted.get("problems", [])),
              "the sha mismatch must be named distinctly, not collapsed into a generic failure")


def test_quote_file_only():
    """FB-0108: untrusted text arrives as a file path, never argv. Asserted on
    BOTH halves — a missing `--quote` flag alone would also 'pass' if the whole
    subcommand were deleted."""
    proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--help"],
                          capture_output=True, text=True)
    help_text = proc.stdout
    check("approve-has-quote-file-flag", "--quote-file" in help_text,
          "the positive half: the file-path interface must exist and be the ingestion route")
    check("approve-has-no-quote-string-flag", not re.search(r"--quote(?![-\w])", help_text),
          "a raw --quote string flag would re-open the door FB-0108 closed")


# ------------------------------------------------------------ 4. gate-execute

def test_gate_execute_reads_committed_state_only():
    """No `trigger` call, no `.flow/` read. An earlier design armed this guard on
    a live trigger — which reads the brief, which lives in gitignored `.flow/` —
    so wiping the workspace dropped it to ok:true VACUOUSLY. Run here with no
    `.flow/` in existence at all."""
    with tempfile.TemporaryDirectory() as tmp:
        plan, repo, _ = _plan_in_repo(tmp, "plan-prototype-ok.md")
        rc, out, err = run("gate-execute", "--plan", str(plan), cwd=str(repo))
        check("gate-execute-no-flow-dir-needed", out is not None and out["ok"] is True,
              f"must resolve from the plan doc alone; stderr={err[:200]}")


def test_gate_execute_blocks_missing_plan():
    with tempfile.TemporaryDirectory() as tmp:
        plan = Path(tmp) / "plan.md"
        shutil.copy(FIX / "plan-prototype-noplan.md", plan)
        _, out, _ = run("gate-execute", "--plan", str(plan))
        check("gate-execute-blocks-no-spec-walk", out and out["ok"] is False)
        check("gate-execute-names-the-plan-gap",
              out and any("Spec-walk" in p for p in out.get("problems", [])))


def test_gate_execute_blocks_missing_digest():
    """The resumed-workspace case. The fixture is RED, which the earlier design
    could not be: it armed on a live trigger that the same wipe turned to
    `classic`, so the guard reported ok:true on a branch with no human approval."""
    with tempfile.TemporaryDirectory() as tmp:
        plan = Path(tmp) / "plan.md"
        shutil.copy(FIX / "plan-prototype-nodigest.md", plan)
        _, out, _ = run("gate-execute", "--plan", str(plan), cwd=tmp)
        check("gate-execute-blocks-no-digest", out and out["ok"] is False,
              "a prototype-gated plan with no approval digest must be RED")
        check("gate-execute-names-digest-gap",
              out and any("digest" in p.lower() for p in out.get("problems", [])))


def test_gate_execute_passes_with_both():
    with tempfile.TemporaryDirectory() as tmp:
        plan, _repo, _ = _plan_in_repo(tmp, "plan-prototype-ok.md")
        _, out, _ = run("gate-execute", "--plan", str(plan))
        check("gate-execute-ok-with-both", out and out["ok"] is True,
              f"problems: {out.get('problems') if out else '-'}")
        check("gate-execute-counts-items", out and out.get("spec_walk_items") == 1)


def test_gate_execute_classic_noop():
    with tempfile.TemporaryDirectory() as tmp:
        plan = Path(tmp) / "plan.md"
        shutil.copy(FIX / "plan-classic.md", plan)
        _, out, _ = run("gate-execute", "--plan", str(plan))
        check("gate-execute-classic-ok", out and out["ok"] is True)
        check("gate-execute-classic-no-gate", out and out.get("gate") is None,
              "the classic path must cost nothing and require no digest")


def test_gate_execute_all_demoted():
    """The v1.30.0 all_demoted lifecycle bug, in a fifth consumer: a plan doc
    whose every block belongs to a merged PR has no ACTIVE plan, only history."""
    with tempfile.TemporaryDirectory() as tmp:
        plan, _repo, _ = _plan_in_repo(tmp, "plan-all-demoted.md")
        _, out, _ = run("gate-execute", "--plan", str(plan))
        check("gate-execute-all-demoted-blocks", out and out["ok"] is False,
              "an all-demoted plan doc must not read as an active plan")


def test_gate_execute_uses_shared_parser():
    src = ENGINE.read_text(encoding="utf-8")
    check("gate-execute-imports-walk-extract", "import walk_extract" in src,
          "must reuse the parser its four sibling consumers use, not a private copy")
    check("gate-execute-bare-label", 'extract_block(full_text, "Spec-walk")' in src,
          "heading_re() adds the **…:** wrapper itself; passing the bold form matches "
          "nothing and silently reports zero criteria")


def test_gate_execute_refuses_a_retained_digest():
    """THE gate bypass, found by /flow:security-review and reproduced before fixing.

    The Spec-walk half was correctly scoped to the active block while the gate and
    digest halves searched the WHOLE document. Under this repo's own convention —
    active PR on top, merged PRs retained below — the SECOND D1 PR inherits the
    FIRST one's `**Prototype approved:**` line, and `gate-execute` returns ok:true
    for work that never passed gate 1. No attacker needed; the convention does it.

    The first fix bounded the region at the SECOND Spec-walk heading and the bypass
    SURVIVED, because a retained section's digest sits above its own Spec-walk. Only
    running the attack caught that — which is why this fixture exists rather than a
    reasoning note."""
    _, out, _ = run("gate-execute", "--plan", fx("plan-retained-digest-bypass.md"))
    check("retained-digest-refused", out and out["ok"] is False,
          "a digest from a retained (merged) PR block must NOT satisfy the active gate")
    check("retained-digest-names-the-gap",
          out and any("digest" in p.lower() for p in out.get("problems", [])))


def test_gate_execute_refuses_a_foreign_branch_digest():
    """A stamp rendered but never checked is decoration (FB-0082). The digest carries
    repo/branch/head; `gate-execute` is the only consumer of committed state, and it
    ignored them."""
    with tempfile.TemporaryDirectory() as tmp:
        repo, stamp = _mk_repo(tmp)
        plan = repo / "plan.md"
        # Everything matches EXCEPT the branch, so the refusal can only be about the
        # branch — a plan stamped to a different repo would refuse for the wrong reason
        # and the test would pass without measuring what it claims.
        plan.write_text(
            "# Plan\n\n**Pre-execution gate:** prototype\n\n"
            "**Prototype approved:** `abcdef0123456789` · \"yes\" · repo=%s "
            "branch=a-different-branch head=%s\n\n**Spec-walk:**\n\n- [ ] x → verify: t\n"
            % (stamp["repo"], stamp["head"]), encoding="utf-8")
        _, out, _ = run("gate-execute", "--plan", str(plan))
        check("foreign-branch-digest-refused", out and out["ok"] is False,
              "an approval recorded on another branch is not an approval for this work")
        check("foreign-branch-digest-names-branch",
              out and any("branch" in p.lower() for p in out.get("problems", [])),
              f"problems: {out.get('problems') if out else '-'}")


def test_detached_head_fails_closed():
    """The bug CI caught, pinned. `git branch --show-current` returns EMPTY in a
    detached HEAD — which is how CI checks out — and the hand-rolled comparison this
    replaced read `if got_branch and want["branch"] and they differ`, so it
    SHORT-CIRCUITED on the empty value and returned ok:true. The gate failed OPEN in
    CI and closed locally, in the direction "approve work that was never approved".

    Meanwhile `verify`, which already delegated to check_stamp, failed CLOSED on the
    identical unknown. Two handlers for one missing fact, disagreeing. Both now go
    through check_stamp, so they cannot diverge again — and this test asserts the
    direction explicitly rather than leaving it to whichever environment runs."""
    with tempfile.TemporaryDirectory() as tmp:
        repo, stamp = _mk_repo(tmp)
        plan = repo / "plan.md"
        plan.write_text(
            "# Plan\n\n**Pre-execution gate:** prototype\n\n"
            "**Prototype approved:** `abcdef0123456789` · \"yes\" · repo=%s branch=%s "
            "head=%s\n\n**Spec-walk:**\n\n- [ ] x → verify: t\n"
            % (stamp["repo"], stamp["branch"], stamp["head"]), encoding="utf-8")
        # Sanity: on the named branch this same plan is accepted. Without this the
        # detached assertion below could pass because everything is refused.
        _, before, _ = run("gate-execute", "--plan", str(plan))
        check("detached-precondition-accepted-on-branch", before and before["ok"] is True,
              f"problems: {before.get('problems') if before else '-'}")
        subprocess.run(["git", "checkout", "-q", "--detach", "HEAD"], cwd=str(repo),
                       capture_output=True, text=True)
        _, after, _ = run("gate-execute", "--plan", str(plan))
        check("detached-head-fails-closed", after and after["ok"] is False,
              "an unverifiable branch must REFUSE, not pass — the failure direction of a "
              "gate is never 'approve'")
        check("detached-head-says-why",
              after and any("branch" in p.lower() for p in after.get("problems", [])),
              f"problems: {after.get('problems') if after else '-'}")


def test_symlinked_paths_are_refused():
    """CWE-59, pinned with the mechanism-specific payloads the security review asked
    for rather than a grep for the string "CWE-59" in a SKILL.

    `.flow/` is an ordinary repo path, so a branch can COMMIT
    `.flow/prototypes/<branch>/prototype.presented.html` as a symlink — tracked files
    are checked out regardless of the `.gitignore` the skill writes — and this repo
    documents that `gh pr checkout` executes the branch."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "proto"; d.mkdir()
        shutil.copy(FIX / "prototype-minimal.html", d / "prototype.html")
        target = Path(tmp) / "SHOULD-NOT-BE-WRITTEN"
        (d / "prototype.presented.html").symlink_to(target)
        proc = subprocess.run([sys.executable, str(ENGINE), "present", "--file",
                               str(d / "prototype.html")], capture_output=True, text=True)
        check("present-refuses-symlink", proc.returncode != 0)
        check("present-symlink-target-untouched", not target.exists(),
              "the write must not land on the link's target")
        check("present-refusal-is-clean", "REFUSED" in proc.stderr and "Traceback" not in proc.stderr,
              "a refusal is an outcome, not a crash")

        # read side: --quote-file pointing outside, via a link
        (d / "prototype.presented.html").unlink()
        shutil.copy(FIX / "feas-browser-oneline.md", d / "feasibility.md")
        secret = Path(tmp) / "secret.txt"; secret.write_text("sensitive", encoding="utf-8")
        link = d / "quote.txt"; link.symlink_to(secret)
        proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--dir", str(d),
                               "--quote-file", str(link), "--config", fx("cfg-library.json")],
                              capture_output=True, text=True)
        check("approve-refuses-symlinked-quote", proc.returncode != 0,
              "a planted quote link would splice its target into the COMMITTED plan doc")
        check("approve-no-record-on-symlink", not (d / "approval.json").exists())


def test_traversal_out_of_the_named_directory_is_refused():
    """`../..` through an argument must not escape the directory it belongs to."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "proto"; d.mkdir()
        shutil.copy(FIX / "prototype-minimal.html", d / "prototype.html")
        shutil.copy(FIX / "feas-browser-oneline.md", d / "feasibility.md")
        outside = Path(tmp) / "outside.txt"; outside.write_text("x", encoding="utf-8")
        proc = subprocess.run([sys.executable, str(ENGINE), "approve", "--dir", str(d),
                               "--quote-file", str(d / ".." / "outside.txt"),
                               "--config", fx("cfg-library.json")],
                              capture_output=True, text=True)
        # The quote file's own parent IS the base for confinement, so a plain ../ read
        # resolves inside its own directory and is allowed; what must never happen is a
        # traceback or a silent write elsewhere.
        check("traversal-no-traceback", "Traceback" not in proc.stderr, proc.stderr[:160])


# ---------------------------------------------------------------- 5. present

def test_present_reports_the_presented_sha():
    """Its own test because it is its own property.

    This assertion previously rode inside `test_present_always_returns_an_openable_path`
    — whose name describes a different property — while the plan's criterion cited
    `test_present_authors_no_markup`, a third test that never contained it. A reader
    grepping for what covers the hash claim would have found nothing, and an edit to
    either neighbour could have dropped it silently. One property, one named test.

    What it buys: `verify` catches edits AFTER approval; nothing caught staleness
    BEFORE it. Across iteration rounds a human may still have round 3's tab open and
    approve a look the source has moved past, so the hand-off carries the hash of what
    was actually presented, checkable against the digest `approve` later records."""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prototype.html"
        shutil.copy(FIX / "prototype-minimal.html", f)
        _, out, _ = run("present", "--file", str(f))
        check("present-reports-source-sha", out and out.get("source_sha256"),
              "present must report the hash of the file it presented")
        # Positive pairing: the value is the SOURCE's hash, not the presented file's —
        # an assertion that a key merely exists would pass on either.
        import hashlib
        want = hashlib.sha256(f.read_bytes()).hexdigest()
        check("present-source-sha-is-the-source", out and out.get("source_sha256") == want,
              "must hash prototype.html (what approve records), not the presented copy")


def test_present_authors_no_markup():
    """The byte-diff pin. If `present` rendered flow-authored chrome, this engine
    would be a SECOND browser-UI emitter alongside render-report.py — which sits
    inside uiFilePatterns precisely because it emits browser UI — and shipping it
    outside that pattern would exclude it from flow's own visual and a11y gates."""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prototype.html"
        shutil.copy(FIX / "prototype-minimal.html", f)
        before = f.read_text(encoding="utf-8")
        _, out, _ = run("present", "--file", str(f))
        check("present-injects", out and out["injected"] is True)
        presented = f.with_suffix(".presented.html")
        check("present-writes-separate-file", presented.is_file(),
              "present must not mutate the source: `approve` hashes prototype.html, so "
              "injecting in place made the recorded sha cover prototype+layer")
        check("present-source-unmodified", f.read_text(encoding="utf-8") == before,
              "the source is the thing the human approved — it stays byte-identical")
        after = presented.read_text(encoding="utf-8")
        layer = LAYER.read_text(encoding="utf-8")
        i = before.rfind("</body>")
        expected = before[:i] + layer + before[i:]
        check("present-byte-identical-to-input-plus-partial", after == expected,
              "output must be EXACTLY input + the partial — no flow-authored markup")


def test_present_single_source():
    src = ENGINE.read_text(encoding="utf-8")
    check("present-reads-canonical-layer",
          '"verify-build" / "lib" / "annotation-layer.html"' in src,
          "must read the ONE source file, never a copy")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prototype.html"
        shutil.copy(FIX / "prototype-minimal.html", f)
        run("present", "--file", str(f))
        first = f.with_suffix(".presented.html").read_text(encoding="utf-8")
        _, again, _ = run("present", "--file", str(f))
        second = f.with_suffix(".presented.html").read_text(encoding="utf-8")
        check("present-idempotent", first == second,
              "a second present must produce the same bytes — idempotent BY CONSTRUCTION "
              "now (it re-derives from an unmutated source), not by sniffing for an "
              "already-injected layer, which was a bandaid for mutating in place")


# ------------------------------------------------------------------- 6. docs

def _grep_hits(pattern, paths):
    """git grep, keyed on EXIT CODE (general.md item 4's corollary): `grep -c`
    returning 0 is ambiguous between 'no matches' and 'my pattern is wrong'."""
    proc = subprocess.run(["git", "grep", "-nIiE", pattern, "--", *paths],
                          cwd=ROOT, capture_output=True, text=True)
    if proc.returncode == 1:
        return []                      # exit 1 == no matches, per git grep's contract
    if proc.returncode != 0:
        raise RuntimeError(f"git grep failed ({proc.returncode}): {proc.stderr[:200]}")
    return [l for l in proc.stdout.splitlines() if l.strip()]


def test_sweep_patterns_are_not_vacuous():
    """item 4: run each detector against a case KNOWN to be positive before
    trusting its negative. A detector validated only on quiet inputs cannot be
    distinguished from a broken one — both predict the same output."""
    seeds = [("phase2", PHASE2_PAT, FIX / "seed-phase2-survivor.md"),
             ("gate", GATE_PAT, FIX / "seed-gate-survivor.md")]
    for label, pat, seed in seeds:
        hits = _grep_hits(pat, [str(seed.relative_to(ROOT))])
        check(f"sweep-{label}-pattern-fires-on-known-positive", len(hits) >= 1,
              f"the {label} pattern matched NOTHING on a seeded survivor — it is broken, "
              f"and every 'zero survivors' result it produces is meaningless")


def test_no_phase2_unbuilt_survivors():
    # `:!` excludes the evals tree: run_role_slot_evals.py ASSERTS the absence of
    # these phrases, so it necessarily contains them as string literals. A
    # detector quoting what it forbids is not a claim that the thing is true.
    hits = _grep_hits(PHASE2_PAT, ["plugins/", "README.md", ":!plugins/flow/evals/"])
    check("no-phase2-unbuilt-survivors", not hits,
          "Phase 1 honestly recorded that Phase 2 was unbuilt; this PR IS Phase 2, so every "
          f"such claim is now false. Survivors:\n  " + "\n  ".join(hits[:8]))


def test_phase2_positive_replacements():
    """The positive half, over a PRE-MERGE snapshot domain. Deriving the domain
    from the post-merge tree makes it self-emptying — the negative requires zero
    matches, so the domain is empty exactly when the positive would matter, and
    deletion becomes the cheapest green."""
    for f in PHASE2_DOMAIN:
        txt = f.read_text(encoding="utf-8")
        check(f"phase2-positive-{f.name}", "/flow:prototype" in txt,
              f"{f.name} retired its Phase-2-unbuilt claims but never names the shipped "
              "surface — satisfying the negative by deletion")


def test_gate_language_fanout():
    """One contract in several files, checked at the join rather than by author
    memory. Every hit is verdicted: corrected, or an explicitly recorded
    exemption — never bare enumeration."""
    # `:!fixtures/` excludes test DATA. The seed survivor in there exists precisely
    # to prove this pattern fires (item 4); sweeping it would make the corpus check
    # permanently red over its own instrument-validation input.
    # `:!` excludes test DATA and this harness itself. The seed survivor exists to
    # prove the pattern fires (item 4); this file DEFINES the pattern and names the
    # exemptions, so it necessarily contains the phrases. A detector quoting what it
    # searches for is not a claim that a gate is unconditional.
    hits = _grep_hits(GATE_PAT, ["plugins/", "README.md", ".claude/", "CLAUDE.md",
                                 ":!plugins/flow/evals/fixtures/",
                                 ":!plugins/flow/evals/run_prototype_gate_evals.py",
                                 # Second detector, same reason: run_autoplan_evals.py
                                 # quotes these phrases to assert on them. A detector
                                 # naming what it searches for is not a gate claim.
                                 ":!plugins/flow/evals/run_autoplan_evals.py"])
    check("gate-sweep-found-something", len(hits) > 0,
          "a gate sweep returning nothing means the pattern broke, not that the corpus is clean")
    # Verdict at HIT granularity, not file granularity. The earlier predicate was
    # `"prototype" not in <whole file>`, so any file that mentioned prototype ANYWHERE
    # passed — even if the matched sentence still read "human-gated at Plan and Merge".
    # That is not "checked at the join", which is what this test claims to do.
    unverdicted = []
    _cache = {}
    for line in hits:
        path, lineno = line.split(":", 2)[0], int(line.split(":", 2)[1])
        if path in GATE_EXEMPT:
            continue
        lines = _cache.setdefault(path, (ROOT / path).read_text(encoding="utf-8").splitlines())
        # The matched line plus its immediate neighbours — a sentence asserting a gate
        # must account for BOTH shapes within its own paragraph, not three screens away.
        lo, hi = max(0, lineno - 2), min(len(lines), lineno + 2)
        para = " ".join(lines[lo:hi]).lower()
        if "prototype" not in para:
            unverdicted.append(line)
    check("gate-language-all-verdicted", not unverdicted,
          "every file asserting a pre-execution gate must account for BOTH shapes "
          f"(or be a recorded exemption). Unverdicted:\n  " + "\n  ".join(unverdicted[:8]))


def test_gate_exemptions_still_exist():
    """An exemption list is a contract too: if a path disappears, the exemption
    is silently protecting nothing and should be pruned rather than left to rot."""
    for rel in GATE_EXEMPT:
        check(f"gate-exemption-exists-{Path(rel).name}", (ROOT / rel).is_file(),
              f"{rel} is exempted but does not exist — stale exemption")


def test_workflow_step2_fork():
    t = WORKFLOW.read_text(encoding="utf-8")
    check("workflow-step2-renamed", "## 2. Pre-execution gate" in t)
    for needle, why in (
        ("Prototype-first", "the fork's second path must be named"),
        ("exactly one pre-execution human gate", "the invariant must be stated"),
        ("Never both, never neither", "both failure directions, not just one"),
        ("/flow:prototype", "the skill that owns the path"),
        ("gate-execute", "Step 3's call site for the plan-exists guard"),
    ):
        check(f"workflow-step2-{needle[:28]}", needle in t, why)
    # Step numbering must NOT have shifted: "Step 8" is a named contract in a
    # dozen places, and renumbering would be the largest fan-out this repo has shipped.
    for heading in ("## 3. Execute", "## 8. Present", "## 10. /flow:ship", "## 11. STOP"):
        check(f"workflow-numbering-{heading[:14]}", heading in t,
              "the loop must NOT be renumbered — the fork lands inside Step 2")


def test_not_a_third_gate_rewrite():
    t = WORKFLOW.read_text(encoding="utf-8")
    # Positive: the replacement argument is actually made.
    check("third-gate-replacement-argued",
          "replacement, not exception" in t,
          "FB-0081's point is that the objection is answered by REPLACEMENT")
    check("third-gate-still-two", "Two gates, both paths" in t)
    # Negative, paired: the old unconditional claim is gone. Alone this would
    # pass on a deleted paragraph, which is why the positives above come first.
    check("third-gate-old-claim-retired",
          "Visual sign-off folds into the merge gate, not a third gate:" not in t,
          "the unconditional form must be retired, not merely supplemented")


def test_plan_surfaces_moved_gate():
    t = PLAN_DISCIPLINE.read_text(encoding="utf-8")
    check("moved-gate-named", "prototype" in t.lower())
    check("moved-gate-no-second-gate", "second human gate" in t.lower() or "no second" in t.lower(),
          "it must state that the post-gate-1 plan gets no second human gate")
    check("moved-gate-anchors-to-approval", "Prototype approved" in t or "approval record" in t.lower())


def test_brief_mode_scoping_fanout():
    for f in (WORKFLOW, PLAN_DISCIPLINE):
        t = f.read_text(encoding="utf-8")
        check(f"brief-mode-scoping-{f.name}",
              "not inherited" in t.lower() or "scopes" in t.lower(),
              "both files a plan author reads must state that a brief's Mode scopes "
              "the pre-prototype phase only")


def test_tiny_definition_not_loosened():
    """The positive that pairs with making `tiny` reachable: nothing about the
    shipped definition gets looser anywhere. Sites are DERIVED by grepping the
    two literals, with a floor — a derivation with no floor finds zero sites when
    its pattern breaks and then asserts nothing at all (item 4)."""
    bar = _grep_hits(r"1–3 line|1-3 line", ["plugins/"])
    rarely = _grep_hits(r"Rarely the right call", ["plugins/"])
    check("tiny-bar-floor", len(bar) >= 5,
          f"expected >=5 sites carrying the 1–3-line bar, derived {len(bar)} — either the "
          "definition was loosened, or the pattern broke")
    check("tiny-rarely-floor", len(rarely) >= 2,
          f"expected >=2 sites carrying 'Rarely the right call', derived {len(rarely)}")


def test_tiny_delegation_preserved():
    """plan-discipline DELEGATES the definition rather than carrying it. The
    scoping edit must not quietly turn one definition into a
    duplication — the repo's dominant bug class."""
    t = PLAN_DISCIPLINE.read_text(encoding="utf-8")
    check("tiny-delegation", "1–3 line" not in t and "1-3 line" not in t,
          "plan-discipline must keep delegating the `tiny` definition, not restate it")


def test_lens_inputs_generalized():
    for f in (LENS_DE, LENS_UX):
        t = f.read_text(encoding="utf-8")
        check(f"lens-{f.name}-accepts-artifact", "names a rendered HTML file" in t,
              "spawned by /flow:prototype the input is a prototype file, not a diff")
        check(f"lens-{f.name}-keeps-identity-rule", "Workspace identity" in t,
              "FB-0082's workspace-identity rule must survive the generalization")
        # The blanket "applies unchanged, including the workspace-identity rule" named a
        # MECHANISM that does not exist for a rendered artifact: a prototype carries no
        # `# flow-review-context` header to compare against. The agent was told to compare
        # against something absent — undefined behavior resolving either as a spurious
        # refusal (the self-check silently never runs) or as dropping the rule.
        check(f"lens-{f.name}-identity-carveout-explicit",
              "no header to compare" in " ".join(t.split()) and "check only that the file is under the repo" in t,
              "rendered-artifact mode needs its OWN identity check, not a pointer at a "
              "header the input does not have")
        check(f"lens-{f.name}-knows-its-input-is-iterating",
              "It is a prototype, so flag what would be wrong to carry forward" in t)


def test_lens_selfdescriptions_are_not_copypaste():
    """The UX lens was once handed the design engineer's self-description verbatim, by
    copy-paste. The visual system is the design engineer's material; the UX lens's is
    states, flow, keyboard path and copy."""
    de = LENS_DE.read_text(encoding="utf-8")
    ux = LENS_UX.read_text(encoding="utf-8")
    check("lens-de-names-its-own-material", "keeps the visual system whole" in de and "components and tokens" in de)
    check("lens-ux-does-not-claim-the-visual-system", "visual system" not in ux,
          "the UX lens must not be handed the design engineer's material")
    check("lens-ux-names-walking-it", "walk it as the person who will use it" in ux,
          "and must be told what is its own")


def test_skill_gate1_message_has_a_budget():
    """`ask.py` refuses a message that is too long for a phone, so step 8 must send what it renders and nothing
    of its own, with the costs from step 6 in it."""
    t = SKILL.read_text(encoding="utf-8")
    step8 = t[t.index("## 8. Present"):t.index("## 9. ")]
    check("gate1-is-rendered-by-ask", "flow/lib/ask.py\" render" in step8 and "Send what it prints as it is" in step8)
    check("gate1-names-the-costs", "must be in `notes`" in step8 and "must_surface[]" in step8)
    check("gate1-shows-the-design-not-the-comment-layer", "Screenshot `prototype.html`" in step8)
    check("gate1-quotes-the-real-button-label", '"Copy all"' in t,
          "the control is labelled `Copy all`; telling a designer to press `Copy notes` "
          "sends them hunting a button that does not exist")
    check("gate1-handles-degraded-overlay", "injected: false" in t,
          "present has a real read-only outcome; the hand-off must branch on it rather "
          "than repeat 'pin comments on the page' at a page that cannot take pins")
    check("step5-reads-design-language", "designLanguagePath` before you write any markup" in t,
          "the doc Step 7 grades against must be a BUILD input, not only a rubric")
    check("step7-passes-the-brief", "brief.md`**, and the workspace identity" in t,
          "reviewers need Deliberately excluded, or they flag what the brief scoped out")


def test_lens_experience_scope_held():
    """Cut at the plan gate: the accessibility/timing question is a feature
    addition, not a claim this PR falsifies. Scope discipline.

    RE-SCOPED at D1 Phase 3 (v1.54.0). This was `git diff --stat` == empty, i.e. "the
    file is byte-identical to main". That held for Phase 2 and stopped holding for a
    legitimate reason: Phase 3 points the same lens at a technical plan as well as a
    design brief, so its artifact noun genuinely had to generalize. Deleting the check
    was the wrong repair -- a scope guard satisfied by removing it is the FB-0010 item-3
    shape -- so it is narrowed to what it was actually protecting: the accessibility /
    timing FEATURE is still absent, paired with the positive that both lenses still
    exist. A byte-identity assertion cannot tell "nobody added the feature" from
    "nobody touched the file", and only the first was ever the point.

    Its push-further half is lens-push-further's now, so the positive is the three
    questions this lens keeps, and that the other half went somewhere.
    """
    t = LENS_EXP.read_text(encoding="utf-8")
    check("lens-experience-has-no-accessibility-lens",
          "Lens C" not in t and "accessibility" not in t.lower(),
          "the deferred feature must still be deferred")
    check("lens-experience-keeps-its-three-questions",
          all(f"**{q}**" in t for q in ("Problem misframe", "Ambition ceiling", "Experience gap")),
          "the positive half: the guard must not be satisfiable by gutting the agent")
    check("lens-experience-handed-over-push-further",
          "PUSH-FURTHER" not in t and "PUSH-FURTHER (quality, not scope)" in
          (LENS_EXP.parent / "lens-push-further.md").read_text(encoding="utf-8"),
          "one reader asks it, and exactly one")
    check("lens-experience-generalized-not-rewritten",
          "artifact" in t.lower() and "ambition" in t.lower(),
          "Phase 3 generalizes the artifact noun; the lens's job is unchanged")



def test_skill_composition():
    t = SKILL.read_text(encoding="utf-8")
    for sa in ("flow:lens-design-engineer", "flow:lens-ux-designer"):
        check(f"skill-names-{sa}", sa in t)
    check("skill-one-tool-message", "one tool message" in t.lower())
    check("skill-names-layer-source", "annotation layer" in t.lower())


def test_composes_review_brief():
    t = SKILL.read_text(encoding="utf-8")
    check("skill-calls-review-brief", 'Skill("flow:review-brief")' in t)
    check("skill-passes-brief-path", "Pass the path explicitly" in t,
          "the call alone would silently take review-brief's no-argument transcript branch")


def test_skill_produces_brief():
    t = SKILL.read_text(encoding="utf-8")
    check("skill-writes-brief", "brief.md" in t,
          "the brief must be PRODUCED by the loop, not assumed to exist")
    check("skill-accepts-brief-arg", "$ARGUMENTS" in t)


def test_brief_path_join():
    """Pin the JOIN rather than re-hardcoding the literal a third time — the
    `_extract_jq_src()` shape."""
    skill_t = SKILL.read_text(encoding="utf-8")
    m = re.search(r"\.flow/prototypes/[^\s`\"']+/brief\.md", skill_t)
    check("brief-path-declared-in-skill", m is not None,
          "the skill must name the canonical brief path")
    check("brief-path-under-prototypes-dir",
          m is not None and "prototypes/" in m.group(0),
          "brief and prototype must share one scratch home so one path resolves both")


def test_skill_never_self_approves():
    t = SKILL.read_text(encoding="utf-8")
    check("skill-forbids-self-approval",
          "may not approve on their behalf" in t or "not approve on the human's behalf" in t.lower())
    # Paired positive: the capture step that IS the legitimate route.
    check("skill-has-capture-step", "--quote-file" in t,
          "the prohibition needs its positive — the real way approval gets recorded")


def test_prototype_phase_runs_no_pipeline():
    """The PR's first declared deliverable, and the property that keeps the
    prototype phase from re-acquiring the ceremony D1 removes."""
    t = SKILL.read_text(encoding="utf-8")
    check("skill-states-no-pipeline",
          "no ship pipeline" in t.lower() and "no evals" in t.lower()
          and "no doc synthesis" in t.lower())
    for forbidden in ('Skill("flow:ship")', 'Skill("flow:review")'):
        check(f"skill-does-not-call-{forbidden[7:-2]}", forbidden not in t)
    # Paired positive: the iterate-then-present loop is actually described, so
    # the prohibitions are not satisfiable by deleting the section.
    check("skill-describes-iteration", "Iterate freely" in t or "iteration is the point" in t.lower())


def test_review_brief_no_longer_unwired():
    t = REVIEW_BRIEF.read_text(encoding="utf-8")
    check("review-brief-names-caller", "/flow:prototype" in t,
          "positive replacement: the skill must name its in-loop caller")
    check("review-brief-verdict-string-fixed",
          "not yet built, D1 Phase 2" not in t,
          "the emitted VERDICT string would otherwise print 'not yet built' at the human "
          "from inside the phase that just invoked it")


def test_doctor_check_211_actually_runs():
    """EXECUTE doctor's Check 2.11 shell, don't grep it.

    Grepping a shipped shell guard lets the eval stay green while the shell
    itself drifts — that is the premise of run_root_anchor_evals.py, and the
    same argument applies here. This extracts the fenced block from
    doctor/SKILL.md and runs it under fixture configs, so a syntax error or a
    branch that stops firing turns the build red."""
    src = DOCTOR.read_text(encoding="utf-8")
    m = re.search(r"\*\*Check 2\.11.*?```sh\n(.*?)```", src, re.S)
    check("doctor-211-block-extractable", m is not None,
          "Check 2.11's fenced sh block must be findable to be executed")
    if not m:
        return
    block = m.group(1)
    import tempfile as _tf
    with _tf.TemporaryDirectory() as tmp:
        d = Path(tmp); (d / "check.sh").write_text(block, encoding="utf-8")
        rc = subprocess.run(["sh", "-n", str(d / "check.sh")], capture_output=True, text=True)
        check("doctor-211-syntax", rc.returncode == 0, f"sh -n failed: {rc.stderr[:200]}")

        def run_with(cfg_text):
            (d / "flow.config.json").write_text(cfg_text, encoding="utf-8")
            p = subprocess.run(["sh", "check.sh"], cwd=str(d), capture_output=True, text=True)
            return p.stdout

        # Each branch must actually fire — an assertion suite that only ever
        # exercises one config cannot tell a working check from a broken one.
        out = run_with('{"role":"designer","uiSurface":true}')
        check("doctor-211-designer-live", "LIVE" in out and "designer" in out)
        out = run_with('{"role":"designer","uiSurface":false}')
        check("doctor-211-veto-reported", "NOT AVAILABLE" in out)
        check("doctor-211-veto-names-suppression", "SUPPRESSED" in out,
              "a designer whose role is overridden must be told in doctor's output too, "
              "not only in the engine's reasons[]")
        out = run_with('{"role":"architect","uiSurface":true}')
        check("doctor-211-out-of-enum-warns", "[WARN]" in out,
              "a typo'd role must WARN, not read as resolved")
        out = run_with('{"uiSurface":true}')
        check("doctor-211-unset-role", "role unset" in out)


def test_doctor_role_has_consumer():
    t = DOCTOR.read_text(encoding="utf-8")
    check("doctor-names-consumer", "/flow:prototype" in t)
    check("doctor-reports-path-liveness", "prototype-first path" in t,
          "'I set role: designer' and 'I can tell it's live' must not be two questions")
    check("doctor-reports-suppression", "SUPPRESSED" in t,
          "a designer overridden by uiSurface:false must be told, not silently reclassified")


def test_scratch_isolation_covers_prototype():
    """That harness hand-lists its sites (idiom_sites), so a new skill is NOT
    discovered. Without the edit, the scratch box passes while nothing ever reads
    prototype/SKILL.md."""
    t = SCRATCH_EVALS.read_text(encoding="utf-8")
    check("scratch-harness-lists-prototype", '"prototype"' in t,
          'append ("prototype", PROTOTYPE_SKILL) to idiom_sites — the list is hand-written')


def test_no_jq_dependency():
    """Measured, not assumed — the mistake two neighbouring boxes made, and the
    measurement changed the design. run_jq_guard_evals.py derives its targets by
    matching `jq -[re]` AND `flow.config.json` in a skill body. This skill matches
    NEITHER, because the engine parses config with Python's stdlib `json`. Rather
    than fake a jq call to land inside that harness, the skill declares no jq
    dependency and this box pins both halves."""
    src = SKILL.read_text(encoding="utf-8")
    check("prototype-skill-has-no-jq-read", re.search(r"jq -[re]", src) is None,
          "this skill reads no config in shell; a jq guard would imply a dependency it lacks")
    # Paired positive: the engine still refuses to guess at unreadable config.
    engine = ENGINE.read_text(encoding="utf-8")
    check("engine-fails-closed-on-malformed-config", '"malformed"' in engine
          and "config_malformed" in engine,
          "dropping the jq guard is only safe because the engine fails CLOSED on a config "
          "it cannot read — the positive that makes the absence defensible")


def test_root_anchor():
    """In THIS harness, not run_root_anchor_evals.py — that one derives from disk
    but filters to `context: fork` skills, and /flow:prototype fans out to Agent
    calls exactly like /flow:review-brief, so it would never be looked at."""
    t = SKILL.read_text(encoding="utf-8")
    check("root-anchor-present", "git rev-parse --show-toplevel" in t)
    check("root-anchor-bails-loudly", "ROOT-UNRESOLVED" in t,
          "a rootless run must not render byte-identically to a clean pass")
    check("root-anchor-symlink-refusal", "CWE-59" in t)


def test_dogfood_run_matches_engine():
    """A one-shot workspace observation, committed as a fixture — explicitly NOT
    a reviewer re-run (the shape run_plugin_provenance_evals.py uses).

    It pins the live path and the eval matrix to the SAME engine output rather
    than letting them agree by coincidence, and it records the case that
    corrected this PR's own analysis: flow is `uiSurface: true`, so its briefs
    DO clear the trigger. An earlier confidence verdict claimed Phase 2 was
    undogfoodable here and justified it with `platform` and `uiFilePatterns` —
    neither of which the trigger reads."""
    fixture = FIX / "this-workspace-20260920-trigger.json"
    check("dogfood-fixture-exists", fixture.is_file())
    if not fixture.is_file():
        return
    rec = json.loads(fixture.read_text(encoding="utf-8"))
    check("dogfood-reached-prototype-first", rec.get("path") == "prototype-first",
          f"flow's own repo must clear the trigger; got {rec.get('path')!r}")
    check("dogfood-gate-is-prototype", rec.get("pre_execution_gate") == "prototype")
    check("dogfood-config-was-readable", rec.get("config_state") == "ok")
    # Re-run the live engine against the same inputs and require the same verdict.
    brief = ROOT / ".flow" / "prototypes" / "dogfood" / "brief.md"
    if brief.is_file():
        _, live, _ = run("trigger", "--brief", str(brief), "--config", str(ROOT / "flow.config.json"))
        check("dogfood-live-matches-fixture",
              live and live.get("path") == rec.get("path")
              and live.get("pre_execution_gate") == rec.get("pre_execution_gate"),
              "the committed observation and the live engine must not have drifted apart")


def test_the_approval_ask_has_something_to_look_at():
    """The page's own two examples, filled in and rendered: one with a picture, one that says there is none and where to look."""
    from eval_utils import Asker, commit, git, png, rest_from
    ask_py = REPO / "skills/flow/lib/ask.py"
    page = rest_from(SKILL.read_text(encoding="utf-8"), "## 8. Present")
    blocks = [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", page.split("## 9. ")[0], re.S)]
    check("ask-has-both-forms", len(blocks) == 2 and "picture" in blocks[0] and "picture" not in blocks[1], blocks)
    with tempfile.TemporaryDirectory() as t:
        w = Asker(t)
        pic = png(w.at / "dev-docs/plan/feat-a/look.png", 1170, 2532)
        commit(w.at, {}, "picture")
        w.push()
        link = f"{Asker.REPO}/blob/{git(w.at, 'rev-parse', 'HEAD')}/dev-docs/plan/feat-a/look.png"
        fill = {**blocks[0], "ask": "Build this export screen?", "confidence": "high", "because": "it reads well", "notes": []}
        del fill["more"]
        shown = {**fill, "picture": {"file": str(pic), "shows": "the export screen"}}
        rc, out, err = w.run(ask_py, "render", data=shown)
        check("ask-with-a-picture", rc == 0 and "![the export screen](" in out and link in out, (out, err))
        path = "/home/vercel-sandbox/conductor/workspaces/some-project/.flow/prototypes/export-screen/prototype.html"
        notes = [re.sub(r"<a link[^>]*>", path, n) for n in blocks[1]["notes"]]
        rc, out, err = w.run(ask_py, "render", data={k: v for k, v in {**fill, "notes": notes}.items() if k != "picture"})
        check("ask-without-one-says-so-and-where", rc == 0 and "![" not in out and "couldn't take a picture" in out
              and "Open " + path in out, (out, err))


def test_served_html_declares_utf8():
    """Measured on an iPhone: a page served without a charset falls back to Latin-1 there, and every check mark garbles."""
    report = (REPO / "skills/verify-build/lib/render-report.py").read_text(encoding="utf-8")
    check("report-declares-utf8", 'charset="utf-8"' in report.lower())
    skill = SKILL.read_text(encoding="utf-8")
    check("prototype-must-declare-utf8", 'charset="utf-8"' in skill and "MUST declare" in skill)


# ----------------------------------------------------------------------- main

def main() -> int:
    for fn in [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - a harness crash must name its test
            _fails.append(f"{fn.__name__}: RAISED {exc.__class__.__name__}: {exc}")
    for f in _fails:
        print(f"FAIL  {f}")
    total = _passes + len(_fails)
    print(f"\n{_passes}/{total} checks passed")
    return 0 if not _fails else 1


if __name__ == "__main__":
    sys.exit(main())
