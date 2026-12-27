# Lessons stay private at work, and the second look measures itself (Phase 7b)

Branch: conductor/phase-p7b
Deliverable: a PR
Next: plan pass, then build

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-27, passed on by the orchestrator. It answered "Keep the second look as built, and measure it over your first ten or so iterations?" The measurement is what it costs per run and whether it found anything. After about ten runs, the retro reports the hit rate, and if it rarely finds anything, it's cut back to a screen-only version.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2), by `/flow:critique-plan` and `/flow:audit-plan`. The orchestrator's brief of 2026-12-27 says this plan is "approved by machine inside Ben's approval". Answers from the orchestrator are the orchestrator's, not Ben's.

What Ben asked for about lessons, in his words, 2026-12-26: "I don't expect to contribute back to flow from my work profile, at least not regularly. Is there a pathway for Devin/whatever client is using flow to accept and document feedback so that its own flow improves without contributing to the repo directly? Like could this be kept in the personal file that sets the workflow?" The orchestrator proposed routing work lessons to the profile page and folding it into Phase 7. The brief quotes no separate yes to that proposal.

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

Goal. A lesson about flow learned at work improves flow there and stays there. After about ten second looks, Ben can see what they cost and how often they found something, and decide whether to cut them back.

**In**

1. **Where a yes goes.** `/flow:retro` § 7 runs `profile.py find` before anything else. A repo with its own `flow.config.json`, and flow itself, keep today's route: a leak-checked PR. Under a profile the lesson goes on the profile page and no PR is made, unless the page says lessons go to flow or its `commit:` rule lets flow into the repo. When neither exists, or two profiles match, flow doesn't know whose project it is, so it asks.
2. **A script holds that line.** `sanitize_tokens.py checkout`, the only way to a clone, refuses under a profile or when it can't tell, unless `--upstream "<words>"` carries the page's line that allows it or what the person said. It prints those words back.
3. **What goes on the page.** One heading, `## Adjustments`, by the rule in `documentation` § "Consolidate before you add": sharpen an adjustment that exists before adding one. Something the page can't change, such as a bug in flow's code, is a line that starts `Known issue:` with its workaround. The person can send one upstream later. A page the agent can't edit gets the line handed over to paste, and the retro says it isn't saved.
4. **Flow reads it.** The loop page says adjustments win over flow's own pages, except on the approvals. `review.py` shows them when it asks about the profile, and puts them in every reader's job. Ship reads the whole page first and lets it win, so it needs nothing. Setup gets one sentence, if the orchestrator allows it.
5. **The second look counts itself.** `review.py verdict --iteration` prints one line for the look: each reader, what it found to fix or ask, and its tokens. A read that only checks the fix for a reader's own finding is a "Fix check": its tokens count, and it isn't a new look. `--tokens design=77k` passes in what the host reported; without it the line says "tokens not reported". The agent keeps the line in the record.
6. **The retro reports.** `review.py looks` adds the lines up. Under ten looks it says how many there are. From ten on it gives the hit rate and the cost, and recommends screen-only when fewer than two in ten found something. It says where the numbers come from and what they don't show.

**Out**

- Building the screen-only version. Ben decides that after the numbers.
- `skills/gate/`, `skills/ship/`, `skills/doctor/`, `lib/profile.py`, `lib/safety_baseline.py`: `[w:p7a]`'s. One sentence in `skills/doctor/setup.md` waits for the orchestrator's yes.
- Reading token counts out of a host's own transcripts. That works on one host only.

### Done means

- [ ] At work (a profile whose `commit:` rule keeps flow out), no clone is made and the script names the page. With the person's words or the page's own line in `--upstream`, it clones as today. *Verify:* `run_retro_question_evals.py`, paired.
- [ ] At home (flow itself, or a repo with `flow.config.json`), the PR route is as it was. *Verify:* `run_retro_question_evals.py`, both kinds.
- [ ] When flow can't tell whose project it is (no profile and no config, two profiles, or a lookup that fails), nothing is cloned and it says why. *Verify:* `run_retro_question_evals.py`, one case for each.
- [ ] The retro's page writes the lesson under `## Adjustments` by the consolidate rule, writes a bug as a known issue with its workaround, and says when a line couldn't be saved. *Verify:* `run_retro_question_evals.py`, each sentence taken out as the planted break.
- [ ] An adjustment reaches every reader's job, and is listed when the review asks about the profile, also when it holds none of the words the review looks for. Without the heading, the job says nothing about it. *Verify:* `run_review_evals.py`, paired.
- [ ] One adjustment changes what flow does. *Verify:* one live reader on the same change with and without it, in the history entry.
- [ ] The loop page tells any agent to follow the adjustments, except on the approvals. *Verify:* `run_loop_evals.py`.
- [ ] A second look prints one line with its readers, what each found and its tokens; a count nobody passed in says so; running the verdict again prints the same line; a tweak prints none. *Verify:* `run_review_evals.py`.
- [ ] A read that only checks a fix isn't counted as a look, and its tokens still count. *Verify:* `run_review_evals.py`.
- [ ] Under ten looks the count is all that's said. From ten on, one in ten recommends screen-only and two in ten doesn't. *Verify:* `run_review_evals.py`, at 9 and 10 looks and on both sides of the line.
- [ ] The report says where the numbers come from and how exact they are. *Verify:* `run_review_evals.py` for the sentence; the claim itself is measured against a reader's own transcript, in the history entry.
- [ ] The net line change is reported. *Verify:* `git diff --numstat origin/main...`.

### Assumptions

- **HIGH** · `profile.py find` tells the three cases apart: it prints CONFIG, PROFILE or ASK and exits 0 or 3. Read in the code.
- **HIGH** · Ship needs no change to follow the adjustments: its page says the profile page wins over every step and is read first.
- **MEDIUM** · The token count a host shows for a reader is close enough to compare runs. Measured before shipping. If it flips: the report says what the number leaves out.
- **MEDIUM** · Runs add up in the feature record, because `.flow/` and a cloud machine's home folder don't outlast a workspace. Asked of the orchestrator on 2026-12-27. If it flips: the same line goes to a file under `~/.claude/plugins/data/flow/`.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

- The clone step refuses, not only the page's text, because this is what keeps a work lesson out of a public repo and an agent can skip a sentence.
- With no profile and no config, today's route would open a public PR. Now it asks. That is stricter than the brief's "at home" and "at work", which leave this case open.
- "Rarely" is fewer than two looks in ten. Ten looks is a small sample, so the report gives the counts beside the rate.

## Open questions
