#!/usr/bin/env python3
"""Two PRs opened from the same `main` must merge in either order with no hand edit to docs.

This reads the write table out of `/flow:ship` Step 5 (`<!-- flow:doc-writes -->`), plays two PRs by
it in a real git repo, and merges both orders. Changing a rule in the table changes what is played,
so the table is what is tested. It cannot test that an agent obeys the table.

Known gap, on purpose: two branches that each ADD a plan block at the same spot still conflict. The
fixture gives both PRs a block that is already on main, which is the only case Step 5 writes.

Deletion criterion (FB-0088): delete with the write table, when a project's docs move to a sink that
is not files in the repo.
"""

import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils import commit, fenced_block, git, git_repo

HERE = Path(__file__).resolve().parent
FLOW = HERE.parent
REPO = FLOW.parent.parent
SHIP = (FLOW / "skills/ship/SKILL.md").read_text(encoding="utf-8")
failures, checks = [], []


def check(name, ok, detail=""):
    checks.append(name)
    if not ok:
        failures.append(f"{name}: {detail}")


# ------------------------------------------------------------- the write table

PATHS = {"historyPath": "docs/history", "feedbackPath": "docs/feedback", "changelogPath": "changelog",
         "planPath": "docs/plan.md", "specPath": "docs/spec.md", "roadmapPath": "docs/roadmap.md"}
FAR = "\n".join(f"unrelated line {i}" for i in range(12))


def base_files():
    owned = "\n\n".join(f"### {w}\n- [ ] {w} works\nStatus: open\n\n{FAR}" for w in ("alpha", "beta"))
    return {"docs/history/README.md": "h\n", "docs/feedback/README.md": "f\n",
            "changelog/README.md": "c\n", "docs/plan.md": f"# Plan\n\n{owned}\n",
            "docs/spec.md": f"# Spec\n\n{owned}\n", "docs/roadmap.md": f"# Roadmap\n\n## Now\n\n{FAR}\n"}


def write_table():
    m = re.search(r"<!-- flow:doc-writes -->\n(.*?)<!-- /flow:doc-writes -->", SHIP, re.S)
    rows = re.findall(r"^\| ([^|]+) \| `(\w+)` \| ([\w-]+) \|", m.group(1), re.M) if m else []
    return {slot: rule for _, slot, rule in rows}


def play(root, who, rules):
    """The files one PR leaves behind, following `rules`."""
    out = {}
    for slot, rule in rules.items():
        path = PATHS[slot]
        if rule == "new-file":
            out[f"{path}/2026-01-02-{who}.md"] = f"## 2026-01-02 — {who}\n"
            continue
        text = (root / path).read_text() if (root / path).is_file() else ""
        if rule == "own-lines":
            out[path] = text.replace(f"- [ ] {who} works\nStatus: open",
                                     f"- [x] {who} works\nStatus: shipped by {who}")
            assert out[path] != text, (slot, who)
        elif rule == "prepend-headline":        # what Step 5a used to do to the roadmap
            out[path] = text.replace("## Now\n\n", f"## Now\n\n**Just shipped:** {who}\n\n")
        elif rule == "next-number":             # what Step 4a used to do for feedback
            out[f"{path}/FB-0147.md"] = f"### FB-0147: {who}\n"
        elif rule != "untouched":
            raise ValueError(f"the table names a rule this eval does not know: {rule!r}")
    return out


def merge_both_orders(rules):
    """[(order, conflicted, files on main at the end)]"""
    results = []
    for order in (("alpha", "beta"), ("beta", "alpha")):
        with tempfile.TemporaryDirectory() as t:
            root = git_repo(Path(t) / "r", base_files())
            for who in order:
                git(root, "checkout", "-qb", who, "main~0")
                commit(root, play(root, who, rules), who)
                git(root, "checkout", "-q", "main")
            conflicted = any(git(root, "merge", "-q", "--no-edit", who, check=False).returncode for who in order)
            files = {str(p.relative_to(root)): p.read_text() for p in root.rglob("*.md")}
            results.append((order, conflicted, files))
    return results


