---
name: workflow-help
description: >
  Prints the canonical 11-step flow loop and the project's current
  flow.config.json slot values. Use when the user asks "what's the
  workflow?", "how does flow work?", "show me the loop", or when
  onboarding a new contributor to a flow-using project. Read-only;
  produces no file edits, no commits, no PR changes.
allowed-tools: Read, Bash
---

# Workflow help

Print the canonical 11-step loop and the current project's resolved flow.config.json slots so the user can see what the plugin is configured to do in this project.

## Project context (resolved at invocation)

- Config readability: !`if command -v jq >/dev/null 2>&1; then echo "jq available — slot values below reflect this project's flow.config.json"; else echo "⚠️ jq NOT on PATH — the slot values below are built-in DEFAULTS, not this project's flow.config.json (which cannot be read without jq). Install jq (https://jqlang.org) to see the real values. This is a read-only display, so it still renders."; fi`
- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — flow uses built-in defaults for every slot)"`
- Default branch: !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Current branch: !`git branch --show-current 2>/dev/null || echo "(not in a git repo)"`

## What to print

Output exactly this, with the resolved slot values substituted from the project context above. Do not paraphrase; the wording is canonical.

---

# The flow workflow loop (11 steps, 2 human gates)

`/flow:flow <what you want>` starts it. The 11 steps below are how Claude Code carries it out.

Flow is a managed-autonomy loop: the agent does the work it can do well; you stay in the loop where the cost of being wrong is high.

```
 1. Clarify          read source-of-truth docs; surface conflicts; ask only
                     what you can't settle, one question at a time
 2. Pre-exec gate    ONE human gate, two shapes. CLASSIC: write plan with
        (gate)       spec-walk + confidence verdict; /flow:critique-plan;
                     WAIT for human gate. PROTOTYPE-FIRST (UI work):
                     brief -> /flow:review-brief -> prototype, iteratively
                     -> WAIT for gate 1 (prototype approval) ->
                     /flow:autoplan writes the plan + gates it by MACHINE
                     (quality / completeness / conformance; GREEN only when
                     every arm RAN)
 3. Execute          implement against checkboxes; stay in scope
 4. Preflight        mechanical gates (typecheck/build/test + invariants) —
                     MUST be green before /simplify runs
 5. Commit           "why" not "what"; co-author trailer; per-phase
 6. /simplify        (bundled with Claude Code) cold-read for reuse,
                     clarity, efficiency; fix in-tree; re-run preflight
 7. /flow:review     a script picks the lenses from the diff (tests, bugs,
                     security, accessibility, design, behavior, coverage,
                     plan match, your profile's own); fresh readers run
                     them side by side; one verdict, at most 5 nits;
                     FOLLOW-UP → this PR's history entry
 8. Present          is it ready? Fix what the record says is missing, then
                     go on. Only the five stops in /flow:flow pause the work
 9. Iterate          apply user feedback (sub-loop of 1–7)
10. /flow:ship       /flow:review on whatever it hasn't read yet →
                     synthesize feedback → update docs → commit → push →
                     open PR
11. STOP             whoMerges: the user, the repo, or flow's script for docs; Claude never does it by hand
```

**Two load-bearing human gates** (non-negotiable): the **pre-execution gate** (step 2) and Merge (step 11). The pre-execution gate is **plan approval**, or **prototype approval** when `/flow:prototype` routes a UI change down the prototype-first path — exactly one of the two, never both and never neither. A third automatic gate fires on LOW-confidence assumptions in the plan: the agent settles each one with work and writes down what it found, or asks when only the person can settle it.

**Mode flags** declared in the plan: `feature` (default, full loop), `spike` (skips /simplify and the read for bugs; the answer in the history entry is the deliverable), `tiny` (1–3 line fix; skips spec-walk + confidence verdict + /simplify; `/flow:review` still runs). A **design brief** also declares `Mode`, scoping the pre-prototype phase only — it is not inherited by the technical plan, and `Mode: tiny` there means "this surface doesn't earn a prototype".

Long-form rationale with gate semantics, why-the-PR-opens-last, continuous-improvement loop, confidence-gate worked examples, and anti-patterns: `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`.

# This project's flow configuration

Below are the project's flow.config.json values (with built-in defaults shown for unset slots).

