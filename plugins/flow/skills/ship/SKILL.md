---
name: ship
description: >
  Final-pass pipeline for a completed workstream. Runs the review stage on whatever
  it hasn't read yet, fixes what it finds, then synthesizes session feedback, updates project docs (history, plan,
  spec, feedback, release note) with the rationale, commits, pushes, and opens
  a PR. Never merges. Trigger phrases: "ship it", "ship this", "/flow:ship",
  "push and open the PR", "wrap this up".
  AUTO-INVOCATION: when the feature record's deliverable is a pull request and its
  plan (or prototype) is approved, invoke this yourself once the build is done and
  tested; nobody has to say "ship it". A gate that can't pass here opens the PR as a
  draft that says why. Don't invoke it before that approval, or when the person asked
  only for a prototype or a plan.
disable-model-invocation: false
allowed-tools: Read, Edit, Write, Glob, Grep, Bash, Agent, Skill
---

You are running the flow ship pipeline. Follow every step in order. **Never merge.**

**`gh` pitfall, up front:** `gh pr edit`, `gh pr ready` and `gh pr view --json` can fail with a Projects-classic `projectCards` GraphQL error. The fallback (REST `gh api -X PATCH`) is documented at Step 7 § "`gh` resilience" — don't re-derive it, and never pipe a `gh` write.

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- Default branch (for PR base): !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Current branch: !`git branch --show-current`
- Where docs go: !`sh "${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh" historyPath dev-docs/history.md`

**If that line says `ASK`,** give the person its reason and ask for what's missing before you write anything. It is one of the five things that stop you.

**If it says `PROFILE`,** the page it names wins over every step below. Read it first, then:

- Run every review, check and gate as written. The record, history and feedback go where the page says.
- If the record is a page or stays in this conversation, §6 and §7a.5 need its text in a file. Before each, run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py" scratch-path --name record-text.txt`, copy the record's current text into the path it prints with the Write tool, and put that path in the block's `RECORD=`.
- Commit only what its `commit:` rule allows. Unless it asks for them, skip §4c.iv and every doc in Step 5 except history, feedback and the record. If the rule limits what a commit may mention, that covers the co-author line too.
- Write the PR title and body the way its guide says. If it names none, say what changed, why, and how it was tested. If the page keeps flow out of the PR, don't use §7a.6's renderer: write the body yourself with nothing of flow's in it, no `flow:` marker either. Leave `--expect` out of §7a.6's read-back (keep `--want-draft`), skip §7b's test-plan check, and let the hand-off (§8) carry what is open. A PR that isn't ready is still a draft.
- Before you push, read `git diff --name-only` against the base and `git log --format=%B`, and check both against the rule.

The `flow.config.json` slots referenced below have built-in fallbacks (see "Config slots" at the bottom of this skill). If a slot is unset and has no safe default, the pipeline prints a loud `⚠️` warning rather than silently no-op.

## 1. Pre-flight

### 1.0b. Reset the run's draft manifest

Steps below append to a branch-scoped manifest file. Reset it here, once, before any of them fires — otherwise a previous run's entries survive into this one, and a stale `[verify-build]` entry among them is never subtractable (`CHECK_ONLY`), so the PR could never reach `verdict == READY` over a blocker from another branch.

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" init-run --branch "$(git branch --show-current)"
```

### 1.5. External CLI dependency check (BLOCKING)

Verify `gh` CLI is installed before any operation that needs it. `/flow:ship` Step 7 (PR creation via `gh pr create`) and Step 1b (`gh pr list` for PR-OPEN detection) both fail with `exit 127` and no diagnostic if `gh` is missing — surfaces only at the invocation site, by which point the user has done substantial pre-flight work that wasted. Per FB-0009 (md-manager PR 4 dogfood discovery): fail-fast at the workflow entrypoint with a clean install hint instead.

```sh
# POSIX-portable: space-delimited string (NOT a bash array, which breaks on dash —
# Debian/Ubuntu's /bin/sh is dash; bash array syntax errors before the check fires,
# making the gh-missing case worse than the original exit-127 it was meant to replace).
MISSING=""
command -v gh >/dev/null 2>&1 || MISSING="$MISSING gh"
command -v jq >/dev/null 2>&1 || MISSING="$MISSING jq"
if [ -n "$MISSING" ]; then
  # MISSING starts with a leading space; the install commands take that literally
  # (`brew install gh jq` works either way).
  MISSING_TRIMMED=$(echo "$MISSING" | sed 's/^ //')
  echo "⚠️ BLOCKER: /flow:ship requires $MISSING_TRIMMED (missing on PATH)." >&2
  echo "   Install:" >&2
  echo "     macOS:         brew install$MISSING" >&2
  echo "     Debian/Ubuntu: apt install$MISSING" >&2
  echo "     Other:         https://cli.github.com (gh), https://jqlang.org (jq)" >&2
  # Only suggest gh auth login if gh was actually in MISSING (jq needs no auth).
  case " $MISSING_TRIMMED " in *" gh "*) echo "   After install, run: gh auth login" >&2 ;; esac
  exit 1
fi
```

Per FB-0009's general rule: any external CLI invoked by a flow skill must fail-fast at the workflow entrypoint, not silently exit 127 at the invocation site. `gh` is mandatory for `gh pr create` at Step 7; `jq` is mandatory for the ~15 `flow.config.json` slot reads sprinkled throughout this skill.

### 1a. Stale-base check (BLOCKING)

**Before any other pre-flight work**, confirm the branch isn't stale vs the default branch. A stale base produces phantom-deletion diffs that burn reviewer-agent spawns surfacing — see `dev-docs/feedback/` FB-0008 for the dogfood discovery that motivated this gate. This is the cheapest mechanical check for the most expensive class of dogfood waste.

```sh
# Resolve default branch via the 3-tier fallback chain (matches PR 1 locked idiom).
# Each stage is guarded on non-empty output: piping `||` between commands fails when
# the upstream produces empty stdout but exits 0 (e.g., git symbolic-ref pipe returns
# empty when no refs/remotes/origin/HEAD is configured — common in fresh clones, CI
# checkouts, and any repo where nobody ran `git remote set-head`).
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

If the branch IS current, the check is silent (no extra noise for the common case).

### 1b. Confirm there is something to ship

In parallel (each bullet is its own Bash invocation — `DEFAULT_BRANCH` from 1a does NOT persist across separate tool calls per the Bash tool contract, so each invocation re-resolves inline):
- `git status --short`
- `` git log --oneline origin/$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null || echo main)..HEAD ``
- `gh pr list --head $(git branch --show-current) --json number,url 2>/dev/null`

Classify:
- **PR-OPEN** — at least one PR returned. Note the number for body updates.
- **LOCAL-ONLY** — commits ahead and/or dirty tree, no PR yet.
- **NOTHING-TO-SHIP** — clean tree at the default branch. Stop and tell the user.

If on the default branch, create a descriptive kebab-case branch first. Prepend `flow.config.json.branchPrefix` if set (e.g., `claude/` → `claude/<descriptive-slug>`); empty prefix or unset means no prefix.

```sh
PREFIX=$(cat flow.config.json 2>/dev/null | jq -r '.branchPrefix // empty' 2>/dev/null)
git checkout -b "${PREFIX}<descriptive-slug>"
```

### 1c. Mechanical preflight (bounded retry — N ≤ 3)

Run the project's own typecheck, lint and tests before anyone reads the code. On a non-zero exit, fix and retry, up to 3 runs in total, and stop if a fix brings back an earlier diff. **Loop only on this exit code.** It is the one signal here that a judgment can't talk its way past.

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" tests
```

It runs `flow.config.json.preflightCmd`, passes its exit code through, warns when the slot is unset, and runs nothing when only documentation changed.

**Retry contract** (followed by the agent executing this skill — the iteration discipline is in the prompt, not in shell):

For each attempt `N` in 1..3:

1. Run the block above. Capture exit code and stderr.
2. If **exit 0**: log `[preflight] attempt N of 3: PASSED.` → proceed to Step 2.
3. If **exit 127** (command not found): abort with `BLOCKER: preflightCmd names a command that is not on PATH. Fix the slot or install the script. Halting before Step 2.` → exit 1. Do NOT count this against the retry budget; a missing command isn't a fixable test failure.
4. If **any other non-zero exit**: log `[preflight] attempt N of 3: FAILED (exit code <N>).` Capture the diff hash via `git diff HEAD | sha256sum | cut -d' ' -f1`. Record it for oscillation detection. Proceed to step 5.
5. If `N == 3`: abort with `BLOCKER: preflight failed 3 attempts without convergence. Last error: <stderr>. All attempted fixes preserved in tree; inspect with 'git diff origin/${DEFAULT_BRANCH}..HEAD'. Halting before Step 2.` → exit 1.
6. **Fix the failure.** Read the stderr; identify the specific failure (test name, type error, lint rule, build error). Make the **minimal** fix:
   - Touch only files in the failure's blast radius. Do NOT refactor adjacent code.
   - Do NOT modify or disable tests unless the failure is a genuine test bug — and if so, name the bug explicitly in the attempt log. Disabling a test to make preflight green is reward hacking; surface it as a FOLLOW-UP, never silently merge it.
   - Do NOT add `// @ts-ignore`, `# noqa`, `# type: ignore`, `eslint-disable-next-line`, `// biome-ignore`, `@SuppressWarnings`, `#[allow(...)]`, or equivalent suppressors to silence the failure. Those are escape hatches; the human merge gate at Step 7 catches them but Step 1c should not produce them.
7. Compute the new diff hash. Compare against ALL prior hashes from this Step 1c run. If it matches ANY prior hash: abort with `BLOCKER: oscillation detected (attempt N+1 produced the same diff as attempt M). The fix is reverting a prior fix — a different approach is required. Last error: <stderr>. All attempted fixes preserved in tree. Halting before Step 2.` → exit 1.
8. Increment `N`. Return to step 1.

