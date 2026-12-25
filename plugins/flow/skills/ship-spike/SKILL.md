---
name: ship-spike
description: >
  Lightweight terminal pipeline for spike-mode PRs (exploratory work that
  answers a question rather than shipping a feature). Runs the same review stage as
  /flow:ship, which leaves out only the read for bugs, because the code is thrown
  away. Writes the history.md entry — which
  IS the deliverable for a spike — commits, pushes, and opens a PR labeled
  `spike`. Never merges. Only invoke when the plan declared `mode: spike`.
  Trigger phrases: "ship the spike", "/flow:ship-spike", "wrap up the spike".
disable-model-invocation: false
allowed-tools: Read, Edit, Write, Glob, Grep, Bash, Agent, Skill
---

You are running the flow ship-spike pipeline for a spike-mode PR. **Never merge.**

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- Default branch (PR base): !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Current branch: !`git branch --show-current`
- History doc: !`R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }; [ -f "$R" ] && sh "$R" historyPath dev-docs/history.md || echo "⚠️ [resolve-doc-slot] not found — historyPath was NOT resolved, so this run has NO historyPath context. Reinstall the flow plugin."`
- Feature record (the spike's plan): !`python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path 2>&1 || echo "⚠️ [ship-spike] the record could not be resolved, so this run has NO plan context."`

If the history line says `ASK` or `PROFILE`, follow the same two rules as `/flow:ship` (`${CLAUDE_PLUGIN_ROOT}/skills/ship/SKILL.md` § Project context). The page a profile names wins over every step below.

## Pre-condition

This branch's feature record must declare `**Mode:** spike`. If it doesn't, stop and tell the user — they want `/flow:ship`, not `/flow:ship-spike`. A spike-mode plan has:
- A research question.
- A disposability statement (deleted / kept behind flag / gates next PR).

If neither field exists, this is a feature plan and the wrong skill.

## 1. Pre-flight

### 1.5. External CLI dependency check (BLOCKING)

Fail-fast on missing `gh` CLI per FB-0009. Same shape as `/flow:ship` Step 1.5.

```sh
# POSIX-portable (NOT bash array — breaks on dash; see /flow:ship Step 1.5).
MISSING=""
command -v gh >/dev/null 2>&1 || MISSING="$MISSING gh"
command -v jq >/dev/null 2>&1 || MISSING="$MISSING jq"
if [ -n "$MISSING" ]; then
  MISSING_TRIMMED=$(echo "$MISSING" | sed 's/^ //')
  echo "⚠️ BLOCKER: /flow:ship-spike requires $MISSING_TRIMMED (missing on PATH)." >&2
  echo "   Install:" >&2
  echo "     macOS:         brew install$MISSING" >&2
  echo "     Debian/Ubuntu: apt install$MISSING" >&2
  echo "     Other:         https://cli.github.com (gh), https://jqlang.org (jq)" >&2
  case " $MISSING_TRIMMED " in *" gh "*) echo "   After install, run: gh auth login" >&2 ;; esac
  exit 1
fi
```

Identical shape to `/flow:ship` Step 1.5 — the consistency itself is the value per FB-0009.

### 1a. Stale-base check (BLOCKING)

Same gate as `/flow:ship` Step 1a — spike branches diff vs the default branch too, and a stale spike base produces phantom-deletion noise that obscures the actual research-question answer. See `dev-docs/feedback/` FB-0008. See `/flow:ship` Step 1a for the rationale on the `[ -z ]` guards (the `||` pipe form silently fails on empty stdout).

```sh
DEFAULT_BRANCH=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@')
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=$(jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null)
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=main

git fetch origin --quiet
if ! git merge-base --is-ancestor "origin/${DEFAULT_BRANCH}" HEAD; then
  BEHIND=$(git rev-list --count HEAD..origin/${DEFAULT_BRANCH})
  HEAD_SHORT=$(git rev-parse --short HEAD)
  echo "⚠️ BLOCKER: branch is stale vs origin/${DEFAULT_BRANCH}." >&2
  echo "   Current HEAD: ${HEAD_SHORT}; base is behind by ${BEHIND} commit(s)." >&2
  echo "   Try: git fetch origin && git rebase origin/${DEFAULT_BRANCH}" >&2
  exit 1
fi
```

### 1b. Confirm there is something to ship

In parallel (each bullet is its own Bash invocation — `DEFAULT_BRANCH` from 1a does NOT persist):
- `git status --short`
- `` git log --oneline origin/$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null || echo main)..HEAD ``
- `gh pr list --head $(git branch --show-current) --json number,url 2>/dev/null`

Classify (same shape as `/flow:ship`):
- **PR-OPEN** — at least one PR returned. Note the number for body updates; we'll push new commits to the existing spike PR rather than open a new one.
- **LOCAL-ONLY** — commits ahead and/or dirty tree, no PR yet. The normal spike-ship path.
- **NOTHING-TO-SHIP** — clean tree at default branch. Stop and tell the user.

If on the default branch: create a spike branch first. The conventional prefix is `spike/`; if `flow.config.json.branchPrefix` is set, prepend it (e.g., `claude/` + `spike/` → `claude/spike/<short-name>`).

