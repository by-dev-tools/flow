---
name: gate
description: >
  Classify one gate decision and format it. Plan gate — four axes (stakes,
  reversibility, confidence, taste); all four green and the orchestrator may
  approve, any one red goes to a human, and an undeclared axis counts as red.
  Merge gate — a script reads the owner's setting and the diff, and answers "human"
  or, where they allowed it, "flow". Runs the ships-or-paperwork test BEFORE escalating, and
  formats what survives with recommendation, confidence, justification and a
  return address. Use on "/flow:gate", "can I approve this plan?", "should this
  escalate?". CLASSIFIES AND FORMATS ONLY — it never merges.
disable-model-invocation: false
allowed-tools: Read, Grep, Glob, Bash, Write
---

# Task: decide what you may decide, and make what's left cheap to answer

Two human gates are the product: **one pre-execution gate** — plan approval, or **prototype approval** when `/flow:prototype` routes a UI change down D1's prototype-first path — and merge. Exactly one of the two shapes, never both and never neither. This skill does not remove either gate, and it does not decide *which shape* the pre-execution gate takes (`prototype-gate.py trigger` does); it decides **who holds** whichever one applies. It makes **who holds each one a function of the decision's properties**, so low-stakes reversible work stops costing human attention while high-stakes, irreversible or taste-laden work still requires it.

**Why this is code and not a paragraph:** a wrong answer here fails *silently*. An axis mis-read as green auto-approves a plan that should have escalated, and nothing downstream reports it — the work just proceeds with one fewer human in the loop than the policy promised. So the combination rule is a truth table with fixtures, and **every undeclared axis counts as red.** There is no input meaning "couldn't tell, proceed anyway".

**What stays yours:** whether a change is genuinely reversible, and whether it is a taste call. Those are judgment, this skill takes them as declared inputs and refuses to guess them. Stakes is computed for you.

**Deletion criterion (FB-0088):** delete when two consecutive audits show these classifications never diverge from the human's, which retires the audit log and with it the main job.

## 0. Run the ships-or-paperwork test FIRST

Before classifying anything, ask whether the choice changes **behaviour**, a **consumer surface**, or a **gate verdict** — or only *where something gets written*.

```sh
ROOT=$(git rev-parse --show-toplevel 2>/dev/null); { [ -n "$ROOT" ] && [ -d "$ROOT" ]; } || ROOT="${CLAUDE_PROJECT_DIR:-}"
[ -n "$ROOT" ] && cd "$ROOT" || { echo "[gate] ROOT-UNRESOLVED — nothing ran."; exit 0; }
python3 "${CLAUDE_PLUGIN_ROOT}/skills/gate/lib/gate-classify.py" ships-or-paperwork \
  --changes-behavior <yes|no> --changes-consumer-surface <yes|no> --changes-gate-verdict <yes|no>
```

`paperwork` ⇒ **resolve it yourself.** If the diff is identical either way and the question is documentation placement or wording, escalating spends the scarcest resource in the system on a decision with no outcome attached. This was earned: an escalation offering a "declare vs waive" choice turned out to produce a byte-identical diff either way, and the human's reply was to ask what was actually being asked of them.

The asymmetry makes the test safe to get slightly wrong: guessing "paperwork" when it was "ships" produces a call the human can still reverse at the merge gate; guessing "ships" when it was paperwork is a guaranteed waste with no upside. When genuinely unsure, decide, act, and **mention the call in one line**.

Format compliance is not the bar. An escalation can carry options, a recommendation, a confidence and a rationale and still be worthless to receive.

## 1. The plan gate — four axes, all four must be green

```sh
# `mkdir -p` first: `2>/dev/null` covers git's stderr, not the SHELL's, so on a
# checkout without .flow/ the redirect itself fails, the file is never written, and
# the stakes axis reads `unknown`. That never approves, which is the safe direction,
# but it stops the plan for nothing until you declare the axis.
# The symlink refusal is the same CWE-59 guard every other .flow writer carries:
# `.flow` is an ordinary repo path, so an untrusted clone can ship it as a symlink
# and `mkdir -p` would follow it, landing writes outside the repo.
[ -L .flow ] && { echo "⚠️ BLOCKER: .flow is a symlink — refusing to write scratch through it." >&2; exit 1; }
mkdir -p .flow
# Guard the FILES too, not only the directory. An untrusted repo can commit
# `.flow/<name>` as a tracked symlink to ~/.bashrc or ~/.claude/settings.json; `.flow`
# itself is then a perfectly real directory git just created, so a directory-only check
# passes and the redirect below follows the link — writing agent-composed text into an
# attacker-chosen file. One check over the whole directory covers every write site here
# and any added later.
find .flow -maxdepth 1 -type l | grep -q . && { echo "⚠️ BLOCKER: .flow contains a symlink — refusing to write scratch (a committed .flow/<name> link would redirect this write outside the repo)." >&2; exit 1; }
git diff --name-only origin/HEAD...HEAD > .flow/gate-files.txt 2>/dev/null
python3 "${CLAUDE_PLUGIN_ROOT}/skills/gate/lib/gate-classify.py" plan \
  --files-file .flow/gate-files.txt \
  --reversible <yes|no> --confidence <high|medium|low> \
  --critique-verdict <approved|redirect|findings> --taste <low|high> \
  [--prototype-attached] | tee .flow/gate-plan.json
```

