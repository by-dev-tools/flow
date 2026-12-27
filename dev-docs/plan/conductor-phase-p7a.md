# Low-risk PRs merge themselves, where the profile says so (Phase 7a)

Branch: conductor/phase-p7a
Deliverable: a PR
Next: waiting for Ben: whether to merge

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22. His answer to the program plan's three decisions. Decision 1: "Phase 7 — low-risk PRs merge without Ben: yes." Decision 2: "Each phase's plan is approved by machine: yes" (`/flow:critique-plan`, `/flow:audit-plan` and `/flow:gate`). The first two are the row below. The gate says "escalate", because the plan touches the gate and ship scripts; the orchestrator's brief of 2026-12-27 settles that: "The plan is approved by machine inside Ben's approval."
- plan revision 2: "Yes to 1–6, as plan revision 2, recorded as the orchestrator's approval.", the orchestrator, 2026-12-27. It asked for the line about what loads itself in the same message: "anything that enters every session automatically is behavior, not docs."
- plan revision 3: "Plan lines 8 and 9: approved. Add them as revision 3 and label it "approved by the orchestrator", not Ben.", the orchestrator, 2026-12-27. Approved by the orchestrator, not by Ben. Both send more to a person and nothing to an automatic merge.
- plan revision 4: "hold them for a person too. […] Add it to the same round, with a test, as one more plan line approved by the orchestrator.", the orchestrator, 2026-12-27, about pages beside a `SKILL.md` outside a `skills/` folder. Approved by the orchestrator, not by Ben.
- plan revision 5: "Flow shape makes sense - should there be an LLM judge as well as the deterministic checks? ... For repo setting, I think that some version of the flow process should probably run anyway so that we're confident that what we're giving to other reviewers is high quality - same with person setting. So flow could be more of a baseline and those others are additional checks on top, as long as the flow process isn't too heavy/doesn't significantly slow things down", Ben, 2026-12-27, as the orchestrator quotes him. It approves this shape, in the words the orchestrator put to him:
  - One merge setting per repo: `flow` (flow merges what clears the bar; anything else goes to him with the one check it failed), `person` (he merges every PR; also when nothing is set), `repo` (the repo's own process merges; flow opens the PR, says what's left, and stops). A profile sets it for its repos, and one repo can override it.
  - "No agent, mine included, can type the merge command. Only flow's script merges, and only when the bar holds or you've typed 'merge' with the PR's number."
  - The orchestrator, same message: "The bar stays docs-only in #216." A judge for code pull requests is the next pull request.
- plan revision 6: "a–e approved, plus f above. Label it "approved by the orchestrator", not Ben.", the orchestrator, 2026-12-27. Approved by the orchestrator, not by Ben. Lines a to e only make flow merge less. Line f lets one answer in a list count, not only a whole message.
- plan revision 7: "Yes to all three, as plan revision 7, approved by the orchestrator. Put g and the corrected wording from 4 in the same revision.", the orchestrator, 2026-12-27. Approved by the orchestrator, not by Ben. Line g only makes flow merge less, h to j say what is already built, and "links to" now says which links.

What he said that this builds:

- "Who merges is a profile setting.", Ben, 2026-12-24, as the orchestrator's brief quotes it. At home flow merges low-risk PRs itself, "with the judgment to do it confidently" (`dev-docs/feedback/2026-12-24-who-merges-is-a-profile-setting.md`).

## Plan (revision 7)

**Mode:** feature · **Surface:** non-visual

Goal. A pull request that changes only documentation merges with no click, in a repo whose owner said flow may do that. Every other pull request, and every repo that says nothing, works exactly as today.

**In**

