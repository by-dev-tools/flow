### The request names the deliverable; flow starts where the input is missing and stops only for a short list

**Date:** 2026-12-24

**Source type:** user direction

**What was said:** While Phase 2 of the model-era refresh was being dispatched, Ben said: "Flow should use
the right parts for each task. At work I might want just a designed prototype, or I already have the design
and want it built. Flow is the core toolbox of my always-on agent, so it must pick up wherever I need it and
do the right thing. When I ask for something it should work on it, review its own work, iterate until the
work meets our high standard, and deliver something worthy of human review. It keeps going until it has
something good or hits a real blocker from a narrow set — not stopping for little things. The gates are there
for a reason; everything else it decides. Models set their own process and tasks within the bounds of the
deliverable, the self-review and iteration, and the approval gates."

**Synthesized rule:**
1. **A deliverable, not a fixed pipeline.** The request says what comes back: a prototype, a plan, a build
   from an existing design, a feature taken to a PR. Start at the first step whose input is missing and stop
   when that deliverable exists. A design Ben supplies is already an approved prototype; quote his words as
   the approval.
2. **Self-review, then hand over.** Never hand back work with a failing pass. Fix it and run the pass again.
3. **Only a closed list stops the work:** an approval gate, a LOW-confidence assumption or one-way door,
   cost/permanence/security risk, something only a person can supply, or a pass that still fails after three
   different attempts. Anything else: decide, record the decision and the reason, keep going.
4. **Skills state outcomes, not scripts.** Inside a step the model plans its own work.

**Applies to:** `plugins/flow/skills/flow/SKILL.md` (the loop), and any skill that tells an agent to stop,
wait or ask. A new stop has to be on the list, or the list has to change.
