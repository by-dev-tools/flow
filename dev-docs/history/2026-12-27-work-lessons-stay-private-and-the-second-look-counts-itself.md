## 2026-12-27 — SAFETY: work lessons stay on the profile page, and the second look counts itself

**Branch:** `conductor/phase-p7b` · **Plan:** `dev-docs/plan/conductor-phase-p7b.md`

`SAFETY` because it changes what may leave a work repo.

**What.** A yes to the retro's question about flow no longer means a public pull request everywhere. Under a profile the lesson is written on the profile's page, under `## Adjustments`, and flow follows it from
there. Each second look leaves one line in the feature record with its readers, tokens and finds, and the retro adds them up.

**Why.** Ben, 2026-12-26: "I don't expect to contribute back to flow from my work profile, at least not regularly. Is there a pathway for Devin/whatever client is using flow to accept and document feedback so
that its own flow improves without contributing to the repo directly?" On the second look he answered "1. Yes" to keeping it as built and measuring it over about ten runs.

**Decisions, and what each cost**

- **The clone refuses, not only the page's text.** `sanitize_tokens.py where` says `PR`, `PAGE` or `ASK`, and `checkout` asks it again. The way past is `--upstream` with a file that
  holds the page's line that allows it or the person's words, which it prints back. A file, because text on a command line in double quotes runs what sits in backticks. Cost: nothing checks that those words were really said.
- **A profile that matches wins here, even beside a repo's own config.** `profile.py find` lets the config win, which is right for how flow works in the repo and wrong for what may leave it. The plan's audit found this.
  Every remote counts, not only `origin`. Flow follows that page's adjustments beside a config too; the config still decides everything else.
- **Public needs certainty.** Only flow's own repo goes to a pull request unasked. A lesson goes on a page when one profile surely covers every address git uses in the repo. Everything else is a question, a repo with its own
  config included. Cost: one more question in every home repo without a profile, and a personal fork of a work repo now asks where it used to pick the work page. A home profile whose page says lessons go to flow saves the question.
- **The script doesn't judge a `commit:` rule.** Any matching profile stops the clone, and the agent reads whether the page allows more. Guessing what prose means could leak.
- **A page that is a link** can only be opened by the agent, so it passes the lines in with `--adjustments <file>`. Until it does, `pick` and every job say that nobody read them.
- **The count lives in the feature record,** not beside the review's reports as the brief said: that folder goes with the workspace, and a branch has one to three second looks, so it would never reach ten. The
  orchestrator agreed. Cost: the count is per repo, and the agent has to copy the line.
- **Checking a reader's own fix isn't a look.** Counting it would push the rate down with reads that are expected to find nothing. Its tokens still count.
- **"Rarely" is fewer than two in ten.** With ten looks that is a rough line, so the report gives the counts and calls the sample small. It recommends; Ben decides.

**One adjustment, on and off.** The same change (a delete button, `IconButton` with no label) went to two fresh accessibility readers. One job carried the line "Don't report a missing label on it", because the
build adds one. Without the line the reader's first finding was a blocker for the missing name. With it, that was gone, and the reader said it had left it out because of the profile. Both raised the same two questions
about focus and undo. One run each.

**What the token number is.** For those two readers Claude Code showed 36,605 and 37,081. Their transcripts show that is the size of the last call. All four calls of each add up to 136,630 and 137,194, and 98,439 and
105,111 of that was re-read from the cache. So the number compares one look with another and isn't a bill. The same holds for the 56k, 130k and 186k in `2026-12-26-a-second-look-while-iterating.md`.
Other hosts may count another way.

**What the review changed.** The first round found four things that had to be fixed, all in what I had not thought to test: a work repo whose `origin` is a personal fork or an SSH alias was treated as public, and so was one
whose profile couldn't be read; a lesson saved on the page was never followed when the repo had its own config; and a reader who finished an older look late erased what the others had found in it. Each has a test now, and each
fix was undone in a copy to see its test fail.

The second round found that the fix for aliases had gone the wrong way: it rewrote the repo's address and not the profile's own line, so a page saved in the form setup suggests stopped matching. Three readers found it
on their own. The answer is not a longer list of spellings. When the owner and name fit and only the host doesn't, flow asks. It also found that an amended commit turned the review's own report into a second look, so a second
look is now marked when its reader is started.

**The third round** was agreed to be the last, and it found two more things to fix, both in rare cases and both from this branch's own changes:

