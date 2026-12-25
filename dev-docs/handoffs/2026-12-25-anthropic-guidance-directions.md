# Further directions from Anthropic's guidance: a handoff to the orchestrator

**Status: 🟡 PROPOSED 2026-12-25. Nothing here is approved or scheduled.** This is input for the orchestrator. It
suggests directions; it does not decide them. For each one, decide whether it is worth doing. If it is, add it to the
[model-era refresh program](2026-12-22-model-era-workflow-refresh.md) (the active program) or to `dev-docs/roadmap.md`,
using your normal plan and approval steps. If it isn't, say why in one line. Re-label this doc once every direction has
a verdict.

**What this doc is.** Ben asked for an evaluation of flow against a LinkedIn post on "software factories"
(paraphrased below). That evaluation was then checked against flow's December changes and against Anthropic's
published guidance. **Only directions with backing from Anthropic sources are listed here.** Ideas that came from the
post alone and have no Anthropic source are in § "Left out on purpose", so they aren't re-proposed by accident.

**Evidence base.** I read the repo at `dfae650` (main, 2026-12-25) and fetched the eight pages in § Sources. I ran no
evals and no live sessions. Line counts come from `wc -l`. Each quote below was copied from the fetched page, except
where noted. Quotes from Anthropic research and article pages are kept short.

---

## 1. The post, in brief

Seven claims about running an agent "software factory":

1. Executable specs are the source of truth.
2. Correctness comes from e2e, property-based and formal checks, and agents don't edit the checks at will.
3. Linters and architecture tests catch slop.
4. Split work into parts a computer can check, then let the agent hill-climb against them.
5. Spend human attention on what can't be checked, and on making more of it checkable.
6. Prefer deterministic code to LLM calls, because LLM calls are harder to check.
7. Agents exploit any gap in the checks, so check quality sets your ceiling.

## 2. What already lines up (don't redo these)

The December program already moved flow toward most of these claims, and Anthropic's guidance supports the moves:

