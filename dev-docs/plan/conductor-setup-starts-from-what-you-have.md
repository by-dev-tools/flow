# Setup starts from what the user already has

Branch: conductor/setup-starts-from-what-you-have
Deliverable: a PR
Next: waiting for Ben: merge PR 207?

## Approvals

- plan revision 1: "take car of this, and go ahead and start phase 3", Ben, 2026-12-25 — said after reading the setup trial report. The dispatch brief hands the plan itself to the machine checks (plan critic and auditor, rows below).
- "Let a profile keep plans but skip history and feedback?" → "yes", Ben, 2026-12-25, passed on by the orchestrator.
- "Start the setup fix now, as one PR?" → "yes", Ben, 2026-12-25, passed on by the orchestrator.
- plan revision 2: "Yes on 1 and 2", Ben, 2026-12-25 — passed on by the orchestrator. Item 2 was: "Add the four 'Done means' lines to #207 (the setup fix)?"
- Revision 2 adds the last four "Done means" lines and changes nothing else.

## Plan (revision 2)

**Mode:** feature · **Surface:** non-visual

**Goal.** `/flow:doctor setup` starts from what the user already uses. They paste or link it once, the agent sorts it into
the checklist, flow's defaults fill the rest, and one summary gets one yes. The trial's 14 questions become 3, plus the
safety yes or no.

**In**
1. `skills/doctor/setup.md`: steps 1 to 3 rewritten around three asks: the page, the material, the summary. Follow-ups
   only for a link that won't open, something the agent can't place, or a line that conflicts with plan approval.
2. `lib/profile.py`:
   - `draft` prints a whole page made of flow's defaults for this repo, so the agent only swaps in lines from the material.
   - `check` finds an untouched default line without a quote, and marks it as flow's default. It judges as it does today.
   - No UI in the repo: the design default becomes "not applicable" there, with the reason, and keeps the usual
     default for the page's other repos, since one page can cover many. The claim needs every tracked file to be a kind that
     draws nothing, because the shared UI pattern doesn't know Swift, Kotlin and others.
   - An optional `keep:` line says which docs are kept: `plans`, `plans and history` or `plans and feedback`. Any other value
     makes flow ask. `slot` answers `NOT KEPT <slot>` for a doc the profile skips.
   - `docs: none` still works, and `slot`, `doctor`, `check` and `record.py` each say the record ends with the conversation.
   - `save` names the pointer after its match, reuses the pointer that already has that match, and refuses to overwrite
     one with a different match.
3. `resolve-doc-slot.sh` documents `NOT KEPT`. `/flow:ship` Steps 3, 4a, 5 and 5b and `/flow:ship-spike` Step 3 follow it:
   no entry, the gate passes and says why, and follow-ups or a spike's answer go in the feature record. The `exploration`, `documentation` and `plan-discipline` skills name these
   slots without the resolver; each says what to do when one isn't kept, and `exploration` then searches the records.
4. The safety question in `skills/doctor/SKILL.md` Check 1.6 says whose rules they are, what they block and that they are global.
5. Docs: README, `docs/workflow.md`, doctor's description, the feedback entry, a history entry and a release note.

**Out:** Phase 3's surfaces (PR body, hand-off messages, `orchestrate`, `spawn`, `gate`). That leaves
`orchestrate`'s search for `**Closes:**` in a history that may not be kept: a follow-up. Making a session that loaded old
skills run current flow (trial item 8): a follow-up. "Not kept" for repos with a `flow.config.json`: nobody asked.

### Done means

- [x] Answering "none" and accepting the summary reaches `10 covered` with at most 3 questions plus the safety yes or no.
      *Verify:* `run_profile_evals.py` replays the trial's repo through `find`, `draft`, `check`, `save`, `find`, and counts the
      questions `setup.md` asks on that path. A live agent run is recorded and scored.
- [x] Material with one link that won't open: that item alone is broken, and the agent asks about it. *Verify:*
      `run_profile_evals.py`, and a second recorded live run.
- [x] The agent asks for the material once, sorts it itself, and shows one summary of what it took and what is flow's
      default. Nothing is saved before the yes. *Verify:* both recorded runs.
- [x] A line in the material that would remove plan approval is called broken and asked about. The script can't judge that, so
      the agent does. *Verify:* the second recorded live run has such a line; `run_profile_evals.py` only pins the wording.
- [x] In a repo with no UI, design is recorded as not applicable with the reason and isn't asked. A repo with UI files, or
      with files flow can't judge, gets the usual design default. An owner-wide page written in the no-UI
      repo still has no gaps in a UI repo. *Verify:* `run_profile_evals.py`, three fixture repos.
