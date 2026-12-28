# Flow

A Claude Code plugin that runs every coding task through one loop: clarify, plan, build, review, ship. You approve the plan and you merge the PR. Everything in between runs without you.

It exists to catch the mistakes that are cheap to fix early and expensive to fix late: plans that drift from the request, "done" claims that were never verified, code that ships without review. Each one gets a checkpoint.

Install once and every project on your machine can use it.

> In a hurry? [How Flow works](docs/how-it-works.md) is the one-minute version.

## The loop

The workflow is a progression of skills held together by two human gates — one before anything is built, one before anything ships. The skills (indented `↳`) fire in order on their own; the plain rows are the steps they attach to — including the two gates, which are the whole point and are not skills. Once you approve the plan, everything runs to the open PR without you.

| Step | What it does |
|---|---|
| **Clarify & plan** | Claude reads your source-of-truth docs, asks only what it can't settle itself, one question at a time, and writes a plan: a checkbox per requirement, a confidence rating per assumption. |
| ↳ `/flow:prototype` | **UI work only.** Rather than approve a *description* of a look, you get an HTML prototype with click-to-pin comments. **Replaces** gate 1 below — it does not add one. Small changes skip it. |
| ↳ `/flow:review-brief` | Reviews that brief *before* anything is built — assumptions, scope drift, and whether the ambition is high enough — and returns questions you can answer, not a document to read. The same pass runs again later, over the technical plan, from `/flow:autoplan`. |
| ↳ `/flow:critique-plan` | Checks the plan for scope drift, spec violations, and internal incoherence against your request and reference docs. A deterministic pinning lint also flags any Spec-walk checkbox that names no test or verification artifact. Reads this branch's feature record; pass a path to review another document. |
| ↳ `/flow:audit-plan` | Checks the plan for unverified assumptions and recall ("we ruled this out" with no fresh read). Takes the same optional plan-file path argument. |
| **Gate 1 · you approve the plan — or the prototype** | Nothing is built until you do. On UI work the thing you approve is the **prototype**, and the technical plan is written afterward against the design you signed off. Exactly one gate here either way. A low-confidence assumption stops the plan: the agent settles it if it can and writes down how, and asks you when only you can. |
| **Execute** | Claude builds against the checkboxes, runs preflight (typecheck / build / test), and commits per phase. Pauses only if preflight is red. |
| ↳ `/simplify` | Cold-reads the diff for duplication, dead code, and footguns; fixes in place. *(Built into Claude Code.)* |
| ↳ `/flow:review` | The one review of the finished change. A script picks what to check from the diff — tests, bugs, security, accessibility, design, behavior, coverage, plan match, and anything your profile adds — and fresh readers run it side by side. A check with nothing to show for it never counts as passed. A layout or flow change nobody approved comes to you as a question with a picture. |
| **Present** | Claude confirms the work is genuinely done, fixes what isn't, and goes on to ship. It stops only for the [five reasons on the loop page](plugins/flow/skills/flow/SKILL.md). Your feedback loops back through the sequence. |
| ↳ `/flow:audit-completion` | Vets "done / fixed / ready" claims for false-verification — a passing build is not a verified behavior. |
| ↳ `/flow:ship` | Opens the PR after a final pass; updates the project docs; commits and pushes. Reviews anything that changed since the last review first. Two of the review's checks can also run alone: |
| ↳ `/flow:verify-build` | Runs the built artifact, adversarially tested against the plan's criteria. A failure keeps the PR a draft with a `🚫 NOT READY TO MERGE` manifest — and it is the one blocker you cannot waive to ready. On a visually-significant change, captured frames are required — zero frames is `Unknown`, never a pass. |
| ↳ `/flow:audit-coverage` | Flags changed behavior no criterion covers — the gap between "what was tested" and "what changed." Pass a path (`/flow:audit-coverage <prototype>`) to run the same check over an approved prototype's source before any diff exists. If your repo ships **prose as deployed surface** (prompts, skill files, agent definitions), set `behaviorBearingDocPatterns` — a `.md` path never matches `sourceFilePatterns`, so those files are outside the behaviour diff by default, and a run says so rather than passing quietly. |
| **Gate 2 · you merge the PR** | Claude never runs `gh pr merge`. If you want, flow merges the pull requests that clear its bar, documentation and code: set `whoMerges` to `flow`, and list the folders where code may merge in `codeMergesIn`. A script checks the bar, a fresh reader looks for what a script can't see, and anything in doubt comes to you. |

