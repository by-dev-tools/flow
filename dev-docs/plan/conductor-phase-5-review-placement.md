# Review placement: each concern reviewed once, at the earliest point it can be seen (Phase 5)

Branch: conductor/phase-5-review-placement
Deliverable: a PR
Next: the person merges the PR

## Approvals

- plan revision 1: "Yes on all", Ben, 2026-12-22 — his decision 2 hands each phase's plan to the machine
  checks; the plan critic and the auditor stand in (rows below), as the dispatch brief of 2026-12-24 sets out.
- merge: "merge 205 and 206", Ben, 2026-12-25 — passed on by the orchestrator, in answer to whether to merge #206 without a third
  coverage pass. The coverage row stays `unknown`: Ben accepted the gap, and nobody read it.

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

**Goal.** Design and approach mistakes are caught while they are still a plan or a prototype. The build then gets one
review stage that a script routes, so no lens can be skipped quietly and no layout or UX decision goes unreviewed.
Flow ends smaller.

Spec: [Phase 5 and the review-placement decisions](../handoffs/2026-12-22-model-era-workflow-refresh.md);
[inventory](../research/2026-12-flow-inventory.md); the brief of 2026-12-24.

**In**
1. *Plan-stage review.* `/flow:review-brief` sends one extraction to seven readers in one message: auditor, plan critic,
   experience, staff engineer, UX designer, design engineer, push-further. The last four are rewritten from "read this
   diff" to "read this plan, brief or prototype". `lens-experience` loses its push-further half, which would now run
   twice. `uiSurface: false` drops UX and design engineer. `reviewLenses` still picks among the four. `/flow:autoplan`
   Arm C fails unless every reader it should have spawned came back. `/flow:prototype` Step 7 keeps UX and design engineer on
   the rendered prototype, which a brief can't show. For a plan with no prototype, the loop page names `/flow:review-brief`.
2. *One implementation stage*, `/flow:review` (from `skills/staff-review`), with `skills/review/lib/review.py`:
   - `pick` reads the diff, config and record, decides each lens, and writes one job file per lens with the changed files,
     the range to read, what to look for, where to report and the report format. Skips come from the script, with the fact
     behind them. Nobody can claim one. Prose that ships behavior (`doc_patterns.py`: a skill, an agent prompt) is not
     docs-only: it gets `tests`, `correctness`, `coverage` and `plan match`.
   - `tests` runs `preflightCmd` and records what happened.
   - `verdict` works out the needed lenses again, reads the reports, and prints one verdict, at most 5 nits, the
     questions, and the rows for the feature record. With `--manifest` it files the draft-PR entries itself.
   - Lenses: `tests`, `correctness` (bundled `/code-review`), `security` (bundled `/security-review`), `accessibility`,
     `design`, `behavior` (`/flow:verify-build`), `coverage` (`/flow:audit-coverage`), `plan match`, plus the profile's.
     A host without a bundled reviewer does that lens as a fresh read.
3. *The two checks from FB-0062.* A pass counts only with a report for the current code that names files in the diff.
   "Toolchain absent" is checked against this machine.
4. *Design lens on every UI diff, `Mode: tiny` included.* It lists every state it saw as matching, drifted, small and
   uncovered, or a layout or flow change nobody approved. The script refuses that last one with no question, a question
   with no picture, and a visible change nobody has a frame of.
5. *Profile lenses.* When a profile applies, `pick` stops until the agent has read the page and passed each added lens, or
   said there is none. It prints the page's own lines about extra passes next to a "none".
6. *Triage sentence:* a gap in the project's own rules is fixed in the project's docs, where the profile or config says,
   never in flow.
7. *Ship and ship-spike.* §2, §2a and the rigor gate (§1.0a) become one step that calls the stage. §1c runs the tests
   through `review.py tests`. The new step commits the build first, so §6 commits only what came after it. Mentions of what
   went are updated. Nothing else in ship changes.
8. *Deleted:* `skills/staff-review` (moved), `skills/audit-skips`, `skills/security-review`, `skills/accessibility-review`
   (its hunts become the lens file), `agents/skip-auditor.md`, `ship/lib/rigor-marker.py`, and the evals that only tested them.
