### FB-0083: Route each job by what it needs, from the table, with evidence and a logged why

**Holds:** FB-0084, FB-0091, FB-0140, and the former `2026-12-25-orchestrator-runs-top-tier.md`
**Date:** 2026-07-08 to 2026-12-25 · **Source:** user direction, user correction · Table: `plugins/flow/skills/spawn/SKILL.md` § 2.

**Rule.**
- **Routing is measurement-gated.** Don't move a subagent off the default on a benchmark or cost argument: build per-subagent token attribution, an offline A/B over reviewer fixtures (overlap, false positives, cost) and a shadow sampler first. `plan-critic` and the lenses stay on the top tier until data clears it. The top tier stays the default; Sonnet is the only challenger; Haiku is not on the table yet.
- **The orchestrator routes itself the same way:** every dispatch or successor spawn is `model · effort · why` from the table; a deviation is stated and justified, never by feel.
- **The orchestrator runs top tier, long-context, medium effort,** because it judges on the human's behalf. Save seat tokens through context (rotate with `/flow:handoff`) and effort (low only for pure relay turns), not tier. To settle the judgment, compare `outcome` in `.flow/usage.tsv` across tiers.
- **Never downshift one job to free capacity for another.** A capacity shortage is admission control (hold the queue), said as such; a tier change or overage is Ben's to raise.
- **Token economy (model routing and attention budget) was made top priority 2026-08-14;** weigh the token cost of any new gate, step or surface, not only its coverage.

**The user said** (FB-0083): *"inclined to be more conservative and stay on Opus and try Sonnet for some things, not moving immediately to Haiku,"* wanting *"some sort of randomized or programmatic way to compare a delegated model to Sonnet as I work to get more samples."* (FB-0140): *"If I run out of usage I run out of usage, I just want to make sure that we're not wasting the tokens we have. Lost time isn't a concern right now… If I do get a higher tier in the future, flow should already be tuned to be as efficient as possible."*

Asked of a by-feel successor spawn (FB-0091): *"was that on purpose according to a settled decision?"*

**Outside evidence for the seat's tier:** Anthropic's [multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (strong lead, cheaper subagents) beat a single top agent by 90.2% internally; it compares a team with one agent, not a strong lead with a cheap one, so the row is a judgment.

**Incidents**
- FB-0083: asked how aggressive the first routing PR should be.
- FB-0084: an alignment check against Anthropic's agent guidance.
- FB-0091: a successor spawned at a by-feel effort.
- FB-0140: a brief downshifted a worker because *"the program's one critical-path worker needs the account's capacity."*
- Top-tier row: the mid-tier one came from `research/2026-08-22-conductor-orchestration.md` § 6, when the seat only relayed; Ben asked about it and approved the change.

**Applies to:** routing, dispatch briefs, seat start and rotation, roadmap items M and AB.
