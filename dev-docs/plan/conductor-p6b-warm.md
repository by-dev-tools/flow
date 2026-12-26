# Ship on a diet (Phase 6b)

Branch: conductor/p6b-warm
Deliverable: a PR
Next: have the quoting of printed commands read, then mark #211 ready again

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-26, passed on by the orchestrator. Item 1 was starting Phase 6.
- plan revision 2: "Yes, all eight.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.

Revision 2 adds the last eight "Done means" lines, which the review's coverage reader asked for, and changes nothing else.
- plan revision 3: "Yes, all six, including line 5's wording change.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.

Revision 3 adds the six "Done means" lines the second coverage read asked for, about fixes the first review round led to. A spike's pull request is now also a draft
while something open stops ship from updating it.
- plan revision 4: "Lines 1 and 2: yes. Line 3: yes, with one change.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's. The change: a spike that changes a screen includes a picture, or its pull request says in its opening lines that there is none.

Revision 4 adds the last three "Done means" lines, which the third coverage read asked for.
- plan revision 5: "Yes to the revision 5 line as written.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.

Revision 5 adds the last "Done means" line, about text another tool adds.
- plan revision 6: "Yes to both exceptions, as plan revision 6, approved by the orchestrator, not Ben.", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.

Revision 6 names one known exception in each of two "Done means" lines: doctor's check, and what makes a ready pull request a draft. Both are follow-ups in the history entry.
- plan revision 7: "1. Yes", Ben, 2026-12-26, passed on by the orchestrator. Item 1 was the four last changes to ship, listed under Decisions, and the orchestrator says his answer covers a real run of the new ship too.

Revision 7 makes "Whatever stops ship" true without the exception revision 6 gave it, and adds the line about the real run.
- plan revision 8: "Quote it (shlex.quote or equivalent) everywhere ship prints a command containing a branch or remote name. Add an eval", the orchestrator, 2026-12-26. The orchestrator's approval, not Ben's.

Revision 8 adds the line about the commands ship prints.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The decision also names `/flow:gate`. It sends anything under `sensitivePaths` to a person, as it should, and `ship/**` is one of them. Ben's yes above is that person's answer, as it was for 6a. The spec is `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`, Phase 6, narrowed by the orchestrator's brief of 2026-12-26. The sizes come from `dev-docs/research/2026-12-flow-inventory.md`.

## Plan (revision 8)

**Mode:** feature · **Surface:** non-visual

Goal. `/flow:ship` says what has to be true and one script does the shell, so an agent reads a third of what it reads today and can't mistype a step. The gates stay. Flow ends smaller.

**In**

1. **One script, `skills/ship/lib/ship.py`,** called from the installed plugin and never from the repo under review (FB-0142). It imports the engines that exist instead of repeating them.
   - `start`: `gh` and `jq` are there; the branch isn't behind the default branch; it isn't the default branch; there is something to ship; the not-ready list starts empty.
   - `docs`: today's doc gate (Step 5b), same questions, same answers.
   - `check`: asks the review, the record and, on a visual change, the walkthrough and picture. It writes what is open to the not-ready list by itself, and prints each item with its ID.
   - `waive ID`: records the person's "ship it as it is" for one item. The ID is made from the finding's own words, so it can't slide onto another item when the list changes, and an edited finding needs a new answer. Nobody copies finding text any more.
   - `pr`: renders the body, creates or updates the PR with the title from the same `pr.json` that was checked, sets draft or ready from the verdict, reads it back and compares it with what was sent.
   - `ci`: waits with one blocking command, files what isn't green, writes the PR again. On a red check the agent hands in the fix it proposes as a file; ship puts it in the PR and never applies it. The answer is kept with the commit it is about, so nobody types "pass".
   - `handoff`: prints the message. `coherent`: what doctor asks about a live PR.
2. **`ship/SKILL.md` rewritten around goals,** under 600 lines. The incident stories go to this PR's history entry.
3. **`/flow:ship-spike` is a mode.** `Mode: spike` in the record changes what `/flow:ship` does: no list of open items, so anything open stops and asks; the history entry is the deliverable; the title starts `spike:`; the PR has the `spike` label and is a draft only when CI fails, or while something in it is open that stops ship. The skill is deleted and every live reference updated.
4. **What that leaves unused goes:** `ci-gate.sh`, `verify-pr-body.sh`, the triage subcommands only the shell called, `pr-coherence.py readback`, the `ship-readiness.py` command line.
5. **Prompt-audit findings.** No model name pinned in a commit trailer: use the one the session gives. No word or line caps where flow briefs an agent (the design brief's 80 words, the worker brief's 50 lines); say what it is for instead. The `retro` and `audit-coverage` descriptions drop under 1,000 characters, their rules about when to run move into the body.
6. **From #209.** The title above; the lessons step points at the documentation skill's "Consolidate before you add".
7. **`docs/workflow.md`:** the parts that repeat ship, ship-spike and incident history shrink to what a consumer needs.

