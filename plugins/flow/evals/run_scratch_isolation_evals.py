#!/usr/bin/env python3
"""
Regression harness for repo-local scratch + handoff stamping (FB-0082).

Two bugs shipped undetected because nothing here exercised them:

  * FORK TRANSPORT — a forked skill cannot see a /tmp handoff the parent wrote, so
    the skip audit (now part of /flow:review) read "no stage report to audit" on every
    ship from v1.13.0 to v1.22.0 and the whole gate no-opped silently.
  * CONCURRENT SESSIONS — /tmp/flow-* is one global namespace, so two sessions on two
    projects clobber each other's reviewer inputs (observed: a staff-review lens handed
    another project's diff).

Cases:
  scratch-*   the SHIPPED shell idiom, extracted and EXECUTED: repo-local, per-worktree,
              detached fallback, self-ignoring, concurrent-two-repos isolation. Tested
              via shell, not a Python twin -- an earlier draft tested a parallel Python
              resolver and passed while the shell path production runs was missing the
              self-ignore entirely.
  stamp-*     stamp/check semantics, incl. the four DISTINCT statuses (ok/absent/
              invalid/stale) and fail-closed on an absent stamp.
  contract-*  every shipped scratch site uses the canonical repo-local idiom, and no
              cross-boundary /tmp/flow-* write survives (FB-0010 grep-first defense).
  ci-*        this harness is wired into ci.yml (FB-0056 orphaned-harness lesson).

Stdlib only. Python 3.7+.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).parent
FLOW = HERE.parent
SCRATCH_PY = FLOW / "scripts" / "flow_scratch.py"
SHIP_SKILL = FLOW / "skills" / "ship" / "SKILL.md"
VERIFY_SKILL = FLOW / "skills" / "verify-build" / "SKILL.md"
REVIEW_BRIEF_SKILL = FLOW / "skills" / "review-brief" / "SKILL.md"
PROTOTYPE_SKILL = FLOW / "skills" / "prototype" / "SKILL.md"
AUDIT_COVERAGE_SKILL = FLOW / "skills" / "audit-coverage" / "SKILL.md"
AUTOPLAN_SKILL = FLOW / "skills" / "autoplan" / "SKILL.md"
SCHEMA = FLOW / "schema" / "flow.config.schema.json"
REPO = FLOW.parent.parent
CI = REPO / ".github" / "workflows" / "ci.yml"

_fails = []
_total = 0


def check(label, cond, detail=""):
    global _total
    _total += 1
    if cond:
        print(f"PASS  [{label}]")
    else:
        print(f"FAIL  [{label}] {detail}")
        _fails.append(label)


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)


def seed_repo(path, branch="main"):
    """A minimal repo with a resolvable origin/<branch>, mirroring run_merge_status_evals."""
    git(path, "init", "-q", "-b", branch)
    git(path, "config", "user.email", "t@t")
    git(path, "config", "user.name", "t")
    (Path(path) / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "base")
    git(path, "update-ref", f"refs/remotes/origin/{branch}", "HEAD")
    return path


def run_py(args, cwd):
    return subprocess.run(
        [sys.executable, str(SCRATCH_PY), *args],
        capture_output=True, text=True, cwd=str(cwd), check=False,
    )


# --------------------------------------------------------------------------- scratch
SHELL_IDIOM = (
    'FLOW_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)\n'
    '[ -n "$FLOW_ROOT" ] && FLOW_SCRATCH="$FLOW_ROOT/.flow" || FLOW_SCRATCH="${TMPDIR:-/tmp}/flow-detached"\n'
    'mkdir -p "$FLOW_SCRATCH"\n'
    '[ -f "$FLOW_SCRATCH/.gitignore" ] || printf \'# Created by flow. Ephemeral scratch; never committed.\\n*\\n\' > "$FLOW_SCRATCH/.gitignore"\n'
    'printf %s "$FLOW_SCRATCH"\n'
)


def resolve_via_shell(cwd):
    """Run the SHIPPED shell idiom, not a Python re-implementation.

    This distinction is load-bearing. An earlier version of this harness tested a
    parallel `flow_scratch.py` resolver, which passed while the shell path that
    production actually runs went unexercised -- and that path was missing the
    self-ignore entirely. Test the thing that ships.
    """
    r = subprocess.run(["bash", "-c", SHELL_IDIOM], capture_output=True, text=True,
                       cwd=str(cwd), check=False)
    return r.stdout.strip()


def test_scratch():
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        seed_repo(a)
        seed_repo(b)

        pa = resolve_via_shell(a)
        pb = resolve_via_shell(b)
        check("scratch-repo-local", pa.endswith("/.flow") and str(Path(a).name) in pa,
              f"expected a repo-local .flow under {a}, got {pa}")

        # THE concurrent-session property: two projects, two scratch dirs, no sharing.
        check("scratch-two-repos-isolated", pa != pb, f"both repos resolved to {pa}")

        # Self-ignoring, so flow never dirties a consumer's git status. Asserted against
        # the SHELL path because that is the one every skill actually runs.
        check("scratch-self-ignores", (Path(pa) / ".gitignore").is_file(),
              "the shell idiom must create .flow/.gitignore")
        st = subprocess.run(["git", "-C", a, "status", "--porcelain"],
                            capture_output=True, text=True).stdout
        check("scratch-clean-status", ".flow" not in st,
              f"scratch dir must not appear in git status, got: {st!r}")

        # Detached (no repo) must not silently produce a repo-shaped shared path.
        with tempfile.TemporaryDirectory() as nonrepo:
            pn = resolve_via_shell(nonrepo)
            check("scratch-detached-distinct", not pn.endswith("/.flow") and "flow-detached" in pn,
                  f"detached run must fall back to a flow-detached path, got {pn}")


# ---------------------------------------------------------------------------- stamp
def test_stamp():
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        seed_repo(a)
        seed_repo(b)
        stamp_a = json.loads(run_py(["stamp"], a).stdout)
        stamp_b = json.loads(run_py(["stamp"], b).stdout)
        check("stamp-fields", set(stamp_a) == {"repo", "branch", "head"}, str(stamp_a))
        check("stamp-distinguishes-repos", stamp_a["repo"] != stamp_b["repo"],
              "two repos must not share a stamp")

        h = Path(a) / ".flow" / "h.json"
        h.parent.mkdir(parents=True, exist_ok=True)

        h.write_text(json.dumps({"flow_stamp": stamp_a, "stages": []}), encoding="utf-8")
        r = run_py(["check", str(h)], a)
        check("stamp-ok", r.returncode == 0 and json.loads(r.stdout)["status"] == "ok", r.stdout)

        # A handoff from the OTHER project must be refused, not read.
        h.write_text(json.dumps({"flow_stamp": stamp_b, "stages": []}), encoding="utf-8")
        r = run_py(["check", str(h)], a)
        out = json.loads(r.stdout)
        check("stamp-foreign-refused", r.returncode == 2 and out["status"] == "stale", r.stdout)
        check("stamp-foreign-names-mismatch", "does not match this workspace" in out["reason"],
              out["reason"])

        # Fail CLOSED: no stamp at all is refused (cannot prove ownership).
        h.write_text(json.dumps({"stages": []}), encoding="utf-8")
        r = run_py(["check", str(h)], a)
        check("stamp-absent-stamp-refused", json.loads(r.stdout)["status"] == "stale", r.stdout)

        # A stale HEAD in the SAME repo is refused too (namespacing alone can't catch this).
        (Path(a) / "b.py").write_text("y = 2\n", encoding="utf-8")
        git(a, "add", "-A")
        git(a, "commit", "-q", "-m", "advance")
        h.write_text(json.dumps({"flow_stamp": stamp_a, "stages": []}), encoding="utf-8")
        r = run_py(["check", str(h)], a)
        check("stamp-stale-head-refused", json.loads(r.stdout)["status"] == "stale", r.stdout)

        # A symlinked spelling of the SAME repo root must NOT read as a mismatch. Both
        # sides normally derive the path from `git rev-parse`, but a symlinked worktree (or
        # macOS /var -> /private/var) can yield two spellings; a false stamp_error would
        # route a clean PR to draft, and a gate that cries wolf gets waived by habit.
        link = Path(a).parent / (Path(a).name + "-link")
        try:
            link.symlink_to(a)
        except (OSError, NotImplementedError):
            link = None
        if link is not None:
            # Re-derive: an earlier case advanced HEAD, so stamp_a is legitimately stale
            # and would mask what this case is actually testing.
            stamp_link = json.loads(run_py(["stamp"], a).stdout)
            stamp_link["repo"] = str(link)
            h.write_text(json.dumps({"flow_stamp": stamp_link, "stages": []}), encoding="utf-8")
            r = run_py(["check", str(h)], a)
            check("stamp-symlink-not-a-mismatch",
                  json.loads(r.stdout)["status"] == "ok", r.stdout)
            link.unlink()

        # The four statuses must stay DISTINCT — collapsing them is the original bug.
        r = run_py(["check", str(Path(a) / ".flow" / "nope.json")], a)
        check("stamp-absent-distinct", json.loads(r.stdout)["status"] == "absent", r.stdout)
        bad = Path(a) / ".flow" / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        r = run_py(["check", str(bad)], a)
        check("stamp-invalid-distinct", json.loads(r.stdout)["status"] == "invalid", r.stdout)


# ------------------------------------------------------- fork-skill roster (FB-0142)
def test_fork_skill_roster():
    """Every `context: fork` skill that can't find flow when CLAUDE_PLUGIN_ROOT is unset is
    on a named ledger.

    The one ported skill was the skip audit. /flow:review replaced it, is no fork, and
    runs its script from ${CLAUDE_PLUGIN_ROOT} alone; run_review_evals.py executes that
    in a repo that brings its own hostile copy.
    """
    # The exemptions are a LEDGER OF KNOWN-BROKEN, not an approval. Each is a live
    # FB-0142 instance; audit-plan and audit-completion are the WORST of them (no
    # fallback at all, so an unset CLAUDE_PLUGIN_ROOT means extract_session.py never
    # runs and the reviewer audits an EMPTY session context, then reports "No issues
    # flagged"). Deleting a line here without porting the skill is how the class gets
    # quietly closed.
    EXEMPT = {
        "audit-plan": "FB-0142, UNPORTED + fail-OPEN: no fallback; unset CPR -> empty session context",
        "audit-completion": "FB-0142, UNPORTED + fail-OPEN: no fallback; unset CPR -> empty session context",
        "critique-plan": "FB-0142, UNPORTED: flow-repo-relative arm for extract_session + walk-pin-lint",
        "audit-coverage": "FB-0142, UNPORTED: flow-repo-relative arm for three libs",
    }
    forks = []
    for skill_md in sorted(FLOW.glob("skills/*/SKILL.md")):
        head = skill_md.read_text(encoding="utf-8", errors="replace").split("\n---", 1)[0]
        if any(ln.strip() == "context: fork" for ln in head.splitlines()):
            forks.append((skill_md.parent.name, skill_md))
    names = {n for n, _ in forks}
    # EXACT, not a floor. The sibling harness states the rule: "an exact count, not a
    # floor. A floor lets a future preamble be added WITHOUT a guard and still pass."
    # Derived from the ledger rather than hardcoded, so there is no number to go stale.
    check("roster-count-exact", len(forks) == len(EXEMPT),
          f"found {len(forks)} `context: fork` skills on disk but the ledger accounts for "
          f"{len(EXEMPT)} ({sorted(n for n, _ in forks)}). A zero here would "
          "mean the scan itself is broken, making every assertion below vacuously true.")
    # A fork skill that is not on the ledger is an unreviewed instance.
    unaccounted = sorted(names - set(EXEMPT))
    check("roster-every-fork-skill-accounted", not unaccounted,
          f"fork skill(s) {unaccounted} are not listed as a known FB-0142 exemption. "
          "Prefer a skill that is no fork; if it must be one, add it to EXEMPT with the reason.")
    # And the ledger may not outlive the thing it describes: a retired or renamed skill
    # left on it would silently shrink the roster's coverage.
    stale = sorted(set(EXEMPT) - names)
    check("roster-no-stale-exemptions", not stale,
          f"EXEMPT names {stale}, which no longer exist as fork skills -- re-point or drop them")
    # Each exemption must still BE the thing it claims to be. If someone ports one of
    # these and forgets the ledger, this goes red rather than leaving a false claim.
    for name in sorted(EXEMPT):
        md = FLOW / "skills" / name / "SKILL.md"
        if not md.exists():
            continue
        body = md.read_text(encoding="utf-8", errors="replace")
        # NEGATIVE half: it has not grown the install-record arm.
        check(f"roster-exempt-still-unported-{name}",
              "installed_plugins.json" not in body,
              f"{name} now reads the install record, i.e. it HAS been ported -- take it "
              "off EXEMPT and execute the port in a test")
        # POSITIVE half, and it is the load-bearing one (general.md item 3 + the CV1
        # corollary). The negative above pins ONE mechanism's literal, so a port that
        # sources a shared helper -- the ci-gate.sh / verify-pr-body.sh idiom this repo
        # already prefers for "four copies of one shell sequence" -- would never contain
        # it, and the exemption would stay green while claiming the skill is unported.
        # The tripwire built to keep the class OPEN would be the thing asserting it.
        # What all four genuinely share is the broken shape itself: a python3 invocation
        # rooted directly at ${CLAUDE_PLUGIN_ROOT} with no root indirection. Any port
        # replaces that target with an $FPR-style variable, however the resolver is
        # spelled. (audit-plan/audit-completion have NO plugins/flow literal at all --
        # they have no fallback -- so the obvious positive could not be spelled that way.)
        check(f"roster-exempt-still-has-broken-shape-{name}",
              "${CLAUDE_PLUGIN_ROOT}/" in body,
              f"{name} no longer invokes anything at a bare ${{CLAUDE_PLUGIN_ROOT}}/ path, "
              "so it appears PORTED by some mechanism -- take it off EXEMPT. "
              "(For audit-coverage, which has three helpers, read this as 'not FULLY "
              "ported' rather than 'not ported'.)")



# ------------------------------------------------------------------------- contract
def test_contracts():
    idiom = "git rev-parse --show-toplevel"

    # EVERY copy of the shell idiom. The idiom is
    # deliberately duplicated (a sourced helper is unreachable in Bash-tool fenced
    # blocks, where CLAUDE_PLUGIN_ROOT is unset), which is the same justified
    # duplication as the FB-0008 BASE-resolution block. Duplication is only safe
    # while something pins every copy — a guard covering 3 of 6 sites is the exact
    # fan-out-contradiction class this harness exists to prevent.
    idiom_sites = [("ship", SHIP_SKILL), ("verify", VERIFY_SKILL),
                   ("review-brief", REVIEW_BRIEF_SKILL),
                   ("prototype", PROTOTYPE_SKILL),
                   # 9th site, added with the Tier-2 argument channel (FB-0116). A guard
                   # covering 8 of 9 is the fan-out class this harness exists to prevent.
                   ("audit-coverage", AUDIT_COVERAGE_SKILL),
                   # 10th site (D1 Phase 3). Caught by /flow:security-review, not by this
                   # harness: autoplan shipped the ONLY `mkdir -p "$ROOT/.flow"` in the
                   # tree with no adjacent `[ -L ]` guard, and a hardcoded roster cannot
                   # notice a site nobody added to it. The roster is the fan-out defence
                   # AND the fan-out risk — adding a .flow writer means adding it here.
                   ("autoplan", AUTOPLAN_SKILL)]
    writers = {p for p in (FLOW / "skills").glob("*/SKILL.md") if 'FLOW_SCRATCH="' in p.read_text(encoding="utf-8")}
    check("contract-every-writer-is-listed", writers == {p for _, p in idiom_sites}, writers ^ {p for _, p in idiom_sites})
    for name, path in idiom_sites:
        t = path.read_text(encoding="utf-8")
        check(f"contract-{name}-idiom", idiom in t and '"$FLOW_SCRATCH/' in t,
              f"{path.name} must resolve a repo-local scratch dir via the canonical idiom")

    # The detached-fallback literal must agree across every shell copy AND the Python
    # module, or the two halves of the contract silently diverge.
    detached = "${TMPDIR:-/tmp}/flow-detached"
    py = SCRATCH_PY.read_text(encoding="utf-8")
    check("contract-detached-python", "flow-detached" in py,
          "flow_scratch.py must document the shell idiom's 'flow-detached' fallback")
    for name, path in idiom_sites:
        t = path.read_text(encoding="utf-8")
        if "flow-detached" in t:
            check(f"contract-{name}-detached-literal", detached in t,
                  f"{path.name} detached fallback must read exactly {detached}")

    # SHELL_IDIOM above is this harness's own copy, so drift between it and the SKILLs
    # would otherwise pass green — the same false-confidence shape this PR exists to
    # remove. Pin the one line that copy asserts behaviourally (the self-ignore) at
    # every site, so a SKILL that drops it fails here.
    for name, path in idiom_sites:
        t = path.read_text(encoding="utf-8")
        check(f"contract-{name}-self-ignores", '"$FLOW_SCRATCH/.gitignore"' in t,
              f"{path.name} must create .flow/.gitignore itself — the Python helper is "
              f"never called from these blocks, so a self-ignore only there never runs")

    # The CWE-59 refusal is the guard with the worst failure mode of the three (writes
    # land outside the repo), and it was the LAST to be pinned — FB-0100 added it for
    # ship-spike alone, i.e. 1 of 7 sites, the exact shape the comment above forbids.
    for name, path in idiom_sites:
        t = path.read_text(encoding="utf-8")
        check(f"contract-{name}-symlink-guard", 'if [ -L "$FLOW_SCRATCH" ]' in t,
              f"{path.name} must refuse to write scratch through a symlink (CWE-59) — "
              f"mkdir -p exits 0 on a symlink-to-dir and FOLLOWS it")

    # Run each site's own lines, from naming the folder to the self-ignore, in a repo whose branch planted links in `.flow/`.
    for name, path in idiom_sites:
        lines = path.read_text(encoding="utf-8").splitlines()
        ends = [i for i, line in enumerate(lines) if line.lstrip().startswith('[ -f "$FLOW_SCRATCH/.gitignore" ] ||')]
        check(f"contract-{name}-has-lines-to-run", bool(ends), str(path))
        for end in ends:
            start = max(i for i in range(end) if re.search(r'FLOW_SCRATCH="\$\w+/\.flow"', lines[i]))
            with tempfile.TemporaryDirectory() as away, tempfile.TemporaryDirectory() as repo:
                seed_repo(repo)
                scratch, mine, new = Path(repo) / ".flow", Path(away) / "mine", Path(away) / "new"
                scratch.mkdir()
                mine.write_text("mine")
                (scratch / ".gitignore").symlink_to(new)
                patch = "context.patch"
                (scratch / patch).symlink_to(mine)
                r = subprocess.run(["bash", "-c", "FLOW_ROOT=$PWD ROOT=$PWD ROOTP=$PWD\n" + "\n".join(lines[start:end + 1]) + f'\necho x > "$FLOW_SCRATCH/{patch}"'],
                                   cwd=repo, capture_output=True, text=True)
                check(f"contract-{name}-{end + 1}-planted-links-are-not-followed",
                      mine.read_text() == "mine" and not new.exists() and (scratch / ".gitignore").is_file()
                      and (scratch / patch).read_text() == "x\n", r.stdout + r.stderr)
    with tempfile.TemporaryDirectory() as away, tempfile.TemporaryDirectory() as repo:
        seed_repo(repo)
        scratch, mine, new = Path(repo) / ".flow", Path(away) / "mine", Path(away) / "new"
        lib = SHIP_SKILL.parent / "lib"
        scratch.mkdir()
        mine.write_text("mine")
        (scratch / ".gitignore").symlink_to(new)
        r = subprocess.run([sys.executable, str(lib / "manifest-triage.py"), "scratch-path", "--name", "a-finding.txt"],
                           cwd=repo, capture_output=True, text=True)
        check("contract-manifest-triage.py-planted-links-are-not-followed",
              r.returncode == 0 and mine.read_text() == "mine" and not new.exists() and (scratch / ".gitignore").is_file()
              and not (scratch / ".gitignore").is_symlink(), r.stdout + r.stderr)

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    props = schema["properties"]
    for slot, want in [("verifyFindingsPath", ".flow/verify-findings.json"),
                       ("verifyReportPath", ".flow/verify-report.html")]:
        check(f"contract-schema-{slot}", props[slot].get("default") == want,
              f"{slot} default is {props[slot].get('default')!r}, want {want!r}")

    # FB-0010: no cross-boundary /tmp/flow-* write may survive anywhere in the shipped
    # surface. Transient stderr captures inside one fenced block are exempt (named).
    # Exempt ONLY transients that never cross a fork boundary. Deliberately does NOT
    # include `flow-verify`: it matched nothing after this
    # PR migrated it, so leaving it here would pre-authorise a regression that
    # reintroduced the very cross-boundary handoff this check exists to catch.
    exempt = ("-err", "flow-detached", "flow-pr-body", "flow-sd-region")
    # Scan roots deliberately WIDER than the plugin's skills+agents. The first version of
    # this guard covered only those two, and `template/base/flow.config.json.example` --
    # the file every new consumer copies -- kept the old /tmp default past a green check.
    # A guard narrower than the contract it defends is the failure it is meant to catch.
    repo = FLOW.parent.parent
    roots = [FLOW / "skills", FLOW / "agents", FLOW / "schema", repo / "template"]
    survivors = []
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(list(root.rglob("*.md")) + list(root.rglob("*.json")) + list(root.rglob("*.example"))):
            if "evals/fixtures" in str(p):
                continue
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if "/tmp/flow-" not in line:
                    continue
                if any(e in line for e in exempt):
                    continue
                # Test LIVE USE, not mention. Explanatory prose ("why repo-local and not
                # /tmp") must stay legal, or the guard punishes documenting the fix. A
                # survivor is the path actually being USED: assigned, redirected into, or
                # given as a JSON/schema value. That is falsifiable, unlike a keyword
                # allowlist that a future real write could hide behind.
                if not re.search(r'(=\s*"?/tmp/flow-|>\s*"?/tmp/flow-|:\s*"/tmp/flow-|"\s*/tmp/flow-[\w.-]+"\s*[,\]])', line):
                    continue
                survivors.append(f"{p.relative_to(repo)}:{i}")
    check("contract-no-tmp-survivors", not survivors,
          "cross-boundary /tmp handoffs remain: " + ", ".join(survivors[:6]))


# ------------------------------------------------------------------- span integrity
def test_span_integrity():
    """No inner backtick in ANY shipped `!`-span, across every SKILL.md.

    A `!`-block is delimited by a SINGLE backtick, so one backtick inside it terminates
    the span and everything after is emitted as literal prose instead of executing. The
    failure is invisible: the skill still renders, still produces a verdict, and the
    verdict is computed from inputs that were never read.

    This has now happened three times (`#86` shipped it into the skip audit, audit-coverage
    AND critique-plan simultaneously, silently inerting three gates). Twice it was found
    by accident. `contract-*` above greps the idiom sites for string PRESENCE, which
    cannot catch this — presence in a truncated span is still presence. So this asserts
    the property that actually matters: every span is intact. Blanket, not per-file, so a
    new skill inherits the check instead of relying on its author remembering.
    """
    for p in sorted((FLOW / "skills").rglob("SKILL.md")):
        lines = p.read_text(encoding="utf-8").split("\n")
        inblock, start, bad = False, 0, []
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if not inblock:
                if s == "!`":
                    inblock, start, bad = True, i, []
                continue
            if s == "`":
                # One assertion per SPAN, not per line — a per-line check would emit
                # hundreds of PASSes and bury the signal.
                check(f"span-intact-{p.parent.name}-L{start}", not bad,
                      f"inner backtick(s) at {p.parent.name}/SKILL.md line(s) "
                      f"{', '.join(map(str, bad))} truncate the !-span opened at {start}")
                inblock = False
                continue
            if "`" in line:
                bad.append(i)
        if inblock:
            check(f"span-closed-{p.parent.name}-L{start}", False,
                  f"{p.parent.name}/SKILL.md: !-span opened at {start} is never closed")


def test_ci():
    check("ci-wired", "run_scratch_isolation_evals.py" in CI.read_text(encoding="utf-8"),
          "an unwired harness gives zero regression protection (FB-0056)")



def test_producer_blocks():
    """EXTRACT and EXECUTE ship/SKILL.md's producer blocks (FB-0107 / FB-0108).

    This is the one verification shape that survives FB-0107. Dogfooding through
    /flow:ship exercises the INSTALLED plugin, which on flow's own workspaces lags `main` by
    many releases (measured at 1.29.0 vs 1.41.0 when this was written -- the point is the
    LAG, not those two numbers, which is why this comment does not depend on them staying
    current). So a PR whose entire payload is a change to /flow:* behaviour would ship with
    zero execution evidence for that behaviour. These cases run the shipped
    shell text from the REPO TREE, so the evidence is about this branch.

    EXTRACTED, not retyped. An earlier version of this test docstringed itself "extract and
    execute" and then reproduced the block as Python string literals, so a drift in the
    shipped text -- a changed redirect, a dropped scratch-path, a reordered call -- left the
    EXECUTED test green. That is the parallel-twin hazard this repo names twice already
    (`resolve_via_shell`'s docstring here, and `_load_triage`'s in the sibling harness). The
    block under test is now read off disk and only its `<placeholder>` slots substituted.
    """
    print("\n[producer] ship/SKILL.md producer blocks, EXTRACTED from disk and EXECUTED")
    root = FLOW.parent.parent
    triage = FLOW / "skills" / "ship" / "lib" / "manifest-triage.py"
    src = SHIP_SKILL.read_text(encoding="utf-8")

    # Pair a CALL-1 block (scratch-path) with the CALL-2 block that consumes it. The split
    # across two blocks IS the contract: the Write tool runs between them, and a Write
    # cannot happen inside a shell block. An earlier single-block form could never succeed
    # -- scratch-path unlinks its targets, then add-entry read them in the same block with
    # no Write in between -- and this test found that only because it executes the shipped
    # text instead of a retyped twin.
    # Step 2a is written for any kind of entry, so fill in one kind and its verb, as the agent does.
    fenced = [b.replace("<kind>", "toolchain").replace("<verb>", "re-run") for b in re.findall(r"```sh\n(.*?)```", src, re.S)]
    pair = None
    for i, blk in enumerate(fenced):
        if "scratch-path" not in blk:
            continue
        for nxt in fenced[i + 1:i + 3]:
            if "add-entry" in nxt and "--finding-file" in nxt:
                pair = (blk, nxt)
                break
        if pair:
            break
    check("producer-CALL1-CALL2-pair-found", pair is not None,
          "no scratch-path block is followed by an add-entry block")
    if pair is None:
        return
    call1, call2 = pair

    def prep(script):
        script = script.replace('"${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"',
                                f'"{triage}"')
        script = re.sub(r'--branch "\$\(git branch --show-current\)"', '--branch evalprod', script)
        return re.sub(r'--branch "\$BRANCH"', '--branch evalprod', script)

    names = re.findall(r"--name ([a-z0-9-]+\.txt)", call1)
    check("producer-CALL1-names-its-slugs", len(names) >= 1, str(names))
    scratch = root / ".flow"
    man = scratch / "manifest-evalprod.md"
    man.unlink(missing_ok=True)

    # CALL 2 WITHOUT the Write: the shipped `|| exit 1` must stop it and append nothing.
    for n in names:
        (scratch / n).unlink(missing_ok=True)
    r1 = subprocess.run(["sh", "-c", prep(call2) + "\necho REACHED_END\n"],
                        capture_output=True, text=True, cwd=str(root))
    check("producer-CALL2-STOPS-when-the-Write-never-ran", r1.returncode != 0, r1.stdout + r1.stderr)
    check("producer-CALL2-does-not-reach-its-end", "REACHED_END" not in r1.stdout, r1.stdout)
    check("producer-nothing-appended-on-that-path",
          not man.exists() or not man.read_text(encoding="utf-8").strip(),
          man.read_text(encoding="utf-8") if man.exists() else "(absent)")

    # CALL 1 -> Write -> CALL 2, each its OWN process with no inherited shell state.
    r2 = subprocess.run(["sh", "-c", prep(call1)], capture_output=True, text=True, cwd=str(root))
    check("producer-CALL1-exits-zero", r2.returncode == 0, r2.stderr)
    paths = [ln for ln in r2.stdout.split() if ln.startswith("/")]
    check("producer-CALL1-prints-absolute-paths", len(paths) == len(names), r2.stdout)
    if len(paths) == len(names):
        evil = 'Declared criterion (too vague): "`GET /users/:id` returns 404 $(id) works"'
        Path(paths[0]).write_text(evil, encoding="utf-8")
        for extra in paths[1:]:
            Path(extra).write_text("name the observable predicate", encoding="utf-8")
        man.unlink(missing_ok=True)
        # Substitute the `<slug.txt>` placeholders with the paths CALL 1 actually printed —
        # that substitution IS what the agent does when it pastes them, and it is the only
        # thing this test is allowed to fill in. Everything else is the shipped text.
        c2 = prep(call2)
        # The placeholders stand in the order CALL 1 prints the paths.
        for real in paths:
            c2 = re.sub(r'"<absolute path CALL 1 printed[^>]*>"', f'"{real}"', c2, count=1)
        check("producer-CALL2-has-no-unsubstituted-placeholder-left", "<" not in c2.split("add-entry")[1],
              c2)
        r3 = subprocess.run(["sh", "-c", c2], capture_output=True, text=True, cwd=str(root))
        check("producer-CALL2-succeeds-once-the-Write-happened", r3.returncode == 0,
              r3.stdout + r3.stderr)
        body = man.read_text(encoding="utf-8") if man.exists() else ""
        check("producer-appended-to-the-manifest-FILE", body.strip().startswith("- ["), body)
        check("producer-metacharacters-land-as-literal-text", evil in body, body)
        check("producer-payload-did-not-execute", "uid=" not in body + r3.stdout, body + r3.stdout)

    man.unlink(missing_ok=True)
    (scratch / "manifest-evalprod2.md").unlink(missing_ok=True)
    for n in names:
        (scratch / n).unlink(missing_ok=True)

    # And the shipped text carries the guard at every producer site, so the executed
    # behaviour above is not an artefact of which block this test happened to pick.
    for m in re.finditer(r'"\$TRIAGE" (add-entry|record-attempt|waive)', src):
        tail = src[m.start():m.start() + 700]
        stop = tail.find("```")
        window = tail[:stop] if stop != -1 else tail
        check(f"producer-shipped-{m.group(1)}-checks-exit-status",
              "|| exit 1" in window or "|| {" in window or "exit 3 is NOT a failure" in window,
              window[:160])


def main():
    test_scratch()
    test_stamp()
    test_fork_skill_roster()
    test_producer_blocks()
    test_contracts()
    test_span_integrity()
    test_ci()
    print(f"\n{_total - len(_fails)}/{_total} checks passed.")
    if _fails:
        print("FAILED: " + ", ".join(_fails))
    return 1 if _fails else 0


if __name__ == "__main__":
    sys.exit(main())
