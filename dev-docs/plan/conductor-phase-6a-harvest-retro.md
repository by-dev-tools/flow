# Lesson harvest becomes one question at the retro (Phase 6a)

Branch: conductor/phase-6a-harvest-retro
Deliverable: a PR
Next: waiting for Ben: whether to merge
Waiting: Ben, on the ten saved lessons (under Open questions). It doesn't hold up the PR.

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-26, passed on by the orchestrator. Item 1 was starting Phase 6.
- plan revision 2: "yes, add all six "Done means" lines. This is the orchestrator's approval, not Ben's", the orchestrator, 2026-12-26
- plan revision 3: "2 yes. Record both as the orchestrator's answers.", the orchestrator, 2026-12-26

Revision 2 adds six "Done means" lines the review's coverage reader asked for. The fourth was approved because it matches the inventory's verdict for
`lib/arg_placeholders.py` ("a check on flow's own skill files; move to evals/"), which is part of the program Ben approved. The PR says plainly what consumer
projects lose, so Ben sees it at merge. Revision 3 adds the line on commit authors.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The decision also names `/flow:gate`. It sends anything under `sensitivePaths` to a person, as it should, and Ben's yes above is that person's answer. The spec is `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`, "Decisions after Phase 0" item 2 and Phase 6, narrowed by the orchestrator's brief of 2026-12-26. The deletions are the `6` rows of `dev-docs/research/2026-12-flow-inventory.md`.

## Plan (revision 3)

**Mode:** feature · **Surface:** non-visual

Goal. Flow still learns from the projects that use it, with one question at `/flow:retro` instead of a queue, a scoring engine and a drain. Lessons sharpen the rules that exist instead of piling up beside them. Flow ends smaller.

**In**

1. **The question.** `/flow:retro` ends its hand-off with one question: "Anything about flow itself that should change?" When the session showed something, it names that and recommends it, so "yes" is enough. No answer is a no, and nothing is saved for later. A yes becomes one short PR against flow, made in a fresh clone, shipped through `/flow:ship`, never merged.
2. **Nothing leaks.** `sanitize_tokens.py` stays and gets stronger.
   - It works out what to keep out by itself, from the project the retro ran in: the repo's owner and name, its host unless that is a public one such as github.com, its main folder, the full names of the other people in its log, and the domain of the work email unless that is a public mail provider. The person's own git name, and flow's own owner and name, are never on the list: both are already public in flow. The agent adds names git can't know, such as a product or a customer. It refuses to run when it has nothing to look for. Today an unreadable token list is a warning and the text passes.
   - Two checks. `scan` reads the short brief before anyone acts on it. `guard` installs a pre-push hook in the clone, which reads everything about to be public: branch name, commit authors and messages, file names, added lines. It refuses a file it can't read. `pr-body.py` runs the same check on the PR's title and text before writing them.
   - The brief is held to the strict shape rules as today: no path, link, address or design token at all. Commits and the PR's text can't be, because flow's own are full of links and flags. There, a path, link, address or token is refused unless flow's `main` already holds it or it is a link into flow's own repo.
   - The PR is built by an agent that has the brief and not the conversation, because ship reads the conversation for feedback and that one is about the other project.
   - A name that is an ordinary word can be let through only by the person.
3. **Harvest goes.** `skills/contribute/`, `skills/log-disagreement/`, `harvest_lesson.py`, `contribution_store.py`, `log_disagreement.py`, `DISAGREE.md`, Step 4c in ship and ship-spike with the lesson block in `pr-body.py`, the queue-nudge hook, doctor Check 2.8, the drift check's pass for contribute PRs, the harvest half of `extract_session.py`, four settings, two eval files, and the retro's own calls to them (§3a and §3b). The retro kept `last_retro.json` in the harvest folder. It moves to `~/.claude/plugins/data/flow/last_retro.json`, and the retro carries an old one over from the default place.
4. **The rest of the inventory's phase 6 list.** `tools/memory/` with its setting, its eval and every call to it, in ship, ship-spike and the retro; `skills/exploration/`; `lib/arg_placeholders.py`, whose check on skill files moves to `evals/`. Four skills use one part of that file at run time, the argument-file name. It stays as `lib/arg_path.py`.
5. **Lessons consolidate.** The documentation skill's feedback section gains the rule: apply, broaden or replace an existing rule first; add one only when nothing covers it, and say why; aim for judgment, not one-off fixes. The retro uses it when it writes lessons, and proposes what to prune. The person approves every deletion. The dev-side mirror gets it too, and Ben's words go in a feedback entry.

