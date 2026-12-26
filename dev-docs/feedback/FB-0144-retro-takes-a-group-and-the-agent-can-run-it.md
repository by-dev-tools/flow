### FB-0144: `/flow:retro` closes a batch, the agent can run it, and skills are named and guarded by what they do for the user

**Holds:** FB-0063, FB-0077, FB-0141
**Date:** 2026-06-29 to 2026-11-20 · **Source:** user direction, user correction

**Rule.**
- **A post-merge close-out is per batch:** shared work once, per-PR work (merge check, branch cleanup) per PR; default to everything merged since the last retro without prompting.
- **Don't use `disable-model-invocation` where a mechanical gate already protects the dangerous case;** replace it with the gate and an AUTO-INVOCATION clause saying when. Prefer the narrow mechanical gate to the blunt flag.
- **A lint says a contract is broken, not which side to change;** deleting the call satisfies the detector and removes the feature. Ask which half is wrong, and pin that the composition exists.
- **Skills that share a trigger compose, not merge,** unless the subordinate has no standalone value.
- **Dependent PRs are a stack,** documented once (`workflow.md`), with a pointer from `/flow:ship`.
- **Squash merges make `git branch -d` refuse:** report branches left behind, never `-D`; delete a remote head only if its tip equals the PR's `headRefOid`; skip and name branches checked out elsewhere.
- **A step whose failure mode is being forgotten needs a trigger,** not just a cheaper command; if only the mechanism ships, say so and make the un-acted state honest. A step gated on an event the agent can't observe isn't reliably fired by anything in the session (a SessionStart hook, model invocation); the durable fix is an event-driven trigger at the source, such as a merge-event GitHub Action or webhook.
- **Name a skill the word the user reaches for** (`retro`, not `post-merge`). Claude Code has no skill aliases; history keeps the old name.

**The user said** (FB-0144): *"it should be able to handle groups - i want the retro on everything that merged. i shouldn't have to run it every single PR"*; *"if i tell you to run the retro, you should be able to do it"*; it *"can be triggered without me directly calling it"*. (FB-0077): *"land should not be disable-model-invocation - doesn't that defeat the purpose of post merge?"*

(FB-0141, relayed): he reaches for it as *"the workspace retro,"*.

**Incidents**
- FB-0144: nine PRs merged in one batch.
- FB-0077: the composition lint was satisfied by deleting the call.
- FB-0063: the post-merge skill built against forgetting wasn't run on its own merge. (`/flow:land` has since been removed.)
- FB-0141: the rename request arrived by relay.

**Applies to:** `/flow:retro`, skill frontmatter, naming, stacked PRs.