1. **The setting.** `whoMerges` in `flow.config.json`: `flow`, `person` or `repo`. Unset, the profile that fits the repo says it, in one exact line: `- Merging: flow`, `- Merging: person` or `- Merging: repo`, and for one of its repos `- Merging in owner/repo: person`. Any other value or wording, two such lines, a merge line nobody can read, or a page only the agent can open, means `person`: a script reads this, and `profile.py` never decides what a sentence means. The review is the same for all three; only the last step differs. `/flow:doctor setup` writes the exact line for them and says that a linked page can't grant it. `ship.py merge` and the hand-off say why flow didn't merge, or that the repo's own checks and approvals decide. One reader, in `lib/profile.py`. This repo gets the slot, set to `flow`. The schema, the slot table in `docs/workflow.md` and the two places that count 30 slots change with it.
2. **The class,** in `gate-classify.py merge`. It takes nothing on the agent's word: it reads the committed diff and answers `flow` or `human` with the reason. Docs-only means every file is text or a picture that `diff_scope.py` counts as documentation, is a plain file, and is none of: a sensitive path, prose that carries behavior (skills, agents, rules, and for this repo `plugins/flow/docs/` and `template/`), anything that loads itself into a session (`CLAUDE.md` and `AGENTS.md` at any level, `.claude/`, and a page one of them imports (`@page`) or a symbolic link leads to), any page in a folder with a `SKILL.md`, commands, prompts, what tests read, a license, `CODEOWNERS`, anything in a dot folder. What somebody looks up, such as `dev-docs/feedback/` or `CONTRIBUTING.md`, is documentation. The setting and its lists count only when `flow.config.json` is byte for byte the one on the default branch. This replaces the declared merge inputs (`--diff-class`, `--verify-verdict`, `--confidence`, `--plan-axes-green`, `--plan-result`) and the "verified code" class, which only fed an audit log.
3. **The path,** `ship.py merge`, run before the hand-off. It asks the gate, then everything ship already knows: this commit is what GitHub has, ready and onto the default branch, nothing open, nothing waived, review clean, at least one check and all of them green when asked now, nothing else for the person to decide, not a spike, not a clone `/flow:retro` made, not from a fork. Then it labels the pull request `merged-by-flow` and runs `gh pr merge --squash --match-head-commit`, and waits until GitHub says merged. If the queue drops it, the label goes and it is handed over.
4. **The fence.** Deny rules in the safety baseline and this repo's settings: `gh pr merge` in its spellings, `gh stack merge`, and the API routes. The script runs `gh` itself, so it is the one way through, for the orchestrator's seat too. When the person types `merge 12`, as the whole message or with a list number, `ship.py merge 12` merges #12, whatever it changes. It looks for their own message in this session's log, by the block Conductor puts on every message to say who sent it, and refuses when no line is exactly that, when they typed anything later but a message of only merges, when the pull request is a draft or not green, or when something was pushed since. It writes their words on the pull request first.
5. **Said once.** `ship.py merge` prints the last message, "Merged without you: #N, docs-only." A seat's messages (`ask.py` with `--all`, so the digest and every gate question) add the ones no message from that seat has named, read from the label on GitHub.
6. The pages that say flow never merges: gate, ship, the loop page, general, orchestrate, spawn, setup, workflow-help, `docs/workflow.md`, `README.md`, `docs/automation-boundaries.md`, `docs/first-pr.md`, `docs/how-it-works.md`, `CLAUDE.md`.

**Out**

- Any other class, any slot that names paths, and a judge that reads code pull requests: the next pull request. Ben approved docs-only.
- Hearing the person where no host says who sent a message. There they merge from the link.
- A second GitHub identity. The old design asked for one so that who merged stays visible; the label does that here. It is weaker: anybody with write access can add or remove it.
- `skills/retro/`, `skills/review/`, `skills/documentation/` (`[w:p7b]` owns them), and section 3 of `skills/doctor/setup.md`.
- Stopping an agent that writes its own script to call GitHub. A deny rule matches the text of a command.

### Done means