```sh
PREFIX=$(cat flow.config.json 2>/dev/null | jq -r '.branchPrefix // empty' 2>/dev/null)
git checkout -b "${PREFIX}spike/<short-name>"
```

### 1c. Mechanical preflight (bounded retry — N ≤ 3)

Same contract as `/flow:ship` Step 1c: throwaway code still goes through the project's own typecheck, lint and tests, and the loop fires only on their exit code. A spike whose preflight is red answers its question on a broken state; say so in the history entry rather than burying it.

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" tests
```

It passes `preflightCmd`'s exit code through, warns when the slot is unset, and runs nothing when only documentation changed.

**Retry contract** (followed by the agent executing this skill — iteration discipline is in the prompt, not in shell):

For each attempt `N` in 1..3:

1. Run the block above. Capture exit code and stderr.
2. If **exit 0**: log `[preflight] attempt N of 3: PASSED.` → proceed to Step 2.
3. If **exit 127** (command not found): abort with `BLOCKER: preflightCmd names a command that is not on PATH. Fix the slot or install the script. Halting before Step 2.` → exit 1. Do NOT count this against the retry budget.
4. If **any other non-zero exit**: log `[preflight] attempt N of 3: FAILED (exit code <N>).` Capture the diff hash via `git diff HEAD | sha256sum | cut -d' ' -f1`. Record for oscillation detection. Proceed to step 5.
5. If `N == 3`: abort with `BLOCKER: preflight failed 3 attempts without convergence. Last error: <stderr>. All attempted fixes preserved in tree; inspect with 'git diff origin/${DEFAULT_BRANCH}..HEAD'. Halting before Step 2.` → exit 1.
6. **Fix the failure.** Read stderr; identify the specific failure. Make the **minimal** fix:
   - Touch only files in the failure's blast radius. Do NOT refactor adjacent code.
   - Do NOT modify or disable tests unless the failure is a genuine test bug — and if so, name the bug explicitly in the attempt log. Disabling a test to make preflight green is reward hacking; for spike mode, this is doubly important because the spike's history entry IS the deliverable — a silently-disabled test corrupts the answer.
   - Do NOT add `// @ts-ignore`, `# noqa`, `# type: ignore`, `eslint-disable-next-line`, `// biome-ignore`, `@SuppressWarnings`, `#[allow(...)]`, or equivalent suppressors.
7. Compute the new diff hash. Compare against ALL prior hashes from this Step 1c run. If it matches ANY prior hash: abort with `BLOCKER: oscillation detected (attempt N+1 produced the same diff as attempt M). The fix is reverting a prior fix — a different approach is required. Last error: <stderr>. Halting before Step 2.` → exit 1.
8. Increment `N`. Return to step 1.

If Step 1c fails for a spike: the spike answered its research question conditional on a broken state. Either fix the broken state OR document the conditional explicitly in the history entry at Step 3 (`What we learned: <answer> — caveat: this assumes <broken thing> is resolved upstream`). Do NOT bypass Step 1c by deleting tests; that corrupts the spike's value.

## 2. Review

Commit the spike's code first; a review is about a commit. Then:

```
Skill("flow:review")
```

The stage reads the plan's `**Mode:** spike` and leaves out one lens, the read for bugs. `/simplify` doesn't run either: polishing code you throw away is theater. **Disposable excuses nothing else (FB-0100).** A key hardcoded to move fast stays in git history after the code is gone, and an accessibility or design flaw in a prototype people approve comes back in the real feature as an endorsed pattern. `/flow:verify-build` runs its three spike checks (`${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/spike-rubric.md`): did the experiment start, and did its main action work. If the spike is visual, its plan needs a `Visual-walk` block, or no pictures are taken.

Then ask for the answer yourself:

```sh
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" verdict ${RECORD:+--record "$RECORD"}; RC=$?
[ "$RC" -eq 0 ] || echo "⚠️ [ship-spike] the review is not clean (exit $RC). Stop here and ask before going on." >&2
```

**A spike has no draft manifest to carry what is open, so anything but exit 0 stops here.** Fix what one fix settles and run the stage again. For the rest, a lens with no result and a build this machine has no tools to run included, tell the person what is open and let them choose: settle it and run again, or record it as part of the spike's finding. Put their choice in the history entry in their words. Never decide it for them, and never go on without saying so.

**A secret never leaves this machine.** The build is committed by now, so a later commit that deletes the line still pushes it. If any lens reports one, run the verdict first: that makes the stage remember it. Then take it out of every commit that isn't pushed yet, and run the review again on what is left. The question stays open until the person says the real key was replaced. If you can't take it out, stop and ask instead of pushing.

Then run the typecheck, whether or not the review led to a fix:

```sh
TYPECHECK=$(cat flow.config.json 2>/dev/null | jq -r '.typecheckCmd // empty')
if [ -n "$TYPECHECK" ]; then
  sh -c "$TYPECHECK"
else
  echo "⚠️ flow.config.json.typecheckCmd not set; skipping typecheck. Set this slot to enable typecheck on /flow:ship-spike."
fi
```

## 3. Write the history entry — the entry IS the deliverable

The point of a spike is the learning, not the code. The history entry is the canonical artifact. Write it where the `History doc` line above says, even when that is outside this repo. If that line says `NOT KEPT`, write the same text in the feature record, under Decisions, and wherever a later step says "history entry", read "feature record".