- [x] The opening question is Ben's wording, word for word. *Verify:* `run_profile_evals.py`.
- [x] The safety question names flow and `lib/safety_baseline.py` as the source, lists what the rules block, and says they go
      in the global settings and affect every project. *Verify:* `run_safety_baseline_evals.py`.
- [x] With `keep: plans`, the record is written, and ship's history step says "not kept by this profile" and passes; a profile
      that keeps history still needs an entry. *Verify:* `run_profile_evals.py` runs ship's own gate both ways.
- [x] A `keep:` line flow doesn't understand is a question, never a guess. *Verify:*
      `run_profile_evals.py`.
- [x] With `docs: none`, setup's check, doctor, the resolver and `record.py` each say the record stays in the conversation and
      ends with it. *Verify:* `run_profile_evals.py`.
- [x] Two profiles can't share a pointer: names come from the match, and a save over a different match is refused with nothing
      written. Saving the same match again updates the same pointer. *Verify:* `run_profile_evals.py` saves two profiles.
- [x] `setup.md` says when to run `check` on a new page, and is shorter than before. *Verify:* `run_profile_evals.py` for the
      order; `wc -l` for the length.
- [x] The feedback entry exists, and the PR reports the net line change for the plugin and for evals.
- [x] With `keep: plans`, a spike's answer and a ship follow-up land in the feature record under Decisions, and the searches that
      `exploration` and `documentation` describe find them there. *Verify:* `run_profile_evals.py` checks what the resolver and
      `/flow:ship-spike` tell the agent, and runs both searches. No real spike has been run this way.
- [x] With a file already at the default page path, setup asks whether to use it or pick another name, and leaves it unchanged unless told
      to use it. *Verify:* the recorded live run `live-taken`, answering "another name".
- [x] An existing page with a missing item gets flow's default for it, shown in the summary; after the yes that same page is updated, with
      the user's other lines unchanged. *Verify:* the recorded live run `live-gaps`.
- [x] Saving a page under a new match names any older pointer to that page, and deletes nothing. *Verify:* `run_profile_evals.py`.

### Assumptions

- **HIGH** · The readers of the history and feedback slots are all known. Searched on 2026-12-25: ship, ship-spike and
  orchestrate call the resolver; `review.py` reads the feedback folder only if it exists; `admission.py` reads only
  `flow.config.json`; `exploration`, `documentation` and `plan-discipline` name the slots in prose (the auditor found these).
- **MEDIUM** · A fresh agent follows the new `setup.md` in 3 questions. If it flips: the wording changes until a live run does.
- **MEDIUM** · Phase 3 leaves ship's Steps 3, 4a, 5 and 5b alone. If it flips: rebase, one step at a time.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 3d71c8c | `/flow:critique-plan`: 1 finding, `/flow:audit-plan`: 2; all three fixed in this plan before building |
| build | tests | pass | b21e53d | all 56 eval harnesses exit 0, run by hand: `flow.config.json` has no `preflightCmd`. Four live setup runs are recorded and scored |
| review | correctness | pass | b21e53d | fresh reader: 3 bugs in round 1 and 1 in round 2, all fixed; 2 nits left as follow-ups |
| review | security | pass | b21e53d | fresh reader: nothing found |
| review | accessibility | not needed | b21e53d | no file with an accessibility surface changed |
| review | design | not needed | b21e53d | no UI or asset files in the diff |
| verify | behavior | not needed | b21e53d | platform is library, so there is nothing to run |
| review | coverage | pass | b21e53d | fresh reader: 26 behaviors, all covered, after revision 2 added the four missing lines |
| review | plan match | pass | b21e53d | fresh reader: nothing found in the code; its one nit, an old line count in the PR text, is fixed |

## Decisions

- The suggested `match:` stays the whole owner, as today. The summary shows it, so one reply narrows it.
- `docs: none` stays legal. Turning it into an error would break pages that already say it; saying where the record goes is
  what Ben approved.
- FB-0146 covers "configured by talking to flow" but not where setup starts, so the trial's rule gets its own entry.

- Which docs are kept moved from endings on the `docs:` line to a line of its own during `/simplify`. What the user can choose is the
  same, so that didn't raise the plan's revision.
- Any line that starts with `keep:` counts, even a bullet such as "- Keep: PRs small", which then makes flow ask. Review round 1 suggested
  skipping such bullets, and round 2 showed that skipping also drops real answers without a word. A needless question is the cheaper mistake.

## Open questions

None.