def test_two_prs_merge_in_either_order():
    rules = write_table()
    check("table-covers-every-doc-slot", set(rules) == set(PATHS), f"got {sorted(rules)}")
    src = (FLOW / "skills/spawn/lib/admission.py").read_text(encoding="utf-8")
    exempt = set(re.findall(r'"(\w+)"', re.search(r"^ENTRY_DOC_SLOTS = (.*)$", src, re.M).group(1)))
    check("spawn-exempts-exactly-the-new-file-docs",
          exempt == {s for s, r in rules.items() if r == "new-file"}, exempt)
    for order, conflicted, files in merge_both_orders(rules):
        check(f"no-conflict-{order[0]}-first", not conflicted, f"rules {rules}")
        new = {f"{PATHS[s]}/2026-01-02-{w}.md" for s, r in rules.items() if r == "new-file" for w in order}
        check(f"both-entries-survive-{order[0]}-first", len(new) == 6 and new <= set(files), sorted(files))
        for slot in ("planPath", "specPath"):
            check(f"both-edits-survive-{slot}-{order[0]}-first",
                  all(f"shipped by {w}" in files[PATHS[slot]] for w in order), files[PATHS[slot]])


def test_the_retired_rules_do_conflict():
    """The known positive. Without it, a merge harness that can never conflict looks the same."""
    for slot, rule in (("roadmapPath", "prepend-headline"), ("feedbackPath", "next-number")):
        for order, conflicted, _ in merge_both_orders({**write_table(), slot: rule}):
            check(f"{rule}-conflicts-{order[0]}-first", conflicted, "expected a conflict")


# --------------------------------------------------------- the doc gate (Step 5b)

HIST = "docs/history/2026-01-02-x.md"
NOTE = "changelog/2026-01-02-x.md"
GATE_CASES = [
    # (name, files the branch adds, config override, want exit, want text)
    ("history-and-note", {HIST: "## h\n", NOTE: "## n\n"}, {}, 0, "Release note: changelog/"),
    ("nothing-written", {"src.txt": "x"}, {}, 1, "no history entry"),
    ("note-but-no-history", {NOTE: "## n\n"}, {}, 1, "no history entry"),
    ("old-entry-edited-is-not-a-new-one", {"docs/history/old.md": "changed\n", NOTE: "n\n"}, {}, 1,
     "no history entry"),
    ("only-the-readme-edited", {"docs/history/README.md": "changed\n", NOTE: "n\n"}, {}, 1,
     "no history entry"),
    ("only-a-readme-added", {"docs/history/sub/README.md": "new\n", NOTE: "n\n"}, {}, 1,
     "no history entry"),
    ("only-an-underscore-helper-added", {"docs/history/_template.md": "t\n", NOTE: "n\n"}, {}, 1,
     "no history entry"),
    ("history-without-note", {HIST: "## h\n"}, {}, 1, "no release note"),
    ("note-waived-with-reason", {HIST: "## h\n\n**Changelog:** none — tests only\n"}, {}, 0,
     "reason given"),
    ("note-waived-without-reason", {HIST: "## h\n\n**Changelog:** none — \n"}, {}, 1,
     "no release note"),
    ("placeholder-reason-is-not-a-reason", {HIST: "## h\n\n**Changelog:** none — <reason>\n"}, {}, 1,
     "no release note"),
    ("reason-outside-the-entry", {HIST: "## h\n", "docs/history/README.md":
                                  "**Changelog:** none — tests only\n"}, {}, 1, "no release note"),
    ("empty-reason-in-a-crlf-file", {HIST: "## h\r\n\r\n**Changelog:** none — \r\n"}, {}, 1, "no release note"),
    ("accented-names", {"docs/history/2026-01-02-café.md": "h\n", "changelog/2026-01-02-é.md": "n\n"},
     {}, 0, "café"),
    ("no-changelog-slot", {HIST: "## h\n"}, {"changelogPath": None}, 0, "N/A"),
    ("changelog-slot-points-nowhere", {HIST: "## h\n"}, {"changelogPath": "nope"}, 0, "nope does not exist"),
    ("single-file-docs", {"H.md": "old\nnew\n", "C.md": "old\nnew\n"},
     {"historyPath": "H.md", "changelogPath": "C.md"}, 0, "history: H.md"),
    ("single-file-history-untouched", {"C.md": "old\nnew\n"},
     {"historyPath": "H.md", "changelogPath": "C.md"}, 1, "no history entry"),
]


