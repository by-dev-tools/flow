---
name: spawn
description: >
  Dispatch one worker: admission-control the item against open branches and PRs,
  route model + effort from the job-shape table and LOG THE WHY, render the
  dispatch brief, create the workspace through the dispatchBackend adapter with
  the brief as its first message, and instruct the new agent's first action as a
  named flow skill. Work touching sensitivePaths is floored to the top tier — the
  predicate computes it for you rather than leaving it to memory. Use on "/flow:spawn", "dispatch a
  worker", "spin up a workspace for X". Never merges.
disable-model-invocation: false
allowed-tools: Read, Grep, Glob, Bash, Write
---

# Task: dispatch one worker, and leave an audit trail you can tune against

**This wraps a checklist and a table; the judgment stays yours.** Which item to dispatch, whether it is ready, and what "done" means are your calls. What this pins down is the part that has measurably gone unapplied: a fleet was found running **4 of 4 workers on the top tier — including a parked one doing nothing — with no dispatch logging a `model · effort · why` line at all.** Specified, believed effective, never applied.

**Deletion criterion (FB-0088):** delete when two consecutive routing audits show the `model·effort·why` line is emitted correctly *without* this skill (the practice stuck), or when the backend gains a typed dispatch API that carries the brief contract itself.

## Before Step 0: choose the primitive — workspace or subagent

*Deliberately unnumbered.* Other text cites this skill's existing steps by number (`/flow:spawn`
step 1's uniqueness check, the field manual) and this section is new, so it does not take a
number — renumbering the rest to fit it is the fan-out-contradiction class (`.claude/rules/general.md`
§ Consistency item 2) for no gain. This skill creates a *workspace*; the question below is whether
the job in front of you needs one at all, before you reach Step 0.

| Signal | Primitive |
|---|---|
| Needs its own branch/PR, an independent `/flow:ship` pipeline, or must outlive this session | **Workspace** |
| Needs its own distinct **installed-plugin state** (a Claude Code install is machine-scope, not session-scope) | **Workspace** |
| Read-mostly, single-purpose, finishes inside the calling session's own turn, touches no shared install state | **Subagent** |

**Measured, not assumed** (`dev-docs/research/2026-10-efficiency-audit.md` §5): `/flow:staff-review`'s
four parallel lenses are already a correctly-provisioned subagent fan-out — no change needed there.
A probe suite that reinstalls a specific flow plugin snapshot per arm could not have been subagents
without clobbering the parent's or a sibling's own install; several arms of that same suite that did
*not* reinstall anything ran as workspaces anyway, paying a real bootstrap tax for no reason the
table above would have required.

**The nuance the table alone doesn't carry: a subagent's output lands directly in the calling
session's own context** — there is no separate thread to inspect later. On a short-lived caller
this is free; on a long-lived seat like the orchestrator it compounds exactly like unscoped Bash
output does (§3 of the same audit: 865,545 characters of raw tool output over 22 days, against only
5 subagent dispatches in the same window). So the table is necessary but not sufficient — scope a
subagent dispatch to return a short, structured result (the staff-review-lenses pattern), not "go
explore broadly and report everything back," which would just relocate the Bash-output problem into
the Agent tool instead of fixing it.

## 0. Resolve the backend

```sh
ROOT=$(git rev-parse --show-toplevel 2>/dev/null); { [ -n "$ROOT" ] && [ -d "$ROOT" ]; } || ROOT="${CLAUDE_PROJECT_DIR:-}"
[ -n "$ROOT" ] && cd "$ROOT" || { echo "[spawn] ROOT-UNRESOLVED — nothing ran."; exit 0; }
python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/dispatch_backend.py" check 2>&1 || true
```

If `createWorker` is absent or invalid, **stop and say so**: render the brief anyway, hand it to the human, and state plainly that no workspace was created. A dispatch that silently did not happen is the worst outcome available here.

## 1. Admission control — before anything else

```sh
# Ref-only round trip; no `git fetch` first (its objects would be read by nothing).
git ls-remote --heads origin | sed 's|.*refs/heads/||' | grep -i -- "<item-slug>" || echo "no branch for this item"
gh pr list --state open --json number,title,headRefName --limit 60 2>/dev/null || \
  echo "[spawn] ⚠️ gh unavailable — open-PR check NOT performed; say so."
```

Then the two checks a script can make. Count the running workers from `listWorkers` (step 0 says whether that verb resolves), leaving yourself out; if you cannot count them, omit `--workers` rather than guess.

