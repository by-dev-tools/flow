### FB-0062: A gate fires hardest on the riskiest change, and a verdict counts only with fresh, independent evidence

**Holds:** FB-0008, FB-0043, FB-0047, FB-0048, FB-0054, FB-0056, FB-0064, FB-0069
**Date:** 2026-05-25 to 2026-07-05 · **Source:** user direction, review feedback

**Rule.**
- **No failure-open on the high-risk case.** A gate that skips when inputs are missing or short-circuited is inverted. Require the output on that path and route absence to the draft manifest; never a silent pass or a hard halt.
- **Verdict without artifact is a skip.** A claimed "PASS" or "ran" counts only if its output exists and matches HEAD. Audit mechanically; keep honest skips (docs-only, backend-only) legitimate. Stamp a shared predicate once.
- **A "tested" signal is a function of machine evidence, never narration.** `## Test plan` checkboxes are machine verdicts only; no current buffer renders "manual verification required", never a forged or stale green. Escape machine-extracted strings.
- **Verdict provenance has an untrusting default:** absent reads as `hand-authored`, set by the judge, never the implementer. Name the residual seam; don't claim cryptographic enforcement for a cooperative contract.
- **Reduced rigor is explicitly declared, never a fallback.** A missing plan on a source diff runs the full judged path over diff-derived criteria and drafts.
- **Completeness is the other half:** declared criteria verified AND no undeclared behavior. That judgment is best-effort, routed to draft, never a hard gate; say the limit where the result is read.
- **Cheap mechanical checks beat expensive convergence** (stale base: `git merge-base --is-ancestor`, before spawning reviewers).
- **Enforcement is automatic and in-pipeline,** never a skill a human must remember; harden the pipeline when a gap shows, don't patch the instance. A gate that no-ops on a whole class of projects isn't one.
- **Opt-in protection has a 100% discovery gap.** Discover what should be enrolled, best-effort: route to draft, never auto-edit an un-enrolled human doc, require a verbatim quote as evidence, scan only when the cause happened, keep the candidate list small, nudge once at setup.
- **Name the false-positive case at the point of failure** and steer away from the cosmetic edit that defeats the signal.
- **Where a step no-ops on a declaration the author may not know to write, nudge at authoring time** (not a silent skip, not a hard gate), and fix any doc claim the nudge contradicts. Use the real entrypoint rather than a manual shortcut that skips a later step.
- **A contract change to a non-forgeable renderer updates every producer and fixture in the same PR;** an eval not wired into CI protects nothing; make a source fingerprint commit-invariant and share it between writer and reader; dogfood the mechanism (zsh doesn't word-split `$FILES`).

**Retired mechanism:** FB-0043/0054/0064 kept status regions current (`statusDocs`); that was removed because concurrent PRs collided on them, and no PR adds a shared status line now. Their rules above stand.

**The user said** (FB-0043): *"We should be proactively improving our workflow all the time — make the pipeline account for keeping the plan and roadmap fully up to date as part of the pipeline; this stale-docs issue should never happen."* *"is the doctor addition secondary, or will we rely on it? isn't doctor only run manually? I don't want to have to invoke this manually — it should be handled automatically; but if it fits in that skill anyway then we can keep it."* (FB-0047): the workflow to make work is *"human quickly verifies testing was done, then merges"*; *"as long as the plan has passed audit and critique gates, you should proceed"*.

**Incidents**
- FB-0062: a visually significant PR reached ready because verify-build certified itself.
- FB-0047: Test plans were self-attested. FB-0056: hand-authored buffers rendered as non-forgeable; a missing plan ran spike checks.
- FB-0048 (*"proceed with PR 2"*): undeclared behavior shipped under an all-green plan. FB-0008: four reviewers converged on a stale-base diff.
- FB-0043 / FB-0054 / FB-0064: stale status docs, undeclared and unfenced.
- FB-0069: a visual spike with no `Visual-walk` block rendered no frames.

**Applies to:** ship gates, verify-build, audit-coverage, audit-skips, plan authoring.
