---
name: verify-build
description: >
  Plan-driven behavioral verification gate at /flow:ship Step 2. Wraps
  bundled /verify (and transitively /run + /run-skill-generator) with
  flow-specific orchestration: extracts acceptance criteria from the
  current PR plan's Spec-walk checkboxes, adversarially transforms each
  criterion into "what would break this" cases the implementer didn't
  author, drives bundled /verify against the criteria list, judges
  observations per-dimension with an Unknown-aware rubric, and blocks
  ship on Unknown or FAIL. Catches the Potemkin-interface /
  hallucinated-success class no static reviewer catches. Use during
  /flow:ship's final-pass review; invokable directly via /flow:verify-build
  for mid-iterate behavioral checks (though bundled /verify is the
  preferred ad-hoc tool for that — see workflow.md). Composes with
  /flow:red-team (static adversarial code review, PR K) at different
  layers — both fire from /flow:ship Step 2.
allowed-tools: Read, Glob, Grep, Bash, Skill, Agent
---

# Behavior verification (verify-build)

Cold-runs the built artifact against the plan's Spec-walk acceptance criteria and judges observations against intent, returning a PASS / FAIL / Unknown verdict (exit 1 on FAIL/Unknown). Two callers consume that verdict differently: at the **Step 8/9 readiness boundary** it's the *discovery* gate (the readiness predicate requires a positive PASS to auto-advance — FB-0018); inside **`/flow:ship` Step 2** it's a *confirmation* re-run — a non-converging FAIL/Unknown regression routes to a draft PR + manifest rather than hard-halting (`/flow:ship-spike` still halts — spike scope). Invocable directly when the user wants flow's plan-criteria verdict vs bundled `/verify`'s freeform observation.

## When to invoke

- `/flow:ship` invokes this automatically as one of the four final-pass reviewers (security + accessibility + verify-build + audit-coverage).
- The user asks: "verify the build", "verify against the plan", "/flow:verify-build", "does this actually work end-to-end".
- A feature touched behavior the static reviewers (security, accessibility, staff-review) can't catch — e.g. "button now triggers correct API call", "form validates per spec", "state transitions match plan".

Skip if `flow.config.json.verifyEnabled` is `false` (project-wide opt-out) or `flow.config.json.platform` resolves to `library` / `none` (no runnable target).

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- Default branch: !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Plan doc: !`R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }; [ -f "$R" ] && sh "$R" planPath dev-docs/plan.md || echo "⚠️ [resolve-doc-slot] not found — planPath was NOT resolved, so this run has NO planPath context. Reinstall the flow plugin."`
- Verify enabled: !`cat flow.config.json 2>/dev/null | jq -r 'if .verifyEnabled == false then "false" else "true" end'`
- Project run skill: !`ls -d .claude/skills/run-*/ 2>/dev/null | head -1 || echo "(none — heuristic launch only)"`

## Bundled-skill integration contract

`/flow:verify-build` is a thin orchestrator. The execution layer is bundled Claude Code skills, NOT reimplemented in flow:

| Layer | Owner | Behavior |
|---|---|---|
| Launch recipe (per-project) | `.claude/skills/run-<name>/` (scaffolded by bundled `/run-skill-generator`) | Project-specific build + launch invocation. Committed to repo. |
| Launch dispatch | bundled `/run` | Reads recipe if present; falls back to heuristic by project type (CLI / server / TUI / browser-driven / library / Electron). |
| Run + observe loop | bundled `/verify` | Invokes `/run` + drives the running app + reports observations. Output is freeform stdout per Anthropic's published docs. |
| **Plan-driven gate** | **`/flow:verify-build` (this skill)** | Extracts criteria from plan, adversarializes, judges, gates ship. |

### Documented contract for bundled `/verify` (as of 2026-05-28)

- **Input:** invocable as `Skill('verify')`; accepts no documented structured input parameters — agents pass instructions in conversational form.
- **Output (DOCUMENTED):** freeform stdout text describing what was launched, what was observed, what behavior matched/didn't match intent. **No structured JSON schema. No documented PASS/FAIL contract.**
- **Output (UNKNOWN — empirical verification deferred to first real verify-build run):**
  - Whether screenshots are included structurally in the response, or only narrated.
  - Whether `/verify` emits a parseable success/failure marker at end of output.
  - Whether `/verify` accepts criteria-list input (e.g. "verify these specific behaviors: ...") or only ad-hoc descriptions.
  - Exit-code semantics if invoked outside of `Skill()` (e.g. via direct CLI).
- **Delegation:** `/verify` invokes `/run` internally. `/run` defers to `.claude/skills/run-<name>/` if present; otherwise falls back to heuristic launch by project type. Per Anthropic docs, heuristic launch is "unreliable for projects that need anything beyond a standard launch: a database, an env file, a graphical session, a multi-step build."
- **Project-skill requirement:** Step 1 of this skill emits a loud warning if no `.claude/skills/run-*/` exists, naming `/run-skill-generator` as the one-line fix. Does NOT block — heuristic launch may still work for simple projects.

**Empirical verification TODO (Phase 1 follow-up):** at first real `/flow:verify-build` run against a known-good toy project (`evals/fixtures/verify-toy-web-app/`), capture actual `/verify` output shape and update this section with the empirical contract. If screenshots are NOT returned structurally, remove the pairwise-comparison instruction from `lib/rubric.md` (Decision 4 resolution).

## 1. Pre-flight

### 1.0. External-CLI / MCP dependency check (BLOCKING)

Per FB-0009: fail fast at workflow entrypoint if mandatory tools are missing, with clean install hint. Does NOT block on missing `/run-skill-generator` recipe (warning only — see Step 1.1).

```sh
# POSIX-portable: space-delimited string (NOT bash array — dash compat).
MISSING=""
command -v jq >/dev/null 2>&1 || MISSING="$MISSING jq"
command -v git >/dev/null 2>&1 || MISSING="$MISSING git"
if [ -n "$MISSING" ]; then
  MISSING_TRIMMED=$(echo "$MISSING" | sed 's/^ //')
  echo "⚠️ BLOCKER: /flow:verify-build requires $MISSING_TRIMMED (missing on PATH)." >&2
  echo "   Install:" >&2
  echo "     macOS:         brew install$MISSING" >&2
  echo "     Debian/Ubuntu: apt install$MISSING" >&2
  exit 1
fi
```

Per-platform MCPs (Playwright MCP for web, XcodeBuildMCP for iOS, mobile-mcp for Android) are NOT checked here — bundled `/run` and `/verify` discover and use whatever MCPs are available. If a required MCP is missing for the detected platform, `/verify` will report inability to launch and judge will return Unknown → ESCALATE per FB-0011.

### 1.1. Project run skill detection (WARN-only)

Per the plan-critic BLOCKER absorbed during PR Q scoping: bundled `/run` and `/verify` work best with a per-project recipe scaffolded by `/run-skill-generator`. Without it, heuristic launch may fail on projects needing env files, DBs, multi-step builds, or non-standard scheme/package selection.

```sh
RUN_SKILLS=$(ls -d .claude/skills/run-*/ 2>/dev/null)
if [ -z "$RUN_SKILLS" ]; then
  echo "⚠️ WARN: no .claude/skills/run-*/ found." >&2
  echo "   /flow:verify-build relies on bundled /run + /verify, which work best" >&2
  echo "   with a project-specific launch recipe. Run /run-skill-generator once" >&2
  echo "   (Anthropic bundled skill) to teach /run + /verify how to launch your" >&2
  echo "   project. Continuing with heuristic launch — may fail on complex projects." >&2
fi
```

### 1.2. Skip-path checks

Resolve `flow.config.json.verifyEnabled` and `flow.config.json.platform`:

