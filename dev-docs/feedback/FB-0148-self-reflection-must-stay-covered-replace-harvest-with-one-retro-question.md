### FB-0148 — Self-reflection must stay covered; replace lesson harvest with one retro question, don't just delete it

**Date:** 2026-12-22

**Source type:** user direction

**What was said:** Phase 0 recommended deleting lesson harvest (`/flow:contribute`, its queue,
confidence and flush scripts). Ben asked: "Is there something to take its place? I just want to make sure
that the [workflow] can recognize opportunities to make itself better as it works — self reflection is
important. If that way isn't working, we can find a better way if not otherwise covered."

**Synthesized rule:** Flow must keep a working path from "this went wrong or could be better" to a change
in flow. Phase 0 found the current harvest machinery heavy and mostly idle (5 PRs ever; later lessons
were gathered by hand). It gets replaced by something lighter, not removed outright.
- **Within a project**, reflection stays where it already works: feedback entries when the user
  corrects something, `/flow:retro`'s merge-gate review, and native memory.
- **Across projects** (lessons learned in other repos, including at work, that belong in flow itself),
  `/flow:retro` asks one question: "anything about flow itself that should change?" A yes opens one short
  PR against flow, stated in project-agnostic terms with company details removed, for Ben to approve.
  There's no queue, no scoring engine and no flush step.
- If even that goes unused, the next fix is to find out why. Don't drop reflection.

**Applies to:** Phase 5/6 deletions of `/flow:contribute`, `harvest_lesson.py`, `contribution_store.py`
and ship Step 4c; `/flow:retro`; FB-0059, which this supersedes in mechanism but not in intent.
