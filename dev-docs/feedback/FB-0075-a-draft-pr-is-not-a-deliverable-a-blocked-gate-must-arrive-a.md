### FB-0075: A blocked gate arrives as an answerable decision with the fix drafted; draft state is not a deliverable

**Holds:** FB-0034, FB-0073
**Date:** 2026-06-01 to 2026-07-29 · **Source:** user direction, user correction

**Rule.**
- **Ship-time blockers resolve three ways only: auto-fix, draft PR with a pinned `🚫 NOT READY TO MERGE` manifest, or follow-up.** Never a silent proceed, never a hard mid-loop halt. Each blocker is tagged `[auto-fixable]` or `[decision-required]`, defaulting to decision-required when unsure. The escalation routes into the merge gate, not a new one.
- **The tags:** `[auto-fixable]` means one clear fix that can be checked mechanically. `[decision-required]` means several valid fixes, an action outside the repo, or a fix that can't be automated.
- **Try before you gate:** if the agent could have produced what the gate asks for, attempt it once first.
- **Draft the resolution, always.** Where the decision is reserved for the human (declaring a criterion, rewriting an un-fenced doc, calling a failing build shippable), the drafting is not.
- **Hand it off in a form the reader can answer:** plain language, recommendation first, what was tried, an explicit waive option.
- **A drain or batch workflow splits by confidence:** verified changes go in a READY PR; real decisions are listed explicitly, not buried in a draft body.
- **Diagnose from the artifacts the user is complaining about,** not from the source you assume produced them.

**The user said** (FB-0034): the loop *"shouldn't stop arbitrarily unless it's for a good reason that we outlined in the workflow."* and asked *"are there cases (like security issues discovered in ship flow) where there is reasonable uncertainty about which way to proceed, that could result in a best-effort open PR that isn't ready to merge?"* (FB-0073): *"why is 82 a draft? drafts are not useful to me. i need to identify decisions to make, or if you have high confidence recommendations, just fix them."*

**Incidents**
- FB-0075: sessions across three projects ended with a draft PR as if it were progress; reading real drafts cut auto-resolves from seven to one.
- FB-0034: unresolved blockers surface at a designed gate.
- FB-0073: a harvest workflow parked verified fixes in a draft.

**Applies to:** `/flow:ship` routing and hand-off, `manifest-triage.py`, batch workflows.
