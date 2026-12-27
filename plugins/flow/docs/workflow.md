# Flow Workflow

How features get built and shipped under flow's managed-autonomy loop. **Project-agnostic** — same loop, same primitives, same discipline across any project that installs the plugin. Project-specific values (preflight commands, doc locations, default branch, etc.) come from `flow.config.json`; flow's defaults assume a typical project layout but never silently no-op when a slot is missing.

This is the long-form narrative. Each invoked skill carries its own short-form instructions; this doc is the reference for *why* the loop has the shape it has and *how* the gates compose.

## Shipped surface (flow v1.11.0)

Everything described in the loop below is shipped and installable today. The full user-visible surface:

- **`/flow:flow`** — the feature loop on one page: the deliverables and where each starts, the feature record, the passes each step needs, and the only five things that stop the work. Any agent can follow it from the page alone.
- **`/flow:ship`** — the review, if it hasn't run on this code → feedback synthesis → doc updates → commit → push → open PR → wait for its checks. A spike ships through it too. Merges what clears its bar, and only where the owner said so (§ "11. STOP").
- **`/flow:review`** — the one review of a finished change. A script picks the lenses from the diff, fresh readers run them side by side, and one verdict says what is open. A lens with no report for this code is never counted as clean.
- **`/flow:verify-build`** / **`/flow:audit-coverage`** — the review's behavior and coverage lenses, each also invocable standalone. (`/flow:audit-coverage` flags behavior no declared `**Spec-walk:**` criterion covers — the under-declaration complement to verify-build. Two input modes: no argument reads the workspace **diff**; `/flow:audit-coverage <path>` reads an approved prototype's **source tree**, so the same check can run before any diff exists.)
- **`/flow:critique-plan`** — plan-critic pass over the most recent plan (scope drift, spec violation, internal incoherence). A deterministic pinning lint (`lib/walk-pin-lint.py`, reusing the shared `walk_extract` parser) also reports Spec-walk checkboxes that name no test or verification artifact — advisory input to the critic, which assigns severity only where a reference doc requires pinning. Pass a path (`/flow:critique-plan <plan.md>`) to review a queued plan **document** instead of the session's most recent plan; session context then degrades to best-effort with a loud standalone-review note (a legitimate invocation, not missing evidence).
- **`/flow:audit-plan`** / **`/flow:audit-completion`** — auditor passes (unverified assumptions + recall; false-verification proxies). `/flow:audit-plan` takes the same optional plan-file path argument; on a standalone plan-document review, artifact read-status renders UNKNOWN (never UNREAD), so a merely-absent transcript can't mint false unverified-recall findings.
- **`/flow:prototype`** — D1's prototype phase and **human gate 1**. For a UI-surface change the human's first decision point becomes a prototype they can look at rather than a plan they read. Writes the design brief, runs `/flow:review-brief` over it, builds and self-evaluates an HTML prototype, presents it with the click-to-pin annotation layer, and captures approval as a checkable record. Iterative by design — no ship pipeline, no evals, no doc synthesis. Never approves on the human's behalf. See § "2. Pre-execution gate".
- **`/flow:review-brief`** — the review of a plan or a design brief before anything is built from it: one extraction, read side by side by seven readers (evidence, scope, approach, UX, design, experience, push-further), returning one triaged verdict. `reviewLenses` and `uiSurface` in the config choose the readers, and `/flow:autoplan` refuses a pass when one is missing. `decision-required` findings render as an answerable question list, never a document to read. **Two call sites, one harness** — `/flow:prototype` passes a *design brief* before the prototype, `/flow:autoplan` passes a *technical plan* before Execute; the caller names the artifact and the next step; also standalone-invocable, the same way `/flow:critique-plan <path>` is. See § "D1 design-brief template".
- **`/flow:retro`** — post-merge: the "merged — anything left, or safe to archive?" close-out, for **one PR or a group** (`/flow:retro 151 153 154`; with no argument, every PR merged since the last retro). Typed by you, or run by the agent when you ask for a retro or tell it PRs have merged; its merge gate refuses anything unmerged. Confirms each merge (queue-safe), captures the merge-gate feedback, cleans up merged branches, gives a verdict per PR, and asks whether anything about flow itself should change (§ "Lessons about flow itself"). Never merges (§ "11. STOP").
- **`/flow:orchestrate`** / **`/flow:spawn`** / **`/flow:handoff`** / **`/flow:gate`** — the orchestrator suite, for running several worker workspaces from one seat. `/flow:orchestrate` doubles as the "where do things stand" digest, derived on demand and stored nowhere. All four are **agent-invocable**, because a freshly-spawned worker has to be able to run them with no human in the loop. Host mechanics live behind the `dispatchBackend` config slot (five command templates you supply), so no host's CLI is named anywhere in the plugin. They wrap checklists and decision trees — **the judgment stays the agent's** — and compose the rest of the loop rather than reimplementing it. `/flow:gate` classifies and formats only: **it never merges.** See § "Running several workspaces from one seat".
- **`/flow:workflow-help`** / **`/flow:doctor`** — onboarding (print the loop + resolved config) and setup verification.

Plus the seven plan-stage readers `/flow:review-brief` sends out together (`auditor`, `plan-critic`, `lens-staff-engineer`, `lens-ux-designer`, `lens-design-engineer`, `lens-experience`, `lens-push-further`), the three portable rules (`general`, `plan-discipline`, `documentation` — model-invoked skills, `user-invocable: false`, no `paths:`; a plugin cannot ship `.claude/rules/*.md`, so Claude loads these by judgment from their descriptions), the `flow.config.json` JSON Schema (32 slots), a **Stop hook** (`hooks/hooks.json`, on by default: it sends a session that ran `/flow:ship` back when commits aren't pushed or the PR's CI is failing, and leaves every other session alone), a safety baseline `/flow:doctor` offers to add to your own Claude settings (`lib/safety_baseline.py`), and the template directory (`template/base/` + per-stack overlays). `/simplify` is bundled with Claude Code — flow references it directly rather than re-implementing it.

## What this workflow is (and isn't)

This is **hybrid managed autonomy**, not pure autonomous coding. The human stays in the loop at two load-bearing gates: (1) **one pre-execution gate** before any code is written — **plan approval** on the classic path, or **prototype approval** on D1's prototype-first path for UI-surface work — and (2) **Merge** at the end. The pre-execution gate **moves** between those two shapes; it never doubles, and it is never absent (see § "2. Pre-execution gate"). Between those, the agent operates with autonomy-friendly primitives — spec-walk checkboxes, confidence verdicts, preflight gates, `/simplify`, one `/flow:review` of the finished change, agent self-feedback memory.

Confidence gates add a third gate when an assumption is LOW: the plan stops until it is settled. If work can settle it, the agent does the work and writes down what it found; if only the person can, it asks them and waits. The implicit gate at Execute time (new scope discovered → re-plan → re-approve) is currently judgment-based, not enforced; extending the confidence-gate primitive into Execute is a roadmap item.

The doctrine is: **more human gates than pure autonomous, fewer than fully manual.** The agent does the work it can do well; the human stays in the loop where the cost of being wrong is high.

---

## The unified loop

The user's request kicks the loop off (input, not a Claude step). From there:

```
 1. Clarify          read source-of-truth docs; surface conflicts; ask only
                     what you can't settle, one question at a time
 2. Pre-exec gate    ONE human gate, two shapes. CLASSIC: write a plan with
        (gate)       spec-walk checkboxes + confidence verdict; run
                     /flow:critique-plan; WAIT for human gate.
                     PROTOTYPE-FIRST (D1, UI-surface work): design brief →
                     /flow:review-brief → prototype, iteratively →
                     WAIT for human gate 1 (prototype approval) →
                     /flow:autoplan writes the technical plan and gates it by
                     MACHINE. See "2. Pre-execution gate".
 3. Execute          implement against the checkboxes; stay in scope
 4. Preflight        mechanical gates (typecheck/build/test + project
                     invariants) — MUST be green before /simplify runs
 5. Commit           explain "why" not what; co-author trailer; per-phase
 6. /simplify        (bundled with Claude Code) cold-read for reuse,
                     clarity, efficiency; fix in-tree; re-run preflight;
                     commit
 7. /flow:review     a script picks the lenses from the diff; fresh
                     readers run them side by side; one verdict. Fix
                     what it lists; follow-ups → this PR's history
                     entry; commit
 8. Present          is it ready? Fix what the record says is missing, then go
                     on to /flow:ship. Stop only for the five reasons on the
                     loop page (skills/flow/SKILL.md § 5)
 9. Iterate          apply user feedback (sub-loop of 1–7)
10. /flow:ship       the review again if the code changed → feedback synthesis
                     → doc updates → commit → push → open PR
11. STOP             the user merges; Claude never does
```

**Spike mode** (`mode: spike` in the plan): a cheap escape hatch for throwaway exploratory PRs. Skips step 6 and the review's read for bugs, and its history entry is the deliverable. See § "Spike mode" below.

**Tiny mode** (`mode: tiny` in the plan): a 1–3 line bug fix the user explicitly asked you to "just do." Skips spec-walk, the confidence verdict and `/simplify` (step 6). Everything else still runs: `/flow:review` picks its lenses from the diff, and `/flow:ship` has less to write down because less happened. Rarely the right call; bias toward the full loop.

### A note on bundled-vs-flow skills

Claude Code bundles several native skills out of the box. Flow does **not re-implement** any of them. For the skills below it adds no flow-specific value, so it references them directly — re-implementing them would only parrot Anthropic's maintenance and drift from it. The bundled skills this loop references directly:

- `/simplify` — bundled with Claude Code.
- `/batch` — bundled with Claude Code.
- `/debug` — bundled with Claude Code.
- `/loop` — bundled with Claude Code.
- `/claude-api` — bundled with Claude Code.

Where flow *does* add value — config-slot resolution, a gate-shaped contract, feedback routing, in-flow orchestration — it **composes** rather than duplicates: a thin wrapper that *invokes* the bundled skill and layers flow's value on top. `/flow:verify-build` wraps bundled `/verify` this way; `/flow:ship` chains its reviewers the way Anthropic's own team chains `/code-review` → `/simplify` → `/verify`. Composition is the pattern; re-implementation is the anti-pattern.

### Which version of flow is running? Not the one in your working tree (FB-0107)

**A `/flow:*` skill, an agent prompt and the scripts they run all come from the installed plugin, even in a repo that holds a newer one.** Claude Code writes the plugin's folder into a skill's text where it says exactly `${CLAUDE_PLUGIN_ROOT}`. The shell has no such variable, so any other form, such as one with a default, never finds flow. If you develop flow or vendor a patched copy, the change you are looking at may not be the change that ran.

