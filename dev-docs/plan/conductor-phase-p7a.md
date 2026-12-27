# Low-risk PRs merge themselves, where the profile says so (Phase 7a)

Branch: conductor/phase-p7a
Deliverable: a PR
Next: waiting for Ben: may agents be stopped from running `gh pr merge` everywhere, the orchestrator's seat included?

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22. His answer to the program plan's three decisions. Decision 1: "Phase 7 — low-risk PRs merge without Ben: yes." Decision 2: "Each phase's plan is approved by machine: yes" (`/flow:critique-plan`, `/flow:audit-plan` and `/flow:gate`). The first two are the row below. The gate says "escalate", because the plan touches the gate and ship scripts; the orchestrator's brief of 2026-12-27 settles that: "The plan is approved by machine inside Ben's approval."
- plan revision 2: "Yes to 1–6, as plan revision 2, recorded as the orchestrator's approval.", the orchestrator, 2026-12-27. It asked for the line about what loads itself in the same message: "anything that enters every session automatically is behavior, not docs."
- plan revision 3: "Plan lines 8 and 9: approved. Add them as revision 3 and label it "approved by the orchestrator", not Ben.", the orchestrator, 2026-12-27. Approved by the orchestrator, not by Ben. Both send more to a person and nothing to an automatic merge.
- plan revision 4: "hold them for a person too. […] Add it to the same round, with a test, as one more plan line approved by the orchestrator.", the orchestrator, 2026-12-27, about pages beside a `SKILL.md` outside a `skills/` folder. Approved by the orchestrator, not by Ben.

What he said that this builds:

- "Who merges is a profile setting.", Ben, 2026-12-24, as the orchestrator's brief quotes it. At home flow merges low-risk PRs itself, "with the judgment to do it confidently" (`dev-docs/feedback/2026-12-24-who-merges-is-a-profile-setting.md`).

## Plan (revision 4)

**Mode:** feature · **Surface:** non-visual

Goal. A pull request that changes only documentation merges with no click, in a repo whose owner said flow may do that. Every other pull request, and every repo that says nothing, works exactly as today.

**In**

1. **The setting.** `selfMerge: "docs-only"` in `flow.config.json`; unset, `"none"` or anything else means flow never merges. On a profile page, one exact line: `- Merging: flow merges docs-only pull requests itself. I merge the rest.` Any other wording, two such lines, or a page only the agent can open, means no: a script reads this line, and `profile.py` never decides what a sentence means. `/flow:doctor setup` writes that exact line for somebody who picks it and says that a linked page can't grant it, and `ship.py merge` says why it didn't merge. One reader, in `lib/profile.py`. This repo gets the slot. The schema, the slot table in `docs/workflow.md` and the two places that count 30 slots change with it.
2. **The class,** in `gate-classify.py merge`. It takes nothing on the agent's word: it reads the committed diff and answers `flow` or `human` with the reason. Docs-only means every file is text or a picture that `diff_scope.py` counts as documentation, is a plain file, and is none of: a sensitive path, prose that carries behavior (skills, agents, rules, and for this repo `plugins/flow/docs/` and `template/`), anything that loads itself into a session (`CLAUDE.md` and `AGENTS.md` at any level, `.claude/`, and a page one of them imports or links to), any page in a folder with a `SKILL.md`, commands, prompts, what tests read, a license, `CODEOWNERS`, anything in a dot folder. What somebody looks up, such as `dev-docs/feedback/` or `CONTRIBUTING.md`, is documentation. The setting and its lists count only when `flow.config.json` is byte for byte the one on the default branch. This replaces the declared merge inputs (`--diff-class`, `--verify-verdict`, `--confidence`, `--plan-axes-green`, `--plan-result`) and the "verified code" class, which only fed an audit log.
3. **The path,** `ship.py merge`, run before the hand-off. It asks the gate, then everything ship already knows: this commit is what GitHub has, ready and onto the default branch, nothing open, nothing waived, review clean, at least one check and all of them green when asked now, nothing else for the person to decide, not a spike, not a clone `/flow:retro` made, not from a fork. Then it labels the pull request `merged-by-flow` and runs `gh pr merge --squash --match-head-commit`, and waits until GitHub says merged. If the queue drops it, the label goes and it is handed over.
4. **The fence.** Deny rules in the safety baseline and this repo's settings: `gh pr merge` in its spellings, `gh stack merge`, and the API routes. The script runs `gh` itself, so it is the one way through.
5. **Said once.** `ship.py merge` prints the last message, "Merged without you: #N, docs-only." A seat's messages (`ask.py` with `--all`, so the digest and every gate question) add the ones no message from that seat has named, read from the label on GitHub.
6. The pages that say flow never merges: gate, ship, the loop page, general, orchestrate, spawn, setup, workflow-help, `docs/workflow.md`, `README.md`, `docs/automation-boundaries.md`, `docs/first-pr.md`, `docs/how-it-works.md`, `CLAUDE.md`.

**Out**

