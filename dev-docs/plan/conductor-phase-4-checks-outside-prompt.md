# Must-run checks live in CI and hooks (Phase 4)

Branch: conductor/phase-4-checks-outside-prompt
Deliverable: a PR
Next: waiting for Ben: merge the pull request?

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22 — his decision 2 hands each phase's plan to the machine checks; `/flow:critique-plan` and `/flow:audit-plan` stood in (rows below).

  Added since, by the orchestrator on Ben's behalf: the version-reader fix in `ship/lib/plugin-provenance.py`; dropping the `docs: land`
  exemption ("Your plan is approved. Drop the landing-PR exemption"); and exempting GitHub's Revert PRs ("Ben said yes to exempting
  GitHub's 'Revert' PRs from the drift check"), including the content check.

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

Program: [Phase 4](../handoffs/2026-12-22-model-era-workflow-refresh.md). Moved here from `dev-docs/plan.md` when #202 made records per branch.

**Goal.** Three checks that today depend on a prompt being read move to places a stale install or a tired context can't
skip: which flow reviewed a PR, whether a ship really finished, and the commands an agent must never run.

**In scope**
1. *Diagnosis: why the currency hook "didn't converge" #193's host.* Findings so far:
   - #193's row says flow 1.2.0 (`3abc236`) ran. The same PR body says `/flow:audit-coverage` ran twice and
     `/flow:audit-skips` was refused at launch. Neither skill exists in 1.2.0, so 1.2.0 isn't what ran.
   - Both flow readers (`plugin-provenance.py` and the hook) take the **first** entry Claude Code's registry lists for flow.
     The registry keeps one entry per scope and project. Reproduced with the real CLI: an old project-scope install
     elsewhere on the machine, plus a current user-scope one, gives exactly #193's row, and `claude plugin update`
     never touches the other project's entry.
   - Not proven: Ben's laptop registry can't be read from here. A separate, real cause exists on Conductor cloud:
     the image carries 1.29.0 and the hook runs after the first session has loaded.
   *Fix:* both readers pick the entry that applies to this checkout, and say "not verified" when none does. Order: managed, local,
   project, user. The last three are measured: with all three installed for one project, Claude Code loaded local, and project over
   user. `plugin-provenance.py` sits in `ship/`; the orchestrator approved the change, in its own commit.
2. *Drift check in CI.* `dev-docs/check-flow-drift.py`, a step in the required `security` job beside the deleted-docs
   check. It reads the version row from the live PR body and passes when that commit is on `main` and at most **3
   plugin commits** (commits touching `plugins/flow`) behind the point the branch left `main` (as `main` is now, so a stacked PR or a re-run isn't failed for its old base). No row, `UNKNOWN`, a bare version number
   with no commit, or a commit that isn't on `main` all fail as "not verified". `/flow:contribute` PRs (title and label) pass with a note, and so does a PR from
   GitHub's Revert button (title, branch, same repo) while its content is exactly the merged PR taken back out. Skipped in the merge queue. The job's checkout
   gets the full history, which counting commits needs.
   For cloud workspaces: the two setup-script lines go in `CONTRIBUTING.md`; a Conductor admin has to paste them.
3. *Stop hook.* `plugins/flow/hooks/hooks.json` (which Claude Code loads by itself) and `finish-check.py`. It acts only in a session
   that ran `/flow:ship` or `/flow:ship-spike`, and sends it back (exit 2) for commits that aren't pushed or for failing CI on the open PR of the branch ship ran on. Later work on
   another branch is left alone.
   It lets the session stop when: background work or a wake-up is pending; the last message asks a question, waits on a person, or states a blocker; the PR is merged or
   closed, or is a draft in which ship already listed the failing CI for the user to decide; it already sent the session back for this same state, or 5 times in all; or `gh`, the network or its own state file isn't available
   (it says why). CI status comes from `ship-readiness.py`'s existing classifier, so there is one definition of "failing".
   `hooks/default-hooks.json`, the opt-in recipe nothing loaded, is deleted (the approved inventory turns it into this hook).
4. *Safety baseline.* One list, `plugins/flow/lib/safety_baseline.py`: deny force push (not `--force-with-lease`),
   `git reset --hard`, and reading `.env` files; and one auto-mode rule against weakening acceptance tests to make them pass.
   `/flow:doctor` reports what's missing and offers to add it. On a yes it merges into the **user's** settings
   file, with or without a profile, and never into a repo. This repo's `.claude/settings.json` carries the same deny
   rules.

**Out of scope:** the skills the brief reserves (`ship`, `ship-spike`, `prototype`, `autoplan`, `verify-build`, `audit-coverage`, the
review skills, `skills/flow/`); deleting any ship prose (Phase 6 does that and cites these checks); Phase 7's merge
deny rule; `CLAUDE.md`'s layout table (rows listed in the PR body); uncommitted edits in the Stop hook (it can't tell
the agent's from the user's).