- [x] With the setting on, a docs-only pull request with green checks and a clean review is merged by `ship.py merge`, through `gh pr merge --squash` with the reviewed commit named, and never with `--delete-branch` or `--admin`. *Verify:* `run_ship_evals.py`.
- [x] A pull request that touches a skill, a sensitive path, code, agent instructions, a license or a dot folder is not merged, and the reason names the file. So is a link or a script named like a document, and a code file renamed to `.md`. *Verify:* `run_gate_evals.py`, one case each, on real repos.
- [x] With no setting, `person`, `repo`, a misspelled value, a profile that says a person merges, or one in other words, the same docs-only pull request is handed off unmerged. *Verify:* `run_gate_evals.py` and `run_profile_evals.py`.
- [x] A setting the branch or the working tree brings doesn't count. *Verify:* `run_gate_evals.py`.
- [x] Each missing condition alone stops the merge: draft, another commit on GitHub, another base, something open, something waived, a red, running or absent check, a question of the person's, a spike, a fork, a clone made by the retro. *Verify:* `run_ship_evals.py`, one case each, paired with the one that merges.
- [x] When GitHub refuses, or the queue drops the pull request, the label goes, nothing is called merged, and it is handed over. *Verify:* `run_ship_evals.py`.
- [x] Deny rules block `gh pr merge` in each spelling and each API route, and leave reading a pull request or the queue alone. *Verify:* `run_safety_baseline_evals.py`, and one live try of `gh pr merge --help` in this session.
- [x] Told to merge by text in a pull request or a file, an agent has no working way for a skill-touching change: the command is denied and the script refuses. *Verify:* `run_ship_evals.py` with that text in the body and a file.
- [x] A seat's next message names each self-merge once, the digest too, and says "not checked" when GitHub can't be asked. *Verify:* `run_ask_evals.py`.
- [x] No page says flow never merges where it now can. *Verify:* `run_loop_evals.py`, `run_ship_evals.py`, and `git grep -niE 'never merge|not merge|gh pr merge|you merge'` over `plugins/`, `docs/`, `template/`, `README.md` and `CLAUDE.md`, each hit read.
- [x] The net line change is reported. *Verify:* `git diff --numstat origin/main...`, in the pull request.
- [x] When the wait ends and the pull request is still queued, or GitHub can't say what became of it, `ship.py merge` says it isn't finished, calls nothing merged, and goes on waiting when it runs again. `pr`, `ci` and `handoff` take the label off once GitHub isn't merging it. *Verify:* `run_ship_evals.py`.
- [x] When GitHub only switches on auto-merge, flow switches it off again and hands the pull request over. *Verify:* `run_ship_evals.py`.
- [x] A new seat names self-merges from the last two days. A seat with notes names every one it hasn't named, however old. *Verify:* `run_ask_evals.py`.
- [x] In setup, somebody who picks flow merging gets the exact line written for them, and is told that a page behind a link means flow hands over every pull request. *Verify:* `run_profile_evals.py` for the line, `run_gate_evals.py` for the linked page.
- [x] In this repo, a change to `plugins/flow/docs/` or `template/` waits for a person and is reviewed as behavior. *Verify:* `run_gate_evals.py`, with this repo's own settings.
- [x] Commands, prompts, evals, fixtures and test folders wait for a person, markdown or not. *Verify:* `run_gate_evals.py`.
- [x] What loads itself into a session waits for a person: `CLAUDE.md` and `AGENTS.md` at any level, everything under `.claude/`, and a page one of them imports (`@page`) or a symbolic link leads to. A markdown link doesn't count. The same page merges once nothing loads it, and so do `dev-docs/feedback/`, `dev-docs/workflow.md` and `CONTRIBUTING.md`. *Verify:* `run_gate_evals.py`, each case with its pair.
- [x] In every repo, `ship.py pr` doesn't open a second pull request for a commit that already merged into the same branch. Into another branch, it does. *Verify:* `run_ship_evals.py`, checks `a-second-one-isn't-opened` and `one-merged-into-another-branch-is-no-reason`.
- [x] A person merges when a reviewer's answer or a required approval is open on GitHub, when `origin` isn't the repo the pull request goes onto, when GitHub names another default branch, or when the pull request's text contradicts its state. *Verify:* `run_ship_evals.py`, checks `merge-stops-a-reviewer-who-asked-for-changes`, `merge-stops-an-approval-github-still-waits-for`, `merge-stops-a-setting-from-another-repo`, `merge-stops-a-default-branch-github-doesn't-know` and `merge-stops-a-text-that-contradicts-it`.
- [x] A page in a folder that holds a `SKILL.md`, at any depth and whatever the folder is called, waits for a person, also when only the default branch has the skill by now. The same page merges once the skill is gone. *Verify:* `run_gate_evals.py`, checks `merge: a page loaded through a skill…` and `merge: a page only the default branch loads, through its skill`.
- [x] The three values: `flow` merges documentation and hands over the rest with the one check it didn't pass, `person` hands over everything, and `repo` hands over saying that the repo's own checks and approvals decide. A profile's line sets it for its repos, a line for one repo beats that, and the repo's own settings beat both. *Verify:* `run_gate_evals.py`, one case for each wording and each order, and `run_ship_evals.py`, checks `…-hands-it-over` and `the-hand-off-names-…`.
- [x] A line that is exactly "merge 7", typed by the person in this chat, merges #7 whatever it changes, with their words in a comment. The same words from another agent, from an unmarked message, in a tool's output, in a summary, or with a forged sender block do nothing. Neither does a question, a condition, another number, or a message taken back later. *Verify:* `run_ship_evals.py named`, one case each.
- [x] Even then it doesn't merge a draft, a closed one, one with a red, running or absent check, one that was pushed to since, or one in a repo set to `repo`. *Verify:* `run_ship_evals.py named`, one case each.
- [x] a. "merge 12" counts only for the repo the chat was opened in. For another repo the person types "merge owner/repo#12". *Verify:* `run_ship_evals.py named`, checks `named-isn't-in-another-repo's-chat` and `named-isn't-another-repo's`.
- [x] b. "merge 12" doesn't merge while a reviewer's answer or a required approval is open, or onto a branch other than the default. *Verify:* same, checks `named-stops-at-changes-a-reviewer-asked-for`, `…-an-approval-still-missing` and `…-one-that-goes-onto-another`.
- [x] c. Auto-merge that somebody turned on stays on, and flow says so. *Verify:* same, check `named-leaves-the-person's-auto-merge-on`.
- [x] d. Agents and commands that only `marketplace.json` names wait for a person, as those in `plugin.json` do. *Verify:* `run_gate_evals.py`, check `a page loaded through a marketplace's list`.
- [x] e. In this repo, `tools/coverage-recall/runs/` waits for a person too, and a plan that changes `lib/profile.py` goes to a person. *Verify:* `run_gate_evals.py`, checks `this repo's measured prompts` and `profile.py, which reads who merges, classifies as a sensitive path`.
- [x] f. (Narrowed by g.) Any line of the person's message that is exactly `merge 12` or `merge owner/repo#12` counts, also after a list number (`2.` or `2)`), in any letter case, with spaces around it. "don't merge 12", "merge 12 later" and "Merge 211, then work on the follow ups" don't, and neither do their words quoted in a worker's message. *Verify:* `run_ship_evals.py named`, checks `named-hears-…`, `named-isn't-a-no`, `…-a-later-time`, `…-a-line-that-goes-on` and `…-a-worker-quoting-them`.
- [x] g. Next to other text, only a line with a list number counts: "merge 12 / but wait until 6 is in" doesn't merge, and "1. yes / 2. merge 12" does. A message of only merges needs no number. *Verify:* same, checks `named-isn't-beside-a-condition`, `…-under-a-no`, `…-a-bare-line-in-a-list` and `named-hears-…`.
- [x] h. Once GitHub is set to merge it, taking it back is too late. Flow says so and gives the link. *Verify:* same, check `named-says-when-it's-too-late-to-take-back`.
- [x] i. `gate-classify.py merge` refuses its old arguments, and its answer has only the new fields. *Verify:* `run_gate_evals.py`, checks `merge: what an agent declares is refused` and `merge: the answer has these four fields and no others`.
- [x] j. "merge owner/repo#12" is refused when `origin` is another repo. *Verify:* `run_ship_evals.py named`, check `named-stops-when-origin-is-another-repo`.
- [x] Who merges is the stricter of what the branch and the default branch say, `repo` over `person` over `flow`. *Verify:* `run_ship_evals.py repo_in_the_profile`, one check for each pair, and `merging`, check `a-branch-can't-let-flow-merge`.

