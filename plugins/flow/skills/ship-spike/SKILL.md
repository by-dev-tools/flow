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

**A spike has no draft manifest to carry what is open, so anything but exit 0 stops here.** Fix what one fix settles and run the stage again. For the rest, a lens with no result and a build this machine has no tools to run included, ask with `ask.py render` (`/flow:flow` § 6), the most pressing one first: settle it and run again, or record it as part of the spike's finding. Put their choice in the history entry in their words. Never decide it for them, and never go on without saying so.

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

The point of a spike is the learning, not the code. The history entry is the canonical artifact. Write it where the `History doc` line above says, even when that is outside this repo. If that line says `NOT KEPT`, the entry goes in the feature record, under Decisions, here and wherever a later step says "history entry".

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

Spikes often surface failure-pattern memory entries because the agent is operating with less guard-rail. **The guardrails from `/flow:ship` step 4b apply equally to spike mode** — don't relax them just because the surrounding pipeline is lighter. See `${CLAUDE_PLUGIN_ROOT}/skills/ship/SKILL.md` § 4b for the full text (source-diversity bar, contradiction-with-feedback check, write format, fire-log update).

Run the same sub-steps in order:
- 4b.i — Apply the source-diversity bar (recurrence-likely + not mechanically checkable + 2-of-3 evidence)
- 4b.ii — Resolve contradictions with the project's feedback doc (`resolve-doc-slot.sh feedbackPath`; user wins)
- 4b.iii — Write the entry if guardrails pass
- 4b.iv — Update fire log on existing entries; flag promotion candidates in the history entry's `### Follow-ups`

The bar is identical. Spike mode is **lighter on review** (no /simplify, and no read for bugs) but **not lighter on learning capture** — if anything, spikes are higher-yield for memory entries because the exploration surfaces failure modes feature work doesn't.

Do NOT synthesize user feedback to the feedback doc for spikes — the conversation density is different (less direction, more exploration). Spike-derived user preferences should wait until the follow-up feature PR confirms them.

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

**PR-OPEN (re-ship into an existing spike PR):** push the new commits to the existing PR. If you update its body and `gh pr edit`/`gh pr ready` fails with a `GraphQL: Projects (classic) … projectCards` error (classic-projects repos on affected `gh` versions), use the **canonical `gh`-resilience fallback** — see `/flow:ship` Step 7 § "gh resilience" (REST `gh api -X PATCH …/pulls/N -F body=@file` for the body; `markPullRequestReadyForReview` / `convertPullRequestToDraft` mutations for draft state). Don't route around `gh pr` pre-emptively — only on the explicit `projectCards` error. **After any body/draft write, read-back-verify (FB-0067):** source `${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh` and call `flow_verify_pr_write "$N" --expect "<a substring you just wrote>"` (run the write as its own checked statement first — never pipe it into a filter). A spike PR is not gated by the NOT-READY manifest, but the read-back still catches a silent write that never landed.

**Say what the person decides.** Same renderer, same contract as `/flow:ship` §7a and §7a.6: the decision and the picture first, everything else in one folded block.

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
python3 "$PB" path
```

Write the input to the path that prints, with the Write tool:

- `ask`: what the answer leaves them to decide ("Go ahead with <approach>?"). `recommend` is proceed, pivot or abandon; `because` is the one-line reason; `confidence` is how sure you are.
- `answer`: `Reply "yes" to accept.`, unless something else fits better. `scope` is `spike`: this question then comes first whatever the checks say, and what they say is a line under it.
- `detail`: a markdown file with `## Summary` (one plain sentence: what you explored and what you found), `## Research question`, `## Answer`, `## Recommendation`, `## Disposability` (what happens to the code: deleted, flagged, gates the next PR), and `## Full writeup` naming the history entry.
- `picture`, only if there is something to look at. A spike with nothing to show has none.
- `skipped` and `verify`, when no behavior check ran.

**LOCAL-ONLY (new spike PR):** push with `-u` if needed, then render and create:

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
BODY=$(python3 "$PB" body --ci ci-pending ${RECORD:+--record "$RECORD"}) || { echo "⚠️ BLOCKER: the body was refused (reason above). Fix the input; don't write the body by hand." >&2; exit 1; }
BASE=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main")
gh pr create --base "$BASE" --label spike --title "spike: <answer>" --body-file "$BODY"
```

**After the create, read-back-verify (FB-0067):** source `${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh` and call `flow_verify_pr_write "$N" --expect "## What you need to decide"` before handing off. After the CI gate below, render again with `--ci <its state> --pr <link>`, write that body and read it back.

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
- **`ci-pending` / `ci-unknown`** — **do not draft, and don't stop here.** Pass the state to §8 as
  `--ci`: the hand-off says so in one line, under the spike's own question. Never describe either
  state as passing, and never say "ready".

Why not full symmetry with `/flow:ship`? Drafting on pending would make draft-gating part of spike mode,
which is a larger change to spike semantics than reading CI status needs — and spike PRs already have a
documented adjudication path for "a check could not confirm this".

The PR title MUST start with `spike:` and the PR MUST have the `spike` label. Both are spike-mode-abuse guards: a feature accidentally shipped through `/flow:ship-spike` should be visually obvious and easy to reject.

## 8. Hand off

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
python3 "$PB" handoff --ci "<pass, ci-failing, ci-pending or ci-unknown>" --pr "<the pull request's link>" ${RECORD:+--record "$RECORD"}
```

Send what it prints as it is. The user merges or closes.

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