```sh
# Same scratch preamble as every other .flow writer — the mkdir (the shell's own
# redirect fails without it) and the CWE-59 symlink refusal. Both sites in this
# skill get it; fixing one of two identical redirects is the fan-out class.
[ -L .flow ] && { echo "⚠️ BLOCKER: .flow is a symlink — refusing to write scratch through it." >&2; exit 1; }
mkdir -p .flow
# Guard the FILES too, not only the directory. An untrusted repo can commit
# `.flow/<name>` as a tracked symlink to ~/.bashrc or ~/.claude/settings.json; `.flow`
# itself is then a perfectly real directory git just created, so a directory-only check
# passes and the redirect below follows the link — writing agent-composed text into an
# attacker-chosen file. One check over the whole directory covers every write site here
# and any added later.
find .flow -maxdepth 1 -type l | grep -q . && { echo "⚠️ BLOCKER: .flow contains a symlink — refusing to write scratch (a committed .flow/<name> link would redirect this write outside the repo)." >&2; exit 1; }
printf '%s\n' <each glob this worker will own> > .flow/spawn-globs.txt
python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/skills/spawn/lib/admission.py" \
  --globs-file .flow/spawn-globs.txt --workers <N running now>
```

**`REFUSED` (exit 1) means do not dispatch**: hold the item, and report which worker or PR it waits for. `not verified` lets the dispatch go ahead, and the step 6 report must carry that line in those words. The cap is 3 workers. The overlap check compares this worker's globs with the files every open PR changes. *Deletion criterion:* both go if the host enforces concurrency and file overlap itself.

Two checks remain yours:

- **Already in flight?** A branch or open PR for the item means you are about to dispatch a duplicate.
- **Rate window near exhausted?** Under one subscription every worker draws on **one** budget: N workers exhaust it ~N× faster and the *whole fleet then stalls at once*. Hold the queue rather than dispatch into a near-empty window.

## 2. Route `model · effort`, and log the why

**Effort is a bigger lever than model tier.** Tier sets price *per token*; effort sets *how many tokens*. A strong model at low effort routinely costs less than a weak model at high effort, because a weak model flails and **flailing in an agentic loop is billed**. So the first question is not "can this be cheaper?" but "what does this job actually need?"

This is **right-sizing, not rationing.** Three failure modes, and the second and third are worse:

- **Over-spending** — everything on the top tier by default rather than by decision.
- **Under-dispatching** — holding back a legitimate parallel worker to conserve budget. That trades throughput, the scarce thing, for tokens, the cheap thing. **Never decline a worker that has real work for budget reasons; right-size it instead.**
- **Capacity-shifting** — downshifting one job's model or effort to free shared capacity for a DIFFERENT job, the mirror image of under-dispatching. Named because it was measured in a live dispatch brief, not hypothesized.

Measured (`dev-docs/research/2026-10-efficiency-audit.md` §4):
*"It's reversible, and the program's one critical-path worker needs the account's capacity."*
Route each job by what **that job** needs — the table below, not a neighbor's workload. If the
account is genuinely out of room, that is this skill's own step 1 admission-control call ("rate
window near exhausted? ... hold the queue"), made **explicitly** as a queue decision, never a
silent per-job effort cut dressed as routing judgment. Ben's own priority, stated directly
(2026-10-05, `research/orchestrator-field-manual.md` § 3): token efficiency matters, but neither
overage nor a tier change is this skill's call to propose — a capacity shortfall is a human
decision, not a routing-table workaround.

| Job shape | Model | Effort |
|---|---|---|
| Orchestrator — triage, approvals, merge checks, dispatch | top-tier, long-context | medium |
| Feature work, full loop | top-tier, long-context | high |
| One-way door / architecture / **gate machinery** | top-tier (or the reasoning-heaviest available) | xhigh–max |
| Bug fix with a known repro + failing test | upper-mid tier | medium |
| Docs, changelog, doc-currency | mid-tier | low |
| Mechanical sweep — low-stakes repos only | small/fast tier | low |
| Spike / research | upper-mid tier | medium–high |
| Adversarial second opinion | a *different vendor's* frontier model | high |

**Why the orchestrator gets the top tier.** The seat judges on the human's behalf: it approves the plans `/flow:gate` lets it, checks merges before the human decides, and catches workers' mistakes, so a cheap orchestrator is a false saving. Anthropic's [published multi-agent pattern](https://www.anthropic.com/engineering/multi-agent-research-system) is a strong lead with cheaper workers. Save tokens on the seat with **a fresh context**: rotate it with `/flow:handoff`. Use low effort only for pure relay turns, and count the cost: changing effort mid-session breaks the prompt cache (below).

> **Tiers, never model ids — a host-agnosticism decision, not shorthand.** A literal roster is a host-specific token and would fail the same bar that keeps the backend behind a config slot; it also rots quietly and then routes *everything* wrong. Resolve tiers to your host's ids **at dispatch time**.
>
> **Refresh criterion (FB-0088):** re-derive the tier→id mapping whenever your host's roster changes (a hash of its model list is the cheap tripwire) **and** on a 60-day backstop regardless, since pricing and effort guidance move without the roster changing. Remediation stays manual: a policy that auto-updates from scraped docs rots quietly and then routes everything wrong.