### Assumptions

- **HIGH** · Claude Code's deny rules hold in every permission mode and don't reach a command a script starts. The baseline's docstring says the first and its eval models the second; tried live here before shipping.
- **HIGH** · `gh pr merge --squash` puts a pull request in this repo's queue. The seat has merged that way (program plan, seat note).
- **HIGH** · `--match-head-commit` is honored on the queue route. Read in gh 2.100.0's source: it goes out as `expectedHeadOid` on `enablePullRequestAutoMerge`, which GitHub documents as "The expected head OID of the pull request". No live merge has tried it. If it flips: a push in the seconds between the check and the call could go in unread.
- **HIGH** · A message the person types ends with Conductor's block naming them as the workspace owner, and another agent's says "another agent chat on behalf of". The orchestrator read both in its own log, and this session's log holds only the second. If Conductor changes the wording, nothing matches and the person merges from the link.

### Risks

- Somebody who can write to the session's log can fake the person's message. This stops an agent that misread something, not one that sets out to lie.
- A one-way door: a wrong merge reaches `main`. Documentation can be reverted, and every doubt ends in "a person merges".

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | cb107c9 | `/flow:critique-plan`: one redirect and two smaller findings, all answered in revision 1. `/flow:audit-plan`: no issues |
| build | tests | pass | fba34f0 | all 54 eval suites, run on this tree; `flow.config.json` has no preflightCmd |
| review | correctness | unknown | fba34f0 | the code changed after it ran |
| review | security | unknown | fba34f0 | the code changed after it ran |
| review | accessibility | not needed | fba34f0 | no file with an accessibility surface changed |
| review | design | not needed | fba34f0 | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | fba34f0 | platform is library, so there is nothing to run |
| review | coverage | unknown | fba34f0 | the code changed after it ran |
| review | plan match | unknown | fba34f0 | the code changed after it ran |
| review | approach | unknown | fba34f0 | the code changed after it ran |