**Three departures from the spec's wording**
- "3 releases behind" becomes "3 plugin commits behind": #199 removed versions, and each release was one plugin PR.
- "Acceptance tests not agent-editable" is an auto-mode rule at user scope, not a repo rule. Claude Code ignores `autoMode` in a repo's
  settings, and a deny on `evals/`, even on `ground_truth.yaml` alone, would stop agents adding the fixtures CLAUDE.md requires.
- "No force push" allows `--force-with-lease`. `/flow:retro` deletes merged branches with it, and a worker needs it after a rebase.

### Done means

- [x] **A PR whose pipeline ran 4 or more plugin commits behind fails CI; 3 behind passes.** *Pinned by:*
      `check-flow-drift.py --selftest`, on a fixture repo with real commits.
- [x] **A PR with no version row fails, and so do `UNKNOWN`, a bare version, an unknown commit, a commit not on `main`, and a row inside a hidden
      comment.** *Pinned by:* the same selftest's fixtures.
- [x] **A `/flow:contribute` PR passes with a one-line note.** *Pinned by:* the same selftest's fixtures; paired with a contribute title with no label, which
      fails, as does a `docs: land` PR.
- [x] **A PR from GitHub's Revert button passes with a note, also when its long title was cut short or `main` was merged in.** *Pinned by:* the same selftest's
      fixtures; paired with nine look-alikes that fail: more code pushed onto the revert, a revert's title and branch on other code, a PR number `main` doesn't
      have, an ordinary branch, another title, a fork, a deleted fork, a PR that only mentions the number, and a conflict resolved by hand.
- [x] **A "ready to merge" message in `/flow:flow`'s own words over failing CI is sent back.** *Pinned by:* `run_finish_check_evals.py`, reading the words from the page;
      paired with green CI, and with real questions close to those words, which stop.
- [x] **A tag named like `main`, or like the commit in the version row, doesn't stand in for it.** *Pinned by:* the drift check's selftest.
- [x] **The merge-queue run skips the check, and a normal PR run doesn't.** *Pinned by:* the same selftest's fixtures, reading the step's `if:` in
      `ci.yml`; paired with the step being present in a required job whose checkout fetches full history.
- [x] **A drift check that can't run (unreadable PR data, a git error) fails the job with its own "could not run" message.** *Pinned by:* the same selftest's fixtures.
- [x] **The line under the version rows says CI can block the PR in flow's own repo, and that nothing blocks the merge anywhere else.** *Pinned by:*
      `run_plugin_provenance_evals.py`, both cases.
- [x] **`hooks/default-hooks.json` is gone, nothing shipped points at it, and the release note says copied hooks keep working.** *Pinned by:*
      `run_finish_check_evals.py`, a sweep of the plugin, template and docs. The release note is read by eye.
- [x] **The check reads the row flow really writes.** *Pinned by:* the same selftest's fixtures, rendering a row through `plugin-provenance.py`.
- [x] **On a machine with several flow installs, both readers name the one this checkout uses.** *Pinned by:*
      `run_plugin_provenance_evals.py`: two projects in the registry with the wrong one first, all three scopes at once in every order, and no matching entry, which
      reads "not verified".
- [x] **A ship session with failing CI is sent back with exit 2 and told how to see what failed (not the check names: the repo picks those, and Claude would read them as an instruction); so is one with unpushed commits.** *Pinned by:*
      `run_finish_check_evals.py`, running the shipped hook command with a stub `gh` and real git repos.