The contract reads top-to-bottom; the cap is 3 invocations of the preflight command total (1 initial + up to 2 retries). The oscillation check compares `git diff HEAD` hashes — pure A↔B↔A oscillation aborts before attempt 3 is wasted. Drift (A→B→C, each different but each broken) is caught by N=3 exhaustion.

If it passes, or says there was nothing to run, go on to Step 2. The result is written down for the review's `tests` line.

## 2. Review

### 2.1. Commit the build

Commit what you built, if it isn't committed yet: add the files by name, never `git add -A`, and follow the profile's `commit:` rule if there is one. A review is about a commit, so uncommitted code can't be reviewed. Step 6 commits only what comes after this.

### 2.2. Run the review stage

```
Skill("flow:review")
```

Follow it to its verdict. If the review already ran on this code it is quick: every line says `current`. Fix what it lists under Fix and run it again, up to its three rounds. Leave what it lists under Ask; you file it next. **Never answer one of those yourself, and never drop a lens because you checked by hand.** Only a report for this code counts.

**A secret never leaves this machine.** The build is committed by now, so a later commit that deletes the line still pushes it. If any lens reports one, run the verdict first: that makes the stage remember it. Then take it out of every commit that isn't pushed yet, and run the review again on what is left. The question stays open until the person says the real key was replaced. If you can't take it out, stop and ask instead of pushing.

### 2.3. File what is still open

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)") || exit 1
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" verdict ${RECORD:+--record "$RECORD"} --manifest "$MANIFEST"; RC=$?
[ "$RC" -eq 0 ] || [ "$RC" -eq 3 ] || { echo "⚠️ BLOCKER: the review could not say what is open (exit $RC). Not a pass; stopping." >&2; exit 1; }
```

Each open finding, each question, and each lens with no result becomes one line of the draft manifest, so the pull request opens as a **draft** that says why. That includes a build this machine has no tools to run: nobody watched the change work, however honest the reason. Nothing halts here except a secret you couldn't take out, and nothing open reaches a ready pull request. Step 7a.5 runs this again, because a fix made after this point is code nobody has read.

For a coverage question, draft the missing "Done means" line as the resolution, but don't add it to the plan yourself: that would be grading your own homework.

### 2a. How a later step adds to the draft manifest

**Never hand-compose the line, and never put the text on a command line.** The line shape lives in one place (`lib/manifest-triage.py add-entry`), which checks `--kind` and `--needs` against its vocabularies. The finding and resolution arrive as a **file path** (FB-0108): they carry text someone else wrote, and any quote or heredoc delimiter can appear inside that text and hand the rest to the shell. Shell variables don't survive between Bash calls, so paste the two paths as literals.

```sh
# CALL 1 — resolve + sanitize the two scratch paths. Prints one absolute path per line.
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" scratch-path --name <kind>-finding.txt --name <kind>-resolution.txt || exit 1
```

Then **use the Write tool** to write the raw finding to the first path and the resolution to the second: verbatim, no prefix, no shell.

```sh
# CALL 2 — paste the two paths CALL 1 printed, as literals.
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)") || exit 1
python3 "$TRIAGE" add-entry --kind <kind> --needs "<verb>" \
  --finding-file "<absolute path CALL 1 printed, 1st>" --resolution-file "<absolute path CALL 1 printed, 2nd>" \
  >> "$MANIFEST" || { echo "⚠️ BLOCKER: add-entry failed — this entry was NOT recorded. Do not proceed to Step 7a.5." >&2; exit 1; }
```

**The `>>` and the `|| exit 1` both matter.** `add-entry` prints the line and doesn't write it, and it exits 2 on a bad kind or an empty finding file. Lose either and the manifest stays empty, the verdict is `READY`, and a pull request with an open blocker is marked ready (FB-0062).

**Write both files in plain language.** A person who hasn't read the diff sees them as they are, and the finding becomes the headline of a question: "the offline retry didn't hold up when I ran it", not "criterion 3 FAIL unresolved". No internal vocabulary, no FB-XXXX.

## 3. Route follow-ups

Write every follow-up the review listed, every `future-planning` open question from verify-build, and anything `/simplify` deferred, into **this PR's own history entry** under a `### Follow-ups` heading: one bullet each, saying what and why it was deferred. Create the entry now if it doesn't exist; Step 5 completes the same file. If a follow-up should come back when someone touches certain files, end its bullet with `Surfaces when: <paths>` so the `exploration` rule-skill can find it.

Don't add follow-ups to the roadmap or plan. Two open PRs would write at the same spot and collide. Mention them in the PR body too, but **never only in the PR body**: the history entry is canonical.

If any new BLOCKER fix changed code, re-run the project's typecheck once before moving on:

```sh
# Resolve and run the configured typecheck command. The slot is a shell
# command string; the project owns its own flow.config.json and is
# trusted at the same level as any other repo-local config (package.json
# scripts, .eslintrc, pre-commit hooks). Use sh -c rather than eval so
# the subshell can't mutate caller-process state. The forthcoming PR-2
# JSON Schema will document the trust boundary explicitly.
TYPECHECK=$(cat flow.config.json 2>/dev/null | jq -r '.typecheckCmd // empty')
if [ -n "$TYPECHECK" ]; then
  sh -c "$TYPECHECK"
else
  echo "⚠️ flow.config.json.typecheckCmd not set; skipping typecheck re-run. Set this slot to enable typecheck on /flow:ship."
fi
```

## 4. Synthesize session feedback (two layers)

### 4a. User feedback → `flow.config.json.feedbackPath` (default `dev-docs/feedback.md`; consumers typically `core-docs/feedback.md`)

Review this conversation (and any prior session since the last PR on this branch) for:
- User corrections — places you got it wrong and the user fixed your direction.
- User preferences — stylistic or process calls the user made.
- User direction — strategic priorities or scope changes.
- Challenges solved — a non-obvious problem and how it was resolved.

Add new entries to the configured feedback doc. Skip anything already captured. The bar: would a future session benefit from this rule? If yes, write it down.

**Where it goes.** Ask the resolver, not the config: the docs may live outside this repo.

```sh
R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }
[ -f "$R" ] && sh "$R" feedbackPath dev-docs/feedback.md || echo "⚠️ [resolve-doc-slot] not found, so feedbackPath was NOT resolved. Reinstall the flow plugin."
```

**One file per entry, named by date.** For a `DIR`, write a NEW FILE there named `YYYY-MM-DD-<slug>.md`, starting with a `### YYYY-MM-DD — <summary>` heading. Cite an entry by its filename. There is no number to pick: two open PRs that each took "the next number" would collide. Older entries named `FB-<number>-…` keep their names and their citations. Never append to a rollup or add an index; `ls` is the index. For a `FILE`, append with the same heading.

**Read verify-build's findings, if the review ran it.** When its `behavior` line isn't `not needed`, read the structured findings at the path resolved from `flow.config.json.verifyFindingsPath` (default `.flow/verify-findings.json`). The buffer's JSON shape is documented at `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/findings-schema.json` with a canonical example at `findings-example.json`.

For each criterion in `findings.criteria[]` with `aggregated_verdict ∈ {FAIL, Unknown}`:

- Treat it as a **candidate** feedback entry, not a guaranteed write. The per-dimension `evidence` quotes form the candidate's "What was said" field; the criterion text + per-dimension `notes` form the synthesized rule.
- Apply the source-diversity bar from `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Continuous improvement": verify-build findings count as ONE review source. A candidate becomes a real feedback entry only when paired with a second source (recurrence in time, a second reviewer's finding, or a user correction in this session).
- For Unknown-verdict criteria specifically: the candidate's synthesized rule should name what the verify pass could not observe (per the `notes` field) and suggest a verification mechanism for next time (e.g., "add explicit test for empty-required-field path" or "ensure spike rubric covers headline action").

Single-source verify-build findings without pairing source do NOT earn a feedback entry — that's the bar protecting against memory-amplification slop (FB-0010 sub-class).

**Also derive candidates from resolved open questions.** For each `open_questions[]` entry with `routing = this-iteration` that the human **answered with a correction** during Present (Step 8/9) — i.e. they overruled the `recommended_default` — treat it as a candidate feedback entry: that *is* a user correction, the canonical feedback source (blueprint § 4). The question + the human's answer form the candidate's "What was said"; the synthesized rule is the corrected direction. This pairs the visual-decision loop with the feedback pipeline (the same answered questions feed the durable record's "questions carried forward" at Step 5c). The source-diversity bar still applies — a human correction is itself one strong source; pair it as usual before writing.

If the review's `behavior` line says it wasn't needed or couldn't run here, no buffer read; skip this paragraph. If verify-build ran but the buffer is absent or unreadable, emit a `⚠️ verify-build ran but findings buffer at <path> is missing/unreadable; skipping feedback synthesis from verify-build` warning and continue — don't block ship on a missing diagnostic artifact (verify-build's verdict was already resolved at Step 2 — a non-converging regression would already be in the draft manifest).

### 4b. Agent self-feedback → failure-pattern memory

Memory entries (`~/.claude/projects/<canonical>/memory/feedback_*.md`) capture failure patterns the agent should watch for across sessions. **All 5 guardrails from `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Continuous improvement" apply** — most importantly the source-diversity bar (write only when 2-of-3 evidence sources support the entry: recurrence in time / two reviewers / one review + user correction).

Run the sub-steps in order:

**4b.i — Corpus health check.**

```sh
node ${CLAUDE_PLUGIN_ROOT}/tools/memory/check.mjs
```

If output shows AT/OVER CAP, curate (archive or merge an existing entry) before writing a new one. The cap is `flow.config.json.memoryHardCap` (default 30).

**4b.ii — Apply the source-diversity bar to this PR's findings.**

For each finding from /simplify and from /flow:review, ask: *would this same pattern recur on a similar surface, and is it not already mechanically checkable?* If yes AND 2-of-3 evidence sources support it, the finding earns a memory entry. Single-source findings do NOT earn an entry — that's the bar protecting against memory-amplification slop.

**4b.iii — Resolve contradictions with the feedback doc.**

If a candidate memory entry contradicts an entry in the feedback doc Step 4a resolved, user feedback wins automatically. Revise the candidate or skip.