**Out**

- `.claude/rules/` and `dev-docs/feedback/` (the other worker's), but for the one line in `general.md` that names `/flow:ship-spike`.
- `prototype-gate.py`, `autoplan/lib/gate.py`, `render-test-plan.py`, `plugin-provenance.py`, `visual-significance.py`: over their inventory sizes, and not cut to size here. (Two changed a little; see Decisions.) The PR lists the five largest.
- What the gates decide. A rule that changes is listed in the PR with its reason.
- Old names in history, release notes, feedback, archives (`dev-docs/plan/`, `dev-docs/handoffs/`) and past research.

### Done means

- [x] `/flow:ship` is under 600 lines. *Verify:* `wc -l`, held by `run_ship_evals.py`.
- [x] Every `ship.py` subcommand the skill names exists, and every one that exists is named by a skill. *Verify:* same file.
- [x] A PR with anything open is a draft that lists it, one with nothing open is ready, and a waived check that has to pass is still a draft. *Verify:* same file, whole runs against a stand-in GitHub.
- [x] An answer lands on the item it was given for, or is refused. *Verify:* same file: the list changes after it was shown, and a finding is reworded.
- [x] A PR write that didn't take is an error, however `gh` exits. *Verify:* same file: a `gh` that says yes and changes nothing, and one that fails with the old project-board error, where the other route is used.
- [x] The title sent is the title checked. *Verify:* same file: a title that reads as an option or holds shell characters arrives unchanged, and one that names a private project in a retro clone never leaves.
- [x] Red, running and unreadable CI each keep the PR a draft and say which. A red one carries the proposed fix, unapplied. A green answer about another commit doesn't count. *Verify:* same file and `run_ship_readiness_evals.py`.
- [x] The doc gate answers as it does today. *Verify:* `run_two_pr_evals.py`, every existing case, against `ship.py docs`.
- [x] A visual change without a current walkthrough and picture is not ready, and `check` names what is missing. *Verify:* `run_ship_evals.py`.
- [x] A spike ships through `/flow:ship`: titled `spike:`, labelled, a draft only on red CI or while something in it is open that stops ship. *Verify:* same file.
- [x] `ship-spike` is gone. *Verify:* `git grep` finds it only where Out allows it, in this record, in roadmap items, in saved lessons (`.flow-lessons/`, `dev-docs/contributions-rescue/`), and in the migration guide's list of a project's own old skills; paired with a known hit.
- [x] No unset plugin folder makes ship run a script the reviewed repo brought along. *Verify:* `run_review_evals.py`.
- [x] No pinned model name in a commit trailer; no word or line cap in a brief; no skill description over 1,000 characters. *Verify:* `run_plugin_desc_evals.py`, each with a planted positive.
- [x] `/flow:retro` still runs only after a merge, and never at the end of ship. *Verify:* `run_skill_composition_evals.py`.
- [x] The lessons step points at "Consolidate before you add". *Verify:* `run_ship_evals.py`.
- [x] Every rule removed is listed with what holds it now, or why it can go. *Verify:* read the table in the history entry against the diff.
- [ ] Every eval is green by exit code here and in CI. *Verify:* `tools/eval-sweep.sh` and the PR's checks.
- [x] The PR reports the net line change for plugin and evals, the program total against 24,000, and the five largest files over their target. *Verify:* line counts against `origin/main`.

- [x] Ship compares with, and opens onto, `defaultBranch` when it is set, then origin's own. *Verify:* `run_ship_evals.py`, for `start`, the doc gate and the pull request.
- [x] The behavior check uses the short spike version only when the record says `Mode: spike`. A record with no mode, or two, gets the full one. *Verify:* `run_record_evals.py`, with verify-build's own block.
- [x] On a spike the person can go on without a check, and it is listed as their answer: a human's words, quoted, never the agent's own. A leaked key still stops it. *Verify:* `run_ship_evals.py`, and the skill's text.
- [x] Doctor's check of the open pull request fails only on a contradiction, and warns when there is no branch or GitHub can't be read. If ship's own script crashes, doctor says `[FAIL]` too. *Verify:* `run_ship_evals.py` runs doctor's block.
- [x] Ship reads and writes only the pull request from the repo this branch is pushed to, and says it can't tell when that isn't known. *Verify:* same file: a fork at our own commit, and a remote that names no repo.
- [x] A profile's own text is sent as written. It stays a draft while anything is open, and the hand-off names what is open. *Verify:* same file.
- [x] `--base` sets the branch a pull request goes onto, on an open one too. That and the spike label are read back. *Verify:* same file.
- [x] A draft becomes ready only after the checks on this commit are read, and a title or text that is refused makes a ready pull request a draft. *Verify:* same file.
- [x] An answer about something nobody checked covers only the code it was given for. A docs commit keeps it, a code change asks again. *Verify:* same file.
- [x] An answer counts only when it was given here, or is in the text of a pull request the signed-in person opened. One the branch brought in a file doesn't count, and ship says so. *Verify:* same file, both sides: the brought answer refused, the real one accepted.
- [x] The test plan shows what the behavior check found, also after a commit that only adds docs. After a code change it says no check ran. *Verify:* same file.
- [x] `pr`, `ci` and `handoff` refuse a commit that isn't pushed, and `handoff` refuses while GitHub shows another commit or another draft state. *Verify:* same file.
- [x] Whatever stops ship from writing the pull request makes a ready one a draft, a spike's too, and one it has just opened. When ship can't tell whose pull request is ours it touches none, and says that an open one may be out of date. *Verify:* same file, `just_opened`, `spike` and `whose_it_is`.
- [x] `ciWaitSeconds` limits the wait: 0 looks without waiting, and a value that isn't a whole number warns and waits up to 600. *Verify:* same file.
- [x] Ship refuses a `pr.json` the branch brought, and says how to take it out. *Verify:* same file, `pr` with the file committed: exit 1, nothing sent.
- [x] A spike passes the same doc gate as a feature: a history entry, and a release note or a reason for none. *Verify:* `run_two_pr_evals.py`, a spike with and without the reason.
- [x] A spike isn't asked for the record's rows or a walkthrough, and the review's open items still stop it. One that changes a screen includes a picture. If none can be taken, the pull request says so in its opening lines, and that alone doesn't make it a draft. *Verify:* `run_ship_evals.py`, a visible spike.
- [x] Text a tool adds below ours is accepted. A change inside ours, or an addition that says it is safe to merge or carries a not-ready list, a test plan, a decision or answers, is refused. *Verify:* `run_ship_evals.py`, `added_below`.
- [x] The new ship itself opens a draft on GitHub, and the title, the text, the draft state and the label read back as sent. *Verify:* one throwaway pull request from a scratch branch, closed afterwards. Its number and what was seen are in the history entry.
- [x] Every command ship prints holds a branch's name, a prefix or a path in one piece, so pasting it runs nothing else. *Verify:* `run_ship_evals.py`, `pasted`: names with `$(...)`, `;` and a quote in them, each command run as printed.

### Assumptions

- **HIGH** · Claude Code fills in the plugin's folder where a skill names it, so ship can call `ship.py` without a fallback. The `review.py` and `record.py` calls already rely on it.
- **HIGH** · Only the skills and doctor call the two shell helpers and the triage command line. Read with `git grep` across the repo.
- **MEDIUM** · GitHub gives a PR body back as it was sent, apart from line endings and space at the ends. If it flips: the comparison fails loudly on a good write, never the other way. Measured on this PR before it is called ready.
- **MEDIUM** · Nobody needs `/flow:ship-spike` to keep working under its old name. It sat behind `Mode: spike`, which `/flow:ship` now reads. If it flips: a two-line skill that points at `/flow:ship`.
- **MEDIUM** · One wait for CI per run is enough. If it runs out of time the PR stays a draft and says the checks are still running.

### Risks

- The eval files that pin ship's prose move together with it. The sweep runs before and after, and each check that goes is matched to one that stays, in the history entry.
- This PR is shipped by the old ship, whose shell helpers fall back to this working tree, where they are deleted. So every ship command here runs with `CLAUDE_PLUGIN_ROOT` set to the installed copy. The new ship is proven by its evals and one read-only look at this PR.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | eac107d | two readers who didn't write it, in the rows below |
| plan | plan critic | pass | eac107d | `/flow:critique-plan`: 3 follow-ups; all folded in |
| plan | auditor | pass | eac107d | `/flow:audit-plan`: 2 unverified assumptions, 1 recall; all folded in |
| build | tests | not needed | 3f97217 | flow.config.json has no preflightCmd |
| verify | behavior | not needed | 3f97217 | platform is library, so there is nothing to run |
| review | correctness | pass | 3f97217 | a fresh reader, 2 of 2 files: 12 smaller findings |
| review | security | pass | 3f97217 | a fresh reader, 2 of 2 files: nothing found |
| review | accessibility | not needed | 3f97217 | no file with an accessibility surface changed |
| review | design | not needed | 3f97217 | no UI/asset files in the diff: not visually significant |
| review | coverage | pass | 3f97217 | a fresh reader, 2 of 2 files: 3 smaller findings |
| review | plan match | pass | 3f97217 | a fresh reader, 2 of 2 files: 1 smaller findings |

## Decisions

- 2026-12-26, the orchestrator: take `/flow:ship-spike` out of `.claude/rules/general.md` in this PR, that line only, so the words go in the same merge as the skill. If #210 merges first, rebase and make the edit then.

- 2026-12-26, while building: a missing picture is an ordinary open item. The plan had `check` say "make it" the first time and ask the person the second. Only the wording changed between the two, and a listing counted as a try. The skill says to do what `check` names before asking, which is the rule that mattered. The box above was reworded for it.
- 2026-12-26, while building: two files the plan left out were touched. `render-test-plan.py` lost its copy of the test plan's stamp and count, which `manifest_contract.py` now defines once for the writer and the checker. In `visual-significance.py` four comments named steps and a skill that are gone. Neither decides anything differently.
- 2026-12-26, while building: open items are passed as data and not kept in a file. That removed the parser, its escaping rules and a second run of the review per command.

- 2026-12-26, the orchestrator, on the eight lines: "the person's answer means a human's words, quoted. The agent never supplies it for itself." And the PR body says that ship now prefers `defaultBranch` over origin's HEAD, so Ben sees the change in order.

- 2026-12-26, after the first review round: its two design questions were settled toward the stricter answer. An answer about something nobody checked covers only the code it was given for. A draft's checks are read again once it is ready, before anything says "safe to merge". Both keep what the old ship did or tighten it, so neither needed a person.

- 2026-12-26, the orchestrator, after the third review round: "Yes to a fourth round, read only on what the fixes changed." All four readers run in it: correctness, security, coverage and plan match. "If any reader finds a blocker, open the PR as a draft that names it. No fifth round."
- 2026-12-26, after the third review round: `ciWaitSeconds: 0` doesn't wait for checks to finish, but ship still pauses a few times for GitHub to show a new commit's checks at all. Without that pause a project with no CI would never be ready. The "Done means" line above says it shorter; the schema and `docs/workflow.md` say it in full.

- 2026-12-26, the orchestrator, on the blocker the fourth round found (ship could take a stranger's pull request for ours): "Yes. Make the fix and the two smaller fixes in the same function, each with an eval. Have only that change read, by security and correctness. If both pass, mark the PR ready. If either finds a blocker, it stays a draft that names it."
- 2026-12-26, the orchestrator, on whether the person can take an unvetted dependency as it is on a spike: "Not now. Loosening a security refusal is Ben's call, not mine. Keep today's behavior: an unvetted dependency is refused on a spike as well. Don't add the line." So the stop is meant, and the question goes to Ben in the pull request without blocking it.
- 2026-12-26, while building that fix: when git doesn't say where the branch is pushed and another remote has a branch of this name, ship stops and names the setting, instead of comparing remotes as the reader proposed. Any comparison can be won by a stranger's fork.
- 2026-12-26, measured on #211: GitHub gives the text back as sent, but Conductor adds a link below it right after it opens. The medium-confidence assumption above was wrong about that. The orchestrator: "Yes, include it in the change the two readers read. Make the eval pin both sides: text appended after ours is accepted, and a change inside our text, or an appended line that contradicts the verdict (for example 'safe to merge' on a draft), is refused."
- 2026-12-26, the orchestrator, after two more such cases were found: "Yes to the one change that ends the guessing. The approach is right: origin by default, the push settings as the only override, the remote asked directly, and the head named explicitly. Give each of the three cases (yours and both new ones) a paired eval: the stranger's fork is refused, and the normal push to origin works. Same two readers, on that change only. If either finds a blocker, stop: the PR stays a draft that names it, and Ben decides in the morning. No more rounds after that."
- 2026-12-26, while building it: of git's two push settings only `branch.<name>.pushRemote` settles it when the branch follows another repo's branch of the same name. `remote.pushDefault` is about every branch, so ship stops and asks there.

- 2026-12-26, the last read of 36c737c: security found a blocker, so by the answer above the code stays as it is and the pull request stays a draft. `gh pr checkout` writes a contributor's address into `branch.<name>.pushRemote`, the one setting ship trusts. Correctness and plan match found the same and filed it as a question.
- 2026-12-26, the orchestrator, reopening that ruling "for one narrow case": "Yes: accept pushRemote only when it names one of the clone's remotes, with paired evals. One read, security and correctness, on that change only. If it's clean, mark the PR ready. If it finds anything, the PR stays a draft and you stop. This time that really is final." The orchestrator's approval, not Ben's.
- 2026-12-26, the orchestrator, on whether a pull request from a fork should let the project's maintainers push to it again: "Not now. It's a behavior choice, it's untested on org-owned forks, and it's Ben's call. Leave it as a question in the PR." So the loss is known, the release note says it, and the question goes to Ben without blocking this.
- 2026-12-26, the read of 593be83: security is clean, and `gh pr checkout` no longer leads to a contributor's pull request. Correctness and coverage found only small things, but the first of correctness's is the same harm in a rare setup, and plan match asked about two more exceptions to "whatever stops ship". By the answer above, anything found means the pull request stays a draft and the code stays as it is. The second of those boxes is unticked again: its exception, as approved in revision 6, was too narrow.
- 2026-12-26, Ben: "1. Yes", to the question in the orchestrator's hands: may one last small change go in, and be read once more? Its four parts: `pushRemote` counts only when it names a remote with an address of its own; a failure right after a new pull request opens makes it a draft; ship warns when it can't tell whose pull request is ours; the eval for an address in `remote.pushDefault` comes back.
- 2026-12-26, the orchestrator, on how: "One read on that change, by security and correctness. Add coverage and plan match only if the change makes them stale. If any reader finds another fork or remote case, don't patch it. Switch to the simpler rule: when ship can't tell for certain that the PR is ours, it stops and says why. Then one more read of that." And a real run with the new ship: "open one throwaway draft PR in by-dev-tools/flow from a scratch branch", check it, close it and delete the branch. "Not in this PR: fork maintainer-edit and the spike dependency question. Those go in a follow-up."
- 2026-12-26, the orchestrator, on a remote that has only a push address, where ship stops: "No, it doesn't count. Ship stops and changes nothing, which is the rule. Fix the wording in the message if it's a one-line change with no logic touched". The wording is fixed. So ship keeps its rule, and the simpler one wasn't needed.
- 2026-12-26, the real run: the ship of this branch opened #212, a draft, from a scratch branch. The title, with `$`, `&`, quotes and backticks in it, and the text came back exactly as sent, and so did the draft state. Run again as a spike, the title, the text and the `spike` label did too, and it stayed a draft. Before the push, ship refused. #212 is closed and its branch deleted. It ran on this branch after the rebase, wording fix included.
- 2026-12-26, known when the "Whatever stops ship" box was ticked: if GitHub opens a pull request, answers with an error and doesn't list it yet, all at once, ship can't know that it is there. It stays ready until ship runs again. Its text says that the checks are still running. Two readers saw it and neither held the change for it; it is a follow-up.
- 2026-12-26: rebased onto main after #210. Commits named above from before that are no longer on the branch.
- 2026-12-26, the orchestrator, on the `git config` command ship suggests: "fix the unquoted branch name in the `git config branch.<name>...` suggestion now, in #211, not as a follow-up. Ben shouldn't merge a known paste-to-run-code path." Five more printed commands held a base branch, a prefix or a path, and are quoted too. The base branch comes from `flow.config.json`, which a branch can bring. The one for `git fetch` names the full ref, because a name can start with `--upload-pack=`. The skill's own text and the release note showed the same command with a name to fill in; both now ask git for the name.
- 2026-12-26, the orchestrator, on maintainer edits and on the spike dependency: "The two "Ben's to decide" questions are not his any more: I'm deciding them in the follow-up. Take them out of the PR's decision section and leave them as follow-ups."

## Open questions

- None. The two about maintainer edits and the spike dependency are follow-ups in the history entry.
