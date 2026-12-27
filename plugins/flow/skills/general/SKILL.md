---
name: general
description: >-
  Flow's workflow discipline: plan-before-code, the single pre-execution gate, confidence verdicts, scope discipline, and the guardrails for cost, permanence, and risk. Use before writing or editing a plan, before committing, before opening a PR, and when new scope appears mid-task.
when_to_use: >-
  Also load when a change touches cost, irreversibility, or security, or when unsure which step of the flow loop applies.
user-invocable: false
---

# General Rules (flow plugin)

These apply to all work in any flow-using project, and are most useful at the junctures named in this skill's `description`: opening a non-trivial request, writing or editing a plan, committing, opening a PR, absorbing new scope, and deciding whether to stop and ask. They reinforce the workflow defined in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` — they don't replace it. If a rule here contradicts `workflow.md`, `workflow.md` wins (and the contradiction is itself a bug to fix in the plugin).

Doc-path references in this rule resolve via `flow.config.json` slots with built-in defaults (`dev-docs/<name>.md` for flow's own repo; consumer projects typically `core-docs/<name>.md`).

**Relationship to `.claude/rules/general.md` (this repo's own dev-side meta-rule, FB-0085 / Phase 00 / 00c):** § Scope discipline, § Decision tracking, and § Autonomous work guardrails below are intentionally mirrored there — edit both together or note why the occurrence diverges. The rest of each file is deliberately different (this file stays project-agnostic; the dev-side file carries flow-repo-specific FB-0010/dogfooding content that would violate this file's quality bar if shipped here).

## Workflow discipline

- **Plan before code.** Every non-trivial request gets a plan in its branch's feature record (`${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py path` says where) with the **required fields from `${CLAUDE_PLUGIN_ROOT}/skills/plan-discipline/SKILL.md`**: mode, goal, scope (in/out), spec-walk checkboxes, confidence verdict per load-bearing assumption, risks, files touched. **Wait for the pre-execution gate your path declares.** On the classic path that is user approval of the plan. On D1's prototype-first path (`/flow:prototype`, UI-surface work) the human already approved the **prototype** — the technical plan that follows is machine-reviewed and does **not** get a second human gate; exactly one pre-execution gate, never two. The exception is `mode: tiny` (a 1–3 line bug fix the user explicitly asked you to "just do") which skips spec-walk + confidence verdict but still gets a one-line plan.
- **Confidence verdicts gate the plan.** Every load-bearing assumption gets HIGH/MEDIUM/LOW per `plan-discipline`. **LOW = automatic gate** — the plan can't proceed until the assumption is settled. If work can settle it, do the work and write down what you found; if only the user can, ask them and wait for an explicit answer. `/flow:critique-plan` is advisory; the workflow's enforcement is this gate.
- **Preflight is a required step, not a tool.** Mechanical gates (the project's `tools/preflight/check.mjs` if present + typecheck via `flow.config.json.typecheckCmd` + build + test + project invariants) must be green before `/simplify` runs. Both `spike` and `tiny` modes still run preflight.
- **Run `/simplify` (bundled with Claude Code) after commit, before `/flow:review`.** Code-quality pass (reuse, clarity, efficiency) lands first so the review can look for what is wrong instead of "this could be shorter." Both are part of the standard loop — not optional, not just for "big" changes. **Spike mode skips `/simplify`**, and `/flow:review` leaves out its read for bugs (the code is disposable; nothing else about it is).
- **The PR opens at `/flow:ship`, not before.** Mid-pipeline PRs create half-done state and force the PR body to lie about completed reviews / doc synthesis. See `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Why the PR opens here, not earlier" for the full rationale.
- **Carry the work to the deliverable the person asked for.** When that is a pull request and the plan or prototype is approved, run `/flow:ship` yourself once the build is done and tested; nobody has to say "ship it". Only the five things on the loop page (`${CLAUDE_PLUGIN_ROOT}/skills/flow/SKILL.md` § 5) stop you. For any other doubt, take the option you would recommend and write the decision and reason in the record.
- **`/flow:ship` owns narrative doc updates** (history, release note, spec, feedback). Don't update them piecemeal during execution. The carve-outs: **mechanical contract artifacts** (a component manifest, a generation log, a pattern log — anything that's tracked state, not narrative) update inline with the change; the feature record, which you update whenever a step ends, a question opens or you decide something, so another agent can pick the work up.
- **During a session, track corrections in your head (or scratchpad).** `/flow:ship` will surface them and write the feedback-doc entry as part of synthesis. Don't update the feedback doc mid-conversation.
- **Agent self-feedback is captured at `/flow:ship`**, not earlier. Memory entries (`~/.claude/projects/.../memory/feedback_*.md`) must clear the guardrails in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Continuous improvement" — especially the source-diversity bar (evidence from 2-of-3 sources). Single-source findings don't earn an entry.
- **Read before writing.** At session start: this branch's feature record, from its `Next` line. Before UI work: also the feedback doc and the design-language doc (if the project has one). Before any plan: also the spec doc.
- **Never merge by hand.** `gh pr merge` is not a Claude action. Flow's own script does it: `/flow:ship` for what clears its bar, where the owner lets it, and `ship.py merge <number>` when the person typed "merge <number>".

## Mode flags

Every plan declares one of three modes:

- **`feature`** (default) — full 11-step loop in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`.
- **`spike`** — exploratory PR that answers a question, not a feature ship. Skips `/simplify`. `/flow:ship` reads the mode from the record: preflight and `/flow:review` still run, without the read for bugs, and the history entry is the deliverable. See `workflow.md` § "Spike mode" for the abuse-prevention guards.
- **`tiny`** — 1–3 line fix the user said "just do." Skips spec-walk, confidence verdict and `/simplify`. `/flow:review` still runs: the diff picks its lenses, and a small UI change gets the design one. Rarely the right call; bias toward the full loop.

## Scope discipline

- Do what was asked. Don't refactor adjacent code, add unrequested features, or "improve" things that work.
- No dead code, commented-out code, unused imports, or placeholder files.
- If something isn't needed yet, don't create it.
- **New scope discovered mid-execution: surface to the user, don't silently absorb.** Update the plan with a fresh confidence verdict for the new assumption, get approval, then continue. This is the implicit human gate during Execute (workflow.md step 3).
- **An orphaned rule earns its place on its own merits, not on homelessness.** When a doc section retires and leaves behind a rule nothing else covers, the test before adopting it into a skill is: *would you add this line to this skill if the doc it came from still existed?* If yes, add it. If no, it is being carried because it has nowhere else to go — and a skill that accumulates every retiring doc's orphans grows monotonically, one well-intentioned rescue at a time.

## Decision tracking

- When a change involves a non-trivial decision (a reasonable alternative existed), note the tradeoff so `/flow:ship` can capture it in the history doc. A one-line scratch note is fine; `/flow:ship` will write the formal entry.
- "What" goes in the code change itself. "Why" goes in the history doc at ship time.
- Tradeoffs are the most valuable part of the history doc — they're what future sessions need to avoid re-litigating.

## Autonomous work guardrails

This workflow is **hybrid managed autonomy** — human-gated at the **pre-execution gate** (step 2: plan approval, or prototype approval on D1's prototype-first path) and Merge (step 11), with autonomy-friendly primitives between. Even inside the autonomous portion, always confirm with the user before proceeding if the action involves:

1. **Cost exposure** — API calls that could hit rate limits or incur charges, adding paid services.
2. **Permanence** — irreversible changes (deleting data models, breaking migration paths, force pushes, `rm -rf`).
3. **Risk** — security-sensitive changes, privacy implications, anything where a reasonable person might disagree.

Bug fixes, spec compliance, reliability work, and polish can proceed autonomously inside the workflow (still requires a plan + user approval at step 2).

## When this file goes stale

If you notice this file contradicts the project's CLAUDE.md or `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`, **flag it** to the user. A stale rule file actively misleads every future session. The fix is a plugin-side PR; the cost of leaving it is every PR after.
