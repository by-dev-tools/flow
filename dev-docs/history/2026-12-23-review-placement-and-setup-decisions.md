# Refresh decisions: where each review lens runs, and setup via `/flow:doctor setup`

- **Date:** 2026-12-23
- **Branch:** `docs/review-placement-and-setup-decisions`
- **Commit / PR:** [this commit]

## What was done

Recorded two of Ben's decisions in the model-era refresh plan
(`dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`, "Decisions on review placement and setup"):

1. **Phase 5 places each review lens at the earliest point its concern can be seen.** The staff-engineer,
   UX, design-engineer and push-further lenses join the plan/prototype review before Ben's approval. The
   implementation review keeps only what code shows, plus a check that the build matches what was approved.
   Staff review stops being its own loop step.
2. **Phase 2's conversational setup is `/flow:doctor setup`**, a gap-checker over the one company doc,
   not a new skill.

The seat note also records that the worker watcher must run as a harness-tracked background task.

## Why

Ben asked whether staff review came too late. Under the earlier Phase 5 text, the lenses that catch
approach and design mistakes ran only after the build, which is when fixing them costs the most. He
approved moving them earlier **on one condition**: design decisions are made and reviewed at the plan
stage, and no layout or UX decision the model makes during the build goes unreviewed.

## Design decisions

- **The condition is met by two rules at implementation, both on every UI diff.** The first is a
  conformance check of the built UI's frames against the approved prototype's. The second treats any UI
  the prototype did not cover as an unreviewed design decision. A small one (a skipped state built from
  existing patterns) gets full design review then and there. A layout or flow change goes to Ben as a
  question with a picture.
- **`Mode: tiny` UI work still gets the design lens at implementation,** since it never had a prototype
  review.

## Tradeoffs discussed

- **Reviewing earlier vs. reviewing twice.** Running every lens at both stages would be the safest
  option, but it spends tokens re-judging decisions Ben already approved, and it invites re-litigation.
  The conformance-plus-uncovered-UI rule reviews the build only where it can differ from what was
  approved.
- **Push-further only at the plan stage** is rated medium confidence. Some "push further" ideas only
  show up once the real UI exists. The implementation stage's craft check covers polish, but not bigger
  ideas. That gap is unmeasured; Phase 5 can re-open it if the closing check finds missed ideas.
- **Extend `/flow:doctor` vs. add a setup skill.** The plan already preferred extending doctor, since it
  owns "is flow configured right?" and a second skill would duplicate that check.