```sh
# NOT `.verifyEnabled // true` — jq's `//` treats boolean false as empty, so an explicit
# `verifyEnabled: false` would resolve to true and the skip-gate below would never fire,
# running the behavioral gate on a project that opted out.
VERIFY_ENABLED=$(jq -r 'if .verifyEnabled == false then "false" else "true" end' flow.config.json 2>/dev/null)
PLATFORM=$(jq -r '.platform // empty' flow.config.json 2>/dev/null)

if [ "$VERIFY_ENABLED" = "false" ]; then
  echo "[verify-build] disabled via flow.config.json.verifyEnabled=false; skipping."
  exit 0
fi

case "$PLATFORM" in
  library|none)
    echo "[verify-build] platform=$PLATFORM has no runnable target; skipping."
    exit 0
    ;;
esac

# Third skip case: NOTHING TO VERIFY. Distinct from every other exit here, and the
# distinction is the whole point (FB-0121): "there is nothing to verify" is not the same
# claim as "I could not verify". A docs-only diff has no runtime behaviour any build could
# exercise, so the honest verdict is N/A -- a clean skip that costs the PR nothing.
#
# ORDER IS LOAD-BEARING: this MUST precede the toolchain check below. Measured on
# health-tracker#118, a docs-only PR: on a toolchain-less host the toolchain check claimed
# the diff first, emitted a `toolchain` skip reason, and /flow:audit-skips filed a
# `toolchain` manifest entry. `manifest-triage.py`'s CHECK_ONLY set makes that kind
# never-waivable-to-ready and never-subtracted, and the entry's own re-check can never pass
# because no Mac on earth can build behaviour a docs diff does not contain. The PR could not
# reach READY by any sanctioned path -- the skill's own remediation told the human to mark it
# ready and merge it themselves, i.e. flow instructing the user to bypass flow. CHECK_ONLY is
# correct and is deliberately untouched; the bug was routing a docs-only diff into it.
#
# THE PREDICATE IS A PROGRAM, NOT SHELL, and that is a correction rather than a preference.
# The first cut of this exit hand-rolled three jq slot reads plus three greps, and reviewers
# measured three divergences from the engine that validates this very claim -- a two-dot diff
# (so a docs-only branch was misclassified the moment `main` moved), a UI ruler that skipped
# `visualFilePatterns` and the built-in default (so a css/html/vue-only diff was called
# docs-only and skipped the gate -- a failure OPEN on a source change), and a `2>/dev/null`
# that made an unresolvable base read as "no committed changes". `lib/diff_scope.py` shares
# `file_patterns.resolve()` with the reviewer that audits this skip, uses `{base}...HEAD`, and
# fails CLOSED: anything it cannot determine is `undetermined`, never docs-only.
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/diff_scope.py" ]; then
  DS="${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/diff_scope.py"
elif [ -f "plugins/flow/skills/verify-build/lib/diff_scope.py" ]; then
  DS="plugins/flow/skills/verify-build/lib/diff_scope.py"
else
  DS=""
  echo "⚠️ [verify-build] diff_scope.py not reachable — the docs-only check did NOT run, so a docs-only diff may take the toolchain path and file a blocker nothing can clear. Docs-only status is UNCHECKED, not clean. Reinstall the flow plugin." >&2
fi
if [ -n "$DS" ]; then
  DS_OUT=$(python3 "$DS" --config flow.config.json 2>&1); DS_RC=$?
  case "$DS_RC" in
    0)
      # docs-only. The message names the counts and the base it decided against, so an
      # operator who believes source changed has something to reconcile rather than a verdict.
      echo "[verify-build] docs-only diff — no behavior to verify; skipping. This is N/A, not an unverified build: nothing in this change can be exercised by a build, so there is no gap for a human to close. ($DS_OUT)"
      echo "[verify-build] Hand this to /flow:ship Step 2a.1 as: skip_reason=\"docs-only diff — no behavior to verify\""
      exit 0
      ;;
    1) : ;;  # source-touching — run the gate.
    *)
      # UNDETERMINED is never docs-only. Say so out loud and fall through: the third state has
      # to be visible, or "I could not look" is indistinguishable from "nothing there" — the
      # exact conflation this exit exists to end (and /flow:doctor's [WARN] ... is UNCHECKED,
      # not clean discipline, applied here).
      echo "⚠️ [verify-build] could not determine whether this diff is docs-only (exit $DS_RC: $DS_OUT) — NOT claiming docs-only; falling through. Docs-only status is UNCHECKED here, not clean." >&2
      ;;
  esac
fi

# Fourth skip case: the target IS runnable in principle — just not on THIS machine.
# Without it a toolchain-less host burns a launch attempt to arrive at Unknown, which
# then gets filed as a regression — the wrong diagnosis, because nothing was exercised.
#
# `lib/toolchain.py skip-reason` answers the predicate AND emits the sentence in one
# call: exit 0 + the canonical `skip_reason` on stdout when EVERY binary the platform's
# build needs is missing; exit 1 and no output otherwise (a partially-equipped host
# still runs the gate, deliberately). The sentence is owned by that module because
# /flow:audit-skips matches it before it will consult the host — phrasing it here and
# keeping the matching needles there is the FB-0010 fan-out, applied to prose.
#
# Guarded on a DECLARED platform: an undeclared project can never be toolchain-gated,
# so skip the interpreter spawn entirely rather than starting python to be told the
# table has no entry.
if [ -n "$PLATFORM" ]; then
  # Resolve the helper the way every other flow skill does (plugin root first, in-repo
  # second) — `\$0` is the shell here, not this file, so a \$0-relative path would
  # silently miss and the check would never fire (FB-0010 silent-skip).
  if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/toolchain.py" ]; then
    TC="${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/toolchain.py"
  elif [ -f "plugins/flow/skills/verify-build/lib/toolchain.py" ]; then
    TC="plugins/flow/skills/verify-build/lib/toolchain.py"
  else
    TC=""
    echo "⚠️ [verify-build] toolchain.py helper not reachable — the toolchain-absent skip check did NOT run. On a machine without this platform's toolchain the launch below will fail and judge to Unknown." >&2
  fi
  if [ -n "$TC" ]; then
    # Three outcomes, and folding any two together is the bug. `2>&1` + a case, not
    # `2>/dev/null` + a bare conditional: exit 1 means "toolchain present, run the
    # build" and is correctly silent, but exit 2 (bad args / unreadable override) and
    # 127 (no python3) mean the check NEVER RAN. Collapsing those into 1 says "all
    # fine" when the honest answer is "I could not tell" — the operator then gets a
    # launch that cannot succeed, an Unknown, and a regression filed against a change
    # that introduced nothing, with no line anywhere saying the probe was skipped.
    # That is the exact experience this case exists to delete. (.claude/rules/general.md
    # rule 1: pair every 2>/dev/null fallback with a [WARN] branch — the branch was
    # already written six lines above for the helper-not-reachable case; this covers
    # the helper-present-but-broken one.)
    TC_REASON=$(python3 "$TC" skip-reason --platform "$PLATFORM" 2>&1); TC_RC=$?
    case "$TC_RC" in
      0)
        echo "[verify-build] This machine cannot build the $PLATFORM target — $TC_REASON; skipping."
        echo "[verify-build] Hand this to /flow:ship Step 2a.1 as: skip_reason=\"$TC_REASON\""
        exit 0
        ;;
      1) : ;;  # toolchain present, or platform not toolchain-gated — run the gate.
      *)
        echo "⚠️ [verify-build] the toolchain-absent check could not run (exit $TC_RC: $TC_REASON) — continuing to launch. On a machine without this platform's toolchain that launch will fail and judge to Unknown, which is NOT a regression in your change." >&2
        ;;
    esac
  fi
