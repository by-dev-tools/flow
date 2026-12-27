# A second look while iterating, and asks that only need a human

Branch: conductor/followups-fub
Deliverable: a PR
Next: waiting for Ben: merge #213 as it is, though security, coverage and plan match didn't read its last change

## Approvals

- plan revision 1: "Merge 211, then work on the follow ups", Ben, 2026-12-26, passed on by the orchestrator. Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2), by `/flow:critique-plan`, `/flow:audit-plan` and `/flow:gate`. The first two are the row below. The gate says "escalate", because the plan touches the review and ship scripts; the orchestrator's brief of 2026-12-26 settles that: "Plan approved by machine inside Ben's approval".

- plan revision 2: "Yes to revision 2, and to the two field names in pr-body.py.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's. One condition: every place that describes the LOW gate says the same as its "Done means" line. "A LOW that only the person can settle still goes to them; one the agent can settle with work is settled and written down." `docs/workflow.md` belongs to the other worker, so its sentences go to the orchestrator.

- plan revision 3: "Yes to revision 3.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.
- plan revision 4: "Yes to both: a fourth round on only what changed since round three, and plan revision 4", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "if the fourth round finds a blocker, open the PR as a draft that names it. No fifth round."
- the fixes of the fourth round: "Apply the drafted fixes for all four blockers, with the eight checks. Then run one read, on only those fixes", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "If it finds anything, leave the PR as a draft naming it and stop."
- plan revision 5: "Yes, that's what my last message says, including the plan wording that a prototype change to only its approach starts nobody, because autoplan's engineer reads it.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "Two readers, correctness and security, on the fixes only."
- the last change: "take out the two round-three exemptions, don't patch them. When in doubt, a change gets read." and "the person's words count as heard by a reader only when that reader's own report was started after them. Never record them per branch.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "Run correctness only, on just the changes." and "If correctness is clean, leave #213 as a draft that says coverage and plan match didn't re-read this last change".
- the merge of #213 as it is: "1. Yes, if high confidence.", Ben, 2026-12-27, passed on by the orchestrator. The orchestrator read the last change (`heard()` in `review.py`, and `iteration.py`, at 0baddf5) and counts it as high confidence: "it's stricter and touches no leaked-key handling." That second part is the orchestrator's judgment, not Ben's.
- the rebase onto #214: "Yes. Push with --force-with-lease, to conductor/followups-fub only. Then wait for CI to go green, mark #213 ready", the orchestrator, 2026-12-27. More than the one expected line had conflicted; the pull request lists how each was settled.

Revision 2 adds the four "Done means" lines before the last one and rewords the fourth and the eighth, because the review's coverage reader found behavior no line named.

Revision 3 adds the four "Done means" lines before the last one and rewords the two about where a second look starts and an open item with no drafted fix. The second review round's coverage reader found that behavior. It was already built.

Revision 4 adds the "Done means" line about drafting before a hand-over and rewords the two about leaked keys beside a dependency and about autoplan's findings, from the third round. It was already built.

Revision 5 rewords the "Done means" line about a prototype, from the fourth round's one question. The code already did it.

What he asked for, in his words:

- "if I give feedback/iterate after the reviews have already run, I may want a fast way to re-review or get a design/eng/design Eng opinion on changes. I probably shouldn't have to ask for this. If I make a major change through an iteration, it should use the relevant perspectives to make sure the change is properly reviewed. At the same time, I only want to do this when necessary. I don't want to burn tokens or add a lot of time to iteration cycles. This may get caught during shipping anyway, but I want those perspectives on hand when things are changing."
- "when something isn't high confidence, I want you to get it there yourself if you can. If something isn't high confidence and only I can solve it, it makes sense to present that to me. It doesn't make sense to present something to me that isn't high confidence when the reason it isn't high confidence is because you haven't done enough work to figure it out. Only give me things that I need to act on."
- And then: "But don't force it. If something needs me then I'd rather see it. I just don't want to see things where there's an obvious next step for you that doesn't need me that I'm going to ask for anyway"

## Plan (revision 5)

**Mode:** feature · **Surface:** non-visual

Goal. When Ben changes something the reviews already read, the right perspectives read that change without him asking, and a tweak costs nothing. When flow asks him something, only he could have answered it.

**In**

