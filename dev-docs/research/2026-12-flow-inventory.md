# Flow inventory — keep, compose or delete

**Date:** 2026-12-22
**Status:** decision doc for Phases 1–7 of the [model-era refresh](../handoffs/2026-12-22-model-era-workflow-refresh.md). Point-in-time.
**Mode:** spike. No plugin code changed.
**Companion:** [profiles and portability](2026-12-profiles-and-portability.md), which defines *pass*, *record* and *profile*.

## Answer

**Flow can lose about a third to a half of its shipped code.** The parts worth keeping are the two approvals, the
reviewers nobody else provides, judging the result against the plan, and picking work up on another machine.

| | Now | After Phase 6 |
|---|---|---|
| Shipped lines (non-eval files under `plugins/flow/`) | 38,022 | **24,000 or fewer** (target) |
| Skills | 28 | 19 |
| Agents | 10 | 6 |
| Settings | 41 | 9 |

**Target: at least 14,000 fewer lines, net.** The verdicts below add up to 18,452:

| Part | Lines | How sure |
|---|---|---|
| 41 files removed whole | −10,708 | firm once the verdict stands |
| Files rewritten smaller, including `/flow:ship` | −8,534 | estimates |
| New code | +790 | estimates |

The target counts only about half of the rewrite savings, because those are estimates. If Ben keeps lesson harvest and the visual-history page
(questions 1 and 2), it drops by 1,839. Net by phase: 1: 472 · 2: 2,705 · 3: 3,980 · 4: 819 · 5: 5,066 · 6: 5,410.

**Verdicts:** 63 files keep, 5 compose, 37 delete. "Later" means a follow-up PR after the program, not counted above.

## 1. Two findings that change the program

**The version number can go, so Phase 1 shrinks.** Claude Code uses the git commit as the version when a plugin
declares none. *Measured* in a throwaway marketplace: without a version, every commit was picked up as an update. With one,
a content change was not ("already at the latest version (1.0.0)"). Removing it from a pinned plugin updated cleanly. So
delete `version` from `plugin.json` and both places in `marketplace.json`. One cost: any commit counts as an update, even a docs-only one.

**FB numbers can go too.** Files are already one per entry, but the number still has to be claimed, and `FB-0072` exists
twice. Name new entries by date and slug, and cite them by filename. The existing files and their roughly 4,800 citations stay as they are.

## 2. The overlaps, tested

**Reviewers.** I planted ten defects and three harmless look-alikes in a small Python app, then gave each reviewer the same branch with no hints.

| Reviewer | Found | False alarms on look-alikes | Tokens |
|---|---|---|---|
| Bundled `/code-review` (medium) | 10 of 10 | 0 | 51k, including one run on the wrong repo |
| Flow's engineer lens | 10 of 10 | 0 | 33k |
| Bundled `/security-review` | 5 of 5 in its scope | 0 | 58k |
| `/flow:security-review` | 5 of 5 in its scope | 0 | 62k |

"In scope" means the four security defects plus the expiry bug. All ten include two in files the branch never touched.

**Verdict: compose both.** *Limits:* one run each on a small, easy example, where everyone hit the ceiling. It shows the
bundled reviewers have no gross gap; it can't rank them. Phase 5's replay of flow's own fixtures decides. `/code-review` also found all five security
defects, so Phase 5 should test whether a separate security pass still adds anything.

**Memory: delete flow's copy.** Claude Code now [writes its own notes](https://code.claude.com/docs/en/memory) to the same folder that ship Step 4b and
`tools/memory/` manage. In Conductor cloud, that folder disappears with the machine, so neither version lasts. The committed feedback docs are what
survives, and they stay.

**Thread reporting: nothing to delete.** The plugin ships no watcher. `/flow:orchestrate` has a sweep for workers that went
quiet, and workers message the coordinator through Conductor. Native threads report back by themselves, but only inside Claude's own Projects. Keep the sweep.

**Provenance table: cut to one line.** With commits as versions, "how far behind" is one git command. That feeds Phase 4's CI check and one line in the PR.

**For Phase 4, why installs drift:**
- **A new Conductor workspace's first session runs the flow version saved in the machine image.** The repo's hook updates the
  files after that session has already loaded. This workspace's first session loaded 1.29.0 while 1.70.0 was on disk. It's the likely, unproven cause of #193 running 1.2.0.
