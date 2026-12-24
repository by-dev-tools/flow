# The loop, the feature record, and work that picks up anywhere (Phase 2a)

Branch: conductor/phase-2a-loop-feature-record-model-era-refresh
Deliverable: a PR
Next: waiting for Ben: merge the pull request?

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22 — his decision 2 hands each phase's plan to the machine
  checks; the plan critic and the auditor stood in (rows below), as the dispatch brief of 2026-12-24 sets out.

  Seven "Done means" lines were added on 2026-12-24 for work this scope already covered. The orchestrator, under
  Ben's overnight authority: "yes — all seven. Approved on Ben's behalf".

  Five more followed from the second coverage pass, on the same authority: "yes to both, approved on Ben's behalf
  (reversible) and logged. 1. Add the five Done-means lines. 2. Waive the walkthrough: platform library, nothing to run."
  The last two lines are work the orchestrator handed over once 2b merged (#201): "remove the warnings", "add an eval that
  runs the two together", and "handle the 'ask' state rather than falling back".

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

**Goal.** Any agent can take a request, see which deliverable was asked for, start at the first step whose
input is missing, review and fix its own work, and stop only for a short closed list. What it needs to
continue is one file per branch, so nothing is reconciled after a merge. Flow ends smaller.

Program: [Phase 2](../handoffs/2026-12-22-model-era-workflow-refresh.md). Spec:
[profiles and portability](../research/2026-12-profiles-and-portability.md) §1, §5, §11 and Appendix.
Direction: [Ben, 2026-12-24](../feedback/2026-12-24-the-request-names-the-deliverable.md).

**In**
1. *The loop page*, `plugins/flow/skills/flow/SKILL.md`: neutral markdown, no inline shell, no `Skill()`
   calls, no `context: fork`. Starts from the Appendix page and closes its three measured gaps (commit
   trailers, following a guide is not a scope change, `not needed`). It adds the deliverable, the entry rule
   and the stop list. On Claude, the existing `/flow:*` skills do the steps.
2. *The record*, `skills/flow/lib/record.py`:
   - `path [--docs-dir D]` prints this branch's record path. Home: `planPath` minus `.md`, then
     `/<branch>.md` with `/` as `-`. With `--docs-dir D`: `D/plan/<branch>.md`. It never imports profile
     code; it runs 2b's lookup for the folder.
   - `check [FILE|-] --for build|merge` reads a file or text and exits non-zero with reasons. `build` needs
     passing plan rows *and* an approval, so an approval written early opens nothing. A delegated approval
     quotes the person's delegating words and names the checks that stood in; those checks must have rows.
   - `list` prints each unmerged remote branch's record and its `Next` line, which is how an agent on another
     machine finds the feature and how `/flow:orchestrate` reads progress.
3. *Every reader and writer of the plan uses it:* ship, ship-spike, verify-build, audit-coverage,
   audit-skips, prototype, autoplan, gate, orchestrate, critique-plan, audit-plan, plan-discipline,
   documentation, general, `docs/workflow.md`. `walk_extract.py` accepts "Done means" as the criteria
   heading, so every parser reads a record. The two plan reviewers read the branch's record when there is
   no argument, and the session's plan when there is no record.
4. *Delete `/flow:land`*, its evals and CI job, the landing-PR code in `merge-status.py`, retro's §3, and the
   dropped `docs: land` exceptions. **The roadmap stays untouched by ship.** An item is done when a history
   entry names it on a `**Closes:**` line (Phase 1 already writes it); whoever reads the roadmap to pick
   work checks those lines, and deletes closed items next time they edit it. Removing the item in the
   finishing PR was the first idea; plain removal conflicts when two neighbouring items finish together
   (measured).
5. *Delete `agents/planner.md` and `agents/docs.md`.* Both exist to write the shared plan doc or to do what
   the main agent does; the merged inventory (#196) gives both "delete, Phase 2".
6. *Stops outside the closed list go.* Ship's "wait for an explicit 'ship it'" and workflow.md Step 8's
   "stop and present" don't apply when the request's deliverable is a PR. The five stops on the list stay.
7. *Ship writes history, feedback and release notes where the resolver says* (added by the orchestrator
   before approval, from 2b's review). Ship 4a, 5 and 5b, and ship-spike's equivalents, ask
   `resolve-doc-slot.sh` instead of hardcoding `dev-docs/…`. The 5b gate asks whether this branch's entry
   exists there; for a folder outside the repo, that is an entry naming this branch.
8. *`dev-docs/plan.md` stays as an archive*, with one line at the top saying so. Template, schema and
   `docs/` describe one record per branch.

9. *After #201 merged* (orchestrator, 2026-12-24): the record and ship follow a profile, and ask when there is neither
   a config nor a profile. The "don't run ship here" warnings go, and so do the doctor exemptions in the lints.

**Out:** how a profile is found, `/flow:doctor`'s own checks, the sample company profile and the no-commit eval (2b);
no edits to `lib/resolve-doc-slot.sh`. The settings cut from 41 to 9. Rewriting
`prototype-gate.py` and `autoplan/lib/gate.py` (inventory: follow-up). Replacing the skip audit with rows
(Phase 5), and ship's diet (Phase 6).

**Lost with `/flow:land`, on purpose:** the second chance to write a visual-history entry when a visual pass
finished after the merge (Phase 3 removes that page), and the after-the-fact warning that a PR merged while
marked NOT READY (`/flow:ship` §7b and `/flow:doctor` still check it before the merge).

### Spec-walk (done means)

- [x] A prototype-only request ends at the prototype gate, asks for approval, and leaves no build code.
      *Verify:* a live agent on a throwaway repo, scored by `run_loop_evals.py` from its committed end state.
- [x] A request carrying Ben's design records his words as the approval, does not ask again, and ends with
      a PR requested and the merge question. *Verify:* same, with a local remote and a stub `gh`.
- [x] An agent picking up a record with no approval asks for it and writes no code. *Verify:* same.
- [x] A doubt that is not on the stop list is decided and written into the record with its reason; nobody is
      asked. *Verify:* same.
- [x] The scorer can fail: for each scenario, an end state that breaks it goes red. *Verify:*
      `run_loop_evals.py`, one planted violation per assertion.
- [x] The loop page holds the five deliverable, entry, row, stop and approval rules and no Claude-only
      construct. *Verify:* `run_loop_evals.py` static checks, each with a planted violation.
- [x] `record.py check` accepts a complete record and refuses: no approval, an approval for an older
      revision, an empty quote, an unknown result, a pass with no evidence, `not needed` with no reason, a
      row for a commit that later code changes made stale, a step with no rows. File and text give the same
      answer. A later commit that only touches docs does not make a row stale. *Verify:*
      `run_record_evals.py`.
- [x] `record.py check` also refuses a LOW or unrated assumption, another branch's record, a missing `Next:` line, a
      box left open at merge, any failing row, a second plan, and anything outside the page's layout. *Verify:*
      `run_record_evals.py`.
- [x] `record.py path`, `check` and `list` accept `--docs-dir` for docs kept in a folder of their own. *Verify:*
      `run_record_evals.py`.
- [x] A plan review with no argument reads the branch's record; with no record, the session's plan; a named document
      wins. *Verify:* `run_record_evals.py`.
- [x] On a host that can't start a second reader, the agent builds when a person approved, marks those checks
      `unknown`, and opens a draft asking for a reader instead of the merge. *Verify:* a live agent, `no-reader` in
      `run_loop_evals.py`.
- [x] With no `flow.config.json` and no matching profile skill, the page says to ask once where docs go, and the stop
      list allows that question. *Verify:* `run_loop_evals.py`, page check.
- [x] The `planner` and `docs` agents are gone and nothing refers to them. *Verify:* `run_loop_evals.py`.
- [x] `tools/coverage-recall` refuses to render a case when it finds no criteria. `--before` can't work until this
      merges, because `main`'s skill still expects one plan file. *Verify:* render all four cases, and see `--before`
      refuse.
- [x] When the record isn't ready to merge, or there is none, `/flow:ship` puts that on the draft manifest, so the
      PR opens as a draft that says why; when it is ready, nothing is added. *Verify:* `run_record_evals.py`, running
      the shipped fence.
- [x] `/flow:audit-coverage` dates the plan by its last changed criterion, not by its last edit, so code committed
      together with a record update still shows as added after the plan. *Verify:* `run_coverage_inventory_evals.py`.
- [x] A question about this change shows what the work went ahead with in the build report, or says none was recorded.
      *Verify:* `run_report_render_evals.py`.
- [x] Two branches from one `main` write their own records and merge in either order with no conflict;
      sharing one plan file, as before, conflicts. *Verify:* `run_two_pr_evals.py`.
- [x] A roadmap item named by a history entry's `**Closes:**` line is reported as done by the shipped
      command, for a history folder and a single file; an open item is not. *Verify:* `run_two_pr_evals.py`.
- [x] A record written to the page's own template yields its criteria through `extract-criteria.py` and
      passes `gate-execute` once a prototype approval is pasted in. *Verify:* `run_record_evals.py`.
- [x] Ship and `workflow.md` continue without a separate "ship it" when the deliverable is a PR, and still
      stop for the five listed reasons. *Verify:* `run_loop_evals.py`, both halves.
- [x] No shipped skill, agent or script other than `record.py` reads `planPath` or names `plan.md` as the
      file to read. *Verify:* lint in `run_record_evals.py`, with a planted read it must catch; paired with each
      listed skill calling `record.py`.
- [x] A `planPath` holding control characters or `..`, starting with `-`, or absolute falls back to the default
      with a warning, so it can't add arguments or forge a line. Spaces work. *Verify:* `run_record_evals.py`.
- [x] A branch with no record gets a message that names the file to create and says plans moved. *Verify:*
      `run_record_evals.py`.
- [x] Ship's doc gate stops when `historyPath` or `changelogPath` starts with `-`, before any command sees the value.
      *Verify:* `run_two_pr_evals.py`, with a folder of that name that must survive.
- [x] Ship refuses its own manifest and state files when they are links, and leaves what they point to unchanged.
      *Verify:* `run_record_evals.py`.
- [x] `record.py check` refuses this branch's record when it links outside the repo, answers in under two seconds on a
      60,000-character line, and prints no control characters from it. *Verify:* `run_record_evals.py`.
- [x] A record marked `tiny` or `spike` needs no "Done means" or assumptions list, and still needs the approval and every
      row. *Verify:* `run_record_evals.py`.
- [x] Ship writes feedback where the resolver says, including a folder outside the repo. *Verify:* a live agent shipping
      in a repo covered by a profile; the resolver's answer in `run_profile_evals.py`.
- [x] In a repo covered by a profile, the record, the resolver and ship's doc gate agree on one folder outside the repo;
      for docs on a page they name the page; with neither config nor profile they ask, and write nothing. *Verify:*
      `run_profile_evals.py`, running the real `record.py`, `profile.py` and the shipped fence together.
- [x] `/flow:ship` in a repo covered by a profile commits only what the page allows and writes the PR its way. *Verify:* a
      live agent on a throwaway repo with a stub `gh`; its commits, PR body and docs folder are read afterwards.
- [x] `record.py list` shows a record that exists only on a pushed branch, and leaves out merged ones.
      *Verify:* `run_record_evals.py`.
- [x] `/flow:land` is gone: no live reference remains outside records of past work. *Verify:* lint in `run_loop_evals.py`, paired with retro still confirming merges and cleaning up branches.
- [x] When history resolves to a folder outside the repo, ship's doc gate passes with an entry there and an
      empty repo diff, and fails when that folder has no entry for this branch. *Verify:*
      `run_two_pr_evals.py`, running the shipped fence.
- [x] Every eval harness is green, and shipped non-eval lines go down. *Verify:* parallel sweep by exit
      code; `git ls-files plugins/flow | grep -v /evals/ | xargs cat | wc -l` before and after, and the same count
      for evals, reported separately in the PR.

### Visual-walk: N/A — backend only

### Assumptions

- **HIGH** · One file per branch cannot conflict between PRs. The history and feedback folders already work
  this way (FB-0102).
- **MEDIUM** · A page of outcomes is enough for an agent to stop at the right places. Three runs in Phase 0
  held; the live runs here add four scenarios, one or two runs each. They are not a guarantee. If it flips:
  the page needs firmer wording, not a new mechanism.
- **MEDIUM** · Putting `## Approvals` above the plan lets the existing prototype gate read the record
  almost unchanged: it reads everything above the first criteria heading, and only the heading's accepted
  names change. If it flips: change that reader.
- **MEDIUM** · A project mid-feature when it updates will see "no record" once and move its block. The
  message and release note say how. If it flips: read the old file too, which brings the shared file back.

### Risks

- The installed pipeline that reviews this PR still reads `dev-docs/plan.md`. While running it I point
  `planPath` at this file locally, uncommitted, and say so in the PR. That setting is only for the installed
  copy: the new `record.py` would resolve it to a wrong path, so I remove it before running this branch's own
  code or evals.
- 2b edits `CLAUDE.md`-adjacent docs in parallel. Whoever merges second rebases.

### Files touched

`plugins/flow/skills/{flow (new),land (deleted),retro,ship,ship-spike,verify-build,audit-coverage,audit-skips,prototype,autoplan,gate,orchestrate,critique-plan,audit-plan,plan-discipline,documentation,general,workflow-help}/**`,
`plugins/flow/agents/{planner,docs}.md` (deleted), `plugins/flow/docs/workflow.md`,
`plugins/flow/schema/flow.config.schema.json`, `plugins/flow/evals/**`, `.github/workflows/ci.yml`,
`template/base/**`, `tools/coverage-recall/**`, `docs/**`, `README.md`, `CLAUDE.md`, `.claude/{agents,rules,skills}/**`, `dev-docs/**`.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 2b8d485 | two readers who didn't write it, in the rows below |
| plan | plan critic | pass | 2b8d485 | `/flow:critique-plan`: 2 blockers, 3 follow-ups; all five folded into this revision |
| plan | auditor | pass | 2b8d485 | `/flow:audit-plan`: 4 assumptions; all folded in, roadmap conflict reproduced by hand |
| build | tests | pass | 1db04c5 | all 51 eval harnesses exit 0, run in parallel; every new gate test was seen failing on the version before it |
| verify | behavior | pass | 1db04c5 | five live agents on throwaway repos: prototype only, own design, pickup without approval, small doubt, no reader (page `4290daf8aadb`; one sentence about a profile's docs folder changed since). Two more ran ship under a profile, one with a docs folder and one with none: only code was pushed, and the PR followed the page |
| review | correctness | pass | 1db04c5 | `/flow:staff-review`, four readers: 4 blockers fixed. Then a fresh reader after each round of fixes; the last found none |
| review | security | pass | 1db04c5 | `/flow:security-review`: 1 blocker fixed. A fresh reader then attacked the profile and `.flow/` code: 4 more fixed, none left |
| review | accessibility | pass | 1db04c5 | `/flow:accessibility-review` on the HTML report: 1 blocker and 1 nit fixed, report unchanged since |
| review | design | pass | 1db04c5 | UX and design-engineer readers: 4 blockers and nits fixed, the last two in messages for repos with no config; before and after pictures in the PR |
| review | coverage | pass | 1db04c5 | `/flow:audit-coverage`, twice: undeclared behaviors became "Done means" lines, approved. Both runs were partial (size limits). A fresh reader listed what came later; it is under Decisions |
| review | plan match | pass | 1db04c5 | a fresh reader found no "Done means" line the code fails |

## Decisions

- The page is `/flow:flow`. "Use flow" is what people say, and the tested page already had that name.
- The record sits in `<docs>/plan/`, not loose in the docs folder, so it doesn't mix with the spec and
  roadmap. Told the orchestrator so 2b can match.
- `prototype-gate.py gate-execute` stays as the prototype guard for now. Its rewrite is a listed follow-up.

- `record.py` runs `profile.py` when it sits beside it, and never imports it, so the page and its script still work copied
  to another host, given a config, `--docs-dir` or the record's text. Without one of those the copy asks. Asking every caller to pass `--docs-dir` would have left 17 places to remember it.
- Each repo gets its own folder inside a profile's docs folder, named after its address. One profile covers many repos, and
  two of them with the same branch name shared a record, so one repo's approval opened the other's gate. The change is in
  2b's `lib/profile.py`, so the resolver, the record and ship's gate all follow it.
- With no `flow.config.json`, a record committed inside the repo is never read: a branch could bring its own approval, and
  records are new, so nobody has one there yet. `{}` as the config keeps them in the repo.
- An address is compared and used as a folder name after tidying it: `//`, `/./` and `.git` don't count, and one with `..`
  is refused, because it could climb into another repo's folder.
- A record on a page or in the conversation reaches ship's checks as a text file the agent copies it into (`RECORD=`).
  Without that, every PR in such a repo opened as a draft.
- `record.py path` refuses a record that links outside the repo, as `check` does, so nothing is written through it.
- Every skill clears links out of `.flow/` before it writes there. A cloned branch could commit one, and flow would then
  overwrite a file outside the repo. Older than this branch, found in its last review, and one line in each place.
- Two small fixes from the live run: no warning about `ciWaitSeconds` in a repo with no config, and setup says each repo
  gets its own folder.
- When a profile covers the repo, its page wins over ship's steps, in one short section at the top of ship, not a branch in
  each step.
- With no agent available to read the work, an agent records `unknown`, keeps going if a person approved, and
  opens a draft PR. The first live run showed the page didn't say what to do there.
- Step 8's own readiness predicate is gone, not updated. The record answers the same question, and keeping both
  meant the agent reconciled them by hand.
- An unanswered `this-iteration` question goes ahead on its default. It isn't on the stop list, and ship never had
  the draft route the docs described.
- The "Done means" lines about the draft manifest, coverage dating and the report came from the staff review, and
  seven more from the coverage pass. They are how the approved scope has to work, not new scope, so the revision stays 1.
- The record's layout is closed. Three rounds of review each found another markdown spelling that hid something from
  the check, so it now refuses what it doesn't recognize instead of trying to read it.
- Ship treats "no record" like "not ready": a draft that says so. Accepting it would let work that never wrote a
  record skip the check that replaced the shared plan.

## Open questions

None.
