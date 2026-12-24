## 2026-12-24 — Phase 4: must-run checks live in CI and hooks (SAFETY)

**Branch:** `conductor/phase-4-checks-outside-prompt` · **Program plan:** `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`

**What.** Three rules that lived only in prompts now run where a stale install or a tired context can't skip them.

- **Which flow reviewed this PR** (`dev-docs/check-flow-drift.py`, CI). A PR fails when the flow that ran is more than 3 plugin
  commits behind, or when the PR can't show which one ran.
- **Did this ship finish** (`plugins/flow/hooks/`, a Stop hook in the plugin). A session that ran `/flow:ship` is sent back for
  unpushed commits or failing CI, and never when it's waiting on someone.
- **What an agent never runs** (`plugins/flow/lib/safety_baseline.py`). Force push, `git reset --hard` and `.env` reads are denied in
  this repo; `/flow:doctor` offers the same rules, plus an auto-mode one about tests, for the user's own settings.

### Why the currency hook "didn't converge" #193's host

**It probably did converge, and the report was wrong.**

- #193's row says flow 1.2.0 (`3abc236`) ran. The same PR body says `/flow:audit-coverage` ran twice and `/flow:audit-skips` was
  refused at launch. Those skills were added in #47 and #62, long after 1.2.0 (#8). 1.2.0 can't have run them.
- The host's marketplace copy was at `633dced`, then the head of `main`. So the refresh half of the hook had worked.
- Claude Code's registry keeps one entry per scope and project, in install order. `plugin-provenance.py` and the hook both read entry 0. Reproduced
  with the real CLI in a scratch home: an old project-scope install in another folder, then a user-scope one. `claude plugin update`
  moved the user-scope entry, and flow still printed `1.2.0 (3abc236…)`, the row in #193.
- On such a machine the hook also printed "reported SUCCESS but installed flow is STILL 1.2.0" every session, about a different project's install.

*Not proven:* that Ben's laptop had such an entry. Its registry can't be read from a cloud workspace. `claude plugin list` there settles it: two `flow@flow` blocks, one at 1.2.0.

**Fix.** Both readers pick the entry for this checkout, and say "not verified" when every entry belongs to another project (the orchestrator's
call, for Ben). Order: managed, local, project, user. Measured with user, project and local installs of different versions in one project: Claude Code took
local, and project over user. `managed` first follows its settings order and wasn't measured.

**A separate cause, still open:** a new Conductor workspace's first session loads the flow saved in the image (1.29.0), before the hook runs. The fix is
two setup-script lines, now in `CONTRIBUTING.md`. An organization admin has to paste them.

### Design decisions

1. **"3 releases" became 3 plugin commits.** #199 removed versions, and each release had been one plugin PR. A day limit was rejected: `main` sat
   still for six weeks in November and December. Replayed over the 25 merged PRs whose row names a commit, the rule fails #193 (102 behind), #172 (26) and #190 (4).
   *Tradeoff:* rebasing after the pipeline ran raises the count, so a long-lived PR may have to run ship again. That's right: its reviewers never saw the newer flow.
2. **Counted to where the branch left `main`, not to `main` now.** Otherwise a PR would go red because other PRs merged.
   "On `main`" is tested against `main` as it is now. The PR's recorded base would fail a stacked PR, and a PR that had just followed the check's own advice to update.
3. **The two exempt kinds need more than a title.** `/flow:contribute` needs its label, which only a maintainer can add. A PR from GitHub's Revert button (Ben's call) needs GitHub's title and
   branch name, this repo, and content that is exactly the merged PR taken back out. People push more commits onto revert branches, and title and branch alone would let that new code through.
   Fourteen real reverts from a public repo that squash-merges, and all 5 of our last 25 PRs that still reverted cleanly, came out exempt. It finds the merged commit by the `(#N)` a squash merge
   adds, so a merge commit isn't recognized. `docs: land` PRs were exempt until #202 removed `/flow:land`; docs PRs now go through `/flow:ship` like any other. The check guards against forgetting, not lying: anyone can type a row.
4. **The Stop hook lets go on any doubt.** Ben's rule is that looping a session that is waiting on him is worse than no hook. No word list knows every way to say
   "over to you", so the cap does the real work: one send-back per commit for failing CI, one per branch for unpushed commits, five per session. A wait it misses costs one turn.
   *Tradeoff:* a ship that says "waiting for your review" over failing CI is let go. The PR's own red check still shows.
   Ship itself never pushes a fix for red CI unasked: it drafts the PR, lists the failure and asks. So a draft that lists it counts as waiting, and the
   send-back says to propose the fix, not push it. Only the branch ship ran on counts: the first version sent back
   later local work on another branch and told it to push (found by `/flow:staff-review`). A second failure after an approved fix isn't sent back either while the PR is still that draft.