**One file per entry (FB-0102).** If the slot resolves to a **directory**, write a NEW FILE — never append to a rollup, and never create one. Filename: `YYYY-MM-DD-<kebab-slug-of-the-title>.md`, with the `## YYYY-MM-DD — Title` heading kept INSIDE the file. There is deliberately no index file to update: `ls` is the index, and a committed index would recreate the very merge conflict one-file-per-entry removes (every entry would append a line to it). If the slot resolves to a single `.md` file, append as before — both shapes are supported, and `${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh` tells you which one you have.

Add an entry with:

```markdown
### Spike: <one-line title>
**Date:** YYYY-MM-DD
**Branch:** <name>
**Mode:** spike

**Research question:** <the specific question the spike answers>

**What was built:** <smallest thing that answered the question; one paragraph max>

**What we learned:** <the answer, with any caveats>

**Recommendation:** proceed | pivot | abandon
- If proceed: what the next (real) PR looks like, in 1–3 sentences.
- If pivot: what the better question is, and what to try next.
- If abandon: why this direction is closed; what would re-open it.

**Disposability:** <code is being deleted / kept behind flag / gates next PR>
```

A spike's history entry is shorter than a feature's. Don't pad it with technical decisions or tradeoffs unless the spike itself surfaced them.

## 4. Capture agent self-feedback (if applicable)

Spikes often surface failure-pattern memory entries because the agent is operating with less guard-rail. **All 5 guardrails from `/flow:ship` step 4b apply equally to spike mode** — don't relax them just because the surrounding pipeline is lighter. See `${CLAUDE_PLUGIN_ROOT}/skills/ship/SKILL.md` § 4b for the full text (corpus health check, source-diversity bar, contradiction-with-feedback check, write format, fire-log update, audit-if-due).

Run the same sub-steps in order:
- 4b.i — `node ${CLAUDE_PLUGIN_ROOT}/tools/memory/check.mjs` (corpus health)
- 4b.ii — Apply the source-diversity bar (recurrence-likely + not mechanically checkable + 2-of-3 evidence)
- 4b.iii — Resolve contradictions with the project's feedback doc (`resolve-doc-slot.sh feedbackPath`; user wins)
- 4b.iv — Write the entry if guardrails pass
- 4b.v — Update fire log on existing entries; flag promotion candidates in the history entry's `### Follow-ups`
- 4b.vi — `node ${CLAUDE_PLUGIN_ROOT}/tools/memory/check.mjs --audit-due`; if exit 1, run `... --dead` and feed its output to the audit Explore agent

The bar is identical. Spike mode is **lighter on review** (no /simplify, and no read for bugs) but **not lighter on learning capture** — if anything, spikes are higher-yield for memory entries because the exploration surfaces failure modes feature work doesn't.

Do NOT synthesize user feedback to the feedback doc for spikes — the conversation density is different (less direction, more exploration). Spike-derived user preferences should wait until the follow-up feature PR confirms them.

### 4c. Harvest flow-generalizable lessons → contribution queue (FB-0059)

Step 4 (above) routes lessons to **this project's** surfaces (memory). Step 4c routes the *other* destination: lessons about **flow itself** (the workflow, the reviewers, the gates, transferable taste) that should become a PR back to the flow plugin. **This mirrors `/flow:ship` § 4c — same scripts, slots, and shell blocks; the consistency itself is the value** (the prose adapts for spike context, see 4c.ii). Spikes are *higher-yield* for this harvest than feature work: the agent runs with less guardrail, so gate misfires, reviewer false-positives, and taste calls the human overruled surface more often. This step is **always-run** (not gated on spike-ness — the value is workflow-type-independent); it's cheap because it reuses the same session evidence Step 4 already surfaced and only enqueues to user-scope storage that `/flow:contribute` later drains — no cross-repo action here. (Unlike the project feedback doc — which Step 4 deliberately skips for spikes because a spike's user-direction is too sparse to distill as immediate local truth — enqueuing here is safe regardless: nothing reaches flow until the human `/flow:contribute` draft-PR gate, and the queue's recurrence-counting backstops any single-source spike signal.)

**Determinism boundary:** the routing + noise judgment below are *best-effort LLM work* (like the auditor/critic), backstopped by the human at the `/flow:contribute` draft-PR gate — NOT a deterministic contract. Only the `confidence` score and the prescan gate are mechanical.

```sh
# Resolve scripts (installed plugin root, else this checkout) + the storage slots.
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -d "${CLAUDE_PLUGIN_ROOT}/scripts" ]; then S="${CLAUDE_PLUGIN_ROOT}/scripts"; else S="plugins/flow/scripts"; fi
# Honor contributionsQueuePath by EXPORTING FLOW_CONTRIB_DIR — the scripts read that env
# var (else the user-scope default). Without this export the slot is a no-op (the queue
# always lands in the default dir, diverging from a configured path).
QUEUE_ROOT="$(jq -r '.contributionsQueuePath // empty' flow.config.json 2>/dev/null | sed "s#^~#$HOME#")"
[ -n "$QUEUE_ROOT" ] && export FLOW_CONTRIB_DIR="$QUEUE_ROOT"
MARKER="$(jq -r '.lastHarvestedPath // empty' flow.config.json 2>/dev/null | sed "s#^~#$HOME#")"
[ -z "$MARKER" ] && MARKER="${FLOW_CONTRIB_DIR:-$HOME/.claude/plugins/data/flow/contributions}/last_harvested.json"
```