fi
```

Note: when `platform` is unset, bundled `/run` will autodetect — no flow-side autodetect needed. The
toolchain check above is keyed on a **declared** `platform` and is skipped outright when the slot is
empty, so an undeclared project neither pays for it nor is affected by it, and keeps the
run-then-Unknown path.

## 2. Mode detection — explicit spike vs no-plan fallback

Verify-build runs in one of three modes. **Spike's reduced rigor (3 generic smoke checks) requires an EXPLICIT spike declaration — a missing or Spec-walk-less plan NO LONGER grants it.** This is the dogfound fix: "production code that simply lacks a plan artifact" and "disposable spike" have opposite risk profiles and must not be treated identically.

| Mode | Trigger | Rigor |
|---|---|---|
| **spike** | Trigger 1 ONLY — invoked by `/flow:ship-spike` (caller signals spike context; no shell flag is parsed) | 3-check spike rubric; `metadata.spike_mode=true`; provenance `spike-rubric` |
| **no-plan fallback** | Trigger 2 (missing plan) or Trigger 3 (no `**Spec-walk:**` block), and NOT an explicit spike | **source-touching ⇒ FULL judged path over diff-derived criteria** (provenance `adversarial-judged`). `metadata.no_plan_fallback=true`. **A docs-only diff never reaches this row** — since the S 1.2 docs-only exit it returns N/A there, whether or not a plan exists. That unification was the point: flow used to answer two different ways on one input shape (no plan ⇒ smoke checks that could PASS; a plan ⇒ the full path, which on a toolchain-less host filed a never-clearable blocker), and the plan's presence does not create behaviour for a build to exercise |
| **full** | A plan with a `**Spec-walk:**` block exists | Plan-criteria judged path (provenance `adversarial-judged`) |

```sh
# PRECEDENCE: trigger 1 (explicit spike) is a CALLER signal, not shell-detectable. When
# invoked from /flow:ship-spike, set MODE=spike HERE, BEFORE the classification below — an
# explicit spike must NOT be reclassified to no-plan just because the throwaway plan lacks a
# Spec-walk block. The classification is guarded on `[ "$MODE" != "spike" ]` so setting it
# first wins (don't rely on author memory to re-override afterward — FB-0010).
MODE=full
# [ "$SHIP_SPIKE_CALLER" = "true" ] && MODE=spike   # set by the agent when the parent is /flow:ship-spike
PLAN_PATH=$(jq -r '.planPath // empty' flow.config.json 2>/dev/null)
[ -z "$PLAN_PATH" ] && PLAN_PATH="dev-docs/plan.md"

# Absent an explicit spike, a missing/Spec-walk-less plan is NO-PLAN, never spike.
if [ "$MODE" != "spike" ]; then
  if [ ! -f "$PLAN_PATH" ]; then
    MODE=no-plan
    NO_PLAN_REASON="no plan at $PLAN_PATH"
  elif ! grep -q '\*\*Spec-walk' "$PLAN_PATH"; then
    MODE=no-plan
    NO_PLAN_REASON="plan at $PLAN_PATH has no **Spec-walk:** block"
  fi
fi

# When MODE=no-plan, classify the diff (reuse ship Step 1c's sourceFilePatterns three-way
# check — committed + uncommitted + untracked — so source-touching is detected identically).
if [ "$MODE" = "no-plan" ]; then
  # NO_PLAN_SCOPE is source-touching BY CONSTRUCTION now: a docs-only diff exits at S 1.2 as
  # N/A and never reaches Step 2. The five lines this replaces re-derived the classification
  # with a SOURCE-ONLY predicate, so it disagreed with S 1.2's source+visual+a11y union --
  # "docs-only" named two different things inside one skill, and the weaker one gated the
  # rubric choice. One definition, and it lives in lib/diff_scope.py.
  NO_PLAN_SCOPE=source-touching
  echo "⚠️ [verify-build] WARN: no plan governs this run ($NO_PLAN_REASON); scope=$NO_PLAN_SCOPE." >&2
  echo "   This is the NO-PLAN FALLBACK, NOT spike — spike's reduced rigor requires /flow:ship-spike." >&2
  echo "   /flow:ship will route a source-touching no-plan run to the draft manifest (declare criteria + re-verify, or human-waive)." >&2
elif [ "$MODE" = "spike" ]; then
  echo "[verify-build] spike mode (explicit /flow:ship-spike)."
