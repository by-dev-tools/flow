# Model-era workflow refresh — program plan

**Status: 🟢 APPROVED by Ben, 2026-12-22 — "Yes on all."** All three decisions were accepted: run the
program; Phase 7 (docs-only, dev-docs-only and `docs: land` PRs merge without Ben); each phase's own plan
is approved by machine and comes back only on a LOW-confidence call. Revision 5 folds in Ben's last
requirement, which works across agents and tools (see the Goal and Phase 0). Reviewed twice by
`/flow:review-brief` before approval.

## Goal

Ben sets the direction and approves the plan; a cloud agent takes over and comes back only with
specific questions or gates — each answerable from a phone in one word, with a picture when there's
something to look at. The same loop works in two settings: personal projects, where flow keeps its
docs in the repo, and work, where **nothing is committed to the company codebase**, docs go to the
team's own doc system, and the gates and review lenses are tuned to the company's workflow and design
system — configured by telling flow what's needed, with no code added on the work side.

It also has to work **across agents and tools without added complexity** (Ben, 2026-12-22). Today flow
runs as Claude Code in Conductor cloud or locally, with prototypes in HTML or code. At work it might be
a Devin bot, with Paper or Figma for prototypes and Notion for docs. When told which tools are
available for design, documentation and so on, flow should use them the way the user's workflow
does. **Flow builds no integrations of its own:** it uses the tools the agent already has (e.g. an MCP
connection to Figma or Notion), and the profile just says which ones to use for what.

**Added by Ben during Phase 0 (2026-12-22, verbatim).** The design that answers these is
[`research/2026-12-profiles-and-portability.md`](../research/2026-12-profiles-and-portability.md).
- "The other setup I might have for both personal and work could be interactive sessions on local and then
  handing off to Devin to build, which could mean different agents working on different parts of the flow
  workflow within one feature build. I also want the plugin to be able to handle this smoothly and
  seamlessly."
- "similar to being able to plug into a new design language, at work I may want to be able to specify/point
  to specific review guidelines or ship guidelines or testing guidelines (which might be existing skills or
  plugins etc) and plugins be able to work with them seamlessly and swap out its default steps for the
  specified ones and fill in the gaps"
- "I also don't want to think of the swapping out as necessarily for whole phases. For example I may want to
  keep the 4 lens review, accessibility review, etc. as is but still add in a design system pass or my
  company's way pipeline within those steps"
- "will all this be achievable without a total fork of the repo/plugin? At work I want to inherit updates as
  I make improvements to the workflow outside of work, but I still want to be able to document my company
  specific workflow. Could that be achieved with one company specific doc that I maintain that specifies the
  pointers and custom steps and the rest is just the plugin straight from the public GitHub repo?"

**Mode:** feature (program — each phase one shippable PR, FB-0139)

## The principle: do only what the model and harness can't (Ben, 2026-12-22)

"The goal is probably to reduce code and complexity in the long term, and just make sure we are doing
specifically the right things on top of the model." So every phase must **delete more than it adds**, with
three named exceptions. Phase 1 adds small checks that replace hours of hand conflict-fixing. Phase 4
adds the enforcement that lets Phase 6 delete prose. Phase 7 removes human work, not code. Each PR
reports its net change. **The gate is at program level:** when Phase 6 merges, shipped lines must be
below the baseline by at least the target Phase 0 sets. If they aren't, the program isn't done.

**Baseline (`main`, 2026-12-22):** 28 skills · 10 agents · 41 config slots · 105 shipped files,
~38.0k lines, every type counted (21.6k py · 13.4k md · 1.3k html · 0.8k json · 0.6k sh · 0.3k mjs) ·
~32.5k lines of evals and fixtures. Every PR's net-change report uses this same measure: all non-eval
files under `plugins/flow/`. Phase 0's inventory sets the target.

**One effort, several workspaces.** The model-era refresh, the work profile, and the reduction are one
program, because they all touch the same seams. Phase 0 produces the target architecture: what to keep, compose, or
delete, plus the profile seam. Every later workstream builds to it. Workstreams run in parallel only
when they share no code or skill files. Shared docs (`docs/workflow.md`, `README.md`, `CLAUDE.md`,
and `dev-docs/plan.md` until Phase 2) are reconciled by whichever PR merges second, using Phase 1's
`renumber`. Each phase merges before anything that depends on it starts. The orchestrator owns
integration and confirms each worker's install report.