`/flow:ship` reports it: rows in the PR's `## Flow run` table say which copy ran, and name any skill or agent your checkout has that the installed copy doesn't (those are absent, not stale). It reports and never blocks, because a broken ship pipeline shouldn't be what ships its own fix.

The standing question for anything you add to a workflow: **does this load and run in the place it is meant for?** A check that reports on the wrong thing is worse than none, because people believe it happened.

**For consumers extending flow:** plugin-managed skills are overwritten on every plugin update, so you can never safely edit a bundled or flow skill *in place* to add behavior — the edit is lost on the next update. Chain instead: build your own prefixed wrapper skill that invokes the original and then your addition. Chaining is the only extension pattern that survives a plugin update.

When this doc references one of the bundled skills by name, treat it as the native bundled skill. Everything else with a `/flow:` prefix is flow-provided.

### Human-only skills the model can't see

Skills marked `disable-model-invocation: true` (**today none of flow's own** — `/flow:retro` carried it until v1.69.0, when it became model-invocable behind its merge gate and an AUTO-INVOCATION clause; a consumer's own skills may still use it) are absent from the model's skill registry — the model has no tool for them. A model asked to run one may wrongly conclude *"that skill does not exist"* — a confident falsehood, since the skill ships in the plugin and the human can run it. Before asserting any named `/flow:*` skill is unavailable, list `${CLAUDE_PLUGIN_ROOT}/skills/`. And a skill that composes a human-only skill should say plainly *"you must run X yourself; I can't invoke it"* rather than infer absence from the missing tool.

### Flow's own audit/critique skills

`/flow:audit-plan`, `/flow:audit-completion` and `/flow:critique-plan` are **flow-internal** (bundled into flow v1.0.0), not an external `assumption-auditor` plugin. Prior versions of flow's lineage shipped them as a separate plugin; v1.0.0 absorbs them because they're used together with the workflow skills 100% of the time and separation imposes install friction without compositional value.

---

## Request (input)

User states a feature, change, or fix. May be one line, may be a paragraph. The request is the input that starts the loop; the numbered steps below are Claude's actions.

## 1. Clarify

Before asking anything, **read the source-of-truth docs that govern the change**. The default paths assume `core-docs/*.md` at repo root; override via the corresponding `flow.config.json.*Path` slots if your project keeps them elsewhere:

