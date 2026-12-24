# dev-docs — index

Flow's own development tracking. **Not shipped** — none of this is part of the plugin (see `CLAUDE.md` § Repository Layout for the three-surface boundary).

This file exists because point-in-time docs get buried by default: `CLAUDE.md`'s Core Documents table listed only the five living docs, so `research/` and `handoffs/` were invisible to any agent orienting from it. **Every new doc under `research/` or `handoffs/` must be added here in the same PR that creates it** — see § Rules below.

---

## Living docs — always current, read before acting

| Doc | Purpose |
|---|---|
| [`plan/`](plan/) | **Feature records, one per branch:** the plan, approvals, results, decisions, and what happens next. `python3 plugins/flow/skills/flow/lib/record.py list` shows what is in flight |
| [`plan.md`](plan.md) | Archive of plans up to December 2026. Nothing reads it |
| [`roadmap.md`](roadmap.md) | Now / Next / Later / § Exploration |
| [`history/`](history/) | Per-PR decision log — what, why, tradeoffs. **One file per entry** (`YYYY-MM-DD-<slug>.md`), v1.40.0. `ls -r` for newest-first; there is no rollup and no index by design — `ls` is the index |
| [`feedback/`](feedback/) | Synthesized user corrections. **One file per entry** (`YYYY-MM-DD-<slug>.md`), cited by filename. Entries up to `FB-0148` keep their numbered names |
| [`../changelog/`](../changelog/) | Consumer-facing release notes. **One file per release note** (`YYYY-MM-DD-<slug>.md`); up to v1.70.0 they are named by version. Root `CHANGELOG.md` points here |
| [`spec.md`](spec.md) | Plugin scope. ⚠️ **Known stale** — still describes the audit-only scope; broadening to full flow identity is a queued hygiene PR |
| [`workflow.md`](workflow.md) | Flow-internal dev workflow (≠ the shipped `plugins/flow/docs/workflow.md`) |
| [`design-language.md`](design-language.md) | Visual/interaction rules for the browser UI flow ships (annotation overlay, verify-build report). `uiSurface` flipped to `true` in v1.24.0 |
| [`design-language-migration-brief.md`](design-language-migration-brief.md) | Portable prompt: paste into an agent session in any existing repo to audit its design-language doc against the five shape rules from `research/2026-09-design-md-investigation.md`. Not shipped — copy it out by hand. Sibling of `template/base/core-docs/design-language.md` (scaffold for *new* repos); wording must stay in sync (FB-0099) |

## Research — point-in-time findings, not living docs

Each is accurate as of its date and is **not** maintained afterward. Read the Status line before trusting one.