**4b.iv — Write the entry.**

Path: `~/.claude/projects/<canonical-project>/memory/feedback_<short_snake_name>.md` (the memory tool resolves the canonical path; see its top-of-file comment). Format per `${CLAUDE_PLUGIN_ROOT}/skills/documentation/SKILL.md` § "memory entry format" — required fields: Source, First seen, Source-diversity evidence, Pattern, Why I missed it, How to catch it next time, Promotion target, Fire log.

**4b.v — Update fire logs on existing entries.**

If a finding this PR matches an EXISTING memory entry's pattern, append `YYYY-MM-DD` to that entry's `Fire log`. When fire-log reaches 2+ entries, the pattern is a promotion candidate — add a Step 3 follow-up naming the preflight rule that would catch it deterministically. Promotion is user-gated (preflight rules are permanent; a bad rule generates false positives forever).

**4b.vi — Trigger fresh-context audit if due.**

```sh
node ${CLAUDE_PLUGIN_ROOT}/tools/memory/check.mjs --audit-due
```

If exit 1 (audit due), first run:

```sh
node ${CLAUDE_PLUGIN_ROOT}/tools/memory/check.mjs --dead
```

`--dead` mechanically computes which entries have had no Fire-log activity (falling back to First-seen, then file mtime) in 60+ days — the archive-candidate half of the audit no longer depends on the agent eyeballing dates across up to 30 entries. Spawn an Agent (subagent_type: Explore) with the memory directory **and the `--dead` output** as input. The audit reads ONLY the memory entries (no PR diff, no other context) and answers: are the `--dead` candidates genuinely stale, or a slow-firing-but-still-correct pattern (archive vs keep is still the agent's judgment call)? which entries contradict each other (resolve)? which entries look like over-fitting on a single past incident (revise or delete)? This is the cure for memory ossification.

### 4c. Harvest flow-generalizable lessons → contribution queue (FB-0059)

4a/4b route lessons to **this project's** surfaces. Step 4c routes the *other* destination: lessons about **flow itself** (the workflow, the reviewers, the gates, transferable taste) that should become a PR back to the flow plugin. This is a **two-destination router gated by a noise/confidence filter** — same evidence Step 4 already gathered, one more routing decision on top. No cross-repo action here; it only enqueues to user-scope storage that `/flow:contribute` later drains.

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

**Step 4c.i — Pre-scan cost gate (run FIRST; makes clean PRs ~free).**

```sh
python3 "$S/harvest_lesson.py" prescan --marker-file "$MARKER"   # exit 0 = signal; exit 1 = none
```

If the pre-scan exits 1 (no correction / symptom / human-overrule / endorsed-reviewer signal in the transcript since the last harvest), **STOP Step 4c here** — do not spend tokens on the analysis. Print `[analyze] pre-scan: no candidate signal — skipped` and continue to Step 5. Also skip 4c entirely on a docs-only/trivial diff (`${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/diff_scope.py` says which). Only run the analysis below when the pre-scan trips.

**Step 4c.ii — Analyze + route (only if the pre-scan tripped).**

Over the same Step-4 candidate set (corrections / preferences / direction / overruled defaults — do NOT re-read the transcript), apply, in order:

1. **Noise filter (drop first).** Drop generic "just how coding works" patterns and vague observations with no actionable rule. Apply flow's single-source protection (FB-0010/FB-0056): a lone weak signal with no recurrence does not promote. Count what you drop.
2. **Destination test (per surviving finding).** *Rewrite the lesson with every project-specific noun removed. If it still states an actionable rule about how flow should review/gate/plan → **FLOW-GENERALIZABLE**. If it collapses to project trivia → **PROJECT-LOCAL** (already handled by 4a/4b — no further action). If it does both → **BOTH**.*
3. **Source type** (feeds the confidence weight): a symptom/bug the human corrected → `error`/`correction`; **no symptom but the human overruled an agent proposal or stated a preference → `decision`/`taste`** (the highest-value harvest — the point of this feature; 4a already treats an overruled `recommended_default` as canonical). Endorsed reviewer finding → `feedback`.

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
  FLOW_SCRATCH="$FLOW_ROOT/.flow"; mkdir -p "$FLOW_SCRATCH"
  find "$FLOW_SCRATCH" -maxdepth 1 -type l -exec rm -f {} +   # a planted link would be written through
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

## 5. Update project docs

Paths come from the config slots through `lib/resolve-doc-slot.sh` (the Step 4a command, with the slot's name and default), which may answer with a folder outside this repo. Write there, and never create a doc folder it didn't name. `NOT KEPT` means the profile skips that doc: do what the line says instead, in Steps 3 and 4a too, and move on. **Every write below is either a new file or lines only this PR owns, so two open PRs can merge in either order.** `evals/run_two_pr_evals.py` reads this table, plays both PRs, and merges them; change a rule here and it re-tests the rule.

<!-- flow:doc-writes -->
| Doc | Slot | Rule | What to write |
|---|---|---|---|
| History | `historyPath` | new-file | one entry per PR (below) |
| Feedback | `feedbackPath` | new-file | Step 4a's entries |
| Release note | `changelogPath` | new-file | one note, when users would notice the change |
| Feature record | `planPath` | own-file | this branch's record (`record.py path`): tick the boxes, fill the step rows, set `Next` |
| Spec | `specPath` | own-lines | the lines describing behaviour this PR changed |
| Roadmap | `roadmapPath` | untouched | nothing; the history entry names the item it closes |
<!-- /flow:doc-writes -->

**No status summary goes in a shared doc**: no "current version" headline, "recently shipped" list or "next up" pointer. What shipped is `ls` over the history and release notes. Copies of it went stale and were the lines PRs collided on.

**History entry.** Title, date, branch, what was done, why, design decisions, technical decisions, tradeoffs, lessons learned, and Step 3's `### Follow-ups`. Mark it `SAFETY` if it touches persistence, error handling, or fallback behavior. If this PR finishes a roadmap item, add `**Closes:** <item title>`, word for word. That line is what marks the item done; nobody edits the roadmap. If `historyPath` is a directory, write a new file `YYYY-MM-DD-<slug>.md` with the `## YYYY-MM-DD — Title` heading inside it. Never append to a rollup or add an index. If it's a single `.md` file, append (that shape still collides; the directory is what prevents it).

**Release note.** If `changelogPath` exists, write `YYYY-MM-DD-<slug>.md` there, with a `## YYYY-MM-DD — <headline>` heading, 2–4 bullets and an explicit "Breaking changes:" line. If it's a single `.md` file, add the entry to it instead. Existing `vX.Y.Z.md` files stay. If users wouldn't notice the change, put `**Changelog:** none — <reason>` in the history entry instead.

Skip anything already written for this PR.

### 5b. Doc gate (mechanical)

Fails when this branch adds no history entry, or adds no release note and doesn't say why. Passes, and says so, when the user's profile keeps no history.

```sh
BASE=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@')
[ -z "$BASE" ] && BASE=$(jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null); [ -z "$BASE" ] && BASE=main
MB=$(git merge-base "origin/$BASE" HEAD 2>/dev/null)
[ -n "$MB" ] || { echo "⚠️ BLOCKER: doc gate — no merge base with origin/$BASE, so what this branch adds can't be read. Run: git fetch origin $BASE (add --unshallow in a shallow clone), then re-run." >&2; exit 1; }
R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }
[ -f "$R" ] || { echo "⚠️ BLOCKER: doc gate — resolve-doc-slot.sh not found, so there is no telling where the docs live. Reinstall the flow plugin." >&2; exit 1; }
where() { sed -nE 's/^(DIR|FILE) (.+) \((scaffolded|no entries yet|[0-9]+ (entries|lines)).*/\2/p'; }
for SLOT in historyPath changelogPath; do
  jq -e --arg s "$SLOT" '.[$s] // "" | tostring | startswith("-")' flow.config.json >/dev/null 2>&1 || continue
  echo "⚠️ BLOCKER: doc gate — $SLOT starts with '-', which commands would read as an option. Fix it in flow.config.json." >&2; exit 1
done
HSAID=$(sh "$R" historyPath dev-docs/history.md); HIST=$(printf '%s\n' "$HSAID" | where)
# No project has the default passed here, so an unset changelogPath resolves to nothing.
CSAID=$(sh "$R" changelogPath no-changelog); CLOG=$(printf '%s\n' "$CSAID" | where)
TOP=$(cd "$(git rev-parse --show-toplevel)" && pwd -P); BRANCH=$(git branch --show-current)
outside() { case "$(cd "$([ -d "${1}" ] && echo "${1}" || dirname "${1}")" 2>/dev/null && pwd -P)/" in "$TOP"/*) return 1 ;; esac; }
# Stage uncommitted docs in a scratch copy of the index, so a plain `mv` reads as a rename. Your own staging is untouched.
IDX=$(mktemp) && cp "$(git rev-parse --git-path index)" "$IDX" || { echo "⚠️ BLOCKER: doc gate — could not copy the git index, so uncommitted docs can't be read." >&2; exit 1; }
trap 'rm -f "$IDX"' EXIT
g() { GIT_INDEX_FILE="$IDX" git -c core.quotePath=false "$@"; }
for P in "$HIST" "$CLOG"; do
  [ ! -e "$P" ] || outside "$P" || g add -A -- "$P" || echo "⚠️ [doc-gate] could not read uncommitted files under $P; only staged and committed ones count." >&2
done
# What this branch adds under one slot. A directory counts new entry files, not renamed ones; a single file counts any edit.
# Outside this repo there is no diff to read, so an entry counts when its Branch line names this branch.
written() {
  [ -n "${1}" ] || return 0
  if outside "${1}"; then
    [ -n "$BRANCH" ] || return 0
    B="$BRANCH" find "${1}" -type f -name '*.md' ! -name README.md ! -name '_*' -exec awk '
      { s = $(0) } sub(/^[-* ]*Branch(:[*]*|[*]+:)[ \t]*/, "", s) { gsub(/[`\r]/, "", s); split(s, w, /[ \t]+/); sub(/[,;.]+$/, "", w[1]); if (w[1] == ENVIRON["B"]) print FILENAME }' {} +
  elif [ -d "${1}" ]; then g diff --cached --name-only --diff-filter=A -M "$MB" -- "${1}" | grep '\.md$' | grep -vE '/(README\.md|_[^/]*)$'
  else g diff --cached --name-only "$MB" -- "${1}"; fi
}
case "$HSAID" in *"[resolve-doc-slot] ASK:"*) echo "⚠️ BLOCKER: doc gate — flow doesn't know where this repo's docs go. Ask the person. $HSAID" >&2; exit 1 ;; esac
case "$(printf '%s\n' "$HSAID" | tail -1)" in "NOT KEPT historyPath:"*) echo "[doc-gate] PASS — history: not kept by this profile, so no entry is needed."; exit 0 ;; esac
if [ -z "$HIST" ]; then
  case "$HSAID" in
    PROFILE*) echo "[doc-gate] ⚠️ not checked — only you can see where the history entry goes. Make sure this branch's entry is written there. $HSAID"; exit 0 ;;
  esac
