### FB-0080: Write the agreed scope down, hold to it, disclose any narrowing, and ship it in whole pieces

**Holds:** FB-0051, FB-0060, FB-0095, FB-0139
**Date:** 2026-06-15 to 2026-10-31 · **Source:** user correction, user direction

**Rule.**
- **When the user accepts a multi-item list, write it down with statuses before item one.** A later deep dive is then prioritization, not cancellation; re-surface unstarted items when the thread closes. Drift checks need an artifact, so a plan must exist.
- **A narrowed scope is its own escalation** (recommendation, confidence, justification). Check an exclusion rule against its most consequential instance.
- **Triage against current HEAD and open branches before building.** When a sibling shipped your overlap, stop, reset to main and ship only the additive delta: never a competing skill, renderer or slot. A canonical shared block is wired into every call site.
- **Scope each dispatch to exactly one shippable PR,** named in the brief's Outcome, not to a time or token budget (which can't be predicted). Split big features into PRs that each stand alone; new scope found mid-flight goes to a follow-up.

**The user said** (FB-0080): *"Prototype first gate is a good one. I think that should just be wrapped into being part of the plan."* and *"that is a huge gap - i was expecting that direct request to be followed - figure out what process you went through that missed that huge request. it really was the entire point of this session."* (FB-0139): *"let's focus on intelligent and strategic chunking of work so that we can actually ship it and keep making incremental progress, rather than always be hitting limits as soon as we start big, large projects that end up not getting shipped."* Then: *"I'm not convinced that you can actually identify and predict how much you can get done within Claude's weekly limit, so I'm not sure if that's a good guiding principle of the work. The concept of chunking to keep shipping consistently is still a good workflow to follow though. Can we base it around something we can actually measure and predict accurately?"*

**Incidents**
- FB-0080: five of six accepted items never built or written down.
- FB-0051 / FB-0060: duplicate renderer and duplicate REST fix built while a sibling merged.
- FB-0095: an audit silently dropped "gates" and the heaviest skill body.
- FB-0139: corrected the same day from a budget rule.

**Applies to:** Clarify and Plan steps, dispatch briefs, plan-gate review.
