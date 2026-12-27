# Lessons stay private at work, and the second look measures itself (Phase 7b)

Branch: conductor/phase-p7b
Deliverable: a PR
Next: waiting for Ben: merge https://github.com/by-dev-tools/flow/pull/215 as it is, though the coverage, plan match and approach checks didn't read its last change

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-27, passed on by the orchestrator. It answered "Keep the second look as built, and measure it over your first ten or so iterations?" The measurement is what it costs per run and whether it found anything. After about ten runs, the retro reports the hit rate, and if it rarely finds anything, it's cut back to a screen-only version.
- plan revision 2: "Yes to all three, as plan revision 2, recorded as the orchestrator's approval.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "On line 3, make the PR body say that a profile's Adjustments now apply even where the repo has its own flow.config.json, since that's new."
- plan revision 3: "Yes to all three, as plan revision 3, recorded as the orchestrator's approval. Round 3 is the last. If it finds a blocker, open the PR as a draft that names it.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's.
- plan revision 4: "Two readers. Apply both fixes and the two revision-4 lines (recorded as the orchestrator's approval), then have correctness and security read only the fixes. Skip coverage and plan match: I'll check the two new lines against the code myself.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "If both readers are clean, leave #215 as a draft that says coverage and plan match didn't re-read". "a work lesson must never take the public route when any remote is in doubt."

- plan revision 5: "Yes to both: apply the two fixes, and flip the default. Every round found another spelling because anything unrecognized counted as public.", the orchestrator, 2026-12-27. The orchestrator's approval, not Ben's. "New rule: the public route needs certainty. If any profile is saved on this machine and none certainly covers this repo, or any remote is in doubt, ask. Flow's own repo is the only automatic public case. Update the "Done means" line that said a config repo with no matching profile goes straight to a PR, and record it as revision 5, approved by the orchestrator. Pin it with one test per spelling from your list of five, plus one address the list has never seen."

Revision 5 turns the default round: public only when certain. It changes "In" 1 and 2 and the "Done means" lines on home, on doubt and on a personal fork.

Revision 4 adds two lines from the third round's coverage reader, for behavior already built.

Revision 3 adds three more, from the second round's coverage reader. Also already built.

Revision 2 adds the three "Done means" lines before the last one, because the first review round found behavior no line named. It was already built.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2), by `/flow:critique-plan` and `/flow:audit-plan`. The orchestrator's brief of 2026-12-27 says this plan is "approved by machine inside Ben's approval". Answers from the orchestrator are the orchestrator's, not Ben's.

What Ben asked for about lessons, in his words, 2026-12-26: "I don't expect to contribute back to flow from my work profile, at least not regularly. Is there a pathway for Devin/whatever client is using flow to accept and document feedback so that its own flow improves without contributing to the repo directly? Like could this be kept in the personal file that sets the workflow?" The orchestrator proposed routing work lessons to the profile page and folding it into Phase 7. The brief quotes no separate yes to that proposal.

## Plan (revision 5)

**Mode:** feature · **Surface:** non-visual

Goal. A lesson about flow learned at work improves flow there and stays there. After about ten second looks, Ben can see what they cost and how often they found something, and decide whether to cut them back.

**In**

1. **Where a yes goes.** `/flow:retro` § 7 runs `sanitize_tokens.py where` before anything else. Only flow itself goes to a leak-checked PR unasked. When one profile surely covers every address git uses here, also beside a config, the lesson goes on the profile page and no PR is made, unless the page says lessons go to flow or its `commit:` rule lets flow into the repo. Everything else is a question: no profile, two profiles, a profile nobody can read, or any remote no profile surely covers.
2. **A script holds that line.** `sanitize_tokens.py checkout`, the only way to a clone, asks the same question and refuses everywhere but in flow itself, unless `--upstream <file>` carries the page's line that allows it or what the person said. It prints those words back.
3. **What goes on the page.** One heading, `## Adjustments`, by the rule in `documentation` § "Consolidate before you add": sharpen an adjustment that exists before adding one. Something the page can't change, such as a bug in flow's code, is a line that starts `Known issue:` with its workaround. The person can send one upstream later. A page the agent can't edit gets the line handed over to paste, and the retro says it isn't saved.
4. **Flow reads it.** The loop page says adjustments win over flow's own pages, except on the approvals. `review.py` shows them when it asks about the profile, and puts them in every reader's job. When the page is a link, only the agent can read it, so the agent passes them in with `--adjustments <file>`; without that, `pick` says they weren't read and each job tells its reader to open the page for them. Ship reads the whole page first and lets it win, so it needs nothing. `skills/doctor/setup.md` § 3 gets one sentence: keep them, and quote one that answers a question.
5. **The second look counts itself.** `review.py verdict --iteration` prints one line for the look: each reader, what it found to fix or ask, and its tokens. A read that only checks the fix for a reader's own finding is marked "checked its fix": its tokens count, and it isn't a new look. `--tokens design=77k` passes in what the host reported; without it the line says "tokens not reported". The agent keeps the line in the record, under Decisions: reader names, token counts and the number found, nothing else.
6. **The retro reports.** `/flow:retro` § 6 runs `review.py looks` and puts what it prints in the hand-off. It adds the lines up from this repo's records: those on the default branch, or in the profile's docs folder. The count is per repo. Records on a page are passed in as files with `--record`; without them it says "not counted", never "none". Under ten looks it says how many there are. From ten on it gives the hit rate and the cost, and recommends screen-only when fewer than two in ten found something. It says where the numbers come from and what they don't show.