- The fix has to run before the session starts: refresh the image, or update flow in the workspace setup script.
- Setting [`autoUpdate`](https://code.claude.com/docs/en/plugins/loading) on the marketplace helps long-lived machines only. It runs up to ten minutes after the first message.

**Also seen, shipping this PR:**
- Four skills warned that the agent they name "is not loaded" and ran a general agent with the same instructions: `/flow:audit-plan`, `/flow:critique-plan`,
  `/flow:audit-skips` and `/flow:audit-coverage`. They ask for names like `auditor`; the registered ones start with `flow:`. Phase 5 should fix the names.
- The skip audit flagged this docs-only PR because the shared plan file holds 88 "Spec-walk" blocks, all from other PRs. One plan per feature (Phase 2) ends that.

## 3. Every file

### Root, agents, docs, hooks, schema

| File | Verdict | Lines now → after | Phase | Why |
|---|---|---|---|---|
| `.claude-plugin/plugin.json` | keep | 21 → 20 | 1 | manifest; drop `version` so installs track commits |
| `DISAGREE.md` | delete | 17 → 0 | 6 | free-form log nobody drains; goes with lesson harvest |
| `agents/auditor.md` | keep | 165 (no change) | — | finds unproven claims in a plan; no bundled equivalent |
| `agents/plan-critic.md` | keep | 152 (no change) | — | finds scope and spec drift in a plan; no bundled equivalent |
| `agents/lens-experience.md` | keep | 130 (no change) | — | asks whether it's the right problem; no bundled equivalent |
| `agents/lens-push-further.md` | keep | 97 (no change) | — | craft ceiling; no bundled equivalent |
| `agents/lens-design-engineer.md` | keep | 83 (no change) | — | design-language pass |
| `agents/lens-ux-designer.md` | keep | 98 (no change) | — | experience pass |
| `agents/lens-staff-engineer.md` | compose | 105 → 0 | 5 | bundled `/code-review` (measured, §2) |
| `agents/skip-auditor.md` | delete | 32 → 0 | 5 | its two checks move into review triage |
| `agents/docs.md` | delete | 79 → 0 | 2 | its own description says optional; the main agent writes docs |
| `agents/planner.md` | delete | 94 → 0 | 2 | same; the main agent plans |
| `docs/workflow.md` | keep | 931 → 250 | 6 | long-form reference shrinks once the loop lives in one short skill |
| `hooks/default-hooks.json` | keep | 27 → 60 | 4 | becomes the Stop hook |
| `schema/flow.config.schema.json` | keep | 329 → 80 | 2 | 9 settings instead of 41 |

### Shared scripts

| File | Verdict | Lines now → after | Phase | Why |
|---|---|---|---|---|
| `lib/arg_placeholders.py` | delete | 408 → 0 | 6 | a check on flow's own skill files; move to `evals/` |
| `lib/capture_frames.py` | compose | 981 → 0 | 3 | the agent takes its own screenshot with the tool the profile names |
| `lib/dispatch_backend.py` | delete | 470 → 0 | later | command templates for one CLI; agent uses that CLI directly. Kept while this program runs on it |
| `lib/doc_patterns.py` | delete | 191 → 0 | 5 | merged into one diff-scope script |
| `lib/preview_backend.py` | compose | 324 → 0 | 3 | two commands the agent can run; the profile names the tool |
| `lib/resolve-doc-slot.sh` | keep | 161 → 250 | 2 | grows into the one doc resolver |
| `lib/rule_skills.py` | delete | 209 → 0 | 2 | checks rule skills that are being folded away |
| `lib/sensitive_paths.py` | keep | 557 (no change) | — | risk floor for gates and routing |
| `scripts/bounding_logic.py` | keep | 50 (no change) | — | used by the session reader |
| `scripts/extract_session.py` | keep | 1,077 (no change) | — | lets reviewers check claims against the session; Claude-only, so never required by the core |
| `scripts/contribution_store.py` | delete | 449 → 0 | 6 | lesson harvest (question 2) |
| `scripts/harvest_lesson.py` | delete | 418 → 0 | 6 | lesson harvest |
| `scripts/log_disagreement.py` | delete | 142 → 0 | 6 | lesson harvest |
| `scripts/sanitize_tokens.py` | delete | 146 → 0 | 6 | lesson harvest |
| `scripts/flow_scratch.py` | keep | 184 (no change) | — | safe scratch directory |
| `tools/memory/.gitignore` | delete | 2 → 0 | 6 | goes with check.mjs |
| `tools/memory/check.mjs` | delete | 296 → 0 | 6 | native auto memory plus the feedback docs (§2) |

### Skills and their scripts

| File | Verdict | Lines now → after | Phase | Why |
|---|---|---|---|---|
| `skills/accessibility-review/SKILL.md` | keep | 260 → 110 | 5 | no bundled equivalent; loses its copied diff plumbing |
| `skills/audit-completion/SKILL.md` | keep | 27 (no change) | — | 27 lines |
| `skills/audit-coverage/SKILL.md` | keep | 745 → 250 | 5 | behaviour nobody declared; no bundled equivalent. Reads the diff itself |
| `skills/audit-coverage/lib/change-inventory.py` | keep | 533 (no change) | — | measured recall gain (FB-0115) |
| `skills/audit-coverage/lib/evidence-budget.py` | delete | 199 → 0 | 5 | only needed because the diff is pasted in |
| `skills/audit-plan/SKILL.md` | keep | 63 (no change) | — | thin wrapper; fold into review-brief later |
| `skills/audit-skips/SKILL.md` | delete | 507 → 0 | 5 | "no evidence for this commit = unknown" becomes a rule of the record |
| `skills/audit-skips/lib/skip-audit-checks.py` | delete | 853 → 0 | 5 | its two checks move into triage |
| `skills/autoplan/SKILL.md` | keep | 233 (no change) | — | plan after an approved prototype |
| `skills/autoplan/lib/gate.py` | keep | 1,005 → 250 | later | becomes one plan row; follow-up PR |
| `skills/contribute/SKILL.md` | delete | 205 → 0 | 6 | lesson harvest |
| `skills/critique-plan/SKILL.md` | keep | 125 (no change) | — | fold into review-brief later |
| `skills/critique-plan/lib/walk-pin-lint.py` | keep | 213 (no change) | — | catches criteria that prove nothing |
| `skills/doctor/SKILL.md` | keep | 1,176 → 400 | 2 | becomes setup by conversation plus a short health check |
| `skills/doctor/lib/skill-composition-lint.py` | delete | 211 → 0 | 2 | a check on flow's own skill files; move to `evals/` |
| `skills/doctor/lib/slot_count_scan.py` | delete | 179 → 0 | 2 | counts slots in flow's own docs |
| `skills/documentation/SKILL.md` | keep | 77 (no change) | — | entry formats for the personal profile |
| `skills/exploration/SKILL.md` | delete | 41 → 0 | 6 | a reminder to read one roadmap section |
| `skills/gate/SKILL.md` | keep | 161 (no change) | — | Phase 7 needs it |
| `skills/gate/lib/gate-classify.py` | keep | 577 (no change) | — | Phase 7 needs it |
| `skills/general/SKILL.md` | delete | 66 → 0 | 2 | folded into the one-page loop skill |
| `skills/handoff/SKILL.md` | delete | 138 → 0 | 3 | feature records plus `/flow:orchestrate` boot already rebuild a seat |
| `skills/handoff/lib/brief-check.py` | delete | 188 → 0 | 3 | goes with it; "reachable from another machine" becomes a record rule |
| `skills/land/SKILL.md` | delete | 480 → 0 | 2 | exists to fix status copied into shared docs; records end the copying |
| `skills/land/lib/land-helpers.py` | delete | 107 → 0 | 2 | goes with it |
| `skills/log-disagreement/SKILL.md` | delete | 48 → 0 | 6 | lesson harvest |
| `skills/orchestrate/SKILL.md` | keep | 398 → 350 | 3 | one coordinator; status digest reads the records |
| `skills/plan-discipline/SKILL.md` | keep | 111 (no change) | — | the plan template |
| `skills/prototype/SKILL.md` | keep | 304 (no change) | — | gate 1 for UI work |
| `skills/prototype/lib/prototype-gate.py` | keep | 1,023 → 300 | later | approval moves to the record; follow-up PR |
| `skills/retro/SKILL.md` | keep | 632 → 300 | 2 | close-out without the land step |
| `skills/retro/lib/merge-status.py` | keep | 536 (no change) | — | merge-queue-safe "did it merge" |
| `skills/review-brief/SKILL.md` | keep | 234 (no change) | — | the plan step's reviewer |
| `skills/security-review/SKILL.md` | compose | 219 → 0 | 5 | bundled `/security-review` (measured, §2) |
| `skills/ship-spike/SKILL.md` | delete | 772 → 0 | 6 | becomes a mode of ship |
| `skills/ship/SKILL.md` | keep | 2,237 → 600 | 6 | the program's own limit |
| `skills/ship/lib/artifact-handoff.py` | keep | 1,437 → 250 | 3 | before/after images in the PR; most of it words around unreachable files |
| `skills/ship/lib/ci-gate.sh` | keep | 135 (no change) | — | pending is not passing |
| `skills/ship/lib/insert-visual-history.py` | delete | 302 → 0 | 3 | images sit with the record instead (question 1) |
| `skills/ship/lib/visual-history-skeleton.html` | delete | 112 → 0 | 3 | goes with it |
| `skills/ship/lib/manifest-triage.py` | keep | 1,522 → 400 | 5 | becomes the one triage over pass rows |
| `skills/ship/lib/manifest_contract.py` | delete | 174 → 0 | 5 | folded into triage |
| `skills/ship/lib/md_safe.py` | keep | 99 (no change) | — | escaping for text flow didn't write |
| `skills/ship/lib/plugin-provenance.py` | keep | 1,122 → 150 | 4 | one line and a staleness check instead of four rows |
| `skills/ship/lib/pr-coherence.py` | keep | 390 → 200 | 3 | body matches draft state |
| `skills/ship/lib/render-test-plan.py` | keep | 534 → 150 | 3 | prints the verify rows |
| `skills/ship/lib/rigor-marker.py` | delete | 283 → 0 | 5 | each row already names the commit it covers |
| `skills/ship/lib/serve-preview.sh` | compose | 126 → 0 | 3 | goes with preview_backend |
| `skills/ship/lib/ship-readiness.py` | keep | 848 → 300 | 6 | reads rows instead of re-deriving them |
| `skills/ship/lib/status-docs.py` | delete | 252 → 0 | 1 | syncs status copied into docs; the copies go |
| `skills/ship/lib/status-surface-scan.py` | delete | 273 → 0 | 1 | finds more places to copy it to |
| `skills/ship/lib/verify-pr-body.sh` | keep | 170 (no change) | — | proves a PR edit took |
| `skills/spawn/SKILL.md` | keep | 276 → 330 | 1 | gains the worker cap and overlap check |
| `skills/staff-review/SKILL.md` | keep | 299 → 300 | 5 | becomes the one review step |
| `skills/verify-build/SKILL.md` | keep | 567 (no change) | — | already wraps bundled `/verify`; adds judging against the plan |
| `skills/verify-build/lib/adversarial.md` | keep | 215 (no change) | — | judge instructions |
| `skills/verify-build/lib/annotation-layer.html` | keep | 1,171 (no change) | — | click-to-comment on a prototype |
| `skills/verify-build/lib/criterion-specificity.py` | keep | 209 (no change) | — | catches vague criteria |
| `skills/verify-build/lib/diff_scope.py` | keep | 239 → 300 | 5 | absorbs four overlapping path classifiers |
| `skills/verify-build/lib/extract-criteria.py` | keep | 92 (no change) | — | reads "Done means" lines |
| `skills/verify-build/lib/extract-visual-states.py` | keep | 126 (no change) | — | reads the visual ones |
| `skills/verify-build/lib/file_patterns.py` | delete | 149 → 0 | 5 | merged into diff_scope |
| `skills/verify-build/lib/findings-example.json` | keep | 165 (no change) | — | example for the judge |
| `skills/verify-build/lib/findings-schema.json` | keep | 269 (no change) | — | the judge's output shape |
| `skills/verify-build/lib/frame-integrity-checklist.md` | keep | 133 (no change) | — | judge instructions |
| `skills/verify-build/lib/not-tested-checklist.md` | keep | 84 (no change) | — | judge instructions |
| `skills/verify-build/lib/render-report.py` | keep | 532 (no change) | — | the walkthrough page |
| `skills/verify-build/lib/rubric.md` | keep | 325 (no change) | — | judge instructions |
| `skills/verify-build/lib/spike-rubric.md` | keep | 138 (no change) | — | judge instructions |
| `skills/verify-build/lib/toolchain.py` | keep | 205 (no change) | — | "no toolchain" is checked, not claimed |
| `skills/verify-build/lib/visual-significance.py` | delete | 799 → 0 | 5 | merged into diff_scope |
| `skills/verify-build/lib/walk_extract.py` | keep | 810 (no change) | — | plan parser |
| `skills/workflow-help/SKILL.md` | delete | 132 → 0 | 2 | the one-page loop skill answers it |

## 4. Every setting

Nine remain: `docs`, `check`, `passes`, `design`, `tools`, `uiFilePatterns`, `behaviorBearingDocPatterns`, `sensitivePaths`, `dispatchBackend`.

| Setting today | Verdict | Why |
|---|---|---|
| `planPath` · `historyPath` · `feedbackPath` · `roadmapPath` · `specPath` · `changelogPath` | keep, as `docs` | one place for docs, with standard names inside it |
| `preflightCmd` · `typecheckCmd` | keep, as `check` | one command that says whether the repo is healthy |
| `reviewLenses` · `platform` · `verifyEnabled` | keep, as `passes` | all three switch passes on or off |
| `designLanguagePath` | keep, as `design` | a path or a link |
| `uiFilePatterns` | keep | routes the UI passes |
| `behaviorBearingDocPatterns` | keep | flow's own prompts are docs that carry behavior |
| `sensitivePaths` | keep | risk floor |
| `dispatchBackend` | keep for now | the program runs on it; goes later |
| `previewBackend` · `captureBackend` · `chatImagePath` | compose, as `tools` | names the tool; the agent runs it |
| `uiSurface` · `visualFilePatterns` · `a11yFilePatterns` | delete | `uiFilePatterns` answers all three |
| `sourceFilePatterns` | delete | source is whatever isn't docs |
| `defaultBranch` | delete | git knows |
| `role` | delete | "prototype first" is one line in a profile |
| `referenceGlob` | delete | reviewers read `docs` |
| `branchPrefix` | delete | the host names branches |
| `memoryHardCap` | delete | goes with the memory tool |
| `verifyFindingsPath` · `verifyReportPath` | delete | scratch files need no setting |
| `verifyBudgetCalls` | delete | effort level covers it |
| `visualHistoryPath` | delete | goes with the page (question 1) |
| `statusDocs` · `statusSurfaceCandidates` | delete | status stops being copied into docs |
| `rustWorkspaceDir` | delete | only the health check reads it |
| `flowRepoPath` · `contributionsQueuePath` · `lastHarvestedPath` · `contributionThreshold` | delete | lesson harvest (question 2) |
| `postMergeWaitSeconds` · `ciWaitSeconds` | delete | constants |

## 5. What Phase 1/2 builds

**Phase 1, mostly deletion:**
1. Remove the plugin version. Name release notes by date.
2. Stop numbering feedback entries.
3. Drop the roadmap's per-PR headline and the two scripts that copy status between docs.
4. Add a CI check that fails when a PR deletes a changelog, history or feedback file without saying so.
5. Add the three-worker cap and the overlap check to `/flow:spawn`.

**No `renumber` command and no duplicate-number check.** With the numbers gone, nothing is left for them to fix. The first
two "done" lines of Phase 1 become: two PRs from the same `main`, merged in either order, need no hand edit.
Until Phase 4 replaces it, `plugin-provenance.py` must read commits instead of version numbers.

**Phase 2** builds the loop skill, the feature record and the profile, described in the [companion doc](2026-12-profiles-and-portability.md). `/flow:land` goes
in the same PR, because the record leaves it nothing to reconcile. Phase 4's CI rules and Phase 7 should drop their `docs: land` exception with it.

**Deleting scripts also deletes their evals.** That isn't in the numbers above.

**Questions for Ben** (each one word):

| # | Question | Recommend | Confidence |
|---|---|---|---|
| 1 | Drop the visual-history page and keep pictures beside each feature instead? | yes | LOW |
| 2 | Delete lesson harvest (`/flow:contribute` and its scripts)? | yes | LOW |

**1:** GitHub shows the page as source code, not as a page, and flow's own copy has not been touched since the commit that added it. But Ben asked for this page after an earlier "skip it" recommendation (FB-0042), so this would reverse his call.
**2:** It produced five PRs (#74, #82, #89, #119, #125). Later lessons were collected by hand because the harvest step hadn't run (#154), and a lesson can simply be
written as a feedback entry. But Ben asked for the loop (FB-0059).