fi
ENTRY=$(written "$HIST"); NOTE=""; [ -z "$CLOG" ] || outside "$CLOG" || NOTE=$(written "$CLOG")
if [ -z "$ENTRY" ]; then
  echo "⚠️ BLOCKER: doc gate — this branch adds no history entry under ${HIST:-the history slot}. The resolver says: $HSAID. Write one (Step 5), then re-run. Editing an older entry in a history directory does not count.$(outside "$HIST" && echo " Outside the repo, the entry also needs the line '**Branch:** ${BRANCH:-<branch>}'.")" >&2
  exit 1
fi
if [ -n "$NOTE" ]; then
  echo "[doc-gate] PASS — history: $ENTRY. Release note: $NOTE."
elif [ -z "$CLOG" ]; then
  case "$CSAID" in
    *⚠️*) echo "[doc-gate] PASS — history: $ENTRY. ⚠️ Release note: not checked. $CSAID" ;;
    *) echo "[doc-gate] PASS — history: $ENTRY. Release note: N/A (no changelogPath)." ;;
  esac
elif outside "$CLOG" || outside "$HIST"; then
  echo "[doc-gate] PASS — history: $ENTRY. ⚠️ Release note: not checked, because these docs live outside the repo and a note doesn't name its branch."
elif printf '%s\n' "$ENTRY" | while IFS= read -r F; do g diff --cached "$MB" -- "$F" | sed -n 's/^+//p'; done \
     | grep -qE '^\*\*Changelog:\*\* none — *[^[:space:]<]'; then
  echo "[doc-gate] PASS — history: $ENTRY. Release note: none, reason given in the entry."
else
  echo "⚠️ BLOCKER: doc gate — no release note under $CLOG. Write one, or put '**Changelog:** none — <reason>' in the history entry." >&2
  exit 1
fi
```

On a BLOCKER, write the missing doc. Don't route around the gate.

### 5c. Save the picture the person will decide on

One verdict says whether this change is visual: the one verify-build stamped on its findings, or the shared script when it left none.

```sh
FINDINGS=$(jq -r '.verifyFindingsPath // ".flow/verify-findings.json"' flow.config.json 2>/dev/null); [ -z "$FINDINGS" ] && FINDINGS=".flow/verify-findings.json"
VISSIG=""; [ -f "$FINDINGS" ] && VISSIG=$(jq -r '.metadata.visual_significant // empty' "$FINDINGS" 2>/dev/null)
if [ -z "$VISSIG" ]; then
  VS="${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/visual-significance.py"; [ -f "$VS" ] || VS="plugins/flow/skills/verify-build/lib/visual-significance.py"
  VISSIG=$(python3 "$VS" --config flow.config.json --plan "$(python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path)" 2>/dev/null | jq -r '.visual_significant // false')
fi
echo "[picture] visual_significant=$VISSIG · folder: $(python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path 2>/dev/null | sed 's/\.md$//')"
```

`false` means no picture; say so in the ship log and go on. Otherwise take one of the finished change, with whatever browser or simulator this host has:

- **Size:** a phone at 390×844 and 3× (1170×2532), or a desktop at 1280×900 and 2× (2560×1800). A lossless PNG, not enlarged. Before and after belong in one picture, side by side.
- **Place:** the folder the block printed, beside the record. A PNG there doesn't make a review old; anywhere else it is new code. If a profile keeps docs on a page, upload it there, keep the link, and commit no picture.
- **What it shows:** the state being decided, not an empty first screen. The history entry says why it looks that way.

If this host can't take one, don't draw a stand-in. §7a files it as open.

## 6. Commit

Commit what came after Step 2.1: the docs, and any fix the review led to. Never stage `.env`, secrets, or credentials.

Commit message style: explain **why**, not what. Short subject line, blank line, body if needed. End with:
```
Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
```

If safety-critical code changed, include `SAFETY` in the commit subject.

**Then bring the record up to date.** Fill its `build`, `verify` and `review` rows with the ones the review's verdict printed. Set its `Next` line to `waiting for <person>: <what they will decide>`. When there is a picture, push its commit first; then `skills/flow/lib/ask.py picture <file>` prints its link, which goes in that line too. Commit that (docs don't make a row old), and ask the record:

```sh
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" check ${RECORD:+"$RECORD"} --for merge
```

What it names is work left, not a question for the person: run the pass, fill the row, ask again. What you can't settle becomes a manifest entry in §7a.5, which asks the same question and opens the PR as a draft.

## 7. Push and PR

Push with `-u` if the branch isn't tracking yet.

> **`gh` resilience — Projects-classic GraphQL deprecation (canonical fallback).** On repos with classic projects + affected `gh` versions, `gh pr edit`, `gh pr ready`, `gh pr view --json`, and the PR-OPEN body-update path fail with `GraphQL: Projects (classic) is being deprecated … projectCards` — they query `projectCards` even when you only want to touch the body or draft state. `gh pr create` is unaffected. When a PR-write `gh pr <edit|ready|view>` fails with a `projectCards` / Projects-classic error, fall back to the API directly (these endpoints don't query `projectCards`):
> ```sh
> R=$(gh repo view --json nameWithOwner -q .nameWithOwner)   # owner/repo
> # Set the PR body (replaces `gh pr edit --body`): pass the body via a file to avoid quoting issues.
> gh api -X PATCH "repos/$R/pulls/<num>" -F body=@/tmp/flow-pr-body.md >/dev/null
> # Resolve the PR's node id once for the draft-toggle mutations.
> PR_ID=$(gh api "repos/$R/pulls/<num>" -q .node_id)
> # Mark ready (replaces `gh pr ready <num>`):
> gh api graphql -f query='mutation($id:ID!){markPullRequestReadyForReview(input:{pullRequestId:$id}){pullRequest{isDraft}}}' -F id="$PR_ID" >/dev/null
> # Convert to draft (replaces `gh pr ready --undo <num>`):
> gh api graphql -f query='mutation($id:ID!){convertPullRequestToDraft(input:{pullRequestId:$id}){pullRequest{isDraft}}}' -F id="$PR_ID" >/dev/null
> ```
> Only use the fallback when the standard `gh pr` command actually errors with the projectCards signal — don't pre-emptively route around `gh pr` on healthy repos.

> **Mandatory read-back after EVERY PR-body / draft-state write (FB-0067).** A `gh` write can silently no-op — a masked exit code, a projectCards error swallowed downstream, an API hiccup — and leave the STALE body in place while the pipeline reports success. That is exactly how a ready PR ends up still carrying the `🚫 NOT READY TO MERGE` manifest. So after *any* `gh pr edit --body-file`, `gh api -X PATCH …/pulls/N -F body=@file`, `gh pr ready`, or `gh pr ready --undo`, **re-fetch the live PR and assert the write took** — never trust the write's own exit status alone. Source the shared helper and call `flow_verify_pr_write` immediately after the write:
> ```sh
> if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then . "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"; else . "plugins/flow/skills/ship/lib/verify-pr-body.sh"; fi
> # ... do the write as its OWN checked statement (see the HARD RULE below) ...
> flow_verify_pr_write "$N" --expect "## What you need to decide" --forbid "🚫 NOT READY TO MERGE" --want-draft false \
>   || { echo "read-back failed — the PR body on GitHub is NOT what you wrote; re-apply + re-verify, do not proceed" >&2; exit 1; }
> ```
> `flow_verify_pr_write` re-fetches (with the same projectCards→REST fallback above) and asserts, via `lib/pr-coherence.py`, that every `--expect` substring is present, every `--forbid` substring is absent, the draft state matches `--want-draft`, AND the body↔draft coherence invariant holds. On mismatch it fails loud — **do not report success on an unverified write.** The `exit 1` is load-bearing, not decorative: a bare `|| { echo ...; }` with no exit lets the compound command return 0 regardless of the check's outcome, so the pipeline sails through to hand-off having "reported" the failure without actually stopping for it — the exact silent-no-op class this fix exists to close, one abstraction level up. Every `flow_verify_pr_write` / `flow_assert_pr_coherent` call in this skill must end its failure block in `exit 1` (or a retry-then-`exit 1`), never a log-only echo.
>
> **HARD RULE — a gh write is its own checked statement; never pipe it into a filter.** `gh pr edit "$N" --body-file f | tail -1 && gh pr ready "$N"` is forbidden: the pipe makes the pipeline's exit status `tail`'s `0`, masking gh's non-zero, so a failed body write looks like it succeeded and the stale manifest survives (the original silent failure). Run the write, then read back — do not fold the two into one masked pipeline.

The PR base branch is resolved via this fallback chain:
1. `git symbolic-ref refs/remotes/origin/HEAD` (the repo's actual default branch)
2. `flow.config.json.defaultBranch`
3. literal `main`

### 7a. Say what the person decides, and check they can see it

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
python3 "$PB" path
```

Write a JSON file to the path that prints, with the Write tool. The PR body and the hand-off message are both rendered from it (§7a.6, §8), and `ship/lib/pr-body.py` lists every field:

- `what`, `because`, `confidence`, `scope`, and `detail`: a markdown file whose `## Summary` says in one or two plain sentences what changed, then why, with the specifics a reviewer needs.
- `ask`, `recommend` and up to 3 `notes`, only when something besides the merge is theirs to decide. Leave `ask` out otherwise. What is still open comes from triage; don't repeat it.
- `picture` (`file`, `shows`, and `link` when a profile keeps it on a page) from §5c.
- `skipped` and `verify`, when the review's `behavior` line says it wasn't needed or couldn't run here.

Then, on a visual change, check that both visual deliverables exist for THIS run: a fresh walkthrough, and a picture good enough to decide on whose link opens after this workspace is gone.

```sh
FINDINGS=$(jq -r '.verifyFindingsPath // ".flow/verify-findings.json"' flow.config.json 2>/dev/null); [ -z "$FINDINGS" ] && FINDINGS=".flow/verify-findings.json"
VISSIG=""; [ -f "$FINDINGS" ] && VISSIG=$(jq -r '.metadata.visual_significant // empty' "$FINDINGS" 2>/dev/null)
if [ -z "$VISSIG" ]; then
  VS="${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/visual-significance.py"; [ -f "$VS" ] || VS="plugins/flow/skills/verify-build/lib/visual-significance.py"
  VISSIG=$(python3 "$VS" --config flow.config.json --plan "$(python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path)" 2>/dev/null | jq -r '.visual_significant // false')
fi
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
if [ "$VISSIG" = "true" ]; then
  MISSING=""
  HERE="$(git branch --show-current)@$(git rev-parse --short HEAD)"
  RAN=$(jq -r '"\(.metadata.branch // "")@\(.metadata.head_sha_short // "")"' "$FINDINGS" 2>/dev/null)
  FRAMES=$(jq '[.criteria[]?.observations[]? | select(.type=="screenshot")] | length' "$FINDINGS" 2>/dev/null)
  { [ "$RAN" = "$HERE" ] && [ "${FRAMES:-0}" -ge 1 ]; } || MISSING="a verify-build walkthrough of $HERE with at least one frame; "
  SAID=$(python3 "$PB" picture 2>&1) || MISSING="${MISSING}a picture to decide on ($SAID)"
  if [ -n "$MISSING" ]; then echo "⚠️ [visual-deliverable] missing: $MISSING" >&2
  else echo "[visual-deliverable] OK — walkthrough of $HERE, and a picture at $SAID"; fi
fi
```

**If `$MISSING` is non-empty, ATTEMPT the resolution before you gate (FB-0075).** §7a is the one producer that historically drafted without ever trying — the review stage makes up to three rounds first (§2.2). Both missing artifacts are agent work, so try once:

**The order is fixed, and getting it wrong wastes the attempt.** Step 7 pushed at Step 7's start, *before* this gate runs, and the assertion above compares the buffer's `head_sha_short` against `git rev-parse --short HEAD`. So:

1. **Apply** the resolution — re-run `Skill("flow:verify-build")` to capture frames, and/or take the picture per Step 5c.
2. **Commit** the picture as its own commit.
3. **Push** it, so the PR opens against a remote head that actually contains the resolution.
4. **Re-run** the producing check against the new `HEAD` (the capture must be stamped with the SHA the PR will carry — re-running before the commit stamps a SHA the commit then invalidates).
5. **A picture is not a pass.** The assertion above only counts frames. Step 7a.5 asks the review again and reads the fresh result, so a re-run that captures a frame and still fails is an entry there.
6. **Re-assert** the `$MISSING` check above.

**Attempt ONCE.** Record it either way so the attempt survives a later reconcile:

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
# The finding text must fingerprint-match the manifest entry below, so it arrives the
# same way: a file, never a shell argument. Note the DISTINCT slug — this site and the
# add-entry site below pass deliberately DIFFERENT text, and sharing one path would
# collapse their fingerprints, which classify() reads to pick the entry's class.
python3 "$TRIAGE" scratch-path --name visual-attempt-finding.txt || exit 1
```

Now **use the Write tool** to write the raw finding to the first path printed above and the resolution to the second — verbatim, no added quoting, never a heredoc. Then, as a SEPARATE Bash call (shell state does not survive between calls, so `$TRIAGE` is re-resolved):

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" record-attempt --branch "$(git branch --show-current)" --kind visual-deliverable \
  --finding-file "<the absolute path CALL 1 printed>" || { echo "⚠️ BLOCKER: record-attempt failed — the attempt was NOT recorded, so Step 7a.5 may re-attempt instead of asking." >&2; exit 1; }
```

If the re-assert now passes, there is no manifest entry and nothing reaches the human. If it still fails, **add to the draft manifest via `add-entry`** (Step 2 — never hand-compose the line; `add-entry` validates `--kind`/`--needs` at write time):

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" scratch-path --name visual-deliverable-finding.txt --name visual-deliverable-resolution.txt || exit 1
```

Now **use the Write tool** to write the raw finding to the first path printed above and the resolution to the second — verbatim, no added quoting, never a heredoc. Then, as a SEPARATE Bash call (shell state does not survive between calls, so `$TRIAGE` is re-resolved):

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)") || exit 1
python3 "$TRIAGE" add-entry --kind visual-deliverable \
  --needs re-run \
  --finding-file "<absolute path CALL 1 printed, 1st>" --resolution-file "<absolute path CALL 1 printed, 2nd>" \
  >> "$MANIFEST" || { echo "⚠️ BLOCKER: add-entry failed — the visual-deliverable entry was NOT recorded." >&2; exit 1; }
```

Because the attempt is recorded, Step 7a.5 classifies it `ask` rather than re-attempting: it becomes a question, not a silent second try.

### 7a.5. Manifest triage — a draft PR is a last resort, not a deliverable (FB-0075)

This is the step between accumulating the manifest and acting on it. Without it, three unlike populations reach the human identically: items the agent could have resolved, genuine decisions written in engineer shorthand (`needs: declare + verify the criterion, or human waive` — unanswerable to a non-engineer), and items blocked on an out-of-session action. Only the third deserves a draft.

**This step NEVER halts before the PR.** The pipeline always completes and the PR is always created. That is FB-0034 (three outcomes, escalation routes into an *existing* gate) and FB-0044 (stop-before-PR is reserved for genuine one-way-doors); a mid-loop question would be a third human gate the two-gate thesis forbids. What changes is the *shape of the hand-off*, at Step 8 — not when the question is asked.

**First, ask the review and the record again.** Run both blocks every time you classify; each replaces its own earlier entries. The review's answer covers everything changed since Step 2, so a fix nobody read is an entry here rather than a ready pull request. If a lens says the code changed after it ran, go back to Step 2.2 once.

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)") || exit 1
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" verdict ${RECORD:+--record "$RECORD"} --manifest "$MANIFEST"; RC=$?
[ "$RC" -eq 0 ] || [ "$RC" -eq 3 ] || { echo "⚠️ BLOCKER: the review could not say what is open (exit $RC). Not a pass; stopping." >&2; exit 1; }
```

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)") || exit 1
WHY=$(python3 "$TRIAGE" scratch-path --name record-finding.txt) || exit 1
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
SAID=$(python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" check ${RECORD:+"$RECORD"} --for merge 2>&1); READY=$?
if [ -f "$MANIFEST" ]; then
  # -a and the C locale: one odd byte in a finding must not make grep drop every other entry.
  KEEP=$(LC_ALL=C grep -av '^- \[record\] ' "$MANIFEST"); [ $? -le 1 ] || { echo "⚠️ BLOCKER: the draft manifest could not be read." >&2; exit 1; }
  printf '%s\n' "$KEEP" > "$MANIFEST"
fi
if [ "$READY" -ne 0 ]; then
  # 1 is "not ready", anything else is "could not ask". Neither is a yes.
  printf '%s\n' "${SAID:-The feature record could not be checked.}" > "$WHY"
  python3 "$TRIAGE" add-entry --kind record --needs re-run --finding-file "$WHY" >> "$MANIFEST" \
    || { echo "⚠️ BLOCKER: add-entry failed — the record's answer was NOT recorded." >&2; exit 1; }
fi
echo "$SAID"
```

Then classify the manifest each producer appended to (the branch-scoped file `manifest-path` resolves, written via `add-entry` — see Step 2). The table is deterministic (`lib/manifest-triage.py`), keyed on `kind` — **not** your judgment, so the pass cannot be skipped by routing everything to draft:

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
BRANCH=$(git branch --show-current)
STATE=$(python3 "$TRIAGE" init-state --branch "$BRANCH")   # cache; the PR body is the durable record
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)")
# A MISSING manifest file is the common case — no producer fired, nothing to triage.
# classify treats that as an empty manifest and returns READY; it is not an error.
# Repo-local like every other flow scratch artifact (FB-0082): /tmp is one global
# namespace shared across projects, and a forked reader cannot see it at all.
FLOW_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)
[ -n "$FLOW_ROOT" ] || { echo "⚠️ BLOCKER: not inside a git repository — cannot triage the manifest." >&2; exit 1; }
FLOW_SCRATCH="$FLOW_ROOT/.flow"
# Same CWE-59 refusal as every other .flow writer — an untrusted clone can ship .flow as a
# symlink, and mkdir -p follows it. A guard at five of six sites is not a guard.
if [ -L "$FLOW_SCRATCH" ]; then
  echo "⚠️ BLOCKER: $FLOW_SCRATCH is a symlink — refusing to write flow scratch through it." >&2; exit 1
