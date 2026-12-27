# Low-risk PRs merge themselves, where the profile says so (Phase 7a)

Branch: conductor/phase-p7a
Deliverable: a PR
Next: review
Waiting: Ben: may agents be stopped from running `gh pr merge` everywhere, the orchestrator's seat included?

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22. His answer to the program plan's three decisions. Decision 1: "Phase 7 — low-risk PRs merge without Ben: yes." Decision 2: "Each phase's plan is approved by machine: yes" (`/flow:critique-plan`, `/flow:audit-plan` and `/flow:gate`). The first two are the row below. The gate says "escalate", because the plan touches the gate and ship scripts; the orchestrator's brief of 2026-12-27 settles that: "The plan is approved by machine inside Ben's approval."

What he said that this builds:

- "Who merges is a profile setting.", Ben, 2026-12-24, as the orchestrator's brief quotes it. At home flow merges low-risk PRs itself, "with the judgment to do it confidently" (`dev-docs/feedback/2026-12-24-who-merges-is-a-profile-setting.md`).

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

Goal. A pull request that changes only documentation merges with no click, in a repo whose owner said flow may do that. Every other pull request, and every repo that says nothing, works exactly as today.

**In**

1. **The setting.** `selfMerge: "docs-only"` in `flow.config.json`; unset, `"none"` or anything else means flow never merges. On a profile page, one exact line: `- Merging: flow merges docs-only pull requests itself. I merge the rest.` Any other wording, two such lines, or a page only the agent can open, means no: a script reads this line, and `profile.py` never decides what a sentence means. `/flow:doctor setup` writes that exact line for somebody who picks it and says that a linked page can't grant it, and `ship.py merge` says why it didn't merge. One reader, in `lib/profile.py`. This repo gets the slot. The schema, the slot table in `docs/workflow.md` and the two places that count 30 slots change with it.
2. **The class,** in `gate-classify.py merge`. It takes nothing on the agent's word: it reads the committed diff and answers `flow` or `human` with the reason. Docs-only means every file is text or a picture that `diff_scope.py` counts as documentation, is a plain file, and is none of: a sensitive path, prose that carries behavior (skills, agents, rules, and for this repo `plugins/flow/docs/` and `template/`), instructions to agents (`CLAUDE.md`, `AGENTS.md`), a license, `CODEOWNERS`, anything in a dot folder. The setting and its lists count only when `flow.config.json` is byte for byte the one on the default branch. This replaces the declared merge inputs (`--diff-class`, `--verify-verdict`, `--confidence`, `--plan-axes-green`, `--plan-result`) and the "verified code" class, which only fed an audit log.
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

## Decisions

- The class and the merge are two scripts, not one: `/flow:gate` still can't merge, and ship asks it instead of keeping a second definition.
- `ship.py merge` is its own command and not part of `handoff`, because a command that prints a message shouldn't merge anything.
- The clones `/flow:retro` makes never self-merge: Ben was promised those pull requests are his to approve (`dev-docs/feedback/FB-0148-self-reflection-must-stay-covered-replace-harvest-with-one-retro-question.md`).

- The deny rule (item 4) isn't in yet. It would also stop the orchestrator's seat, which has merged on Ben's word. The orchestrator, 2026-12-27: "don't land the deny rule in a form that also blocks the orchestrator seat" until he answers. Two "Done means" lines stay open for it. Without it, a pull request flow may not merge is still refused by the script and by every page, but nothing blocks an agent that types the command.
- Tried live here, 2026-12-27: a deny rule on `gh pr merge` stops the command in this session, bypass mode included, wherever the rule is kept. A rule that asks instead runs silently in Conductor.
- `/flow:doctor setup` writes the exact merge line for somebody who picks it, so nobody types it (the orchestrator, 2026-12-27).
- A pull request still in the queue when the wait ends isn't called merged. The next message from the seat names it once it is.
- Left for later, from the cleanup readers: `CLAUDE.md` and `AGENTS.md` belong in `doc_patterns.py` and `CODEOWNERS` in `sensitive_paths.py`. Both would widen the review and the plan gate for everyone who uses flow, so they aren't part of this.
- The plan gate's own line: escalate, because stakes are red (gate and ship scripts). Settled by the brief, quoted under Approvals. The critique's one redirect was answered before that, with the exact line kept and the reason written in item 1.

## Open questions