5. **Facts, not words, decide the merge gate.** "Ready to merge" over failing CI is the claim to send back; over green CI there's nothing to send back. `/flow:flow`, which arrived with #202, ends its merge request with
   "reply with what", which the hook first read as a wait, so it would never have looked at CI. An eval now reads that request from the page itself.
6. **One definition of failing CI.** The hook calls ship's own classifier. It prints how many checks failed, never their names: the repo
   picks those, and Claude reads this text as an instruction (found by `/flow:security-review`).
7. **Commits only, not uncommitted edits.** The hook can't tell the agent's edits from the user's, and "commit your changes" could sweep up someone's work in progress.
8. **The offer always writes to user scope, profile or not.** The spec asked for that under a work profile. One destination is simpler, and it's the only file of the user's own
   where Claude Code reads auto-mode rules.
9. **`--force-with-lease` stays allowed.** `/flow:retro` deletes merged branches with it, and a worker needs it after a rebase.
10. **No repo rule protects this repo's evals.** Claude Code ignores `autoMode` in a repo's settings. A deny on `evals/`, or on `ground_truth.yaml` alone, would stop
    agents adding the fixtures CLAUDE.md requires (found by `/flow:critique-plan`). The rule exists only at user scope, through doctor.
11. **`hooks/default-hooks.json` is gone.** It was a recipe nothing loaded; one of its two hooks warned on a channel nobody reads, and the project template's copy of that one is gone too. The approved inventory turned it into this hook.

**Safety behavior.** *Added:* the deny rules, the Stop hook, the drift check. *Changed:* the version row can now say "not verified" where it named another project's install, and in this
repo the line under it says CI will fail the PR instead of "nothing here blocks this merge".
*Kept:* the currency hook still never runs code from the checkout.

**Verified.** Each check's evals include the case it must catch, and 73 mutations across the three, each breaking one condition, cap or exemption, were all caught.
An earlier count of 52 was partly empty: the copies the hook's mutations ran in lacked a file, so its evals failed with or without one. Every run now starts with an unchanged copy that must pass.
Reverting either reader's fix turns its fixture red. The deny rules were also tried live here, in bypass-permissions mode against a throwaway remote: `push --force`, `push origin +main`, `reset --hard` and a
`.env` read were refused; `--force-with-lease` wasn't. `claude plugin details` lists the hook, and `claude auto-mode config` shows the new rule beside the 72 built-in ones.

**Deletion criteria.** Drift check: installs update themselves with nothing to remember. Stop hook: Claude Code itself won't stop on failing CI. Each deny or auto-mode rule: Claude Code's own
defaults cover it. Each is written in its file.

### Follow-ups

- **Outside contributors have no path through the drift check** but a maintainer running `/flow:ship` on the PR. What `CONTRIBUTING.md` promises people who don't use flow is Ben's call.
- **A revert still fails the deleted-docs check** when it removes the PR's history and changelog files. Whoever reverts adds a `Deletes: <path>` line for each to the PR body and re-runs the job.
- **The Stop hook has no switch of its own.** Turning it off means disabling the plugin or all hooks. Add one if someone asks.
- **Saying no to the safety rules isn't remembered**, so `/flow:doctor` asks again each run. Surfaces when: `skills/doctor/`.
- **Two more readers still take every registry entry:** `audit-skips/SKILL.md` and `lib/profile.py`. And no reader honors `CLAUDE_CONFIG_DIR` for the registry.
- **A project install made in a subfolder, or in another worktree, reads "not verified"** though Claude Code may load it. Surfaces when: `plugin-provenance.py`.
- **The hook's word list is loose on purpose:** "Shipped the reply button" counts as waiting. Tune it from real transcripts. Surfaces when: `hooks/finish-check.py`.
- **Not tried: a real session being sent back.** The evals run the shipped hook command over real git repos with a stub `gh`, but no live Claude session has hit it.
  The first ship after this merges is the test.
- **On Windows, `git` and `gh` might resolve from the repo folder first** (unverified, found by `/flow:security-review`). Surfaces when: flow supports Windows.
