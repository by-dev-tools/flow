### FB-0146: Only do what the model and harness can't; one loop, configured per setting

**Holds:** FB-0015, FB-0087, FB-0088, FB-0094
**Date:** 2026-05-28 to 2026-12-22 · **Source:** user direction, user correction

**Rule.**
1. **Net reduction is the default.** A change to flow should delete more than it adds, unless it names why it can't.
2. **One loop, configured per setting.** Plan, review, one approval, build, verify, review, merge gate; docs location, gates, lenses and design references come from a profile set up by talking to flow. Nothing is required in the host repo.
3. **Use the agent's own tools; never build integrations** (Figma, Paper, Notion, code).
4. **Low-risk PRs may merge without Ben** (docs-only, dev-docs-only, `docs: land`) on green CI and a clean review, each mentioned once. Narrowed by `2026-12-24-who-merges-is-a-profile-setting.md`: only where the profile permits.

**Before building**
- **Check what already exists:** the model, Claude Code, the bundled skills list. If one covers it, compose with it (a thin wrapper only for real added value) or drop yours (`CLAUDE.md` § How to Work 6).
- **Spend one command establishing a capability is absent** before planning to provide it; "we need a setup layer" asserts an absence. What survives is usually narrower (a version check, not an install step).
- **Encode facts, not procedures.** A fact the model can't know compounds as models improve; a procedure it could derive decays into a ceiling. Enforce mechanically only what must not drift. **Every artifact gets a deletion criterion** when created.
- **Don't build machinery whose payoff is capped outside the system's control** (output nothing consumes, a sort order over a capped corpus). Name the ceiling at the plan gate and let it cut scope.

**The user said** (FB-0146): a workflow *"as simple/lightweight as possible"* that *"lets the models operate at their full potential but still follow a core workflow of planning and verifying and giving predictable outputs that I can easily approve at the right moments."* At work, *"no code from the work side"* and *"just start using the plugin and tell it what I need"*; to *"kick off more autonomous feature planning and design work that I can approve for a cloud agent to take over and come back to me with specific questions/gates"*. *"The goal is probably to reduce code and complexity in the long term, and just make sure we are doing specifically the right things on top of the model."* Across tools *"seamlessly ... without added complexity"*. Approval: *"Yes on all"*. (FB-0087): *"how necessary is phase 2 given the conductor cloud computer setup? flow will always be installed because of the nature of the setup."* (FB-0088): *"we need to watch for bloat, especially as it relates to building things that get in the way of or inhibit natural model capabilities as the models get better. This should be as lightweight as possible while still enforcing the workflow, but we need to be careful not to lose functionality because we're building too heavy."* (FB-0094): *"you found the ceiling yourself... That is real machinery whose payoff is a nicer sort order, over a corpus capped at 30 files. `--dead` is the one piece with a genuine consumer."*

**Incidents**
- FB-0146: started from Anthropic's "Rethinking Claude Code best practices"; the model-era refresh (`handoffs/2026-12-22-model-era-workflow-refresh.md`); reverses "Claude never merges" for those classes only.
- FB-0015: a 20-file verify skill duplicating bundled `/verify` and `/run`.
- FB-0087: a planned setup script for a plugin already in the cloud image.
- FB-0088: orchestrator artifacts; precedent is a check that outlived its feature for four releases.
- FB-0094: rank-and-fire-count machinery over a 30-file corpus.

**Applies to:** every new skill, slot, rule, eval or mechanism; `/flow:gate` merge classification.