fi
mkdir -p "$FLOW_SCRATCH"
find "$FLOW_SCRATCH" -maxdepth 1 -type l -exec rm -f {} +   # a cloned branch can plant links here, and writes follow them
[ -f "$FLOW_SCRATCH/.gitignore" ] || printf '# Created by flow. Ephemeral scratch; never committed.\n*\n' > "$FLOW_SCRATCH/.gitignore"
rm -f "$FLOW_SCRATCH/triage.json"      # a planted link would be written through
python3 "$TRIAGE" classify --entries-file "$MANIFEST" --state-file "$STATE" --branch "$BRANCH" > "$FLOW_SCRATCH/triage.json"
jq -r '.verdict, .counts' "$FLOW_SCRATCH/triage.json"
```

Three classes come back:

- **`auto`** — a resolution is prescribed and has not been attempted. Only `visual-deliverable` qualifies, and §7a above already attempts it, so an `auto` here means the attempt has not run: run it (§7a's ordered sequence), record it, re-classify. **One attempt.** A failed attempt **demotes to `ask`** — never to a silent draft, and never to a second try.
- **`ask`** — a decision the human can answer now. **Draft the resolution** — the criterion, the specific candidate fix — into the entry's `candidate resolutions:` field. This is the half that answers "high-confidence recs, just do it", discharged safely: you do the work of *proposing*; the human supplies only the approval that doctrine reserves for them (Step 2's audit-coverage rule — never self-declare a criterion).
- **`blocked`** — needs an action outside this session (rotate a leaked secret, vet a dependency, or re-run the behavioral gate on a machine that has the toolchain this one lacks). Not waivable, never phrased as a question. This is what a draft PR genuinely exists for.

**Invariants the classifier enforces — do not work around any of them:**
- Clearing is not the classifier's job. Every entry carries `clears_when`; an entry leaves the manifest only when the check that produced it re-runs clean (FB-0062).
- **`residual` = every entry whose `clears_when` has not passed, minus recorded waivers — except `verify-build`, which is never subtracted.** Never a class filter: keying the draft decision on class is exactly how a failed `visual-deliverable` attempt could vanish into a ready PR.
- **No merge-ready PR on a non-PASS build** (§2, unqualified). A `verify-build` entry is never waivable-to-ready; a waiver on it is recorded and the PR **stays a draft**. If the human accepts the risk, they mark it ready on GitHub themselves — you do not.
- Fail-safe direction is toward the human: an unrecognized `needs:` verb classifies `blocked` for security/a11y and `ask` for every other kind, **never `auto`**. Likewise, if the state record cannot be recovered (a cross-session or fresh-host reconcile), `auto` downgrades to `ask` — a question is safe, a blind re-attempt is not.

### 7a.6. Create the PR

**Draft decision (mechanical):** the decision reads the triage **`verdict`** — not the raw manifest, not a class, and **not manifest emptiness**. `verdict == READY` → a normal ready PR. Anything else → a **draft** (`gh pr create --draft`). (Keying on emptiness is what would let a waived `verify-build` entry flip a non-PASS build to merge-ready; the verdict already encodes every exemption.) Draft status is the signal the merge gate trusts; a not-ready PR can never *look* ready.

**Render the body. Never write it by hand.** It opens with the decision and the picture. Everything else is one folded block whose summary line is the verdict: the not-ready list, your detail, the test plan, anything waived, the record's step table, which flow ran, and the lessons Step 4c saved.

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
# The checks haven't run before the PR exists, so the first body says they are pending. §7a.7 renders it again.
CI=ci-pending; PR=""; OLD=""       # after §7a.7: its state (pass, ci-failing, ci-pending or ci-unknown), and the PR's link
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
if [ -n "$PR" ]; then
  # The live body holds answers given in an earlier session. Rendering without it would ask them again.
  VPB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"; [ -f "$VPB" ] || VPB="plugins/flow/skills/ship/lib/verify-pr-body.sh"
  . "$VPB" && flow_fetch_pr_state "${PR##*/}" && OLD="$FLOW_PR_BODY_FILE" || { echo "⚠️ BLOCKER: the live PR body could not be read." >&2; exit 1; }
fi
python3 "$PB" body --ci "$CI" ${PR:+--pr "$PR"} ${OLD:+--pr-body "$OLD"} ${RECORD:+--record "$RECORD"} \
  || { echo "⚠️ BLOCKER: the body was refused (reason above). Fix the input; don't write the body by hand." >&2; exit 1; }
```

It prints the file it wrote. It refuses to say "safe to merge" unless triage has nothing open, the checks passed, and the review is clean or the person answered everything it found. A check that never ran has nothing to answer. The test plan keeps the renderer's stamp (§7b checks it), an unchecked box is a real gap, and the version rows report without gating (FB-0107). On a project with nothing to run, the test plan's fallback block is expected.

**LOCAL-ONLY**: `gh pr create --base $BASE_BRANCH --title "<title>" --body-file <the file it printed>` (add `--draft` iff `verdict != READY`; if this PR depends on another open PR its base is *that PR's branch* — see workflow.md § "Stacked PRs"). Keep the title under 50 characters: two lines on a phone. A longer one pushes the picture off the first screen.

> **After the create, read-back-verify (FB-0067).** A create can still land a body you didn't intend. Source the helper and call `flow_verify_pr_write "$N" --expect "## What you need to decide"`, plus `--forbid "🚫 NOT READY TO MERGE" --want-draft false` when `verdict == READY`, or `--expect "🚫 NOT READY TO MERGE" --want-draft true` otherwise. **Key on the verdict, not on manifest emptiness.**

**PR-OPEN**: push the new commits and render the body again with the same block, `CI=ci-pending` and `PR` set, so an old "safe to merge" comes down while the new commits are checked. If the body is refused, make the PR a draft (`gh pr ready --undo <num>`) before you fix the input: the old body is still up. If `verdict != READY`, make sure the PR is a draft (`gh pr ready --undo <num>`); if `verdict == READY`, `gh pr ready <num>`. Key on the verdict, never on manifest emptiness.

**Every body/draft write on the PR-OPEN path is read-back-verified (FB-0067).** This path is where the recurring bug bit: the manifest scrub + `gh pr ready` is coupled to a full re-ship, and a masked write left a ready PR carrying the manifest. So each write is its own checked statement, followed by `flow_verify_pr_write` (source the helper per the § "gh resilience" read-back block above):
- **`verdict == READY` → scrub + ready:** write the manifest-free body, run `gh pr ready <num>` (with the projectCards→`markPullRequestReadyForReview` fallback if it errors), then `flow_verify_pr_write "$N" --forbid "🚫 NOT READY TO MERGE" --want-draft false`, the exact assertion that would have caught the original silent failure.
- **`verdict != READY` → refresh + draft:** write the refreshed block, ensure draft, then `flow_verify_pr_write "$N" --expect "🚫 NOT READY TO MERGE" --want-draft true`.
- **Body-only refresh (manifest unchanged):** after the edit, `flow_verify_pr_write "$N" --expect "<a stable substring you just wrote>"` so a no-op write can't pass silently.

### 7a.7. CI gate — flow never calls a PR "ready" that GitHub would block (FB-0131 corollary 3, FB-0137)

Every gate above this line reads an artifact **this session produced**. A green local sweep is not CI.
Measured on #176: four pushes, **six** consecutive red CI runs, every flow gate green, the manifest
`READY`, the body saying "ready" — and GitHub reporting the PR `BLOCKED`. Nothing in the pipeline
looked, so nothing contradicted it. This step looks.

**Why it runs HERE and not earlier.** flow's CI — and most projects' — triggers on `pull_request`, so
**before the PR exists there are zero checks to read**. There is no earlier point where this condition
is answerable. The consequence is a narrow, named window: the PR is created per §7a.6's verdict and is
converted to a draft inside this step if CI is not green. The window closes before Step 8, so no human
is handed a ready-looking PR — but it is a real window, not an absence of one, and the PR body says so.

**Two different alternatives get rejected for two different reasons; do not collapse them.**
*Draft as the deliverable* — open every PR as a draft and let the human promote it — is rejected on
FB-0075: a draft PR is a last resort, not a deliverable, and this would route the green majority
through one. *Draft during the wait* — `gh pr create --draft`, block here, then `gh pr ready` on a
`PASS` verdict — is a different proposal, and FB-0075's argument does not reach it: its final state on
the green path is byte-identical to today's, and its failure direction is the safe one (a crash
mid-sequence leaves a draft, not a false "ready"). It is **not** rejected on principle; it is
unmeasured. The open question is whether `pull_request` workflows fire at all for a PR opened as a
draft — if they do not, draft-during-the-wait cannot work, because the checks it waits for would never
start. That is one ship run to measure, and it is filed in the roadmap rather than assumed either way.

**Wait with a blocking command, never a polling loop (FB-0137).** `timeout … --watch` produces the same
verdict for **zero** model turns; an agent-driven poll re-reads its own output every cycle and bills
for it. Ben's constraint — *tokens matter, lost time doesn't* — does not merely permit the blocking
form, it selects it.

```sh
# SOURCED, not executed — shell state does not cross Bash tool calls, so a verdict
# produced in one call cannot be read in the next. Sourcing puts the sequence in this
# fence by construction. Same idiom as `verify-pr-body.sh`.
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
# The helper prints its own `[ci-gate]` lines and sets FLOW_CI_VERDICT / FLOW_CI_KIND.
# Every path above leaves a verdict set; none of them leaves this step without one.
```

**The helper writes no files, deliberately.** An earlier cut staged the status JSON through
`.flow/`, which pulled in a `mkdir`, a self-ignore write, two `rm -f` unlinks and a
dangling-symlink unlink — about fourteen lines of CWE-59 defence for a file nothing read
once the block ended. A shell variable needs none of that, so the attack surface is
*removed* rather than guarded. The acquisition itself is shared with `/flow:ship-spike`
because the two copies had already drifted inside the PR that introduced them (one read
`flow.config.json` CWD-relative, silently reverting `ciWaitSeconds` from a subdirectory).
What stays per-skill is the **policy** below — which is genuinely different in the two
skills, and is the only part that should be.

`verdict` is one of three, and the third is the one the cheapest implementation gets wrong:

| `verdict` | `kind` | meaning | what happens |
|---|---|---|---|
| `PASS` | *(none)* | every reported check passed — or GitHub reports `CLEAN` with no checks configured | nothing is added; render the body again (below) |
| `FAIL` | `ci-failing` | a check is red; **GitHub itself would block the merge** | manifest entry + draft |
| `UNDECLARED` | `ci-pending` | checks have not finished. **Not failing is not passing** | manifest entry + draft |
| `UNDECLARED` | `ci-unknown` | no checks reported while GitHub reports the PR blocked, an unclassifiable check state, or `gh` unreachable | manifest entry + draft |