**Out**

- Building the screen-only version. Ben decides that after the numbers.
- `skills/gate/`, `skills/ship/`, `skills/doctor/`, `lib/profile.py`, `lib/safety_baseline.py`: `[w:p7a]`'s. The one sentence in `skills/doctor/setup.md` is allowed.
- Reading token counts out of a host's own transcripts. That works on one host only.

### Done means

- [x] At work (a profile whose `commit:` rule keeps flow out), no clone is made and the script names the page. With the person's words or the page's own line in `--upstream`, it clones as today. *Verify:* `run_retro_question_evals.py`, paired.
- [x] Flow's own repo is the only one whose lessons go to a PR unasked. A repo with its own `flow.config.json` and no matching profile asks, whether or not a profile is saved, and after a yes the PR route is as it was. *Verify:* `run_retro_question_evals.py`, paired.
- [x] A repo with a config that a work profile also matches is treated as work. *Verify:* `run_retro_question_evals.py`, paired with the same repo without the profile.
- [x] When flow isn't certain whose project it is (no profile, two profiles, one that can't be read, a remote that no profile surely covers, or a lookup that fails), nothing is cloned and it says why. *Verify:* `run_retro_question_evals.py`, one case for each: the five addresses that used to count as public, one that no list here has held, and the same owner and name on two hosts. Each address is tried alone and beside a remote a page surely covers.
- [x] The retro's page writes the lesson under `## Adjustments` by the consolidate rule, writes a bug as a known issue with its workaround, and says when a line couldn't be saved. *Verify:* `run_retro_question_evals.py`, each sentence taken out as the planted break.
- [x] An adjustment reaches every reader's job, and is listed when the review asks about the profile, also when it holds none of the words the review looks for. Without the heading, the job says nothing about it. For a linked page, the lines passed in reach the job, and without them `pick` and the job both say they weren't read. *Verify:* `run_review_evals.py`, paired.
- [x] One adjustment changes what flow does. *Verify:* one live reader on the same change with and without it, in the history entry.
- [x] Setup keeps the adjustments, and a page that has them checks the same as one without. *Verify:* `run_profile_evals.py`, the sentence and the check.
- [x] The loop page tells any agent to follow the adjustments, except on the approvals. *Verify:* `run_loop_evals.py`.
- [x] A second look prints one line with its readers, what each found and its tokens; a count nobody passed in says so; running the verdict again prints the same line; a tweak prints none. *Verify:* `run_review_evals.py`.
- [x] A read that only checks a fix isn't counted as a look, and its tokens still count. *Verify:* `run_review_evals.py`.
- [x] Under ten looks the count is all that's said. From ten on, one in ten recommends screen-only and two in ten doesn't. *Verify:* `run_review_evals.py`, at 9 and 10 looks and on both sides of the line.
- [x] The retro runs the count and puts it in its hand-off. *Verify:* `run_retro_question_evals.py`, with the call taken out as the planted break.
- [x] Records the script can't read are reported as not counted, and the same records passed in are counted. *Verify:* `run_review_evals.py`, paired.
- [x] The report says where the numbers come from and how exact they are. *Verify:* `run_review_evals.py` for the sentence; the claim itself is measured against a reader's own transcript, in the history entry.
- [x] When the count recommends cutting back, that is what the retro recommends in its question, unless the person already said to keep it. *Verify:* `run_retro_question_evals.py`, with that sentence taken out as the planted break.
- [x] A token count that can't be placed (badly written, or for a reader who hasn't reported) is said and left out, and the findings still print. *Verify:* `run_review_evals.py`, one case for each.
- [x] A profile that fits any of a repo's remotes keeps its lessons from going out unasked, also through an SSH alias or a personal fork, where flow asks and names the page. Flow follows that page's adjustments even when the repo has its own config. A saved profile nobody can read means asking. *Verify:* `run_retro_question_evals.py` and `run_review_evals.py`, one case for each.
- [x] Adding, changing or removing an adjustment sends the code reviewers back to read again, because it is part of what they check against. *Verify:* `run_review_evals.py`.
- [x] When flow can't tell which profile applies beside a repo's own config, the review says that no adjustment reaches the readers, and why. *Verify:* `run_review_evals.py`, two profiles, one that can't be read, and one page that surely fits beside another that may.
- [x] In the count, a later line for the same commit replaces the earlier one, a look no reader finished isn't counted, and a read done again needs its own token count. *Verify:* `run_review_evals.py`, one case for each.
- [x] In a repo with its own config only records on the default branch are counted; in a profile's docs folder all are. *Verify:* `run_review_evals.py`, a record on an unmerged branch and the same count without it, and a docs folder.
- [x] `--adjustments` is refused, with the reason, when flow can read the page itself or no profile covers the repo. *Verify:* `run_review_evals.py`, one case for each.
- [x] The net line change is reported. *Verify:* `git diff --numstat origin/main...`.