1. **One rule sorts a change** (`skills/review/lib/iteration.py`). It reads a diff and says `ux`, `approach`, both or neither, with the fact behind it. Values and words changed where they stand, or a few lines that add no structure, are a tweak. A kind of change it doesn't know gets its readers.
2. **`review.py pick --iteration`** applies it to what the branch changed since the review last read it, and writes a job for each reader: `design` (the review's own design lens, plus what a design engineer looks for), `ux` and `approach`. The words come from the plan-stage agents' pages, so there is no second copy. Changes that only fix what the review found start nobody, unless the record holds new words from the person, so the loop page has the agent quote their feedback under Decisions first. Tweaks add up on purpose: the change is measured from the last read, so ten small ones that amount to a redesign get read once.
3. **The results are ordinary reports.** `ux` and `approach` were read on the plan, so their reports start at the last review and need no earlier one; `design` continues its own chain. `verdict --iteration` prints their rows for the feature record. `/flow:ship` finds them current and doesn't read that change again. A second look that never ran shows up there as work to do.
4. **A prototype gets the same.** `prototype-gate.py second-look` compares it with the version the person was last shown.
5. **Asks.** `ask.py` takes two more fields. `yours` says why the decision is the person's: an approval, taste, a fact only they have, their account, cost, permanence or risk. `only_you` is needed below high confidence and says what only they can supply. An ask that recommends the agent's own next step is refused, and told to take it. Gate, autoplan, prototype and ship's hand-off follow. A gate escalation whose only red axis is confidence is sent back to be worked on, unless it says what only the person can supply.
6. **Follow-ups handed over:** the three of #208's about `ask.py`; from the orchestrator on 2026-12-26, `as_ask` showing a raw checklist, `unread_ask` saying "1 more" when every name fits, and `review.py` reading a quoted `needs:` as the finding's own (#211). One line each in the history entry.

**Out**

- Any new agent, gate or stop. The person is never asked whether a second look should run.
- Judging whether a person's request was right. The reader judges how it was done.
- Everything else another worker owns: `skills/orchestrate/`, `skills/retro/`, `docs/workflow.md`, `skills/documentation/`, `sanitize_tokens.py`, and `skills/ship/**` apart from `NEXT_MOVE`, `as_ask`, `unread_ask`, `own_ask`, two field names in `pr-body.py`'s list and one sentence of the page, which the orchestrator gave to this branch. Whichever PR merges second rebases.
- The `${CLAUDE_PLUGIN_ROOT:-plugins/flow}` command lines, which the other worker is changing.

### Done means

- [x] A tweak starts no reader; a layout, flow or visual change starts the design and UX readers; a change to approach, data or failure handling starts the staff engineer. *Verify:* `run_review_evals.py`, one case for each, through `pick --iteration` on a repo that was already reviewed.
- [x] Each reader's job names only the files and commits of that iteration, and the approved plan or prototype. *Verify:* `run_review_evals.py` reads the written jobs.
- [x] After a second look, a full `pick` calls the same change `current` for those readers, and `verdict` prints a row for each. A second look that was needed and never ran keeps the review from being clean. *Verify:* `run_review_evals.py`, both ways.
- [x] Fixing what the review found starts no new reader: only a design, UX or engineering reader who found it checks the fix. The person's new words in the record do start them. *Verify:* `run_review_evals.py`, paired.
- [x] A prototype changed after it was shown is sorted the same way, for the two readers a prototype has. A change to only its approach, data or failure handling starts nobody and says so, because an engineer reads the technical plan written from the approved prototype. *Verify:* `run_prototype_gate_evals.py`, a tweak, a moved button and a script that handles a failure.
- [x] The loop page and the review page tell the agent to do this without being asked, and to keep working while the readers read. *Verify:* `run_loop_evals.py`, with the sentence taken out as the planted break.
- [x] An ask that isn't the person's is refused, one below high confidence that doesn't say what only they can supply is refused, and each of the seven reasons still goes through. *Verify:* `run_ask_evals.py`, paired.
- [x] A gate escalation held up only by confidence, or by an axis nobody declared, is sent back; the same one with what only the person can supply goes out. *Verify:* `run_gate_evals.py`, paired.
- [x] Every scripted ask, ship's included, still renders. *Verify:* `run_ask_evals.py`, `run_autoplan_evals.py`, `run_manifest_triage_evals.py`, `run_pr_body_evals.py`.
- [x] The six follow-ups are fixed or marked obsolete. *Verify:* one line each in the history entry, with an eval for each fix.
- [x] The cost of one second look is measured against a full review. *Verify:* token counts from live readers on one change, in the history entry.
- [x] A LOW assumption stops the plan until it is settled. The agent settles it only by writing down what it found. Without `only_you` autoplan stays red and asks nobody; with it, the person is asked. *Verify:* `run_autoplan_evals.py`, both ways, and `run_loop_evals.py` for the sentence, in every place that describes this gate.
- [x] A second look starts from the last full read: a reader who came back unfinished still had the code, another machine takes it from the full review's rows, another branch's reports count for nothing, and before any review nobody starts. When the commit it starts from isn't in this repo: if only the record names it, the whole review runs and no second look; if the saved state does, `ux` and `approach` read the whole branch. *Verify:* `run_review_evals.py`, one case for each.
- [x] A finding about a leaked key is filed as one when it also names a dependency, in either order, quoted or not. So is one that names both after a single `needs:`. A finding about a dependency stays one, whatever line it quotes. *Verify:* `run_review_evals.py`, paired with a dependency alone.
- [x] An open item with no drafted fix recommends holding the merge, or running the check when it needs another machine or another reader, or replacing the key or the dependency elsewhere. Always at high confidence. *Verify:* `run_manifest_triage_evals.py`.
- [x] A leaked key that `ux` or `approach` finds in a second look stays open until the person settles it, also after its line is gone. *Verify:* `run_review_evals.py`, once for each reader.
- [x] A reviewer's decision-required finding, or one that came back after its fix, keeps autoplan red. Without `only_you` nobody is asked: the agent chooses, writes what and why under Decisions and runs the gate again, and never tries the same fix a second time. With it, the person is asked. *Verify:* `run_autoplan_evals.py`, both ways, and `run_loop_evals.py` for the page.
- [x] The agent can name a reader for a tweak with `--also`, and the second look stays open until that reader has read it. *Verify:* `run_review_evals.py`.
- [x] A profile's own check named `ux` or `approach` is refused, and the message suggests another name. *Verify:* `run_review_evals.py`.
- [x] Before it hands over, the agent drafts the fix or the missing line it would recommend for what `ship.py check` lists, so the person gets only the decision. *Verify:* `run_loop_evals.py`, the sentence on the ship page.
- [x] The net line change is reported. *Verify:* `git diff --numstat origin/main...`.

### Assumptions

- **HIGH** · A script can tell a tweak from a major change well enough. On 539 commits of five public repos about half sort as tweaks, which shows a rate and not that each was right; the cases in the evals show that. The review at ship still reads everything. If it flips: the thresholds move, in one file.
- **MEDIUM** · Three readers on a layout change cost much less than a full review. Measured before shipping. If it flips: the thresholds go up. The two stay separate readers (FB-0040).
- **HIGH** · With the rule in item 3, a second look's report can stand for the same lens at ship, because it is written and checked the same way. If it flips: ship reads that change twice.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | e5035e5 | `/flow:critique-plan` and `/flow:audit-plan` read it; what they found is in revision 1 |
| build | tests | not needed | 0baddf5 | flow.config.json has no preflightCmd |
| review | correctness | pass | 0baddf5 | a fresh reader, 4 of 4 files: 12 smaller findings |
| review | security | unknown | 0baddf5 | the code changed after it ran |
| review | accessibility | not needed | 0baddf5 | no file with an accessibility surface changed |
| review | design | not needed | 0baddf5 | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | 0baddf5 | platform is library, so there is nothing to run |
| review | coverage | unknown | 0baddf5 | what it checks against (the plan, or the project's instructions) changed after it ran |
| review | plan match | unknown | 0baddf5 | what it checks against (the plan, or the project's instructions) changed after it ran |

## Decisions

- The three perspectives become readers of the review stage instead of a new stage, so aging, leaked keys, the verdict and the record rows all come with them.
- The design perspective is the review's own design lens with the design engineer's questions added. A separate reader would look at the same pictures twice.
- "Was this the person's feedback?" is read from the state, not judged: the last verdict had nothing to fix, or the record holds words it didn't hold then.

- The plan gate's own line: escalate, because stakes are red (review and ship scripts) and so was confidence before the critique's findings went in. Settled by the brief, quoted under Approvals.
- A reader that came back without finishing still counts as having had the code. Found while measuring: one lens that couldn't finish switched the second look off.
- A commit in the record that this repo doesn't have says nothing about what was read, so the whole review runs. It used to call for every reader.

- The first review round found twelve things to fix, all right, and all fixed with an eval each. The list is in the history entry.
- `secret rotation` wins wherever it is written, quoted or not. The second security read showed that any rule for telling whose words they are can be fooled. So the #211 follow-up is fixed for every other verb, and stays strict for this one.

- The third round found four things to fix. Two were holes in fixes from the round before, both in code that guesses: whose `needs:` a line is, and whether a report answers a request. Both now decide by a rule that can't be fooled: a leaked key or a dependency is never dropped, and a report counts only from the commit that was asked about.
- Three readers cost 62% of a full review on a small app, so the MEDIUM assumption came out wrong there, and the thresholds stay all the same. The review grows with the branch and the second look doesn't (this branch's own first review took 545k tokens), the design read counts at ship, and raising the thresholds would only let bigger changes pass unread.

- The fourth round found four blockers and one question. The orchestrator's rule was a draft that names them and no fifth round, so the pull request opened that way. The orchestrator then allowed the drafted fixes and one read of only those.
- The read of the four fixes found three of them half done, so work stopped, as agreed. Coverage and plan match did not start. The orchestrator then approved one last change: the two exemptions go, and each report keeps the words its reader was started with.

## Open questions