## How Ben works (Ben, 2026-12-22)

1. **Deep design sessions at the laptop** — already covered by Ben's local setup. **Out of scope.**
2. **Kick it off, then steer from the phone** — direction is set; Ben approves, answers, redirects.
   **The main target.** Happy path: decide *what* in a design session → flow plans, builds and
   verifies it in the cloud → Ben answers questions and approves gates from mobile.

## What makes that heavy today (evidence, Nov–Dec 2026)

| Friction | Evidence |
|---|---|
| PRs collide with each other | #187→#188→#189 collided in turn on the roadmap headline, the plan's top block, the version number, and (invisibly to git) an FB number. Fixing it by hand took hours and still let a bug through. |
| Ben asking for status | Repeated "did it merge / what's left / where's the link" round trips in chat. The repo's merge queue keeps a PR open 1–3 min after "merge" is clicked, so "I merged it" and GitHub disagree for a while. |
| Merge clicks on zero-risk PRs | #191 and #192 were pure docs; each needed a manual merge. |
| Visual hand-offs | Live preview links 502 once a workspace sleeps. The prototype frames I "showed" Ben were tool output he never saw. The measured fix (2026-10 mobile research) is a markdown image in the message text, which renders inline on iOS. On top of that, the link scrolled away and he had to ask twice. |
| Text walls | PR bodies put a 16-row run table, version rows, a note and a lessons block in front of a phone reader. |
| Pipeline weight | `/flow:ship` is 2,235 lines. Its §2 runs 4 reviewers plus a skip audit, on top of `/simplify` and a 4-lens staff review earlier in the loop. #193 shipped with two of those degraded. |
| Version drift | The pipeline that reviewed #193 was flow 1.2.0, 67 releases behind. Flow reports drift in the PR body but doesn't stop on it, and the repo's existing currency hook didn't prevent this case. |
| Only works one way | Docs and config must live in the repo (`flow.config.json`, `dev-docs/`). With no config, flow falls back to defaults that write `dev-docs/` files and fails `/flow:doctor`. Unusable in a codebase where nothing may be committed. |

**Kept as-is:** fresh-context reviewers; CI-gated merges; deterministic gates where possible; one
coordinator dispatching cloud workers that report back (the article's model). **Not a problem here:**
shouty prompts (48 IMPORTANT/NEVER/MUST-type hits across 28 skills).

## The shape: one loop, one profile per setting

- **Loop (same everywhere):** plan → plan review lenses → Ben's approval (one gate) → build → verify →
  review → merge gate. Questions come back only when a decision is genuinely Ben's.
- **Profile (per setting):** where plans, history and feedback go (repo files, an external doc system,
  or nowhere); which gates and review lenses run; which design-system references the lenses read;
  what may be committed. A profile lives at user scope, matched to a repo, and is set up by talking to
  flow. Nothing is added to the work repo. Flow's existing host adapters (`dispatchBackend`,
  `previewBackend`) are the pattern to follow.

## Phases