So the autonomous path narrows to two touchpoints: **approve the plan (or the prototype) → merge the PR.** The skills fire on their own once the loop is running; `/flow:flow <what you want>` starts it for certain — see [automation boundaries](docs/automation-boundaries.md) for exactly what runs on its own.

## What the reviewers catch

The two review agents are deliberately narrow — they flag with specific evidence or stay silent. "No issues" is a valid result.

**Auditor** — unverified claims:

| Category | Fires on |
|---|---|
| Unverified diagnosis | A confident root-cause claim acted on with no investigation behind it |
| Unverified completion | "Done / fixed" backed only by a build or typecheck passing |
| Unverified assumption | A load-bearing plan premise that's in neither the request nor the session |
| Unverified recall | "We tried X" / "ruled this out" with no fresh read of the named file |

**Plan-critic** — plan integrity:

| Category | Fires on |
|---|---|
| Scope drift | A plan element outside the request, or a requested one that's missing |
| Spec violation | A step that contradicts a reference doc or an earlier decision |
| Internal incoherence | Steps that contradict each other, or success criteria that don't map to the goal |

Each runs as a Claude Code subagent. Full prompts: [`auditor.md`](plugins/flow/agents/auditor.md), [`plan-critic.md`](plugins/flow/agents/plan-critic.md).

## The feedback loop

When a reviewer is wrong, say so in plain language — "finding 2 is a false positive, the spec rule doesn't apply here." If the fix belongs in flow and not in your project, `/flow:retro` asks one question after you merge: "Anything about flow itself that should change?" If the project has a profile, the lesson goes on that page and flow follows it from there. Otherwise flow asks before anything goes public. On your yes it opens one short pull request to flow, with every push checked so nothing names your project.

Three layers compound across sessions: user corrections shape *what* gets built, agent memory shapes *how*, and patterns that recur graduate into mechanical preflight checks. Each promotion takes work off the next session's plate. A new lesson first sharpens a rule that already exists. The retro proposes what to prune, and nothing is promoted or deleted without your yes.

## Setup

```sh
# 1. Install (once per machine, inside a Claude Code session):
/plugin marketplace add by-dev-tools/flow
/plugin install flow@flow

# 2. Bootstrap a project (from its root):
bash /path/to/flow-checkout/template/base/bootstrap.sh --stack web   # or swift | tauri-rust-ts

# 3. Fill the {{PLACEHOLDER}}s in CLAUDE.md / README.md / .claude/rules/safety.md, then verify:
/flow:doctor

# 4. Say what you want back: a prototype, a plan, or a finished PR.
/flow:flow add search to the task list
```