## Decisions

- The class and the merge are two scripts, not one: `/flow:gate` still can't merge, and ship asks it instead of keeping a second definition.
- `ship.py merge` is its own command and not part of `handoff`, because a command that prints a message shouldn't merge anything.
- The clones `/flow:retro` makes never self-merge: Ben was promised those pull requests are his to approve (`dev-docs/feedback/FB-0148-self-reflection-must-stay-covered-replace-harvest-with-one-retro-question.md`).
- Until Ben answered on 2026-12-27, the deny rule (item 4) stayed out, because it stops the orchestrator's seat too.
- Tried live here, 2026-12-27: a deny rule on `gh pr merge` stops the command in this session, bypass mode included, wherever the rule is kept. A rule that asks instead runs silently in Conductor. Tried again with the rules in this repo's settings: `gh pr merge --help` ran in the first seconds after the edit, and was denied from then on.
- `/flow:doctor setup` writes the exact merge line for somebody who picks it, so nobody types it (the orchestrator, 2026-12-27).
- Left for later, from the cleanup readers: `CLAUDE.md` and `AGENTS.md` belong in `doc_patterns.py` and `CODEOWNERS` in `sensitive_paths.py`. Both would widen the review and the plan gate for everyone who uses flow, so they aren't part of this.
- Which documentation merges by itself: the orchestrator, 2026-12-27, "keep Ben's rule for dev-docs/feedback/, dev-docs/workflow.md and CONTRIBUTING.md. They're read when someone looks them up. But draw the line at what loads itself". `CLAUDE.md`, `AGENTS.md` and dot folders waited already; imports and links didn't, and now do. This answers the reviewers' two questions about test data and about the feedback folder.
- The review stops after a fourth round, on the last fixes, by correctness and security only (the orchestrator, 2026-12-27: "This is the last round."). What is still in doubt after it goes in the draft's text.
- The fourth round found nothing that had to be fixed. Its small findings are fixed and tested, and no reader has seen those changes. The security reader's first question, about agents a plugin's manifest names in another folder, is answered by the line about what loads itself: their descriptions are in every session, so they wait. Its second, about pages beside a `SKILL.md`, the orchestrator settled: they wait too.
- The plan gate's own line: escalate, because stakes are red (gate and ship scripts). Settled by the brief, quoted under Approvals. The critique's one redirect was answered before that, with the exact line kept and the reason written in item 1.
- Pages in a skill's folder wait; a page elsewhere that a skill only names doesn't. The orchestrator, 2026-12-27: "Pages a skill points to shape what the agent does once the skill runs, just like pages linked from .claude/rules." By name would be too wide: `/preship` and flow's own skills name `dev-docs/roadmap.md`, `dev-docs/spec.md` and `CONTRIBUTING.md`, which Ben's rule lets merge. An import or a link from a skill is held already. The guide says to list any other in `behaviorBearingDocPatterns`.
- One more review round is approved, after Ben answers about the deny rule: the orchestrator, 2026-12-27, "build the deny rule and its plan revision first, then one read over everything nobody has read yet." Nothing is pushed until then.
- `whoMerges` replaces `selfMerge`, which was never released.
- The person's word is heard only in the chat it was typed in. A worker that says "Ben said merge 12" isn't enough, for the seat either.
- "The bar" is still documentation only. An LLM judge is Ben's question for code pull requests, and the orchestrator put it in the next pull request.
- The setup recordings (`live-*.json`) weren't made again for the new merge lines: that needs four live runs. Their pages hold flow's old default line, which the script reads as `person`.

