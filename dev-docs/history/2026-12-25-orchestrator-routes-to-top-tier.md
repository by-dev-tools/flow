## 2026-12-25 — The orchestrator routes to the top tier

- **Date:** 2026-12-25
- **Branch:** `conductor/fix-orchestrator-routing-row`
- **Commit / PR:** [this commit]

**What was done.** The orchestrator row in `/flow:spawn`'s routing table now says top tier, long-context, medium effort. It said mid-tier, low–medium. A short paragraph under the table gives the reason and names a fresh context as the way to save tokens on the seat. The escalation rule now says it applies to workers.

**Why.** Ben asked whether the orchestrator should really be mid-tier and approved the change. The old row came from a note written when the seat only triaged, relayed and kept a ledger. The seat now approves the plans `/flow:gate` lets it, checks merges before the human decides, and catches workers' mistakes.

**Design decisions.**
- Medium effort, not high: the tier buys judgment, and effort sets how many tokens each turn costs.
- Rotation with `/flow:handoff` is the named way to save tokens on the seat, because a long-lived seat pays for its context on every turn.

**Technical decisions.**
- "Start one tier down" sits right under the table and would have contradicted the new row, so it now excludes the orchestrator.
- The same section says that changing effort mid-session breaks the prompt cache, so the low-effort advice names that cost.
- `research/2026-08-22-conductor-orchestration.md` keeps its table and gets one dated line, because it is a point-in-time note.
- The rule is a new feedback entry, `dev-docs/feedback/2026-12-25-orchestrator-runs-top-tier.md`. FB-0091 (route the seat from the table, log why) says nothing about which tier and still holds.

**Tradeoffs discussed.** A mid-tier seat costs less per token. Nobody has measured the two against each other for this job. Anthropic's 90.2% result compares a team with a single agent, not a strong lead with a cheap one, so mid-tier is set aside on judgment, not on a measurement. Comparing the `outcome` column in `.flow/usage.tsv` across seats on different tiers would settle it.

### Follow-ups

- None.