**Step 4c.i — Pre-scan cost gate (run FIRST; makes clean spikes ~free).**

```sh
python3 "$S/harvest_lesson.py" prescan --marker-file "$MARKER"   # exit 0 = signal; exit 1 = none
```

If the pre-scan exits 1 (no correction / symptom / human-overrule / endorsed-reviewer signal in the transcript since the last harvest), **STOP Step 4c here** — do not spend tokens on the analysis. Print `[analyze] pre-scan: no candidate signal — skipped` and continue to Step 5. Also skip 4c entirely on a docs-only/trivial diff (`${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/diff_scope.py` says which). Only run the analysis below when the pre-scan trips.

**Step 4c.ii — Analyze + route (only if the pre-scan tripped).**

Over the correction / overrule / preference signals present in your session context since the last harvest (the 4c.i pre-scan already confirmed at least one is there) — spike Step 4 is memory-only, so (unlike `/flow:ship`) there is no earlier 4a user-feedback candidate list to reuse; draw from session context directly and do NOT re-read the transcript — apply, in order:

1. **Noise filter (drop first).** Drop generic "just how coding works" patterns and vague observations with no actionable rule. Apply flow's single-source protection (FB-0010/FB-0056): a lone weak signal with no recurrence does not promote. Count what you drop.
2. **Destination test (per surviving finding).** *Rewrite the lesson with every project-specific noun removed. If it still states an actionable rule about how flow should review/gate/plan → **FLOW-GENERALIZABLE**. If it collapses to project trivia → **PROJECT-LOCAL** (already handled by Step 4 — no further action). If it does both → **BOTH**.*
3. **Source type** (feeds the confidence weight): a symptom/bug the human corrected → `error`/`correction`; **no symptom but the human overruled an agent proposal or stated a preference → `decision`/`taste`** (the highest-value harvest — the point of this feature). Endorsed reviewer finding → `feedback`.

For each FLOW-GENERALIZABLE / BOTH finding, enqueue it (the script captures the dialogue evidence window, records the origin project token, and dedups/recurrence-counts automatically):

```sh
python3 "$S/harvest_lesson.py" enqueue --marker-file "$MARKER" \
  --pr "<this PR url or branch>" --branch "$(git rev-parse --abbrev-ref HEAD)" \
  --source-type "taste|decision|correction|error|feedback" \
  --artifact-kind "rule-edit|reviewer-prompt|eval-fixture|new-check|fb-entry" \
  --summary "<one line>" --rule "<the synthesized, project-agnostic rule>" \
  --target-hint "<flow file/section it would touch>" \
  --evidence-strength "direct-quote|paraphrase|inferred"
```

**Step 4c.iii — Advance the watermark + report (always, even on the skip path).**

```sh
python3 "$S/harvest_lesson.py" mark --marker-file "$MARKER"
```

Print one line — `[analyze] N findings: P project-local, F flow-generalizable, D dropped (noise/low-confidence)` (or the pre-scan skip line). Never silent.

**Step 4c.iv — Flush the queue into the PR so it survives teardown (FB-0102).**

The queue lives in user-scope storage (`contributionsQueuePath`). That is right on a persistent
machine, and the cross-project contract *requires* it to sit outside any one project tree. But on an
**ephemeral host** — a cloud workspace, a disposable CI container — the filesystem is destroyed at
teardown and every queued lesson dies with it, unread. Flush makes the PR carry them; git and GitHub
are durable by construction.

```sh
# Full records -> committed to the branch; bounded manifest -> a FILE Step 7 reads.
# The manifest is persisted, NOT held in a shell variable: Step 7 is a separate Bash
# invocation ~340 lines later, so shell state does not survive -- and `MANIFEST` is
# already taken there by the DRAFT manifest path. Hence LESSON_MANIFEST + a file, the
# same cross-step idiom $FLOW_SCRATCH/triage.json uses.
FLOW_ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "⚠️ [flush] not in a git repo — skipping." >&2; FLOW_ROOT=""; }
if [ -n "$FLOW_ROOT" ]; then
  FLOW_SCRATCH="$FLOW_ROOT/.flow"
  if [ -L "$FLOW_SCRATCH" ]; then echo "⚠️ BLOCKER: $FLOW_SCRATCH is a symlink — refusing to write flow scratch through it (CWE-59)." >&2; exit 1; fi
  mkdir -p "$FLOW_SCRATCH"
  find "$FLOW_SCRATCH" -maxdepth 1 -type l -exec rm -f {} +   # a planted link would be written through
  [ -f "$FLOW_SCRATCH/.gitignore" ] || printf '# Created by flow. Ephemeral scratch; never committed.\n*\n' > "$FLOW_SCRATCH/.gitignore"
  FLUSH_DIR=".flow-lessons"
  LESSON_MANIFEST="$FLOW_SCRATCH/lesson-manifest.md"
  # stderr is NOT swallowed: `[flush] wrote N record(s)` is this step's positive
  # assertion, and .claude/rules/general.md forbids a bare 2>/dev/null with no
  # WARN branch. stdout is strictly the manifest (empty queue -> empty stdout).
  python3 "$S/harvest_lesson.py" flush --out-dir "$FLUSH_DIR" > "$LESSON_MANIFEST"
  if [ -s "$LESSON_MANIFEST" ]; then
    # NO -f: a consumer who gitignored `.flow*` did so deliberately, and force-adding
    # would override that choice to publish lessons into their repo. Silent failure is
    # equally wrong, so assert the add landed and say so loudly when it did not.
    git add "$FLUSH_DIR" 2>/dev/null || true
    if [ -z "$(git diff --cached --name-only -- "$FLUSH_DIR")" ]; then
      echo "⚠️ [flush] wrote records to $FLUSH_DIR but NOTHING staged — they will NOT ride this PR." >&2
      echo "   Most likely this path is gitignored. That may be deliberate; if so, the flush cannot" >&2
      echo "   help on this host and the local queue remains the only copy. To opt in, un-ignore it." >&2
    else
      echo "[flush] staged $(git diff --cached --name-only -- "$FLUSH_DIR" | wc -l) record(s) from $FLUSH_DIR"
    fi
  else
    rm -f "$LESSON_MANIFEST"   # empty queue: leave no stale file for Step 7 to inline
    echo "[flush] queue empty — nothing to flush"
  fi
fi
```