**On `PASS`,** render the body again with §7a.6's block, `CI=pass` and `PR` set, write it to the PR and read it back. The first body said the checks were still running; this one asks for the merge.

**If `FLOW_CI_VERDICT` is not `PASS`, add the entry and re-run the draft decision.** The finding arrives as a
**file**, like every other producer (Step 2) — never a shell argument, never a heredoc:

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" scratch-path --name ci-finding.txt --name ci-resolution.txt || exit 1
```

Now **use the Write tool** to write the raw finding to the first path printed above and the resolution
to the second — verbatim, no added quoting. The finding text is the engine's own `reason` field (it
already names the failing check, or the number of checks still running); do not re-word it, or the
fingerprint a later waiver matches on will not be the one recorded here. Then, as a SEPARATE Bash call:

Run **exactly one** of the three, the one matching the engine's `kind`. They are spelled out
separately rather than parameterised because `--needs` genuinely differs — a red check needs a code
change, while pending and unknown need another look — and because a `--kind` assembled from a shell
variable is a kind no static check can see.

```sh
# kind == ci-failing
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)")
python3 "$TRIAGE" add-entry --kind ci-failing --needs "regression fix" \
  --finding-file "<absolute path CALL 1 printed, 1st>" --resolution-file "<absolute path CALL 1 printed, 2nd>" \
  >> "$MANIFEST" || { echo "⚠️ BLOCKER: add-entry failed — the CI entry was NOT recorded." >&2; exit 1; }
```

```sh
# kind == ci-pending
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)")
python3 "$TRIAGE" add-entry --kind ci-pending --needs re-run \
  --finding-file "<absolute path CALL 1 printed, 1st>" --resolution-file "<absolute path CALL 1 printed, 2nd>" \
  >> "$MANIFEST" || { echo "⚠️ BLOCKER: add-entry failed — the CI entry was NOT recorded." >&2; exit 1; }
```

```sh
# kind == ci-unknown
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
MANIFEST=$(python3 "$TRIAGE" manifest-path --branch "$(git branch --show-current)")
python3 "$TRIAGE" add-entry --kind ci-unknown --needs re-run \
  --finding-file "<absolute path CALL 1 printed, 1st>" --resolution-file "<absolute path CALL 1 printed, 2nd>" \
  >> "$MANIFEST" || { echo "⚠️ BLOCKER: add-entry failed — the CI entry was NOT recorded." >&2; exit 1; }
```

Then **re-run §7a.5's `classify` and reconcile the PR to the new verdict via §7c** (re-render the body,
ensure draft). All three `ci-*` kinds are `CHECK_ONLY`: a waiver on any of them is recorded but never
subtracted, so the PR **stays a draft** until a check is actually observed passing. If the human accepts
the risk, they mark it ready on GitHub themselves — you do not.

**On `ci-failing`, PROPOSE the fix — do not apply it.** A red `evals` or typecheck job is usually a
real, cheap defect, and it is tempting to let this gate author the fix, commit it and push. It must
not. Read the failing job's log, diagnose it, and **draft** the change into the manifest entry's
`candidate resolutions:` field — exactly the shape a `coverage` gap already takes: *here is what is
red, here is what I would change, approve it or tell me otherwise.* You do the work of proposing;
the human supplies the approval.

**Why this is not symmetrical with §7a's bounded attempt, even though it looks like it.** §7a
re-runs a *capture* — it produces an artifact that was missing. This would write to the human's
branch to change what the code *does*, from inside the gate that is deciding whether that code is
ready. That is the permanence-and-risk category `.claude/rules/general.md` § Autonomous work
guardrails reserves for an explicit decision, and every other auto-fix in this pipeline is
proposal-only for the same reason. A gate that silently edits what it is measuring is a different
kind of thing from a gate that reports — and making it the default would be a far larger change to
flow's autonomy boundary than "read CI status" needs. If proposal-only turns out to be too slow for
a one-line fix, that is a future proposal with its own evidence, not a default to ship now.

Once the human approves, apply it through the **Step 7c reconcile fast-path** like any other
answered decision — push, re-read the checks, re-classify. Never iterate on a red check: a loop
that keeps pushing is the shape that burns a budget without converging.

### 7b. Body↔draft coherence + Test-plan provenance (FB-0067, FB-0074 — the final gate before hand-off)

After the body + draft state are settled (either path above), assert two invariants against the **live, re-fetched** body: a ready PR can never carry the NOT-READY manifest, and a published Test plan must carry the renderer's provenance stamp:

```sh
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then . "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"; else . "plugins/flow/skills/ship/lib/verify-pr-body.sh"; fi
N="<pr-number>"   # LOCAL-ONLY: the number gh pr create just returned; PR-OPEN: the existing number
flow_assert_pr_coherent "$N" || {
  echo "⚠️ [coherence] PR #$N violates the body↔draft invariant (NOT a draft, but its body still carries 🚫 NOT READY TO MERGE)." >&2
  echo "   → Fix in place: if the draft manifest is EMPTY, scrub the block from the body and confirm; if it is NON-EMPTY, re-draft (gh pr ready --undo). Then re-run flow_assert_pr_coherent." >&2
  exit 1
}
# FB-0074 — the published Test plan must have come from the renderer, not your keyboard.
# Branch on the code: 1 = a real provenance violation; anything else = the checker or gh
# could not run. Collapsing them would accuse the operator of forgery over a missing lib
# or a gh outage, and tell them to re-run the very command that just failed.
flow_assert_test_plan_provenance "$N"; TP_RC=$?
if [ "$TP_RC" -eq 1 ]; then
  echo "⚠️ [test-plan] PR #$N's '## Test plan' is not a faithful projection of the verify-build buffer — either it carries no renderer stamp (hand-authored) or its checkbox state no longer matches the stamped digest (a box was edited after rendering). Either way its checkboxes are self-assertion, not machine verdicts." >&2
  echo "   → Fix in place: re-render with ship/lib/render-test-plan.py (Step 7's own renderer call — it stamps every path, including the no-buffer fallback), re-publish the body, then re-run flow_assert_test_plan_provenance." >&2
  echo "   → Filling in the fallback block's '<how to verify>' TEXT is fine — the digest covers checkbox state, not prose. Re-typing the block or ticking a box is not." >&2
  echo "   → If this cannot be resolved here, add '[test-plan] provenance unresolvable — human-waive' to the draft manifest and open the PR as a DRAFT; do not hand off a ready PR whose Test plan you could not verify." >&2
  exit 1
elif [ "$TP_RC" -ne 0 ]; then
  echo "⚠️ [test-plan] could not VERIFY provenance for PR #$N (checker or gh unavailable, exit $TP_RC) — this is a tool failure, NOT a forgery finding." >&2
  echo "   → The Test plan is UNCHECKED, not clean. Fix the tool (is pr-coherence.py reachable? is gh authed?) and re-run; or route '[test-plan] provenance UNVERIFIED — human-waive' to the draft manifest and open as a draft." >&2
  exit 1
fi
```

`flow_assert_pr_coherent` re-fetches the live PR and runs `lib/pr-coherence.py coherence`. The invariant: **`NOT isDraft ⇒ body does NOT contain "🚫 NOT READY TO MERGE"`** (and its contrapositive — a non-empty manifest ⇒ the PR is a draft). **The `exit 1` above is load-bearing, not decorative** — a bare `|| { echo ...; }` with no exit lets the compound command return 0 regardless of whether the check failed, so the pipeline would silently fall through to Step 8 hand-off with an incoherent PR: exactly the class of bug this PR fixes, reproduced one abstraction level up in its own gate. On violation: apply the fix-in-place guidance above, re-run `flow_assert_pr_coherent "$N"` once, and only proceed to Step 8 once it exits 0. If it still fails after the fix attempt, the block above's `exit 1` halts the skill — do not hand off a PR you have not confirmed is coherent. This is the last thing Step 7 does — a ready-but-manifest-carrying PR is impossible to leave in that state through `/flow:ship`.

`flow_assert_test_plan_provenance` closes the matching hole one layer down (FB-0074). The `## Test plan` is *specified* as a non-forgeable projection of the verify-build buffer — but nothing checked that the block on GitHub actually came from `render-test-plan.py`, so a hand-written section with hand-ticked boxes read as a machine verdict.

`render-test-plan.py` stamps **every** path it emits — machine-judged, self-report, and the no-buffer manual fallback — with `<!-- flow:test-plan-rendered -->` **plus a content digest** over the block's checkbox states. Two distinct forgeries are therefore caught: a hand-written block (no stamp), and — the subtler one — a genuinely-rendered block whose boxes were flipped afterwards (stamp intact, digest mismatch).

**Honest limit — this raises the cost of forgery, it does not make forgery impossible.** The digest is an *unkeyed* checksum whose algorithm ships in this repo, and the renderer runs in the same trust domain as anything that would forge the block: an agent that wants all-`[x]` can recompute both comment lines. What the stamp genuinely defeats is the *cheap* forgery — hand-writing the section, or flipping a box on a rendered one and leaving the comments alone — plus any post-ship hand-edit of the published body. Closing it properly needs a secret or an out-of-band channel, which flow does not have today; the residual is stated here rather than papered over.

**What it does and does not guarantee.** The stamp attests *provenance*, not passage: an honest "no behavioral gate ran" fallback carries it too. The digest covers checkbox **state and count**, deliberately not criterion prose — Step 7 above instructs you to fill in the fallback's `<how to verify>` text, so hashing prose would make the documented happy path fail its own gate. Editing the surrounding narrative is fine; ticking a box is not. Checking the re-fetched body rather than the local buffer is also deliberate — the published artifact is the one a reviewer trusts.

### 7c. Reconcile-only fast-path (when a blocker was cleared out-of-band)

