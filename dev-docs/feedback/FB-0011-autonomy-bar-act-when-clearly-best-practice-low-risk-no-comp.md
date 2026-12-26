### FB-0011: Act without asking only when all three hold; the human gates are plan and merge

**Holds:** FB-0018, FB-0036, FB-0041, FB-0096
**Date:** 2026-05-27 to 2026-08-27 · **Source:** user direction · See also `2026-12-24-the-request-names-the-deliverable.md` (the closed list of stops) and `2026-12-24-who-merges-is-a-profile-setting.md`.

**Rule.** An agent acts autonomously only when ALL three hold: the action is clearly aligned with best practice; clearly aligned with the project's spec and intent (cite it); and implementation risk is low (mechanical, single-file, recoverable). Stop and present when ANY holds: the path is unclear; significant risks remain; competing options of comparable merit exist; or it is one-way-door. Default to ESCALATE when in doubt. A finding whose fix would be a LOW-confidence change can't auto-apply.

- **The two load-bearing human gates are plan approval and merge.** Nothing else needs a human keystroke by default, and no skill is itself a gate, so reviewers and ship skills are model-invocable (flag and doc labels stay in lockstep).
- **The goal is an autonomous high-quality deliverable.** Close quality gaps by strengthening the behavioral and visual gate, never by adding a third pre-ship gate. Human feedback outranks agent feedback.
- **Auto-ship needs a positive signal, not absence of failure.** *Superseded in part:* FB-0018 kept ship manual where no behavioral gate runs; `/flow:ship` now auto-invokes on an approved deliverable and a gate that can't pass opens a draft that says why.
- **A skipped gate is reported, never papered over.** Verified, small, reversible work is kept rather than redone for ceremony: say what was skipped, run the real check late, offer keep or revert, and name the skip in the PR body and history.
- **Label the model-invocable reviewers as both auto and typeable, never a bare AUTO:** they fire within a driven loop, not on a cold "build me X".
- **Whether ship-spike auto-advances is a judgment call,** unlike `/flow:ship`'s mechanical PASS. Don't invent a mechanical check to make the two look symmetric.

**The user said** (FB-0011): *"If there is a solution that is clearly aligned with best practices as well as the spec/intent of the project and there is little risk in implementing it, then that should be done automatically. If the path forward is unclear, there are still significant risks, or there are competing options that are significantly different that both have merit, or there are one-way door decisions that need to be made, then the implementation should stop and wait for human review."* (FB-0018): *"don't we want ship to be auto invocable? that's necessary to get to an autonomous coding loop ... the human gates are supposed to be plan and merge right?"* and for no-behavioral-gate projects chose **keep auto-ship MANUAL**. (FB-0036): *"all skills should be auto invocable — the only human gates are final plan review and PR merge (so the skills/stages shouldn't handle these specifically, but they should be able to get up to that point autonomously)."* (FB-0096): *"the work is green, small, and fully reversible, and reverting verified work to re-perform a ceremony would cost more than it protects."*

(FB-0041): the trend he wants is *"ready to merge with little/no feedback."*

**Incidents**
- FB-0011: whether red-team blockers auto-fix or stop.
- FB-0041: the goal state, a PR plus a visual walkthrough.
- FB-0036: four reviewer skills flipped to model-invocable; they depend on transcript discovery from a worktree.
- FB-0096: a fix implemented past a stated stop-at-plan-gate.

**Applies to:** autonomy, gates, `/flow:ship` invocation, fix routing.