fi
```

### 2a. `MODE=spike` (explicit) — the spike-rubric smoke path

Run the **spike-rubric smoke path** (an explicit spike's code is disposable; the smoke check is the honest lower bar). **The docs-only arm this used to carry is gone** — a docs-only diff exits at S 1.2 as N/A before mode selection, so reaching here with nothing to verify is no longer possible:
- Skip Step 3 (extract-criteria) and Step 4 (adversarial transformation).
- **Visual capture (§5a) is NOT skipped (V2.1 routing fix).** §5a gates on its own predicate — `uiSurface:true` AND a `Visual-walk` block present (via `extract-visual-states.py`) — independent of Spec-walk extraction. So a plan whose behavioral side fell back but which still declares a `Visual-walk` block on a UI surface STILL captures frames + renders the HTML walkthrough.
- Use the fixed 3-check rubric at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/spike-rubric.md` as the Step-5 `Skill('verify')` script (Launch / One happy step / No log errors become the "criteria").
- At Step 6, spawn ONLY the `correctness` judge (regression + scope-creep aren't meaningful without a plan), using `lib/spike-rubric.md` as its system prompt. It runs in **fresh context** — so the verdict is still machine-judged, hence provenance **`spike-rubric`**, NOT hand-authored.
- At Step 7, the single correctness verdict per check IS the per-criterion `aggregated_verdict`. Same Unknown ⇒ exit 1 contract.
- At Step 8: `metadata.spike_mode=true` (explicit spike only) or `metadata.no_plan_fallback=true` (a no-plan diff that is NOT docs-only takes the judged path, so this flag now accompanies a judged run rather than a smoke one); every criterion `provenance: "spike-rubric"`; `verdicts.regression` + `verdicts.scope-creep` emitted as the canonical Unknown placeholder — `evidence: ["(spike mode — dimension not applicable)", "<verbatim criterion text>"]` and `notes: "spike mode — dimension not applicable"` — to keep the schema shape stable.

### 2b. `MODE=no-plan` + `NO_PLAN_SCOPE=source-touching` — the robust judged path (Gap A "keep it judged")

A production diff that simply lacks a plan artifact gets a **real judged verification**, not a 3-check smoke test — so the integrity model holds even without a plan:
- **Derive acceptance criteria from the changed behavior.** Read the diff (committed + uncommitted + untracked source files) and enumerate the behaviors it changes — one criterion each, the same kind of criterion `extract-criteria.py` would emit, just diff-derived rather than plan-declared.
- Run **Step 4 (adversarial transformation) + Step 6 (per-dimension fresh-context judges)** over them exactly as full mode, EXCEPT `scope-creep` is undefined without a plan to bound scope → emit it as the canonical Unknown placeholder (same shape spike uses). Judge `correctness` (and `regression` where a baseline exists).
- Stamp every derived criterion **`provenance: "adversarial-judged"`** — a green here is still a real fresh-context-judge PASS, never the implementer's say-so.
- At Step 8: `metadata.no_plan_fallback=true`, `metadata.spike_mode=false`.
- This routes to the draft manifest at `/flow:ship` Step 2 (a plan was *expected* but absent): the verdicts are real, but the human must declare the criteria in a `**Spec-walk:**` block (so the next run is full mode) or waive at the merge gate.

Every mode applies the same evidence + Unknown discipline (Unknown ⇒ ESCALATE per FB-0011 ⇒ exit 1). **The implementing agent never hand-authors verdicts** — if neither a judged nor a smoke-rubric path can run, the criterion's verdict is `Unknown` (provenance stays the un-judged default `hand-authored`, which the renderers surface as `[~]` self-report — see Step 8), never a fabricated PASS.

### 2c. Visual-significance verdict (Feature 1a — the ONE authoritative value)

Compute the visual-significance verdict **once, here**, via the shared helper — then stamp it into the findings buffer metadata at Step 8 so every downstream step (`/flow:ship` Step 5c distill + Step 7 dual-deliverable gate, `/flow:audit-skips`) reads ONE authoritative value instead of re-deriving it (FB-0010 fan-out defense). This is the SAME helper `/flow:ship` falls back to when there is no buffer to read.

```sh
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then VS="${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/visual-significance.py"; else VS="plugins/flow/skills/verify-build/lib/visual-significance.py"; fi
PLAN_PATH=$(jq -r '.planPath // empty' flow.config.json 2>/dev/null); [ -z "$PLAN_PATH" ] && PLAN_PATH="dev-docs/plan.md"
PLAN_ARG=""; { [ -f "$PLAN_PATH" ] && PLAN_ARG="--plan $PLAN_PATH"; } || echo "⚠️ [verify-build] no plan doc at $PLAN_PATH — running WITHOUT plan context. This is NOT the same as \"the plan declares no criteria\": check flow.config.json.planPath." >&2
# Add --flag-significant --flag-reason "<why>" ONLY if you (the agent) judge the change
# visually significant beyond what the file-pattern heuristic catches (e.g. a canvas/WebGL
# render path with no .css/.tsx edit). The helper records the flag + reason as evidence.
# Repo-local scratch (FB-0082) — /tmp is a global namespace shared across projects.
FLOW_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)
[ -n "$FLOW_ROOT" ] && FLOW_SCRATCH="$FLOW_ROOT/.flow" || FLOW_SCRATCH="${TMPDIR:-/tmp}/flow-detached"
# SECURITY (CWE-59): refuse to write scratch through a symlink. `.flow` is an ordinary
# repo path with none of git's .git/.gitmodules special-casing, so an untrusted clone can
# ship `.flow` as a symlink; `mkdir -p` on an existing symlink-to-dir exits 0 and FOLLOWS
# it, so every write below would land in an attacker-chosen directory outside the repo
# (e.g. truncating a `.gitignore` in ~ or a sibling repo). Moving the sink into
# repo-controlled namespace is what introduced this, so the guard ships with it.
if [ -L "$FLOW_SCRATCH" ]; then
  echo "⚠️ BLOCKER: $FLOW_SCRATCH is a symlink — refusing to write flow scratch through it, because writes would land outside the repo (CWE-59). Replace it with a real directory." >&2
  exit 1
fi
mkdir -p "$FLOW_SCRATCH"
# Self-ignore so flow never dirties the consumer's git status. Written HERE, not only
# in flow_scratch.py: the shell sites do their own mkdir and never call the Python
# helper, so a gitignore created only there would never exist in production.
[ -f "$FLOW_SCRATCH/.gitignore" ] || printf '# Created by flow. Ephemeral scratch; never committed.\n*\n' > "$FLOW_SCRATCH/.gitignore"
python3 "$VS" --config flow.config.json $PLAN_ARG > "$FLOW_SCRATCH/visual-significance.json"
cat "$FLOW_SCRATCH/visual-significance.json"
```

A change is visually significant when ALL of: `uiSurface != false`; the diff (committed + uncommitted + untracked) touches files matching the resolved visual pattern (**`visualFilePatterns` → `uiFilePatterns` → built-in default**) OR adds/modifies image/font/asset files; and it is NOT a pure no-render-delta refactor (rename-only / comment-only / whitespace-only). A plan `Visual-walk` block or your explicit `--flag-significant` forces `visual_significant = true` (but `uiSurface:false` always wins — a project with no UI surface is never significant; an override there is recorded as suppressed). Carry the helper's `visual_significant` + `visual_signals` forward to Step 8.

> **This slot answers a different question than the a11y one (FB-0079).** `visualFilePatterns` asks *"does this change what the app DRAWS?"*; `/flow:accessibility-review`'s `a11yFilePatterns` asks *"does this change something with an ACCESSIBILITY SURFACE?"*. Those sets overlap but are not equal — a store that builds the string a screen reader announces has an a11y surface and no render path; a mock-data file that decides a chart's shape has a render path and no a11y surface. Both slots fall back to the shared `uiFilePatterns`, so a project that sets only that one behaves exactly as it did before the split. Reach for the per-consumer slots the moment one pattern starts forcing you to mis-scope the other reviewer.

> **Shared-extension languages need directory-scoped patterns.** In Swift (`.swift`) / Kotlin (`.kt`), UI and non-UI code share one extension, so an extension-only pattern (`\.swift$`) mislabels data-layer code as UI — a headless, no-render change then trips `visual_significant` and demands frames it can't produce. Scope to conventional UI dirs instead (e.g. `(^|/)(App|Views|DesignSystem)/.*\.swift$`). Same caveat is documented in `/flow:accessibility-review`.

**When `visual_significant` is true, the capture→buffer→render path (Steps 5a / 8 / 10) is MANDATORY, not best-effort** — see the bolded gate in each of those steps. A visually-significant change with ZERO captured frames is `Unknown`, never `PASS`.

## 3. Extract criteria from plan

Parse the current PR's `**Spec-walk:**` block:

```sh
PLAN=$(jq -r '.planPath // empty' flow.config.json 2>/dev/null)
[ -z "$PLAN" ] && PLAN="dev-docs/plan.md"

if [ ! -f "$PLAN" ]; then
  # No plan → the NO-PLAN FALLBACK from Step 2 (NOT spike). Step 2 already classified
  # source-touching (→ §2b judged path); a docs-only diff exited at §1.2 as N/A and never
  # reaches here, so there is no docs-only arm to select.
  echo "[verify-build] no plan at $PLAN — no-plan fallback (see Step 2; mode already set)." >&2
fi

CRITERIA_JSON=$(python3 "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/extract-criteria.py" "$PLAN")
echo "$CRITERIA_JSON"
echo "$CRITERIA_JSON" | python3 "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/criterion-specificity.py"
```

`extract-criteria.py` emits one criterion per `- [ ]` checkbox under the **active** `**Spec-walk:**` heading. Heading match is robust (V2.1): it recognizes the canonical `**Spec-walk:**`, a qualified `**Spec-walk (PR 1c — shipped):**`, and a markdown `### Spec-walk` — the old strict matcher silently missed non-canonical active headings. When a plan carries several Spec-walk blocks (flow's own multi-PR plan.md; a consumer retaining shipped blocks), **only the first (active) block is extracted**, and a loud warning names the others. Convention: **author the active PR's plan at the top**; retained blocks below are ignored and need no heading qualification (this replaces the old author-memory "qualify retained headings" convention). If no Spec-walk block is found at all, it emits a warning + the run takes the **no-plan fallback** (Step 2: §2b judged path over diff-derived criteria — a docs-only diff exited at §1.2 as N/A and never reaches Step 2) — note this no longer disables visual capture (§5a is decoupled).

**Criterion-specificity heuristic (closes the over-broad-declaration seam `/flow:audit-coverage` leaves open).** `criterion-specificity.py` consumes `extract-criteria.py`'s own output — no plan-parsing logic is duplicated — and flags any criterion with no observable predicate (no named output/state/value/error path, just a generic "works" / "correctly" / "as expected" claim). Deterministic regex, never an LLM judgment: a downstream bounded-retry loop needs a mechanical signal, and judge prose is reward-hackable. Distinct from `/flow:critique-plan`'s `walk-pin-lint.py` (FB-0068): that lint asks, at plan-critique time over the whole document, "is a verification *method* named?"; this asks, at extraction time over the active block only, "is the criterion's own claim falsifiable?" A criterion can satisfy one and fail the other (`"Rate limiting works correctly → verify: manual QA"` is pinned but vacuous; `"Retries back off exponentially, capped at 5 attempts"` is unpinned but not vacuous) — they compose, they don't overlap. Carry its `vacuous` list forward to Step 8's `metadata.vacuous_criteria_found` field; `/flow:ship` Step 2 routes each flagged criterion to a `[vacuous-criterion]` draft-manifest entry.

## 4. Adversarial transformation

For each criterion, spawn a Agent subagent (fresh-context) with the prompt at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/adversarial.md` to generate 1–2 "what would break this" cases. The adversarial subagent runs in a fresh context — the implementing agent doesn't grade its own homework.

Output: augmented criteria list = original criteria + 1–2 adversarial cases per original.

## 5. Invoke bundled `/verify`

Pass the augmented criteria list to bundled `/verify` as the verification script:

```
Skill("verify")
```

Bundled `/verify` calls `/run` internally for launch, drives the running app per the criteria list, and reports observations. Flow does NOT reimplement any of this.

**Budget cap:** track tool-call count via `flow.config.json.verifyBudgetCalls` (default 60). If exceeded, abort the verify invocation and emit `Unknown` for all unjudged dimensions → ESCALATE per FB-0011.

## 5a. Capture-and-persist visual frames (V2)

**Activation (V2.1 — §5a gates on its OWN predicate, decoupled from Spec-walk).** Run `extract-visual-states.py` against the plan, then activate §5a iff **both**: (a) `flow.config.json.uiSurface` is `true`; (b) a `Visual-walk` block is present *for the active PR* (`block_count ≥ 1`, `all_demoted` is not `true`, `declared_na` is not `true`, **and** `co_located` is not `false`). The block's assertion count then drives the state-set (≥1 → one capture-target per assertion; 0 assertions in a present block → capture the primary/launch state only). The `all_demoted` guard is the same lifecycle predicate `visual-significance.py` and `skip-audit-checks.py` key on: when every `Visual-walk` heading is qualified (merged/shipped), the active section declares none, so the just-demoted block must not be adopted as active and captured — the docs-only post-merge case (`extract-visual-states.py` emits `all_demoted`). Note what changed: §5a no longer depends on mode or on clean Spec-walk extraction — a malformed `**Spec-walk:**` heading sends *behavioral* judging to the no-plan fallback but no longer silently drops visual capture (the cold-run routing fragility). Non-UI / no `Visual-walk` block / fully-demoted block / **declared N/A** → skip, and **say so explicitly** (`[§5a] skipped: uiSurface=false` / `[§5a] skipped: no Visual-walk block in plan` / `[§5a] skipped: Visual-walk fully demoted (all headings merged/shipped)` / `[§5a] skipped: Visual-walk declared N/A`), never a silent gap.

**`declared_na` vs a bare 0-assertion block — the distinction is load-bearing and they are NOT the same skip.** `declared_na` is true only when the heading declares non-applicability (`**Visual-walk:** N/A — no UI here`) **and** the block lists no assertions: the author said there is no visual surface, so capturing a launch frame for it is work nobody asked for and a report nobody can read. A **bare** `**Visual-walk:**` with no assertions still activates §5a and still captures the primary/launch state, exactly as the assertion-count rule above says — that shape means "a visual surface, states unenumerated", not "no visual surface". Keying the skip on emptiness alone would retire the launch-state behaviour by reinterpreting it. **Honest caveat:** this shape is rare, so the contract is so far largely untested by real authoring in either direction — it is retained because reinterpreting a documented behaviour is the wrong way to remove one, and because the error polarity favours capturing (a false skip ships an unseen surface). The first real instance is the evidence for revisiting it. The same `declared_na` field drives `visual-significance.py`'s override suppression, so the two surfaces cannot drift (one predicate, two readers — FB-0010).

```sh
PLAN=$(jq -r '.planPath // empty' flow.config.json 2>/dev/null); [ -z "$PLAN" ] && PLAN="dev-docs/plan.md"
python3 "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/extract-visual-states.py" "$PLAN"
```

**Deriving the capture state-set (now parser-driven).** `extract-visual-states.py` emits the declared `Visual-walk` assertions as a deterministic, **1:1** list (one entry per `- [ ]` line, with an optional `category` from the `[state: …]` / `[token / motion: …]` / `[interaction / a11y: …]` tag) — so two cold agents start from the *same* enumerated input instead of each re-deriving the list from prose (the non-determinism this closes). Heading match + first-block scoping are identical to `extract-criteria.py`, with one addition: the matched `Visual-walk` block must be **co-located with the active Spec-walk section** (above the second `Spec-walk` heading). In a shared multi-PR plan whose active PR declares no `Visual-walk`, a retained PR's block would otherwise be adopted silently — one block exists, so no multi-block warning fires. Non-co-located ⇒ `assertions: []`, `co_located: false`, and a loud warning; treat it as "this PR declared none" (capture the primary/launch state only, per the 0-assertion rule below) rather than capturing another PR's states.

**Known gap — co-location is a proxy, not a guarantee.** It needs the active PR to have a `Spec-walk` anchor, so it does NOT catch a retained block when the active PR is `tiny` / a non-visual `spike` (no anchor), nor when a retained section was authored `Visual-walk`-before-`Spec-walk` (its block precedes its own anchor). Both read `co_located: true` with no warning. On those plan shapes, confirm `source_heading` names the active PR's block before trusting the state-set. Tracked in `dev-docs/roadmap.md` § "A universal per-PR boundary marker for the walk parsers"; pinned by `test_anchor_known_limitation_*` in `evals/run_walk_extract_evals.py`.

Map each assertion to the distinct *app state* it names or implies (empty / loading / error / interaction / a11y / happy-path) and **deduplicate by app state** — several assertions may target one state (capture it once). **List the state-set you derived** from the parser output in the run; treat any state you cannot tie to a returned assertion as out of scope. If the parser returns 0 assertions (block absent), capture the **primary/launch state only** and mark the rest `not_tested` — never invent a rich state-set from prose the plan didn't declare.

Bundled `/verify` **narrates** screenshots to the orchestrator — it does NOT hand structured frames to the fresh-context judges (SV2-spike). So **flow owns capture-and-persist.** For each derived state, **in this exact order**:

1. **Reach the state — the drive ladder.** Try in order: (a) the platform's **UI-automation** tool (tap/gesture/type — XcodeBuildMCP `tap`/`type_text`, Playwright click, etc.) *if the MCP config exposes one*; (b) a documented **launch-arg / env hook** the app provides for state injection (e.g. a debug/mock toggle); (c) **if neither can reach the state, STOP — mark it `Unknown` + a `not_tested[]` line and move on.** Do NOT screenshot whatever happens to be on screen. Many MCP configs expose only `screenshot` + the a11y tree and *no* drive primitive — then only the launch state is reachable and every other state is honestly `Unknown`. Naming a drive prerequisite is the consumer's job, not §5a's to assume.
2. **Assert the state via the a11y tree BEFORE the screenshot (load-bearing).** Call the a11y-snapshot tool (`snapshot_ui` / equivalent) and **confirm it shows the intended state** (expected labels/markers). Only on a match do you proceed to capture. **Never screenshot-then-assume** — an un-gated capture silently persists wrong-state frames (this is flow's own "read state from the a11y tree, not pixels" SV2 principle applied to *capture ordering*; a cold run that skipped this persisted a drifted frame that the pairwise judge then correctly FAILed). If the a11y snapshot doesn't show the intended state, treat it as not-reached (→ 1c).
3. **Capture the frame** via the platform's screenshot MCP — browser MCP for `web`, **XcodeBuildMCP `screenshot`** for `ios`, mobile-mcp for `android`; never hardcode a platform. Most native simulator/device tools return a **file path** (XcodeBuildMCP returns a path to a pre-optimized frame) — copy it into the assets dir; if a tool returns only image data, write the bytes yourself. Resize to ~460–620px if the tool didn't (the renderer does not resize); never paste base64 frame data into the working context.
4. **Persist + reference.** Persist to `<dirname(verifyReportPath)>/assets/<state-slug>.<ext>`. Write the `screenshot` observation's `content` as the path **relative to the report directory** — i.e. `assets/<state-slug>.<ext>` — because Step 10 invokes the renderer with `--assets-dir <dirname(verifyReportPath)>`, so it resolves `content` against the report dir. (Do NOT make `content` relative to the assets dir itself — `assets/x.png` is relative to the report dir, the assets dir's *parent*.) Also write the `a11y_snapshot` observation from step 2 (labels / copy / status — text, incl. network status, is unreliable from pixels).

**A derived state with no captured frame** (un-reachable per step 1, or a11y-assertion failed per step 2) → `Unknown` (Step 7) + a `not_tested[]` line. Never a silent gap; the renderer makes it visible (Step 10).

**`captureBackend` is NOT a substitute for any of the above, and must not be read as one.** It photographs *one static HTML page flow itself authored* — the walkthrough this skill renders at Step 10, or a gate-1 prototype. It has no drive primitive and no a11y tree, so it can reach exactly one state and can assert nothing about it: everything step 1's ladder and step 2's pre-capture assertion exist for is absent. Using it here would turn "capture the state you confirmed you reached" into "screenshot whatever is on screen", which step 1c forbids in those words. Its frames are **evidence a human reads at the merge gate**, never input to a verdict — FB-0066 forbids an implementer self-certifying shipped visual work from frames it read itself, and nothing about an easier capture path changes that. `/flow:ship` §5d is where the rendered report is handed to it, after this skill's judging is already done.

**Every persisted frame is audited by the frame-integrity pass (§6, FB-0066)** — the fixed must-pass checklist runs on each captured `screenshot` regardless of which `Visual-walk` assertions (if any) named it, so an obvious defect the plan never declared a criterion for (a broken safe-area background, a seam, clipped text) still has a checker.

**MANDATORY-capture gate (Feature 1b — when `metadata.visual_significant` is true).** On a visually-significant change (the §2c verdict), capture is NOT best-effort. If frames cannot be captured at all — no UI-automation drive primitive, no launch-arg/env hook, no simulator/device (the no-sim host) — do **NOT** silently proceed to a PASS:
- Write an explicit `not_tested[]` line naming the missing prerequisite (e.g. `item: "Visual frames (no simulator / no drive primitive on this host)", tested: false, rationale: "..."`).
- Force the run to **`Unknown`** per the Step 7 aggregation rule below. A visually-significant change with **zero captured frames** is `Unknown`, never `PASS` — the absence of a single captured frame is itself the gate-blocking signal (FB-0011: ESCALATE on the thing you could not observe). This is the case-5 path: frames uncapturable ⇒ verify-build `Unknown` (not PASS) ⇒ `/flow:ship` opens a draft with the `not_tested` rationale.

**Baseline (for the pairwise rubric, Step 6).** A state's baseline lives at `<state-slug>.baseline.<ext>` in the assets dir (a distinct name from the current `<state-slug>.<ext>` — keep current / baseline frames separable, never one ambiguous flat name). If a baseline exists (from an earlier accepted run), pass it to the judges alongside the new frame for pairwise comparison (`rubric.md` § VLM). **First run = no baseline:** seed it (copy `<state-slug>.<ext>` → `<state-slug>.baseline.<ext>`); visual-*layout* claims resolve `Unknown` until a baseline exists (acceptable — text/state claims still resolve from the a11y tree). Absolute single-frame scoring stays discouraged.

**Budget.** In a capture-owning run, count flow's own capture/drive/a11y tool-calls toward `metadata.verify_budget_calls_used` (bundled `/verify` is no longer the only caller); the cap still forces `Unknown` on overrun.

## 6. Per-dimension parallel judging

Spawn N parallel Agent subagent (fresh-context)s — one per dimension — each with the rubric prompt at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/rubric.md`. Default dimensions:

- **correctness** — does each criterion's observed behavior match intent?
- **regression** — did anything else break that wasn't a criterion?
- **scope-creep** — did the implementation do more than the plan said?

Each judge returns `PASS | FAIL | Unknown` per criterion + two-citation evidence (the observation + the plan-criterion / regression-source / scope-source). Parallel for speed + position-bias isolation.

### The `frame-integrity` pass (fourth judge — frame-scoped, must-pass)

Whenever §5a persisted at least one `screenshot` observation, spawn a **fourth** fresh-context judge with the prompt at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/frame-integrity-checklist.md`, given **every persisted `screenshot` frame** across all criteria. Unlike the three dimensions above, this pass is **criterion-independent** — it audits each frame against a *fixed, must-pass* checklist (edge-to-edge background / no seam / no clipped text / no collisions / palette fidelity / safe-area respect) that runs regardless of what the plan's `Visual-walk` block declared. This is the checker for the class of obvious defect no assertion happened to name — a broken safe-area background, a seam, clipped text — the exact thing frames are captured to catch.

Two properties make it load-bearing (both enforced by the checklist prompt):
- **Describe-before-verdict.** The judge must emit a literal per-edge (top/bottom/left/right) + per-corner + background-continuity description as its evidence *before* returning a verdict — a bare "looks like the app" is structurally impossible.
- **FAIL, not Unknown.** These are single-frame absolute properties (a white band at the notch needs no baseline to see), so **any failing item ⇒ `FAIL`** — the absence-of-baseline `Unknown` escape the pairwise-layout judging correctly uses does NOT apply here.

Its output is the top-level `frame_integrity[]` array (Step 8), one entry per captured frame — NOT part of the per-criterion `verdicts.{correctness,regression,scope-creep}` object (a frame can serve several criteria; frame-integrity is a property of the frame). A frame-integrity `FAIL` is gate-blocking on its own (Step 7).

## 7. Aggregate verdict

```
Any dimension returns FAIL for any criterion    ⇒ exit 1 (gate blocks)
Any dimension returns Unknown for any criterion ⇒ exit 1 (FB-0011: ESCALATE on uncertainty)
Any frame_integrity[] entry returns FAIL         ⇒ overall_verdict FAIL, exit 1 (FB-0066)
visual_significant=true AND zero captured frames ⇒ overall_verdict Unknown, exit 1 (Feature 1b)
All dimensions PASS + all frames PASS integrity  ⇒ exit 0
```

Per FB-0011 (autonomy bar): Unknown is gate-blocking, not advisory. The judge is forced to admit ignorance; the user adjudicates.

**The Feature-1b visual rule is independent of the per-dimension verdicts.** Even if every behavioral dimension PASSes, a visually-significant change (`metadata.visual_significant=true` from §2c) that captured **zero** `screenshot` observations across all criteria aggregates to `overall_verdict: "Unknown"` (exit 1). You cannot certify a visual surface you never saw. The `not_tested[]` line written at §5a carries the rationale; the renderer (Step 10) makes the gap visible; `/flow:ship` routes the Unknown to a draft.

**The FB-0066 frame-integrity rule is likewise independent of the per-dimension verdicts.** A frame that PASSes every declared criterion can still FAIL the fixed frame-integrity checklist — a broken safe-area background is not something any `Visual-walk` assertion named, so no `correctness`/`regression`/`scope-creep` verdict catches it. Any `frame_integrity[]` entry with `verdict: "FAIL"` forces `overall_verdict: "FAIL"` (exit 1) regardless of the three dimensions. This is the checker that would have caught the pull-down-pager white-background regression an implementer glance waved through.

## 8. Emit findings buffer

Write structured JSON to `flow.config.json.verifyFindingsPath` (default `.flow/verify-findings.json`) per the schema at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/findings-schema.json`. A canonical example is at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/findings-example.json` (mixed-verdict shape: one criterion PASS, one criterion Unknown — exactly the case Phase 9's smoke harness will assert against).

The schema pins these properties (binding — consumers depend on them):

- **`schema_version`**: `"1.0"` (bumps only on breaking changes; additive changes do not bump).
- **`metadata`**: branch, head SHA short, plugin version, platform hint (`web`/`ios`/`android`/`tauri`/`cli`/`library`/`none`/`unknown`), verify budget used + overrun flag, **`spike_mode`** (explicit `/flow:ship-spike` ONLY), **`no_plan_fallback`** (Step 2 triggers 2/3 — no governing plan), **`vacuous_criteria_found`** (Step 3's `criterion-specificity.py` output — verbatim text of each declared criterion with no observable predicate; empty/absent when none were flagged), **`visual_significant`** (the §2c verdict — the ONE authoritative value downstream steps read) + **`visual_signals`** (the evidence lines behind it). Stamp both from `<repo-root>/.flow/visual-significance.json` (written at §2c).
- **`overall_verdict`**: `"PASS"` / `"FAIL"` / `"Unknown"` — aggregated per Step 7.
- **`exit_code`**: `0` (PASS) or `1` (FAIL or Unknown). Pins the gate-blocking contract.
- **`criteria[]`**: per-criterion entries with `text`, **`provenance`** (see next bullet), `adversarial_cases`, `observations[]` (each with `type` discriminator: `screenshot` | `a11y_snapshot` | `network` | `console` | `log` | `stdout` | `exit_code` | `narrative`), `verdicts.{correctness,regression,scope-creep}` (each with verdict + exactly-2 evidence quotes + notes), and per-criterion `aggregated_verdict`.
- **`criteria[].provenance`** *(non-forgeability signal — set by the JUDGING step, NEVER the implementer)*: `adversarial-judged` (Step 6 fresh-context judges ran — full mode + the §2b no-plan source-touching path) | `spike-rubric` (a fresh-context correctness judge ran the 3-check rubric — explicit spike + §2a docs-only no-plan) | `hand-authored` (no fresh-context judge produced the verdict). **LOAD-BEARING CONTRACT: a consumer MUST treat an absent/unrecognized provenance as `hand-authored`** (the untrusting default). The renderers (`render-test-plan.py`, `render-report.py`) render a machine `[x]` ONLY for `adversarial-judged`/`spike-rubric` PASSes; a `hand-authored`/absent PASS renders `[~]` + a "not adversarially judged — implementer self-report" banner, so a buffer the implementer wrote by hand can never masquerade as a machine verdict. If you cannot judge a criterion, its verdict is `Unknown` — never a hand-authored PASS.
- **`not_tested[]`**: closed-form per-platform checklist from `lib/not-tested-checklist.md` with `item` text, `tested` boolean, optional `rationale`.
- **`frame_integrity[]`** *(optional, top-level; FB-0066)*: one entry per captured `screenshot`, written by the Step-6 frame-integrity pass (`lib/frame-integrity-checklist.md`). Each entry: `frame` (relative path), the required `edges.{top,bottom,left,right}` + `corners` + `background_continuity` literal descriptions (the described evidence that makes a bare "looks fine" impossible), `verdict` (`PASS`/`FAIL` — never Unknown for a readable frame), `failing_items[]` (non-empty iff FAIL), optional `state` + `notes`. **A single `FAIL` here forces `overall_verdict: "FAIL"` (Step 7)** — the must-pass frame-integrity gate, independent of the per-criterion verdicts. Absent when no frames were captured. Additive in `schema_version` 1.0; older consumers ignore it.
- **`criteria[].grounding`** *(optional; V2)*: why the surface looks/behaves as it does — `{type: need|design-language|craft-commitment|open-question, statement, citations[], decision_test?}`. Citations resolve from `flow.config.json.{specPath,designLanguagePath}` or the plan's Spec-walk — **never hardcoded doc names**. Captured for criteria with a visual/UX dimension; the renderer (Step 10) shows it as the rationale callout. Operationalizes FB-0040 (rationale carried).
- **`open_questions[]`** *(optional, top-level; V2)*: subjective human-facing calls — `{question, rationale, recommended_default, user_need_lens, routing: this-iteration|future-planning}`. **DISTINCT from `Unknown`** (epistemic). An `open_questions` entry with `routing: this-iteration` is the mechanical signal that **blocks Step 8 auto-advance** in the loop (mirrors an unresolved MEDIUM assumption — see `docs/workflow.md` Step 8); `future-planning` goes in the PR's history entry as a follow-up. The renderer surfaces these as the standalone "Open questions for you" block.

**Renderer (V3a):** this buffer is the input to `lib/render-report.py`, which emits the ephemeral HTML walkthrough at `flow.config.json.verifyReportPath` (Step 10). The shape is a superset of what the renderer needs — `timestamp_offset_ms` orders the evidence timeline; the `type` discriminator lets each observation lay out distinctly; `grounding` + `open_questions` (V2) fill the rationale + human-question layers. The durable visual record (`visual-history.html`) is a separate, curated artifact distilled from this buffer at `/flow:ship` Step 5c (V3b — `flow.config.json.visualHistoryPath`).

### How `/flow:ship` Step 4a reads this buffer (Phase 7 integration; stub here)

When `/flow:ship` Step 2 invokes `Skill("flow:verify-build")` and verify-build exits, the buffer at `flow.config.json.verifyFindingsPath` is the structured handoff to `/flow:ship` Step 4a (synthesize session feedback). Step 4a:

1. Reads the buffer (defaulting to `.flow/verify-findings.json` if `verifyFindingsPath` unset).
2. For each criterion with `aggregated_verdict ∈ {FAIL, Unknown}`, derives a candidate feedback entry. The candidate's "What was said" field cites the criterion text + the per-dimension evidence quotes; the "Synthesized rule" field is left for the human-merge gate to author (Step 4a does not invent prose for FB entries).
3. Routes candidates per the source-diversity bar from `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Continuous improvement" (2-of-3 evidence: recurrence in time / two reviewers / one review + user correction). Verify-build findings count as one review source; pair with another source before promoting to a written FB entry.

The actual `/flow:ship` Step 4a code edit is Phase 7 work. This section documents the contract Phase 7 implements.

### Findings-buffer lifecycle

- Verify-build creates the buffer fresh at Step 8 (overwrites any prior buffer at the path).
- `/flow:ship` Step 4a reads the buffer immediately after its `Skill("flow:verify-build")` call returns.
- After `/flow:ship` completes (PR opened or noop), the buffer is left in place for inspection. Cleanup is the consumer's responsibility (defaults to `/tmp/` so it gets wiped on reboot).
- Concurrent verify-build runs against the same buffer path WILL clobber each other. If a future workflow runs verify-build in parallel (unlikely but possible), each run should override `verifyFindingsPath` to a unique path via the slot. Single-run-per-ship is the v1 contract.

## 9. Render "what we did NOT test" checklist

Per-platform fixed checklist from `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/not-tested-checklist.md`. Closed-form (✗ / ✓ per item); agent flips ✗ → ✓ only where it actually tested. Emitted to stdout for the PR-body author.

Example (web):
```
What we did NOT test:
  [✗] Real device (used Playwright headless)
  [✗] Real network (used dev server)
  [✗] Authenticated 2FA flow
  [✗] Push notifications
  [✗] Payment flows
  [✗] >1 viewport size
  [✗] >1 locale
```

## 10. Render the ephemeral HTML walkthrough (V3a)

After the buffer is written (Step 8), render it to a single self-contained HTML file — the artifact the human opens at the merge gate. **This render is MANDATORY whenever a buffer exists (Feature 1b)** — it is not gated on `visual_significant` or on frame count: even a frameless / Unknown buffer renders (the report then shows the `not_tested[]` gaps). The only no-render case is no buffer at all (verify-build skipped at Step 1.2):

```sh
REPORT=$(jq -r '.verifyReportPath // ".flow/verify-report.html"' flow.config.json 2>/dev/null)
[ -z "$REPORT" ] && REPORT=".flow/verify-report.html"
FINDINGS=$(jq -r '.verifyFindingsPath // ".flow/verify-findings.json"' flow.config.json 2>/dev/null)
[ -z "$FINDINGS" ] && FINDINGS=".flow/verify-findings.json"
python3 "${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/render-report.py" "$FINDINGS" --out "$REPORT" --assets-dir "$(dirname "$REPORT")"
```

The explicit `--assets-dir <report dir>` matches §5a's persist path (`<dirname(verifyReportPath)>/assets/`), so a `screenshot` `content` of `assets/<slug>.<ext>` resolves whether or not the buffer and report share a directory.

`render-report.py` is **stdlib-only** (no new dependency) and reads relative `screenshot` observation paths from the assets dir alongside `verifyReportPath`. It base64-inlines frames (so the HTML is self-contained), surfaces the `grounding` rationale callouts, the per-dimension verdict cards with verbatim two-citation evidence, the standalone **"Open questions for you"** block, and the "what we did NOT test" checklist.

**The report is a TWO-WAY review surface (V3a annotation layer; DOM-general since FB-0071; redesigned in FB-0076).** `render-report.py` injects a self-contained, dependency-free **annotation overlay** (`lib/annotation-layer.html`) before `</body>` on **every** rendered report. **Commenting is a persistent mode, on by default** — the reader clicks any element (a paragraph, a table cell, an open-question item, a screenshot), a DevTools-style outline snaps to it, they type or dictate a comment, press **↵**, and click the next thing. No re-arming between comments. **↑/↓** widen/narrow the target before committing; **⌘/Ctrl/Alt-click** passes a click through to the page so links and interactive prototypes still work; selecting text never creates a comment; **Esc** hands the page back. One circular floating control — the minimized comment container — reports whether commenting is live and how many comments exist, and expands to a panel holding the Commenting switch, hover-outlining and hide-pins toggles, per-comment copy/delete, **Copy all**, and a two-tap **Delete all**. `Copy all` (or a single row's copy) emits a structured, *located* block (`## <section>` groups, `#3\n   at <element> "text"\n   note: …`) to paste back. So a merge-gate flag returns as located feedback the agent acts on directly instead of prose it must guess at — a `[this iteration]`-class flag re-enters Execute (fix → re-render the report → re-present), mirroring an unresolved `open_questions[this-iteration]`. Pins are keyed to a **stable element identity** (an author `data-pin-id`, else nearest heading + tag + role + text-sample), not a DOM index, so they re-anchor when the report is regenerated the next iteration; a comment whose element vanished is retained as "unanchored" and still exported, flagged. There are **no toasts** — every control states its own condition (a switch, a swapped icon, a transient label on the button just pressed), and a visually-hidden `role="status"` region carries the same information to screen readers. Injection is **graceful**: if the layer file can't be read, the report renders read-only with a warning, never a crash. The layer is a **reusable partial** — any flow skill/subagent emitting a reviewable HTML page can inject the same block (paste it before `</body>`; opt in to stability with `data-pin-id`). **Honest limitations:** (1) pins bind to an element in the report's DOM, not the live app's view tree — "which element + the note" is unambiguous, but the layer cannot resolve a CSS selector or component instance in the running product. (2) Keyboard users walk the page with **⇧↓/⇧↑** (step elements in reading order) and **⇧→/⇧←** (narrow into / widen out of the tree), then **↵** to comment — measured at 63% of pointer-reachable elements by stepping alone, plus everything descending reaches. Plain arrows still scroll. Tab also sets a target, but on a prose page Tab alone reaches almost nothing (2 of 129 on a real report), which is why the walk exists. (3) The layer positions with `fixed`/`absolute`, so a host page whose ancestor carries a `transform`/`filter` will shift its chrome — see `dev-docs/roadmap.md` § Exploration.

**Coverage is established by capture (§5a), not by the renderer.** The renderer is *honest-by-passthrough* — it renders exactly what the buffer carries (every `observations[]` item + the full `not_tested[]` checklist) and does not itself know the declared `Visual-walk` state set. Exhaustiveness therefore depends on §5a writing a `not_tested[]` line for every state it could not capture: with that, every declared state surfaces in the report as either an evidence item or an explicit "not captured" line. A state that §5a silently dropped (no observation AND no `not_tested[]` line) would simply not appear — so §5a's per-state `not_tested[]` write (step 4 above) is the load-bearing coverage guarantee, and the report makes it *visible*, not *enforced*.

**Ephemeral, not committed.** `verifyReportPath` defaults to a temp path; the report is regenerated every iteration and discarded after merge. The durable, curated visual record (`visual-history.html`) is a separate artifact distilled from the findings buffer at `/flow:ship` Step 5c (V3b — `flow.config.json.visualHistoryPath`).

**Return the report path in the skill's output (Feature 1b).** End the skill with a machine-readable line `[verify-build] report: <verifyReportPath>` (and `[verify-build] findings: <verifyFindingsPath>`) so `/flow:ship` can reference the ephemeral walkthrough's local path in its Step 7 dual-deliverable gate + the PR-body handoff. If no buffer was written (verify-build skipped at Step 1.2), say so instead: `[verify-build] report: (none — skipped)`.

## Gotchas

- **Bundled `/verify` output is freeform.** No structured PASS/FAIL contract. Flow's judge has to parse Claude's response narratively — calibration matters (FB-0011: ESCALATE on uncertainty).
- **Simulator ≠ device.** Same disclaimer XcodeBuildMCP carries; mirrored in the "not tested" stamp.
- **Adversarial transformation must spawn in fresh context.** Otherwise the implementing agent grades its own homework. Use the Agent tool with a fresh-context subagent_type — do not let the spawned agent inherit the implementer's conversation state.
- **Budget cap is fail-closed.** Over-budget ⇒ Unknown ⇒ block (FB-0009 fail-fast generalized to runtime cost).

## Config slots used

| Slot | Default | Used by |
|---|---|---|
| `flow.config.json.verifyEnabled` | `true` | Step 1.2 (skip-path) |
| `flow.config.json.platform` | unset → bundled `/run` autodetect | Step 1.2 (skip-path for library/none, and the toolchain-absent skip on a declared toolchain-gated platform) |
| `flow.config.json.sourceFilePatterns` | built-in source/config extensions | § 1.2 (docs-only N/A exit — the union predicate) |
| `flow.config.json.uiFilePatterns` | unset ⇒ no visual surface declared | § 1.2 (docs-only union — unset must not match everything) |
| `flow.config.json.a11yFilePatterns` | unset ⇒ no a11y surface declared | § 1.2 (docs-only union) |
| `flow.config.json.defaultBranch` | `git symbolic-ref` → `main` | § 1.2 (the base the docs-only diff is taken against) |
| `flow.config.json.planPath` | `dev-docs/plan.md` | Step 3 (criteria extraction) |
| `flow.config.json.verifyFindingsPath` | `.flow/verify-findings.json` | Step 8 (buffer write) |
| `flow.config.json.verifyReportPath` | `.flow/verify-report.html` | Step 5a (assets dir alongside it), Step 10 (HTML render) |
| `flow.config.json.verifyBudgetCalls` | `60` | Step 5 (budget cap) |
| `flow.config.json.uiSurface` | `true` | Step 2c (visual-significance gate 1, via `lib/visual-significance.py`) |
| `flow.config.json.visualFilePatterns` | falls back to `uiFilePatterns` | Step 2c (visual-significance heuristic) — scopes the "does it DRAW?" question only |
| `flow.config.json.uiFilePatterns` | UI extensions | Step 2c fallback when `visualFilePatterns` is unset |
| `flow.config.json.feedbackPath` | `dev-docs/feedback.md` | Read by `/flow:ship` Step 4a (not by verify-build directly) — file or one-file-per-entry directory |

