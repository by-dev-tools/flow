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

Flow is a managed-autonomy loop: the agent does the work it can do well; you stay in the loop where the cost of being wrong is high.

```
 1. Clarify          read source-of-truth docs; surface conflicts; ask 2–4
                     targeted questions (or list assumptions if autonomous)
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
 7. /flow:staff-review four lenses in parallel (engineer / UX / design-eng /
                     push-further); BLOCKER + cheap NIT in-tree;
                     FOLLOW-UP → this PR's history entry
 8. Present          reviewer notes + dev URL + branch state; flag MEDIUM-
                     confidence assumptions for user redirect
 9. Iterate          apply user feedback (sub-loop of 1–7)
10. /flow:ship       /flow:security-review + /flow:accessibility-review →
                     synthesize feedback → update docs → commit → push →
                     open PR
11. STOP             the user merges; Claude never does
```

**Two load-bearing human gates** (non-negotiable): the **pre-execution gate** (step 2) and Merge (step 11). The pre-execution gate is **plan approval**, or **prototype approval** when `/flow:prototype` routes a UI change down the prototype-first path — exactly one of the two, never both and never neither. A third automatic gate fires on LOW-confidence assumptions in the plan.

**Mode flags** declared in the plan: `feature` (default, full loop), `spike` (skips /simplify + /flow:staff-review; uses /flow:ship-spike), `tiny` (1–3 line fix; skips spec-walk + confidence verdict + reviews; /flow:ship skips synthesis). A **design brief** also declares `Mode`, scoping the pre-prototype phase only — it is not inherited by the technical plan, and `Mode: tiny` there means "this surface doesn't earn a prototype".

Long-form rationale with gate semantics, why-the-PR-opens-last, continuous-improvement loop, confidence-gate worked examples, and anti-patterns: `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`.

# This project's flow configuration

Below are the project's flow.config.json values (with built-in defaults shown for unset slots).

| Slot | This project | Built-in default | Used by |
|---|---|---|---|
| `defaultBranch` | _(see Project context above)_ | discovered via `git symbolic-ref` then literal `main` | `/flow:ship`, `/flow:ship-spike`, `/flow:staff-review` |
| `typecheckCmd` | _(see Project context)_ | unset → loud `⚠️` warning | `/flow:ship`, `/flow:ship-spike`, `/flow:staff-review` |
| `historyPath` | _(see Project context)_ | `dev-docs/history.md` — file or one-file-per-entry directory | `/flow:ship`, `/flow:ship-spike` |
| `planPath` | _(see Project context)_ | `dev-docs/plan.md` | `/flow:ship`, `/flow:staff-review`, planner agent |
| `roadmapPath` | _(see Project context)_ | `dev-docs/roadmap.md` | `/flow:ship`, `/flow:staff-review` |
| `specPath` | _(see Project context)_ | `dev-docs/spec.md` | `/flow:ship`, `/flow:security-review`, planner agent |
| `feedbackPath` | _(see Project context)_ | `dev-docs/feedback.md` — file or one-file-per-entry directory | `/flow:ship`, every reviewer (context) |
| `changelogPath` | _(see Project context)_ | `CHANGELOG.md` — file or one-file-per-release directory | `/flow:land` step 4 |
| `designLanguagePath` | _(see Project context)_ | `dev-docs/design-language.md` | `/flow:staff-review`, `/flow:accessibility-review` |
| `referenceGlob` | _(see Project context)_ | `core-docs/*.md` (or override per project) | `/flow:critique-plan` |
| `uiSurface` | _(see Project context)_ | `true` | `/flow:accessibility-review` (skip-early if false) |
| `reviewLenses` | _(see Project context)_ | `["staff-engineer","ux-designer","design-engineer","push-further"]` | `/flow:staff-review` |

To customize: edit `flow.config.json` at the project root. The schema lives at `${CLAUDE_PLUGIN_ROOT}/schema/flow.config.schema.json` for editor validation (point your IDE at it).

# Available flow skills (this plugin)

| Skill | Purpose |
|---|---|
| `/flow:critique-plan` | Critique a plan for scope drift / spec violation / internal incoherence (intent-vs-plan; complementary to audit-plan) |
| `/flow:audit-plan` | Audit a plan for unverified assumptions / unverified recall (evidence-vs-claims; complementary to critique-plan) |
| `/flow:audit-completion` | Audit a completion claim for false-verification proxies (evidence-vs-claims) |
| `/flow:log-disagreement` | (Auto-invoked) capture user pushback on a reviewer finding |
| `/flow:staff-review` | Four-lens parallel review (engineer / UX / design-eng / push-further) |
| `/flow:security-review` | Diff-focused security audit |
| `/flow:accessibility-review` | Diff-focused WCAG 2.1 AA audit (skip if `uiSurface: false`) |
| `/flow:verify-build` | Plan-driven behavioral gate: tests declared `**Spec-walk:**` criteria via bundled `/verify` |
| `/flow:audit-coverage` | Coverage auditor: flags behavior no declared `**Spec-walk:**` criterion covers (under-declaration). No argument → the workspace diff; `<path>` → an approved prototype's source tree |
| `/flow:ship` | Final-pass reviews → synthesize feedback → update docs → push → open PR |
| `/flow:ship-spike` | Lightweight ship pipeline for `mode: spike` PRs |
| `/flow:workflow-help` | (This skill) print the loop and project config |
| `/flow:doctor` | Verify flow is installed + configured (PASS/FAIL/WARN punch-list) |
| `/flow:orchestrate` | Boot/re-boot an orchestrator seat: re-derive live workers, sweep open branches + PRs, silent-worker sweep, re-address the ping channel, load the gate policy. Also a **digest-only path** — ask for "status" and it prints where things stand, derived on demand, skipping the boot-only steps |
| `/flow:spawn` | Dispatch one worker: admission control, `model · effort · why` routing (floored for `sensitivePaths`), the brief, the workspace |
| `/flow:handoff` | Orchestrator succession: flush durable currency, externalize sandbox-local artifacts, hand over a mechanically-checked brief, archive-safety verdict |
| `/flow:gate` | Four-axis plan-gate + merge-gate classification, ships-or-paperwork pre-check, escalation formatting. Classifies only — never merges |
| `/flow:land` | (Post-merge) reconcile forward docs to "merged (#N)" (one PR or a group) after a human merges; late visual-history distill; opens one `docs: land` PR. Type it, or let `/flow:retro` call it — never auto-fires, because its §1a gate refuses any PR that isn't already merged |
| `/flow:retro` | (Post-merge) the "merged — safe to archive?" close-out for one PR or a **group** (no argument = everything merged since the last retro): queue-safe merge confirm → **calls `/flow:land` once** → merge-gate feedback synthesis (user-scope) → per-PR branch cleanup → one archive-safety verdict. Type it, or ask for a retro — it never merges and refuses anything unmerged |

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

That's the loop. Plan first, ship last, never merge.