9. *References:* `manifest-triage`, `verify-build`, `doctor`, the loop page, `workflow.md`, `README.md`, `workflow-help`,
   schema, template, docs, `flow.config.json` `sensitivePaths`, and the two harness lines in `ci.yml` (cleared with the seat).
10. *Agent names.* `audit-plan`, `critique-plan` and `audit-coverage` name `auditor` and `plan-critic` without the `flow:`
    prefix, so the host loads a general agent instead (seen again today, on this plan). They get the registered names.

**Out:** Phase 4's files (`plugin-provenance.py`, `.claude/settings.json`, the Stop hook, the rest of `ci.yml`). Ship's diet
(Phase 6). Shrinking `audit-coverage`, `evidence-budget.py` and `manifest-triage.py`, and folding
`visual-significance.py`, `file_patterns.py` and `doc_patterns.py` into `diff_scope.py`: the inventory lists them, but they
would make this diff too big to review whole. `CLAUDE.md`'s layout table (rows listed in the PR).

### Done means

- [x] A plan with an approach flaw and a UX flaw is stopped at plan stage, each flaw by the lens that owns it; a clean plan
      passes. *Verify:* live runs of the seven readers on two fixture plans, recorded and scored by `run_review_evals.py`.
- [x] Autoplan's machine gate is red when any of the readers it should have spawned did not return, and green when all did.
      *Verify:* `run_autoplan_evals.py`, one missing reader at a time.
- [x] The script alone decides which lenses run: a security read for source, accessibility for UI markup, behavior when
      it can run, coverage when a plan exists, design when the change is visible. A docs-only diff needs none, and a
      diff that only edits a skill or agent prompt isn't docs-only. *Verify:* `run_review_evals.py`, one repo per rule,
      both directions.
- [x] A lens with no report, an older report, a report that names no changed file, or "clean" with nothing read can't
      produce a clean verdict. *Verify:* `run_review_evals.py`, one per case, paired with the report that passes.
- [x] "Toolchain absent" clears only when this machine lacks it, and still leaves the PR a draft; a docs-only diff on that
      machine leaves nothing. *Verify:* `run_review_evals.py`, both hosts.
- [x] Every finding today's skip-audit and reviewer fixtures expect is still raised by the new stage. *Verify:* each old
      skip-audit case is run through `review.py` and its verdict asserted; the old security and accessibility fixtures are
      run live through their new lenses, recorded and scored.
- [x] On a built page that drifted from its approved prototype, the design lens reports the drift. A small uncovered state
      gets a real review. A layout change, and an added step that leaves the layout alone, each come back as a question with
      a picture. A page that matches passes. *Verify:* live runs on five fixture builds, recorded and scored.
- [x] The verdict refuses a layout or flow change with no question, a question with no picture, and a visible change with no frame,
      in `Mode: tiny` too. *Verify:* `run_review_evals.py`.
- [x] A lens a profile adds runs and appears in the verdict; forgetting to ask the profile is refused. *Verify:* a fixture
      profile with one extra lens, run live once, and `run_review_evals.py`.
- [x] After a fix, only the lenses whose files changed run again, on what changed; the others carry over, and a rebase that
      touched none of this branch's files re-runs nothing. *Verify:* `run_review_evals.py`.
- [x] The verdict shows at most 5 nits and says how many it left out. *Verify:* `run_review_evals.py`.
- [x] A finding about the project's own rules says to fix the project's docs, and the plugin text gives no example rule.
      *Verify:* `run_review_evals.py`.
- [x] Ship files every open review item into the draft PR in one call, and a clean review files none. Ship-spike runs the
      same stage and stops to ask instead. *Verify:* `run_review_evals.py` runs both skills' own shell blocks.
- [x] No shipped file still sends anyone to a skill, agent or script this removes. *Verify:* `run_review_evals.py` searches
      the shipped tree, and fails on a planted mention.
- [x] Every skill that names a reviewer agent names one that exists. *Verify:* `run_review_evals.py` checks each `agent:`
      line against `agents/`.
- [x] On a rendered prototype with a missing state and an off-system color, the UX reader reports the state, the design engineer
      reports the color, and neither flags what the brief rules out. *Verify:* one live run, recorded and scored.
- [x] On code with a planted bug and an unbuilt plan line, `correctness` and `plan match` each report theirs; sound code passes.
      *Verify:* live runs `code-flawed` and `code-sound`, recorded and scored.
