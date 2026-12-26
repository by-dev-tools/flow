# Lesson harvest becomes one question at the retro (Phase 6a)

Branch: conductor/phase-6a-harvest-retro
Deliverable: a PR
Next: plan

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-26, passed on by the orchestrator. Item 1 was starting Phase 6.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The spec is `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`, "Decisions after Phase 0" item 2 and Phase 6, narrowed by the orchestrator's brief of 2026-12-26. The deletions are the `6` rows of `dev-docs/research/2026-12-flow-inventory.md`.

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

Goal. Flow still learns from the projects that use it, with one question at `/flow:retro` instead of a queue, a scoring engine and a drain. Lessons sharpen the rules that exist instead of piling up beside them. Flow ends smaller.

**In**

1. **The question.** `/flow:retro` ends its hand-off with one question: "Anything about flow itself that should change?" When the session showed something, it names that and recommends it, so "yes" is enough. No answer is a no, and nothing is saved for later. A yes becomes one short PR against flow, made in a fresh clone, shipped through `/flow:ship`, never merged.
2. **Nothing leaks.** `sanitize_tokens.py` stays and gets stronger.
   - It works out what to keep out by itself, from the project the retro ran in: the repo's owner, name and host, its main folder, the names of the people in its log, and the domain of the work email. The agent adds names git can't know, such as a product or a customer. It refuses to run when it has nothing to look for. Today an unreadable token list is a warning and the text passes.
   - Two checks. `scan` reads the short brief before anyone acts on it. `guard` installs a pre-push hook in the clone, which reads everything about to be public: branch name, commit authors and messages, file names, added lines. It refuses a file it can't read. `pr-body.py` runs the same check on the PR's text before writing it.
   - The PR is built by an agent that has the brief and not the conversation, because ship reads the conversation for feedback and that one is about the other project.
   - A name that is an ordinary word can be let through only by the person.
3. **Harvest goes.** `skills/contribute/`, `skills/log-disagreement/`, `harvest_lesson.py`, `contribution_store.py`, `log_disagreement.py`, `DISAGREE.md`, Step 4c in ship and ship-spike with the lesson block in `pr-body.py`, the queue-nudge hook, doctor Check 2.8, the drift check's pass for contribute PRs, the harvest half of `extract_session.py`, four settings and two eval files.
4. **The rest of the inventory's phase 6 list.** `tools/memory/` with its setting, its eval and the three calls to it in ship and ship-spike; `skills/exploration/`; `lib/arg_placeholders.py`, whose check on skill files moves to `evals/`. Four skills use one part of that file at run time, the argument-file name. It stays as `lib/arg_path.py`.
5. **Lessons consolidate.** The documentation skill's feedback section gains the rule: apply, broaden or replace an existing rule first; add one only when nothing covers it, and say why; aim for judgment, not one-off fixes. The retro uses it when it writes lessons, and proposes what to prune. The person approves every deletion. The dev-side mirror gets it too, and Ben's words go in a feedback entry.

**Out**

- Everything else in ship and ship-spike (6b), including rewriting the rest of Step 4b.
- `CLAUDE.md`'s layout table beyond the rows of deleted files.
- Deleting the ten lessons already saved in `.flow-lessons/` and `dev-docs/contributions-rescue/`. They are lessons, so Ben decides. The PR lists each with a recommendation.
- Other machines' user-scope queues. The release note says where they are.

### Done means

- [ ] `/flow:retro` asks the flow question once per run, at the end. A yes makes one PR through `/flow:ship` and never merges. *Verify:* `run_retro_question_evals.py` reads the skill text, each "never" paired with the thing it protects, and fails on a planted copy with the question removed, asked per PR, or merging.
- [ ] A planted project name blocks the PR. *Verify:* `run_retro_question_evals.py` runs the shipped commands against a real work repo and a real clone: a name in the branch, author email, commit message, file name, an added line, or the PR body each stops it, and nothing reaches the remote. The same change without the name goes through.
- [ ] The check fails closed. *Verify:* no names to look for, an unreadable list, a missing repo, a file it can't read and a broken git each exit non-zero.
- [ ] The check works from flow's own repo too: there is nothing to keep out, and it says so. *Verify:* same file.
- [ ] No harvest left. *Verify:* `git grep` for each deleted name finds only history, release notes, feedback, archives, and the two eval checks that forbid them; paired with a known hit.
- [ ] `tools/memory/`, `skills/exploration/` and `lib/arg_placeholders.py` are gone, and the four skills that name an argument file still get the same path. *Verify:* `run_arg_safety_evals.py`.
- [ ] A follow-up marked `Surfaces when:` can still be found. *Verify:* `run_two_pr_evals.py` and `run_profile_evals.py` run the documented search.
- [ ] The consolidation rule is in the documentation skill and the retro, and the feedback entry quotes Ben exactly. *Verify:* `run_retro_question_evals.py` for the first two; read against the brief for the quote.
- [ ] A contribute-labelled PR no longer skips the drift check. *Verify:* `check-flow-drift.py --selftest`.
- [ ] The PR reports the net line change for plugin and evals, and the program total against 24,000. *Verify:* `git diff --numstat` against `origin/main`.

### Assumptions

- **HIGH** · Harvest is replaced by the question, with no queue. FB-0148 and the program's decision 2.
- **HIGH** · A pre-push hook stops a push from the clone. Git runs it before anything is sent. The clone sets its own hooks path, so a global one can't switch it off. `--no-verify` would skip it, and the skill forbids that.
- **MEDIUM** · Moving the check on skill files to `evals/` takes doctor Check 1.5 with it, which also read a project's own skills. The inventory calls it a check on flow's own files. If it flips: doctor keeps the check and the file stays in `lib/`. The PR names it.
- **MEDIUM** · The host can start an agent without this conversation. If it flips: the same agent does it, takes nothing but the brief, and the hook still reads everything.
- **MEDIUM** · Nothing scans for meaning. A brief can describe a private product without naming it. The brief is short, written for a stranger, and shown with the PR link.

### Risks

- Eval files share what is being deleted (`arg_placeholders`, the ship text). The sweep runs before and after.
- An ordinary-word project name ("app") blocks every push until the person clears it. That is the safe direction, and the message says what to do.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

- The question replaces `/flow:contribute`'s own PR path, so retro PRs go through `/flow:ship` like any other, and the drift check's exception for contribute PRs goes.
- The hook copies the script into the clone's `.git`. The PR can't edit the copy that judges it, and an update of the installed plugin can't remove it.

## Open questions