- `flow.config.json.specPath` (default `core-docs/spec.md`) — feature scope and decisions.
- The branch's feature record, if it has one (`skills/flow/lib/record.py path`; one file per branch, in the folder named after `planPath`) — continue from its `Next` line.
- `flow.config.json.feedbackPath` (default `core-docs/feedback.md`) — synthesized user preferences and corrections.
- Project-specific design or domain docs — for UI projects, `design-language.md` is the common convention (visual and interaction rules).
- Any doc the user explicitly pointed to in the request.
- The directly-related code (one or two files; don't pre-implement).

Then:

- **Synchronous mode** (user present): ask only what you can't settle from the docs, the code or a sensible default, one question at a time. Surface conflicts ("the spec says X, you're asking for Y — which wins?").
- **Autonomous mode** (no user present at planning): replace questions with **explicit assumption list** in the plan. Each load-bearing assumption gets a confidence rating (see § "Confidence gates").

The goal: leave step 1 with enough shared understanding to plan without ambiguity.

## 2. Pre-execution gate

**One human gate, two shapes.** Which one you get is a property of the change, not a choice made per-run:

| | When | What the human approves |
|---|---|---|
| **Classic** (default) | everything else | a written plan |
| **Prototype-first** (D1) | `uiSurface != false` **and** the brief declares `Surface: visual` (or `role: designer`) **and** `Mode` is not `tiny`/`spike` | a **prototype** |

*("D1" is this track's name in flow's own roadmap — the work that moves the pre-execution gate for UI changes. You never need to know it to use flow; it appears here because the surfaces below cite it.)*

**This is a move, not an addition.** Flow's thesis is two load-bearing human gates, and D1 replaces *plan-text approval* with *prototype approval* for UI work — it does not insert a third. The invariant, which `/flow:prototype`'s engine returns on every path: **exactly one pre-execution human gate, always — prototype approval XOR plan approval. Never both, never neither.** Plus: **a plan always exists before Execute**, asserted mechanically (see § 3).

Why for UI work specifically: a designer reading a written plan is being asked to approve a description of a look. The approval that results is often not a real one — *"a lot of the messages I come to are too long and I don't really read them and I just end up approving anyway"* — and an approval that wasn't read launders an unreviewed decision as a reviewed one. A prototype is the artifact they can actually evaluate.

### Prototype-first (D1)

Run **`/flow:prototype`**. It writes the design brief (§ "D1 design-brief template"), runs `/flow:review-brief` over it, builds and self-evaluates an HTML prototype, presents it with the click-to-pin annotation layer, and captures approval as a checkable record. Iterative and cheap: **no ship pipeline, no evals, no doc synthesis**. Iteration is the point.

**Moving the gate here gives the human MORE to go on, not less.** A prototype is strictly more information than a written plan: you can look at the thing, click it, and judge it directly, instead of reading a description and imagining the result. That is the whole point — the complaint this answers is *"the messages I come to are too long and I don't really read them and I just end up approving anyway"*, and an approval that wasn't read launders an unreviewed decision as a reviewed one. So control at the gate goes **up**. Nothing is traded away for it.

After approval the technical plan is written **against a design that survived contact**, and gets **no second human gate** — the human already gated, on better evidence than a plan would have given them. It is machine-reviewed by `/flow:review-brief` + **`/flow:audit-coverage` in source mode** (shipped v1.47.0, #159 — point it at the approved prototype's source and it reads the code nothing else at this step reads). **Run that source-mode pass 2–3 times and union the findings** — measured at **+18pp** (union of 4 runs reaches **100%** of the documented gaps against an 82% single-run mean), and it is safe precisely *because* the reviewer's precision is unblemished: unioning independent runs can only add true positives. This is the cheapest recall available at this gate, and it is the one place the measurement supports it — diff-mode union measured **+0pp**, so `/flow:review`'s coverage lens stays a single pass.

Phase 3 — auto-writing the technical plan and machine-gating it — is **not built**.

**A note on the second of those, which is about a different axis entirely.** `/flow:audit-coverage` answers *"did the implementation declare everything it built?"* — not *"did the human see the design?"* The second question is what this step just improved; the first is unchanged by it, and the limitation below is pre-existing and orthogonal. It is not the price of moving the gate.

> **What this reviewer catches, measured.** Eight runs where the real answer was known and the reviewer could actually see the code: it found **10 of 10**, **5 of 10**, **2 of 5**, and — on #159, once the doc slot below let it read the file at all — **2 of 5** and **1 of 5**, then **2 of 5**, **3 of 5** and **3 of 5** once its prose was also judged as behaviour. So: **treat a flag as reliable; do not treat silence as evidence nothing was missed.** Recall is known-weak and is being worked on.
>
> **Two passes beat one, but they do not beat the ceiling.** Runs over byte-identical evidence find **disjoint** gaps, so **where you can afford it, run two passes and union them** — on #159 the union reaches **3 of 5** where a single pass can reach 2. But the union has sat at 3 of 5 across five runs and two prompt revisions, and the latest three all miss the *same* two gaps: more passes will not find them. Union when a pass is cheap; do not read a stable union as completeness.
>
> **On false positives, with one caveat.** Across the first five runs it never reported a gap that was not real. In the three later runs, two independently flagged the same behaviour that the gap key does not carry — and on review that behaviour *is* uncovered in the subtle way: the nearest declared criterion names the right input and asserts it is refused, while the code refuses only after the hazard has already fired, so a test written to that criterion passes without exercising it. Counted as neither a hit nor a false positive here, and recorded because it is the first flag in this series that needed adjudicating at all.

**Separately, and larger: it does not read `.md` unless you tell it to.** A `.md` path never matches `sourceFilePatterns` in the first place, so prose is outside the behaviour diff by construction — right on a repo where `.md` is documentation, a **blind spot** on one that ships prompts. Measured on the PR that first surfaced this: **4 of 63 changed files** reached the reviewer, and the excluded set included `prototype/SKILL.md`, the main deployed artifact.

**The fix is a config slot, and it is opt-in.** Set `flow.config.json.behaviorBearingDocPatterns` to an ERE matching the prose that is *deployed surface* in your repo — flow's own value is `(^|/)(skills|agents|rules)/.*\.md$` — and those files are unioned back into the behaviour diff after the source filter runs. **The default is empty, and a run with it empty says so — within one honest limit.** It prints `[audit-coverage] WEAKENED · DOC-BLIND` naming every changed file that matches flow's **built-in guess** (`skills/`, `agents/`, `rules/`) and was not read, and it prints that guess so you can paste it into the slot. **If your deployed prose lives anywhere else — `prompts/`, which is this slot's own second documented example, or `.mdx`, or a `templates/` dir — nothing will mention it.** Measured: a changed `prompts/system.md` with the slot unset produces zero warnings of any kind. So the line converts a silent blind spot into a stated one *for the three directory names the guess knows*, and everywhere else silence still is not coverage. Leaving the slot unset is a legitimate choice; not knowing it was unset is not.

**Selecting the prose was only half of it: the reviewer had to be told.** With the slot set, the block now prints `[audit-coverage] DOC-SURFACE` naming every doc-shaped file it selected and saying the project declared it — and the reviewer's instructions carry an exemption keyed on that line, in both stages. Without it the evidence arrived and the instructions still said to ignore it ("test/doc changes are **not** behaviors"), so the gate paid for the bytes and suppressed the finding. **Absent that line the suppression stands**, which is what keeps an ordinary README or comment edit from reading as a behaviour change.

**That exemption is also what made the suppression-vs-judgment question answerable, and it had not been.** (What follows is a paired *specificity* spot-check on one case, not a precision rate — precision needs more than one positive case to compute, and the arms are asymmetric: 3 runs negative, 2 positive.) The earlier claim — a wording-only change to a `skills/*/SKILL.md` returns `No issues flagged.` — was true but carried no information: the doc suppression fired before any judgment happened, so the silence was the carve-out answering rather than the reviewer. Measured now, over a paired diff differing in exactly one thing (wording-only vs. the same file plus one added rule), rendered under the tier most biased toward flagging: **wording-only → zero findings in 3 of 3 runs; one added rule → flagged in 2 of 2**, each naming the hunks and why every declared criterion fails to cover it. Two of the three clean runs returned the verdict verbatim; the third returned no findings but phrased them as an "empty enumeration" disagreement, which is a known open gap in this reviewer's schema rather than a finding.

**#159 is how both halves were measured.** It returned "no issues" over five real gaps that all lived in a `.md` — a result that measured the *filter*, not the judgment, which is why **no prompt change could have moved it**. With the slot set, the same reconstruction scores the 2-of-5 and 1-of-5 in the series above. So it has moved out of the filter column and into the judgment one, where the remaining misses are ordinary weak recall and are worked on as such.

And there is a structural reason silence is weak evidence: **under-declaration is generated by the loop itself.** Behaviour added during `/simplify` and review fixes lands *after* the Spec-walk was written, and is exactly the behaviour no criterion covers — coverage runs after those stages, so it sees the new behaviour and compares it against a plan that predates it. A plan written after gate 1 and then improved during execution accumulates the same shape of gap.

The backstop is unchanged and unrelated to this PR: `/flow:audit-coverage` against a real diff at `/flow:ship` Step 2. A gap is caught **late, not never**.

**The one guarantee here that is not judgment** is `gate-execute` asserting a plan *exists* before Execute (§ 3). That is mechanical and deterministic, and it is why the assertion was pulled forward out of Phase 3 rather than shipped a release behind the path that needs it.

**Proportionality is a first-class constraint.** A brief plus three review passes plus a prototype costs more than a small change is worth, so a brief declaring `Mode: tiny` **collapses** the phase: Clarify + brief, no review passes, no prototype, and the pre-execution gate stays at plan approval. In a brief, `Mode` scopes *this phase only* and is **not inherited by the technical plan**, which declares its own; `Mode: tiny` there means *"this surface doesn't earn a prototype"*, and relaxes nothing on the classic path.

### Classic

Write the plan in the branch's feature record. The plan **must include**:

#### Before activating a queued item — check for concurrent work

If this plan **activates a queued roadmap/plan item** (as opposed to net-new work), first confirm no sibling workspace already picked it up. A full activation pass — plan draft + `/flow:critique-plan` run + a human gate attempt — built for an item another worktree is already carrying wastes both the reviewer runs and the human's gate attention. One sweep at activation start is enough — **lead with remote state, not the local worktree table**: on a cloud host (one isolated clone per workspace, not a linked worktree of a shared repo), `git worktree list` always shows only itself, which is byte-identical to "no concurrent work" whether or not it's true (the FB-0010 silent-skip shape — this sweep was fixed after that exact failure went unnoticed on cloud hosts). Remote-tracking branches and open PRs carry the real signal on every host:

```sh
git fetch --quiet origin                                 # refresh remote-tracking refs before reading them
git branch -r --sort=-committerdate | head                # recently-touched remote branches — works identically local or cloud
gh pr list --state open --json number,title,headRefName || echo "gh unavailable — PR check skipped, rely on branch evidence only"
git worktree list                                         # LOCAL-ONLY supplement: sibling worktrees in THIS clone; an empty/self-only result is NOT evidence of no concurrent work — see the note above
```

If any hit matches the item you're about to activate, coordinate or pick a different item rather than opening a duplicate. If `gh` fails or isn't available, say so explicitly rather than silently treating it as "no open PRs" — the branch evidence alone is a weaker signal, and a reader needs to know the PR check didn't run.

#### Required fields

- **Mode** — one of `feature` (default, full loop), `spike` (exploratory), `tiny` (1–3 line fix).
- **Goal** — 1–3 sentences in user terms.
- **Scope (in)** / **Scope (out)** — what's deliberately not happening.
- **Spec-walk checkboxes** — every numbered/bulleted requirement from the spec or user request becomes a checkbox. For each: name the user-perceptible behavior, and decide what test or verification step pins it. Test-first for spec contracts. If you find yourself implementing from memory, walk back to the source.
- **Confidence verdict per load-bearing assumption** — see § "Confidence gates" below.
- **Risks** — failure modes, files at risk, tradeoffs being made. An open question goes under the record's own `## Open questions`, where it keeps code from merging itself until somebody answers it.
- **Files touched** — anticipated paths.
- **Visual-walk** *(UI changes only — gated on `flow.config.json.uiSurface` AND the diff actually touching UI; N/A under tiny and non-visual spikes, but a **visual/interaction spike** should declare one so `/flow:verify-build` §5a captures frames + renders the walkthrough — see § "Spike mode")* — declared visual/UX acceptance criteria, parallel to Spec-walk: each a checkable assertion naming a user-perceptible visual state and how it's checked. Cover static state, token/motion, AND interaction/a11y, not just the happy-path look (e.g. "empty/loading/error state renders correctly"; "primary button uses the accent token, not a hardcoded hex"; "enter motion ≤ 200ms"; "opening the dialog moves focus into it and Esc closes it"; "the submit control shows a loading state and is disabled while the request is in flight"), written against the design-language doc (`flow.config.json.designLanguagePath`). These are the **declared visual criteria** the agent dials in against at Step 8/9 and the human signs off on at the merge gate. Declaration only today — mechanical verification is a later link in the Deliverable-quality roadmap track.

#### After drafting, run `/flow:critique-plan`

**Run on EVERY plan — including docs-only ones.** The dogfood lesson from md-manager PR 4 (`dev-docs/feedback/` FB-0008 + FB-0033-style cross-repo discipline): skips compound. A docs-only PR's missing `/critique-plan` step is what surfaced the stale-base BLOCKER class. Diff-size is not a legitimate skip reason.

The plan-critic reviews the plan against the user's request and the reference docs (`flow.config.json.referenceGlob`, default `core-docs/*.md`), returning either `APPROVED` or a `CRITIQUE SUMMARY` with BLOCKER / REDIRECT / FOLLOW-UP findings.

- **BLOCKER** — fix in-plan before showing it to the user.
- **REDIRECT** — surface to the user as part of the approval conversation.
- **FOLLOW-UP** — capture in the plan under review, do not block.

`/flow:critique-plan` is advisory; the workflow's actual enforcement is the human gate below.

#### Human gate (classic path)

**User approves, redirects, or asks for revision. Claude does not start executing until the plan is approved.**

The critic informs the user's decision; it does not replace the human gate. **LOW-confidence plans cannot proceed until the assumption is settled, by work the agent does and writes down, or by the user's explicit answer when only they can settle it** — see § "Confidence gates".

## 3. Execute

**On the D1 prototype-first path, assert a plan exists before writing any code:**

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py gate-execute --plan "$(python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path)"
```

Do not proceed on `ok: false`. It asserts that the record carries a **well-formed** `**Prototype approved:**` digest (a sha-shaped token plus a non-empty verbatim quote) and an active Spec-walk block — evidence of an approval, not cryptographic proof of one: the sha cannot be re-verified because the artifact it hashes lives in gitignored `.flow/`. It reads those markers **only from the header region above the active `**Spec-walk:**` heading**, so an older digest further down the same file cannot satisfy this PR's gate, and it refuses a digest whose recorded branch is not this one. It reads **committed state only** — the record's `**Pre-execution gate:**` declaration and `**Prototype approved:**` digest — so its verdict survives a lost workspace, and a `false` means either no approval digest or no active Spec-walk block: nothing approved, or nothing to build against. That is exactly FB-0080's condition, and this is the check that makes "no second human gate" defensible rather than conventional. On the classic path it returns `ok: true` immediately and costs nothing.

Implement the approved plan against the spec-walk checkboxes. During execution:

- **Check off each checkbox as the code that satisfies it lands** alongside the test/verification that pins it. If a requirement is silently dropped, that's a workflow violation.
- Stay in scope. New scope discovered mid-execution gets **surfaced**, not silently absorbed. Update the plan (with confidence verdict for the new assumption), get approval, then continue.
- Read the feedback doc and any project-specific design/domain doc before touching their respective surfaces.
- Read safety-critical files' recent git log before modifying them (project's safety rule typically lives at `.claude/rules/safety.md`).
- Use project design tokens, not hardcoded values, for any UI work.

## 4. Preflight

**Mechanical gates that MUST be green before /simplify runs.** Sub-second to seconds. Resolved via `flow.config.json.preflightCmd` (project-specific). The flow plugin does not bundle a preflight runner — projects wire their own typecheck/build/test/invariants into a script (`tools/preflight/check.mjs` is the common name) and reference it from the config. Per-stack starter scripts (web / swift / tauri-rust-ts) ship in the template directory (`template/stacks/`).

**Why preflight has its own step.** Without it, `/simplify` and `/flow:review` waste their judgment budget on mechanical issues a script catches in milliseconds. The preflight check fails fast, locally, before any reviewer-agent runs. If preflight is red, the loop pauses here.

**Failure-pattern memory** is the agent's running record of "things I've gotten wrong before." Memory entries (`~/.claude/projects/.../memory/feedback_*.md`) load automatically across sessions. They name patterns that aren't yet mechanically checkable. New entries are written at `/flow:ship` (see § "Continuous improvement"). Patterns that fire repeatedly graduate to preflight checks — that's the **promotion path** that keeps the loop closing.

**Consistency sweep** (FB-0010 discipline). If the diff changed a count, name, slot, version, or default path that's referenced elsewhere, grep the codebase for survivors of the OLD value before continuing. The diff is self-consistent by definition; fan-out contradictions live in unchanged files. `git grep -nE '<old-value>'` before `/simplify` catches this cheaply; the alternative is adversarial-review-pass-2 spotting the survivors in PR review. Same discipline applies to silent-skip patterns: every `2>/dev/null || true` / unset-var-fallback / `// empty` in shipped code should either log a `[WARN]` branch or fail-fast at the entrypoint — never flow into a downstream operation as-if-set.

## 5. Commit

Commit the implementation with a message explaining **why**, not what. Subject under 70 chars; body if the why takes more than a line. End with the co-author line your session gives you, such as:

```
Co-Authored-By: Claude <noreply@anthropic.com>
```

If safety-critical code changed, include `SAFETY` in the subject.

**Commit at every phase boundary that produced changes** (Execute, /simplify, /flow:review, /flow:ship). Deterministic rule, not judgment. Squash-merge on PR close keeps the default branch linear; intermediate commits live on the PR page indefinitely for review/recovery/blame.

## 6. /simplify (bundled with Claude Code)

**Run on EVERY diff — including docs-only ones.** Same cross-repo discipline as Step 2: skips compound. `/simplify` is cheap (single-pass cold-read); the cost of running it on a docs-only PR is seconds. The cost of NOT running it is the next PR re-discovering structural drift that one cold-read would have surfaced. Diff-size is not a legitimate skip reason.

Cold-read the changed code for **reuse, quality, and efficiency** and fix issues in-tree:

- Duplicated logic that could collapse into a helper.
- Functions doing two unrelated things; split them.
- Premature abstractions to delete (one caller, no second one coming).
- Dead code, unused imports, commented-out blocks.
- Mid-function early-returns hiding state machines that want their own function.
- Performance footguns matching known patterns (O(n²) where O(n) reads the same; useEffect deps misses that re-run heavy work).

**Why before the review.** If the review ran first, half its nits would be "this is overcomplicated." `/simplify` removes that class of finding, so the readers look for what is wrong.

Re-run **Preflight** before committing the simplify fixes. Refactors are exactly where mechanical gates earn their keep.

## 7. /flow:review

**Each concern is reviewed once, at the earliest point it can be seen.** Approach, edge cases, data shape, UX and design direction are read while the change is still a plan or a prototype (`/flow:review-brief`, step 2). This step reads what only the built change can show.

A script (`skills/review/lib/review.py pick`) reads the diff, the config and the record, and picks the lenses:

| Lens | Runs when | It asks |
|---|---|---|
| `tests` | code changed and `preflightCmd` is set | do the project's own checks pass |
| `correctness` | code or a prompt changed; not for a spike | what breaks |
| `security` | source changed | what can be abused or leaked |
| `accessibility` | UI markup changed | can everyone use it |
| `design` | people will see a difference, `Mode: tiny` included | do pictures of the build match the approved design, and what did the design never cover |
| `behavior` | source changed and the project can run | does it do what the plan says (`/flow:verify-build`) |
| `coverage` | the plan has "Done means" lines | was anything built that no line names |
| `plan match` | the plan has "Done means" lines | was every line built |
| any your profile adds | always | what your profile says |

Fresh readers run them side by side, each from a job file that names the exact commits and files. Then `review.py verdict` gives one answer:

- **Fix** — one fix is clearly right. Fix it now.
- **Ask** — only the person can settle it. **A change to the layout or the flow that nobody approved is always a question, with a picture. Claude never settles one quietly.** A small state the design skipped, built from existing patterns, gets a full design review here instead.
- **Nits** — at most five are shown.
- **Follow-ups** — into this PR's history entry under `### Follow-ups`, **never only in the PR body.** If one is small enough to do now without widening the change, do it.

**Nobody can skip a lens by saying so (FB-0062).** `pick` states the fact behind each one that isn't needed, and `verdict` works the list out again. A lens counts as run only when its report is about this code and names files in the diff; a "clean" with nothing to show for it is `unknown`, which is never a pass. "I checked it by hand" doesn't count either. After a fix, only the lenses whose files changed run again, on what changed. A rebase over other people's work makes nothing old.

When a finding is really a gap or a contradiction in the project's own rules, fix the project's docs, wherever its profile or config keeps them.

## 8. Present

Step 8 asks whether the work is ready to hand over. **When the record's deliverable is a pull request, a "no" is work to do, not a question for the person:** fix what is named, run it again, then run `/flow:ship`. Nobody has to say "ship it".

### What ready means

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" check --for merge
```

It reads the record and names what is missing: an unticked "Done means" line, a pass with no row or no evidence, a row older than the code, an open LOW assumption. `/flow:review` prints the build, verify and review rows; if they are missing, it hasn't run on this code. Three things to know:

- **"verify-build didn't fail" is not a pass.** If it was skipped, the `verify` row says `unknown`, or `not needed` with the reason, and `/flow:ship` says so in the PR (FB-0018).
- **An unanswered `this-iteration` question doesn't stop the work.** Take its recommended default, write that under Decisions, and name it when you hand over.
- **CI counts too, once there is a PR.** A failing check, a check still running and a status nobody could read all mean not ready.

**This step is the discovery boundary.** Behavioral *and visual* dialing-in happens HERE (steps 8–9), before the ship decision — running verify-build to know it would PASS, observing the app, iterating on visual gaps. `/flow:ship` only *confirms* (re-runs verify-build as a regression check); it must not be where you first find out whether the thing works or looks right. **Step 8 is never a gate, on either path — but the reason differs, and the difference is the point.**

This doc used to argue that visual sign-off must fold into the merge gate *"not a third gate."* That objection was right about the count and wrong about the remedy: the answer to "where does the human look at the pixels?" is **replacement, not exception**. D1 moves the pre-execution gate from plan-text to a prototype for UI work, so on that path the human's authoritative *look* has already happened — at gate 1, before anything was built, on the cheap artifact. Step 8 remains agent dial-in, and merge remains gate 2. Still two gates.

- **Classic path:** the agent dials in visual quality against the plan's declared visual criteria — its **`Visual-walk`** block (§ 2 "Required fields") — pre-PR; the *authoritative* human visual sign-off happens at the merge gate via the PR preview (`/flow:ship` runs the project's dev-server or preview skill if one exists).
- **Prototype-first path:** the authoritative look happened at gate 1. Step 8 confirms the build matches the approved prototype; it does not re-open the design question.

Either way, if the agent's visual confidence is low that's a `[decision-required]` finding → draft PR + manifest, same routing as any unresolvable blocker. "Dialed in before ship" = the agent's best pass pre-PR. **Two gates, both paths — what changes is which artifact the human looked at, not how many times they were asked.**

**Operator discipline — no self-certifying visual work from ad-hoc screenshots (FB-0066).** An implementing agent may **NOT** claim a UI change "verified" from screenshots it took and read *itself* during Execute. Ad-hoc Execute screenshots (the platform screenshot MCP fired inline while iterating) are for iterating — never for sign-off. The failure they invite is concrete: an implementer glancing at its own output pattern-matches "looks like the app" and waves through an obvious defect the frame plainly shows (a broken safe-area background, a seam, clipped text). A **visually-significant** change must route through `/flow:verify-build` §5a — a11y-gated capture → **fresh-context** judge → the fixed **frame-integrity checklist** (`lib/frame-integrity-checklist.md`) — before "verified" is claimed; that path removes the conflict of interest and forces a per-edge/per-corner description before any verdict. This extends the existing MANDATORY-capture gate's spirit: zero captured frames ⇒ `Unknown` (not PASS); **implementer-eyeballed frames ⇒ not a verdict at all.** Verify-build §5a is the only path to a visual verdict.

### The only things that stop the work

The five entries on the loop page (`skills/flow/SKILL.md` § 5). For any other doubt, take the option you would recommend, write the decision and the reason in the record, and keep going.

**When the deliverable is a pull request, invoke `/flow:ship` (Step 10).** Its own mechanical gates (a stale base, preflight, the review) are the safety net: a regression or an unresolved finding opens a **draft PR + manifest**, never a merge-ready PR.

**When you do stop,** ask one question that one word can answer, with your recommendation and confidence, and put it in the record's `Next` line. Add what was found, fixed and deferred, a preview if there is something to look at, and the branch.

**Either way, the merge is the person's** (§ "11. STOP" has the one exception).

## 9. Iterate

User responds with feedback. Claude addresses it — code changes, doc updates, more review if scope changed materially. Each iteration is a normal request → clarify → plan → execute sub-loop. New scope = new plan (or amended plan with fresh confidence verdict).

## 10. /flow:ship

Claude comes here from Step 8 on its own when the record's deliverable is a pull request, or when the user types `/flow:ship`. `skills/ship/SKILL.md` has the steps, and one script, `skills/ship/lib/ship.py`, does the shell work. In order:

1. **Review** (§ 7) whatever hasn't been read yet, and fix what it lists. It is asked again right before draft or ready is decided, so a late fix nobody read counts as open.
2. **Lessons.** What the person corrected goes to `feedbackPath`; what the agent keeps getting wrong goes to memory (§ "Continuous improvement").
3. **Docs.** Every write is a new file (history, feedback, release note) or lines only this PR owns (its record, the spec lines it changed), so **two PRs opened from the same `main` can merge in either order**. The roadmap isn't touched: the history entry names the item it closes. A PR with no history entry, or no release note and no reason, doesn't ship.
4. **Commit, push, open the PR, wait for its checks,** and hand over one question.

**The user merges,** except what clears the bar, where they said flow may (§ "11. STOP").

### What the PR says

It is read on a phone, so it leads with the decision. `skills/ship/lib/pr-body.py` writes all of it:

1. **`## What you need to decide`**: one ask, or `Nothing, safe to merge.` when nothing is open, CI passes, and the review is clean or the person answered everything it found. The agent can't write those words itself. A draft lists what it needs instead, numbered.
2. **The picture**, when the change has one, linked to the full-size file.
3. **One folded block** with the rest. Its visible line is the verdict: `Review clean · CI green · docs-only`. Inside:
   - **`## Summary`**: what changed in plain words, then why.
   - **`## Test plan`**: rendered from what `/flow:verify-build` found, never written by hand. `[x]` only for a PASS from a fresh judge; `[~]` for one the implementer wrote; `[ ]` with the reason for anything else.
   - **`## Flow run`**: the record's own table of passes, then which copy of flow ran. A skipped pass names its reason.

### A draft PR is a last resort, not a deliverable (FB-0075)

A person who doesn't read diffs can't act on a draft that says "criterion 3 unresolved". So every open item gets a plain question with a fix drafted, and a class from a fixed table (`skills/ship/lib/manifest-triage.py`), never from judgment:

- **`ask`**: the person can answer now. The agent drafts the answer; the person approves it.
- **`blocked`**: needs an action outside this session, such as replacing a leaked key. Never waivable, with one exception: on a spike, the person can take a dependency nobody vetted, in their own quoted words.

Nothing halts before the PR, so an unattended run is never stuck. The hand-off leads with the first question, and each answer brings the next.

**A yes settles a finding, never a check.** A failing build, a check nobody ran, a machine that can't build the project, and CI that is red, running or unreadable all leave the PR a draft whatever anyone says. A person who accepts that risk marks it ready themselves. A yes counts for the exact finding it was given for, and stays in the PR under `## Waived at ship`.

**A ready PR never says it isn't.** The body and the draft state are written together and read back from GitHub, because a `gh` write can fail quietly. `/flow:doctor` checks it again for a PR somebody edited by hand. Never edit the body: run `/flow:ship` again.

### What the coverage and behavior lenses can't tell you

- **Coverage is judgment, not proof.** It names behavior in the diff that no "Done means" line covers. It hasn't been seen to report a gap that wasn't real, but it misses some, and running it twice on a diff found nothing more. Its output lists every behavior it considered, so you can check a clean result. Behavior added after the criteria were written is marked `POST-PLAN`, because no line can cover it yet.
- **It reads the files `sourceFilePatterns` matches, and prose that ships behavior such as a skill.** Other markdown never reaches it.
- **A vague criterion is its own finding.** "Rate limiting works correctly" would cover anything, so `/flow:verify-build` flags a line that names nothing to observe.
- **"This machine can't build it" is not "nothing to check".** On a Linux workspace for an iOS project the behavior lens is `unknown`, the PR is a draft, and only a run on a machine with the tools clears it. A host with some of the tools runs the check anyway: a failed build costs less than a check dropped in silence.
- **A visible change needs a walkthrough of this code and a picture to decide from** (a PNG of at least 1170×2532 for a phone or 2560×1800 for a desktop, beside the record). Without both, the PR is a draft.

### Never bypass `/flow:ship` with `gh pr create` directly (FB-0010 workflow-step sub-class)

It doesn't feel like a skip: the diff reaches GitHub, CI runs, a PR opens. What is missing is the review's verdict on this exact code, and the record of what was checked and what wasn't needed and why. Always go through `/flow:ship`, even for docs or when the PR feels ready. If it stops at pre-flight, fix the cause.

### Stacked PRs: when one PR depends on another (FB-0144)

**If PR B cannot be correct without PR A's unmerged changes, open B as a layer of a GitHub Stacked PR — based on A's branch, merged bottom-up — not as an independent PR on the default branch.** The independent form looks simpler and costs more: B's diff against the default branch silently contains all of A, every merge rewrites the next PR's diff, and the end state is a round of conflict-resolving merges whose only product is getting the PRs back to what a stack would have been from the start. Stack when there is a real content dependency; PRs that merely touch the same files but do not need each other's changes stay independent.

The tool is `gh stack`, a GitHub CLI extension (verified against the [github/gh-stack README](https://github.com/github/gh-stack); needs `gh` v2+ and Git 2.36+):

```sh
gh extension install github/gh-stack   # once
gh stack init <layer-1> <layer-2> …    # start a stack; trunk defaults to the default branch (--base to change)
gh stack add <next-layer>              # add a layer on top (run from the topmost branch)
gh stack link <pr-number> …            # join PRs that already exist into one Stack, bottom to top
gh stack submit                        # push every layer, create/update the PRs, link them as a Stack
gh stack rebase                        # cascade-rebase the layers; switches to --onto automatically once a layer has merged
gh stack sync                          # fetch, fast-forward trunk, cascade-rebase, push, refresh PR state (--prune drops merged branches)
```

How it composes with the loop:

- **Each layer still ships through `/flow:ship`** — never `gh pr create` (above). `gh stack submit` creates PRs itself, which is the same bypass, so let `/flow:ship` open each layer's PR with `--base <number of the PR below>` and use `gh stack link` to join them into one Stack. Use `submit` for what it does to PRs that already exist (push + re-link).
- **Merge bottom-up, and the human merges.** Flow never merges a stack; `gh stack merge` exists, and it is the human's command, not a step in this loop. After a layer merges, `gh stack sync` (or `gh stack rebase`) re-bases the rest — the `--onto` switch matters because a squash-merge makes the parent's commits unrecognizable to a plain rebase, which would replay them onto content that already has them.
- **Each layer's plan says it is a layer**: "layer K of N, based on `<parent-branch>`", with a "Files touched" list for that layer's own diff.
- **`/flow:retro` leaves a merged branch alone while an open PR is based on it**, and names the dependent; it does not retarget or delete under a child.

Known limit: `/flow:review` and `/flow:ship` both read `origin/<default-branch>..HEAD`, so a layer is reviewed together with the ones below it. Findings in lower layers belong to those layers' PRs.

### Why the PR opens here, not earlier

The PR is **deliberately the last artifact created**, not the first:

1. **Single-reviewer workflow.** The PR isn't a team-collaboration surface; it's "the work is done, please merge." Opening it mid-pipeline would create a half-done state nobody benefits from.
2. **Doc synthesis is load-bearing and has to be last.** The history/plan/spec/feedback docs only get written after every review has surfaced its findings. A PR opened before that would either lie about what's done or require repeated body edits. The canonical "what shipped" record lives in those committed docs — not the PR body — and that record has to exist before the PR opens.
3. **CI doesn't help earlier.** Local gates (Preflight) already cover what CI would tell us.

**When this calculus changes:** a second human reviewer joins, deploy previews land, or CI starts running checks the laptop can't. Until then, end-of-pipeline PR creation is correct.

### Lessons about flow itself

The feedback above improves **your project**. Some lessons are about the workflow: a reviewer that keeps getting something wrong, a gate that stops the wrong thing. `/flow:retro` asks for those once per run: "Anything about flow itself that should change?" In a project with a profile the lesson goes on the profile's page, under `## Adjustments`, and nothing leaves; flow follows those lines from then on. Everywhere else but in flow's own repo, and when any of the repo's remotes isn't covered by the profile, flow asks first. A yes to "in public" becomes one short pull request to flow, through `/flow:ship`, for flow's maintainer to merge or close. No answer is a no. Nothing is queued.

Flow is public and your project may not be, so the pull request is made in a fresh clone whose every push is checked for your project's names, paths and links, and refused if the check can't run (`scripts/sanitize_tokens.py`). The check reads names, not meaning: read the pull request before you share anything sensitive about a project nobody should know exists.

### Why doc updates centralize at /flow:ship

The temptation is to update the history doc as soon as a decision is made. **Resist it.** Mid-feature doc updates produce fragmentary slices that have to be reconciled later anyway. `/flow:ship` synthesizes the full change once, coherently. Two carve-outs:

- **Mechanical contract artifacts update inline** — e.g., a `component-manifest.json`, a `generation-log.md`, a `pattern-log.md`. They're not narrative; they're tracked state.
- **The feature record updates as you go** — whenever a step ends, a question opens or you decide something — so another agent can pick the work up.

## 11. STOP

`gh pr merge` is not a Claude action, whoever merges. One setting says who does, `whoMerges` in `flow.config.json`. Flow reviews the same way for all three; only the last step differs:

- **`person`**, also when nothing is set: you merge every pull request.
- **`repo`:** the repo's own process merges, such as company checks, a merge queue or required approvals. Flow opens the pull request, says what is left, and stops.
- **`flow`:** flow merges what clears its bar: documentation, and code in the folders you list. The rest comes to you with the one check it didn't pass and what clears it.

A profile says it for all its repos with one exact line, `- Merging: flow`, `- Merging: person` or `- Merging: repo`, and for one of them with `- Merging in owner/repo: person`. A repo's own `flow.config.json` wins over both. The profile has to be a file outside the repo. Any other wording means `person`.

**Or you say so.** Type `merge 12` as your whole message and flow's script merges #12, whatever it changes. Beside anything else it counts only as an answer in a list (`2. merge 12`), and the line has to be exactly that: "merge 12 later" doesn't count, and neither does "merge 12" with "but wait until 6 is in" below it. A list you paste counts as yours, so don't paste one you don't mean. Your next message takes it back, unless it is only merges, and so does Stop. Once GitHub is set to merge it, that is too late: flow says so and gives you the link, where you can still stop it. The pull request has to be ready and green, go onto the default branch, have no open review and no push since you typed it. The script writes your words on it. For a repo other than the one the chat was opened in, type `merge owner/repo#12`. This needs a chat that marks who sent each message, which today is Conductor. Anywhere else, use the link. With `repo`, flow doesn't merge even then.

**What clears the bar.** `/flow:ship` ends with `ship.py merge`. A script reads the committed diff, and the setting only as the default branch has it. For documentation and code alike, the review has to be clean, nothing waived, nothing open in the record, every check on that commit green, and no reviewer's answer open on GitHub. So where GitHub still asks for an approving review, a person merges.

Code needs three more things. The plan lists its assumptions, each on one line that starts with HIGH, or says "None.", and it passed its fresh read. A `tiny` plan has no such list, so for now it waits for you. The record has no open question. Outside that list a script finds a doubt or a question only by how people usually write one, so that part is best effort: the plan's fresh read is what to rely on. And one fresh reader, who gets only the plan's goal and the diff, says that a revert undoes the change and that it holds no taste call. That reader runs last, only when nothing else stops the merge, and its answer is for that one commit. It can send a pull request to you and can't approve one. It took about 34,000 tokens on a small change and 80,000 on one of 550 lines.

**Code merges itself only in the folders you list,** with `"codeMergesIn": ["src/**"]` in `flow.config.json`, or in a profile's merge line: `- Merging: flow, code in src, lib`. No list means no code does. A new folder, a skill or an agent waits until you add it. Leave out any folder with something that runs by itself, such as a hook's script or a deploy: a script can't find all of those for you.

What waits for a person inside those folders too: `sensitivePaths`, `behaviorBearingDocPatterns` (but for a skill's or an agent's page), rules, commands and prompts, pages that tests read (folders such as `evals/`, `fixtures/`, `tests/` and `testdata/`), a test that loses or changes a line it had, a lock file or a `requirements.txt`, a license, `CODEOWNERS`, dot files and dot folders, links, and what flow can see loads itself into a session (`CLAUDE.md`, `AGENTS.md`, a page they import, the scripts in a plugin's `hooks/`). New lines in a test merge with the code. Flow knows a test by a word in its name or a folder's, such as `test`, `spec` or `evals`, so list one named otherwise in `sensitivePaths`. A page outside those folders is documentation, also in `spec/` or `e2e/`; list it there if a test reads it. If something else loads a page, such as a session hook, or a skill sends agents to one outside its folder, list it in `behaviorBearingDocPatterns`. You are told once: "Merged without you: #7." The pull request keeps the label `merged-by-flow`, because GitHub shows the merge as yours.

**After you merge, run `/flow:retro [<PR#> …]`,** or ask for a retro in words. With no numbers it takes every PR merged since the last one. It confirms each merge (a queued PR is "not yet", not a failure), saves what your merge comments taught, deletes the merged branches it safely can, and says whether the workspace is safe to archive.

**Docs need no pass after a merge.** Each PR carries its own record, history entry and release note. A roadmap item is done when a merged history entry says `**Closes:** <item title>`; nobody edits the roadmap for it, so open PRs don't collide there.

---

## Spike mode

A **spike** is a time-boxed exploratory PR whose goal is to *answer a question*, not to ship a feature. What it delivers is the answer, in a history entry. The code is usually thrown away, or it gates a follow-up "real" PR. In the plan:

```
**Mode:** spike
**Research question:** <the specific question this PR answers>
**Disposability:** <what happens to the code: deleted, kept behind a flag, gates next PR>
```

**It runs the same loop, with less of it.** Read only the docs the question needs. Plan the question and a minimal approach. Build the smallest thing that answers it. Preflight stays. `/simplify` goes, and so does the review's read for bugs: hunting them in throwaway code is theater. `/flow:ship` reads the mode from the record (`skills/ship/SKILL.md` § Spikes).

**Disposable excuses nothing else (FB-0100).** The commit stays: a key hardcoded to move fast is in git history after the code is gone. The pattern stays: a flaw in a prototype somebody approved comes back in the real PR. So the security, accessibility and design lenses run whenever the diff calls for them, and coverage and plan match run when the plan has "Done means" lines.

**What is open stops a spike.** It has no list to carry it, so the person decides, and their words go in the history entry.

**Nobody gets a spike by leaving something out.** Only a plan that says so once and plainly is one. A missing plan is the opposite case, production code without a plan: `/flow:verify-build` derives criteria from the diff, judges them in full, and the PR stays a draft until somebody declares them or accepts the gap. A docs-only diff has nothing a build can show, so it owes nothing.

**A visual spike still declares a `Visual-walk` block.** `/flow:verify-build` §5a captures the states it names and renders the walkthrough, and that walkthrough is what a visual spike hands back. Don't drive the simulator by hand instead.

**Spotting a feature in disguise.** The title starts with `spike:`, the PR has the `spike` label, and its body answers the question with proceed, pivot or abandon. If it reads like a feature PR, redirect or close it. If you notice it while building, stop and rewrite the plan as `mode: feature`.

---

## Confidence gates

Every plan must declare confidence per load-bearing assumption. The trigger for "load-bearing": **would I plan a different feature if this assumption flipped?**

### Three levels

| Level | Meaning | Effect on the loop |
|---|---|---|
| **HIGH** | The assumption is well-supported by docs, prior decisions, or unambiguous user direction. Proceed normally. | Plan can be approved; Execute proceeds on user OK. |
| **MEDIUM** | Reasonable assumption but a different choice was defensible. The plan works either way; the specific solution might not. | Plan can be approved; the work goes ahead on the recommended option, the record says so, and the PR lists the ones that turned out to matter. |
| **LOW** | A load-bearing assumption could flip the entire approach. Examples: ambiguous user intent, unresolved spec, conflicting prior decisions, unknown user preference on a one-way-door choice. | **Automatic gate. The plan cannot proceed.** First do what needs nobody: read the code, look it up, measure it, try it. If that settles it, write down what you found and raise the rating. If only the user can settle it, ask them in step 2 and wait for an explicit answer (it then becomes HIGH or MEDIUM). `/flow:critique-plan` should treat LOW-confidence plans as REDIRECT findings; this gate is the actual enforcement. |

### How to write a confidence verdict

In the plan, for each load-bearing assumption:

```
- **HIGH** · <what you're assuming, and what supports the rating>. If it flips: <what would change>
```

Keep each on one line: with `whoMerges: flow`, one that runs on to a second line waits for you.

If "If it flips" answers "the entire approach," confidence is automatically LOW.

---

## Continuous improvement

The workflow has three compounding layers of feedback, each with its own home and its own bar. **The layers form a strict precedence hierarchy** — user feedback wins ties against agent memory; preflight wins ties against both because it's mechanically verifiable.

| Layer | Home | Captures | Bar to write |
|---|---|---|---|
| **User feedback** | `flow.config.json.feedbackPath` (default `core-docs/feedback.md`; one dated file per entry) | "The user wants X" — preferences, scoping calls, corrections | A future session would benefit from the rule |
| **Agent self-feedback** | `~/.claude/projects/.../memory/feedback_<name>.md` (cross-session memory) | "I tend to do X wrong; watch for it" — recurring failure patterns | Source-diversity bar (see below) + not yet mechanically checkable |
| **Preflight check** (project-resident) | `flow.config.json.preflightCmd` (typically `tools/preflight/check.mjs`) | Mechanically verifiable patterns promoted from memory | The rule can be expressed as a deterministic check + user approved promotion |

The three layers are a **promotion pipeline**: user feedback shapes what gets built, agent memory shapes how it gets built, and patterns that fire repeatedly graduate from agent memory into preflight checks. Each promotion takes work off the next session's plate.

### Why agent memory needs guardrails

The risk: agent writes a memory entry → next session reads it → agent is primed to "find" the same pattern → confirmation reinforces the entry → memory shapes review behavior → next memory entry written from the shaped behavior. The compounding direction is the same as the model-collapse failure mode in synthetic-data training. The mechanism is different (prompt-level bias amplification, not weight-level drift) and the consequences are smaller (no gradient updates; user-in-loop on every PR; bounded corpus), but the direction is real.

The bigger novel risk is **process ossification**: memory entries accumulate as load-bearing rules, no one prunes them, the corpus becomes a thicket of half-true patterns the agent feels obligated to honor. Same failure mode as human-team coding standards; memory makes it worse because the entries feel authoritative when context-injected.

The guardrails below are designed to make the asymmetry favor compounding rather than degradation.

### Agent self-feedback (memory)

Captured at `/flow:ship`. **All of these apply.**

1. **Source-diversity bar** — evidence from at least **2 of 3** sources: recurrence in time, two reviewers, or one review + user-feedback rule. Single-source findings don't earn an entry.
2. **Mechanical-check beats memory** — if a preflight rule could catch it deterministically, write the preflight rule (or file as follow-up). Memory is for judgment-level patterns that resist mechanization.
3. **User feedback wins ties** — if memory contradicts a feedback rule, user feedback wins. Memory entry gets revised or archived.
4. **Consolidate before adding** — apply, broaden or replace an entry that already exists. Add one only when none covers it. `/flow:retro` proposes what to prune, and the person approves every deletion.

### Promotion path: memory → preflight (user-gated)

When a memory entry's "Fire log" reaches 2+ entries, the pattern is recurring despite the memory being there — that's the promotion signal. **Promotion is not automatic.** `/flow:ship` surfaces the candidate to the user as a follow-up in the history entry ("Promote memory entry X to preflight check Y"). The user approves the promotion explicitly because preflight rules are permanent and shape every future PR — a bad rule catches false positives forever.

### Workflow infrastructure is living

If a `/flow:review` or `/flow:ship` finding suggests a missing rule, write the rule. If a debate happened during a feature and one option won, log the decision. If a step becomes friction without value, prune it. If a missed pattern would have been caught by a tighter checklist, tighten it.

**The cost of evolving the framework is one PR; the cost of running on a stale framework is every PR after.** Treat infrastructure changes with the same rigor as feature work, but don't hesitate to propose them.

---

## D1 design-brief template

`dev-docs/handoffs/d1-prototype-first-gate.md` (FB-0081) moves a UI change's first human gate from the plan to a prototype. **`/flow:prototype` produces the brief** — it writes it to `.flow/prototypes/<branch>/brief.md` at Step 2 of the loop, then hands that path to `/flow:review-brief`. You can still write one by hand and review it directly; the skill is what makes it part of the loop.

A design brief is **short enough to read in about 20 seconds** — one or two short sentences for each of its six fields. If one runs long, tighten it; it isn't worth stopping a gate over.

**The header declares the trigger's two inputs**, above the six content fields — the same shape a plan already uses for `Mode`:

```markdown
**Mode:** feature · **Surface:** visual
```

- **`Mode`** — `feature` | `spike` | `tiny`. In a brief this scopes **the pre-prototype phase only** and is **not inherited** by the technical plan, which declares its own. `Mode: tiny` here means *"this surface does not earn a prototype"* — a copy change, a spacing or token correction, a single-state tweak — and collapses the phase to Clarify + brief with the gate staying at plan approval. It relaxes **no** classic-path consequence of `tiny`.
- **`Surface`** — `visual` | `non-visual`. `role: designer` implies `visual` when absent. Declared rather than inferred on purpose: before anything is built there is no diff, so nothing can be measured, and a per-run judgment would be an un-pinnable input deciding where a human gate sits.

The six fields, in order:

1. **Problem** — what's actually wrong or missing, in the user's terms, not the literal request's terms if they differ.
2. **Whose moment** — who experiences this, and when.
3. **Constraints** — the real limits (technical, time, platform) that shape what's possible.
4. **Intended scope** — what this brief commits to building.
5. **Deliberately excluded** — what's out, named explicitly (this is the field that would have caught FB-0080 — an accepted-but-unwritten item silently dropping out of scope).
6. **Where this pushes past the literal request** — if anywhere; empty is a valid, honest answer.

`/flow:review-brief` reviews an artifact against these fields implicitly (through its readers); it does not enforce that all six are present as a mechanical gate. `/flow:prototype` invokes it with the brief's path as an argument at Step 4 of its own sequence.

## Running several workspaces from one seat (the orchestrator suite)

Optional, and only worth it above roughly three independent workstreams. Below that the relay just adds distance between you and the call.

**The shape.** One workspace is the *orchestrator seat*; it spawns and directs the others, each of which runs the normal loop. You work from the seat. **The two gates do not move** — this does not add a third. What changes is *who holds each gate*, as a function of the decision's properties: low-stakes reversible work stops costing your attention, while high-stakes, irreversible or taste-laden work still requires it.

**The four skills, all agent-invocable.** `/flow:orchestrate` boots a seat — or, asked for "status" rather than a boot, prints a derived digest of where things stand and skips the boot-only steps. `/flow:spawn` dispatches one worker. `/flow:handoff` rotates the seat. `/flow:gate` classifies a decision and formats what escalates. They wrap the checklists; the judgment stays the agent's, and they compose the rest of the loop rather than reimplementing it.

**Host mechanics live in `dispatchBackend`** — five command templates you supply (`listWorkers`, `createWorker`, `sendMessage`, `workerStatus`, `selfSession`), so no host's CLI appears anywhere in the plugin. Placeholders are a closed set: `{name}`, `{messageFile}`, `{session}` — and every one is supplied by a real call site, so a template cannot pass setup validation and then fail at dispatch. **There is no `{message}`** — a brief or a status line is agent-composed prose that routinely contains backticks, so message bodies travel as a *path*, never as a shell argument. A missing verb never silently no-ops: the skill prints a loud `⚠️` and names the manual step you must do instead.

**One agent cannot run a skill inside another workspace.** The mechanism is *instruct, not remote-invoke*: `/flow:spawn` creates workspace B, and B's first message tells B to run a named skill, which B invokes in its own process. That is why these ship in the plugin (so B has them) and are agent-invocable (so B can run them unattended) — and why the brief has B **assert the skill actually resolves** before relying on it, since B runs its *installed* plugin, which may lag the branch that added the skill.

**The plan gate delegates on four axes** — stakes (does the diff touch `sensitivePaths`?), reversibility, confidence, taste. All four green and the seat may approve; any one red, or any axis left *undeclared*, goes to you. A plan with a prototype attached is always yours: the prototype is the high-taste artifact.

**The merge gate stays yours,** except what clears the bar, where you said flow may merge it (§ "11. STOP"). `/flow:gate merge` says which this is, from the setting and the diff.

**Five rules govern anything the seat says to you**, because the seat's product is your attention and a verbose one recreates the cost it exists to remove:

1. Decide inside the green quadrant; escalate only what a red axis forces.
2. **Classify ships-or-paperwork first.** If the diff is identical either way and the question is where something gets written, it is the seat's call. Escalating it spends your attention on a null result.
3. One decision at a time, plus one line naming the other live threads — never a flat dump, never silence about parallel work.
4. Every escalation carries a recommendation, a confidence, and the justification. You should never have to ask for the confidence or the why.
5. The seat is your single decision surface **in both directions**: it collects the decision, you answer *there*, and it relays the answer back to the worker. You should never open N worker workspaces to keep N workstreams moving.

**Workers ping the seat; the seat does not poll.** Each brief tells its worker to report on completion, on a blocking question, and on a stall.

**Every such message opens with `[w:<short-name>] <STATUS>` on its own first line**, `<STATUS>` being exactly one of `GATE` · `DONE` · `BLOCKED` · `FYI` — never a fifth value — under the fixed mapping completion → `DONE` · blocking question → `BLOCKED` · stall → `BLOCKED` (same next action; the body carries the distinction) · parked at a plan gate → `GATE` · no action needed → `FYI`. Short-names must be unique across live workers — two workers on one label defeats the convention. The sender comes first so the line survives truncation to one row on a phone, and the bracket keeps the opener greppable in a transcript.

**One content rule, because the channel itself drops messages.** Report a localhost or loopback health check in **plain text, never inside a code span** — the message channel's firewall silently drops a message carrying a loopback URL in backticks, and the identical text without them delivers. The send reports success and nothing arrives, so the loss is invisible from the sending end — a delivery failure wearing the costume of a formatting nit.

**Known gaps.** *Nothing mechanically enforces the opener* — flow does not wrap worker messages, so it is an obligation carried in the brief and no check observes a worker's actual output; a seat that drops it fails silently and only you notice. And *a rate-limited worker has no turn in which to ping at all*, so its status is indistinguishable from "waiting at a gate". For the second, `/flow:orchestrate` also sweeps *silent* workers by last-activity timestamp rather than status. Do not mistake the ping protocol for coverage.

**The seat is disposable, and that is the point.** It holds no state that isn't recoverable from git hosting, the backend, or already delivered to you — so rotating it loses nothing. Rotate early and often rather than treating it as a vessel you are afraid to leave. `/flow:handoff` enforces the one step that has actually failed in practice: any artifact that exists *only* in the outgoing sandbox is committed or handed to you before the seat goes away, and the brief is mechanically rejected if it names a path the successor cannot reach.

## Skills cheat sheet

Listed in loop order. **Invocation:** HUMAN (you type it; carries `disable-model-invocation: true` — no flow skill does today) / BOTH (typed, or called by another skill — `/flow:ship`, `/flow:retro` — or a phrase-trigger on a diff).

| Skill | What it does | When | Invocation | Source |
|---|---|---|---|---|
| `/flow:flow` | The feature loop on one page: deliverables, the feature record, passes, the five stops | Any request to design, plan, build or continue something | BOTH | flow |
| `/flow:workflow-help` | Print the loop + resolved config | Reference / onboarding | BOTH | flow |
| `/flow:doctor` | Setup PASS/FAIL/WARN punch-list | After bootstrap / when something feels off | BOTH | flow |
| `/flow:critique-plan` | Critique plan vs. core-docs (scope drift / spec violation / internal incoherence) | At the plan gate within a driven loop (never cold-start); also typeable | BOTH | flow |
| `/flow:audit-plan` | Audit plan for unverified assumptions and unverified recall | At the plan gate, complementary to `/flow:critique-plan` (never cold-start); also typeable | BOTH | flow |
| `/flow:prototype` | D1 prototype phase + **human gate 1**: brief → `/flow:review-brief` → HTML prototype → two-lens self-check → present with the annotation layer → capture approval. No ship pipeline, no evals, no doc synthesis | Step 2, when the change is UI-surface and `Mode` is not `tiny`/`spike` | BOTH | flow |
| `/flow:review-brief` | One review pass over a queued document: one extraction fanned to seven readers (evidence, scope, approach, UX, design, experience, push-further), one triaged verdict; `decision-required` → answerable question list | Step 2 of the prototype-first path (called by `/flow:prototype`) **and Arm C of the machine gate** (called by `/flow:autoplan`); also typeable | BOTH | flow |
| `/flow:autoplan` | D1 Phase 3 — writes the technical plan against the approved prototype, then gates it by machine on three arms (quality / completeness / conformance). GREEN only when every arm RAN; anything unresolved pauses and escalates | After human gate 1 on the prototype-first path (called by `/flow:prototype` § 10) | BOTH | flow |
| `/simplify` | Cold-read changed code for reuse, clarity, efficiency; fix in-tree | After commit, before `/flow:review` | — | bundled (Claude Code) |
| `/flow:review` | The one review of a finished change: a script picks the lenses from the diff, fresh readers run them, one verdict. A lens with no report for this code is never clean | After `/simplify`; again inside `/flow:ship` if the code changed; also on its own ("security review", "accessibility review") | BOTH | flow |
| `/flow:audit-completion` | Audit "done / fixed / ready" claims for false-verification proxies | At the present gate within a driven loop (never cold-start); also typeable | BOTH | flow |
| `/flow:ship` | `/flow:review` on unread code + doc updates + commit + push + PR (merges what clears its bar where the owner allows it) | Once the build is done and the record's deliverable is a PR | BOTH | flow |
| `/flow:verify-build` | Plan-driven behavioral verification: extract criteria from `**Spec-walk:**` checkboxes, adversarial transform, judge bundled `/verify`'s observations per dimension. The review's behavior lens; anything but PASS stays open | `/flow:review` (Step 7), and again if the code changed; also standalone mid-iterate | BOTH | flow |
| `/flow:audit-coverage` | Coverage auditor: flags behavior changes no declared `**Spec-walk:**` criterion covers (under-declaration). A gap → draft manifest (decision-required). Best-effort LLM judgment; runs all platforms; self-skips on doc/test/refactor-only diffs or no Spec-walk. **Two inputs, one judgment:** no argument → the workspace diff; `<path>` → an approved prototype's source tree (pre-execution, no diff yet). An unreadable named path is `SOURCE-UNRESOLVED`, never a skip | Step 8/9 readiness + `/flow:ship` Step 2; also standalone, incl. source mode after a prototype approval | BOTH | flow |
| `/flow:orchestrate` | Boot/re-boot an orchestrator seat: re-derive live workers, sweep open branches + PRs, silent-worker sweep by last-activity, re-address the ping channel, load the gate policy. **Also a digest-only path** for "where do things stand" — re-runs the derivation, prints one phone-sized table, stores nothing, skips the two boot-only steps | Start of any seat; mandatory first action for a successor. Digest path: any time you want current state without a boot | BOTH | flow |
| `/flow:spawn` | Dispatch one worker: admission control, `model · effort · why` routing (floored for `sensitivePaths`), the brief, the workspace. Instructs B's first action as a named skill | Per dispatch | BOTH | flow |
| `/flow:handoff` | Orchestrator succession: flush durable currency, externalize sandbox-local artifacts, hand over a mechanically-checked brief, archive-safety verdict | Per seat rotation — cheap and frequent by design | BOTH | flow |
| `/flow:gate` | Four-axis plan-gate + merge-gate classification, ships-or-paperwork pre-check, escalation formatting with a return address. **Classifies only**: `/flow:ship` acts on its merge answer | Per gate decision | BOTH | flow |
| `/flow:retro` | The "merged — safe to archive?" close-out for **one PR or a group** (no argument = everything merged since the last retro): queue-safe merge confirm → merge-gate feedback into agent memory → per-PR branch cleanup (remote tip must equal the merged head; other worktrees skipped; squash-merged locals reported, never force-deleted) → one archive-safety verdict listing every PR → one question about flow itself. Never merges | After **you** merge PRs (Step 11) — typed, or run by the agent when you ask for a retro / report a merge. Its §2 gate refuses anything unmerged; never mid-loop | BOTH | flow |
| project's `/link` (or equivalent) | Start the dev server, return URL | Whenever you need a live preview | — | project-specific (not flow) |

---

## Project config slots (narrative; full JSON Schema at `plugins/flow/schema/flow.config.schema.json`)

`flow.config.json` lives at your project repo root. All slots are optional; flow ships sensible defaults but never silently no-ops on an unset slot that would change behavior — see the loud-warning pattern in `/flow:ship`.

| Slot | Default | Used by |
|---|---|---|
| `role` | unset → classic plan gate | **`/flow:prototype`** (D1's pre-execution-gate trigger: `designer` implies `Surface: visual` when a brief omits it) |
| `defaultBranch` | falls back to `git symbolic-ref refs/remotes/origin/HEAD`, then literal `main` | `/flow:review` and `/flow:ship` (what the branch is compared with, PR base) |
| `typecheckCmd` | unset → loud warning, never silent | `/flow:ship` (post-fix re-check) |
| `preflightCmd` | unset → consumer must wire (project-shaped); typical convention `node tools/preflight/check.mjs` | preflight step 4 |
| `historyPath` | `core-docs/history.md` (schema default) — **a directory is preferred**: `core-docs/history/` (consumers) / `dev-docs/history/` (flow's own repo), one file per entry | `/flow:ship` step 5 |
| `planPath` | `core-docs/plan.md` (consumers) / `dev-docs/plan.md` (flow's own repo) | names the folder of feature records: `<planPath without .md>/<branch>.md`, resolved by `skills/flow/lib/record.py` for every skill that reads the plan |
| `roadmapPath` | `core-docs/roadmap.md` (consumers) / `dev-docs/roadmap.md` (flow's own repo) | `/flow:orchestrate` |
| `specPath` | `core-docs/spec.md` (consumers) / `dev-docs/spec.md` (flow's own repo) | clarify, `/flow:ship` step 5 |
| `feedbackPath` | `core-docs/feedback.md` (schema default) — **a directory is preferred**: `core-docs/feedback/` (consumers) / `dev-docs/feedback/` (flow's own repo), one file per entry | clarify, `/flow:ship` step 4 |
| `changelogPath` | `CHANGELOG.md` (schema default) — **a directory is preferred**: `changelog/`, one file per release note | `/flow:ship` step 5 |
| `ciWaitSeconds` | `600` | `/flow:ship` step 7: how long it waits for GitHub's checks, and `ship.py merge` for the merge queue. `0` doesn't wait for them to finish; ship still gives GitHub a moment to show them. Running out of time is not a pass |
| `whoMerges` | the profile's `Merging:` line, else `person` | `/flow:ship` step 8: `flow` merges what clears its bar, `person` leaves every merge to you, `repo` leaves it to the repo's own process (§ "11. STOP") |
| `codeMergesIn` | none, so no code merges itself | `/flow:ship` step 8, with `whoMerges: flow`: patterns for the files where code that clears the bar may merge itself |
| `referenceGlob` | `core-docs/*.md` | `/flow:critique-plan` preprocessor |
| `verifyEnabled` | `true` | `/flow:verify-build` skip-path (project-wide opt-out) |
| `verifyFindingsPath` | `.flow/verify-findings.json` | written by `/flow:verify-build`, read by `/flow:review` and `/flow:ship` |
| `verifyBudgetCalls` | `60` | `/flow:verify-build` step 5 (tool-call cap before forced Unknown) |

**With no `flow.config.json`, flow looks for a profile**: one page the user keeps outside the repo, found through a small skill named `flow-profile-<name>` in their own `~/.claude/skills/` whose `match:` fits the repo's `origin` remote. Four lines are fixed (`format`, `match`, `docs`, `commit`) and the rest is prose: steps, guides, extra passes, gates, and who merges. A page that doesn't say who merges means flow doesn't. With neither a config nor a profile, flow asks where docs go and writes nothing. An optional `keep:` line (`plans`, `plans and history` or `plans and feedback`) skips the rest; a doc it leaves out is reported as "not kept by this profile", and no gate asks for it. Lines under `## Adjustments` are what you changed about flow there, and they win over flow's own pages, except on the approvals. `/flow:doctor setup` drafts the page from what you already use and checks it; `lib/profile.py` does the lookup. `/flow:ship` and the feature record follow the page too.

Why two defaults: flow's *own* dev-tracking lives at `dev-docs/` (so `core-docs/` stays free as the name consumer-template scaffolding ships at). Consumer projects typically use `core-docs/`. The defaults bake that distinction in.

**`role` (`designer` | `engineer`, unset by default).** Declares the human's role on the project so flow skills can decide what to escalate and how much technical detail to surface — the same change is a technical detail to an engineer and a decision to a designer. It is persistent, project-scoped config: set it once in `flow.config.json` and every future session reads it, rather than re-declaring it per conversation; it does not belong in `CLAUDE.md` because skills read config slots deterministically via `jq`, not by parsing prose. **`/flow:prototype` reads this slot** (D1 Phase 2): `designer` implies `Surface: visual` when a brief omits the declaration, so a designer's UI work routes to prototype approval without re-declaring it every time; `engineer`/unset ⇒ the classic plan gate unless a brief declares `Surface: visual` explicitly. **`uiSurface: false` vetoes regardless of `role`** — a project with no UI surface has nothing to prototype — and that override is *reported as suppressed* rather than silently dropped, so a config contradiction surfaces. `/flow:doctor` Check 2.11 reports the resolved value and whether the prototype-first path is live.

**`/flow:verify-build` prerequisite:** `/flow:verify-build` wraps bundled `/verify`, which in turn invokes bundled `/run`. `/run` works best with a per-project launch recipe scaffolded by Anthropic's bundled `/run-skill-generator` at `.claude/skills/run-<name>/`. Without that recipe, heuristic launch may fail on projects with env files, databases, multi-step builds, or non-standard scheme/package selection (Anthropic's docs explicitly call out this limitation). After installing flow, run `/run-skill-generator` once per project; `/flow:doctor` Check 2.1 surfaces the gap if you skip it.

---

## Skill arguments: the prose rule

**A slash-command argument must never appear inside a shell block in a `SKILL.md`.** Not quoted,
not in a heredoc, not in a comment. If you are writing a skill that takes an argument, this
section is the contract.

### Why

Claude Code does not pass `$ARGUMENTS` to a shell as a variable. It **substitutes the text
into the whole skill body before anything parses it** — prose, fenced blocks and `` !` `` spans
alike, via a flat `replaceAll`. The only escaper applied neutralises bang-command syntax; it does
**no shell escaping**. Claude Code says so itself, in the refusal it prints when asked to import a
Gemini command: *"Gemini shell-escapes `{{args}}` inside `!{…}`, Claude Code's `$ARGUMENTS`
substitution doesn't, so importing would let typed arguments inject shell commands."*

So by the time a shell sees the text, the argument **is already code**:

- **Quoting does not help.** `"$ARGUMENTS"` still admits `$(…)`, a backtick, and a closing
  `"`. It *does* contain `;` and newlines, which is what makes a partial mitigation look like a
  working one.
- **No delimiter helps.** A heredoc terminator is a fixed literal in a world-readable file, so it
  can appear on line 2 of the payload. Flow shipped exactly that and it was defeated — and the
  guard then printed a clean-looking refusal *after* the command had run, so the run read green.
- **A `` !` `` block executes at render time**, before any tool call, so there is no interactive
  permission prompt standing between the payload and the shell.

The same pass substitutes **`$0`–`$9`** and `$ARGUMENTS[n]`. That makes every shell
positional and every awk field reference in a skill body a placeholder too: `$0` maps to the first
argument token, so `awk 'index($0,H)'` in a skill body is rewritten the moment the skill is
invoked with any argument at all.

### The rule

1. The placeholder appears **exactly once**, in **prose**, under a `## Argument` heading. Every
   other mention **inside a skill body** — including in a comment, and including prose
   explaining this rule — is spelled `\$ARGUMENTS`: **exactly one backslash.**

   One backslash, and no more, and this is not a style point. The host's escape arm is
   `(?<!\\)\\\$`, which consumes a `\$` only when that backslash is not itself
   preceded by one — so `\\$ARGUMENTS` (two backslashes) fails the lookbehind, the escape
   never fires, and the placeholder is **LIVE**. Two backslashes is not "more escaped"; it
   is unescaped. Measured, with a canary, against this repo's own matcher.

   This file needs no escaping at all, and deliberately uses none: `docs/workflow.md` is a
   document, not a skill body, so nothing substitutes it. The escape is for `SKILL.md`.
2. Render-time `` !` `` blocks run **argument-less**. They do only what render-time can do:
   transcript extraction, config resolution.
3. The argument reaches a program only through a channel no interpreter parses. Two tiers, chosen
   by what the skill's agent can actually do:

   | Tier | Mechanism | Use when | In flow |
   |---|---|---|---|
   | **1 — Read** | The agent uses its own `Read` (and `Grep`) on the path | `context: fork` skills whose agent has no `Bash`/`Write` | `/flow:audit-plan`, `/flow:critique-plan` |
   | **2 — Write-then-path** | The model writes the raw value to a **stamped** scratch path with `Write`; the block reads that path | The skill's own `allowed-tools` lists **both `Write` and `Bash`** — check the frontmatter, don't infer it from "main-thread" | `/flow:review-brief`, `/flow:audit-coverage` |

   Tier 2 is FB-0108's `--finding-file` channel: the bytes travel file → `open()` → `str` and never
   occupy a shell word. On the Python side, take the value with a `--…-from PATH` flag that
   **refuses** a multi-line value rather than taking line 1 — a path has no second line, so a
   second line is a caller bug or an injection attempt, and truncating hides it.
4. A genuine shell positional is spelled **`${1}`**; a genuine awk field is spelled **`$(0)`**.
   These are not interchangeable — awk has no brace form and `${0}` is a **syntax error**, so the
   brace fix silently breaks awk while looking right. Prefer both over `\\$1`-style escaping: the
   host only processes that escape when it substitutes at all, so an escaped positional survives
   literally into the no-argument case.

### What closes it

`plugins/flow/evals/run_arg_safety_evals.py`, CI-wired. It lints every shipped `SKILL.md` for
placeholders in an executable context, and — because a lint that can only say "clean" is not a
measurement — it first reproduces the RCE against the **unfixed** form with a filesystem canary
and aborts if that does not fire. Every negative is paired with a positive that the skill still
accepts and still acts on its argument, so deleting the feature turns the harness red, not green.

## Anti-patterns

- **Implementing without an approved plan.** Even if the change feels small, write the plan; it takes 60 seconds and prevents 60 minutes of rework.
- **Approving a LOW-confidence plan.** The gate exists because the assumption is load-bearing. Resolve it, don't bypass it.
- **Smuggling features through spike mode.** If the deliverable is a feature, not an answer, it's a feature PR.
- **Updating the history or feedback doc mid-feature.** Let `/flow:ship` synthesize at the end.
- **Putting follow-ups only in the PR body.** They get lost when the PR merges. This PR's history entry is canonical.
- **Merging by hand.** The user merges.
- **Skipping Preflight before /simplify.** `/simplify` is judgment work; preflight is mechanical. Don't waste the former on the latter.
- **Asking 12 questions in step 1 (Clarify).** Ask only what you can't settle, one at a time, and write the rest down as assumptions with a confidence.
- **Wrapping a bundled Claude Code skill in a `/flow:` namespace.** `/simplify`, `/batch`, `/debug`, `/loop`, `/claude-api` are native. Use them as-is.
- **Blanket find-replace during a rebase renumber.** When a rebase forces renumbering a contract value (feedback id, version, slot count), never global-replace across the tree — the branch also holds upstream's lines carrying the same token, and the sweep rewrites the *other* PR's shipped identifiers. Scope every sweep to lines absent from the upstream version of the file (`git diff origin/<base> -- <file>` first).
- **Resolving a reverse-chronological append-only doc by keeping conflict markers.** A single-file changelog, feedback or history doc prepends, so a marker resolution silently drops one side's entry (or merges two bodies under one heading). Rebuild the file as the upstream copy plus your one new entry at the top, then assert no base line went missing (`git diff origin/<base> -- <doc>` should show only additions).