| Axis | Green means | Why it is on the list |
|---|---|---|
| **Stakes** | the diff touches no `sensitivePaths` entry | a wrong version there fails *silently*, is *exploitable*, or is a *one-way door* |
| **Reversible** | a plain `git revert` fully undoes it — no migration, no external side effect | a two-way door is cheap to get wrong |
| **Confidence** | the plan's own verdict is HIGH **and** the plan critique returned APPROVED with no open MEDIUM/LOW assumption | reuses existing signal; introduces none |
| **Taste** | a correct answer exists and is checkable by tests or critique | not a visual / UX / product call |

**Carve-out, always human:** a plan gate with a **prototype attached**. The prototype *is* the high-taste artifact, so the four axes do not get to override it.

This is an extension of the existing autonomy bar and of "a positive PASS, not the absence of failure" — a policy over the gates the loop already has, not new machinery.

## 2. The merge gate — a script decides, from the setting and the diff

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/gate/lib/gate-classify.py" merge
```

It takes no input, so nothing you or a file says changes the answer. It reads what the branch has committed:

- **`flow`** when the owner lets flow merge and nothing in the diff has to wait. `kind` says which bar comes next. For `docs`, `ship.py merge` asks this again, checks GitHub's checks and the review, and merges. For `code` it also wants a plan with every assumption HIGH and a fresh read that passed, no open question, and one fresh reader's answer.
- **`human`** for everything else, with the reason and, in `clears`, what would change it. Sensitive paths wait, and so do rules, commands and prompts, pages that tests read, whatever loads itself into a session (`CLAUDE.md`, a file it imports, a plugin's hooks), a license, a dot file and a tool's own folder. Skills and agents wait too, unless the owner set `skillsMergeThemselves`.

**Reversible and taste come from the fresh reader here, never from you.** It gets the plan's goal and the diff, and not the pull request, the record or a word of yours. It can send the pull request to a person. It can't approve one: everything else has to hold first. The only way around the bar is `ship.py merge <number>`, once the person typed "merge <number>".

The owner says so with `"whoMerges": "flow"` in `flow.config.json`, or with this exact line in a profile kept in a file outside the repo: `- Merging: flow`. Without either, the answer is always `human`.

## 3. Log the classification

Every call — approved or escalated — writes its `audit_line` under `## Decisions` in the feature record of the branch it is about:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path || echo "⚠️ [gate] the record could not be resolved, so the gate decision has nowhere to be logged."
```

**In the record, not a new store.** State that is duplicated into a maintained ledger goes stale: a dispatch ledger with a status column was measured wrong within minutes of being written. The record is already reviewed, already in git, and already the place decisions are recorded.

## 4. Format what escalates — and give the answer somewhere to go

**Run this FIRST — before the Write tool call below, not after it.** §4 is reachable without step 1 (merge mode and the rule-7 check both land here), so it needs its own scratch preamble; and a guard placed after the write it protects is decoration. One of three guarded sites is not a guarded skill.

```sh
[ -L .flow ] && { echo "⚠️ BLOCKER: .flow is a symlink — refusing to write scratch through it." >&2; exit 1; }
mkdir -p .flow
# Guard the FILES too, not only the directory. An untrusted repo can commit
# `.flow/<name>` as a tracked symlink to ~/.bashrc or ~/.claude/settings.json; `.flow`
# itself is then a perfectly real directory git just created, so a directory-only check
# passes and the redirect below follows the link — writing agent-composed text into an
# attacker-chosen file. One check over the whole directory covers every write site here
# and any added later.
find .flow -maxdepth 1 -type l | grep -q . && { echo "⚠️ BLOCKER: .flow contains a symlink — refusing to write scratch (a committed .flow/<name> link would redirect this write outside the repo)." >&2; exit 1; }
```

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/gate/lib/gate-classify.py" format \
  --decision-file .flow/gate-decision.json [--plan-result .flow/gate-plan.json]
```

Write the JSON with the **Write tool**, never as a shell string: `title`, `recommendation`, `confidence`, `justification`, `originating_session` and `other_threads[]`. For a plan, pass `--plan-result`, the file step 1 wrote; otherwise add `yours`: why the decision is theirs (`approval`, `taste`, `fact`, `account`, `cost`, `permanence` or `risk`). Below high confidence add `only_you`: what only they can supply.

**Raise the confidence before you raise the question.** A plan held up only by its own confidence, or by an axis nobody declared, comes back to you: check the assumption, fix what the critique found, or declare the axis, then classify again. It goes out when `only_you` says what the person alone can supply. Don't force it: a decision that is theirs goes to them.

It prints the ask in the one shape every ask has (section 6 of the loop page, `skills/flow/SKILL.md`), and ends with everything else that waits on them. **Send it as it is.** It refuses an ask with no recommendation, confidence or reason, and one with no `originating_session`: an escalation is finished only when the answer has been **relayed back** to the worker that raised it, from this seat.

When the human answers, relay it back yourself — that is the return leg, and it is a command, not an intention:

```sh
# Write the answer to a file first; it is prose about code and carries backticks.
python3 "${CLAUDE_PLUGIN_ROOT}/lib/dispatch_backend.py" \
  render sendMessage --set session=<originating_session> --set messageFile=.flow/gate-answer.md
```

Then run the rendered command. If `sendMessage` is unconfigured the renderer says so loudly — deliver the answer by hand and say that you did, rather than letting the decision stop here.

The approval authority stays with the human. The *interaction surface* stays here.

## 5. One decision at a time

Ask the most pressing one. `other_threads` names the other live work in one line, and the list at the end of the message holds the other decisions. Never several asks at once, and never silence about the rest.

## What this skill will not do

It does not merge, and it contains no code path that could. It does not approve on the human's behalf when any axis is red. It does not invent the reversibility or taste axes when you have not declared them — it marks them unknown, which never approves, and hands the decision back to you to declare them.
