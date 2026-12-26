### FB-0012: Loop on mechanical signals; iterate on judgment only under four guards

**Holds:** FB-0035, FB-0044, FB-0045
**Date:** 2026-05-27 to 2026-06-09 · **Source:** user direction

**Bounded retry** ships only if:
- the exit signal is mechanically verifiable (exit code, stable regex, file existence), **never** an LLM judgment (reviewer "approved", auditor "clean", plan-critic "APPROVED");
- the iteration cap is paired with diff-hash equality against prior attempts (the cap catches drift, the hash oscillation);
- it forbids silencing fixes: no modifying or disabling tests, no `@ts-ignore` / `# noqa` / `eslint-disable`.

A second retry block extracts a shared contract doc rather than copying the prose.

**Craft iteration** against judgment is permitted if and only if: the judge is **independent** (fresh context); it evaluates against **declared criteria**; it sees **real artifacts**, never the worker's narration; and the loop is **budget-bounded** with the human merge gate behind it. Otherwise fall back to the mechanical rule. The loop driver keys on the verify-build verdict.

**Low confidence during Execute means iterate, not stop.** A **quality gap** is the agent's to close; a **preference fork** (only the human's taste resolves it) escalates. Reserve stop-before-PR for one-way doors where even a draft would prejudice the choice.

**Discovery runs at the readiness boundary; ship-time verify-build confirms.** Anything that can produce iteration runs before the ship decision; anything inside ship is pass/fail. Visual sign-off folds into the merge gate.

**The user said** (FB-0035): *"do we want verify-build before ship? if any iterating needs to be done based on visual review, that should probably be treated as something to dial in before we decide it's ready to ship."* (FB-0044): *"agentic iteration is critical here, based on the strong success criteria and craft bar that need to be established in the plan"*.

**Incidents**
- FB-0012: whether `/loop` belongs in review; research in `research/agent-orchestration-2026-05.md`.
- FB-0035 / FB-0044 / FB-0045: where visual and craft iteration may happen.

**Applies to:** retry blocks, Execute/Present iteration, verify-build judges, workflow voting.