**Escalation rule — start one tier down, let evidence promote, re-dispatch rather than grind.** This is for workers; the orchestrator starts at its row. The loop already emits the promotion signals: a LOW-confidence assumption, a plan critique that returns REDIRECT, a verification that returns Unknown, or two loops on one failure. **A stuck cheap worker burns more than a fresh strong one, and a fresh context is worth more than a persuaded one.** Promotion is a *re-dispatch*, never a mid-session switch — changing model or effort mid-conversation breaks the prompt cache and forces a full re-prefill.

Fast mode is nearly always wrong for a worker: more speed at more cost, and nobody is watching an unattended worker.

### The one hard floor — enforced, not remembered

```sh
# Written in step 1.
python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/sensitive_paths.py" --globs-file .flow/spawn-globs.txt
```

Note `--globs-file`, not `--files-file`: you hold *owned globs*, the gate holds a *changed-file list*, and one predicate asked two different questions has two correct answers. So spawn's input is **normalised** (globs expanded against tracked files) rather than the predicate overloaded. A glob matching nothing today is reported loudly — "matches nothing yet" is not "nothing sensitive here".

`sensitive: true` ⇒ **top tier, high effort, no exceptions.** The predicate computes the verdict; complying with it is still yours to do, so read the field rather than assuming the floor applied itself. A wrong answer in gate machinery fails *silently* — a mis-classifying gate passes bad work — which is the one error class where a cheaper model's savings are not worth having. This is the same predicate the plan gate uses for its stakes axis, deliberately.

Then do **both** of these — the brief line is what the worker sees, the record is what you tune against:

1. Write the routing line **into the brief itself**.
2. Append one record per dispatch:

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
[ -s .flow/usage.tsv ] || printf 'date\titem\tmodel\teffort\twhy\towns\toutcome\n' > .flow/usage.tsv
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%d)" "<item>" "<model>" "<effort>" \
  "<one clause>" "<owned globs>" "pending" >> .flow/usage.tsv
```

**The `outcome` column is what makes this an audit rather than a log** (`landed` / `re-dispatched` / `abandoned`, filled in when the item resolves): a choice that saves 40% per turn and gets re-dispatched a third of the time is a loss. Compare **ratios between choices**, never absolutes.

This is not a ledger of live *state* — that is deleted by design, because state has an authoritative live source and a maintained copy goes stale. A decision already made does not. The file is session scratch, so `/flow:handoff` step 2 externalizes it; otherwise every rotation silently resets the trail.

**Deletion criterion (FB-0088):** delete when tiers are chosen by measurement rather than judgment, or when the host reports per-session model/effort directly.

## 3. Render the brief — and keep it under ~50 lines

The fixed contract block below is **~27 lines** before you write anything; keep **your**
per-dispatch content (Outcome, Done means, You own, Context) under ~20 more. Past that,
something in it belongs in the repo instead.

**Both numbers are measured, not estimated, and they moved once already.** They read "~30" and
"~20" until the message-label convention landed and pushed the fixed block to 35 — i.e. the
fixed part alone exceeded the stated total, and a dispatching seat was budgeting against two
false figures. Caught by review, not by the author. If you add to the contract block, re-count
it and update both numbers in the same commit; a budget nobody re-measures is the fan-out class
`general.md` § Consistency item 2 names. Everything about *how to work* already lives in the project's `CLAUDE.md`, this plugin, and the rule-skills the worker can load itself; restating it here is duplicated state that drifts. (The plugin's four rule-skills are **model-invoked**, so a worker that must follow a specific rule is better told to load it by name than left to infer it.)

Write it with the **Write tool** to `.flow/brief-<item>.md`. Never compose it as a shell string.

```markdown
# <item-id> — <title>

## Outcome
<2–4 sentences. What is true when this is done. Not how.>

## Done means
- [ ] <observable criterion>

## Routing
model · effort · why: <tier/id> · <effort> · <one clause>

## You own
write: <globs>
do not touch: <globs>          # omit this line entirely when no sibling holds anything

## Context you can't get from the repo
- <fact>                        # omit the section entirely when there are none

## Contract
- Mode: <feature | spike>. Run the loop for that mode.
- <feature only> STOP at the plan gate: write the plan, push the branch, report, end your turn.
- Surface every decision with a recommendation, a confidence (high/medium/low), and the
  justification. Never make me ask for the confidence or the why.
- Claim no numbers: history, feedback and release notes are new files named `YYYY-MM-DD-<slug>.md`.
- Ping me at <session-id> on completion, on a blocking question, and on a stall. Compose the
  message into a file and send it with the backend's message-file form — never as a quoted
  shell argument.
