# CLAUDE.md -- Flow

## What This Is

A Claude Code plugin distributing the **managed-autonomy workflow**: an 11-step loop with two load-bearing human gates (one pre-execution gate — plan approval, or **prototype** approval on D1's prototype-first path for UI work — and merge), a third automatic gate on LOW-confidence assumptions, and a feedback pipeline that compounds quality across sessions. Bundled into the same plugin are the skeptical reviewers (`auditor`, `plan-critic`) that audit sessions for unverified claims and critique plans for scope/spec/coherence misalignment — they're used together with the workflow skills 100% of the time, so separation only adds install friction.

**Core thesis:** the most expensive errors in a session compound when (a) plans aren't critiqued before approval, (b) claims aren't audited before trust, and (c) the loop has no mechanical gates between intent and ship. Flow's contribution is a packaged loop + a passive skeptical layer, both project-agnostic, that any repo can adopt in ~10 minutes from the template directory (`template/`).

**Lineage:** this repo was previously published as `byamron/llm-auditor` (marketplace) hosting the `assumption-auditor` plugin. Renamed in place to `by-dev-tools/flow` on 2026-05-23; restructured into the Anthropic marketplace + plugin shape in v1.0.0 (PR 1 of the flow extraction umbrella). Pre-v1.0.0 content is recoverable via `git checkout pre-flow-plugin`.

## Repository Layout -- Read This First

This repo contains **three distinct surfaces**. Don't confuse them.

### 1. Marketplace + plugin artifacts (what ships to users)

These files are published when the plugin is installed.

| Path | Purpose |
|------|---------|
| `.claude-plugin/marketplace.json` | Marketplace declaration: `flow` (this repo) plus `deep-dives`, a sibling plugin whose source is [`by-dev-tools/deep-dives`](https://github.com/by-dev-tools/deep-dives). Interactive design sessions, deliberately NOT bundled into flow: they are used in incubation repos that do not run flow (FB-0145). Neither manifest declares a `version`: the commit is the version, and `run_plugin_desc_evals.py` fails if one comes back |
| `plugins/flow/.claude-plugin/plugin.json` | Plugin manifest |
| `plugins/flow/agents/auditor.md` | Auditor subagent system prompt |
| `plugins/flow/agents/plan-critic.md` | Plan-critic subagent system prompt |
| `plugins/flow/agents/skip-auditor.md` | Skip-legitimacy auditor subagent system prompt (FB-0062) |
| `plugins/flow/skills/audit-plan/SKILL.md` | `/flow:audit-plan` slash command |
| `plugins/flow/skills/audit-completion/SKILL.md` | `/flow:audit-completion` slash command |
| `plugins/flow/skills/critique-plan/SKILL.md` | `/flow:critique-plan` slash command |
| `plugins/flow/skills/log-disagreement/SKILL.md` | Auto-invoked disagreement-capture skill |
| `plugins/flow/skills/contribute/SKILL.md` | `/flow:contribute` — drains the lesson-harvest queue + disagreement store into a draft PR back to flow (FB-0059) |
| `plugins/flow/skills/audit-skips/SKILL.md` | `/flow:audit-skips` — skip-legitimacy audit at `/flow:ship` Step 2a **and `/flow:ship-spike` Step 2a**; deterministic engine in `lib/skip-audit-checks.py` (FB-0062) |
| `plugins/flow/skills/audit-coverage/lib/change-inventory.py` | Deterministic hunk inventory + plan-relation tiers (`POST-PLAN` / `SAME-COMMIT` / `pre-plan` / `PLAN-PREDATES-BRANCH`) that `/flow:audit-coverage`'s Stage 1 must account for (FB-0115) |
| `plugins/flow/skills/audit-coverage/lib/evidence-budget.py` | Max-min fair-share allocation of the evidence cap — `head -c` over a concatenation made files late in `sort -u` order entirely invisible; this one names every file it cut (CV1) |
| `plugins/flow/skills/verify-build/lib/visual-significance.py` | Shared visual-significance predicate, reused by verify-build + ship (FB-0062) |
| `plugins/flow/skills/ship/lib/plugin-provenance.py` | Which copy of flow actually ran this pipeline: four labelled `## Flow run` rows, reused by ship/ship-spike (FB-0107). Identifies a copy by commit and compares by content, because the marketplace clone holds one commit |
| `plugins/flow/skills/ship/lib/artifact-handoff.py` | The PR-body hand-offs for flow's two visual artifacts, reused by ship/ship-spike/prototype: the honest line for an **uncommitted local** file (names where it can and cannot be opened; names **no client**, because which clients open a session-produced HTML file is unmeasured), and the `## Before / after` embed, which is a projection of the **commit** — inline images only for a confirmed-public repo (measured: unauthenticated raw fetch of a private blob = 404), `/blob/` links otherwise, and a stated reason when there is nothing committed to show (D7) |
| `plugins/flow/skills/ship/lib/pr-coherence.py` | Deterministic PR body↔draft coherence + read-back engine, reused by ship/doctor (FB-0067) |
| `plugins/flow/skills/ship/lib/ship-readiness.py` | What CI says about a PR, three-valued on purpose: **`pending` is not `passing`**, and "could not read" is neither. Used by ship/ship-spike. `gh pr checks`' exit code is deliberately NOT the instrument — measured, exit 1 means a failing check, *or* no checks reported, *or* no such PR (FB-0131/FB-0137). Whether the rest of the work is ready is `record.py check --for merge` |
| `plugins/flow/skills/ship/lib/md_safe.py` | The markdown-safety policy for text the pipeline pastes into a PR body but does not author — one definition, two readers (`render-test-plan.py`, `artifact-handoff.py`). They did not merely duplicate it: the second copy passed `<`, the HTML-comment opener, so one body carried two escaping policies |
| `plugins/flow/skills/ship/lib/manifest_contract.py` | Shared NOT-READY manifest markers — one definition for the emitter (manifest-triage) and the detector (pr-coherence) |
| `plugins/flow/skills/ship/lib/manifest-triage.py` | Deterministic draft-manifest triage: classifies each blocker auto/ask/blocked, renders the plain-language NOT-READY block + the Step 8 decision list (FB-0075) |
| `plugins/flow/skills/ship/lib/serve-preview.sh` | Sourced helper: stage one artifact into the shared `.flow/preview/` dir, serve it, and compose `<url>/<file>`, setting `PREVIEW_URL` **only** when every step succeeded. SOURCED, not executed — shell state does not cross Bash tool calls, so a URL produced in one call cannot be read in the next; sourcing puts the sequence in the caller's own fence by construction rather than by an instruction three skills must remember |
| `plugins/flow/skills/ship/lib/verify-pr-body.sh` | Sourced gh read-back helper: re-fetches a PR after any body/draft write + asserts it took (FB-0067) |
| `plugins/flow/skills/ship/lib/ci-gate.sh` | Sourced CI-status acquisition, shared by ship/ship-spike — the blocking `--watch` wait, the `ciWaitSeconds` read, and the settle re-read. SOURCED for the usual reason (shell state does not cross Bash calls), and it **writes no files**: an earlier cut staged the status through `.flow/` and paid for it with a mkdir, a self-ignore write and three CWE-59 unlinks defending a file nothing read. The two copies of this logic had already drifted inside the PR that introduced them, which is why acquisition is shared while the draft **policy** stays per-skill |
| `plugins/flow/skills/flow/SKILL.md` | `/flow:flow` — the loop on one page: deliverables and where to enter, the feature record and its row contract, the five things that stop the work |
| `plugins/flow/skills/flow/lib/record.py` | The one place that knows where a feature record is (`path`), whether it holds up (`check`, from a file or text), and which are in flight (`list`) |
| `plugins/flow/skills/ship/SKILL.md` | `/flow:ship` final-pass pipeline (Step 4c harvests flow-generalizable lessons) |
| `plugins/flow/skills/prototype/SKILL.md` | `/flow:prototype` — D1's prototype phase + **human gate 1**; the pre-execution gate MOVES here for UI work (FB-0081/FB-0113/FB-0114) |
| `plugins/flow/skills/prototype/lib/prototype-gate.py` | The D1 trigger, the §9.4 feasibility contract, gate-1 approval capture, and the "a plan always exists" assertion — one engine, committed-state-only where it matters |
| `plugins/flow/skills/autoplan/SKILL.md` | `/flow:autoplan` — D1 Phase 3: after gate 1, auto-writes the technical plan against the approved prototype and gates it by **machine** (FB-0125) |
| `plugins/flow/skills/autoplan/lib/gate.py` | The three-arm machine gate. GREEN requires every arm to have **run**; absence of findings is never by itself a pass |
| `plugins/flow/skills/orchestrate/SKILL.md` | `/flow:orchestrate` — boot/re-boot an orchestrator seat (FB-0110, §4.10), **plus §8's digest-only `status` path**: re-runs the derivation, prints one phone-sized table, stores nothing, skips the two boot-only steps (FB-0132) |
| `plugins/flow/skills/spawn/SKILL.md` | `/flow:spawn` — dispatch one worker; `model · effort · why` routing, floored for `sensitivePaths` |
| `plugins/flow/skills/handoff/SKILL.md` | `/flow:handoff` — orchestrator succession + archive safety (§4.9) |
| `plugins/flow/skills/spawn/lib/admission.py` | The cap of 3 workers, and the file-overlap check against open PRs. Refuses, or says "not verified" when it can't look |
| `plugins/flow/skills/gate/SKILL.md` | `/flow:gate` — four-axis plan/merge gate classification (§4.8). **Classifies only; never merges** |
| `plugins/flow/lib/sensitive_paths.py` | Shared stakes/routing-floor predicate — one definition, two readers (`gate-classify.py`, `/flow:spawn`) |
| `plugins/flow/lib/profile.py` | Finds the user's profile for a repo, says where its docs go, and checks the page for setup. `record.py` and `resolve-doc-slot.sh` both ask it when a repo has no `flow.config.json` |
| `plugins/flow/skills/doctor/setup.md` | The `/flow:doctor setup` conversation |
| `plugins/flow/lib/doc_patterns.py` | Which doc-shaped paths carry deployed **behaviour** — one definition, two readers (`/flow:audit-coverage`'s shell literal and `/flow:ship`'s rigor fingerprint). `sourceFilePatterns` matches no `.md` at all by design, so "is it source?" and "does it carry behaviour?" are different questions (CV1 follow-up) |
| `plugins/flow/lib/arg_placeholders.py` | Where the host substitutes a slash-command argument, and where that is safe — the host's own regexes transcribed, plus a faithful render emulation (FB-0116) |
| `plugins/flow/skills/gate/lib/gate-classify.py` | The §4.8 combination rule as a truth table; every undeclared axis escalates |
| `plugins/flow/lib/preview_backend.py` | `previewBackend` resolve/validate/render — the OPTIONAL host adapter that serves the gate-1 prototype and the merge-gate walkthrough at a URL. Three verbs, closed `{dir}`/`{port}` vocabulary, and deliberately **no `{url}`**: the URL is output, read from `publish`'s stdout, never something a template composes. Unset by default — and unset is correct, since the hand-off then names the local file (v1.59.0's behaviour, byte-identical). A workspace has ONE preview URL, so both artifacts are staged into one `.flow/preview/` dir rather than published on two ports |
| `plugins/flow/lib/dispatch_backend.py` | `dispatchBackend` resolve/validate/render — closed placeholder set, refuses rather than escapes |
| `plugins/flow/skills/handoff/lib/brief-check.py` | Succession-brief reachability check (§4.9), paired positive+negative |
| `plugins/flow/scripts/extract_session.py` | Session preprocessing for the reviewers (+ harvest dialogue helper) |
| `plugins/flow/scripts/bounding_logic.py` | User-message windowing |
| `plugins/flow/scripts/log_disagreement.py` | Writes pushback records to user-scope storage |
| `plugins/flow/scripts/contribution_store.py` | Lesson-contribution queue/dedup/confidence engine (FB-0059) |
| `plugins/flow/scripts/harvest_lesson.py` | Ship + ship-spike Step 4c harvest: pre-scan cost gate + enqueue + watermark (FB-0059) |
| `plugins/flow/scripts/sanitize_tokens.py` | Fail-closed scrub/scan of personal-project tokens before a contribution PR (FB-0059) |
| `plugins/flow/docs/workflow.md` | Canonical 11-step loop reference (long-form) |
| `plugins/flow/evals/` | Regression fixtures + harness for the reviewers |
| `plugins/flow/DISAGREE.md` | Free-form feedback log for the reviewer side |
| `README.md` | User-facing marketplace + install + use docs |
| `LICENSE` | MIT |

### 2. Plugin's own dev-tracking (not shipped)

Flow tracks its own development in `dev-docs/` (NOT `core-docs/` — that name is reserved for the consumer-project scaffolding in `template/base/core-docs/`).

| Path | Purpose |
|------|---------|
| `dev-docs/plan/` | Feature records, **one file per branch**: plan, approvals, results, decisions, next step. `record.py list` shows what is in flight. (`dev-docs/plan.md` is the archive) |
| `dev-docs/history/` | Per-PR decision log: what + why + tradeoffs + SHA. **One file per entry** (`YYYY-MM-DD-<slug>.md`); no rollup, no index |
| `dev-docs/feedback/` | Synthesized user corrections. **One file per entry** (`YYYY-MM-DD-<slug>.md`), cited by filename; entries up to `FB-0148` keep their names |
| `dev-docs/spec.md` | Plugin scope + features + categories (legacy: audit-only scope; broadening to full flow identity is a queued hygiene PR) |
| `dev-docs/workflow.md` | Flow-internal dev workflow (different from the consumer-facing `plugins/flow/docs/workflow.md`) |
| `dev-docs/README.md` | **Index of every dev-doc**, including `research/` + `handoffs/`. Add a new doc there in the same PR that creates it |
| `dev-docs/roadmap.md` | Now / Next / Later / § Exploration |
| `dev-docs/research/*.md` | Point-in-time findings; not maintained — check the `Status:` line |
| `dev-docs/handoffs/*.md` | Per-PR execution plans; check the Status banner before treating one as active |

### 3. Project-dev infrastructure (how we build the plugin; also not shipped)

These files help Claude sessions develop and maintain this repo. Not part of the plugin.

| Path | Purpose |
|------|---------|
| `CLAUDE.md` | This file -- always loaded |
| `.claude/agents/` | Project-dev agents (planner, domain, testing, docs) for building flow |
| `.claude/skills/` | Project-dev workflow (`/preship`, a standards review before shipping). PRs ship through the plugin's `/flow:ship` |
| `.claude/rules/` | Auto-loading scoped rules (safety, general, documentation) |
| `.claude/settings.json` | Hooks (secret blocking, contribution-queue nudge, flow-plugin currency) |
| `.claude/hooks/flow-plugin-currency.sh` | `SessionStart`: keeps this workspace's **installed** flow plugin current, so dogfooding is not reviewing an old release (FB-0107; ported from health-tracker#116). **Runs automatically — see `CONTRIBUTING.md`: checking out an untrusted branch here runs that branch's copy of this script** |
| `dev-docs/check-doc-deletions.py` | CI (`security` job): fails a PR that deletes a changelog, history or feedback file without a `Deletes: <path>` line in its body |
| `CONTRIBUTING.md` | Contributor-facing warning that `gh pr checkout` in this repo executes the branch, + the measurement behind that decision |
| `.context/` | Per-session scratch |
| `research/` (top level) | **Cross-project** exploratory notes, deliberately NOT under `dev-docs/`: each carries a scope note saying it is not part of the plugin. Four docs today — the ⭐ canonical `2026-08-23-flow-cloud-workflow-plan.md` (orchestrator design: §4.8 the seat's job, §4.9 succession, §4.10 the skill suite), the LIVING `orchestrator-field-manual.md` (operational residue — measurement traps + standing calls), and two point-in-time notes. **Both of the first two state parts of the worker→seat ping contract, so they are grep-derived sites in `evals/run_ping_label_evals.py`** |
| `tools/model-measure/` | Per-subagent token/model measurement harness reading Claude Code session transcripts (roadmap item M, FB-0083/FB-0089) -- dev tooling, no shipped `/flow:*` skill invokes it |
| `tools/coverage-recall/` | Recall measurement for `/flow:audit-coverage` against cases with known ground truth (FB-0115). Renders a case's evidence block from the working tree or from `origin/main`, then **deterministically** scores a reviewer output against keyed anchors. Refuses to print a number until `--selftest` shows it can fail. `precision_pair.py` beside it renders the **precision** pair — a wording-only prose change vs. the same file plus one added rule, one variable — and refuses to hand over an arm that carries no `DOC-SURFACE` line, since that arm would measure the doc suppression instead of the judgment. Dev tooling; needs a live reviewer run, so it cannot be CI-wired and no shipped `/flow:*` skill invokes it |
| `tools/rule-activation/` | Does a rule-skill actually **load** in a session? Turn-segmented probe with a per-session known-positive, for the one claim `/flow:doctor` Check 3.2 structurally cannot make (FB-0124). Needs live authenticated sessions, so it cannot be CI-wired and no shipped `/flow:*` skill invokes it |
| `tools/eval-sweep.sh` | Run every eval harness and report RED/GREEN **by exit code**, with a `--selftest` that proves it can report RED. Replaces the ad-hoc `… | tail -1` grep loop, which called the suite clean on four pushes while CI was red on the same SHAs — `run_autoplan_evals.py` exits 1 while its last line reads `241/244 checks passed`. **Not a substitute for CI:** the ship pipeline never reads check status, so run `gh pr checks <N>` before calling anything ready |
| `tools/harness_audit/` | Periodic harness-weight audit mechanism: cadence gate + always-loaded/invoked-per-use surface inventory (roadmap item AB, Step 1, FB-0095) -- dev tooling, no shipped `/flow:*` skill invokes it |

When you see `agents/` and `skills/` under `plugins/flow/`, those are **plugin artifacts** (what consumers get when they install flow). When you see `.claude/agents/` and `.claude/skills/`, those are **project-dev** roles for building flow itself. The two never mix. Same for `dev-docs/` (plugin's own self-tracking) vs `template/base/core-docs/` (the scaffolding consumer projects copy when adopting flow).

## Tech Stack

- **Platform:** Claude Code plugin marketplace. This repo hosts one plugin, `flow`; the marketplace also lists `deep-dives` from its own repo
- **Language:** Python 3.7+ (stdlib only, no external deps) for preprocessing; Markdown for prompts, skills, and the workflow doc
- **AI:** delegates to Claude Code subagents defined in `plugins/flow/agents/*.md`; no direct API calls
- **Persistence:** none in the plugin runtime; reviewer pushback writes to `~/.claude/plugins/data/flow/disagreements/`; consumer-side memory entries (PR 2) live at `~/.claude/projects/<canonical>/memory/`

## Product Principles

- **Passive over active.** The auditor and plan-critic read; they do not re-run tools. Verification is the user's call.
- **Evidence or silence.** If a claim can't be challenged with specific evidence from the session, don't flag it. "No issues flagged" / "APPROVED" is a valid output.
- **Fixed output format.** Every reviewer pass returns the same structured shape so users and regression tests can parse it reliably.
- **Narrow scope beats wide scope.** Four auditor categories + three plan-critic categories — not more.
- **The loop is the product.** Bundling the workflow skills (`/flow:ship` and the rest) with the reviewers means the loop ships once and the human gate stays where it should — one pre-execution gate (plan approval, or prototype approval for UI work under D1) and merge.
- **Project-agnostic by default.** Every doc path, command, and default branch comes from `flow.config.json` slots with documented defaults. Never silently no-op on a missing slot: print a loud `⚠️` warning so consumers know.
- **Feedback loop is load-bearing.** `DISAGREE.md` + auto-captured disagreements under `~/.claude/plugins/data/flow/disagreements/` are the source of prompt-tuning work and new eval cases.

## Core Documents (dev-side)

All living project knowledge lives in `dev-docs/`. Read before acting; update before shipping.

**Start at [`dev-docs/README.md`](dev-docs/README.md)** — the index of every dev-doc, including the `research/` and `handoffs/` directories that this table does not cover. A new doc under either of those must be added to that index in the same PR that creates it.

| Document | Path | Purpose |
|----------|------|---------|
| **Index** | `dev-docs/README.md` | **Map of all dev-docs, incl. `research/` + `handoffs/` with status** |
| Feature records | `dev-docs/plan/` | One per branch: plan, approvals, results, decisions, next step |
| Roadmap | `dev-docs/roadmap.md` | Now / Next / Later / § Exploration |
| History | `dev-docs/history/` | Per-PR decision log — **one file per entry** (`YYYY-MM-DD-<slug>.md`). `ls -r` for newest-first |
| Feedback | `dev-docs/feedback/` | Synthesized user corrections — **one file per entry** (`YYYY-MM-DD-<slug>.md`). No rollup, no index: `ls` is the index. Never pick a number |
| Spec | `dev-docs/spec.md` | Plugin scope (audit-side today; broadening queued) |
| Workflow | `dev-docs/workflow.md` | Flow-internal dev workflow |
| Design language | `dev-docs/design-language.md` | Visual/interaction rules (thin — scoped to the `/flow:verify-build` HTML report. Flow is `uiSurface: true`: no app, but it ships browser UI) |
| Research | `dev-docs/research/*.md` | Point-in-time findings. Not maintained — check the Status line |
| Handoffs | `dev-docs/handoffs/*.md` | Per-PR execution plans. Check the Status banner before treating one as active |

The **consumer-facing** workflow doc — the one that ships with the plugin — is `plugins/flow/docs/workflow.md`. Don't conflate them.

## Agent Workflow (dev-side)

Project-dev agents live in `.claude/agents/`. Invoke via `claude --agent <name>` or by name in conversation. Use `/clear` between phases.

| Agent | Role | When to use |
|-------|------|-------------|
| `planner` | Scope features, write goals, write the feature record | Starting or refining work |
| `domain` | Python scripts, prompt changes, eval logic | Any code or prompt change |
| `testing` | Evals, fixtures, regression cases | After domain changes |
| `docs` | History entry, feature record, commit | Shipping completed work |

Dev-side slash command: `/preship` (standards review before shipping flow itself). Flow's own PRs ship through `/flow:ship`. Don't confuse these with the plugin's own `/flow:ship`, `/flow:audit-plan`, etc. — those are user-facing commands published by this plugin.

## How to Work

1. **Read before writing.** Check this branch's feature record (`python3 plugins/flow/skills/flow/lib/record.py path`) and `dev-docs/feedback/` for past corrections.
2. **Respect the three-surface boundary.** Changes to plugin artifacts (`plugins/flow/*`, `.claude-plugin/marketplace.json`, `README.md`) change user-visible behavior. Changes under `dev-docs/` are dev-tracking only. Changes under `.claude/` or `tools/` are project-dev infra. Never mix.
3. **Dogfooding does NOT run this working tree — check the provenance rows (FB-0107).** When you
   invoke `/flow:ship` here, Claude Code resolves the skill from the **installed** marketplace plugin,
   not from `plugins/flow/`. Measured 2026-09-12: the install was **1.29.0** against a `main` at
   1.41.0, so twelve releases of skill changes had been reviewed by their *predecessor*. The rule:
   **everything Claude Code resolves comes from the installed tree; everything the Bash tool resolves
   comes from the working tree** — `CLAUDE_PLUGIN_ROOT` is unset in Bash-tool calls and set in
   `!`-preprocessor blocks. So a ship run's prose is installed-version while its fenced-block libs are
   yours, and any skill or agent you *add* is not registered at all. **Read the four `## Flow run`
   provenance rows before treating a green pipeline as evidence about your change**, and expect the
   `SessionStart` currency hook to converge the *next* session, never the current one (`plugin update`
   requires a restart).
4. **Prompt changes are code changes.** The reviewer prompts at `plugins/flow/agents/{auditor,plan-critic}.md` and every `plugins/flow/skills/*/SKILL.md` are deployed surface. Treat edits like edits to a deployed service: write an eval fixture first (where applicable), update `dev-docs/history/`, tune deliberately.
5. **Follow the rules.** `.claude/rules/` auto-loads safety and documentation discipline when you touch matching files.
6. **Never re-implement a bundled Claude Code skill; compose with it instead.** `/simplify`, `/batch`, `/debug`, `/loop`, `/claude-api` are native — reference them directly. What's forbidden is *duplicating* a bundled skill's behavior (parroting Anthropic's maintenance, which drifts from it). What's permitted and preferred is a thin wrapper that **invokes** the bundled skill and adds flow-specific value — config-slot resolution, a gate contract, feedback routing, in-flow orchestration (the FB-0015 delegating-wrapper shape; e.g. `/flow:verify-build` over bundled `/verify`, `/flow:ship` chaining its reviewers). If a proposed skill would only duplicate a bundled one with no added value, drop it and reference the native skill instead.

## Quality Bar

Code and prompts don't ship unless they meet these standards simultaneously:

- **Correct:** auditor outputs match the `ISSUE` / `AUDIT SUMMARY` / `No issues flagged.` schema in `plugins/flow/agents/auditor.md`; plan-critic outputs match the `CRITIQUE SUMMARY` / `APPROVED` schema in `plan-critic.md`. Evals pass.
- **Evidence-backed:** no new category, rule, or heuristic without a fixture in `plugins/flow/evals/fixtures/` demonstrating it.
- **Graceful on malformed input:** every preprocessing path handles missing session files, empty transcripts, and malformed JSONL without crashing. Skills that read `flow.config.json` degrade to documented defaults or print a loud warning — never silently no-op.
- **Lean:** Python stdlib only. No new dependencies without explicit discussion.
- **Project-agnostic:** plugin artifacts must contain no project-specific tokens (no `md-manager`, `pattaya`, `sand-`, `--space-`, `Geist`, `Mini`, etc.). Project-shaped knowledge comes from `flow.config.json`, not hardcoded paths.
- **Honest limitations:** known gaps are listed in `README.md` and `plugins/flow/docs/workflow.md` "Bootstrap status" section. Don't ship a change that invalidates either list without updating it.
