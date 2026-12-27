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
2. **Self-review, then hand over.** Never hand back work with a failing pass. Fix it and run the pass again. **This goes on while they iterate** (2026-12-26): when
   their feedback makes a major change to work that was already reviewed, the perspectives it touches (design, UX, engineering) read that change
   without being asked. A tweak costs no reader, and nobody waits for one.
3. **Only a closed list stops the work:** an approval gate, a LOW-confidence assumption or one-way door,
   cost/permanence/security risk, something only a person can supply, or a pass that still fails after three
   different attempts. Anything else: decide, record the decision and the reason, keep going.
4. **Skills state outcomes, not scripts.** Inside a step the model plans its own work.

**Said on 2026-12-26, about rule 2:** "if I give feedback/iterate after the reviews have already run, I may want a fast way to re-review or get a
design/eng/design Eng opinion on changes. I probably shouldn't have to ask for this. If I make a major change through an iteration, it should use the
relevant perspectives to make sure the change is properly reviewed. At the same time, I only want to do this when necessary. I don't want to burn
tokens or add a lot of time to iteration cycles. This may get caught during shipping anyway, but I want those perspectives on hand when things are
changing."

**Applies to:** `plugins/flow/skills/flow/SKILL.md` (the loop), and any skill that tells an agent to stop,
wait or ask. A new stop has to be on the list, or the list has to change.
