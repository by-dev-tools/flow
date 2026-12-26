### FB-0130: Work and decisions aren't safe until they are where a successor will find them, confirmed

**Holds:** FB-0067, FB-0097, FB-0143
**Date:** 2026-07-08 to 2026-11-06 · **Source:** user correction, user direction

**Rule.**
- **A decision that must survive a rotation goes to a git-tracked doc now** (a small reviewed PR), not the seat's journal plus a promise. Ask: would a fresh orchestrator reading only `main` need this? Deferred-item notes go in `dev-docs/roadmap.md` at the moment of deferral.
- **In a session-limited environment, commit and push the moment work is green,** before the rest of the ship pipeline.
- **No write to an external surface is done until read back.** After any PR body or draft-state write, re-fetch and assert. Never pipe a write into a filter (`gh pr edit … | tail -1 && …`). An authored artifact needs a coherence invariant (a ready PR carries no NOT-READY manifest, pinned by `run_pr_coherence_evals.py`) and a cheap reconcile path so hand-editing is never how a blocker is cleared.
- **"Wrap up" has two deliverables:** archive what is done at BOTH levels (session and workspace), and write a handoff in `dev-docs/handoffs/` (indexed) for what isn't, with what's done, what's not, the human's last feedback verbatim and the next action. Write the handoff before archiving the workspace that held the context, or the context is gone. Archiving a finished worker doesn't need asking.

**The user said** (FB-0130): *"I want this noted in the repo itself, git-tracked. I don't want to forget about it if we cycle orchestrators."* (FB-0097): *"getting it into a PR is now the priority: it exists only in this sandbox, and a Conductor workspace has a hard ~23.8h lifetime... Do this first, before anything else, so the work cannot be lost: commit locally and push the branch."* (FB-0143): *"do not add any more scope, just try to get everything landed and next steps documented... we are not creating any new workers, just trying to finish up what's in progress."* *"I don't want to kick any more work off. I want you to document that in the repo and then prepare for archive... we want everything to be packaged so that it can be picked up later by others."* *"if the worker workspaces are done, archive them (you should already be doing this when it's safe to do so)"*

**Incidents**
- FB-0130: a revisit note kept in the seat's journal.
- FB-0067: a ready, mergeable PR still opening with the NOT-READY manifest.
- FB-0097: green work sat uncommitted through two rate limits.
- FB-0143: three workspaces stayed live after their sessions were archived.

**Applies to:** orchestrator seats, cloud workspaces, ship Step 6/7, PR writes.