### Assumptions

- **HIGH** · `profile.py find` tells the three cases apart: it prints CONFIG, PROFILE or ASK and exits 0 or 3. Read in the code.
- **HIGH** · Ship needs no change to follow the adjustments: its page says the profile page wins over every step and is read first.
- **HIGH** · The token count a host shows is good enough to compare looks, and isn't what was billed. Measured on two readers: Claude Code showed 36,605 and 37,081, which is exactly each one's last call; all four calls of each add up to 136,630 and 137,194, of which 98,439 and 105,111 were re-read from the cache. It was MEDIUM until then, so the report now says what the number leaves out.
- **HIGH** · Runs add up in the feature record, because `.flow/` and a cloud machine's home folder don't outlast a workspace, and merged records stay on the default branch. The orchestrator agreed (below).

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 3fc6c23 | `/flow:critique-plan` and `/flow:audit-plan` read it; all seven findings are settled in this revision |
| build | tests | not needed | a5a98b1 | flow.config.json has no preflightCmd; all 49 eval suites pass |
| review | correctness | pass | a5a98b1 | a fresh reader, 5 of 5 files: 9 smaller findings |
| review | security | pass | a5a98b1 | a fresh reader, 5 of 5 files: nothing found |
| review | accessibility | not needed | a5a98b1 | no file with an accessibility surface changed |
| review | design | not needed | a5a98b1 | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | a5a98b1 | platform is library, so there is nothing to run |
| review | coverage | unknown | a5a98b1 | what it checks against (the plan, or the project's instructions) changed after it ran |
| review | plan match | unknown | a5a98b1 | what it checks against (the plan, or the project's instructions) changed after it ran |
| review | approach | unknown | a5a98b1 | it never ran |

## Decisions

- The clone step refuses, not only the page's text, because this is what keeps a work lesson out of a public repo and an agent can skip a sentence.
- Public needs certainty (revision 5). The first four rounds each found another address that slipped through, because whatever flow didn't recognize was public. Cost: one question in every home repo that no profile covers, each time the retro gets a yes. A home profile whose page says lessons go to flow saves it.
- "Flow's own repo is the only automatic public case" is taken word for word, so a repo with a config asks also when no profile is saved on the machine.
- A remote nothing covers is a doubt, so a personal fork of a work repo now asks and names the work page, where it used to go straight to that page.
- The brief put the measurement "outside the repo, next to the review's own reports". A branch gets one to three second looks and that folder goes with the workspace, so it would never reach ten. The orchestrator's answer, not Ben's, 2026-12-27: "1: record. 'Outside the repo' was my wording, meant for work repos." "Keep the line to reader names, token counts and the number found". Cost: the count is per repo, and the agent has to copy the line.
- The sentence in `skills/doctor/setup.md`: "yes, add that sentence to setup.md section 3", the orchestrator's answer, not Ben's, 2026-12-27.
- A profile that matches wins over a repo's config for this one question. `profile.py find` lets the config win, which is right for how flow works in the repo and wrong for what may leave it.
- "Rarely" is fewer than two looks in ten. Ten looks is a small sample, so the report gives the counts beside the rate.

## Open questions