**Step 7 consumes it.** `$LESSON_MANIFEST` carries its own `<!-- flow:lesson-flush:begin/end -->`
markers, so Step 7 **replaces the region between those markers with the file's contents, or appends
the file if no region is present** — never wraps it in a second pair, and never appends a duplicate
block on a re-ship. If the file is absent, there is nothing to inline. Read-back-verify the body
write like any other (FB-0067). **This marker is what `gh search prs` matches**, so a body that never
receives it silently disables `/flow:contribute`'s cross-repo recovery (Step 2 input 3).

**Why the split — full records committed, only a manifest in the body.** A queued record is ~1.6 KB
of JSON; GitHub caps a PR body at 65,536 characters. Dumping full records inline overflows at **~37
records** — i.e. precisely when the queue has been accumulating longest and the loss would be worst.
The manifest row is ~104 bytes, so the same body holds ~600. Full fidelity lives in the committed
files, where there is no ceiling at all.

**This is a workaround for a storage defect, not a second store.** Nothing may be taught to read from
`$FLUSH_DIR` as a primary source — the local queue remains authoritative wherever it survives, and
`/flow:contribute` treats the flushed copy strictly as a fallback (Step 2, input 3).

**Deletion criterion (FB-0088):** delete Step 4c.iv, `harvest_lesson.py flush`, and `/flow:contribute`
Step 2 input 3 when **either** flow no longer runs on ephemeral hosts, **or** `contributionsQueuePath`
defaults to durable storage — either makes the flush redundant. Also delete if, after two months of
ephemeral-host use, the flush has carried **zero** lessons that the local queue did not already
deliver — that would mean teardown loss was never the real failure and this is pure ceremony.
**That number is measurable, not rhetorical:** `/flow:contribute` Step 2 input 3 prints
`[drain] N of M flushed records were flush-only recoveries` into every contribution PR body, so the
window can be answered from PR history alone.

**Flow-repo nudge.** If `pwd` is the flow checkout (`flow.config.json.flowRepoPath`) and the queue is non-empty, also print `[contribute] N queued contribution(s) — run /flow:contribute to open the PR`.

## 5. Update the feature record

Set its `Next` line to the recommendation (proceed / pivot / abandon).

If the recommendation is "proceed," put the next PR's scope in the history entry under `### Follow-ups` so the learning doesn't decay between sessions.

## 6. Commit

Stage code + doc updates. Commit with subject prefixed `spike:`:

```
spike: <one-line answer to the research question>

<optional body>

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
```

## 7. Push and open PR

**PR-OPEN (re-ship into an existing spike PR):** push the new commits to the existing PR. If you update its body and `gh pr edit`/`gh pr ready` fails with a `GraphQL: Projects (classic) … projectCards` error (classic-projects repos on affected `gh` versions), use the **canonical `gh`-resilience fallback** — see `/flow:ship` Step 7 § "gh resilience" (REST `gh api -X PATCH …/pulls/N -F body=@file` for the body; `markPullRequestReadyForReview` / `convertPullRequestToDraft` mutations for draft state). Don't route around `gh pr` pre-emptively — only on the explicit `projectCards` error. **After any body/draft write, read-back-verify (FB-0067):** source `${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh` and call `flow_verify_pr_write "$N" --expect "<a substring you just wrote>" --forbid "{{rendered by" --forbid "{{provenance"` (run the write as its own checked statement first — never pipe it into a filter). A spike PR is not gated by the NOT-READY manifest, but the read-back still catches a silent write that never landed.

**LOCAL-ONLY (new spike PR):** push with `-u` if needed. PR base from the resolved default branch:

```sh
BASE=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main")
gh pr create --base "$BASE" --label spike --title "spike: <answer>" --body "$(cat <<'EOF'
## Summary
**Scope:** spike (exploratory — code is disposable)

<1 plain-language, non-technical sentence: what this spike explored and what it
concluded, understandable at a glance without opening the diff; no internal
codenames or jargon. Additive opener — the Research question / Answer /
Recommendation detail below is kept in full, not replaced.>

## Research question
<the question>

## Answer
<short answer>

## Recommendation
proceed | pivot | abandon — <one-line reasoning>

## Before / after
{{rendered by lib/artifact-handoff.py frames — see "Render the visual hand-offs" below; paste its stdout here verbatim, replacing this line}}

## Disposability
<what happens to the code: deleted, flagged, gates next PR>

## Flow run
Spike mode runs a trimmed loop. Each step — ran or skipped — with any signal it
produced; `—` when routine. Resolve every `<...>` placeholder before publishing.
(Full per-step guidance: `/flow:ship` §7.)

| Step | Status | Notable |
|---|---|---|
| Clarify | ✓ | — |
| Plan (research question) | ✓ | <approach / —> |
| Execute | ✓ | <smallest thing that answered the question / —> |
| Preflight | ✓ | green / <what ran> |
| /simplify | skipped (spike) | — |
| /flow:review | ✓ | <its verdict: which lenses ran and what they found; which were not needed, and why; what the person decided about anything open> |

### Which flow version ran this pipeline

| Surface | Came from | What that means |
|---|---|---|
| Flow version that ran this pipeline | {{provenance}} | {{provenance}} |
| Latest released version available to this machine | {{provenance}} | {{provenance}} |
| Helper scripts — which copy ran | {{provenance}} | {{provenance}} |
| Scripts Claude Code ran for itself | {{provenance}} | {{provenance}} |

{{provenance-footnote-and-callout}}

**Render the visual hand-offs — do NOT hand-author either one.** Same engine, same contract, same
reasons: **`/flow:ship` § "Render the `## Before / after` section" is canonical — read it there, it
is not restated here.** (Duplicating the rationale behind a pointer that asserts the two agree is
how the copy goes stale invisibly; the shell block below is duplicated because resolve-and-call
blocks are house style, the prose is not.)

**Omit the whole section when the change is not visually significant** — the same gate `/flow:ship`
applies, reading the same shared `verify-build/lib/visual-significance.py` verdict. A reason line for
an absence nobody expected is noise; it earns its place only where a reader might have been looking
for a picture.

Spike-specific, and the only part that differs: **a spike with a `Visual-walk` block most often has
nothing to show, and "no frames, and here is why" is the correct output** — not an empty section, and not a reason to skip
the renderer. A spike is not exempt from the hand-off contract; leaving it out would make flow's
two hand-off surfaces contradict each other on the same question.

```sh
AH="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/artifact-handoff.py"; [ -f "$AH" ] || AH="plugins/flow/skills/ship/lib/artifact-handoff.py"
VH=$(jq -r '.visualHistoryPath // "core-docs/visual-history.html"' flow.config.json 2>/dev/null)
# Pair the fallback with a WARN (general.md item 1): an empty read otherwise makes the
# renderer print "there is no visual-history record at `core-docs/…`" into a published
# body while a real record sits at the configured path.
if [ -z "$VH" ]; then
  echo "⚠️ [artifact-handoff] could not read visualHistoryPath from flow.config.json — falling back to core-docs/visual-history.html; the section may wrongly say there is no record." >&2
  VH=core-docs/visual-history.html
fi
RPT=$(jq -r '.verifyReportPath // ".flow/verify-report.html"' flow.config.json 2>/dev/null); [ -z "$RPT" ] && RPT=.flow/verify-report.html
# WHICH FRAME SOURCE, decided by the capture adapter's own EXIT CODE rather than by
# grepping a render (general.md item 4, exit-code corollary). A spike does not run
# /flow:ship §5d, so this reads whatever an earlier full ship on this branch committed,
# and FALLS BACK to the curated record when there is none — which is the common spike
# outcome, and the reason the value is `auto` and not `captures`: the adapter validating
# says nothing about whether any frame exists. With no capture adapter configured this is
# byte-identical to v1.60.0.
SRC=record
CF="${CLAUDE_PLUGIN_ROOT}/lib/capture_frames.py"; [ -f "$CF" ] || CF="plugins/flow/lib/capture_frames.py"
python3 "$CF" check >/dev/null 2>&1 && SRC=auto
if [ -f "$AH" ]; then
  python3 "$AH" frames --source "$SRC" --visual-history "$VH" --branch "$(git branch --show-current)" --sha "$(git rev-parse HEAD)"
  # Only if §5a rendered a walkthrough this run:
  SP="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/serve-preview.sh"; [ -f "$SP" ] || SP="plugins/flow/skills/ship/lib/serve-preview.sh"
  [ -f "$SP" ] && { . "$SP"; flow_serve_preview "$RPT"; } || PREVIEW_URL=""
  python3 "$AH" local-line --kind walkthrough --path "$RPT" ${PREVIEW_URL:+--url "$PREVIEW_URL"} ${PREVIEW_AUDIENCE:+--audience "$PREVIEW_AUDIENCE"}
else
  echo "⚠️ [artifact-handoff] renderer absent at $AH — DELETE both placeholder lines rather than hand-composing them. A hand-written image URL is a broken image in the body, and a hand-written path claim is an unverified one." >&2
fi
```