- **Open every message to me with `[w:<short-name>] <STATUS>` as its own first line**, where
  `<short-name>` is `<worker-short-name>` and `<STATUS>` is exactly one of `GATE` · `DONE` ·
  `BLOCKED` · `FYI` — never a fifth value. The mapping is fixed:
  completion → `DONE` · blocking question → `BLOCKED` · stall → `BLOCKED` (same next action; the body carries the distinction) · parked at a plan gate → `GATE` · no action needed → `FYI`.
  I read these on a phone, so the sender comes first and survives truncation to one line.
  **A stall and a block share `BLOCKED`, so your first body line must say which:** open it
  `waiting on: <what you need>` or `stalled on: <what you were doing>`. The status gets me to
  the message; that line tells me whether to answer you or re-dispatch you.
- **If you serve anything locally** (a dev server, a rendered report, a health check):
  Report a localhost or loopback health check in **plain text, never inside a code span** — the message channel's firewall silently drops a message carrying a loopback URL in backticks, and the identical text without them delivers.
  The send reports success and nothing arrives, so the loss is invisible from your end.
- FIRST, before anything else: confirm `<the named skill>` actually resolves in YOUR environment
  (e.g. `claude plugin details`, or attempt it and read the error). A spawned workspace only has
  the skills INSTALLED there, and an installed plugin can be several releases behind this repo —
  a skill added by an unmerged PR is not registered at all. If it does not resolve, ping me
  immediately with "SKILL-ABSENT <name>"; do NOT improvise a substitute and do NOT proceed
  silently. Then: run <the named skill>.
- Never create workspaces or sessions. Never merge.
```

**Pick `<worker-short-name>` yourself, and check it against `listWorkers` — not against step 1.**
Short-names must be unique across live workers — two workers on one label defeats the convention. Measured here: a seat labelled its own messages with a short-name already held by
a live research worker, so the human could not tell the two apart — which is the whole value of
the opener. One or two words, `[a-z0-9-]`, derived from the item rather than the branch (branch
names collide more often than items do); if the name you want is taken, qualify it rather than
reusing it.

**Step 1's sweep is the wrong instrument for this, and the first version of this rule named it
anyway.** Step 1 enumerates *branches and open PRs filtered by `<item-slug>`* — so it cannot
surface a differently-slugged live worker's name even in principle, which is exactly the
collision that was measured. A check that can only return "clean" is not a check
(`general.md` § Consistency item 4). The name is also deliberately derived from the item rather
than the branch, so the one thing step 1 greps is the one thing the name is decoupled from.
Use the verb that enumerates live workers:

```sh
python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/dispatch_backend.py" render listWorkers
```

Run the rendered command and compare your candidate against the names it returns. **If
`listWorkers` is `absent`/`invalid`** (step 0's check prints which), say so in the dispatch
report in those words — *"short-name uniqueness was NOT verified; no live-worker list was
available"* — and do **not** silently proceed as though it had been checked. An unverified
uniqueness claim and a verified one must not read identically.

## 4. Create the workspace — brief as the first message

```sh
python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/dispatch_backend.py" \
  render createWorker --set name=<worker-name> --set messageFile=.flow/brief-<item>.md
```

Run the rendered command. The renderer refuses unsafe values rather than escaping them; if it refuses, fix the value — do not hand-edit the command.

**Slugify every value you interpolate, BEFORE it reaches the command line.** The refusal above happens inside the renderer — which is one shell parse too late if you built the `--set` argument by pasting repo-derived text into this block. An item id, branch name or roadmap title taken from the repository is untrusted input; reduce it to `[A-Za-z0-9._-]` yourself and pass the reduced form. The same applies to the `usage.tsv` row's `<item>` and `<one clause>` fields, which are appended to a file, and to any `<worker-name>` derived from an issue title.

## 5. Instruct, don't remote-invoke

**You cannot reach into another workspace's process.** "A gets B to run X" works exactly one way: A creates B, and B's **first message instructs B** to run a named skill, which B then invokes in its own process. That is why this suite ships in the plugin (so B *has* the skills) and is agent-invocable (so B *can* run them with no human in the loop).

So the brief's contract names the skill B should run first. Be specific — a named skill, not "get started".

**And have B assert it exists first.** B resolves that skill from its *installed* plugin tree — not this checkout, and possibly several releases behind it; a skill added by an unmerged PR is installed nowhere. Without the assertion B receives an instruction naming a command that does not exist, and the failure is silent at both ends: B improvises, you read the ping as progress. Hence the contract's first line is a precondition with a named failure ping.

## 6. Report the dispatch — one line

Name the worker, the item, and the routing line with its why. If any backend verb was missing and a step went unperformed, say which. Apply the same communication rules as the rest of the seat: one decision at a time, recommendation + confidence + justification on anything you need answered, and classify ships-or-paperwork before escalating at all.