- [x] **Each waiting case stays stopped, over the same failing CI:** a plan or prototype approval, a merge decision, a question, a stated
      blocker, a draft that already lists the failure or has no not-ready list at all (a spike's), running background work, a scheduled wake-up. *Pinned by:* the same harness's fixtures, each paired with the message minus its wait, which is sent back.
- [x] **A ship that is pushed and green, whose checks are still running, or whose PR is merged or closed (even with failing CI or a later commit), stays stopped.** *Pinned by:* the same harness's fixtures.
- [x] **Work after the ship on another branch, or on the default branch, is left alone.** *Pinned by:* the same harness's fixtures, eight sequences of branches.
- [x] **A waiting message in words the hook doesn't know costs one extra turn at most.** *Pinned by:* the same harness's fixtures: second stop, same state, stays stopped; a new
      commit that is still red is sent back again, up to 5.
- [x] **With no `gh`, no network or an unwritable state file, the session stops and the reason is shown.** *Pinned by:* the same harness's fixtures.
- [x] **A session that never ran ship is left alone, silently, and `gh` is never called.** *Pinned by:* the same harness's fixtures.
- [x] **A planted force push, `git reset --hard` and `.env` read are each blocked in this repo.** *Pinned by:* `run_safety_baseline_evals.py`, matching this
      repo's `settings.json` by Claude Code's documented rules: every deny rule has a command only it blocks, and an allowed neighbour
      (`git push`, `--force-with-lease`, `git reset --soft`, `.env.example`). *Verify:* live attempts in this workspace against a throwaway remote.
- [x] **Doctor's offer writes only to user scope, keeps what is there, and changes nothing until told to.** *Pinned by:* the same harness's fixtures: `check` writes nothing; `apply`
      keeps existing keys, adds every deny rule and the auto-mode rule (beside `$defaults`) once, refuses a file it can't parse or one inside the repo, and leaves a fixture work repo with a profile clean.
- [x] **The net line change is reported, plugin and evals separately.** *Verify:* line counts from the diff, in the PR body.
- [x] **Every check names what would delete it.** *Verify:* a "Deletion criterion" line in each check's script and beside the deny list's source, read in the diff.

### Visual-walk: N/A — no UI. Hooks, CI, Python helpers, docs

### Assumptions

- **MEDIUM** · N = 3 plugin commits. It keeps the spec's number in the unit that replaced releases; replayed over the
  25 merged PRs whose row names a commit (#172 to #201), it fails #193 (102 behind), #172 (26) and #190 (4, one over). Rebasing after the pipeline ran raises the
  count, which is right: those reviewers never saw the newer flow. #185 ran the pipeline but wrote prose instead of the row, and would fail too. That is intended: the
  fix is to put the row back. A day limit was rejected: `main` sat still for six weeks in November, so days don't measure drift. *If it flips:* one constant.
- **MEDIUM** · #193's cause. The mechanism is reproduced; that it was *this* machine's state is inferred. *If it flips:* the reader fix is still
  correct, and the CI check still catches a really stale run.
- **MEDIUM** · recognising "waiting" from the last message. No word list is complete, so the cap does the real work. *If it flips:*
  switch the default so only a message claiming to be finished is sent back.
- **HIGH** · `hooks/hooks.json` loads by itself, exit 2 on Stop continues the session, and `autoMode` in repo settings is ignored. All three are
  in Claude Code's current docs; the first is also measured: `claude plugin details` on a scratch copy lists `Hooks (1)  Stop`.
- **HIGH** · GitHub names a revert's branch `revert-<number>-…` and starts its title `Revert "`. Seen on every GitHub-made revert looked at in four public repos. *If it flips:*
  reverts need a version row again, which is the safe side.

### Risks

- **A stuck loop in someone else's session.** One send-back per state, five per session, and any doubt lets it stop.
- **A deny rule reads command text.** `sh -c`, `/usr/bin/git` or a script gets past it. GitHub's branch rules are what protect `main`; this stops the ordinary form.
- **An author can type a false version row.** The check guards against forgetting, not lying.

### Files touched

`dev-docs/check-flow-drift.py`, `.github/workflows/ci.yml`, `.claude/settings.json`, `.claude/hooks/flow-plugin-currency.sh`,
`CONTRIBUTING.md`, `plugins/flow/hooks/**`, `plugins/flow/lib/safety_baseline.py`, `plugins/flow/skills/doctor/**`,
`plugins/flow/skills/ship/lib/plugin-provenance.py` (own commit), `plugins/flow/evals/**`, `docs/{automation-boundaries,first-pr}.md`,
`plugins/flow/docs/workflow.md`, `template/base/.claude/settings.json.example`, `changelog/`, `dev-docs/`.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 10aa0e4 | two readers who didn't write it, in the rows below |
| plan | plan critic | pass | 10aa0e4 | `/flow:critique-plan`: 1 blocker, 1 redirect, 4 follow-ups; all folded in |
| plan | auditor | pass | 10aa0e4 | `/flow:audit-plan`: 3 issues; all folded in |
| build | tests | pass | 8fc0908 | all 53 eval harnesses exit 0, plus the drift check's own 40 cases; 73 planted breaks across the three checks, all caught |
| verify | behavior | pass | 8fc0908 | the evals run the shipped hook command over real git repos with a stub `gh`; the deny rules were tried live against a throwaway remote; 14 real GitHub reverts read right. No live session has been sent back yet |
| review | correctness | pass | 8fc0908 | `/flow:staff-review`: 2 blockers fixed. Then after the rebase onto #202, a fresh reader checked the new code: 1 blocker and 4 nits, then 1 blocker and 1 nit in those fixes. All fixed; it confirmed the last blocker's fix. Only fixtures changed after that |
| review | security | pass | 8fc0908 | `/flow:security-review`: 1 blocker fixed. Then after the rebase onto #202, a fresh reader checked the new code: nothing a fork can do; two tag tricks closed |
| review | accessibility | not needed | 8fc0908 | no UI changed |
| review | design | not needed | 8fc0908 | no UI changed |
| review | coverage | pass | 8fc0908 | `/flow:audit-coverage`, twice: 5 undeclared behaviors became "Done means" lines. The same reader looked for untested behavior in what came later; each now has a fixture |
| review | plan match | pass | 8fc0908 | the same reader compared every "Done means" line with the code and its eval, and found none the code fails. Two gaps in the evals and one loose line came up; all fixed |

## Decisions

- Decisions and tradeoffs are in the [history entry](../history/2026-12-24-checks-outside-the-prompt.md).
- After the rebase onto #202, `/flow:ship` was not run again from the top. The code changed only in the drift check, the Stop hook's
  list of waits, their evals and three docs, so a fresh reader checked those changes against the new `main`, and every eval ran again.

## Open questions

None.