**A served URL, if this project configured one.** `previewBackend` is optional and unset is
correct — the hand-off then names the local file, exactly as v1.59.0 does. The block above sources
`ship/lib/serve-preview.sh` and calls `flow_serve_preview`, which stages, serves, and composes
`<url>/<file>`, setting `PREVIEW_URL` only when every step succeeded. Sourcing is load-bearing:
shell state does not cross Bash tool calls, so the helper must run in the same block as the render.
Spike-specific: a workspace has **one** preview URL, so a spike that serves its walkthrough
re-points whatever a gate-1 prototype published earlier — both are staged into the one shared
`.flow/preview/` directory under filenames stamped from their source path (not their content) rather than on two ports.

Paste each stdout verbatim over its `{{…}}` line. If the renderer is absent, or if §5a produced no
walkthrough, **delete the placeholder line and its heading/comment** — never publish a `{{…}}`
marker, and never fill one in by hand.

**Render those four rows — do NOT hand-author them (FB-0107).** A spike PR needs this *more*
than a full ship, not less: a spike's deliverable is the history entry, i.e. a claim about what
was learned, and "which version produced that learning" is part of the claim. A `/flow:*` skill
invoked from a repo does not execute that repo's working tree — Claude Code resolves it from the
**installed** plugin, so a stale install means the pipeline that reviewed the spike is an older
release than the spike.

Four rows and not one version number, because one run draws from two versions: **everything
Claude Code resolves comes from the installed tree; everything the Bash tool resolves comes from
the working tree** (`CLAUDE_PLUGIN_ROOT` is unset in Bash-tool calls, set in `!`-preprocessor
blocks). A single line would be wrong, not merely ambiguous.

```sh
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/plugin-provenance.py" ]; then
  PROV="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/plugin-provenance.py"
else
  PROV="plugins/flow/skills/ship/lib/plugin-provenance.py"
fi
# if/else, NOT `[ -f ] && python3` — with `&&` the guard is the LAST command on the
# warn-and-continue path, so it exits non-zero and the tool call reports failure right
# after prose promising this must never fail a ship.
if [ -f "$PROV" ]; then
  python3 "$PROV" report
else
  echo "⚠️ [provenance] reporter not found at $PROV — the version rows CANNOT be rendered. Replace all four with: 'UNKNOWN | ⚠️ provenance reporter absent; which flow version ran is UNKNOWN'. Reinstall the flow plugin, or run from the flow checkout." >&2
fi
```

Paste its stdout verbatim: the rows in place of the `{{provenance}}` rows, and anything after
them (a remedy footnote and any `<!-- flow:provenance -->` block) in place of
`{{provenance-footnote-and-callout}}`. Reports; never gates.

<!-- WALKTHROUGH HAND-OFF. Keep the line below only if §5a actually rendered a
     walkthrough this run (a Visual-walk block was declared and frames were captured).
     If it did not, delete this comment AND the line — an empty hand-off is worse than
     none. Never hand-compose it; see "Render the visual hand-offs" below. -->
{{rendered by lib/artifact-handoff.py local-line --kind walkthrough — paste its stdout here, or delete this line}}

## Full writeup
See the history doc entry "Spike: <title>".

<!-- If $FLOW_ROOT/.flow/lesson-manifest.md exists and is non-empty, inline it HERE (FB-0102).
     It carries its own flow:lesson-flush markers — replace the region if present, else append.
     The marker is what /flow:contribute matches via `gh search prs`; omitting it silently
     disables cross-repo lesson recovery. -->