The manifest lifecycle above is correct only when `/flow:ship` re-runs end-to-end. But a blocker is often cleared *outside* a ship re-run — the operator drives the sim to clear the last Unknown criterion, or **the human answers one of the Step 8 decisions** (FB-0075 — that is a first-class trigger for this path, not an edge case) — and then wants the PR to read honestly without a full pipeline pass. **Hand-editing the PR body is the wrong path** (it is exactly the write that silently failed and produced FB-0067). Instead there is a side-effect-free reconcile that only re-renders the body + reconciles draft state — no reviewers, no `/simplify`, no doc synthesis:

0. **Fetch and parse the live PR body FIRST** — before anything overwrites it. Step 1 recomputes from gate state and step 2 *writes* a new body, so by the time the old §7b read-back runs, the durable record is already gone. Read `## Waived at ship` and each entry's `already-attempted` marker out of the live body and feed them into step 1:

   ```sh
   # Use the shared fetch helper, NOT a bare `gh pr view … > /tmp/<fixed-name>`:
   # it carries the projectCards→REST fallback, checks gh's exit code rather than
   # stdout emptiness, and writes to an mktemp path (a fixed /tmp name is a
   # symlink-attack surface — CWE-377/CWE-59 — which verify-pr-body.sh refuses).
   if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then . "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"; else . "plugins/flow/skills/ship/lib/verify-pr-body.sh"; fi
   TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
   flow_fetch_pr_state "$N" || exit 1
   python3 "$TRIAGE" state --branch "$(git branch --show-current)" --body-file "$FLOW_PR_BODY_FILE"
   ```

   The `/tmp` state file is a same-session cache; **the PR body is the durable record** (it travels with the branch, across sessions and hosts). If neither is recoverable, the classifier refuses to emit `auto` — a question is the safe direction.
1. Recompute the draft manifest from the current gate state (both of §7a.5's first two blocks, and §7a's visual-deliverable check) then **subtract recorded waivers** (step 0). Without the subtraction a recompute re-adds every entry the human just answered, and the manifest can never empty. A waiver is honored **only on an exact `(kind, finding)` fingerprint match** against an entry in this same recompute: an ambiguous or partial match is not subtracted, so an over-greedy body parse can never remove a real blocker. A `verify-build` waiver is never subtracted at all.
2. Render the body again with §7a.6's block, `CI` and `PR` set, and write it as a checked statement. That block reads the live body itself, so step 0's answers carry over.
3. Reconcile draft state — **keyed on the triage `verdict`, not on manifest emptiness**: `verdict == READY` → scrub + `gh pr ready`; anything else → refresh + ensure draft. Keying on emptiness is how a waived `verify-build` entry could flip a non-PASS build to merge-ready; the verdict already encodes every exemption.
4. Read-back-verify (`flow_verify_pr_write`) and run **both** §7b asserts — `flow_assert_pr_coherent` *and* `flow_assert_test_plan_provenance` (a reconcile re-renders the Test plan, so its digest changes and must be re-verified).
5. **If the post-reconcile residual is still non-empty, ask the next one** with Step 8's block. Round two gets the same message as round one.

Invoke it as a scoped `/flow:ship` (state "reconcile the PR body to current gate state — no reviewers/doc-synthesis") so the reconcile is one command and a blocker is never cleared by a silent hand-edit.

## 8. Hand off

The last message asks for the decision. Never a bare PR URL: it costs the person a round-trip to find out what you want (FB-0075).

```sh
PB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py"; [ -f "$PB" ] || PB="plugins/flow/skills/ship/lib/pr-body.py"
CI="<pass, ci-failing, ci-pending or ci-unknown, from §7a.7>"; PR="<the pull request's link>"
RECORD=""   # stays empty unless the record is a page or in this conversation: then, the file you copied its text into
# The live body holds answers given on another machine. Without it, this would ask them again.
VPB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"; [ -f "$VPB" ] || VPB="plugins/flow/skills/ship/lib/verify-pr-body.sh"
. "$VPB" && flow_fetch_pr_state "${PR##*/}" || { echo "⚠️ BLOCKER: the live PR body could not be read." >&2; exit 1; }
python3 "$PB" handoff --ci "$CI" --pr "$PR" --pr-body "$FLOW_PR_BODY_FILE" ${RECORD:+--record "$RECORD"}
```

Send what it prints as it is. It asks one thing: the first open item, or the merge when nothing is open. The rest are listed in the PR, or in the message itself when the PR has none of flow's text in it, and each answer brings the next question. The picture, and the "Waiting on you" list from the record, are already in it. When the person answers from another chat (an orchestrator), send it there and set `to` in the input.

The record's `Next` line already holds the question (§6), so it stays on every "Waiting on you" list until it's answered. Push a new one only when the question changed: a push starts the checks again.

**"Merge anyway"** answers only the question about code nobody read. Quote it under Decisions in the record, push, and give them the link. Leave the PR a draft: they mark it ready and merge it themselves.

**When the user answers, resolve it immediately via the Step 7c reconcile fast-path** — apply the answer, record any waiver, recompute, re-render, and `gh pr ready` once the verdict is `READY`. A waiver is honored only on an exact `(kind, finding)` fingerprint match, so the finding text must arrive verbatim — which means it arrives as a **file**, exactly like every other producer (Step 2):

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" scratch-path --name waive-finding.txt || exit 1
```

Now **use the Write tool** to write the entry's finding text — copied verbatim from the manifest line being waived — to the ONE path printed above. (`waive` has no resolution field, so this site resolves a single path.) Never a heredoc, never a quoted argument (Step 2). Then, as a SEPARATE Bash call:

```sh
TRIAGE="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/manifest-triage.py"; [ -f "$TRIAGE" ] || TRIAGE="plugins/flow/skills/ship/lib/manifest-triage.py"
python3 "$TRIAGE" waive --branch "$(git branch --show-current)" --kind <kind> \
  --finding-file "<the absolute path CALL 1 printed>"; RC=$?
# exit 2 IS a failure (the file was missing/empty/symlinked — nothing was recorded): stop.
# exit 3 is NOT: the waiver WAS recorded but matches no current entry — check the finding
# text is verbatim, or that --branch is right.
[ "$RC" -eq 0 ] || [ "$RC" -eq 3 ] || { echo "⚠️ BLOCKER: waive failed (exit $RC) — the waiver was NOT recorded." >&2; exit 1; }
```
 Not a hand-edit, and not a second full ship run. A `verify-build` entry is the one exception: a waiver on it is recorded and the PR stays a draft — if the user accepts the risk, they mark it ready themselves.

If nobody answers (an unattended autonomous-loop run), nothing is wedged: the draft stands, and its manifest is now written so the next action is an approval rather than authoring.

If your project has a dev-server skill (e.g., a `/link`-style skill), invoke it now and include the URL so the user can verify in-browser before they review. Flow itself does not bundle a dev-server skill — that's deliberately project-shaped.

**Do not merge.** Do not approve. Do not run `gh pr merge`. The user handles merging.

## Gotchas

- **Untracked files are invisible to `git diff`.** Use `git ls-files --others --exclude-standard` and hand the list to reviewers.
- **Don't double-document.** If a prior review step already updated the history entry or the record for this work, don't duplicate — extend.
- **Reviewers can be confidently wrong.** Spot-check findings before fixing.
- **Scope creep is the failure mode.** A reviewer suggestion that expands scope is a FOLLOW-UP for the history entry, not a blocker.
- **Typecheck is cheap.** Run the configured `typecheckCmd` after any code fix from review; it catches the silly mistakes. The loud-warning pattern (above) exists so an unset slot can't silently no-op — set the slot or accept the no-typecheck risk explicitly.

## Config slots (narrative — JSON Schema lands PR 2)

| Slot | Default | Used by |
|---|---|---|
| `flow.config.json.defaultBranch` | falls back to `git symbolic-ref` then literal `main` | Step 1 (NOTHING-TO-SHIP check), Step 7 (PR base) |
| `flow.config.json.preflightCmd` | unset → loud warning, never silent | Step 1c (bounded-retry mechanical preflight, N≤3) and the review's `tests` line |
| `flow.config.json.sourceFilePatterns` | covers common source/config extensions | the review stage and Step 1c (docs-only early-exit) |
| `flow.config.json.typecheckCmd` | unset → loud warning, never silent | Step 3 (post-reviewer-fix one-shot re-check) |
| doc slots (`historyPath`, `feedbackPath`, `changelogPath`, `planPath`, `specPath`, `roadmapPath`) | `dev-docs/<name>` | the Step 5 table; Step 4a (`feedbackPath`); Step 5b (`historyPath`, `changelogPath`). `planPath` locates the folder of feature records beside it |
| `flow.config.json.verifyFindingsPath` | `.flow/verify-findings.json` | Step 4a (FB candidates) + Steps 5c and 7a (is it visual?) + Step 7 (`lib/render-test-plan.py` renders the `## Test plan`) |
| `flow.config.json.lastHarvestedPath` | `~/.claude/plugins/data/flow/contributions/last_harvested.json` | Step 4c (lesson-harvest watermark; only new transcript since last harvest is analyzed) |
| `flow.config.json.contributionsQueuePath` | `~/.claude/plugins/data/flow/contributions` | Step 4c (enqueue target) + `/flow:contribute` (drain source) |
| `flow.config.json.flowRepoPath` | unset → `/flow:contribute` disabled | Step 4c (flow-repo nudge) + `/flow:contribute` (run-from guard + PR target) |
| `flow.config.json.contributionThreshold` | `0.6` | `/flow:contribute` (auto-include vs hold cutoff) |
| `flow.config.json.ciWaitSeconds` | `600` | Step 7a.7 (how long the CI gate BLOCKS waiting for GitHub's checks to settle; `0` = read once, do not wait. A timeout yields `ci-pending`, never a pass) |

Consumer projects typically override the `*Path` slots to `core-docs/<name>.md` since they keep their own project docs under `core-docs/`. Flow's own dev-tracking lives under `dev-docs/` to leave `core-docs/` free as a name that consumer-template-shipped scaffolding uses.
