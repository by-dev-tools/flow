### 2026-12-24 — Who merges is set per profile, and the default is that flow doesn't

**Source:** user direction

**What was said:** Who merges depends on the setting, not on flow. At home Ben wants flow to merge low-risk PRs
itself, "with the judgment to do it confidently". At work, merging may belong to other automated systems or
reviewers, and flow may never be allowed to. (Relayed by the orchestrator during Phase 2b.)

**Synthesized rule:** A profile says who merges: flow (and for which kinds of change), a person, or another
system, by name. If it doesn't say, flow doesn't merge. It hands off the ready PR and says who it expects to merge
it. This is prose on the page, like the other gates, not a new setting.

**Applies to:** `/flow:doctor setup`'s checklist, Phase 7 (low-risk PRs merging themselves), `/flow:gate`, and any
skill that ends by handing off a PR. It narrows FB-0146 rule 4: low-risk merges need the profile's permission.