| Slot | This project | Built-in default | Used by |
|---|---|---|---|
| `defaultBranch` | _(see Project context above)_ | discovered via `git symbolic-ref` then literal `main` | `/flow:ship`, `/flow:review` |
| `typecheckCmd` | _(see Project context)_ | unset → loud `⚠️` warning | `/flow:ship` |
| `historyPath` | _(see Project context)_ | `dev-docs/history.md` — file or one-file-per-entry directory | `/flow:ship` |
| `planPath` | _(see Project context)_ | `dev-docs/plan.md` | the folder of feature records, one per branch, sits beside it (`dev-docs/plan/<branch>.md`); every skill that reads the plan |
| `roadmapPath` | _(see Project context)_ | `dev-docs/roadmap.md` | `/flow:ship` |
| `specPath` | _(see Project context)_ | `dev-docs/spec.md` | `/flow:ship`, `/flow:review` |
| `feedbackPath` | _(see Project context)_ | `dev-docs/feedback.md` — file or one-file-per-entry directory | `/flow:ship`, every reviewer (context) |
| `changelogPath` | _(see Project context)_ | `CHANGELOG.md` — file or one-file-per-release directory | `/flow:ship` |
| `designLanguagePath` | _(see Project context)_ | `dev-docs/design-language.md` | `/flow:review-brief`, `/flow:review` |
| `referenceGlob` | _(see Project context)_ | `core-docs/*.md` (or override per project) | `/flow:critique-plan` |
| `uiSurface` | _(see Project context)_ | `true` | `/flow:review` (no accessibility or design lens if false), `/flow:review-brief` |
| `reviewLenses` | _(see Project context)_ | `["staff-engineer","ux-designer","design-engineer","push-further"]` | `/flow:review-brief` |

To customize: edit `flow.config.json` at the project root. The schema lives at `${CLAUDE_PLUGIN_ROOT}/schema/flow.config.schema.json` for editor validation (point your IDE at it).

# Available flow skills (this plugin)

| Skill | Purpose |
|---|---|
| `/flow:flow` | The feature loop on one page: what you asked for, the feature record, the passes, and the only five things that stop the work |
| `/flow:critique-plan` | Critique a plan for scope drift / spec violation / internal incoherence (intent-vs-plan; complementary to audit-plan) |
| `/flow:audit-plan` | Audit a plan for unverified assumptions / unverified recall (evidence-vs-claims; complementary to critique-plan) |
| `/flow:audit-completion` | Audit a completion claim for false-verification proxies (evidence-vs-claims) |
| `/flow:review-brief` | One review of a plan, brief or prototype before it is built: approach, UX, design, experience, push-further, scope and evidence, side by side |
| `/flow:review` | The one review of a finished change: a script picks the lenses from the diff and refuses any without a report; one verdict |
| `/flow:verify-build` | Plan-driven behavioral gate: tests declared `**Spec-walk:**` criteria via bundled `/verify` |
| `/flow:audit-coverage` | Coverage auditor: flags behavior no declared `**Spec-walk:**` criterion covers (under-declaration). No argument → the workspace diff; `<path>` → an approved prototype's source tree |
| `/flow:ship` | `/flow:review` → synthesize feedback → update docs → push → open PR. Merges documentation where the owner allows it |
| `/flow:workflow-help` | (This skill) print the loop and project config |
| `/flow:doctor` | Verify flow is installed + configured (PASS/FAIL/WARN punch-list) |
| `/flow:orchestrate` | Boot/re-boot an orchestrator seat: re-derive live workers, sweep open branches + PRs, silent-worker sweep, re-address the ping channel, load the gate policy. Also a **digest-only path** — ask for "status" and it prints where things stand, derived on demand, skipping the boot-only steps |
| `/flow:spawn` | Dispatch one worker: admission control, `model · effort · why` routing (floored for `sensitivePaths`), the brief, the workspace |
| `/flow:handoff` | Orchestrator succession: flush durable currency, externalize sandbox-local artifacts, hand over a mechanically-checked brief, archive-safety verdict |
| `/flow:gate` | Four-axis plan-gate + merge-gate classification, ships-or-paperwork pre-check, escalation formatting. Classifies only |
| `/flow:retro` | (Post-merge) the "merged — safe to archive?" close-out for one PR or a **group** (no argument = everything merged since the last retro): queue-safe merge confirm → merge-gate feedback → per-PR branch cleanup → one archive-safety verdict → one question: should anything about flow itself change? Type it, or ask for a retro — it never merges and refuses anything unmerged |

# Bundled Claude Code native skills

Not provided by flow — invoke directly from Claude Code:
- `/simplify`
- `/batch`
- `/debug`
- `/loop`
- `/claude-api`

# Project-shaped surface (not in flow)

These belong in your project, not the plugin:
- `tools/preflight/check.mjs` — wired to your typecheck/build/test commands
- `.claude/rules/safety.md` — your project's safety-critical paths
- `.claude/rules/ui.md` — your project's design tokens + a11y baseline
- `.claude/skills/link/SKILL.md` — your dev-server starter (if you have one)

---

That's the loop. Plan first, ship last, and the merge is yours.
