### FB-0074: "I found nothing" and "I never looked" must never render the same

**Holds:** FB-0068, FB-0072, FB-0111, FB-0121, FB-0129
**Date:** 2026-07-12 to 2026-10-01 · **Source:** contribution drain, user direction, review feedback

**Rule.**
- **When a contract's two halves live in different files, assume it is broken until something mechanical checks the join.** Author memory is not a check, and neither is "the fix exists somewhere in this module".
- **Distinguish "I found nothing" from "I never looked", at the point of evidence-gathering.** They have opposite consequences (proceed or block). A step that could not gather evidence emits a distinct, routable signal, and every consumer routes it to the blocking path. A short-circuit path (SKIPPED, no findings, clean pass) must never be reachable from an error state.
- **A reviewer whose sources failed to resolve must not return a clean verdict.** It may still report findings, but not `APPROVED` / `No issues flagged.`; it returns a distinct degraded-context verdict. The conditional belongs in the agent prompts, where the verdict is written. A degraded render must not manufacture findings either: with no transcript, read status is `UNKNOWN`, never `UNREAD`.
- **A non-forgeable artifact needs a stamp its producer writes and its consumer checks, and the stamp binds the payload.** Stamp every path the producer emits, including the honest failure; digest exactly what must not be editable and not the surrounding prose; and say what the stamp does NOT prove. A narrower guarantee that always holds beats a wider one that has to be waived.
- **An `already-encoded` dismissal must reproduce the symptom.** An argument about mechanism is not one about the failure; a recurrence is evidence the dismissal was wrong.
- **A gate that checks whether an external event happened is three-state:** DONE (proceed) / TERMINAL-not-done (fail loud) / TRANSIENT-not-yet (wait, then give up gracefully, never on the failure path). Unknown defaults to TRANSIENT. Make the poll cap a slot, default it to absorb the common delay, and let the no-delay case short-circuit.
- **A truncated run is absence of evidence, not a result.** After an interruption discard every in-flight run without inspecting it first, move discards out of the scored directory, report how many, record an excluded run as a named state and never as zero, and launch measurement runs in small batches.
- **A fix that closes a "clean-looking wrong answer" states the principle once in prose where the next maintainer reads,** not only as a comment on the two lines it touched.
- **When a defect class is deterministic, mechanize it as an engine feeding the reviewer,** not as a new reviewer category.
- **A capability gap found through a non-standard invocation can still be real.** State the provenance plainly and don't claim the skills ran or misbehaved.

(Both reviewer agents now have a `could not be performed` output; whether unresolved sources trigger it was not checked.)

**The user said** (FB-0072, merge queues): *"I don't want that to happen every single time if nothing actually went wrong."* (FB-0129, the orchestrator): *"If a recall or precision run was in flight when you were cut off, discard it and re-run — a truncated run is absence of evidence, not a result."*

**Incidents**
- FB-0074: a forked audit from a non-repo cwd read nothing and printed `all stage skips LEGITIMATE — proceed`; a hand-written Test plan was indistinguishable from a rendered one; `/flow:post-merge` called a model-disabled skill for two releases.
- FB-0068: plan reviewers could not target a plan file on disk, and nothing flagged checkboxes naming no verification.
- FB-0072: a merge check run seconds after clicking merge on a queued repo.
- FB-0111: a critic resolved zero reference documents; had it returned `APPROVED`, nothing in the output would have looked wrong.
- FB-0121: the unresolvable-base-ref line in `/flow:audit-coverage`, stated only in shell comments. Proposed note in that `SKILL.md`.
- FB-0129: eight reviewer runs died on a session limit, two after writing output.

**Applies to:** gates, reviewers, their preprocessing, evals and measurement harnesses.