| Doc | Date | Status |
|---|---|---|
| [`research/2026-12-flow-inventory.md`](research/2026-12-flow-inventory.md) | 2026-12-22 | **DECISION DOC, model-era refresh Phase 0a.** Keep / compose / delete for every shipped file and setting, with the reduction target (38.0k lines to 24k or fewer). Measured: bundled reviewers vs flow's own; plugins update without a version number, so Phase 1 needs no `renumber`. Two questions open for Ben |
| [`research/2026-12-profiles-and-portability.md`](research/2026-12-profiles-and-portability.md) | 2026-12-22 | **DECISION DOC, model-era refresh Phase 0b.** One company profile page, no fork: steps made of passes, the row contract, the feature record that lets agents hand over mid-feature, and what works on Devin. Loop page tested on agents without plugins; Devin, Figma, Paper and Notion are from vendor docs only. Two questions open for Ben |
| [`research/2026-10-efficiency-audit.md`](research/2026-10-efficiency-audit.md) | 2026-10-04 | **Resolved — measured.** Token-efficiency audit across every flow Conductor workspace since 2026-09-06 (Ben: "we're hitting limits pretty quickly... make sure we are being productive"). Total measured spend ≈$1,900, ~76% in 5 workspaces; model routing held up on every dispatch checked, no under-routed rework found. The orchestrator's own 134 idle-hours after a rate-limit rejection turn out NOT to be confirmed limit-blocked work (every one resolves on a content-free "continue" from Ben, nothing shown queued) — the directly-confirmed waste is worker-side: 10 events this week where a worker's window reset but nobody re-pinged it for ~10 more hours. CV1's fix cost $582 across a defeated-then-escalated retry. The S0 probe suite's subagent-vs-workspace call splits by arm: arms needing a distinct installed plugin version (`c2`/`c-old`/`c-v1`) genuinely needed their own workspace; arms that didn't (`a`/`b`/`d`/`c`, 60 of 95 sessions $0) didn't. 6 ranked recommendations incl. one framed as Ben's cost decision, nothing decided or built |
| [`research/2026-10-agentic-graphs.md`](research/2026-10-agentic-graphs.md) | 2026-10-04 | **RESOLVED: NO wholesale adoption.** Maps flow's 11-step loop, orchestrator/spawn suite, and fresh-context reviewer fan-outs against Anthropic/OpenAI/LangGraph/Google ADK/Microsoft/arXiv sources on agentic graphs. Finds flow already implements all five of Anthropic's workflow patterns plus a hand-rolled checkpoint/resume primitive, without a graph library; recommends against adopting one (substrate mismatch — workers are separate cloud sandboxes, not in-process coroutines; git already is the checkpoint store) and recommends two small deterministic-checker follow-ups instead (Step 8 ship-readiness predicate, Step 8→9 resume marker) plus one hand-drawn diagram |
| [`research/2026-10-mobile-workflow.md`](research/2026-10-mobile-workflow.md) | 2026-10-04 | **LIVING SURVEY, findings-only.** Per-gate Mac-app-vs-iOS-app split for reviewing prototypes/walkthroughs and reading chat on a phone (Ben, 2026-10-03). Measured: gate 1's prototype and the merge gate's verify-build walkthrough both hand the human a local/`file://` path unreachable from iOS (the merge-gate one is a bare path, unreachable from *any* client, not just mobile); the committed `visual-history.html` is durable but GitHub won't render committed `.html` either. **2026-10-04: a live iPhone test kit answered 3 of 5 open questions** — a `conductor preview set` URL works tapped in chat (needs UTF-8 charset, measured mojibake without it); `file://`/filesystem paths are inert when code-formatted; a `.context/`-sourced screenshot renders inline in chat with no server — now the cheapest ranked option. 2 questions (direct-Safari-paste, long PR table on iOS) remain open |
| [`research/2026-09-16-d1-auto-plan-quality-spike.md`](research/2026-09-16-d1-auto-plan-quality-spike.md) | 2026-09-16 | **D1 §9.3 spike, resolved: MIXED.** Auto-wrote a technical plan against a real approved prototype (the handoff's own "reference case"); 0/13 criteria vacuous but 10 real behaviors undeclared — a clean vacuity score and a hollow coverage score, on the same plan. The 3-reviewer pre-execution plan gate (`auditor`+`plan-critic`+push-further) caught only 1 of the 2 independently-found gap classes; `/flow:audit-coverage`'s judgment (fed the prototype's source instead of a diff) caught the rest. Recommends feeding `audit-coverage` an alternate non-diff input mode rather than building a new reviewer; decision routed to Ben. Sibling evidence files (`design-brief.md`, `auto-plan.md`) committed alongside |
| [`research/2026-09-agents-md-vs-skills.md`](research/2026-09-agents-md-vs-skills.md) | 2026-09 | **Packaging: change nothing. Loading: one live bug.** Tests the "passive AGENTS.md beats skills" claim that `research/2026-09-design-md-investigation.md` §2.3 surfaced — Vercel's own results figure (n=11, one run) contradicts its tables; SkillsBench (9,396 trajectories) runs the other way. **E1 measured that `paths:` on a SKILL.md never activates → flow's 4 rule-skills have not loaded for any consumer since v1.33.0.** Also: `exploration`'s globs miss 3 of 4 consumer repos; AB's always-loaded inventory over-counts ~3× (live bug in merged #136) |
| [`research/2026-09-design-md-investigation.md`](research/2026-09-design-md-investigation.md) | 2026-09 | Vercel's `design.md` / `product-design` trilogy + a survey of agentic *design-quality* guidance in public, with first-hand drift checks across the 4 consumer repos. **Recommends building almost nothing** — 3 plumbing fixes, 1 doc template, 1 cheap ablation; explicit NO to 6 things. Routes to § Next + § Exploration |
| [`research/service-agnostic-2026-07.md`](research/service-agnostic-2026-07.md) | 2026-07 | ⚠️ **Partially superseded** — field survey (standards, prior art, 13-host landscape). For execution decisions the roadmap below is authoritative |
| [`research/2026-08-14-long-running-loops.md`](research/2026-08-14-long-running-loops.md) | 2026-08 | **Prototype-gated, not committed work** — successive-PR autonomous loops, a decision corpus, divergent-variation landscapes. Feeds a `roadmap.md` § Exploration entry |
| [`research/anthropic-canon-alignment-2026-08.md`](research/anthropic-canon-alignment-2026-08.md) | 2026-08 | Alignment check vs Anthropic's first-party agent canon. **Elevated M (model routing) + AB (attention budget) to top priority** in `roadmap.md` § Now |
| [`research/ai-workflow-landscape-2026-07.md`](research/ai-workflow-landscape-2026-07.md) | 2026-07 | Competitive benchmark vs Flow; fed the roadmap's § ▶ Active program sequence. ⚠️ Its own header flags throttled provenance — the `/deep-research` fan-out was cut off mid-run |
| [`research/voice-annotation-pipeline-2026-07.md`](research/voice-annotation-pipeline-2026-07.md) | 2026-07 | ⏸️ **PARKED — DO NOT BUILD.** macOS dictation solves it with zero code. Retained for *why Web Speech can never work here* |
| [`research/jq-absence-handling-2026-06.md`](research/jq-absence-handling-2026-06.md) | 2026-06 | Surfaces the shape of silent degradation when `jq` is absent across 16 skills. **No fix shipped** |
| [`research/agent-orchestration-2026-05.md`](research/agent-orchestration-2026-05.md) | 2026-05 | Field survey of multi-agent patterns; informed the loop's gate design |
| [`research/dynamic-workflows-2026-05.md`](research/dynamic-workflows-2026-05.md) | 2026-05 | Reviewer-refutation spike (empirical layer) |
| [`research/dynamic-workflows-alignment-2026-06.md`](research/dynamic-workflows-alignment-2026-06.md) | 2026-06 | Architecture-alignment layer; companion to the above |
| [`research/visual-verification-blueprint-2026-06.md`](research/visual-verification-blueprint-2026-06.md) | 2026-06 | **Largely implemented** — the V2/V3 Deliverable-quality track shipped across v1.6.0–v1.8.1 |

### Also: `dev-docs/contributions-rescue/` (temporary)

Three lesson-contribution queue records rescued from an ephemeral cloud workspace on 2026-09-04, before the FB-0102 flush mechanism existed. **Expected to be deleted** once they are drained or dismissed by `/flow:contribute` — see that directory's README for the deletion criterion. Nothing should be taught to read from it.

### Also: repo-root `research/`

A **second** research location exists outside `dev-docs/`, added by #104. It is deliberately quarantined (exploratory notes not being pursued, kept greppable without touching any tracked surface), so it is not governed by the Rules below — but it is listed here so it is findable rather than buried.

| Doc | Status |
|---|---|
| [`research/2026-08-14-cloud-ios-simulator-limrun.md`](../research/2026-08-14-cloud-ios-simulator-limrun.md) | ⏸️ **Parked** — cloud iOS simulators (Limrun + alternatives) for agent workflows. Not being pursued |
| [`research/2026-08-23-flow-cloud-workflow-plan.md`](../research/2026-08-23-flow-cloud-workflow-plan.md) | ⭐ **CANONICAL cloud-workflow plan** — consolidates the 08-22 research + the Trio tiered cloud/local plan; one pipeline with environment-keyed placement, PR+label verify queue, the `toolchain` manifest kind as keystone. Where docs disagree, this one wins |
| [`research/orchestrator-field-manual.md`](../research/orchestrator-field-manual.md) | **LIVING — operational companion to the canonical plan** — the five measurement traps that each produced a confident wrong answer, the standing resolve-vs-escalate calls, and the presentation rules the human has stated directly. Exists because every item was previously held as a *sandbox-local* memory file and passed forward only in the transient succession brief, which §4.9's disposability invariant cannot survive. Carries a per-row deletion criterion |
| [`research/2026-08-22-conductor-orchestration.md`](../research/2026-08-22-conductor-orchestration.md) | 🟡 **Partially superseded** — §2 facts + cost model remain authoritative (cited as `[F#]` by the canonical plan); §8 design + §10.1 ledger superseded by the 08-23 plan |

## Handoffs — per-PR execution plans

| Doc | Status |
|---|---|
| [`handoffs/session-efficiency-program.md`](handoffs/session-efficiency-program.md) | 2026-09 | **IN FLIGHT — Phase 1 shipped (#151), Phase 2 half-done (model routing landed via #157's `/flow:spawn`; dispatch-not-implement still open), Phase 3 not started, Phase 4 gated.** Adhering to Anthropic's session-value guidance: fix the harness-weight audit so the numbers are reproducible, codify orchestrator dispatch-not-implement, extract `doctor`'s 67% `sh`-fenced shell to `lib/*.sh` (+ the two evals that index those fences). Whether `/flow:ship`'s ~40K tokens move into a subagent is an open call, recommended NOT YET |
| [`handoffs/d1-prototype-first-gate.md`](handoffs/d1-prototype-first-gate.md) | ✅ **COMPLETE — all four phases shipped** (0/1 at v1.31.0–v1.35.0, 2 at v1.48.0, 3 at v1.54.0). Moved the human's first gate from the plan to a prototype, then replaced the plan gate with a machine one (Designer-signal track D1; FB-0081). Both gating assumptions resolved: §9.4 by human decision 2026-09-16, §9.3 by the #153 spike (**MIXED** — which is what split the machine gate into a deterministic arm and a never-passes-on-silence arm). Follow-ups live on the roadmap as D1a–D1f, not here |
| [`handoffs/service-agnostic-roadmap-2026-07.md`](handoffs/service-agnostic-roadmap-2026-07.md) | 🟢 **ACTIVE — not started.** Codex + Cursor support from one source tree. **Contains Phase 00, a confirmed live bug** (plugin `rules/` and default hooks never load). Self-contained; §0 is a cold-start reading order |
| [`handoffs/active-program-2026-07-08.md`](handoffs/active-program-2026-07-08.md) | 🟡 **PRESERVED, NOT APPLIED** — a roadmap section that never reached main, recovered verbatim before its worktree was archived. Re-integrating is a judgment call: the roadmap moved v1.19.0 → v1.27.0 since |
| [`handoffs/notion-generated-surface.md`](handoffs/notion-generated-surface.md) | 🅿️ **PARKED 2026-09-30 by Ben — not abandoned, out of scope until the program's stopping point.** A generated, read-only Notion mirror of flow's project state. Plan-complete, stopped at the plan gate with 4 open calls unresolved (case-study cadence, secret-hook hardening, narrative fidelity, offline-only verification). Zero implementation exists on `main`; the full never-executed work is on `conductor/notion-read-only-generated-surface` (head `6b7d29a`) |
| [`handoffs/pr-q-verify-build-plan.md`](handoffs/pr-q-verify-build-plan.md) | ⚪ **SHIPPED** — `/flow:verify-build`, v1.3.0 (#26). Historical record; its "Phase 3 in progress" status line is stale |
| [`handoffs/pr2-flow-plan.md`](handoffs/pr2-flow-plan.md) | ⚪ **SHIPPED** — the workflow-skills extraction. Historical record; status line is stale |
| [`handoffs/md-manager-pr4-6-spec.md`](handoffs/md-manager-pr4-6-spec.md) | ⚪ **FOREIGN REPO** — spec for md-manager PRs 4–6, not flow. Kept for cross-repo context |
| [`handoffs/2026-10-01-cv1-followup-dispatch.md`](handoffs/2026-10-01-cv1-followup-dispatch.md) | ⚪ **SHIPPED** — merged as #174 (v1.56.0). Historical record; its internal "Status: ACTIVE" line is stale |
| [`handoffs/2026-10-03-mobile-options-1-3-dispatch.md`](handoffs/2026-10-03-mobile-options-1-3-dispatch.md) | ⚪ **SHIPPED** — PR A merged as #186, PR B merged as #180. Historical record; its internal "Status: ACTIVE" line and unchecked Done-means boxes are stale |
| [`handoffs/2026-10-03-mobile-option-4-touch-annotation-layer.md`](handoffs/2026-10-03-mobile-option-4-touch-annotation-layer.md) | 🅿️ **PAUSED 2026-11-06 by Ben — not abandoned.** Touch support for the gate-1 annotation layer, round 3 in review. Informal feedback given, gate 1 not approved; worker's round-4 candidate list proposed but not built. Worker workspace archived; resume by reading this doc first |
| [`handoffs/2026-12-22-model-era-workflow-refresh.md`](handoffs/2026-12-22-model-era-workflow-refresh.md) | 🟢 **ACTIVE — APPROVED 2026-12-22; Phase 0 (inventory + profiles/portability research) next.** One program: update flow for current models (Anthropic's "Rethinking Claude Code best practices"), make phone steering the main path, add a no-commit work profile, and cut flow's code (baseline ~38.0k shipped lines). Phases 0–7, reviewed twice by `/flow:review-brief` |

---

## Rules

1. **Index at creation.** A new doc under `research/` or `handoffs/` is added to the table above **in the same PR**. An unindexed point-in-time doc is a buried doc.
   **This is enforced**, not just asked: `dev-docs/check-index.py` runs as the `dev-docs index` CI job and fails the build on any unindexed or status-less doc. Run it locally with `python3 dev-docs/check-index.py`. It deliberately does **not** check that a status is *accurate* — no script can, and pretending otherwise would be the failure-open this repo keeps fixing.
2. **Every point-in-time doc carries a `Status:` line in its header** — and the status must be true *now*, not when it was written. A stale "in progress" is indistinguishable from a current one; that is the FB-0074 class.
3. **Living docs are never archived**; point-in-time docs are never edited to stay current. If a research doc's conclusion is overturned, mark it superseded inline and point at what replaced it — don't silently rewrite history.
4. **`spec.md` is the known-stale one.** Fix or retire it; don't add to it.

**Repo-root docs that are not dev-docs but matter here:** [`../CONTRIBUTING.md`](../CONTRIBUTING.md) — why checking out an untrusted branch in this repo executes it, and the measurement behind accepting that residual (FB-0107, v1.43.0).
