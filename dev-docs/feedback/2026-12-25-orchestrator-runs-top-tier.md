### 2026-12-25 — The orchestrator runs top tier, because it judges on the human's behalf

**Source:** user correction

**What was said:** Ben asked whether the orchestrator should really be mid-tier, given Anthropic's own pattern of a
top-tier lead with cheaper workers, and approved changing the row. (Relayed by the orchestrator.)

**Synthesized rule:** The orchestrator runs top tier, long-context, at medium effort. It approves
the plans `/flow:gate` lets it, checks merges before the human decides, and catches workers' mistakes. That is judgment. Save tokens on the seat through context (rotate it
with `/flow:handoff`) and effort (low only for pure relay turns), not through tier.

**Why:** The mid-tier row came from `research/2026-08-22-conductor-orchestration.md` § 6, written when the seat only
triaged, relayed and kept a ledger. It was reasoned, never measured. The outside evidence: Anthropic's
[multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (Opus 4 lead, Sonnet 4
subagents) beat single-agent Opus 4 by 90.2% on its internal research eval. That result compares a team with one agent.
It does not compare a strong lead with a cheap one, so the new row is a judgment too. To settle it, compare
the `outcome` column in `.flow/usage.tsv` across seats on different tiers.

**Applies to:** the routing table in `plugins/flow/skills/spawn/SKILL.md` § 2, and any seat started or rotated.
Related: [[FB-0091]] (the seat routes itself from the table and logs why; still holds, only the row changed) and
[[FB-0140]] (route each job by what it needs, never to free capacity for another).