- [x] `Mode: spike` leaves out `correctness` and nothing else; two modes, or none, get every lens. *Verify:* `run_review_evals.py`.
- [x] Failing tests exit non-zero and keep the verdict open; a run just before the commit counts for that code and not for later
      code; a docs-only change runs none. *Verify:* `run_review_evals.py`.
- [x] Uncommitted code, a missing base, a file name that would write into a reader's job, or a report, link or build check the
      branch brought with it is refused, never clean. *Verify:* `run_review_evals.py`.
- [x] A finding that isn't in the report's shape, or a question that doesn't say what it needs, makes the lens `unknown`, never a
      pass. A leaked key is filed so one word can't wave it through, whichever lens found it. *Verify:* `run_review_evals.py`.
- [x] A change to what a lens checks against (the "Done means" lines, the profile's instructions, the test command) makes its report
      old, like a change to the code. That includes the build check: a line it never tried holds the review open. *Verify:*
      `run_review_evals.py`, on a project where the build check runs.
- [x] What ship writes after the review (text in the docs slots, the visual history page, its pictures, saved lessons) ages neither the
      review nor the record. Any other file does, and is read. *Verify:* `run_review_evals.py` and `run_record_evals.py`, both
      directions, with a script under `.flow-lessons/` and a web page in a docs folder.
- [x] A secret the review finds, by any lens, is out of every unpushed commit before ship or ship-spike pushes, or the run stops. Its
      question outlives the deleted line. *Verify:* `run_review_evals.py` for the question; the taking out is a rule in both skills,
      not code.
- [x] A profile can replace a lens that is read, never `tests` or `behavior`. A replaced design lens still needs pictures and still
      asks about layout. *Verify:* `run_review_evals.py`.
- [x] `reviewLenses` and `uiSurface` alone choose the plan-stage readers. A misspelled or malformed value keeps all four and says so.
      *Verify:* `run_autoplan_evals.py`.
- [x] When the profile keeps the plan on a page, the stage refuses until it is given the plan's text, and never treats that as having no
      plan. *Verify:* `run_review_evals.py`, with and without `--record`.
- [x] Each reader is given the project's own rule docs and the profile's past corrections, and a configured path that isn't there is said
      out loud. *Verify:* `run_review_evals.py`.
- [x] A lens is dropped only by a line on the profile's page. A made-up line, or a repo with no profile, is refused. When flow can't read
      the page, the verdict says nobody checked the quote. A lens the person names runs, and an answered question clears only through a
      new read. *Verify:* `run_review_evals.py`.
- [x] A lens the author read alone can't produce a clean verdict, in ship or ship-spike. *Verify:* `run_review_evals.py`.
- [x] ship-spike runs `typecheckCmd` whether or not the review led to a fix. *Verify:* `run_review_evals.py`.
- [x] After three rounds that aren't clean, the review stops and hands over what is left. *Verify:* read `skills/review/SKILL.md`; this
      cap is a sentence, not code.
- [x] The PR lists every check that moved and where it went, and the net line change for the plugin and for evals
      separately, with the plugin smaller. *Verify:* the PR body.

### Assumptions

- **MEDIUM** · A subagent can run the bundled reviewers. Tested today for `/security-review`: it ran and spawned its own
  readers, but its own commands found nothing to read until it was told the files, so the job names them.
  `/code-review` ran too, on two fixture changes: it found both planted bugs and passed the sound one.
- **MEDIUM** · The bundled `/security-review` covers what flow's did. Phase 0 measured 5 of 5 planted flaws. Today it dropped
  three real ones because nothing called the new code yet, so the job asks for those back. The replay of the old
  fixture's two flaws brings both back. If it flips: the lens becomes flow's own short prompt, same report.
- **MEDIUM** · The bundled `/code-review` replaces the staff engineer's diff read. Phase 0 measured 10 of 10 planted defects.
  If it flips: the fallback job, a fresh read, becomes the default.
- **HIGH** · Report files are as honest as today's findings buffer: the agent that writes one could lie. The check
  proves that something ran on these files, which is what FB-0062 asks for.
- **HIGH** · The coverage reader can't take this diff in one read. The deleted files alone are twice its 60,000-byte limit,
  so splitting the PR wouldn't fix it. It is read in parts that each fit whole, which count as one pass.

### Risks

- A lens that silently doesn't run reads as a clean review. That is why the script, not the agent, decides needs and
  re-derives them at the verdict.
- This repo runs the *installed* flow, so this PR's own review can't use the new skill by name. The jobs are files, so the
  working tree's stage can still be run by hand here, and will be.
- #203 also edits `ci.yml`; rebase when it lands.

### Files touched

`plugins/flow/skills/{review,review-brief,autoplan,prototype,ship,ship-spike,verify-build,audit-coverage,doctor,flow,gate,`
`general,spawn,plan-discipline,exploration,workflow-help,critique-plan,audit-plan,audit-completion}/**`, the five deleted paths above,
`plugins/flow/agents/lens-*.md`, `plugins/flow/lib/**` (comments and patterns naming what went), `plugins/flow/docs/workflow.md`,
`plugins/flow/schema/flow.config.schema.json`, `plugins/flow/evals/**`, `.github/workflows/ci.yml` (two lines),
`flow.config.json`, `template/**`, `docs/**`, `README.md`, `tools/**` (names), `.claude/rules/general.md` (names), `plugins/flow/scripts/flow_scratch.py`, `dev-docs/**`,
`changelog/**`.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 9cd827e | two readers who didn't write it, in the rows below |
| plan | plan critic | pass | 9cd827e | `/flow:critique-plan`: 4 blockers, 2 follow-ups; all six folded in |
| plan | auditor | pass | 9cd827e | `/flow:audit-plan`: 2 assumptions; both re-rated with what was measured |
| build | tests | pass | 69b106e | all 63 eval suites green, run by hand; flow.config.json has no preflightCmd |
| review | correctness | pass | 69b106e | a fresh reader; no blockers, 5 nits listed under Follow-ups in the history entry |
| review | security | pass | 69b106e | a fresh reader; no blockers, 3 nits |
| review | plan match | pass | 69b106e | a fresh reader; no blockers, 1 nit |
| review | coverage | unknown | 69b106e | stopped at two passes, the limit the brief set; the second's six findings are answered, and it hasn't read the code since |
| review | accessibility | not needed | 69b106e | no file with an accessibility surface changed |
| review | design | not needed | 69b106e | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | 69b106e | platform is library, so there is nothing to run |

## Decisions

- Lens instructions live as files under `skills/review/lenses/`, not as new agents. Any agent can be told to read a file, so
  the stage works on a host with no agent registry, and here, where a new agent isn't registered until it ships.
- The lenses read committed code. Ship commits the build before the stage instead of after it, so "which code was read"
  is always a commit.

- A state in the design report can share a finding with others, if the finding names each one. The first live reads did this and
  were thrown out.
- The "Done means" lines from the prototype one down came from the two reviews of this branch: the work was there or got fixed,
  the plan hadn't said so. Not newly scoped.
- A leaked key is kept by the script, per branch, and only the person's own words settle it: said after the verdict
  showed them that key, quoted in this record, and named with its place (`pick --replaced "<quote>" <place>`).
- Coverage was read twice, the limit set for this PR. The second read's six findings are answered above and not read again.
- The old reviewers read once, because a loop on a reviewer's words can be gamed. The new stage may read up to three times. That is
  safe because each round is a new reader, who reads only what changed and judges again what the last one found.
- Not carried over: `/flow:staff-review`'s own stop on a branch behind the default one (this stage compares from the merge base, and
  ship still checks), its notes on an open PR, and ship's Step 1.0 list of steps it assumed had run. That list gated nothing.
- The build is now committed before it is reviewed, so a secret the review finds would go out with the push. Ship takes it out of
  the unpushed commits first, or stops. This keeps what was true before; whether a known secret should also stop the PR is Ben's.
- Seven review rounds ran, past the stage's limit of three, before the seat was told. It then allowed one last read of the final fix, with
  the PR to open after it either way (2026-12-25).
- Reports live in a folder whose random name is kept inside `.git`, where a branch can put nothing. That replaced a check that listed
  ways a branch could plant one, and lost to a new way each round.
- A plan reader holds a plan up only for a choice the plan leaves open and that would cost a rebuild.

## Open questions

None.