**At work, or anywhere flow's files don't belong in the repo:** skip steps 2 and 3 and run `/flow:doctor setup`. You keep one page (a file, or a page in your team's doc system) that says where docs go, what may be committed, who merges, and which review, testing and PR guides to follow. Flow finds it from the repo's remote, and writes nothing in the repo. Setup asks for whatever you use today (guides, a design system, notes), fits it into the page, fills the rest with flow's defaults, checks that every link and skill on it works, and shows you one summary to approve. You can keep plans without history or feedback.

`/flow:doctor` runs a PASS / WARN / FAIL / SKIP / UNCHECKED punch-list and ends in a `[READY]` verdict carrying an inline `(N unchecked)` count, with a fix command for anything it flags. `[UNCHECKED]` means the check could not see rather than that it found nothing, and each such line names what would make it checkable. `/flow:workflow-help` prints the loop and your resolved config — the onboarding front door.

Adoption guides: [new project](docs/bootstrap.md) · [existing project](docs/migration.md) · [your first PR](docs/first-pr.md) · [upgrading](docs/upgrade.md).

### Also in this marketplace: deep-dives

[deep-dives](https://github.com/by-dev-tools/deep-dives) is a separate plugin for **interactive design sessions**: Claude facilitates and sketches, and you make every call. It's the opposite of flow's automation, and it's meant for incubating ideas rather than shipping code, so it doesn't need flow or a `flow.config.json`. Install it with `/plugin install deep-dives@flow`. Flow's push-further lens points to it when a question about how an interaction should feel needs a person's hands, not a reviewer's verdict.

## Under the hood

- **2 review agents** (`auditor`, `plan-critic`) + **5 plan-stage lenses** (engineer, UX, design-engineer, experience, push-further), all sent out together by `/flow:review-brief` before anything is built. The finished change is read by `/flow:review`, whose lenses are job files rather than agents.
- **3 rule-skills** Claude loads by judgment from their descriptions — workflow discipline, plan requirements, doc format. Model-invoked, not path-activated: a plugin cannot ship `.claude/rules/*.md`, so these raise the floor rather than acting as a gate.
- **A 32-slot `flow.config.json`** ([schema](plugins/flow/schema/flow.config.schema.json)) so every doc path, command, and branch name is configurable, never hardcoded.
- **A template directory** (`template/`) with per-stack overlays for web, Swift, and Tauri/Rust/TS — the scaffolding `bootstrap.sh` copies in.
- **No runtime dependencies.** Python stdlib for preprocessing; Markdown for everything else. No API calls — the plugin delegates to Claude Code subagents.

The canonical reference — every step with its rationale, gate semantics, spike/tiny modes, and config defaults — is [`plugins/flow/docs/workflow.md`](plugins/flow/docs/workflow.md).

## Auxiliary skills

| Skill | When |
|---|---|
| `/flow:flow` | Ask for what you want: a prototype, a plan, a build from your design, or a finished PR. The loop starts where your input stops, keeps one record per branch, and any agent can continue it |
| `/flow:workflow-help` | "What's the workflow?" — prints the loop + your config |
| `/flow:doctor` | After bootstrap, or when something feels off |
| `/flow:retro` | After you merge — "anything left, or safe to archive?" Takes one PR, a list (`/flow:retro 151 153 154`), or nothing (everything merged since the last retro) and closes the group out in one run: confirms each merge (queue-safe), captures your merge-gate feedback, cleans up each branch, gives one safe-to-archive verdict, and asks whether anything about flow itself should change. Type it, or just ask for a retro |
| `/flow:review-brief` | One review pass over a queued document — a design brief before a prototype (D1 Phase 1), or a technical plan before Execute (D1 Phase 3): one extraction fanned to seven readers (evidence, scope, approach, UX, design, experience, push-further), one triaged verdict. The caller names the artifact and the next step. Wired into the loop at both points |
| `/flow:autoplan` | D1 Phase 3 — after prototype approval, writes the technical plan against the approved prototype and gates it by **machine**: criterion quality (deterministic), completeness (coverage union, never passes on silence), conformance + experience. Clean proceeds to Execute; anything unresolved pauses and escalates an answerable question. Prototype-first path only |
| `/flow:orchestrate` | Boot an orchestrator seat that drives several worker workspaces: re-derive who's live, sweep open branches and PRs, find workers that have gone *silent*, re-address the ping channel, load the gate policy. Ask it for **status** instead of a boot and it prints a derived, phone-sized digest of where everything stands — stored nowhere, so it can't go stale |
| `/flow:spawn` | Dispatch one worker — admission control, model/effort routing with the reason logged, the brief, and the workspace |
| `/flow:handoff` | Rotate the orchestrator seat: flush what's durable, rescue anything that only exists in this sandbox, hand over a brief that's been checked for dead references |
| `/flow:gate` | "Can I approve this, or does a human have to?" Classifies the decision on four axes and formats what escalates |

## Boundaries & limitations

What runs automatically vs. what needs a keystroke, the soft-enforcement seams, and the honest list of known gaps: [automation boundaries](docs/automation-boundaries.md). Per-version detail: [`changelog/`](changelog/) — one file per release note.

## License

MIT — see [LICENSE](LICENSE).