- The fifth round (all five readers, over everything not yet read) found six things to fix, and all six are fixed with tests: ordinary words didn't take a merge back; a pasted line counted as the person's word; "pushed since" asked when a commit was first checked, not when the branch moved; `repo` was read from the checkout only; the deny rule missed `gh -R owner/repo pr merge`; and a profile's exception was lost when the repo's name had an underscore. **No reader has seen these fixes.** The orchestrator allowed one round.
- Lines a to e of revision 6 came from that round's questions. Line f is the orchestrator's change of 2026-12-27: "Ben answers numbered lists, so "1. yes / 2. merge 12" is how he will actually say it." It reopens one thing the security reader had closed: a line that is exactly `merge 12` in text Ben pastes counts as his. The orchestrator was told.
- What `whose_merge` answers is the stricter of the branch's settings and the default branch's: `repo` over `person` over `flow`. The orchestrator found this in the diff, 2026-12-27: "the rule should hold on its own". Before, only `repo` was taken from the default branch, and the gate's own check of `flow.config.json` was all that stopped a branch from giving itself `flow`. `ship.py merge` uses the same answer now.
- How this one goes to Ben: the orchestrator, 2026-12-27, "the draft way. I'll take it to Ben with my read named, and it's his "merge anyway". No more reader rounds."
- A later message with a merge line and anything else ends an earlier merge: "don't merge 7" above "merge 8" mustn't leave #7 approved.
- A sixth and last round: the orchestrator, 2026-12-27, "over the six fixes plus f", by the readers the change can touch. "If it finds more blockers, fix them with tests and send me the diff of those fixes. I'll read it myself instead of a further round."
- That round found five things to fix, all in how the script hears the person: a skill's text could pass for their word; a "wait" typed while the agent was busy, one without Conductor's block, Stop or a refused tool call didn't take a merge back; a bare "merge 12" followed the agent's folder; and a branch's own settings got past a profile that says `repo`. All are fixed with tests. **No fresh reader has seen these fixes.**
- `ship.py merge 12` goes by when a message was typed, not when the agent got to it, and only a plain message with the owner's block can say yes. Anything it can't place takes a merge back: asking twice costs less than a wrong merge.

## Open questions

None.
