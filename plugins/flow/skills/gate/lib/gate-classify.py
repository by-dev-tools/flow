#!/usr/bin/env python3
"""The §4.8 gate-delegation policy, as a truth table rather than a paragraph.

Canonical cloud-workflow plan §4.8 says the orchestrator may approve a worker's
plan iff **all four** axes are green — stakes low, reversible yes, confidence
high, taste low — with an always-human carve-out when a prototype is attached.
The merge gate is stricter: the owner's setting and the files decide it, and nothing is declared.
For code, `ship.py merge` then asks a fresh reader the two axes a script can't compute.

That policy is prose everywhere it is currently written down, and prose is the
wrong medium for it: **a wrong answer here fails silently.** An axis mis-read as
green auto-approves a plan that should have escalated, and nothing downstream
reports it — the work simply proceeds with one fewer human in the loop than the
policy promised. FB-0018's rule ("a positive PASS, not the absence of failure")
applied to the gate policy itself is what this module is.

What is mechanical here and what is not, deliberately:

  - **stakes** is computed, from the changed-file set × `sensitivePaths`
    (`plugins/flow/lib/sensitive_paths.py` — shared with `/flow:spawn`'s routing
    floor, one definition, two readers).
  - **reversible / taste** are *declared by the agent*. They are genuine
    judgment ("would a plain `git revert` fully undo this?", "is there a correct
    answer, or is this a product call?") and §4.10's anti-bloat guardrail says
    the judgment stays the agent's. This module takes them as inputs and refuses
    to guess.
  - **confidence** is *reused*, not invented: the plan's own HIGH/MEDIUM/LOW
    verdict plus `/flow:critique-plan`'s APPROVED. §4.8 is explicit that this
    axis introduces no new signal.
  - **the combination rule** is code. That is the part a human re-derives
    slightly differently every time, and the part whose failure is invisible.

**Every unknown escalates.** There is no input value that means "I could not
tell, proceed anyway": an absent, empty or unrecognised axis is treated as red.
`format` then sends a plan held up by nothing else back to be declared, so nobody is asked about it.
This is the same fail-safe direction `sensitive_paths.py` takes and for the same
reason — a wrong escalation costs one human decision, a wrong approval costs the
gate.

**This module never merges, and could not.** It classifies and formats. Its merge verdict is `flow` only where the owner's setting says so
(`lib/profile.py`), for documentation and for code that touches nothing listed below; `ship.py merge` asks for it, checks the rest, and is the one thing here that merges.

**Deletion criterion (FB-0088):** delete with `/flow:gate`, or earlier if the
combination rule collapses to a single mechanical predicate (all four axes
computable from the diff), at which point it belongs in `pr-coherence.py`
beside the other deterministic gate checks rather than standing alone.

Stdlib only. No network, no side effects on import. Python 3.7+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Import the shared stakes predicate. `plugins/flow/lib/` is two levels up from
# `skills/gate/lib/`; resolve by path so this works from any cwd.
_LIB = Path(__file__).resolve().parents[3] / "lib"
_ASK = _LIB.parent / "skills" / "flow" / "lib"        # ask.py: the one shape of every question to a person
for _dir in (_LIB, _ASK, _LIB.parent / "skills" / "verify-build" / "lib"):
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))
try:
    import sensitive_paths  # type: ignore
    import ask as ASK  # type: ignore
    import diff_scope  # type: ignore
    import doc_patterns  # type: ignore
    from file_patterns import DEFAULT_UI_PATTERN  # type: ignore
except ImportError as exc:  # pragma: no cover - exercised by the broken-install eval
    print(
        f"[gate-classify] ⚠️ BLOCKER: could not import the shared sensitivePaths predicate "
        f"from {_LIB} ({exc}). The stakes axis cannot be computed, so NO gate verdict is "
        f"available — this is not an approval. Reinstall the flow plugin.",
        file=sys.stderr,
    )
    sys.exit(2)

PREFIX = "[gate-classify]"
PROFILE = ASK.profile_lookup()

_YES = {"yes", "y", "true"}
_NO = {"no", "n", "false"}


def _tri(value):
    """Normalise a yes/no axis to `green` / `red` / `unknown`.

    `unknown` is returned for anything not explicitly recognised, including
    None, the empty string and non-string types. Callers treat `unknown`
    exactly like `red`; it is kept distinct only so the report can say *why*
    an axis is red.

    There is deliberately no polarity flag. `ships_or_paperwork` is the one
    caller that looks like it wants inversion, and it cannot use one — it needs
    `unknown ⇒ ships`, which a polarity flag cannot express — so the flag would
    have had no reachable call site.
    """
    if value is None:
        return "unknown"
    v = str(value).strip().lower()
    if not v:
        return "unknown"
    if v in _YES:
        return "green"
    if v in _NO:
        return "red"
    return "unknown"


def _declared_axis(value, green_vocab, red_vocab, whys):
    """One shape for 'normalise an agent-declared axis, attach a per-state why'.

    Written once because there were two of them twenty lines apart in the same
    function, in two different spellings — a third axis would otherwise force
    the author to guess which one to copy.
    """
    v = str(value or "").strip().lower()
    state = "green" if v in green_vocab else "red" if v in red_vocab else "unknown"
    why = whys[state].format(value=repr(value)) if state == "unknown" else whys[state]
    return {"state": state, "why": why}


def _confidence_axis(confidence, critique_verdict):
    """§4.8: HIGH confidence **and** critique APPROVED with no open MEDIUM/LOW."""
    # `str()` before `.strip()`: a caller passing a non-string (a JSON number, a
    # list from a malformed findings buffer) must not crash the classifier. A gate
    # that raises is a gate that did not run, and the surrounding skill would be
    # left reporting nothing rather than escalating. Coerced, these fall through to
    # `unknown`, which escalates — the correct answer for input we cannot read.
    c = str(confidence or "").strip().lower()
    q = str(critique_verdict or "").strip().lower()
    if c not in {"high", "medium", "low"}:
        return "unknown", f"plan confidence not stated (got {confidence!r})"
    if q not in {"approved", "redirect", "findings"}:
        return "unknown", f"/flow:critique-plan verdict not stated (got {critique_verdict!r})"
    if c != "high":
        return "red", f"plan confidence is {c.upper()}, not HIGH"
    if q != "approved":
        return "red", f"/flow:critique-plan returned {q.upper()}, not APPROVED"
    return "green", "confidence HIGH and critique APPROVED"


def classify_plan(
    changed_files,
    reversible=None,
    confidence=None,
    critique_verdict=None,
    taste=None,
    prototype_attached=False,
    config_path="flow.config.json",
):
    """The four-axis plan-gate classification. Returns a dict; never raises."""
    patterns, source, warnings = sensitive_paths.load_patterns(config_path)
    stakes_raw = sensitive_paths.classify(changed_files, patterns)

    axes = {}
    # Stakes — computed, not declared.
    if not changed_files:
        # No file list is not "nothing is sensitive"; it is "we do not know".
        axes["stakes"] = {
            "state": "unknown",
            "why": "no changed-file list supplied, so sensitivePaths could not be evaluated",
        }
    elif stakes_raw["sensitive"]:
        names = sorted({m["pattern"] for m in stakes_raw["matches"]})
        axes["stakes"] = {
            "state": "red",
            # `sensitive_paths.classify()` returns only sensitive/matches — a
            # "reason" is set exclusively by its CLI fail-safe paths, which this
            # function never calls. An `or stakes_raw.get("reason")` here would
            # read as a connected wire and never carry anything.
            "why": f"diff touches sensitivePaths ({', '.join(names)})",
            "matches": stakes_raw["matches"],
        }
    else:
        axes["stakes"] = {"state": "green", "why": "diff touches no sensitivePaths entry"}

    axes["reversible"] = _declared_axis(reversible, _YES, _NO, {
        "green": "a plain `git revert` fully undoes this — no migration, no external side effect",
        "red": "declared NOT two-way-door (migration, released artifact, or other external side effect)",
        "unknown": "reversibility not declared (got {value})",
    })

    cstate, cwhy = _confidence_axis(confidence, critique_verdict)
    axes["confidence"] = {"state": cstate, "why": cwhy}

    # `taste` is stated as low/high; low is the green one.
    axes["taste"] = _declared_axis(taste, {"low"}, {"high"}, {
        "green": "a correct answer exists and is checkable by tests/critique",
        "red": "this is a visual / UX / product call",
        "unknown": "taste not declared (got {value})",
    })

    reds = [k for k, v in axes.items() if v["state"] != "green"]

    carve_out = None
    if prototype_attached:
        carve_out = (
            "prototype attached (§4.8 carve-out) — the prototype IS the high-taste artifact, "
            "so this plan gate is always human regardless of the other four axes"
        )

    approved = (not reds) and carve_out is None
    result = {
        "gate": "plan",
        "verdict": "approve" if approved else "escalate",
        "axes": axes,
        "red_axes": reds,
        "carve_out": carve_out,
        "pattern_source": source,
        "warnings": warnings,
    }
    result["audit_line"] = render_audit_line(result)
    return result


# Documentation a person has to merge all the same. The line is what loads itself: a page every session starts with is behaviour, and one somebody
# looks up is documentation, unless it is part of a skill. So: what agents take as instructions, what a test reads, who approves what, what the license allows,
# and anything a tool keeps in a folder of its own, such as `.github/`.
NAMES = r"(^|/)(CLAUDE|AGENTS?|GEMINI|QWEN|WARP|CRUSH|REPLIT|CODEOWNERS|LICEN[CS]E|COPYING|NOTICE)\b[^/]*$"
PROMPTS = re.compile(r"(^|/)(rules|commands|output-styles|prompts)/", re.I)
TESTED = r"(^|/)(evals?|(test[-_]?)?fixtures|_*tests?_*|test[-_]?data|_*snapshots_*|goldens?)/"
WAITS = re.compile(rf"{NAMES}|(^|/)(SKILL\b[^/]*$|(skills|agents)/)|{PROMPTS.pattern}|{TESTED}", re.I)
# What agents take as instructions wherever it is, and who approves what. A code change that touches one waits, also where skills merge themselves.
INSTRUCTS = re.compile(NAMES, re.I)
# What a session, a plugin or a tool runs by itself is named in one of these: whatever sits in a dot folder, but for the ones of an editor or of CI, and a plugin's hooks and monitors.
RUNS = re.compile(r"(^|/)((hooks|monitors)/[^/]*\.json$|\.(?!git|vscode/|idea/|circleci/|buildkite/|devcontainer/|yarn/|claude/launch\.json)([^/]+/|[^/]*\.json$))", re.I)
SHIPPED = re.compile(r"(^|/)(skills|agents)/|(^|/)SKILL\.md$", re.I)
SOURCE = re.compile(diff_scope.DEFAULT_SOURCE_PATTERN)
IMPORTS = re.compile(f"{diff_scope.DEFAULT_SOURCE_PATTERN}|{DEFAULT_UI_PATTERN}")
DATA = re.compile(r"\.(json|toml|ya?ml)$", re.I)      # the review reads these as code, and a prompt or an agent can be written in one
LOCKS = re.compile(r"(^|/)([^/]*[-.]lock(b|file)?(\.[^/.]+)?|npm-shrinkwrap\.json|go\.sum|package\.resolved|requirements[^/]*\.txt)$", re.I)
READS_AS_DOCS = re.compile(r"\.(md|markdown|rst|adoc|png|jpe?g|gif|webp)$", re.I)


def is_test(f):
    """By its name or a folder's, word by word, `FooTest` and `foo_unittest` too. A word like `latest` that this takes for one costs a person a look; a test it misses can be weakened unseen."""
    words = re.findall(r"[a-z]+", re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", f).lower())
    return any(w.startswith("test") or re.search(r"tests?$|^(specs?|evals?|fixtures?|snap(shots?)?|goldens?|cypress|playwright)$", w) and w not in ("latest", "contest", "contests") for w in words) or bool(
        re.search(r"(?i:e2e|\.cy\.)|IT\.\w+$", f))


LOADS = "may load itself into every session, through "
A_SKILL = "is in the folder of a skill"
YOURS, SKILLS_WAIT = "only your merge", "`skillsMergeThemselves` set to true"


def loaded(files, base, free=()):
    """{file: why} for those of `files` that another file makes behaviour. A page in a skill's folder shapes what the skill does.
    The others load themselves: a session's instructions pull in `@docs/style.md`, and so does what they pull in, or a link such as
    `.claude/rules/style.md` or a plugin's manifest leads to it, or a hook runs it. A mention that only looks like one counts too; it costs a person one merge. A name that a hook's script puts together isn't seen.
    For a file of code, only an import in prose counts: `@/lib/a.js` in a script is that script's own. `base` is read as well: by now it may load a page
    that this branch only knows as documentation. `free`: those that may be in a skill's folder."""
    out, git = {}, ASK.RECORD.git
    for ref in (base, "HEAD"):
        # `-a`, because a repo can mark any file as binary, and then its imports aren't seen.
        said = subprocess.run(["git", "grep", "-aozE", r"@(\\ |[^[:space:]])+", ref], capture_output=True, encoding="utf-8", errors="replace")
        tree = git("ls-tree", "-r", "-z", ref)
        kept = [f.split("\t", 1) for f in (tree or "").split("\0") if f.startswith("120000 ") or f.endswith((".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"))]
        texts = {at: git("show", f"{ref}:{at}") for _, at in kept}
        if said.returncode not in (0, 1) or said.stderr or tree is None or None in texts.values():      # 1 is nothing found, also when a file couldn't be read
            return {f: LOADS + "something git couldn't read" for f in files}
        # (why, where): a link; a plugin's own list of its agents and commands, which starts at the plugin's folder, or a marketplace's, which starts at
        # each plugin's `source`, and the hooks, which nothing has to list; and the folder a skill is in.
        leads = [(f"{LOADS}the link {at}", os.path.join(os.path.dirname(at), texts[at])) for what, at in kept if what.startswith("120000 ")]
        leads += [(LOADS + at, os.path.join(os.path.dirname(at), "..", start, to)) for what, at in kept if not what.startswith("120000 ")
                  for start in ["", *re.findall(r'"source"\s*:\s*"([^"]*)"', texts[at])] for to in ["./hooks", "./monitors", "./bin", "./settings.json", *re.findall(r'"(\./[^"]+)"', re.sub(r'"source"\s*:\s*"[^"]*"', "", texts[at]))]]
        leads += [(f"{A_SKILL}, {at}", os.path.dirname(at)) for at in (f.split("\t", 1)[-1] for f in tree.split("\0")) if os.path.basename(at).lower() == "skill.md"]
        # What names a script that runs by itself: those files, a list of hooks a plugin keeps elsewhere, and the top of a page, where a skill or an agent has its hooks.
        paths, lists = [f.split("\t", 1)[-1] for f in tree.split("\0")], {os.path.normpath(to) for _, to in leads if to.endswith(".json")}
        tops = subprocess.run(["git", "grep", "-alzE", r"^[[:space:]-]*command[[:space:]]*:", ref, "--", "*.md", "*.mdc"], capture_output=True, encoding="utf-8", errors="replace")
        failed = tops.returncode not in (0, 1) or tops.stderr
        tops = {at.partition(":")[2] for at in tops.stdout.split("\0") if at}
        some = tops | {f for f in paths if f in lists or RUNS.search(f) and not READS_AS_DOCS.search(f)}
        runs = {}
        shown = subprocess.run(["git", "--literal-pathspecs", "grep", "-azE", "", ref, "--", *some], capture_output=True, encoding="utf-8", errors="replace") if some else None
        if failed or shown and (shown.returncode not in (0, 1) or shown.stderr):
            return {f: LOADS + "something git couldn't read" for f in files}
        for at, _, ln in (ln.partition("\0") for ln in (shown.stdout if shown else "").split("\n")):
            if not re.match(r"\s*(#|//)", ln):
                runs.setdefault(at.partition(":")[2], []).append(ln)
        runs = {at: "\n".join(lns if at not in tops else lns[:lns.index("---", 1)] if lns[0] == "---" and "---" in lns[1:] else []) for at, lns in runs.items()}
        named = {(t.replace("\\ ", " "), bool(t and IMPORTS.search(at))) for at, _, t in (ln.partition("\0") for ln in said.stdout.splitlines())}
        for f in files:
            for why, to in leads:
                to = os.path.normpath(to).lower()
                if f in free and why.startswith(A_SKILL):
                    continue
                if to in (".", f.lower()) or f.lower().startswith(to + "/"):
                    out[f] = why
            stem = os.path.splitext(f)[0].split("/")        # a module, `tools.guard`, and a folder, `node srv`, name no file
            ways = [re.escape(os.path.basename(f)), *([r"[/.]".join(map(re.escape, stem[-2:]))] if stem[1:] else []), *([re.escape(stem[-2])] if stem[1:] and stem[-1] in ("index", "__main__") else [])]
            for at, text in runs.items():
                if at != f and re.search(rf"(?<![\w.-])({'|'.join(ways)})(?![\w-])", text, re.I):
                    out[f] = f"{LOADS}a command in {at}"
            for t, in_code in named:
                if not (in_code and IMPORTS.search(f)) and re.search(r"[@/]" + re.escape(os.path.basename(f)) + r"(?![\w-])", t, re.I):
                    out[f] = f"{LOADS}`{t[:80]}` in another file"
    return out


def what_merges():
    """(`docs` or `code`, why a person merges this branch whatever else holds or "", what clears that). Read from its commits; nobody declares it."""
    git, cfg = ASK.RECORD.git, ASK.RECORD.config()
    base = diff_scope.resolve_base(cfg) or ""
    if not base.startswith("origin/"):      # a local `main` can hold anything; the remote's copy is the one a merge goes onto
        return "code", "there is no copy of the remote's default branch to compare with", "`git fetch origin`"
    at = f"refs/remotes/{base}"
    if (git("symbolic-ref", "-q", "refs/remotes/origin/HEAD") or at).strip() != at:       # the branch's own settings name `base`, so they could name another
        return "code", f"{base} isn't the remote's default branch", YOURS
    if git("rev-parse", "--verify", "-q", base) != git("rev-parse", "--verify", "-q", at):      # git reads a tag of that name first, and anybody who can push can make one
        return "code", f"something else here is named {base} too, so what this was compared with isn't known", "deleting that tag or branch"
    try:        # the lists below come from this file, and a branch must not bring its own
        here = Path("flow.config.json").read_bytes().decode() if Path("flow.config.json").exists() else None
    except (OSError, UnicodeDecodeError):
        return "code", "flow.config.json can't be read", "fixing that file"
    if here != git("show", f"{at}:flow.config.json"):
        return "code", f"flow.config.json here isn't the one on {base}, and only that one counts", YOURS
    raw = (git("diff", "--raw", "--no-abbrev", "--no-renames", "--ignore-submodules=none", "-z", f"{at}...HEAD") or "").split("\0")
    files = dict(zip(raw[1::2], (what.split() for what in raw[::2])))
    if not files:
        return "code", f"git shows no change against {base}", "a commit with a change"
    page = {f for f in files if READS_AS_DOCS.search(f)}
    counts = git("diff", "--numstat", "--no-renames", "-z", f"{at}...HEAD")
    if counts is None:
        return "code", "git can't count what this changes", YOURS
    cut = {f for _, gone, f in (ln.split("\t", 2) for ln in counts.split("\0") if ln) if gone != "0" and is_test(f) and f not in page and files.get(f, "M")[-1] != "A"}
    odd = [f for f, what in files.items() if {what[0].lstrip(":"), what[1]} - {"100644", "000000", "" if f in page else "100755"} or "\ufffd" in f]       # two names that can't be read look like one
    if odd:
        return "code", f"{odd[0]} isn't a plain file", YOURS
    scope = diff_scope.classify(cfg, files=sorted(files))
    prose, warned = doc_patterns.doc_patterns_list()
    patterns, _, more = sensitive_paths.load_patterns()
    # On a Mac `Skills/` is `skills/`, so no pattern here minds the case.
    low = {f.lower(): f for f in files}
    held = sensitive_paths.classify(sorted(low), [p.lower() for p in patterns])
    broken = scope["warnings"] + warned + more + ([held["reason"]] if "reason" in held else [])
    if broken:
        return "code", f"a list in flow.config.json can't be used: {broken[0]}", "fixing that list"
    agents = {f for f in files if any(re.search(p.pattern, f, re.I) for p in prose)}
    code = set(scope["matched"]) | agents       # what the review reads as code: `Change.sort` in review.py
    # The owner may let skills merge as code does. Then a page has to be one the review reads.
    also = cfg.get("skillsMergeThemselves") is True
    free, wait = code if also else set(), YOURS if also else SKILLS_WAIT
    text = {f for f in files if f in page or DATA.search(f) or not SOURCE.search(f)}
    kept = {f for f in text if INSTRUCTS.search(f)} | {f for f in files if re.search(r"(^|/)\.[^/]", f)}
    skill = {f for f in (text | agents) - kept if SHIPPED.search(f)}
    prose = "is prose an agent or a tool follows"
    for why, clears, some in (("is a sensitive path", YOURS, [low.get(m["path"], m["path"]) for m in held["matches"]]),
                              (prose, wait, skill - free),
                              (prose, YOURS, page & kept | {f for f in set(files) - skill - kept if f in agents or f in text and (WAITS if f in page else PROMPTS).search(f)}),
                              ("sets up an agent or a tool, or says who may use or approve this", YOURS, kept - page),
                              ("isn't documentation, and the review doesn't read it as code", YOURS, set(files) - page - code),
                              ("is a lock file, and nobody read what the new versions bring", YOURS, {f for f in files if LOCKS.search(f)}),
                              ("is named like a test, and this changes or removes lines it had", YOURS, cut)):
        if some:
            return "code", f"{min(some)} {why}", clears
    f, why = next(iter(loaded(files, at, free).items()), ("", ""))
    return "code" if code else "docs", f"{f} {why}".strip(), wait if why.startswith(A_SKILL) else YOURS


def classify_merge():
    """Who merges this branch. `flow` only when the owner's setting allows it and the change is documentation, or code that touches nothing a person has to see."""
    who, said = PROFILE.who_merges()
    kind, waits, clears = what_merges() if who == "flow" else ("", said, YOURS)
    result = {"gate": "merge", "verdict": "human" if waits else "flow", "kind": kind, "clears": clears if waits else "",
              "why": waits or ("docs-only, and " if kind == "docs" else "code that touches nothing a person has to see, and ") + said}
    result["audit_line"] = render_audit_line(result)
    return result


def ships_or_paperwork(changes_behavior=None, changes_consumer_surface=None, changes_gate_verdict=None):
    """§4.8 rule 7 / FB-0106, run BEFORE any escalation is formatted.

    If the code is identical either way and the question is documentation
    placement or wording, it is the orchestrator's call and escalating spends
    the human's attention on a null result. Unknown counts as "ships" — the
    asymmetry is stated in FB-0106: guessing paperwork wrongly is still
    catchable at the merge gate, guessing ships wrongly only costs a round trip.
    """
    axes = {
        "changes_behavior": _tri(changes_behavior),
        "changes_consumer_surface": _tri(changes_consumer_surface),
        "changes_gate_verdict": _tri(changes_gate_verdict),
    }
    # `green` here means "yes, it changes this" — so any yes/unknown ⇒ ships.
    ships = any(v in {"green", "unknown"} for v in axes.values())
    # `behavioral`, not `ships` — the subcommand name is memorable and stays, but as an
    # output VALUE "ships" reads as "route this to /flow:ship" rather than "this changes
    # shipped behaviour."
    return {
        "classification": "behavioral" if ships else "paperwork",
        "axes": axes,
        "action": (
            "escalation is legitimate — this changes behaviour, a consumer surface, or a gate verdict"
            if ships
            else "RESOLVE IT YOURSELF. The diff is identical either way; this is documentation "
                 "placement or wording, which is the orchestrator's call (§4.8 rule 7, FB-0106). "
                 "Decide, act, and mention the call in one line."
        ),
    }


def render_audit_line(result) -> str:
    """One line per gate call, for the audit log.

    It goes under Decisions in the feature record — git-durable, with no
    new maintained ledger (§4.6 deletes ledger state-tracking by name).
    """
    if result.get("gate") == "merge":
        return f"GATE merge · verdict={result['verdict']} · {result['why']}"
    axes = result.get("axes", {})
    states = " ".join(f"{k}={axes[k]['state']}" for k in ("stakes", "reversible", "confidence", "taste") if k in axes)
    tail = result.get("carve_out") or (
        "all four axes green" if result["verdict"] == "approve" else "; ".join(
            axes[k]["why"] for k in result.get("red_axes", []) if k in axes
        )
    )
    # The pattern source belongs in the DURABLE line, not only in a stderr warning that
    # dies with the turn. Without it the audit trail cannot distinguish green-against-this-project's-gate-machinery from
    # green-against-the-defaults-because-the-slot-was-broken. The module invented
    # `default-after-error` as a distinct state and then never let it reach the artifact
    # that outlives the session.
    src = result.get("pattern_source", "unknown")
    if src == "default-after-error":
        patterns = "patterns=⚠️ project sensitivePaths slot malformed, DEFAULTS used"
    else:
        patterns = f"patterns={src}"
    return f"GATE plan · verdict={result['verdict']} · {states} · {patterns} · {tail}"


def format_escalation(decision):
    """Returns (rendered_text, ok). See `_format_escalation_text` for the contract."""
    text = _format_escalation_text(decision)
    return text, not text.startswith(PREFIX)


def _format_escalation_text(decision) -> str:
    """Render one escalation per FB-0090 + §4.8 rules 3/4/5.

    Refuses (returns a BLOCKER string) when `originating_session` is absent,
    because rule 5's return leg has nowhere to go: the orchestrator seat is the
    single human-facing decision surface **in both directions**, so an
    escalation is not finished when it is presented — it is finished when the
    answer has been relayed back to the worker that raised it. An escalation
    with no return address silently becomes "the human opens the worker
    workspace", which is the exact attention cost the seat exists to remove.
    """
    missing = [k for k in ("recommendation", "confidence", "justification") if not str(decision.get(k, "")).strip()]
    if missing:
        return (
            f"{PREFIX} ⚠️ BLOCKER: cannot format an escalation missing {', '.join(missing)}. "
            f"FB-0090 requires the recommendation / confidence / justification triple by default — "
            f"the human should never have to ask for the confidence or the why."
        )
    origin = str(decision.get("originating_session", "")).strip()
    if origin.lower() in {"self", "me", "here"}:
        # A solo session — no orchestrator, the human IS the return address. /flow:gate is
        # advertised with "can I approve this plan?", which is the most common phrasing in a
        # session with no fleet at all; hard-refusing there is both alarming and unactionable
        # for someone who is already standing where the answer goes.
        decision = {**decision, "originating_session": "self"}
        origin = "self"
    if not origin:
        return (
            f"{PREFIX} ⚠️ BLOCKER: no originating_session. §4.8 rule 5 makes the seat the single "
            f"human-facing decision surface IN BOTH DIRECTIONS — without a return address the "
            f"human's answer cannot be relayed back and they end up opening the worker workspace "
            f"themselves, which is the cost the seat exists to remove."
        )
    plan = decision.get("plan_result")
    plan = plan if isinstance(plan, dict) and plan.get("gate") == "plan" else {}
    axes = plan.get("axes") or {}
    reds = [k for k in plan.get("red_axes") or [] if k in axes]
    # A plan held up by nothing but its own confidence, or by an axis nobody declared, is work that isn't finished.
    if reds and not plan.get("carve_out") and not str(decision.get("only_you") or "").strip() and \
            all(k == "confidence" or axes[k].get("state") == "unknown" for k in reds):
        return (f"{PREFIX} ⚠️ BLOCKER: nothing here is the person's to decide yet ({'; '.join(axes[k].get('why', k) for k in reds)}). Settle that "
                "yourself and classify again: declare the axis, fix what the critique found, or check the assumption. If only the person can, "
                "say what they alone can supply in `only_you`.")
    yours = decision.get("yours") or ("approval" if plan.get("carve_out") else next(
        (why for k, why in (("taste", "taste"), ("reversible", "permanence"), ("stakes", "risk"), ("confidence", "fact")) if k in reds), None))
    try:
        # The shape has one owner. `title` is the question; the other two names are this file's older ones.
        lines = [ASK.ask_line({"ask": str(decision.get("title") or "").strip() or "Decision needed.",
                               "recommend": str(decision["recommendation"]), "because": str(decision["justification"]),
                               "confidence": str(decision["confidence"]).strip().lower(), "answer": decision.get("answer"),
                               "yours": yours, "only_you": decision.get("only_you"),
                               "merge": decision.get("merge")})]
    except ASK.Bad as exc:
        return f"{PREFIX} ⚠️ BLOCKER: {exc}"
    # The one precise machine-computed fact — WHICH axis tripped — reached the human
    # only if the agent retyped it into `justification`. It is printed from the engine's own result.
    lines += _axis_lines(decision.get("plan_result"))
    others = [str(o).strip() for o in (decision.get("other_threads") or []) if str(o).strip()]
    if others:
        # Rule 4: one decision at a time, plus a one-line lay-of-the-land — never
        # a flat dump of unrelated asks, and never silent about parallel threads.
        lines.append(f"- Also live ({len(others)}), no answer needed here: " + "; ".join(others) + ".")
    lines.append("- No worker to relay to: this decision is yours to make here." if origin == "self" else
                 f"- Answer here and it goes back to the worker ({origin}) from this seat. You never need to open its workspace.")
    return lines[0] + "\n\n" + "\n".join(ASK.harmless(ASK.one_line(ln)) for ln in lines[1:])


def _axis_lines(plan_result):
    """Verbatim `Escalated because:` line(s) from a plan-gate result, if one was passed.

    Returns [] when absent or unusable — an escalation without the artifact is still a
    valid escalation, it just carries the agent's prose instead of the engine's fact.
    """
    if not isinstance(plan_result, dict) or plan_result.get("gate") != "plan":
        return []
    if plan_result.get("carve_out"):
        return ["- Escalated because: " + plan_result["carve_out"]]
    axes = plan_result.get("axes") or {}
    reds = [k for k in plan_result.get("red_axes", []) if k in axes]
    if not reds:
        return []
    return ["- Escalated because: " + "; ".join(f"{k}={axes[k]['state']} — {axes[k]['why']}" for k in reds)]


def _read_files(path):
    if not path:
        return []
    try:
        return [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    except OSError as exc:
        print(
            f"{PREFIX} ⚠️ could not read --files-file ({exc}); the stakes axis will be UNKNOWN, "
            f"which escalates. This is not an approval.",
            file=sys.stderr,
        )
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gate-classify.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="four-axis plan-gate classification (§4.8)")
    p.add_argument("--files-file", help="newline-delimited changed-file list (a FILE, not argv — FB-0108)")
    p.add_argument("--reversible", help="yes | no")
    p.add_argument("--confidence", help="high | medium | low (the plan's own verdict)")
    p.add_argument("--critique-verdict", help="approved | redirect | findings")
    p.add_argument("--taste", help="low | high")
    p.add_argument("--prototype-attached", action="store_true")
    p.add_argument("--config", default="flow.config.json")

    sub.add_parser("merge", help="who merges this branch, a person or flow: read from the setting and the diff, with nothing declared")

    s = sub.add_parser("ships-or-paperwork", help="§4.8 rule 7 / FB-0106 pre-check, run BEFORE escalating")
    s.add_argument("--changes-behavior", help="yes | no")
    s.add_argument("--changes-consumer-surface", help="yes | no")
    s.add_argument("--changes-gate-verdict", help="yes | no")

    f = sub.add_parser("format", help="render one escalation per FB-0090 + §4.8 rules 3/4/5")
    f.add_argument("--records", nargs="+", metavar="FILE", help="records you copied from a page only you can open")
    f.set_defaults(all=True, docs_dir=None)
    f.add_argument(
        "--plan-result",
        help="path to the JSON `gate-classify.py plan` emitted for this change. When given, "
             "the rendered escalation carries the engine's own red-axis line verbatim instead "
             "of relying on the agent to retype it into the justification.",
    )
    f.add_argument(
        "--decision-file", required=True,
        help="JSON: title, recommendation, confidence, justification, originating_session, "
             "other_threads[]. A FILE because the justification is agent-composed prose and "
             "routinely contains backticks (field manual T6).",
    )

    args = ap.parse_args(argv)

    if args.cmd == "plan":
        out = classify_plan(
            _read_files(args.files_file),
            reversible=args.reversible,
            confidence=args.confidence,
            critique_verdict=args.critique_verdict,
            taste=args.taste,
            prototype_attached=args.prototype_attached,
            config_path=args.config,
        )
        for w in out.get("warnings", []):
            print(w, file=sys.stderr)
        print(json.dumps(out, indent=2))
        return 0

    if args.cmd == "merge":
        os.chdir(str(ASK.RECORD.root()))
        print(json.dumps(classify_merge(), indent=2))
        return 0

    if args.cmd == "ships-or-paperwork":
        print(json.dumps(ships_or_paperwork(
            args.changes_behavior, args.changes_consumer_surface, args.changes_gate_verdict
        ), indent=2))
        return 0

    if args.cmd == "format":
        try:
            decision = json.loads(Path(args.decision_file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"{PREFIX} ⚠️ BLOCKER: could not read --decision-file ({exc}).", file=sys.stderr)
            return 2
        decision = decision if isinstance(decision, dict) else {}
        if args.plan_result:
            try:
                decision["plan_result"] = json.loads(Path(args.plan_result).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                print(f"{PREFIX} ⚠️ could not read --plan-result ({exc}); the escalation will "
                      f"carry the agent's justification without the engine's axis line.", file=sys.stderr)
        rendered, ok = format_escalation(decision)
        if ok:
            try:
                waiting, remember = ASK.list_lines(args, str(decision.get("title") or ""))
                rendered += "\n\n" + "\n".join(waiting)
                bad = ASK.problems(rendered)
                if bad:
                    print(f"{PREFIX} ⚠️ BLOCKER: {'; '.join(bad)}")
                    return 1
                remember()
            except ASK.CantAsk as exc:
                print(f"{PREFIX} ⚠️ {exc}", file=sys.stderr)
                return 2
        print(rendered)
        # The flag, not a substring sniff of the rendered text: a perfectly valid
        # escalation titled "Ship the BLOCKER fix?" rendered fine and exited 1.
        return 0 if ok else 1

    # No trailing `return 2`: `add_subparsers(..., required=True)` makes argparse
    # exit 2 itself before reaching here, so a fallback would be unreachable.
    raise AssertionError(f"unhandled subcommand {args.cmd!r}")  # pragma: no cover


if __name__ == "__main__":
    sys.exit(main())