🤖 Generated with [Claude Code](https://claude.com/claude-code)
EOF
)"
```

**After the create, read-back-verify (FB-0067):** same rule as the PR-OPEN path above — `gh pr create` can still land a truncated or unintended body. Note the PR number `gh pr create` returns, then source `${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh` and call `flow_verify_pr_write "$N" --expect "<a stable substring from the body just written>" --forbid "{{rendered by" --forbid "{{provenance"` before handing off. A spike PR isn't gated by the NOT-READY manifest, so no `--want-draft` assertion is needed — but the two marker-prefix forbids **are** needed now that this body carries two renderer slots: a published marker is a renderer that never ran, and nothing else would notice. Match the prefixes, not a bare `{{`, which would also reject a body quoting a template.

`/simplify` is pre-marked `skipped (spike)`. Fill the `/flow:review` row from its verdict, reasons included;
the script worked them out from the diff. **Notable** is genuine signal only — don't manufacture notes for a spike.

### CI gate — report all three states; draft only on a red check (FB-0131 corollary 3, FB-0137)

A spike PR is opened **non-draft** and is explicitly not gated by the NOT-READY manifest, so this step
is deliberately narrower than `/flow:ship` §7a.7 — it does not import draft-gating into a mode that
has none. Run the same engine, then act by state:

```sh
# SOURCED — same helper /flow:ship §7a.7 uses, so the acquisition cannot drift between
# the two skills (it already did once: this file read flow.config.json CWD-relative while
# ship read it from the repo root). The POLICY below is what differs, deliberately.
CG="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/ci-gate.sh"; [ -f "$CG" ] || CG="plugins/flow/skills/ship/lib/ci-gate.sh"
if [ ! -f "$CG" ]; then
  # DEGRADE, do not halt. An earlier cut `exit 1`'d here — which fires AFTER §7a.6 has
  # already created the PR and BEFORE §7b reconciles it, leaving an open PR whose body was
  # never matched to a verdict. It also inverted this change's own criterion 6 ("a consumer
  # without GitHub is not broken: it degrades loudly, never a halt"), for a neighbouring
  # branch of the same gate. An unreadable gate is not a passing gate, so treat a missing
  # helper exactly like a missing `gh`: loud, `ci-unknown`, drafted, pipeline continues.
  echo "⚠️ [ci-gate] ci-gate.sh not found at either the plugin root or the repo-relative fallback — CI status CANNOT be read, so it is NOT confirmed green. Reinstall the flow plugin, or run from the flow checkout." >&2
  R="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/ship-readiness.py"; [ -f "$R" ] || R="plugins/flow/skills/ship/lib/ship-readiness.py"
  if [ -f "$R" ]; then
    FLOW_CI_JSON=$(python3 "$R" ci --gh-failed)
  else
    # Neither half of the gate resolved. Hand-build the one verdict that is always safe.
    FLOW_CI_JSON='{"state":"unknown","verdict":"UNDECLARED","kind":"ci-unknown","reason":"CI status unknown — flow'"'"'s CI gate could not be located on this machine, so nothing read GitHub'"'"'s checks. This is not evidence that they pass."}'
  fi
  FLOW_CI_VERDICT=UNDECLARED; FLOW_CI_KIND=ci-unknown
else
  . "$CG"
  flow_ci_status || { FLOW_CI_VERDICT=UNDECLARED; FLOW_CI_KIND=ci-unknown; }
fi
```

- **`PASS`** — say so in the hand-off and stop. Nothing changes.
- **`ci-failing`** — GitHub itself would block this merge, so **convert the PR to a draft**
  (`gh pr edit`/`convertPullRequestToDraft` per the gh-resilience fallback above) and name the failing
  check in the hand-off. This is the one state where a non-draft spike PR would be actively misleading.
- **`ci-pending` / `ci-unknown`** — **report it, do not draft.** Use spike mode's existing
  halt-and-ask shape (Step 2): tell the user plainly that the checks have not been observed
  green and let them decide. Never describe either state as passing, and never say "ready".

Why not full symmetry with `/flow:ship`? Drafting on pending would make draft-gating part of spike mode,
which is a larger change to spike semantics than reading CI status needs — and spike PRs already have a
documented adjudication path for "a check could not confirm this".

The PR title MUST start with `spike:` and the PR MUST have the `spike` label. Both are spike-mode-abuse guards: a feature accidentally shipped through `/flow:ship-spike` should be visually obvious and easy to reject.

## 8. Hand off

Output the PR URL and the recommendation (proceed / pivot / abandon). The user merges or closes.

**Do not merge. Do not approve.** The user handles merging.

## Gotchas

- **Spike PRs that grew into features.** If during execution you realize the work is no longer answering a question but building a feature, **stop and rewrite the plan as `mode: feature`**. Do not try to ship a feature through this skill — the heavy reviews exist for a reason. The user can redirect.
- **Spike code that's being kept** (behind a flag, gating next PR): the disposability statement matters. "Kept behind a flag" means the next PR has to either polish it or remove it — add a `### Follow-ups` bullet naming which.
- **Don't write to the feedback doc.** That's `/flow:ship` (feature mode). Spikes are too sparse on user direction to distill reliably.

## Config slots used

| Slot | Default | Used in |
|---|---|---|
| `flow.config.json.defaultBranch` | `git symbolic-ref` → `main` | Step 1 (pre-flight), Step 7 (PR base) |
| `flow.config.json.preflightCmd` | unset → loud warning | Step 1c (bounded-retry mechanical preflight, N≤3) and the review's `tests` line |
| `flow.config.json.sourceFilePatterns` | covers common source/config extensions | the review stage and Step 1c (docs-only early-exit) |
| `flow.config.json.typecheckCmd` | unset → loud warning | Step 2, after the review |
| `flow.config.json.uiSurface` | `true` | the review stage (accessibility and design lenses) |
| `flow.config.json.historyPath` | `dev-docs/history.md` | Step 3 (spike entry — THE deliverable) — file or one-file-per-entry directory |
| `flow.config.json.planPath` | `dev-docs/plan.md` | the review stage (mode and "Done means" lines) + Step 5. `record.py path` finds this branch's record beside it |
| `flow.config.json.feedbackPath` | `dev-docs/feedback.md` | Step 4 (contradiction check; not written to) — file or one-file-per-entry directory |
| `flow.config.json.lastHarvestedPath` | `~/.claude/plugins/data/flow/contributions/last_harvested.json` | Step 4c (lesson-harvest watermark; only new transcript since last harvest is analyzed) |
| `flow.config.json.contributionsQueuePath` | `~/.claude/plugins/data/flow/contributions` | Step 4c (enqueue target) + `/flow:contribute` (drain source) |
| `flow.config.json.flowRepoPath` | unset → `/flow:contribute` disabled | Step 4c (flow-repo nudge) + `/flow:contribute` (run-from guard + PR target) |