Order: **0 → 1 → 2 → 5 → 3 ∥ 4 → 6 → 7 → closing check.** Phase 5 runs right after Phase 2 (Ben,
2026-12-24: he wants to test the agent's judgment soon); phase numbers are unchanged. Build the seam before
rewriting what sits on it, and put enforcement in place before removing prose. Run at most 3 at once (the article's rule); in
practice only 3 ∥ 4 overlap. Every worker's first step, before any
`/flow:*` call, checks that its own host's installed flow equals `main` (`claude plugin list`). The
check runs on the worker's host, because installs are per host. The worker reports the result in its
first message, and stops if the install is stale, so each phase is reviewed by the version it builds
on (FB-0107). This holds from Phase 0 on, before Phase 4's guards exist.

### Phase 0 — Inventory and profiles *(research only; one docs PR, two decision docs)*

**0a. Inventory: keep, compose, or delete.**

Go through every skill, agent, script and config slot, and classify each one:
- **keep** — flow-specific value on top of the model
- **compose** — a bundled Claude Code skill or harness feature covers it; wrap or replace it (CLAUDE.md
  item 6)
- **delete** — the model or harness now does it natively, or it only defended against older-model
  behavior

Candidates already visible, to test rather than assume:
- **Reviewers:** bundled `/code-review` (correctness, effort levels, `--fix`) and `/security-review`
  vs. flow's own `/flow:security-review` and staff review's engineer lens.
- **Memory:** Claude Code's native auto memory writes to the same `~/.claude/projects/<p>/memory/`
  directory as ship's Step 4b memory pipeline and `tools/memory/`.
- **Watcher:** native thread reporting vs. the orchestrator's hand-rolled watcher.
- **Config:** the 41 config slots vs. sensible profile defaults.
- **Provenance:** the 4-row version table vs. automatic convergence.

Output: the inventory with a reason for each line, plus the program's reduction target.

- [ ] Every shipped skill, agent, script and config slot is classified, with a one-line reason.
      *Verify: inventory reviewed at the spike's merge gate.*

**0b. Profiles.** Answer: what's the smallest seam that lets one flow install serve personal (docs in repo, full gates)
and work (zero committed files, external docs, tuned lenses, design-system references), set up
entirely by conversation? It covers where a profile lives and how it matches a repo, how an external
doc system is reached (an adapter, like `dispatchBackend`), how lenses and design references are
declared, what the PR body may carry at work, and where a gate's durable visual lives when nothing
may be committed (the external doc system, through the same sink). Two more questions:
- **Capabilities.** How does a profile say which tool handles each job (prototype in HTML, code, Paper
  or Figma; docs in the repo or Notion), so each step uses the agent's own access rather than a flow
  integration?
- **Agent portability.** What's the smallest portable core that a non-Claude agent like Devin can
  follow, with nothing added to the work repo? Weigh it against the July plan
  (`handoffs/service-agnostic-roadmap-2026-07.md`, Codex + Cursor via a generator and three manifests)
  and recommend adopting, trimming or replacing that plan. Prefer the option with less machinery.

Known work-side facts (Ben, 2026-12-22): docs go to Notion; prototypes may be in Paper or Figma; the
agent may be a Devin bot. Anything else is asked as a one-word question. Output: a decision doc and a recommendation. **Needs
Ben for the work-side facts** (which doc system, which gates and lenses, which design system), asked as
one-word questions.

- [ ] A written recommendation that names the seam, each profile's settings, and what Phase 2 builds.
      *Verify: decision doc reviewed at the spike's merge gate.*

### Phase 1 — Stop PRs colliding

Version stays claimed at ship time, right before push (FB-0125 is kept). The parts that collide become
one command (`renumber`): it re-sweeps version, FB number, changelog filename, cross-references and PR
title against `main` *and* every open PR, then verifies the result. These are exactly the sites
forgotten by hand in #187–#189. The roadmap stops carrying a per-PR headline paragraph, since the
changelog already says what shipped; the ship doc gate checks the changelog entry instead of that
line. `/flow:spawn` gets the article's rule: at most 3 workers, none whose files overlap an open PR's.
The check uses each open PR's changed files from GitHub and says "not verified" when it can't look.

- [ ] Two PRs from the same `main`, merged in either order: neither needs a hand edit; `renumber` fixes
      the version/FB/changelog/title collision in one run. *Verify: eval with two fixture branches.*
- [ ] A duplicate FB number anywhere on `main` or an open PR fails a check, including the
      different-filename case git can't see. *Verify: planted #188/#189-shaped duplicate goes red.*
- [ ] `/flow:spawn` refuses a 4th worker and a file-overlapping one, and prints "not verified" when it
      has no data. *Verify: eval over all three.*
- [ ] A PR that deletes an existing changelog, history or feedback file fails a check unless its body
      names the deletion. *Verify: replay the v1.65.0/v1.66.0 deletion; it goes red.* (Measured need:
      I deleted two release notes this way while hand-resolving conflicts; restored separately.)
- Prefer removing the need over adding a tool: if Phase 0 finds the per-PR version bump or FB
  numbering itself can go, do that instead of `renumber`.
- *Deletion criteria:* `renumber` and the duplicate-FB check go if FB files stop carrying numbers, or
  if a quarter passes with no collision. The spawn cap and overlap check go if the host enforces
  concurrency and file overlap itself. The deleted-file check goes once this repo's docs move to a
  profile sink, or after a quarter with no hit.

### Phase 2 — The doc seam, and one plan file per branch

Every doc read and write goes through one resolver. Today the plan path alone is re-read inline at 18
sites; history, feedback and changelog already share one. Under the personal profile the plan becomes
one file per branch, the same pattern that ended history/feedback conflicts (FB-0102), so no two PRs
touch the same plan file. Under a work profile the same writes go to the configured sink and nothing
is committed. Built to Phase 0's profile recommendation.

- [ ] Plan, history, feedback and changelog are read and written only through the resolver.
      *Verify: a lint finds no inline path reads.*
- [ ] Two concurrent PRs never edit the same plan file. *Verify: eval.*
- [ ] With a no-commit profile, a full ship run leaves the repo diff with code only and no flow files,
      **and** every plan, history and feedback write arrives at the profile's sink, with reads served
      from it. *Verify: fixture repo + fixture sink adapter. Both halves are asserted, so dropping the
      docs can't pass as "nothing committed".*
- [ ] A profile created by talking to flow lives at user scope, matches a fixture repo, and adds no
      files to it. *Verify: setup run against a fixture repo, then `git status` plus a read of the
      profile store.*

### Phase 3 — Every decision fits on a phone *(can run alongside Phase 4)*

One shape for every ask (plan, prototype, blocker, merge):
- one line saying what's being asked
- the recommendation and confidence, phrased so "yes" accepts it
- the visual as a markdown image in the message text, plus a committed link that still opens when the
  workspace is asleep
- details folded away
- the standing "Waiting on you" list at the end (FB-0135)

Open visual decisions stay on that list with their link until answered. The status digest shows every
item's state (running · waiting on you · in merge queue N min · merged), so Ben doesn't need to ask.
The PR body leads with "What you need to decide" (or "Nothing — safe to merge"). The machinery goes into
one folded block whose summary line is the verdict, e.g. "Review clean · CI green · docs-only".

- [ ] Every PR body's first screen holds the decision and the visual; everything else sits in one
      `<details>` with the verdict as its summary. *Verify: renderer eval.*
- [ ] A gate's visual opens with the workspace asleep, from wherever the profile keeps it (a commit
      for personal, the sink for work), and stays on the standing list until answered. *Verify:
      hand-off eval under both profiles + orchestrate eval.*
- [ ] The status digest fits one phone screen and names every item's state, including merge-queue
      lag. *Verify: orchestrate eval.*
- [ ] Every ask carries a recommendation and a confidence, and every message to Ben ends with the
      standing "Waiting on you" list. *Verify: message-shape eval over orchestrate, spawn and ship's
      hand-off.*
- [ ] **Visual-walk:** a real PR body and a real status message at 390px wide show the ask and the
      picture with no scrolling. *Ben checks on his phone; frames committed in the PR.*

### Phase 4 — Must-run checks live outside the prompt *(can run alongside Phase 3)*

First, diagnose why the existing currency hook didn't converge #193's host. Then put each check where
a stale install can't skip it. **Drift:** flow's own CI reads the PR's provenance block and fails when
the pipeline ran more than 3 releases behind; for cloud workspaces, the setup-script lines that update
before a session starts. **Finishing:** a plugin-shipped Stop hook sends a ship session back when it
has unpushed work or red CI, with capped retries, using exit 2 (exit 1 is treated as a broken hook).
**Safety:** a deny + auto-mode baseline (no force push, no `reset --hard`, no `.env` reads, acceptance
tests not agent-editable). It's applied to this repo, and `/flow:doctor` offers to add it to existing
installs. Only hooks and CI count as "enforced" for Phase 6; template-only rules don't.

- [ ] A PR whose pipeline ran 4+ releases behind fails CI here. A PR with **no** provenance block
      fails too ("not verified" is not a pass, FB-0062), except `/flow:contribute` PRs, which never run
      the pipeline and pass with a one-line note. The merge-queue run skips the check, since its PR run
      already did it. *Verify: CI fixtures for all four cases.*
- [ ] The Stop hook's three outcomes behave as stated. *Verify: hook fixtures.*
- [ ] A planted force push is blocked in this repo. *Verify: fixture.*
- *Deletion criteria:* drop the CI drift check once installs auto-converge with nothing to remember;
  drop the Stop hook if Claude Code adds native "don't stop with red CI"; drop each deny or auto-mode
  rule once Claude Code's own `$defaults` cover it.

### Phase 5 — One review stage, with lenses set by the profile

Where Phase 0 finds a bundled reviewer covers the same ground (`/code-review`, `/security-review`),
compose it instead of keeping flow's own copy. Flow keeps only the lenses the model and harness don't
provide: design language and experience, coverage against the plan, and behavior against the plan.
Ship §2's four reviewers and the skip audit become one stage. A deterministic step reads the diff and
picks the lenses (security if source, accessibility if UI, behavior checks if runnable). The lenses
run in parallel, and one triage gives one verdict with at most 5 nits. The triage keeps the two checks
the skip audit exists for: a "pass" with no matching artifact for HEAD counts as a skip (FB-0062), and
a "toolchain absent" skip is checked against the host. The lens set and design references come from
the profile, so work can add a design-system lens. Staff review stops being a separate loop step: its lenses are
split between the plan/prototype review and this stage — see "Decisions on review placement and setup"
below, which governs where each lens runs. `/simplify` is untouched (bundled).

- [ ] Replaying today's reviewer and skip-audit eval fixtures through the new stage loses no finding.
- [ ] `/flow:ship-spike` runs the new stage end to end; `manifest-triage`, `verify-build` and `doctor`
      references are updated. *Verify: their evals.*
- [ ] A lens the profile declares (e.g. a design-system lens pointed at a reference doc or URL) runs
      in the stage and shows up in its verdict. *Verify: fixture profile with one extra lens.*
- [ ] A removal ledger lists every check that moved and where it went.

### Phase 6 — Put `/flow:ship` and `/flow:ship-spike` on a diet

Rewrite both around goals, and move their repeated shell into one script with subcommands.
"Measured on #N" stories move to history docs. Other heavy skills are separate follow-up PRs, not this
one.

- [ ] `/flow:ship` under 600 lines (from 2,235); every eval green by exit code.
- [ ] Every rule removed is enforced by Phase 4's hooks or CI, or listed with a reason in the PR.

### Phase 7 — Low-risk PRs merge themselves, where the profile says so

Who merges is a profile setting (Ben, 2026-12-24). This phase builds the home capability and reads the
setting; it does not make self-merge a default.

- **At home** (this repo, Ben's personal projects) flow has the resources and judgment to merge low-risk
  PRs itself: docs-only and dev-docs-only PRs enter the merge queue on green CI and a clean review.
  Anything touching shipped skills, `sensitivePaths` or code still waits for Ben. Each self-merge shows up
  once in the next message ("merged without you: #N, docs-only").
- **At work** merging may belong to other automated systems or reviewers, and flow may never be allowed to.
- **With no setting,** flow does not merge. It hands off the ready PR.

- [ ] With the home profile, a docs-only PR merges with no click; a skill-touching PR doesn't; a deny rule
      blocks `gh pr merge` outside the class. *Verify: `/flow:gate` eval.*
- [ ] With no setting, or a profile that says flow doesn't merge, a docs-only PR is handed off unmerged.
      *Verify: the same eval.*
- *Deletion criterion:* the merge deny rule stays as long as Phase 7 does; it's Phase 7's fence.

### Closing check

After Phase 7, over the next program, re-count the friction table: doc/version rebase conflicts,
status asks, merge clicks on docs-only PRs, re-asked links. Compare against Nov–Dec.

## Decisions (resolved by Ben, 2026-12-22: "Yes on all")

1. **Phase 7 — low-risk PRs merge without Ben: yes.** The covered classes are docs-only, dev-docs-only
   and `docs: land`. Anything touching shipped skills, `sensitivePaths` or code still waits for him.
2. **Each phase's plan is approved by machine: yes** (`/flow:critique-plan` + `/flow:audit-plan` +
   `/flow:gate`). A phase plan comes back to Ben only on a LOW-confidence call. He still sees every
   non-docs PR at merge.
3. **Work-side facts:** docs go to Notion; prototypes may be in Paper or Figma; the agent may be a Devin
   bot. Phase 0 asks anything else as one-word questions.

## Decisions after Phase 0 (Ben, 2026-12-22)

Phase 0 (#196) asked four questions. Ben's answers:
1. **Drop the visual-history page; keep pictures beside each feature: yes, on one condition.** Images
   must be good enough for a presentation, with room to spare. That means at least 3× for phone
   (1170×2532) and 2× for desktop (2560×1800), as lossless PNG. Today's 1× captures (390 px, ~10 KB) don't
   qualify. A gallery can be generated from the per-feature pictures when wanted. FB-0147.
2. **Lesson harvest: replace it, don't just delete it.** Self-reflection has to stay covered. Within a
   project, it's covered by feedback entries, `/flow:retro`'s merge-gate review, and native memory. The
   only thing harvest uniquely did was carry lessons from *other* repos back into flow. Replace that with
   one question at `/flow:retro` ("anything about flow itself that should change?"); a yes opens one short,
   sanitized PR against flow for Ben to approve. No queue, no scoring engine, no flush. FB-0148.
3. **Can work Devin install a plugin from public GitHub?** Ben will try it later; non-blocking.
4. **Can the work agent add an image to a Notion page?** Yes (Ben).
5. **The article's `/doctor prompt-audit`** wasn't run. It's an interactive command that can't run from
   cloud workers (headless Claude isn't logged in, and CLI 2.1.354 has no such option). Ben will run it
   at his laptop on this repo; **remind him until he does.** The output feeds Phase 6.
   **Update 2026-12-23: done** — Ben invoked it in the orchestrator seat, where it ran as a bundled skill.
   Findings and fixes are in the seat note below.

## Decisions on review placement and setup (Ben, 2026-12-23)

1. **Each concern is reviewed once, at the earliest point it can be seen (Phase 5).** Before Ben's
   approval, the plan/prototype review adds the staff-engineer (approach, edge cases, data shape), UX,
   design-engineer and push-further lenses to the existing critic, auditor and experience lens, in the
   same parallel pass. The implementation review keeps what only code shows: bugs and regressions,
   security, accessibility in markup, behavior and coverage against the plan, craft details on UI diffs,
   and whether the build matches what Ben approved. Staff review is no longer its own loop step.
   **Ben's condition:** design decisions are made and reviewed at the plan stage, and the model never
   makes a layout or UX decision that then goes unreviewed. So, on every UI diff, the implementation
   review always runs a design lens that does two things:
   - **Conformance:** frames of the built UI side by side with the approved prototype's; any drift is a
     finding.
   - **Uncovered UI is an unreviewed design decision.** A small one (a state or edge the prototype skipped,
     built from existing patterns) gets full design review at this stage. Anything that changes layout or
     flow is asked of Ben as a phone-shaped question with a picture, never decided silently.
   UI work too small for a prototype (`Mode: tiny`: copy, spacing, a token) still gets the design lens
   at implementation. *Fidelity, as told to Ben:* for UI work the pre-approval artifact is a real HTML
   prototype at a realistic viewport showing its empty, loading, error and focus states, already reviewed
   by the UX and design lenses; real components and tokens arrive at implementation, which is what the
   conformance check is for.
2. **Setup on a new account is `/flow:doctor setup` (Phase 2), not a new skill.** Setup means editing
   the one company doc; the skill finds the gaps. It reads the doc (a Notion page or a local file) and
   walks a fixed checklist: where plans, history and feedback go; review, ship and test guidelines and the
   step each plugs into; design-system references; extra lenses; which gates run; what may be committed;
   the hand-off agent. It reports covered / missing / broken, asks only about gaps (one at a time, each
   with a suggested default), checks that every pointer resolves (the page opens, the named skill or
   plugin is installed; an unresolved pointer is *broken*, not configured), writes answers into the doc and
   never into the work repo, and on re-run flags settings a newer flow added. Under a work profile
   `bootstrap.sh` is skipped, since it copies files into the repo.

## Decisions on what the loop delivers and what may stop it (Ben, 2026-12-24)

1. **The request names the deliverable** (a prototype, a plan, a build from Ben's design, a feature to PR).
   The loop starts at the first step whose input is missing and stops when the deliverable exists and its
   passes are green. A design Ben supplies counts as an approved prototype.
2. **Flow reviews and iterates on its own work** before handing it over; a failing pass is never handed back.
3. **A closed stop list.** Nothing outside it stops the work; the agent decides and records why. The five
   entries are the orchestrator's proposal, which Ben may adjust; they live in
   `plugins/flow/skills/flow/SKILL.md`.
4. **Phase 5 (review placement) moves up.** It runs right after Phase 2, before Phases 3 and 4, because Ben
   wants to test the agent's judgment soon.
5. **Phase 7 is per-profile, not a rule for everyone.** Who merges is a profile setting; with no setting,
   flow hands off the ready PR and does not merge. This narrows decision 1 of 2026-12-22 to the home profile.

Ben's words: [`feedback/2026-12-24-the-request-names-the-deliverable.md`](../feedback/2026-12-24-the-request-names-the-deliverable.md).
**Phase 2 is split in two:** 2a builds the loop, the record and removes `/flow:land`; 2b builds profile
lookup, `/flow:doctor setup` and the no-commit eval.

## Seat note (for whoever runs the next orchestrator turn — survives `/compact`)

- **Active:** Phase 1 merged (#199). Phase 2 is running as 2a and 2b. Phase 5 is next, then Phases 3 ∥ 4,
  then 6, 7 and the closing check. Phase 5's brief must carry "Decisions on review placement and setup" above.
- **`/doctor prompt-audit`: done 2026-12-23** (it ran in the seat after all). Project-file fixes shipped in
  the prompt-audit PR; the plugin findings (stale `Co-Authored-By` model pins, numeric word caps in reviewer
  prompts, 1.6–2k-char skill descriptions carrying auto-invocation rules, `ship/SKILL.md` size) are Phase 6
  inputs — see `dev-docs/history/2026-12-23-prompt-audit-fixes-and-dev-ship-retired.md`.
- **Devin install test:** Ben will check later; it does not block any phase. Don't keep it on his list.
- **Fresh workspaces boot the snapshot's flow (1.29.0).** The repo hook updates disk only after load, so
  the first session runs stale. Workers check their install first and stop if it's stale; then open a
  second session in the same workspace. The "cheap warm-up session" approach did not run its message.
- **Token cost:** don't use `fork` subagents for mechanical jobs from a long seat. Each one inherits the
  whole conversation (three such jobs cost ~2.3M tokens). Use fresh workers or subagents with short
  briefs.
- **Conductor CLI:** `--json session message` returns `{data, offset, hasMore}`, not a list. List a
  workspace's sessions with `conductor workspace session <id>`. Only Claude credentials are configured
  (Codex/Cursor are refused; Ben decided not to add them). Valid model ids include `opus-5-6-1m`,
  `sonnet-5-6-1m` and `fable-5-2`.
- **Merging:** the repo has a merge queue (`gh pr merge --squash`, never `--delete-branch`). Under Phase 7's
  approved rule, docs-only and dev-docs-only PRs may merge without Ben; mention each one in the next
  message.
- **Watcher** (`.context/watch/watch.py`, not in git): it tracks `W = {"p1": "089f48ce-…"}`. Its
  limit-resume pattern now also matches "5-hour" and "weekly" limits. Re-check it's alive with
  `pgrep -f 'python3 -u watch.py'`. A `nohup … &` watcher dies when the seat's turn ends (three times on
  2026-12-23); start it with the Bash tool's `run_in_background` so the harness keeps it. On restart it
  logs a limit-killed worker as "idle" and will not resume it, so send `resume.txt` by hand after the reset.

## Assumptions

**Assumption:** Phone steering is the main target; the laptop workflow is covered.
**Confidence:** HIGH · **Why:** Ben said so · **If it flips:** Phases 3 and 7 drop in priority.

**Assumption:** Removing shared prose blocks plus a one-command renumber ends the collision rework.
**Confidence:** HIGH for the prose blocks; MEDIUM for versions · **Why:** One-file-per-entry already
ended history/feedback conflicts (FB-0102). Versions still collide, but the fix becomes one verified
command instead of hand edits · **If it flips:** serialize version-bumping PRs through the queue.

**Assumption:** A user-scope profile can run flow with zero committed files.
**Confidence:** MEDIUM · **Why:** The adapter pattern exists, but today a missing config fails doctor
and falls back to in-repo defaults. Phase 0 exists to settle this · **If it flips:** work gets a
minimal ignored local config instead of zero files.

**Assumption:** A meaningful share of flow duplicates what the model or harness now does: bundled
reviewers, native auto memory, native thread reporting.
**Confidence:** MEDIUM · **Why:** Each overlap is visible by name, but none has been measured for
coverage. That measurement is Phase 0's job · **If it flips:** the program still delivers Phases 1–4.
Phases 5–6 shrink less, and the reduction target drops.

**Assumption:** One routed review stage catches what ship §2 catches today.
**Confidence:** MEDIUM · **Why:** The lenses don't change. The two skip-audit checks move into triage.
Phase 5's replay is the proof · **If it flips:** keep the stages; ship only the shared routing and the
one summary row.

**Assumption:** A goal-stated ship is followed reliably once must-run checks live in hooks and CI.
**Confidence:** MEDIUM · **Why:** The article reports this shift; Phase 4 lands before Phase 6 ·
**If it flips:** keep procedural text where steps keep failing.

**Assumption:** Ben wants docs-only PRs merged without him.
**Confidence:** HIGH · **Why:** He approved Phase 7 explicitly on 2026-12-22 ("Yes on all") · **If it
flips:** drop Phase 7.

**Open question, not a build assumption:** can a non-Claude agent (Devin) run flow from a portable
core with nothing added to the work repo? This is unknown until Phase 0 answers it, and no phase
builds on it until then. If the answer is no, the work profile still covers Claude at work, and
portability becomes its own later decision.

## Risks

- **Evals pin today's shape.** Phases 2, 5 and 6 rewrite many evals. That cost is counted in those
  phases.
- **Self-review lag (FB-0107).** Handled by the installed-equals-main check between phases.
- **Losing hard-won rules.** Handled by the removal ledgers in Phases 5 and 6.
- **Unknown work constraints** (company PR templates, doc system access, review norms). Phase 0
  surfaces them before anything is built for them.
- **One-way door:** only Phase 7.

## Files touched (anticipated)

- **0:** two decision docs under `dev-docs/research/` (inventory; profiles) + their `dev-docs/README.md` index lines.
- **1:** `skills/ship/SKILL.md` (5a/5b), new `lib/renumber.py`, `skills/land/**`, `skills/spawn/SKILL.md`, evals.
- **2:** new doc resolver in `lib/`; a sink adapter in `lib/` (like `dispatch_backend.py`); a user-scope
  profile store and a conversational setup path (extending `/flow:doctor` before adding any new skill);
  the 18 plan-path sites (ship, ship-spike, land, prototype, audit-coverage, verify-build, …);
  `schema/flow.config.schema.json`; evals.
- **3:** `skills/ship/SKILL.md` (PR body), `skills/ship/lib/artifact-handoff.py`,
  `skills/prototype/SKILL.md`, `skills/orchestrate/SKILL.md`, `skills/spawn/SKILL.md`, evals.
- **4:** `.github/workflows/ci.yml`, new plugin `hooks/`, `.claude/settings.json`, `skills/doctor/**`,
  `skills/ship/lib/plugin-provenance.py`, evals.
- **5:** `skills/ship/SKILL.md` §2, `skills/ship-spike/SKILL.md`, the four reviewer skills,
  `skills/audit-skips/**`, `skills/ship/lib/manifest-triage.py`, `skills/verify-build/**`,
  `skills/doctor/**`, `lib/diff_scope.py`, evals.
- **6:** `skills/ship/SKILL.md`, `skills/ship-spike/SKILL.md`, new `skills/ship/lib/ship.py`, history docs.
- **7:** `skills/gate/**`, `skills/orchestrate/SKILL.md`, deny rules, evals.
- **Every phase:** `docs/workflow.md`, `README.md`, `CLAUDE.md` where they describe the changed behavior.