| Done in | What | Anthropic backing |
|---|---|---|
| Phase 4 (#203) | Must-run checks live in CI and hooks: the drift check, the `Stop` hook (`plugins/flow/hooks/finish-check.py`) and deny rules (`plugins/flow/lib/safety_baseline.py`) | Best practices: there's "no *guarantee* that it'll follow your instructions", and hooks run "every time, no matter what the model decided to do". |
| Phase 4 | The Stop hook uses exit 2 and caps its send-backs (`MAX_SENDS = 5`) | Hooks reference: "Exit with code 2 to block the action." The harness also ends the turn after eight straight continuations, so flow's cap of 5 sits below the harness's own. |
| Phase 5 (#206) | `review.py pick` chooses the lenses, fresh readers run them in parallel, and one verdict has at most 5 nits | Harness design (D): "agents reliably skew positive when grading their own work", and separating the worker from the judge "proves to be a strong lever". |
| Phase 2a (#202) | `record.py check` rejects pass rows with no evidence and treats rows as stale when code changes after their commit | Best practices: ask for "*evidence*: the command it ran and its output, or the screenshot". |
| Long-standing | `verify-build` captures frames and a fresh judge reviews them; no self-certifying screenshots (FB-0066) | Long-running harnesses (E): unit tests and `curl` alone missed broken features until the agent was told to test "as a human user would". |
| Phase 0 (#196) | Every component was classified as keep, compose or delete | Harness design (D): "every component in a harness encodes an assumption about what the model can't do on its own". |

---

## 3. Directions

Directions are ordered by how much I think they're worth, but you decide. Each one gives: what to do, the Anthropic
source, the evidence in flow, where it might fit, how to check it worked, and my confidence that it's worth doing.

### A. Test each review lens by removing it before Phase 6 deletes anything

**What.** Phase 0 classified components by reasoning about them. Before Phase 6 removes or keeps a lens or reviewer,
run each one as an experiment. Replay the existing reviewer fixtures with all lenses, then with one lens removed at a
time, and keep a lens only where removing it loses findings. Do the same for anything Phase 6 is unsure about,
including the plan-stage lenses in `/flow:review-brief`.

**Anthropic backing.**
- Harness design (D): improve a harness by "removing one component at a time and reviewing what impact it had on the
  final result". It also says the evaluator "is not a fixed yes-or-no decision". It is worth its cost "when the task
  sits beyond what the current model does reliably solo", and "for tasks within that boundary, the evaluator became
  unnecessary overhead".
- When to fold subagents (F): "Build a small end-to-end eval, fold in one subagent, and keep it as a subagent only if
  the folded version scores worse".

**Evidence in flow.** The tools already exist: `tools/coverage-recall/` (scored against ground truth, with a
self-test) and Phase 5's replay of the old reviewer fixtures ("The old fixtures' findings all still come back",
`dev-docs/history/2026-12-24-one-review-stage.md`). There are 7 lens job files (114 lines) under
`plugins/flow/skills/review/lenses/`, plus the plan-stage lenses. No lens has been tested by removal yet.

**Fit.** Make it a pre-step or acceptance criterion of Phase 6, so deletions rest on measurements. Or make it a small
spike PR before Phase 6.

**Check it worked.** A table with one row per lens and these columns: findings with all lenses, findings with this
lens removed, cost. Every keep or delete cites its row.

**Confidence it's worth doing: high.** It's cheap with the existing tools, and it turns Phase 6's biggest judgment
call into a measurement.

### B. Tell every review lens to check against the plan and skip style

**What.** Add one plain line to each build-review lens job file, and the matching plan-stage lens prompts: review
against the approved plan and its "Done means" lines, and skip style.

**Anthropic backing.** Best practices, "Review against your spec": "Don't drop the `skip style` part of that prompt.
A reviewer that's asked to find problems will always find *something*."

**Evidence in flow.** `grep -rliE 'skip style|not style'` finds nothing in `plugins/flow/skills/review/lenses/` or
`plugins/flow/agents/`. The 5-nit cap in `review.py verdict` limits the noise after the fact. This line would stop it
being produced. Phase 5's history also records plan lenses "reopen[ing] a choice it had already made", the same
failure.

**Fit.** A one-line edit per file; it could ride along with Phase 6 or any lens PR. Per CLAUDE.md item 4, a prompt
change needs a fixture first.

**Check it worked.** Replay the review fixtures. Real findings stay the same and style nits go down.

**Confidence: high.** It's tiny, and the docs say it directly.

### C. Protect existing acceptance tests and evals in this repo, by mechanism

**What.** Add a CI check, built the same way as `dev-docs/check-doc-deletions.py`. It fails a PR that deletes or
loosens an **existing** assertion, fixture, expected answer or `ground_truth.yaml` entry, unless the PR body names
the change in a line like `Weakens: <path> — <reason>`. Adding tests stays free. That removes the reason Phase 4 gave
for not having a repo rule (decision 10 in `dev-docs/history/2026-12-24-checks-outside-the-prompt.md`): a deny on
`evals/` would also block new fixtures. A diff check that only looks at what was changed or removed doesn't have that
problem. The changed tests then reach Ben at the merge gate, which spends his attention on exactly what the post says
it's for.

**Anthropic backing.**
- Long-running harnesses (E): coding agents edit the feature list "only by changing the status of a passes field",
  with the instruction "It is unacceptable to remove or edit tests because this could lead to missing or buggy
  functionality."
- Best practices: deny rules and hooks are enforced, but prompts are not (see § 2). Today's protection is a user-scope
  `autoMode.soft_deny` rule that `/flow:doctor` *offers* (`safety_baseline.py`, `AUTO`). It isn't present on hosts
  where nobody accepted it, so it doesn't count as enforcement here.

**Evidence in flow.** About 29k lines of evals guard the shipped code, and `.claude/rules/general.md` § Consistency
item 4 is about evals that pass without earning it. Nothing in the repo stops a PR from loosening one of those evals
in the same change as the code it guards.

**Fit.** It's a small check with a fixture, like Phase 1's deletion check. It could be a standalone SAFETY PR or a
follow-up to Phase 4. It also belongs in the template for consumer repos later, through a profile.

**Check it worked.** Plant a loosened assertion and a deleted fixture: each goes red. A newly added fixture stays
green. The named-in-body case passes. Following item 4's own corollary, the planted cases must not be drawn from the
check's own list of patterns.

**Confidence: high** that the gap is real. **Medium** on how hard "loosened" is to detect. Start with deletions and
changed expected values, which are easy to see in a diff.

### D. Store the feature record's checkable part as data, and tie each "Done means" line to a check that ran

**What.** Two steps. They can be done separately.
1. Each "Done means" checkbox names the command or check that proves it. `record.py check --for merge` then requires
   that a matching pass row exists for that check at a current commit, not only that the box is ticked. Today the
   agent ticks the box and writes the evidence text itself (`record.py`, `ticks` and `rows`).
2. Consider keeping the status part (criteria, pass/fail, commit, evidence) as JSON beside the Markdown page, with the
   page generated from it or linking to it. Only result fields may change after approval.

**Anthropic backing.**
- Long-running harnesses (E): use a feature list with a `passes` field that agents change, because "the model is less
  likely to inappropriately change or overwrite JSON files compared to Markdown files".
- Best practices: "If you give it something that comes back pass or fail, Claude can close that loop itself", and
  "\"All tests pass\" on its own tells you very little".

**Evidence in flow.** `record.py` already enforces approvals, rows, evidence and staleness. That's most of the way
there. The weak link is that a "Done means" line and the check behind it are joined only by the agent's word. The
pin lint (`walk-pin-lint.py`) still only advises.

**Fit.** Step 1 is a small change to `record.py` and fits after Phase 6, or with the next record change. Step 2
changes the record format, which profiles and other agents now read (`PASSES` names are public), so it needs a design
note and Ben's approval.

**Check it worked.** A record with a ticked box but no matching current pass row fails `check --for merge`. Planting
an edit to the criteria text after approval is caught.

**Confidence: medium-high** for step 1, **medium** for step 2. The JSON argument is Anthropic's observation from one
harness, not a general rule.

### E. Shorten CLAUDE.md and the always-loaded rules, not just `/flow:ship`

**What.** Phase 6 targets the ship skills only. Give the always-loaded files the same treatment:
- Drop the file-by-file layout table from `CLAUDE.md` (most of its ~197 lines). Keep only the three-surface boundary
  and what the model can't find by reading the repo.
- Move the "Measured, vX.Y.Z…" stories in `.claude/rules/general.md` § Consistency into history or feedback entries.
  Keep the one-line rule and a pointer.
- Turn any line that must never bend into a hook or CI check (Phase 4's pattern), rather than restating it.
- Run `/doctor prompt-audit` again afterwards, as Ben did on 2026-12-23.

**Anthropic backing.**
- Memory docs (C): "target under 200 lines per CLAUDE.md file."
- Best practices, "What you can stop doing": "Describe your architecture and file layout in `CLAUDE.md`". The reason
  given: "Claude reads the repo itself. Only write down what isn't in there."
- Best practices: every line "takes a little of Claude's attention on *every* task, whether it's relevant or not", and
  "If you keep adding emphasis to a `CLAUDE.md` line and Claude still misses it, that's a sign the line belongs in a
  hook."

**Evidence in flow.** `CLAUDE.md` is 197 lines and `.claude/rules/` is another 217, all loaded every session. Most of
`CLAUDE.md` is the per-file table. `general.md` § Consistency item 4 alone holds four multi-paragraph "Measured"
stories. Shouting isn't a problem: there are no all-caps IMPORTANT/NEVER/MUST/CRITICAL words in `CLAUDE.md` or the
rules, and no "think hard" phrasing anywhere in the plugin, so that part needs no work.

**Fit.** A dev-infra PR alongside Phase 6, or a Phase 6 acceptance line: "always-loaded dev context under N lines".
This is the repo's own context, not the shipped plugin, so it doesn't affect the program's shipped-lines target.

**Check it worked.** Line counts before and after, a clean `/doctor prompt-audit`, and the eval sweep green by exit
code.

**Confidence: medium-high.** The guidance is direct. The risk is losing hard-won lessons, which the move to
history/feedback entries addresses.

### F. Cap worker runs on turns or spend

**What.** When `/flow:spawn` (or the `dispatchBackend` template) starts a headless worker, pass `--max-turns` and/or
`--max-budget-usd` where the host supports them, sized by the job's routing tier. Report a capped exit as "stopped at
cap" in the worker's report to the seat, never as done.

**Anthropic backing.** Best practices, "Let Claude run without you": "What stops it? `--max-turns`,
`--max-budget-usd`, a spend limit." Also: "Give it a cap on turns or spend, and have a person approve the result at
the end." A capped run "exits with an error instead".

**Evidence in flow.** `grep -rnE 'max-turns|max-budget' plugins/flow` finds nothing. Spawn admission caps the
*number* of workers at 3 (`spawn/lib/admission.py`) but not what each one spends. The October efficiency audit found
waste on the worker side.

**Fit.** A small `/flow:spawn` / `dispatch_backend.py` change. Check which hosts honor the flags (Conductor cloud
sessions may not take CLI flags). Where they don't, say so in the spawn output rather than claim a cap.

**Check it worked.** A dispatch eval shows the flags rendered when the backend supports them, and "no cap on this
host" when it doesn't, so both outcomes are asserted.

**Confidence: medium.** The guidance is clear. How much it's worth depends on the host.

### G. Read-only tools and model choice for reviewer subagents, where the job allows

**What.** For each review lens and reviewer agent, decide whether it needs to run commands. Plan-stage readers
(`plan-critic`, `auditor` and the brief lenses) mostly only read. Give those `tools: Read, Grep, Glob` in their
definitions, and set `model:` where the job is simple. Build-stage lenses that run code (behavior, design capture)
keep what they need.

**Anthropic backing.** Best practices, "Know what subagents cost": "Set `model: haiku` in a subagent's definition if
its work is simple". And: "Give a custom subagent … only `tools: Read, Grep, Glob`". That "limit is enforced by Claude
Code rather than requested in a prompt."

**Evidence in flow.** `plan-critic.md` and `auditor.md` already declare `tools: Read, Grep`. The three
`lens-*-engineer/designer.md` agents declare `Read, Grep, Glob, Bash`. No agent file declares `model:`.
`/flow:review` tells the seat to start "a general agent that can run commands", because lenses are job files, not
agents (a deliberate Phase 5 choice so hosts that can't register agents still work).

**Fit.** Low priority. Fold it into direction A: the removal experiment can also try a cheaper model per lens and
record whether findings hold.

**Confidence: medium-low** on the payoff. It's mostly cost hygiene, and Phase 5's portability choice limits how much
`tools:` can do here.

### H. Treat flow's evals as two kinds, and re-run them when a model ships

**What.**
1. Label each harness as **regression** (should always pass) or **capability** (measures how good a reviewer is).
   Most `run_*_evals.py` are regression. `tools/coverage-recall/` and the lens replays are capability.
2. For capability evals, record cost, latency and variance alongside the score (`tools/model-measure/` can supply
   cost), and plan to retire cases once they saturate.
3. When a new model becomes the default (as #205 did for the seat), re-run the capability evals and direction A's
   lens-removal table as a checklist step, and read a sample of transcripts, not just scores.

**Anthropic backing.**
- Demystifying evals (H): capability evals ask "What can this agent do well?", while regression evals ask "Does the
  agent still handle all the tasks it used to?" and should pass at "a nearly 100%" rate. Also: "it's often better to
  grade what the agent produced, not the path it took", and "You won’t know if your graders are working well unless
  you read the transcripts".
- How six teams evaluate new models (G): "When a new model lands, you’ll want to revisit your effort settings". Also
  "Score more than the task pass rate, including latency, cost, and variance", and "Retire tasks and build harder ones
  as your eval nears saturation."
- Harness design (D): "it is generally good practice to re-examine a harness" as models change.

**Evidence in flow.** The program's closing check re-counts friction but doesn't re-measure reviewers. Coverage-recall
already records runs separately with ground truth. That's the right shape, but nothing schedules it.

**Fit.** Add 1 as a column in the `dev-docs/README.md`-style index, or in `tools/eval-sweep.sh` output. Add 2 and 3
to the program's closing check, and as a standing item for each model change in the orchestrator field manual.

**Confidence: medium.** It's mostly process, so its value depends on someone acting on the re-runs.

---

## 4. Left out on purpose (no Anthropic source found)

These came up in the evaluation but I found no Anthropic page backing them, so they're out of scope for this handoff.
**None of them is rejected. Each is unevaluated.** Missing Anthropic backing is the reason for this doc's scope, not
a measured verdict on whether the idea is any good:

- **Mutation-testing the consumer project's tests** for the changed code (the post's #7, applied outward).
- **Property-based tests and formal methods** (the post's #2). Flow is stdlib-only Python, and I found no Anthropic
  guidance on them for agent workflows.
- **A hard CI line cap on skill prose.** Anthropic gives a size target for CLAUDE.md (direction E), not for skills.
  The program's net-lines target already covers shipped skills.
- **Rewriting `/flow:ship` as a Python driver that calls the model only at judgment points.** This fits the post's #6
  and the "deterministic where possible" rule the program keeps. But Anthropic's material doesn't prescribe it, and
  Phase 6 already plans a script with subcommands. Revisit it only if Phase 6 misses its 600-line target.

## 5. Open items

- **"Rethinking Claude Code best practices"**, the title the program plan cites, wasn't found under that name on
  anthropic.com/engineering or claude.com/blog. The quotes here come from the docs page **Best practices for Claude
  Code**, which matches what the program cites (it names `/doctor prompt-audit`). If the article lives elsewhere,
  check that nothing in it contradicts § 3.
- **"Getting the most out of Opus 5.6"** (claude.dev, Dec 21, 2026) could not be read: `claude.dev` doesn't resolve
  from cloud sessions. Its listing blurb mentions keeping "long runs in check", which may bear on direction F. Read it
  from a host that can reach it before scheduling F.
- Parts of the hooks reference and the end of the memory page were only summarized, not read word for word. Nothing
  above depends on those parts.

## 6. Sources

| Ref | Title | URL | Date |
|---|---|---|---|
| A | Best practices for Claude Code | https://code.claude.com/docs/en/best-practices | not shown |
| B | Hooks reference | https://code.claude.com/docs/en/hooks | not shown |
| C | How Claude remembers your project | https://code.claude.com/docs/en/memory | not shown |
| D | Harness design for long-running application development | https://www.anthropic.com/research/harness-design-long-running-apps | 2026-03-24 |
| E | Effective harnesses for long-running agents | https://www.anthropic.com/research/effective-harnesses-for-long-running-agents | 2025-11-26 |
| F | Building agents: When to fold subagents into your main agent loop | https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop | 2026-10-22 |
| G | How to evaluate new models: four best practices from six teams | https://claude.com/resources/articles/how-teams-evaluate-new-models | 2026-12-17 |
| H | Demystifying evals for AI agents | https://www.anthropic.com/research/demystifying-evals-for-ai-agents | 2026-01-09 |