**Out**

- Everything else in ship and ship-spike (6b), including rewriting the rest of Step 4b.
- `CLAUDE.md`'s layout table beyond the rows of deleted files.
- Deleting the ten lessons already saved in `.flow-lessons/` and `dev-docs/contributions-rescue/`. They are lessons, so Ben decides. The PR lists each with a recommendation.
- Other machines' user-scope queues. The release note says where they are.

### Done means

- [x] `/flow:retro` asks the flow question once per run, at the end. A yes makes one PR through `/flow:ship` and never merges. *Verify:* `run_retro_question_evals.py` reads the skill text, each "never" paired with the thing it protects, and fails on a planted copy with the question removed, asked per PR, or merging.
- [x] A planted project name blocks the PR. *Verify:* `run_retro_question_evals.py` runs the shipped commands against a real work repo and a real clone: a name in the branch, author email, commit message, file name, an added line, the PR title, or the PR body each stops it, and nothing reaches the remote. The same change without the name goes through, with one person as author in both repos, a github.com remote, ship's own commit trailer and a rendered PR body.
- [x] The check fails closed. *Verify:* no names to look for, an unreadable list, a missing repo, a file it can't read and a broken git each exit non-zero.
- [x] The check works from flow's own repo too: there is nothing to keep out, and it says so. *Verify:* same file.
- [x] No harvest left. *Verify:* `git grep` for each deleted name finds only history, release notes, feedback, archives, and the two eval checks that forbid them; paired with a known hit.
- [x] `tools/memory/`, `skills/exploration/` and `lib/arg_placeholders.py` are gone, and the four skills that name an argument file still get the same path. *Verify:* `run_arg_safety_evals.py`, and the same `git grep` with `tools/memory` and `memoryHardCap`.
- [x] A bare `/flow:retro` starts where the last one stopped when the old file was in the default place. Otherwise it looks back 7 days. No reviewer promises that pushback is logged. *Verify:* `run_merge_status_evals.py` runs the shipped block with an old file in place; `run_retro_question_evals.py` for the promise.
- [x] A follow-up marked `Surfaces when:` can still be found. *Verify:* `run_two_pr_evals.py` and `run_profile_evals.py` run the documented search.
- [x] The consolidation rule is in the documentation skill and the retro, and the feedback entry quotes Ben exactly. *Verify:* `run_retro_question_evals.py` for the first two; read against the brief for the quote.
- [x] A contribute-labelled PR no longer skips the drift check. *Verify:* `check-flow-drift.py --selftest`.
- [x] A home path, link, email address or design token is refused in the brief even when no project is named, and in a push or the PR unless flow already shows it. *Verify:* `run_retro_question_evals.py`.
- [x] As a commit's author or committer only, a listed name passes when flow's history already shows it, or when it is the person's whole GitHub account in a noreply address. Anywhere else it still blocks. *Verify:* `run_retro_question_evals.py` (`from-their-own-account`, `that-account-in-a-file`, `a company's account`).
- [x] `--allow` lets through only the word given, and the retro uses it only on the person's yes. *Verify:* same file.
- [x] The agent that builds the PR gets only the brief and the clone, and the person sees the brief with the link. *Verify:* same file, on the skill text.
- [x] `/flow:doctor` no longer checks a project's own skills for arguments put into shell commands. Flow still checks its own. *Verify:* `run_arg_safety_evals.py`, and the release note says it.
- [x] A deferred item that names a touched file is raised with the person, not built unasked. *Verify:* `run_retro_question_evals.py`.
- [x] The PR reports the net line change for plugin and evals, and the program total against 24,000. *Verify:* line counts against `origin/main`, in the history entry.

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
| plan | fresh read | pass | bbeacdf | two readers who didn't write it, in the rows below |
| plan | plan critic | pass | bbeacdf | `/flow:critique-plan`: 2 blockers, 2 follow-ups; all folded in |
| plan | auditor | pass | bbeacdf | `/flow:audit-plan`: 4 unverified assumptions; all folded in |
| build | tests | not needed | cb222df | flow.config.json has no preflightCmd |
| review | correctness | pass | cb222df | a fresh reader, 3 of 3 files: 11 smaller findings |
| review | security | pass | cb222df | a fresh reader, 3 of 3 files: 2 smaller findings |
| review | accessibility | not needed | cb222df | no file with an accessibility surface changed |
| review | design | not needed | cb222df | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | cb222df | platform is library, so there is nothing to run |
| review | coverage | pass | cb222df | a fresh reader, 79 of 79 files: 1 smaller findings |
| review | plan match | pass | cb222df | a fresh reader, 79 of 79 files: 2 smaller findings |

## Decisions

- The question replaces `/flow:contribute`'s own PR path, so retro PRs go through `/flow:ship` like any other, and the drift check's exception for contribute PRs goes.
- The hook copies the script into the clone's `.git`. The PR can't edit the copy that judges it, and an update of the installed plugin can't remove it.

- Plan review: the critic (2 blockers, 2 follow-ups) and the auditor (4 assumptions) overlapped on three points. All are folded in above: the title, the person's own name and public hosts, and the retro's own calls and watermark.

- One command checks the brief and makes the clone, not two (`scan`, then `guard`) as planned. With two, a name given to one could be missing from the other. `/simplify` found it.
- "No harvest left" is read with three exceptions the eval names: the roadmap (a backlog; `Closes` lines end its items), `tools/rule-activation/` (recorded runs and
  the prompts that made them), and the point-in-time research note of 2026-08-22.
- The check gained rules the plan didn't list: every remote must be flow's before a project counts as flow, and a commit author's address must be one flow
  already shows or a noreply one.
- An author's GitHub noreply address is still searched for names, and only a name equal to the whole account passes. The review suggested leaving those addresses
  out, but a company-managed account (`sam_acmepay`) has the company in it. A first-time contributor whose surname is also their email domain has to
  ask for `--allow`; that is rare, and it errs the safe way.
- A two-letter part of a host counts as a name only when it is the main one (`hp.com`, not `eu.acmepay.com`). The review suggested dropping all of them, which would
  have let a company with a two-letter name through.
- Endings such as `.cloud` or `.design` stay on the list as names. Dropping every last part, as the review suggested, would lose a company whose internal hosts end in
  its own name (`wiki.acmepay`). A refused ordinary word is the cheaper mistake.
- People named only in a `Co-authored-by` line count as people in the log, since a squashed merge keeps them nowhere else.
- Doctor's Check 1.5 went with `arg_placeholders.py`. It also read a project's own skills. The PR names it.
- The `.flow-lessons` exception in `record.py` went too: nothing writes there now.
- Five roadmap items close because what they describe is gone. They are named in the history entry.

- A fourth review round, past the usual three. The orchestrator, 2026-12-26, not Ben: "1 yes, scoped: run a fourth round only on the last fix commit's diff, with only the
  readers that bear on it (correctness and security). Not a full re-review. If that round finds another blocker, stop and open the PR as a draft that names it;
  don't start a fifth." Then, on the two readers that check the plan: "Yes: run coverage and plan-match on the final code, in the same round as correctness and
  security. Same rule: a blocker from any reader means a draft that names it, and no fifth round."

## Open questions

**What happens to the ten lessons harvest had saved?** They are in `.flow-lessons/`, and the first three are also in `dev-docs/contributions-rescue/`.
Nothing reads them now. Recommendation: fold four into rules that exist, drop six, then delete both folders in a small docs PR. High confidence on
the drops, medium on the four.

| lesson | recommendation |
|---|---|
| A note that something was out of reach needs a date to check it again | fold into the documentation rule on recorded rejections |
| When a check covers less than it says, measure the whole gap before fixing one case | fold into `general.md`, consistency item 4 |
| A list built by searching can't show that a member left | fold into `general.md`, consistency item 3 |
| Name a planted break after what it does, and check that it does it | fold into `general.md`, consistency item 4 |
| Ship never says whether a docs-only change bumps the version | drop: versions are gone |
| Saving lessons made the review look out of date | drop: both parts are gone |
| A sweep must include new files | drop: `FB-0133` says it |
| A rule that is stated isn't a rule that is followed; test the template | drop: item 4 already says to test where the claim is made |
| Say where an identifier has to be unique | drop: `FB-0132` says it |
| Wrapping up a worker means archiving its workspace too | drop: `FB-0143` says it |