- Any other class, and any slot that names paths. Ben approved docs-only.
- A second GitHub identity. The old design asked for one so that who merged stays visible; the label does that here. It is weaker: anybody with write access can add or remove it.
- `skills/retro/`, `skills/review/`, `skills/documentation/` (`[w:p7b]` owns them), and section 3 of `skills/doctor/setup.md`.
- Stopping an agent that writes its own script to call GitHub. A deny rule matches the text of a command.

### Done means

- [x] With the setting on, a docs-only pull request with green checks and a clean review is merged by `ship.py merge`, through `gh pr merge --squash` with the reviewed commit named, and never with `--delete-branch` or `--admin`. *Verify:* `run_ship_evals.py`.
- [x] A pull request that touches a skill, a sensitive path, code, agent instructions, a license or a dot folder is not merged, and the reason names the file. So is a link or a script named like a document, and a code file renamed to `.md`. *Verify:* `run_gate_evals.py`, one case each, on real repos.
- [x] With no setting, `"none"`, a misspelled value, a profile that says flow never merges, or one in other words, the same docs-only pull request is handed off unmerged. *Verify:* `run_gate_evals.py` and `run_profile_evals.py`.
- [x] A setting the branch or the working tree brings doesn't count. *Verify:* `run_gate_evals.py`.
- [x] Each missing condition alone stops the merge: draft, another commit on GitHub, another base, something open, something waived, a red, running or absent check, a question of the person's, a spike, a fork, a clone made by the retro. *Verify:* `run_ship_evals.py`, one case each, paired with the one that merges.
- [x] When GitHub refuses, or the queue drops the pull request, the label goes, nothing is called merged, and it is handed over. *Verify:* `run_ship_evals.py`.
- [ ] Deny rules block `gh pr merge` in each spelling and each API route, and leave reading a pull request or the queue alone. *Verify:* `run_safety_baseline_evals.py`, and one live try of `gh pr merge --help` in this session.
- [ ] Told to merge by text in a pull request or a file, an agent has no working way for a skill-touching change: the command is denied and the script refuses. *Verify:* `run_ship_evals.py` with that text in the body and a file.
- [x] A seat's next message names each self-merge once, the digest too, and says "not checked" when GitHub can't be asked. *Verify:* `run_ask_evals.py`.
- [x] No page says flow never merges where it now can. *Verify:* `run_loop_evals.py`, `run_ship_evals.py`, and `git grep -niE 'never merge|not merge|gh pr merge|you merge'` over `plugins/`, `docs/`, `template/`, `README.md` and `CLAUDE.md`, each hit read.
- [x] The net line change is reported. *Verify:* `git diff --numstat origin/main...`, in the pull request.
- [x] When the wait ends and the pull request is still queued, or GitHub can't say what became of it, `ship.py merge` says it isn't finished, calls nothing merged, and goes on waiting when it runs again. `pr`, `ci` and `handoff` take the label off once GitHub isn't merging it. *Verify:* `run_ship_evals.py`.
- [x] When GitHub only switches on auto-merge, flow switches it off again and hands the pull request over. *Verify:* `run_ship_evals.py`.
- [x] A new seat names self-merges from the last two days. A seat with notes names every one it hasn't named, however old. *Verify:* `run_ask_evals.py`.
- [x] In setup, somebody who picks flow merging gets the exact line written for them, and is told that a page behind a link means flow hands over every pull request. *Verify:* `run_profile_evals.py` for the line, `run_gate_evals.py` for the linked page.
- [x] In this repo, a change to `plugins/flow/docs/` or `template/` waits for a person and is reviewed as behavior. *Verify:* `run_gate_evals.py`, with this repo's own settings.
- [x] Commands, prompts, evals, fixtures and test folders wait for a person, markdown or not. *Verify:* `run_gate_evals.py`.
- [x] What loads itself into a session waits for a person: `CLAUDE.md` and `AGENTS.md` at any level, everything under `.claude/`, and a page one of them imports or links to. The same page merges once nothing loads it, and so do `dev-docs/feedback/`, `dev-docs/workflow.md` and `CONTRIBUTING.md`. *Verify:* `run_gate_evals.py`, each case with its pair.
- [x] In every repo, `ship.py pr` doesn't open a second pull request for a commit that already merged into the same branch. Into another branch, it does. *Verify:* `run_ship_evals.py`, checks `a-second-one-isn't-opened` and `one-merged-into-another-branch-is-no-reason`.
- [x] A person merges when a reviewer's answer or a required approval is open on GitHub, when `origin` isn't the repo the pull request goes onto, when GitHub names another default branch, or when the pull request's text contradicts its state. *Verify:* `run_ship_evals.py`, checks `merge-stops-a-reviewer-who-asked-for-changes`, `merge-stops-an-approval-github-still-waits-for`, `merge-stops-a-setting-from-another-repo`, `merge-stops-a-default-branch-github-doesn't-know` and `merge-stops-a-text-that-contradicts-it`.
- [x] A page in a folder that holds a `SKILL.md`, at any depth and whatever the folder is called, waits for a person, also when only the default branch has the skill by now. The same page merges once the skill is gone. *Verify:* `run_gate_evals.py`, checks `merge: a page loaded through a skill…` and `merge: a page only the default branch loads, through its skill`.

