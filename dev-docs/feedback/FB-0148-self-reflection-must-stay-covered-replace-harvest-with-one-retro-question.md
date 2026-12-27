### FB-0148: Keep a working path from "this went wrong" to a change in flow, as light as possible

**Holds:** FB-0059, FB-0101
**Date:** 2026-06-25 to 2026-12-26 · **Source:** user direction · See `2026-12-26-lessons-consolidate-instead-of-piling-up.md` for what to do when a lesson arrives.

**Rule.** Flow keeps self-reflection; a heavy, idle mechanism is replaced by a lighter one, not removed.
- **Within a project:** feedback entries, `/flow:retro`'s merge-gate review, native memory.
- **Across projects:** `/flow:retro` asks "anything about flow itself that should change?"; a yes can open one short PR against flow, project-agnostic, company details removed, for Ben to approve. No queue, scoring or flush. **From a work project nothing leaves by default:** the lesson goes on the profile page, under `## Adjustments`, and flow follows it there. A bug in flow is a known issue with a workaround until the person chooses to send it. **Public needs certainty:** only flow's own repo goes there unasked; anything flow doesn't recognize is a question, not a yes.
- If even that goes unused, find out why.

**Surviving rules from the harvest it replaced**
- Anything landing in the public flow repo passes a fail-closed sanitizer with no project-specific literals (when origin is flow itself, its own name is a literal, not a leak). Publishing is a one-way door: the human gates it.
- **A guardrail's premise must hold where it runs.** "Wait for a second occurrence" deletes on an ephemeral host, because nothing survives to be paired: fix storage, not the bar. Count recurrence across subsystems too.
- **Changing who reads a shared store changes who it leaks to:** re-derive its scope. Never `git add -f` into a consumer's repo; neutralize marker vocabulary in text flowing into marked regions; constrain the author before parsing content from arbitrary refs (an export path and an ingestion path were each fine; together anyone's PR body could become an edit to a public plugin).
- Never put unbounded content in a PR body (65,536-char cap).

**The user said** (FB-0148): *"Is there something to take its place? I just want to make sure that the [workflow] can recognize opportunities to make itself better as it works — self reflection is important. If that way isn't working, we can find a better way if not otherwise covered."* (FB-0059) asked for learning from corrections, errors, feedback and *taste/decision-making*, automatically. (2026-12-26) *"I don't expect to contribute back to flow from my work profile, at least not regularly. Is there a pathway for Devin/whatever client is using flow to accept and document feedback so that its own flow improves without contributing to the repo directly?"*

**Incidents**
- FB-0148: harvest had produced five PRs ever.
- FB-0059: built the harvest, superseded in mechanism, not intent.
- FB-0101: queued lessons died with workspaces.

**Applies to:** `/flow:retro`, feedback capture, anything that exports from a shared store.