- With a personal `origin` and a work remote written with an SSH alias that has no dot (`work:`), a profile that covers the first hides the doubt about the second. The lesson then lands on the personal page, or goes out
  if that page allows it.
- Some reads the ordinary review starts are written down as second looks, which pushes the hit rate the wrong way.

The pull request opened as a draft that named them. The orchestrator then had both fixes applied, and read by correctness and security only. A second look is now marked only when `pick --iteration` starts it, and that one held.
Coverage and plan match did not read this last change; the orchestrator took on checking the two plan lines it added.

**The fourth read** found that the first fix covered less than it said, and the draft named both problems:

- When a personal and a work profile cover the same owner and repo name on two hosts, the personal one's match still settled the doubt about the work one. `where` answered `PAGE` and named only the personal page. Correctness called it
  a blocker, security a smaller finding.
- In a repo with its own config, the readers still got the personal page's adjustments, with no warning, while the retro asked.

**Then the default was turned round.** Each round had found another spelling that slipped through, because beside a repo's own config whatever flow didn't recognize was public. Five more did the same: Azure DevOps written the
other way round (two cases), `/scm/` in the address, an SSH alias with a dot, and a remote that is only a folder. Listing spellings could not end that. The orchestrator's answer, not Ben's: "the public route needs certainty". So `where`
no longer looks for signs of work. It looks for proof that a page covers every remote, and asks without it. Each of the five has a test, and so has an address no list here has held (`codecommit::`), alone and beside a remote that a page surely
covers. The readers' page follows the same doubt, so both problems above are closed too.

**The fifth read,** by correctness and security only, found nothing that blocks. Coverage, plan match and the read for approach did not read this change; the orchestrator took on checking the plan lines.

**Size.** 910 lines added and 48 removed: the plugin 324 and 30, its evals 372 and 13, docs 214 and 5. More than hoped. Most of the plugin's part is telling whose project a repo is, and the count.

**Adding or changing an adjustment makes every reader read again,** because it is part of what they check against. That is right for a rule, and it costs a review if someone edits the page mid-branch.

### Follow-ups

- **`ASK` can offer a way that leads nowhere.** The reason may name no page, or only one that can't be opened. And setup tells a repo with its own config to stop, so "set up a profile first" fails there. Surfaces when:
  `plugins/flow/skills/retro/SKILL.md`, `plugins/flow/skills/doctor/setup.md`
- **A linked page's lines passed in with `--adjustments` stay in the jobs** when a second remote later puts the page in doubt, while `pick` says no line reaches the readers. Passing them again is refused with the wrong reason. Surfaces when:
  `plugins/flow/skills/review/lib/review.py`
- **A second `url` that git ignores isn't looked at.** When a remote has a `pushurl` too, `git remote -v` leaves the second `url` out. With flow's address in the other two, `where` says `PR`. Very unusual, and older than this change.
  Surfaces when: `plugins/flow/scripts/sanitize_tokens.py`
- **No test covers one profile that surely fits one remote and only may fit another** (`work:samdoe/app.git` beside `github.com/samdoe/app`). The code asks there today. And when git rewrites the only remote's address, the reason speaks of
  an "other remote" that doesn't exist. Surfaces when: `plugins/flow/scripts/sanitize_tokens.py`
- **When a repo has its own config and its address is spelled in a way its profile doesn't recognize,** the readers don't get that page's adjustments and nobody says so. The retro does ask there. Surfaces when:
  `plugins/flow/scripts/sanitize_tokens.py`
- **A token count can land on the wrong read** when the fix for a second look's finding is read through a plain `pick`: the older count is replaced and nothing says so. The hit rate stays right, the cost doesn't. Surfaces when:
  `plugins/flow/skills/review/lib/review.py`
- **`pick --iteration --again design` reads the whole branch,** and what it finds in older code counts for the second look. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- **`--adjustments` can lose lines without a word** when the file says `##Adjustments` with no space, or has lines above a later `### Adjustments` heading. Surfaces when: `plugins/flow/skills/review/lib/review.py`

- **Beside a repo's own config, ship doesn't name the profile's page,** so only the loop page and the reviewers bring its adjustments in there. Ship is the other worker's in this phase. Surfaces when: `plugins/flow/skills/ship/SKILL.md`

- **Nothing enforces "screen only" yet.** If the rate comes out low and Ben says yes, that is a small change to `SECOND` in `review.py`. Surfaces when: `plugins/flow/skills/review/lib/review.py`