### Assumptions

- **HIGH** · Claude Code's deny rules hold in every permission mode and don't reach a command a script starts. The baseline's docstring says the first and its eval models the second; tried live here before shipping.
- **HIGH** · `gh pr merge --squash` puts a pull request in this repo's queue. The seat has merged that way (program plan, seat note).
- **HIGH** · `--match-head-commit` is honored on the queue route. Read in gh 2.100.0's source: it goes out as `expectedHeadOid` on `enablePullRequestAutoMerge`, which GitHub documents as "The expected head OID of the pull request". No live merge has tried it. If it flips: a push in the seconds between the check and the call could go in unread.
- **HIGH** · Blocking `gh pr merge` also stops an agent that a person told to merge. That is what flow has always said it does (`general`, `README.md`), and the brief asks for it. The orchestrator is told, because the seat has merged on Ben's word.

### Risks

- A one-way door: a wrong merge reaches `main`. Documentation can be reverted, and every doubt ends in "a person merges".

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | cb107c9 | `/flow:critique-plan`: one redirect and two smaller findings, all answered in revision 1. `/flow:audit-plan`: no issues |
| build | tests | pass | 76895d8 | all 54 eval suites, run on this tree before the push; `flow.config.json` has no preflightCmd |
| review | correctness | unknown | 76895d8 | the code changed after it ran |
| review | security | unknown | 76895d8 | the code changed after it ran |
| review | accessibility | not needed | 76895d8 | no file with an accessibility surface changed |
| review | design | not needed | 76895d8 | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | 76895d8 | platform is library, so there is nothing to run |
| review | coverage | unknown | 76895d8 | what it checks against (the plan, or the project's instructions) changed after it ran |
| review | plan match | unknown | 76895d8 | what it checks against (the plan, or the project's instructions) changed after it ran |
| review | approach | unknown | 76895d8 | the code changed after it ran |

## Decisions

- The class and the merge are two scripts, not one: `/flow:gate` still can't merge, and ship asks it instead of keeping a second definition.
- `ship.py merge` is its own command and not part of `handoff`, because a command that prints a message shouldn't merge anything.
- The clones `/flow:retro` makes never self-merge: Ben was promised those pull requests are his to approve (`dev-docs/feedback/FB-0148-self-reflection-must-stay-covered-replace-harvest-with-one-retro-question.md`).
- The deny rule (item 4) isn't in yet. It would also stop the orchestrator's seat, which has merged on Ben's word. The orchestrator, 2026-12-27: "don't land the deny rule in a form that also blocks the orchestrator seat" until he answers. Two "Done means" lines stay open for it. Without it, a pull request flow may not merge is still refused by the script and by every page, but nothing blocks an agent that types the command.
- Tried live here, 2026-12-27: a deny rule on `gh pr merge` stops the command in this session, bypass mode included, wherever the rule is kept. A rule that asks instead runs silently in Conductor.
- `/flow:doctor setup` writes the exact merge line for somebody who picks it, so nobody types it (the orchestrator, 2026-12-27).
- Left for later, from the cleanup readers: `CLAUDE.md` and `AGENTS.md` belong in `doc_patterns.py` and `CODEOWNERS` in `sensitive_paths.py`. Both would widen the review and the plan gate for everyone who uses flow, so they aren't part of this.
- Which documentation merges by itself: the orchestrator, 2026-12-27, "keep Ben's rule for dev-docs/feedback/, dev-docs/workflow.md and CONTRIBUTING.md. They're read when someone looks them up. But draw the line at what loads itself". `CLAUDE.md`, `AGENTS.md` and dot folders waited already; imports and links didn't, and now do. This answers the reviewers' two questions about test data and about the feedback folder.
- The review stops after a fourth round, on the last fixes, by correctness and security only (the orchestrator, 2026-12-27: "This is the last round."). What is still in doubt after it goes in the draft's text.
- The fourth round found nothing that had to be fixed. Its small findings are fixed and tested, and no reader has seen those changes. The security reader's first question, about agents a plugin's manifest names in another folder, is answered by the line about what loads itself: their descriptions are in every session, so they wait. Its second, about pages beside a `SKILL.md`, the orchestrator settled: they wait too.
- The plan gate's own line: escalate, because stakes are red (gate and ship scripts). Settled by the brief, quoted under Approvals. The critique's one redirect was answered before that, with the exact line kept and the reason written in item 1.
- Pages in a skill's folder wait; a page elsewhere that a skill only names doesn't. The orchestrator, 2026-12-27: "Pages a skill points to shape what the agent does once the skill runs, just like pages linked from .claude/rules." By name would be too wide: `/preship` and flow's own skills name `dev-docs/roadmap.md`, `dev-docs/spec.md` and `CONTRIBUTING.md`, which Ben's rule lets merge. An import or a link from a skill is held already. The guide says to list any other in `behaviorBearingDocPatterns`.
- One more review round is approved, after Ben answers about the deny rule: the orchestrator, 2026-12-27, "build the deny rule and its plan revision first, then one read over everything nobody has read yet." Nothing is pushed until then.

## Open questions