def run_gate(case, *, committed, origin=True, renames="true"):
    _, files, cfg, _, _ = case
    with tempfile.TemporaryDirectory() as t:
        config = {k: v for k, v in {"defaultBranch": "main", **PATHS, **cfg}.items() if v}
        up = git_repo(Path(t) / "up", {**base_files(), "docs/history/old.md": "old\n", "H.md": "old\n",
                                       "C.md": "old\n", "flow.config.json": json.dumps(config)})
        root = up
        if origin:
            root = Path(t) / "clone"
            git(t, "clone", "-q", str(up), str(root))
            git(root, "checkout", "-qb", "work")
        git(root, "config", "diff.renames", renames)
        if committed:
            commit(root, files, "work")
        else:
            for rel, body in files.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).unlink() if body is None else (root / rel).write_bytes(body.encode())
        before = git(root, "status", "--porcelain")
        p = subprocess.run(["bash", "-c", fenced_block(SHIP, "### 5b.")], cwd=root,
                           capture_output=True, text=True)
        check(f"gate-leaves-staging-alone-{case[0]}", git(root, "status", "--porcelain") == before, before)
        return p.returncode, p.stdout + p.stderr


def test_doc_gate():
    pairs = [(case, committed) for case in GATE_CASES for committed in (True, False)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (case, committed), (rc, out) in zip(
                pairs, pool.map(lambda p: run_gate(p[0], committed=p[1]), pairs)):
            check(f"gate-{case[0]}-{'committed' if committed else 'uncommitted'}",
                  rc == case[3] and case[4] in out, f"rc={rc} {out!r}")
    # Renaming old entries writes nothing new.
    moved = {f"docs/history/{n}.md": b for n, b in (("old", None), ("new", "old\n"))}
    case = ("rename", {**moved, NOTE: "n\n"}, {}, 1, "no history entry")
    for committed in (True, False):         # False is a plain `mv`, which is how the gate meets it
        rc, out = run_gate(case, committed=committed, renames="false")
        check(f"gate-rename-is-not-an-entry-{committed}", rc == 1 and case[4] in out, f"rc={rc} {out!r}")
    rc, out = run_gate(GATE_CASES[0], committed=True, origin=False)
    check("gate-no-merge-base-blocks", rc == 1 and "merge base" in out, f"rc={rc} {out!r}")


# ------------------------------------------------------------- what agents are told

# Text that tells an agent to take the next number, or name a file by one.
CLAIMS = re.compile(r"FB-XXXX|reserved-feedback-numbers|next (?:free |available )?(?:FB |feedback )?"
                    r"(?:number|id|value)\b|claim(?:ing|s)? (?:a|an|the|any) (?:\w+ )?(?:number|id)\b"
                    r"|v?X\.Y\.Z\.md|bump the version", re.I)
# Each entry: a file, and text on the line that makes the mention not an instruction.
ALLOWED = [
    ("changelog/README.md", "Notes up to v1.70.0 are named"),
    ("docs/upgrade.md", "keep their `vX.Y.Z.md` names"),
    ("skills/ship/SKILL.md", "Existing `vX.Y.Z.md` files stay"),
    ("skills/ship/SKILL.md", "FB-XXXX"),          # "no internal vocabulary"
    ("skills/ship/SKILL.md", "There is no number to pick"),
    ("feedback/README.md", "would have to be claimed"),
]


def instruction_files():
    globs = ("plugins/flow/skills/**/*.md", "plugins/flow/agents/*.md", "plugins/flow/docs/*.md",
             "plugins/flow/schema/*.json", "plugins/flow/skills/**/*.py", "plugins/flow/skills/**/*.sh",
             "template/**/*", "docs/*.md", ".claude/rules/*.md", ".claude/agents/*.md",
             ".claude/skills/**/*.md", "CLAUDE.md", "README.md", "CONTRIBUTING.md",
             "changelog/README.md", "dev-docs/README.md", "dev-docs/workflow.md",
             "dev-docs/feedback/README.md", "dev-docs/history/README.md")
    return sorted({p for g in globs for p in REPO.glob(g)
                   if p.is_file() and p.suffix not in (".png", ".pyc")})


def test_no_number_claims():
    files = instruction_files()
    check("instruction-files-found", len(files) > 60, len(files))
    hits = []
    for p in files:
        rel = str(p.relative_to(REPO))
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if CLAIMS.search(line) and not any(rel.endswith(f) and t in line for f, t in ALLOWED):
                hits.append(f"{rel}:{n}: {line.strip()[:120]}")
    check("no-number-claims", not hits, "\n    " + "\n    ".join(hits))
    # Known positives, quoted from the instructions this phase removed.
    for old in ("add a synthesized entry (FB-XXXX format)",
                "Claim any contested number (version, feedback id) MECHANICALLY by pushing the file",
                "either is at or above your claim, take the next free value and re-sweep",
                "one file per release (`vX.Y.Z.md`)"):
        check(f"detects: {old[:40]}", bool(CLAIMS.search(old)), "the detector misses it")
    # And the replacement has to be there: deleting the instruction outright would also be "clean".
    for rel in ("plugins/flow/skills/ship/SKILL.md", "plugins/flow/skills/documentation/SKILL.md", "plugins/flow/skills/spawn/SKILL.md",
                "plugins/flow/agents/docs.md", "dev-docs/feedback/README.md", "changelog/README.md",
                "template/base/core-docs/feedback/README.md", "template/base/changelog/README.md",
                ".claude/agents/docs.md", "CLAUDE.md"):
        check(f"dated-name-instructed-{rel}",
              "YYYY-MM-DD-<slug>.md" in (REPO / rel).read_text(encoding="utf-8"), "missing")


# Every skill that routes a deferred finding. Before this phase the first three read `roadmapPath` and
# told the agent to append there.
ROUTERS = ("security-review", "accessibility-review", "staff-review", "ship", "ship-spike")


def test_follow_ups_own_file():
    for name in ROUTERS:
        text = (FLOW / f"skills/{name}/SKILL.md").read_text(encoding="utf-8")
        check(f"follow-ups-own-file-{name}", "### Follow-ups" in text and "history entry" in text, "missing")
        if name != "ship":      # ship's own table names the slot, to say it is untouched
            check(f"no-shared-destination-{name}", "roadmapPath" not in text, "reads the shared roadmap")
    for rel in ("skills/workflow-help/SKILL.md", "agents/lens-push-further.md"):
        check(f"follow-ups-own-file-{rel}",
              "this PR's history entry" in (FLOW / rel).read_text(encoding="utf-8"), "missing")


def test_no_shared_status_sweep():
    """No instruction sends every PR to the plan's shared headings."""
    sweep = re.compile(r"(move|moves|migrate)\b[^.|]*recently completed|recently completed[^.|]*(sweep|owned)"
                       r"|(update|refresh)\w* [\"“]?current focus", re.I)
    hits = [f"{p.relative_to(REPO)}:{n}" for p in instruction_files()
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if sweep.search(line)]
    check("no-shared-status-sweep", not hits, hits)
    for old in ('Move finished items to "Recently Completed"', '- Update "Current focus" if priorities changed',
                "(move shipped → Recently Completed; refresh Current Focus)",
                'The "Recently Completed" section is `/flow:ship`-owned.'):
        check(f"sweep-detects: {old[:40]}", bool(sweep.search(old)), "the detector misses it")
    ship = (FLOW / "skills/ship/SKILL.md").read_text(encoding="utf-8")
    check("plan-row-is-own-lines", "| Plan | `planPath` | own-lines |" in ship, "ship no longer updates the plan")


def test_nothing_routes_to_the_roadmap():
    route = re.compile(r"(follow-ups?|future[- ]planning|exploration)[^.|]{0,80}(rout\w+ to|see) (the|your) "
                       r"(configured )?roadmap", re.I)
    # render-report.py is browser UI with its own review gate; its line is a recorded follow-up.
    files = [p for p in instruction_files() if not str(p).endswith(("exploration/SKILL.md", "render-report.py"))]
    hits = [f"{p.relative_to(REPO)}:{n}" for p in files
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if route.search(line)]
    check("nothing-routes-to-the-roadmap", not hits, hits)
    for old in ("`future-planning` questions route to the roadmap", "`future-planning` routes to the roadmap",
                "Deferred follow-ups: see the configured roadmap and plan docs"):
        check(f"route-detects: {old[:40]}", bool(route.search(old)), "the detector misses it")
    check("future-planning-has-a-writer", "every `future-planning` open question" in SHIP, "nothing writes them")


def test_deferred_items_can_be_found_again():
    """Follow-ups are written to history entries, so the rule that resurfaces them must look there."""
    skill = (FLOW / "skills/exploration/SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"`(grep [^`]*Surfaces when:[^`]*)`", skill)
    check("exploration-has-a-command", m, "no grep in the skill")
    for name, hist in (("directory", "h/2026-01-01-a.md"), ("single-file", "h.md")):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "h").mkdir()
            (root / hist).write_text("- new item. Surfaces when: a.py\n")
            (root / "r.md").write_text("- old item. Surfaces when: b.py\n- no trigger\n")
            cmd = m.group(1).replace("<historyPath>", hist.split("/")[0]).replace("<roadmapPath>", "r.md")
            out = subprocess.run(["bash", "-c", cmd], cwd=root, capture_output=True, text=True).stdout
            check(f"exploration-finds-both-{name}", "new item" in out and "old item" in out
                  and "no trigger" not in out, repr(out))


def test_land_reads_what_ship_writes():
    land = (FLOW / "skills/land/SKILL.md").read_text(encoding="utf-8")
    token = "**Closes:** <item title>"
    check("ship-writes-closes", token in SHIP, "missing")
    row = re.search(r"- \*\*`\$ROADMAP`:\*\*(.*?)\n- \*\*`", land, re.S)
    text = " ".join(row.group(1).split()) if row else ""
    check("land-removes-the-item-it-names", token in text and "remove the item this PR finished" in text, text)
    check("land-trims-a-partly-finished-item", "only finished part of an item, edit the item" in text, text)
    check("land-keeps-other-items", "only the status of the item this PR shipped" in " ".join(land.split()), "missing")


def test_doctor_names_retired_slots():
    fence = fenced_block((FLOW / "skills/doctor/SKILL.md").read_text(encoding="utf-8"), "**Check 2.7")
    for cfg, want in (({"statusDocs": []}, "statusDocs"), ({"planPath": "p.md"}, ""),
                      ({"statusDocs": [], "statusSurfaceCandidates": []},
                       "statusDocs, statusSurfaceCandidates")):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "flow.config.json").write_text(json.dumps(cfg))
            out = subprocess.run(["bash", "-c", fence], cwd=t, capture_output=True, text=True).stdout
        ok = f"[WARN] flow.config.json sets {want}," in out if want else out == ""
        check(f"doctor-2.7-{sorted(cfg)}", ok, repr(out))


def main():
    tests = [f for n, f in list(globals().items()) if n.startswith("test_")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for fn, fut in [(f, pool.submit(f)) for f in tests]:
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{fn.__name__} raised {type(exc).__name__}: {exc}")
    for f in failures:
        print(f"[two-pr] FAIL {f}")
    print(f"[two-pr] {'FAIL' if failures else 'PASS'} — {len(checks)} checks, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
