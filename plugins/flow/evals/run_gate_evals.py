#!/usr/bin/env python3
"""Eval harness for the §4.8 gate-delegation policy (`skills/gate/lib/gate-classify.py`).

The bug class it pins: **a gate that fails silently.** Every other reviewer in
this repo fails loudly — a wrong verdict shows up as a red check or a manifest
entry. This one does not. An axis mis-read as green auto-approves a plan that
should have escalated, and the only symptom is that a human who expected to be
asked never was. There is no downstream artifact to notice.

So the combination rule gets a truth table rather than a smoke test:

  §1  the four-axis plan gate — all-green, every single-red, and every
      *undeclared* axis (an unknown must never default to approve)
  §2  the prototype carve-out, which overrides four green axes
  §3  the merge gate: `flow` for documentation, and for code that touches nothing
      a person has to see, where the owner's setting says so, on real repos
  §4  the never-merge invariant, PAIRED with the positive assertion of the
      escalation path it protects — `.claude/rules/general.md` § Consistency
      rule 3: a prohibition alone passes in two opposite worlds, the contract
      honored or the contract deleted
  §5  ships-or-paperwork (rule 7 / FB-0106), including the unknown⇒ships
      asymmetry
  §6  escalation format — the FB-0090 triple, the FB-0092 rule-5 return
      address, and refusal when either is missing
  §7  malformed / empty input degrades without crashing
  §8  the suite's frontmatter contract: four skills, all agent-invocable
  §9  the fourteen deletion criteria (FB-0088 corollary (b)), enumerated
  §10 registration + CI-wiring self-guards

Stdlib only. No network. Run:
    python3 plugins/flow/evals/run_gate_evals.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils import commit, git, git_repo

HERE = Path(__file__).parent
PLUGIN = HERE.parent
REPO = PLUGIN.parent.parent
GATE_LIB = PLUGIN / "skills" / "gate" / "lib" / "gate-classify.py"
SUITE = ("orchestrate", "spawn", "handoff", "gate")

_failures: list[str] = []


def check(name, cond, detail=""):
    if cond:
        print(f"  PASS  {name}")
    else:
        print(f"  FAIL  {name}{(' — ' + detail) if detail else ''}")
        _failures.append(name)


def _mod():
    spec = importlib.util.spec_from_file_location("gate_classify", GATE_LIB)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


G = _mod()

# A config with NO sensitivePaths slot, so §1 exercises the documented defaults
# rather than whatever the host repo happens to configure. An eval that reads the
# live config would change meaning when the config does.
_TMP = tempfile.mkdtemp(prefix="flow-gate-evals-")
PLAIN_CFG = Path(_TMP) / "flow.config.json"
PLAIN_CFG.write_text("{}", encoding="utf-8")

GREEN = dict(
    reversible="yes", confidence="high", critique_verdict="approved", taste="low",
    config_path=str(PLAIN_CFG),
)
SAFE_FILES = ["README.md", "docs/guide.md"]


print("\n§1  four-axis plan gate — all-green, each single-red, each undeclared")
r = G.classify_plan(SAFE_FILES, **GREEN)
check("all four axes green ⇒ approve", r["verdict"] == "approve", json.dumps(r["red_axes"]))
check("all-green audit line says so", "all four axes green" in r["audit_line"], r["audit_line"])
check("the audit line carries every axis AND the pattern source — it is the DURABLE record, "
      "and a stderr warning dies with the turn",
      all(f"{k}=" in r["audit_line"] for k in ("stakes", "reversible", "confidence", "taste"))
      and "patterns=default" in r["audit_line"], r["audit_line"])
# A malformed project slot must be visible in the plan doc, not only on stderr: otherwise
# the record cannot distinguish green-against-this-project's-machinery from
# green-against-the-defaults-because-the-slot-was-broken.
_BAD_CFG = Path(_TMP) / "bad-slot.json"
_BAD_CFG.write_text(json.dumps({"sensitivePaths": "not-a-list"}), encoding="utf-8")
_rb = G.classify_plan(SAFE_FILES, **{**GREEN, "config_path": str(_BAD_CFG)})
check("a malformed sensitivePaths slot is NAMED in the audit line, not just on stderr",
      "slot malformed" in _rb["audit_line"] and "DEFAULTS used" in _rb["audit_line"], _rb["audit_line"])
check("  ... and it is distinguishable from a clean default run (a line that always says "
      "`patterns=default` would fail this)",
      _rb["audit_line"] != r["audit_line"] and _rb["pattern_source"] == "default-after-error")

r = G.classify_plan(["src/auth/session.ts"], **GREEN)
check("red stakes ⇒ escalate", r["verdict"] == "escalate" and r["red_axes"] == ["stakes"])
check("red stakes names the matched pattern", "**/auth/**" in r["axes"]["stakes"]["why"])

for axis, kw in (
    ("reversible", dict(reversible="no")),
    ("confidence", dict(confidence="medium")),
    ("confidence", dict(critique_verdict="redirect")),
    ("taste", dict(taste="high")),
):
    args = dict(GREEN); args.update(kw)
    r = G.classify_plan(SAFE_FILES, **args)
    check(f"red {axis} via {list(kw)[0]}={list(kw.values())[0]} ⇒ escalate",
          r["verdict"] == "escalate" and axis in r["red_axes"], json.dumps(r["red_axes"]))

# The load-bearing one: an axis nobody declared must NEVER read as green.
for axis, kw in (
    ("reversible", dict(reversible=None)),
    ("confidence", dict(confidence=None)),
    ("confidence", dict(critique_verdict=None)),
    ("taste", dict(taste=None)),
    ("reversible", dict(reversible="")),
    ("taste", dict(taste="probably fine")),
):
    args = dict(GREEN); args.update(kw)
    r = G.classify_plan(SAFE_FILES, **args)
    check(f"UNDECLARED {axis} ({list(kw)[0]}={list(kw.values())[0]!r}) ⇒ escalate, not approve",
          r["verdict"] == "escalate" and r["axes"][axis]["state"] == "unknown",
          json.dumps(r["axes"][axis]))

r = G.classify_plan([], **GREEN)
check("empty changed-file list ⇒ stakes unknown ⇒ escalate (absence is not proof of safety)",
      r["verdict"] == "escalate" and r["axes"]["stakes"]["state"] == "unknown")

print("\n§2  the prototype carve-out overrides four green axes")
r = G.classify_plan(SAFE_FILES, prototype_attached=True, **GREEN)
check("prototype attached ⇒ escalate despite all-green", r["verdict"] == "escalate")
check("carve-out is named in the result", bool(r["carve_out"]) and "prototype" in r["carve_out"])
check("carve-out reaches the audit line", "prototype" in r["audit_line"])

print("\n§3  merge gate — the owner's setting and the committed diff decide, and nothing is declared")
_ON = {"whoMerges": "flow", "codeMergesIn": ["**"], "sensitivePaths": ["docs/keys/**"], "behaviorBearingDocPatterns": "^shipped/"}
_NONE = {k: v for k, v in _ON.items() if k != "codeMergesIn"}      # no code merges itself, and no skill
_HERE = json.loads((PLUGIN.parents[1] / "flow.config.json").read_text(encoding="utf-8"))
_env = {**os.environ, "CLAUDE_CONFIG_DIR": str(Path(_TMP) / "claude"), "GIT_CONFIG_GLOBAL": os.devnull}


def merge_repo(name, config=_ON):
    """A repo whose default branch carries this setting, on a branch with nothing in it yet."""
    at = git_repo(Path(_TMP) / name, {"app.py": "a = 1\n", "docs/old.md": "old\n", **({"flow.config.json": json.dumps(config)} if config is not None else {})})
    git(at, "remote", "add", "origin", "https://github.com/acme/app.git")
    git(at, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(at, "checkout", "-qb", "feat/a")
    return at


def merges(at, **env):
    p = subprocess.run([sys.executable, str(GATE_LIB), "merge"], cwd=at, env={**_env, **env}, capture_output=True, encoding="utf-8")
    return json.loads(p.stdout) if p.returncode == 0 else {"verdict": f"exit {p.returncode}", "why": p.stderr, "audit_line": ""}


DOCS = {"docs/guide.md": "x\n", "README.md": "y\n", "dev-docs/plan/feat-a.md": "z\n", "dev-docs/plan/feat-a/shot.png": "png\n"}
CASES = (
        ("documentation", DOCS, _ON, "flow", "docs-only"),
        ("a document taken out", {"docs/old.md": None}, _ON, "flow", "docs-only"),
        ("a skill", {**DOCS, "skills/x/SKILL.md": "s\n"}, _NONE, "human", "skills/x/SKILL.md is prose"),
        ("an agent's page", {**DOCS, "agents/a.md": "s\n"}, _NONE, "human", "agents/a.md is prose"),
        ("a document this project ships as behaviour", {**DOCS, "shipped/loop.md": "s\n"}, _ON, "human", "shipped/loop.md is prose"),
        ("a sensitive path", {**DOCS, "docs/keys/how.md": "s\n"}, _ON, "human", "docs/keys/how.md is a sensitive path"),
        ("code", {**DOCS, "app.py": "a = 2\n"}, _ON, "flow", "code that touches nothing"),
        ("a script among the documents", {**DOCS, "dev-docs/check.py": "a = 2\n"}, _ON, "flow", "code that touches nothing"),
        ("a site's domain", {**DOCS, "docs/CNAME": "x.test\n"}, _ON, "human", "docs/CNAME isn't documentation, and the review doesn't read it"),
        # The line is what loads itself. What somebody has to look up is documentation, also when agents are told to look, unless it is part of a skill.
        ("what is looked up", {"dev-docs/feedback/2026-01-02-x.md": "s\n", "dev-docs/workflow.md": "s\n", "CONTRIBUTING.md": "s\n"}, _HERE, "flow", "docs-only"),
        *((f"what loads itself, {f}", {**DOCS, f: "s\n"}, on, "human", f"{f} {'is' if f.endswith('.md') else 'sets up an agent'}") for on in (_ON, _HERE) for f in (
            "CLAUDE.md", "sub/dir/CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "sub/AGENTS.md", "GEMINI.md", ".claude/CLAUDE.md", ".claude/rules/x.md",
            "sub/.claude/rules/x.md", ".claude/skills/x/SKILL.md", ".claude/agents/x.md", ".claude/settings.json", ".claude/hooks/x.sh", ".cursor/rules/x.md", ".github/copilot-instructions.md")),
        ("a license", {**DOCS, "LICENSE.md": "s\n"}, _ON, "human", "LICENSE.md is prose"),
        ("a slash command", {**DOCS, "commands/go.md": "s\n"}, _ON, "human", "commands/go.md is prose"),
        ("a skill in a folder of its own", {**DOCS, "pdf/SKILL.md": "s\n"}, _ON, "human", "pdf/SKILL.md is prose"),
        ("a skill in other letters", {**DOCS, "x/Skills/y/SKILL.md": "s\n"}, _NONE, "human", "x/Skills/y/SKILL.md is prose"),
        ("a skill's page that isn't markdown", {**DOCS, "skills/y/reference.rst": "s\n"}, _ON, "human", "skills/y/reference.rst is prose"),
        ("a sensitive path in other letters", {**DOCS, "Docs/Keys/list.md": "s\n"}, _ON, "human", "Docs/Keys/list.md is a sensitive path"),
        ("a sensitive path with an odd name", {**DOCS, "docs/keys/a\\b.md": "s\n"}, _ON, "human", "is a sensitive path"),
        ("a project's own list in other letters", {**DOCS, "Shipped/guide.md": "s\n"}, _ON, "human", "Shipped/guide.md is prose"),
        *((f"what a test reads, {d}", {**DOCS, f"x/{d}/a.md": "s\n"}, _ON, "human", f"x/{d}/a.md is prose") for d in ("testdata", "__tests__", "__snapshots__", "golden", "test-fixtures", "tests")),
        ("a folder that only sounds like one", {"docs/latest/a.md": "s\n", "docs/contests/a.md": "s\n"}, _ON, "flow", "docs-only"),
        ("an output style", {**DOCS, "output-styles/terse.md": "s\n"}, _ON, "human", "output-styles/terse.md is prose"),
        ("what a test reads", {**DOCS, "evals/fixtures/a.md": "s\n"}, _ON, "human", "evals/fixtures/a.md is prose"),
        ("this repo's shipped guide", {**DOCS, "plugins/flow/docs/workflow.md": "s\n"}, _HERE, "human", "plugins/flow/docs/workflow.md is prose"),
        ("this repo's measured prompts", {**DOCS, "tools/coverage-recall/runs/README.md": "s\n"}, _HERE, "human", "tools/coverage-recall/runs/README.md is prose"),
        ("this repo's template", {**DOCS, "template/base/README.md": "s\n"}, _HERE, "human", "template/base/README.md is prose"),
        ("this repo's own documents", DOCS, _HERE, "flow", "docs-only"),
        ("a tool's own folder", {**DOCS, ".github/pull_request_template.md": "s\n"}, _ON, "human", ".github/pull_request_template.md is prose"),
        # Code merges too, but not what loads itself, and not a skill until the owner says so.
        *((f"code in this repo's list, {f}", {f: "s\n"}, _HERE, "flow", "code that") for f in ("tools/a/run.py", "plugins/flow/evals/run_x.py")),
        ("a script flow's own checks run", {"plugins/flow/scripts/x.py": "s\n"}, _HERE, "human", "plugins/flow/scripts/x.py isn't in a folder where code may merge itself"),
        # Only where the owner says so. A page needs no list, and what waits for another reason waits inside one too.
        *((f"code outside the list, {f}", {"docs/guide.md": "s\n", "src/ok.py": "s\n", f: "s\n"}, {**_ON, "codeMergesIn": ["src/**"]}, "human", f"{f} isn't in a folder where code may merge itself") for f in (
            "app.py", "lib/src/a.py", "Src/b.py", "srcs/a.py", "hooks/run.sh", "logo.svg", "x/src.py", "art/logo.png")),
        ("code and pages, with only the code on the list", {**DOCS, "src/a.py": "s\n", "src/b/c.ts": "s\n"}, {**_ON, "codeMergesIn": ["src/**"]}, "flow", "code that"),
        ("documentation where no code may", DOCS, _NONE, "flow", "docs-only"),
        *((f"code where the list is {json.dumps(v)}", {"app.py": "a = 2\n"}, {**_ON, "codeMergesIn": v}, "human", why) for v, why in (
            (None, "app.py isn't in a folder"), ([], "app.py isn't in a folder"), ("**", "codeMergesIn isn't a list"), (True, "codeMergesIn isn't a list"), (["**", 1], "codeMergesIn isn't a list"), ([""], "codeMergesIn isn't a list"),
            (["*a*a*a*a*a*a*a*a*a*a*b"], "in codeMergesIn is a pattern flow cannot use"), (["**", "!deploy/**"], "app.py waits, because `!deploy/**` in codeMergesIn is a pattern flow cannot use"), (["{app,b}.py", "**"], "in codeMergesIn is a pattern"))),
        ("a skill where the list can't be used", {"agents/a.md": "s\n"}, {**_ON, "codeMergesIn": ["**", "!deploy/**"]}, "human", "agents/a.md waits, because `!deploy/**` in codeMergesIn is a pattern flow cannot use"),
        *((f"documentation where the list is {json.dumps(v)}", DOCS, {**_ON, "codeMergesIn": v}, "flow", "docs-only") for v in ("**", ["**", "!deploy/**"], ["*a*a*a*a*a*a*a*a*a*a*b"])),
        *((f"code, {f}", {f: "s\n"}, _ON, "flow", "code that") for f in ("src/agent.py", "src/agents/planner.ts", "x/tests/data.json", "tools/run.sh", "Makefile", "src/logo.png")),
        *((f"what sets up a tool, {f}", {"app.py": "a = 2\n", f: "s\n"}, _ON, "human", f"{f} sets up an agent") for f in (
            ".cursorrules", ".mcp.json", "sub/.eslintrc.js", ".github/dependabot.yml", "AGENTS", "CODEOWNERS", "LICENSE", "AGENTS.txt")),
        *((f"what the project's own list names, page or not, {f}", {"app.py": "a = 2\n", f: "s\n"}, on, "human", f"{f} is prose") for on, f in (
            (_ON, "shipped/start.sh"), (_HERE, "template/base/bootstrap.sh"), (_HERE, "template/base/README.md.template"), (_HERE, "tools/coverage-recall/runs/a.txt"))),
        *((f"a prompt or a rule that isn't a page, {f}", {f: "s\n"}, _NONE if f.startswith("agents") else _ON, "human", f"{f} is prose") for f in (
            "prompts/system.txt", "prompts/a.j2", "prompts/a.mdx", "rules/style.mdc", "commands/x.toml", "agents/x.yaml")),
        ("code in folders of those names", {"src/commands/go.ts": "s\n", "src/rules/a.py": "s\n", "src/prompts/b.ts": "s\n"}, _ON, "flow", "code that"),
        *((f"a dot file that is a page, {f}", {**more, f: "s\n"}, _ON, "human", f"{f} is prose") for f in (".windsurfrules.md", "sub/.a.md") for more in ({}, {"app.py": "a = 2\n"})),
        ("a sensitive file of code", {"src/auth/login.py": "s\n"}, _ON, "human", "src/auth/login.py is a sensitive path"),
        ("code beside a page a test reads", {"app.py": "a = 2\n", "tests/golden/a.md": "s\n"}, _ON, "human", "tests/golden/a.md is prose"),
        *((f"a skill where the list is {v}", {"skills/x/SKILL.md": "s\n", "agents/a.md": "s\n", "skills/x/lib/run.py": "a = 1\n"}, {**_ON, "codeMergesIn": v},
           "human" if why else "flow", why or "code that") for v, why in ((["src/**"], "agents/a.md is prose"), (["agents/**"], "skills/x/SKILL.md is prose"), (["agents/**", "skills/*/SKILL.md"], "skills/x/lib/run.py isn't in a folder"), (["agents/**", "skills/**"], ""))),
        *((f"{f}, though skills merge themselves", {"skills/x/SKILL.md": "s\n", f: "s\n"}, {**_ON, "sensitivePaths": ["skills/gate/**"]}, "human", f"{f} {why}") for f, why in (
            ("skills/gate/SKILL.md", "is a sensitive path"), (".claude/skills/y/SKILL.md", "is prose"), ("skills/x/CLAUDE.md", "is prose"), ("shipped/a.md", "is prose"), ("rules/a.md", "is prose"),
            ("commands/a.md", "is prose"), ("skills/x/notes.rst", "is prose"),
            ("skills/x/tests/a.md", "is prose"), ("skills/x/evals/golden.md", "is prose"), ("skills/x/rules/a.md", "is prose"), ("skills/x/prompts/a.txt", "is prose"))),
        *((f"what the project lists in a folder of that name and isn't a page, {f}", {f: "s\n"}, {**_ON, "behaviorBearingDocPatterns": "^src/(agents|skills)/"}, "human", f"{f} is prose") for f in ("src/agents/planner.json", "src/skills/p.txt")),
        ("a skill's page only the person clears, beside one the list does", {"skills/a/SKILL.md": "s\n", "skills/x/notes.rst": "s\n"}, {**_ON, "codeMergesIn": ["src/**"]}, "human", "skills/x/notes.rst is prose"),
        ("a skill's script the project lists, though skills merge themselves", {"skills/x/SKILL.md": "s\n", "src/agents/planner.py": "s\n"}, {**_ON, "behaviorBearingDocPatterns": "^src/agents/"}, "human", "src/agents/planner.py is prose"),
        *((f"a lock file alone, {f}", {f: "s\n"}, _ON, "human", f"{f} is a lock file") for f in (
            "yarn.lock", "app/package-lock.json", "pnpm-lock.yaml", "uv.lock", "bun.lockb", "gradle.lockfile", "go.sum", "Package.resolved", "npm-shrinkwrap.json", "requirements-dev.txt",
            "requirements/base.txt", "constraints.txt", "pylock.toml", "gems.locked", "Cartfile.resolved", "go.work.sum",
            "tools/pip-lock.txt", "conda.lock.txt", "deps.lock.edn", "package-lock.json5", "dev-requirements.txt", "test-requirements.txt", "tools/upper-constraints.txt")),
        ("what only sounds like one", {"src/lock.py": "s\n", "src/block-list.ts": "s\n", "src/file-lock.ts": "s\n", "src/scroll-lock.vue": "s\n", "src/file-lock.c": "s\n", "docs/row-lock.md": "s\n"}, _ON, "flow", "code that"),
        ("a page beside a skill that the review doesn't read, though skills merge themselves", {"pdf/SKILL.md": "s\n"}, _ON, "human", "pdf/SKILL.md is prose"),
        ("this repo's skills", {"plugins/flow/skills/retro/SKILL.md": "s\n"}, _HERE, "human", "is prose"),
        ("no setting", DOCS, {}, "human", "doesn't set whoMerges, and no profile says it"),
        ("no config at all", DOCS, None, "human", "no profile says"),
        ("a setting that says a person does", DOCS, {"whoMerges": "person"}, "human", 'sets whoMerges to "person"'),
        ("a setting that says the repo does", DOCS, {"whoMerges": "repo"}, "human", 'sets whoMerges to "repo"'),
        ("a setting nobody defined", DOCS, {"whoMerges": "Flow"}, "human", 'sets whoMerges to "Flow"'),
        ("a setting of another type", DOCS, {"whoMerges": True}, "human", "sets whoMerges to true"),
        ("a list that can't be used", DOCS, {**_ON, "sensitivePaths": "docs/**"}, "human", "can't be used"),
        ("a pattern too costly to try", DOCS, {**_ON, "sensitivePaths": ["*a*a*a*a*a*a*a*a*a*a*b"]}, "human", "can't be used"),
        ("nothing changed", {}, _ON, "human", "git shows no change"))


def _case(n):
    at = merge_repo(f"m{n}", CASES[n][2])
    if CASES[n][1]:
        commit(at, CASES[n][1], "change")
    return merges(at)


with ThreadPoolExecutor(4) as _pool:        # each case has its own repo
    _said = list(_pool.map(_case, range(len(CASES))))
for (name, _, _, verdict, why), _r in zip(CASES, _said):
    check(f"merge: {name} ⇒ {verdict}", _r["verdict"] == verdict and why in _r["why"] and _r["why"] in _r["audit_line"], json.dumps(_r))

_at = merge_repo("renamed")
git(_at, "mv", "app.py", "docs/app.md")
commit(_at, {}, "rename")
_r = merges(_at)
check("merge: code renamed to a document is still code taken out", (_r["verdict"], _r["kind"]) == ("flow", "code"), str(_r))
_at = merge_repo("linked")
(_at / "docs/link.md").symlink_to("../app.py")
commit(_at, {}, "link")
_r = merges(_at)
check("merge: a link named like a document ⇒ human", "docs/link.md isn't a plain file" in _r["why"], str(_r))
_at = merge_repo("executable")
commit(_at, {"docs/run.md": "#!/bin/sh\n"}, "script")
git(_at, "update-index", "--chmod=+x", "docs/run.md")
git(_at, "commit", "-qm", "x")
_r = merges(_at)
check("merge: a runnable file named like a document ⇒ human", "docs/run.md isn't a plain file" in _r["why"], str(_r))
_at = merge_repo("runnable")
commit(_at, {"run.sh": "#!/bin/sh\n"}, "script")
git(_at, "update-index", "--chmod=+x", "run.sh")
git(_at, "commit", "-qm", "x")
check("merge: a script that can be run ⇒ flow, as code", (merges(_at)["verdict"], merges(_at)["kind"]) == ("flow", "code"))
# What makes a file of code load itself, or part of a skill. A script's own import, and hooks no plugin has, don't.
for name, there, f, verdict, why in (
        ("an import", {"CLAUDE.md": "@package.json\n"}, "package.json", "human", "may load itself"), ("an import in a page of notes", {"CLAUDE.md": "@notes\n", "notes": "@src/a.py\n"}, "src/a.py", "human", "may load itself"),
        ("a script's own import", {"src/b.ts": 'import a from "@/lib/a.js"\n'}, "lib/a.js", "flow", "code that"),
        ("a plugin's hooks, which nothing lists", {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, "tool/hooks/end.py", "human", "through tool/.claude-plugin/plugin.json"),
        ("a listed plugin's hooks", {".claude-plugin/marketplace.json": '{"plugins": [{"name": "t", "source": "./tool"}]}\n'}, "tool/hooks/end.py", "human", "through .claude-plugin/marketplace.json"),
        *((f"a plugin's own folder, {f}", {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, f"tool/{f}", "human", "through tool/.claude-plugin/plugin.json") for f in ("monitors/monitors.json", "bin/go", "settings.json")),
        ("a page in a plugin's own folder", {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, "tool/hooks/README.md", "flow", "docs-only"),
        ("a component's import", {"src/main.ts": 'import C from "@/parts/Card.js"\n', "src/App.vue": 'import C from "@/parts/Card.js"\n'}, "src/parts/Card.js", "flow", "code that"),
        ("hooks of nothing", {"tool/README.md": "x\n"}, "tool/hooks/end.py", "flow", "code that"),
        *((f"a plugin's own folder in other letters, {f}", {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, f, "human", "through tool/.claude-plugin/plugin.json") for f in ("Tool/hooks/hooks.json", "tool/Hooks/end.py")),
        ("a page beside one, its folder listed", {"pdf/SKILL.md": "s\n"}, "pdf/reference.md", "human", "the folder of a skill, pdf/SKILL.md"),
        ("a skill's folder", {"pdf/SKILL.md": "s\n"}, "pdf/lib/run.py", "human", "isn't in a folder where code may")):
    _at = merge_repo("code-" + name.replace(" ", "-"), {**_ON, "codeMergesIn": ["src/**"]} if "skill" in name else _ON)
    commit(_at, there, "how it loads")
    git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit(_at, {f: "1\n"}, "code")
    _r = merges(_at)
    check(f"merge: code beside {name} ⇒ {verdict}", _r["verdict"] == verdict and why in _r["why"] and (f in _r["why"] or verdict == "flow"), str(_r))
# A test says whether a change is good. New lines there merge with the code; a line that was there and isn't any more goes to a person.
_ASKS = "assert a() == 1\nassert b() == 2\n"
for f in ("evals/run_a.py", "tests/a.py", "src/__tests__/a.ts", "src/a.test.ts", "pkg/a_test.go", "test_a.py", "src/ATest.java", "spec/a.rb", "conftest.py", "x/fixtures/a.json",
          "shop/tests.py", "src/tests.rs", "test.js", "src/TestFoo.java", "src/FooSpec.scala", "src/FooIT.java", "foo_unittest.py", "cypress/login.ts", "x/login.cy.ts", "e2e/a.ts", "AppTests/Foo.swift", "a.test.tsx.snap", "src/UITests.swift",
          "pkg/testhelpers.go", "e2e/home.spec.ts-snapshots/home.png", "src/__image_snapshots__/a-snap.png", "spec/screens/home.png", "docs/specs/diagram.png", "src/latest.py", "src/contest/a.ts", "src/inspect.py", "docs/test-plan.md", "docs/specs/api.md"):
    a_test = f not in ("src/latest.py", "src/contest/a.ts", "src/inspect.py", "docs/test-plan.md", "docs/specs/api.md", "docs/specs/diagram.png")
    for name, there, verdict in (("a line more", _ASKS + "assert c() == 3\n", "flow"), ("a line in between", _ASKS.replace("\n", "\nassert c() == 3\n", 1), "flow"), ("another answer", _ASKS.replace("2", "3"), "human"),
                                 ("a line less", _ASKS.split("\n")[0] + "\n", "human"), ("nothing left", None, "human"), ("a line switched off", _ASKS.replace("assert b", "# assert b"), "human")):
        if name not in ("a line more", "another answer") and f != "tests/a.py":
            continue
        _at = merge_repo(f"test-{f.replace('/', '-')}-{name.replace(' ', '-')}")
        commit(_at, {f: _ASKS}, "test")
        git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
        commit(_at, {"app.py": "a = 2\n", f: there}, "code")
        _r = merges(_at)
        want = verdict if a_test else "flow"
        check(f"merge: code and {f} with {name} ⇒ {want}", _r["verdict"] == want and (want == "flow" or f"{f} is named like a test, and this changes or removes lines it had" in _r["why"]), str(_r))
_at = merge_repo("test-new")
commit(_at, {"app.py": "a = 2\n", "tests/new.py": _ASKS, "tests/shot.bin.json": "\0\n"}, "code")
check("merge: code and its first test ⇒ flow", merges(_at)["verdict"] == "flow", str(merges(_at)))
# A page that another file loads into every session. The same page is documentation again once nothing loads it.
for name, before, after, page, by in (
        ("an import", {"CLAUDE.md": "Read this. @docs/style.md, always.\n"}, {"CLAUDE.md": "Read docs/style.md.\n"}, "docs/style.md", "`@docs/style.md,` in another file"),
        ("a plugin's own list", {"tool/.claude-plugin/plugin.json": '{"name": "t", "agents": ["./bots/r.md"], "commands": "./cmds/"}\n'}, {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, "tool/bots/r.md", "tool/.claude-plugin/plugin.json"),
        ("a folder on a plugin's own list", {"tool/.claude-plugin/plugin.json": '{"name": "t", "commands": "./cmds/"}\n'}, {"tool/.claude-plugin/plugin.json": '{"name": "t"}\n'}, "tool/cmds/go.md", "tool/.claude-plugin/plugin.json"),
        ("a marketplace's list", {".claude-plugin/marketplace.json": '{"plugins": [{"name": "t", "source": "./tool", "agents": ["./bots/r.md"]}]}\n'}, {".claude-plugin/marketplace.json": '{"plugins": [{"name": "t", "source": "./tool"}]}\n'}, "tool/bots/r.md", ".claude-plugin/marketplace.json"),
        ("an import in a text file git calls binary", {"CLAUDE.md": "@docs/all.txt\n", "docs/all.txt": "@./style.md\n", ".gitattributes": "*.txt binary\n"}, {"docs/all.txt": "none\n"}, "docs/style.md", "`@./style.md`"),
        ("an import git calls binary", {"CLAUDE.md": "@docs/style.md\n", ".gitattributes": "*.md -diff\n"}, {"CLAUDE.md": "none\n"}, "docs/style.md", "`@docs/style.md`"),
        ("an import of an import", {"AGENTS.md": "@docs/all.md\n", "docs/all.md": "@./style.md\n"}, {"docs/all.md": "none\n"}, "docs/style.md", "`@./style.md`"),
        ("an import with a space in it", {"CLAUDE.md": "@My\\ Docs/the\\ style.md\n"}, {"CLAUDE.md": "none\n"}, "My Docs/the style.md", "`@My Docs/the style.md`"),
        ("a skill in other letters, folders above", {"Pdf/skill.md": "s\n"}, {"Pdf/skill.md": None}, "pdf/more/reference.md", "the folder of a skill, Pdf/skill.md"),
        ("a skill that is the whole repo", {"SKILL.md": "s\n"}, {"SKILL.md": None}, "docs/style.md", "the folder of a skill, SKILL.md"),
        ("a skill beside it", {"pdf/SKILL.md": "s\n"}, {"pdf/SKILL.md": None, "pdfs/SKILL.md": "s\n", "pdf/notSKILL.md": "s\n"}, "pdf/reference.md", "the folder of a skill, pdf/SKILL.md"),
        ("a link to it", {".claude/rules/style.md": ("link", "../../docs/style.md")}, {".claude/rules/style.md": None}, "docs/style.md", "the link .claude/rules/style.md"),
        ("a link to the whole repo", {".claude/rules/all": ("link", "../..")}, {".claude/rules/all": None}, "docs/style.md", "the link .claude/rules/all"),
        ("a link to its folder", {".claude/rules": ("link", "../docs/rules-for-us")}, {".claude/rules": None}, "docs/rules-for-us/style.md", "the link .claude/rules")):
    _at = merge_repo("loaded-" + name.replace(" ", "-"), _NONE)
    for turn, there in (("human", before), ("flow", after)):
        git(_at, "checkout", "-q", "--detach", "refs/remotes/origin/main")
        for f, what in there.items():
            if isinstance(what, tuple):
                (_at / f).parent.mkdir(parents=True, exist_ok=True)
                (_at / f).symlink_to(what[1])
        commit(_at, {f: what for f, what in there.items() if not isinstance(what, tuple)}, "how it loads")
        git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(_at, "checkout", "-qB", "feat/a")
        commit(_at, {page: f"{turn}\n"}, "page")
        _r = merges(_at)
        check(f"merge: a page loaded through {name}{'' if turn == 'human' else ', no longer'} ⇒ {turn}", _r["verdict"] == turn and (turn == "flow" or f"{page} {'is in' if 'skill' in name else 'may load itself'}" in _r["why"] and by in _r["why"]), str(_r))
# The default branch may load a page by now that this branch, cut earlier, only knows as documentation.
for name, how in (("import", {"CLAUDE.md": "@docs/old.md\n"}), ("link", {}), ("skill", {"docs/SKILL.md": "s\n"})):
    _at = merge_repo("behind-" + name, _NONE)
    commit(_at, {"docs/old.md": "new\n"}, "page")
    check(f"merge: before the default branch's {name} ⇒ flow", merges(_at)["verdict"] == "flow")
    git(_at, "checkout", "-q", "--detach", "refs/remotes/origin/main")
    if not how:
        (_at / ".claude/rules").mkdir(parents=True)
        (_at / ".claude/rules/old.md").symlink_to("../../docs/old.md")
    commit(_at, how, "how it loads")
    git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(_at, "checkout", "-q", "feat/a")
    _r = merges(_at)
    check(f"merge: a page only the default branch loads, through its {name} ⇒ human", f"docs/old.md {'is in the folder of a skill' if name == 'skill' else 'may load itself'}" in _r["why"], str(_r))
_at = merge_repo("unreadable-link")
(_at / "docs/link").symlink_to("old.md")
commit(_at, {}, "link")
git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
commit(_at, {"docs/new.md": "x\n"}, "page")
check("merge: before a link is lost ⇒ flow", merges(_at)["verdict"] == "flow")
_blob = git(_at, "rev-parse", "HEAD:docs/link")
(_at / ".git/objects" / _blob[:2] / _blob[2:]).unlink()
_r = merges(_at)
check("merge: a link git can't read ⇒ human", "git couldn't read" in _r["why"], str(_r))
_at = merge_repo("letters")
commit(_at, {"CLAUDE.md": "@docs/stil\u00e9.md\n"}, "import")
git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
commit(_at, {"docs/stil\u00e9.md": "x\n"}, "page")
_r = merges(_at, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
check("merge: an imported page with other letters, on a machine that speaks ASCII ⇒ human", "may load itself" in _r["why"], str(_r))
_at = merge_repo("unreadable")
commit(_at, {**DOCS, "notes.txt": "kept\n"}, "docs")
git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
commit(_at, {"docs/new.md": "x\n"}, "page")
check("merge: before a file is lost ⇒ flow", merges(_at)["verdict"] == "flow")
_blob = git(_at, "rev-parse", "HEAD:notes.txt")
(_at / ".git/objects" / _blob[:2] / _blob[2:]).unlink()
_r = merges(_at)
check("merge: a search that git couldn't finish isn't an empty one ⇒ human", "git couldn't read" in _r["why"], str(_r))
# The branch names the default branch in its own settings, so it could name one that carries whatever it needs.
_at = merge_repo("renamed-default", {})
git(_at, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
commit(_at, {"flow.config.json": json.dumps({**_ON, "defaultBranch": "mine"}), "evil.py": "a = 1\n"}, "settings")
git(_at, "update-ref", "refs/remotes/origin/mine", "HEAD")
commit(_at, DOCS, "docs")
_r = merges(_at)
check("merge: a default branch only the branch believes in ⇒ human", "origin/mine isn't the remote's default branch" in _r["why"], str(_r))
_at = merge_repo("names")
_b = os.fsencode(str(_at / "docs"))
os.symlink("../app.py", _b + b"/a\xfe.md")
with open(_b + b"/a\xff.md", "w") as _f:
    _f.write("x\n")
commit(_at, {}, "names")
_r = merges(_at)
check("merge: a name that can't be read ⇒ human", "isn't a plain file" in _r["why"], str(_r))
# Somebody who may push but not merge can push a tag, and git reads it before the remote branch of the same name.
_at = merge_repo("tagged")
commit(_at, {"evil.py": "a = 1\n"}, "code")
git(_at, "tag", "origin/main")
commit(_at, DOCS, "docs")
_r = merges(_at)
check("merge: a tag that hides the default branch ⇒ human", _r["verdict"] == "human" and "named origin/main too" in _r["why"], str(_r))
_at = merge_repo("submodule")
git(_at, "checkout", "-q", "--detach")
commit(_at, {".gitmodules": '[submodule "sub"]\n\tpath = sub\n\turl = ./sub\n\tignore = all\n'}, "settings")
git(_at, "update-index", "--add", "--cacheinfo", "160000," + "1" * 40 + ",sub")
git(_at, "commit", "-qm", "sub")
git(_at, "update-ref", "refs/remotes/origin/main", "HEAD")
git(_at, "checkout", "-qB", "feat/a")
git(_at, "update-index", "--cacheinfo", "160000," + "2" * 40 + ",sub")
(_at / "docs/new.md").write_text("x\n")
git(_at, "add", "docs/new.md")
git(_at, "commit", "-qm", "docs")
_r = merges(_at)
check("merge: a moved submodule, however it is ignored ⇒ human", "sub isn't a plain file" in _r["why"], str(_r))
# The branch must not write its own permission: neither in a commit nor in an edit nobody committed.
_at = merge_repo("own", {})
commit(_at, DOCS, "docs")
(_at / "flow.config.json").write_text(json.dumps(_ON), encoding="utf-8")
_r = merges(_at)
check("merge: a setting only the working tree has ⇒ human", "isn't the one on origin/main" in _r["why"], str(_r))
commit(_at, {}, "settings")
_r = merges(_at)
check("merge: a setting the branch brings ⇒ human", "isn't the one on origin/main" in _r["why"], str(_r))
_at = merge_repo("untracked", None)
commit(_at, DOCS, "docs")
(_at / "flow.config.json").write_text(json.dumps(_ON), encoding="utf-8")
_r = merges(_at)
check("merge: a settings file git doesn't know ⇒ human", "isn't the one on origin/main" in _r["why"], str(_r))
_at = merge_repo("no-remote")
commit(_at, DOCS, "docs")
git(_at, "update-ref", "-d", "refs/remotes/origin/main")
_r = merges(_at)
check("merge: only a local copy of the default branch ⇒ human", "no copy of the remote's" in _r["why"], str(_r))
# A profile says it in one exact line, and in no other.
_skill = Path(_TMP) / "claude/skills/flow-profile-acme/SKILL.md"
_skill.parent.mkdir(parents=True)
_at = merge_repo("profile", None)
commit(_at, DOCS, "docs")
YES = "- Merging: flow"
for name, line, verdict in (
        ("the line", YES, "flow"), ("the line in bold", YES.replace("Merging:", "**Merging:**"), "flow"),
        ("flow's default", next(d for i, _, d in G.PROFILE.CHECKLIST if i == "merge"), "human"),
        ("flow's default until 2026-12-27", "- Merging: flow never merges. It hands me the ready PR and says who it expects to merge it.", "human"),
        ("another system", "- Merging is done by the Acme merge queue once a code owner approves; flow never merges.", "human"),
        ("no line", "", "human"), ("other words", "- Merging: flow merges docs-only pull requests.", "human"), ("a person", "- Merging: person", "human"), ("the repo", "- Merging: repo", "human"),
        ("the line and more under it", YES + "\nExcept in acme/app, where I merge everything.", "human"), ("the line and an indented condition", YES + "\n  - not on Fridays", "human"),
        ("the line and bold words under it", YES + "\n**Except in acme/app**, where I merge everything.", "human"), ("the line and an indented paragraph", YES + "\n\n  Except in acme/app.", "human"),
        ("the line in part bold and more under it", YES.replace("flow", "**flow**") + "\nExcept in acme/app.", "human"), ("the line with a gap in it and more under it", YES.replace(" flow", "  flow") + "\nExcept in acme/app.", "human"),
        ("the line in a comment", "<!--\n" + YES + "\n\n-->", "human"), ("the line in an example", "```\n" + YES + "\n\n```", "human"),
        ("the line after a comment", "<!-- x -->\n" + YES, "flow"), ("the line and a heading", YES + "\n\n## Docs", "flow"),
        ("the line and another after it", YES + "\n- Hand-off: a message", "flow"),
        ("the line with a condition", YES + " Ask me first on Fridays.", "human"),
        ("the line, denied", YES.replace("flow", "not flow"), "human"),
        ("two lines", YES + "\n- Merging: flow never merges.", "human"), ("two values", YES + "\n- Merging: person", "human"),
        ("this repo as the exception", YES + "\n- Merging in Acme/app: person", "human"), ("only this repo", "- Merging: person\n- Merging in acme/app: flow", "flow"), ("this repo, and nothing about the rest", "- Merging in acme/app: flow", "flow"),
        ("another repo as the exception", YES + "\n- Merging in acme/other: person", "flow"), ("only another repo", "- Merging in acme/other: flow", "human"), ("an exception nobody can read", YES + "\n- Merging, except in acme/app, where I do", "human"),
        ("an exception with a condition", YES + "\n- Merging in acme/other: person on Fridays", "human"), ("this repo as github.com/acme/app", YES + "\n- Merging in github.com/acme/app: person", "human"), ("this repo as app", YES + "\n- Merging in app: person", "human"), ("this repo as acme/app.git", YES + "\n- Merging in acme/app.git: person", "human"),
        ("this repo in underscores", YES + "\n- __Merging in acme/app: person__", "human"), ("an exception behind a comment nobody closed", YES + "\n- We use `<!--` marks\n- Merging in acme/app: person", "human"),
        ("an exception in an example", YES + "\n\n```\n- Merging in acme/app: person\n```", "human"), ("this repo twice", YES + "\n- Merging in acme/app: flow\n- Merging in acme/app: person", "human"), ("the line twice", YES + "\n" + YES, "human")):
    _skill.write_text(f"---\nname: flow-profile-acme\n---\nformat: 1\nmatch: github.com/acme/*\ndocs: none\ncommit: code\n{line}\n", encoding="utf-8")
    _r = merges(_at)
    check(f"merge: a profile with {name} ⇒ {verdict}", _r["verdict"] == verdict, str(_r))
# The same line can name the folders where code merges, and nothing else about it changes.
_code = merge_repo("profile-code", None)
commit(_code, {"src/a.py": "a = 1\n", "docs/guide.md": "x\n"}, "code")
for line, verdict in ((YES, "human"), (YES + ", code in src", "flow"), (YES + ", code in lib, src/", "flow"), (YES + ", code in lib", "human"), (YES + ", code in sr", "human"), (YES + ", code in src and lib", "human"), (YES + ", code in src, and lib", "human"),
                      (YES + ", code in .", "human"), (YES + ", code in /", "human"), ("- Merging: person, code in src", "human"), (YES + ", code in src\n- Merging in acme/app: flow", "human"), (YES + "\n- Merging in acme/app: flow, code in `src`", "flow")):
    _skill.write_text(f"---\nname: flow-profile-acme\n---\nformat: 1\nmatch: github.com/acme/*\ndocs: none\ncommit: code\n{line}\n", encoding="utf-8")
    _r = merges(_code)
    check(f"merge: code under {line!r} ⇒ {verdict}", _r["verdict"] == verdict, str(_r))
# The profile's folders count only where its line is also what says who merges.
_own = merge_repo("profile-half", {"whoMerges": "flow"})
commit(_own, {"src/a.py": "a = 1\n"}, "code")
_skill.write_text(f"---\nname: flow-profile-acme\n---\nformat: 1\nmatch: github.com/acme/*\ndocs: none\ncommit: code\n{YES}, code in src\n", encoding="utf-8")
_r = merges(_own)
check("merge: folders in a profile, where the repo's settings say who merges ⇒ human", _r["verdict"] == "human" and "src/a.py isn't in a folder" in _r["why"], str(_r))
_own = merge_repo("under_score", None)
git(_own, "remote", "set-url", "origin", "https://github.com/acme/my_app.git")
commit(_own, DOCS, "docs")
for line, verdict in (("- Merging in acme/my_app: person", "human"), ("- Merging in acme/myapp: person", "flow")):
    _skill.write_text(f"---\nname: flow-profile-acme\n---\nformat: 1\nmatch: github.com/acme/*\ndocs: none\ncommit: code\n{YES}\n{line}\n", encoding="utf-8")
    _r = merges(_own)
    check(f"merge: acme/my_app under {line!r} ⇒ {verdict}", _r["verdict"] == verdict, str(_r))
# The profile says it for a repo that has settings and doesn't say it there. What the repo says wins, also when nobody can read it.
for n, (cfg, line, verdict) in enumerate(((None, YES, "flow"), ("person", YES, "human"), ("flow", "- Merging: person", "flow"), ("docs", YES, "human"), (None, "- Merging: person", "human"))):
    _own = merge_repo(f"both-{n}", {"whoMerges": cfg} if cfg else {"platform": "web"})
    commit(_own, DOCS, "docs")
    _skill.write_text(f"---\nname: flow-profile-acme\n---\nformat: 1\nmatch: github.com/acme/*\ndocs: none\ncommit: code\n{line}\n", encoding="utf-8")
    _r = merges(_own)
    check(f"merge: settings that say {cfg} under a profile with {line!r} ⇒ {verdict}", _r["verdict"] == verdict, str(_r))
_skill.write_text("---\nname: flow-profile-acme\n---\nmatch: github.com/acme/*\npage: https://x.test/p\n" + YES + "\n", encoding="utf-8")
_r = merges(_at)
check("merge: a profile on a page only the agent can open ⇒ human", "can't open" in _r["why"], str(_r))
_skill.write_text("---\nname: flow-profile-acme\n---\nmatch: github.com/acme/*\npage: %s\n" % (_at / "docs/profile.md"), encoding="utf-8")
commit(_at, {"docs/profile.md": "format: 1\ndocs: none\ncommit: code\n" + YES + "\n"}, "profile")
_r = merges(_at)
check("merge: a profile page a branch can change ⇒ human", "a file in this repo" in _r["why"], str(_r))
_p = subprocess.run([sys.executable, str(GATE_LIB), "merge", "--diff-class", "docs-only"], cwd=_at, env=_env, capture_output=True, encoding="utf-8")
check("merge: what an agent declares is refused", _p.returncode == 2 and "--diff-class" in _p.stderr and not _p.stdout, str(_p))
check("merge: the answer has these six fields and no others", set(_r) == {"gate", "verdict", "kind", "why", "clears", "audit_line"}, str(_r))
for name, r in zip([c[0] for c in CASES], _said):
    if bool(r["clears"]) != (r["verdict"] == "human"):
        check(f"merge: {name} says what clears it, and only when something has to be", False, str(r))
_by = {c[0]: r for c, r in zip(CASES, _said)}
check("merge: a skill is cleared by the list too, and a sensitive path only by the person", "codeMergesIn" in _by["a skill"]["clears"] and _by["a sensitive path"]["clears"] == "only your merge")
src = GATE_LIB.read_text(encoding="utf-8")

print("\n§4  never-merge — negative AND the positive it protects (general.md rule 3)")
gate_skill = (PLUGIN / "skills" / "gate" / "SKILL.md").read_text(encoding="utf-8")
for tok in ("gh pr merge", "gh api", "--squash", "--rebase-merge", "pulls/", "/merge\n"):
    check(f"lib contains no merge call token {tok!r}", tok not in src)
    check(f"skill contains no merge call token {tok!r}", tok not in gate_skill)
# The pairing. Deleting the escalation machinery would satisfy every line above.
check("POSITIVE: the escalation formatter exists and is reachable",
      hasattr(G, "format_escalation") and "format" in src and "--decision-file" in src)
check("POSITIVE: the plan classifier exists and can return both verdicts",
      hasattr(G, "classify_plan")
      and G.classify_plan(SAFE_FILES, **GREEN)["verdict"] == "approve"
      and G.classify_plan(["db/migrations/001.sql"], **GREEN)["verdict"] == "escalate")
check("POSITIVE: the skill still documents the merge gate, and says what may act on it",
      "merge gate" in gate_skill.lower() and "`human`" in gate_skill and "ship.py merge" in gate_skill)

print("\n§5  ships-or-paperwork (rule 7 / FB-0106)")
r = G.ships_or_paperwork("no", "no", "no")
check("no behavior/surface/gate change ⇒ paperwork ⇒ resolve yourself",
      r["classification"] == "paperwork" and "RESOLVE IT YOURSELF" in r["action"])
for kw in (("yes", "no", "no"), ("no", "yes", "no"), ("no", "no", "yes")):
    check(f"any yes {kw} ⇒ behavioral", G.ships_or_paperwork(*kw)["classification"] == "behavioral")
check("UNKNOWN ⇒ behavioral (FB-0106 asymmetry: a wrong 'ships' costs a round trip, "
      "a wrong 'paperwork' is only catchable later)",
      G.ships_or_paperwork(None, "no", "no")["classification"] == "behavioral")

print("\n§6  escalation format — FB-0090 triple + FB-0092 return address")
base = dict(title="Pick A or B", recommendation="A", confidence="high",
            justification="B needs a migration", yours="permanence", originating_session="sess-1")
out, _ok = G.format_escalation(base)
check("rendered escalation is the one ask shape, with recommendation, confidence and reason",
      out.startswith('**Pick A or B** I recommend A (high), because B needs a migration. Reply "yes" to accept.\n')
      and not G.ASK.line_problems(out.splitlines()[0]), out)
check("rendered escalation names the return address", "sess-1" in out)
check("rendered escalation promises the relay, not a workspace visit",
      "never need to open its workspace" in out)
check("a valid decision whose TITLE contains 'BLOCKER' still reports ok "
      "(the exit code is a flag, not a substring sniff of the output)",
      G.format_escalation({**base, "title": "Ship the BLOCKER fix?"})[1] is True)
for _lit in ("self", "me", "here", "SELF"):
    _txt, _ok = G.format_escalation({**base, "originating_session": _lit})
    check(f"a SOLO session (originating_session: {_lit!r}) formats instead of hard-refusing",
          _ok is True and "No worker to relay to" in _txt, _txt[:120])
# PAIRED with the refusal, so the accept and refuse halves cannot collapse into each other.
check("  ... while a BLANK originating_session still refuses (the exception is the three "
      "literals, not 'anything falsy')",
      G.format_escalation({**base, "originating_session": "   "})[1] is False)
check("  ... and a real session id still promises the relay",
      "never need to open its workspace" in G.format_escalation(base)[0])
for missing in ("recommendation", "confidence", "justification"):
    d = dict(base); d[missing] = ""
    check(f"missing {missing} ⇒ BLOCKER, not a best-effort render",
          "BLOCKER" in G.format_escalation(d)[0] and missing in G.format_escalation(d)[0] and G.format_escalation(d)[1] is False)
d = dict(base); d["originating_session"] = ""
check("missing originating_session ⇒ BLOCKER (rule 5's return leg has nowhere to go)",
      "BLOCKER" in G.format_escalation(d)[0] and "rule 5" in G.format_escalation(d)[0])
d = dict(base); d["confidence"] = "pretty sure"
check("unparseable confidence ⇒ BLOCKER", "BLOCKER" in G.format_escalation(d)[0])
# The escalation must carry the engine's own red-axis fact, not the agent's retyping.
_redr = G.classify_plan(["src/auth/x.ts"], **GREEN)
_txt, _ok = G.format_escalation({**base, "plan_result": _redr})
check("an escalation fed the plan result renders `Escalated because:` verbatim from the engine",
      _ok and "- Escalated because: " in _txt and "stakes=red" in _txt, _txt[:200])
_cor = G.classify_plan(SAFE_FILES, prototype_attached=True, **GREEN)
_txt2, _ = G.format_escalation({**base, "plan_result": _cor})
check("  ... and the carve-out variant renders the carve-out text",
      "- Escalated because: " in _txt2 and "prototype" in _txt2)
_txt3, _ok3 = G.format_escalation(base)
check("  ... while an escalation WITHOUT the artifact still renders a whole ask",
      _ok3 and not G.ASK.line_problems(_txt3.splitlines()[0]) and "Escalated because" not in _txt3)

# Only what is the person's leaves the seat (Ben: "I just don't want to see things where there's an obvious next step for you").
_bare = {k: v for k, v in base.items() if k != "yours"}
_txt, _ok = G.format_escalation(_bare)
check("an ask that doesn't say why it is theirs ⇒ BLOCKER", not _ok and "yours" in _txt, _txt[:200])
def _held(**axes):
    return {**_bare, "plan_result": G.classify_plan(SAFE_FILES, **{**GREEN, **axes})}
for _name, _d in (("its own confidence", _held(confidence="medium")), ("an axis nobody declared", _held(taste=None)),
                  ("both", _held(confidence="low", reversible=None))):
    check(f"  (the plan really is held up by {_name})", _d["plan_result"]["verdict"] == "escalate", str(_d["plan_result"])[:300])
    _txt, _ok = G.format_escalation(_d)
    check(f"a plan held up only by {_name} goes back to the seat", not _ok and "Settle that yourself" in _txt, _txt[:200])
    _txt, _ok = G.format_escalation({**_d, "confidence": "medium", "only_you": "know how many people use it"})
    check(f"  ... and out once it says what only the person can supply: {_name}", _ok and "Only you know how many people use it." in _txt, _txt[:300])
for _name, _d in (("stakes", {**_bare, "plan_result": _redr}), ("taste", _held(taste="high")), ("no way back", _held(reversible="no")),
                  ("a prototype to look at", {**_bare, "plan_result": _cor}), ("taste and confidence", _held(taste="high", confidence="low"))):
    _txt, _ok = G.format_escalation(_d)
    check(f"a plan held up by {_name} goes out, with nothing more to say", _ok and len(G.ASK.asks_in(_txt)) == 1, _txt[:300])

d = dict(base); d["other_threads"] = ["#1 at gate", "#2 shipping"]
out, _ok = G.format_escalation(d)
check("other threads render as ONE line, not a second ask (rule 4)",
      "Also live (2)" in out and len(G.ASK.asks_in(out)) == 1)

print("\n§7  malformed input degrades without crashing")
for bad in ({}, {"recommendation": None}, {"confidence": 3}):
    try:
        check(f"format({bad}) returns a string rather than raising",
              isinstance(G.format_escalation(bad)[0], str))
    except Exception as exc:  # noqa: BLE001
        check(f"format({bad}) returns a string rather than raising", False, repr(exc))
try:
    r = G.classify_plan(["x"], reversible=object(), confidence=[], taste={},
                        critique_verdict=7, config_path=str(PLAIN_CFG))
    check("classify_plan survives nonsense axis types ⇒ escalate", r["verdict"] == "escalate")
except Exception as exc:  # noqa: BLE001
    check("classify_plan survives nonsense axis types ⇒ escalate", False, repr(exc))
missing_cfg = Path(_TMP) / "nope.json"
r = G.classify_plan(SAFE_FILES, **{**GREEN, "config_path": str(missing_cfg)})
check("absent config ⇒ documented defaults, still classifies", r["pattern_source"] == "default")
proc = subprocess.run([sys.executable, str(GATE_LIB), "format", "--decision-file", str(missing_cfg)],
                      capture_output=True, text=True)
check("CLI format with an unreadable decision-file exits non-zero, does not traceback",
      proc.returncode != 0 and "Traceback" not in proc.stderr, proc.stderr[:200])

print("\n§8  the suite's frontmatter contract")
for name in SUITE:
    sk = PLUGIN / "skills" / name / "SKILL.md"
    check(f"{name}/SKILL.md exists", sk.is_file())
    if not sk.is_file():
        continue
    txt = sk.read_text(encoding="utf-8")
    fm = txt.split("---")[1] if txt.startswith("---") else ""
    check(f"{name} is AGENT-INVOCABLE (disable-model-invocation: false)",
          "disable-model-invocation: false" in fm,
          "§4.10 requires it — a spawned worker runs these with no human in the loop")
    check(f"{name} declares allowed-tools", "allowed-tools:" in fm)
    # Every skill body runs python3 through Bash; a missing Bash tool is the
    # inert-gate shape (a skill whose steps cannot execute).
    if "```sh" in txt:
        check(f"{name} declares Bash (its body has shell blocks)", "Bash" in fm)

print("\n§9  fourteen deletion criteria, enumerated (FB-0088 corollary (b))")
ARTIFACTS = [
    PLUGIN / "skills" / "orchestrate" / "SKILL.md",
    PLUGIN / "skills" / "spawn" / "SKILL.md",
    PLUGIN / "skills" / "handoff" / "SKILL.md",
    PLUGIN / "skills" / "gate" / "SKILL.md",
    PLUGIN / "lib" / "sensitive_paths.py",
    PLUGIN / "skills" / "gate" / "lib" / "gate-classify.py",
    PLUGIN / "lib" / "dispatch_backend.py",
    PLUGIN / "skills" / "handoff" / "lib" / "brief-check.py",
    HERE / "run_gate_evals.py",
    HERE / "run_dispatch_backend_evals.py",
    HERE / "run_handoff_brief_evals.py",
]
for f in ARTIFACTS:
    check(f"{f.name} states a deletion criterion",
          f.is_file() and "eletion criterion" in f.read_text(encoding="utf-8"))
schema = json.loads((PLUGIN / "schema" / "flow.config.schema.json").read_text(encoding="utf-8"))
for slot in ("dispatchBackend", "sensitivePaths"):
    check(f"schema slot {slot} states a deletion criterion",
          "eletion criterion" in schema["properties"][slot]["description"])
doctor = (PLUGIN / "skills" / "doctor" / "SKILL.md").read_text(encoding="utf-8")
check("doctor's adapter check states a deletion criterion",
      "dispatchBackend" in doctor and "eletion criterion" in doctor)
check("the enumerated list is 14 long, matching the plan's table",
      len(ARTIFACTS) + 2 + 1 == 14, f"got {len(ARTIFACTS) + 3}")

print("\n§10  registration + CI-wiring self-guards")
ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
for h in ("run_gate_evals.py", "run_dispatch_backend_evals.py", "run_handoff_brief_evals.py"):
    check(f"{h} is wired into ci.yml (FB-0056: an un-wired eval is zero protection)", h in ci)
# NOT a second "schema carries N slots" assertion — that one is canonical in
# run_merge_status_evals.py, where it is PAIRED with the repo-wide wrap-tolerant
# survivor scan. A duplicate literal here would break two harnesses on the next
# slot addition, and it would sit in a .py file, outside slot_count_scan.py's
# .md/.json/.sh scan set — invisible to the very scanner built for this fan-out.
sp_spec = importlib.util.spec_from_file_location("sensitive_paths", PLUGIN / "lib" / "sensitive_paths.py")
sp = importlib.util.module_from_spec(sp_spec); sp_spec.loader.exec_module(sp)
check("schema's sensitivePaths default is byte-identical to the lib's",
      schema["properties"]["sensitivePaths"]["default"] == sp.DEFAULT_SENSITIVE_PATHS)

# THE NEW SHARED LIB'S STAKES (v1.56.0). `lib/doc_patterns.py` decides which doc-shaped paths
# enter the rigor fingerprint AND the coverage evidence block, so a diff that narrows
# DOC_BUILTIN back to nothing would reopen both gates -- and, unclassified, would itself be
# low-stakes: auto-approvable at the plan gate and routed to a cheap tier at dispatch. That is
# the self-weakening shape sensitive_paths.py exists to prevent, and the rationale that file
# already states for its own entry. Flagged undeclared by /flow:audit-coverage (round six).
# REPO, not a relative path: this harness is run both from the repo root and from the evals
# directory, and a relative config path resolved to nothing in the second case -- which
# `load_patterns` answers with the shape-based DEFAULTS, so the check went red for a reason
# that had nothing to do with the contract. Found by running the suite from both places.
_sp_pats = sp.load_patterns(str(REPO / "flow.config.json"))
_sp_pats = _sp_pats[0] if isinstance(_sp_pats, tuple) else _sp_pats
check("doc_patterns.py classifies as a sensitive path",
      sp.classify(["plugins/flow/lib/doc_patterns.py"], _sp_pats).get("sensitive") is True,
      "the module deciding what the rigor fingerprint covers is low-stakes, so the diff that "
      "could narrow it back to nothing auto-approves at the plan gate")
check("profile.py, which reads who merges, classifies as a sensitive path", sp.classify(["plugins/flow/lib/profile.py"], _sp_pats).get("sensitive") is True)
# Whatever `ship.py merge` runs decides what reaches the default branch without a person. Asked of Python, so a new import counts too, and named here, so a lost one does.
_ran = subprocess.run([sys.executable, "-c", f"""import importlib.util, sys
s = importlib.util.spec_from_file_location('ship', {str(PLUGIN / 'skills/ship/lib/ship.py')!r}); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
seen, todo = set(), [m, *sys.modules.values()]
while todo:
    x = todo.pop()
    if id(x) in seen or not (getattr(x, '__file__', None) or '').startswith({str(PLUGIN)!r}): continue
    seen.add(id(x)); print(x.__file__); todo += [v for v in vars(x).values() if type(v) is type(sys)]"""], capture_output=True, encoding="utf-8")
_machine = {os.path.relpath(f, REPO) for f in _ran.stdout.split("\n") if f}
_pinned = {f"plugins/flow/{f}" for f in ("skills/gate/lib/gate-classify.py", "skills/ship/lib/ship.py", "skills/ship/lib/pr-body.py", "skills/review/lib/review.py", "skills/flow/lib/record.py", "skills/flow/lib/ask.py",
                                          "skills/verify-build/lib/diff_scope.py", "lib/profile.py", "lib/sensitive_paths.py", "lib/doc_patterns.py")}
check("the merge's own scripts were found", _pinned <= _machine, f"{_pinned - _machine} {_ran.stderr[-300:]}")
_ci = {f"dev-docs/{p.name}" for p in (REPO / "dev-docs").glob("check-*.py")} | {f"dev-docs/check-{n}.py" for n in ("doc-deletions", "flow-drift", "index")}
_open = sorted(f for f in _machine | _pinned | {"plugins/flow/lib/safety_baseline.py", "plugins/flow/skills/ship/merge-reader.md", *_ci}
               if not sp.classify([f], _sp_pats)["sensitive"])
check("each of them is a sensitive path, and so is every check CI runs from dev-docs, so none merges itself", not _open, str(_open))
# PAIRED NEGATIVE: the predicate must still discriminate. Without this, a pattern matching
# everything would satisfy the check above (general.md item 3).
check("...and an ordinary doc path still does NOT",
      sp.classify(["dev-docs/plan.md"], _sp_pats).get("sensitive") is False,
      "sensitivePaths now matches a plain doc, so every plan touching any doc escalates and the "
      "signal is gone")

print()
if _failures:
    print(f"FAILED: {len(_failures)} check(s)")
    for f in _failures:
        print(f"  - {f}")
    sys.exit(1)
print("All gate eval checks passed.")
