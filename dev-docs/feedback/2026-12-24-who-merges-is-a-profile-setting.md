### 2026-12-24 — Who merges is set per profile, and the default is that flow doesn't

**Source:** user direction

**What was said:** Who merges depends on the setting, not on flow. At home Ben wants flow to merge low-risk PRs
itself, "with the judgment to do it confidently". At work, merging may belong to other automated systems or
reviewers, and flow may never be allowed to. (Relayed by the orchestrator during Phase 2b.)

On 2026-12-27 he approved three values and added: "some version of the flow process should probably run anyway so that we're confident that
what we're giving to other reviewers is high quality - same with person setting. So flow could be more of a baseline and those others are
additional checks on top, as long as the flow process isn't too heavy/doesn't significantly slow things down". (Quoted by the orchestrator.)

**Synthesized rule:** One setting per repo says who merges: `flow` (what clears its bar), `person`, or `repo` (the repo's own process). If
nothing says, it is `person`. **Flow's own review is the baseline and runs the same for all three;** only the last step differs, and it has to
stay light. A profile sets it, and one repo can override it. **A script reads the answer, so it is exact:** `whoMerges` in
`flow.config.json`, or a fixed line on the profile page (`lib/profile.py`, `WHO_MERGES`). Any other wording is `person`, because a merge is a
one-way door, and nothing that decides one may turn on how an agent reads a sentence. **No agent types the merge command,** the
orchestrator included: only flow's script merges, when the bar holds or when he typed "merge" with the number.

**Applies to:** `/flow:doctor setup`'s checklist, Phase 7 (low-risk PRs merging themselves), `/flow:gate`, and any
skill that ends by handing off a PR. It narrows FB-0146 rule 4: low-risk merges need the profile's permission.
