# Orchestrator field manual — measurement traps and standing calls

> **Status: LIVING.** Companion to `2026-08-23-flow-cloud-workflow-plan.md` (⭐ canonical).
> That doc is the *design* of the orchestrator seat — §4.8 the job description, §4.9
> succession, §4.10 the skill suite. This doc is the *operational residue*: the specific
> ways measuring this system has produced confident wrong answers, and the standing
> resolve-vs-escalate calls a fresh seat would otherwise re-derive from scratch.
>
> - **Created:** 2026-09-12, at the succession-3 boot.
> - **Why it exists:** every item below was held as a **sandbox-local memory file** by a
>   prior orchestrator seat and passed forward only inside the transient succession brief.
>   That violates §4.9's disposability invariant in the one direction it cannot survive —
>   a sandbox-local file is recoverable from neither GitHub nor the Conductor API — so each
>   rotation re-learned these by being told, or by re-making the mistake. Writing them here
>   is §4.9 wind-down step 2 applied to knowledge rather than to artifacts.
> - **Deletion criterion** (§1 requirement 7): each trap below dies when a mechanical check
>   subsumes it. Delete the row, not the file, as each lands — an empty § is the signal to
>   delete the file.
> - **Discharged 2026-09-17 by [#157](https://github.com/by-dev-tools/flow/pull/157)** — the §4.10 orchestrator skill suite (v1.45.0), which is the
>   change that satisfies these criteria and therefore the change that deletes them:
>   **§ 1 rows T2 and T5** (`/flow:orchestrate` performs both sweeps itself — last-activity
>   rather than status, and open branches + open PRs rather than the default branch alone);
>   **§ 2 entirely** (`/flow:gate` implements the §4.8 four-axis classification, the rule-7
>   ships-or-paperwork pre-check, and rule 5's return leg); **§ 6 entirely** (`/flow:spawn`
>   applies the routing table and emits the `model · effort · why` line, and records it).
>   §§ 2a, 3, 4, 5, 7 are untouched: their criteria are unmet, and § 1's other rows survive
>   because nothing in the suite subsumes them.

## 1. Measurement traps — each produced a confident wrong answer

Every one of these returned a *clean-looking* result. That is the shared signature, and it
is the reason they are grouped rather than filed separately: **a suspiciously tidy result is
the symptom, not the reassurance.** Three separate wrong conclusions in this program shared
it — a zeroed force-push count, a transcript search that matched the orchestrator's own
question and reported PRESENT when the truth was ABSENT, and a substring search that came
back clean while two workers were rate-limited.

| # | Trap | What it looked like | What to do instead |
|---|---|---|---|
| T1 | **`conductor sql` truncates long values** — and as of 2026-09-12 returns HTTP 503 (disabled sometime before that date) | A `substr(transcript, …, 500)` search returned clean while two workers sat rate-limited | Read transcripts in ~100–150 char chunks; never conclude ABSENT from one substring query |
| T3 | **Never read git state while a git command is still running** | Reading mid-rebase on #138 showed commits apparently dropped | Wait for the command to exit. Nothing was lost; the false conclusion was one step from a destructive force-push |
| T4 | **Keep-both conflict resolution preserves content, not ordering** — and is correct *only* for append-only content | A blanket keep-both on #146 duplicated JSON keys and resurrected three deliberately-deleted files | Distinguish *deleted-by-this-branch* (`git log --diff-filter=D main..branch`) from *added-to-main-after-fork* before resolving |
| T6 | **Composing a message or commit body as a double-quoted shell string executes its backticks and `$(...)`** | A quoted source comment lost a word; a `git commit -m` with backticked command names actually *invoked* one | Use `--message-file` / `git commit -F` with a heredoc-written file. Never put prose you did not author into a shell word |

**T2 and T5 were deleted on 2026-09-17 by [#157](https://github.com/by-dev-tools/flow/pull/157)**
(the orchestrator skill suite, v1.45.0): `/flow:orchestrate` now performs both sweeps
itself — step 4 polls each worker's last-activity timestamp rather than its status, and step 3
sweeps `git ls-remote` + `gh pr list` rather than the default branch alone. Per this file's own
deletion criterion, the row dies when a mechanical check subsumes it. **T1, T3, T4 and T6 remain
because nothing in that suite subsumes them** — the dispatch adapter closes T6 for dispatch
*messages* only, not for commit bodies or for any message composed outside it, so the standing
rule below still stands.

**The shell-composition trap is not a beginner error, and priming does not prevent it.** T6
fired **four times in the single session that created this file**, among agents who had each
just finished reasoning about that exact hazard:

1. [#148](https://github.com/by-dev-tools/flow/pull/148)'s heredoc delimiter collision — a
   **refuted design**, and the reason the add-entry fast follow exists at all.
2. An orchestrator message quoting a source comment: backticks substituted, a word silently
   vanished — **silent data loss**.
3. A worker's `git commit -m` with backticked command names: substituted and *run*, invoking
   the plugin-update command that session had just agreed to defer — **unintended execution**.
   Harmless only because the substitution stripped its argument.
4. That same worker's message **reporting instance 3** — mangled by instance 3's own bug.

Note the escalation across the first three: refuted design → silent data loss → unintended
execution. Then note the fourth, which is the whole argument in one event: **the report of the
failure was destroyed by the failure it was reporting.** A hazard that corrupts its own incident
report cannot be managed by attention, because attention is exactly what it consumes and then
eats.

Note also what all four share — every author was maximally primed. This is the strongest
available argument that the fix belongs in the *interface* rather than in author discipline, and
it is first-hand rather than theoretical. **Standing rule for this seat: compose every worker
message and commit body via a file (`--message-file`, `git commit -F`), never as a quoted shell
argument.**

**Capability claims expire.** A ⚠️/OPEN marker plus a stated resolution cost is an
instruction to run the test, not a conclusion to inherit. A prior seat told the human that
cloud workspaces could not use `RunLocalCommand`, by reading §2.4's *working assumption* as a
*finding*; the capability exists and the test took minutes. `.claude/rules/documentation.md`
§ "Recorded rejections" already says this — it applies to the plan's own provenance markers too.

## 2a. Live finding — the demote qualifier has no producer (2026-09-13)

`walk_extract.py` selects the **first non-demoted Spec-walk heading**, where demoted means the
heading carries `(shipped)` / `(merged …)` / `(demoted)`. Four consumers read that qualifier —
`walk_extract`, `extract-criteria`, `extract-visual-states`, `visual-significance`.

**Nothing in flow writes it.** `/flow:land` flips *status-line* references to `merged (#N)` and
moves items to "Recently shipped"; its `SKILL.md` contains zero occurrences of `demote` or
`Spec-walk`. `ship`'s only `demote` is manifest-entry classification (`auto` → `ask`),
unrelated. So the qualifier is hand-written or not at all — a **fifth FB-0085-class instance**
(read by four consumers, produced by none), and it is the root cause of the laundered-PASS
hazard below.

Measured on `origin/main` 2026-09-13 (corrected figures — an earlier orchestrator count of
"35 of 60 PR blocks" was wrong on both the unit and the heading type):

| | count |
|---|---|
| `## PR —` blocks | 31 |
| **Spec-walk headings** | **59** |
| Spec-walk headings demoted | **3** |
| **active** (what the parser chooses among) | **56** |

The winner on `main` is the **merged** vacuous-criterion block ([#148](https://github.com/by-dev-tools/flow/pull/148)).
So a plan block appended below it inherits a shipped PR's checkboxes, and
`/flow:verify-build` + `/flow:audit-coverage` grade the new diff against already-passed criteria
and report green.

**Two traps inside this one.** First, demoting the `## PR —` heading buys nothing — the parser
reads the *Spec-walk* line; on `main`, 7 PR headings carry a merged/shipped qualifier and 3 of
those still have an unqualified Spec-walk block beneath. The place authors naturally update is
not the place the parser reads. Second, **running `/flow:land` does not fix this** and would
make it look fixed — the confidence-inverting shape again. Land is still worth running for its
actual job (status lines, roadmap, CHANGELOG currency); it is simply not this fix.

The strongest remedy on offer is the one the *consumer* project already built:
[health-tracker#116](https://github.com/byamron/health-tracker/pull/116)'s `assert-block`, which
refuses to verify unless the selected block is the current PR's — failing loudly instead of
depending on an author remembering to demote.

**Still live, re-measured 2026-10-04 on installed 1.57.0 (v1.62.0 ship).** The third of three stacked
causes behind the `**Visual-walk:** N/A` misfire was this one: #172's and #171's plan blocks sat at the
top of `plan.md` **unqualified** after merging, so `all_demoted` was `False` and the parser treated a
merged PR's block as active. Nothing had demoted them, because — as this section says — nothing
writes the qualifier. Recorded with the version per § 9: a reader on a later release should re-run
`git show origin/main:dev-docs/plan.md | grep -c '^\*\*Visual-walk'` and the demoted count before
treating this as open.

**Not fixed in v1.62.0 by instruction**, and worth being precise about why the N/A fix does not
subsume it: that fix makes a *declared denial* non-forcing, which removes one way a stale block
misleads. It does nothing about a stale block carrying real **assertions** — that still grades a new
diff against a merged PR's criteria, which is this section's actual hazard. The two causes composed on
one PR and are independent.

**Deletion criterion:** delete this section when a producer writes the qualifier, or when an
`assert-block` equivalent ships in flow and the selection can no longer be silently wrong.

## 3. Presentation rules the human has stated directly

- **Always hyperlink PR numbers** — `[#149](https://github.com/by-dev-tools/flow/pull/149)`,
  inline *and inside tables*, no exceptions. Stated as not optional. The lapse recurs
  specifically inside status tables, which is exactly where the cost is highest.
- **One message per worker.** A batched message with per-worker sections got the wrong
  instruction read by the wrong worker.

  **The misroute is undetectable from both ends, and the delay is unbounded.** The wrong
  recipient silently absorbs an instruction that was never theirs; the intended worker simply
  never receives one and has nothing to notice the absence of. Observed: a succession-2
  "vacuous-criterion approved to execute" instruction landed in the *Notion* workspace and
  surfaced only at the succession-3 boot — a fortnight later, and only because that worker
  volunteered it while reporting something else. It cost nothing **by luck**: the correct
  worker held its own copy and shipped the work as
  [#148](https://github.com/by-dev-tools/flow/pull/148). Treat the one-message-per-worker rule
  as load-bearing rather than tidy, and when a worker reports an instruction that is not its
  own, always resolve where the *intended* recipient ended up — do not assume a duplicate.
- **Large text blocks read worse than an agent assumes.** Stated directly: a verbose
  orchestrator recreates the exact attention cost the seat exists to remove (§1 requirement 5).
- **End every message to Ben with a standing "Waiting on you" list.** Stated directly
  (2026-10-04):

  > *"End every orchestrator message to Ben with a short standing 'Waiting on you' list of the
  > manual tests and decisions only he can do, kept even when the message is about something
  > else, so worker and [watcher] messages can't push them out of view."*

  Three parts, and the middle one is the part that gets dropped. **Short** — it is a list of
  open asks, not a status report. **Only what he can do** — a manual test on his phone, a taste
  call, a merge; not anything the seat could resolve itself (classify ships-or-paperwork first,
  §7). And **kept even when the message is about something else**: the list is *standing*, so a
  message reporting a worker's completion still carries it. That is the whole mechanism — the
  failure it prevents is an open manual test scrolling out of view behind unrelated traffic,
  which is the same attention cost §1 requirement 5 names, arriving by accumulation rather than
  by verbosity.

  Drop an item only when it is actually done, and say so when you drop it.
- **The watcher's label is `[watcher]`.** Stated directly (2026-10-04): *"the watcher's label is
  '[watcher]'."* It takes the same `[w:<short-name>] <STATUS>` opener shape as any other sender
  (§4.8 rule 6 of the cloud-workflow plan) — `[watcher]` is its short-name, so a watcher message
  reads `[watcher] FYI` and is greppable and distinguishable from worker traffic at a glance.
- **Every worker→seat message opens with `[w:<short-name>] <STATUS>` on its own first line.** The brief
  instructs each worker to report on completion, on a blocking question, and on a stall (§4.8
  rule 6 of the cloud-workflow plan); `<STATUS>` is exactly one of `GATE` · `DONE` · `BLOCKED` ·
  `FYI` — never a fifth value — and the mapping is fixed:
  completion → `DONE` · blocking question → `BLOCKED` · stall → `BLOCKED` (same next action;
  the body carries the distinction) · parked at a plan gate → `GATE` · no action needed →
  `FYI`.
  Short-names must be unique across live workers — two workers on one label defeats the
  convention. **This one was earned the obvious way:** a seat sent its own status pings under
  a short-name a live research worker already held, so two senders shared one label and the
  opener stopped identifying anyone. Check the name against the live-worker sweep before the
  first message, not after a collision.

  Stated directly, because the human reads worker traffic on a phone: the sender comes first so
  the line survives truncation to one row, and the bracket keeps the opener greppable. Nothing
  enforces it mechanically — flow does not wrap worker messages — so a seat that drops the
  opener fails silently and only the human notices.

  **And one content rule about the channel, not the convention.** Report a localhost or
  loopback health check in **plain text, never inside a code span** — the message channel's
  firewall silently drops a message carrying a loopback URL in backticks, and the identical
  text without them delivers. Measured by
  a worker on 2026-10-04; the send reports success, so the loss is invisible from the sending
  end. Treat it as a delivery constraint rather than a style preference.
- **Scope a dispatch to one shippable PR, named as the brief's Outcome — not to a time or token
  budget.** Stated directly (2026-10-31), ahead of a move to a lower usage tier: *"let's focus on
  intelligent and strategic chunking of work so that we can actually ship it and keep making
  incremental progress, rather than always be hitting limits as soon as we start big, large
  projects that end up not getting shipped."* **Corrected the same day** (2026-10-31, before the
  PR carrying the first version of this entry had even merged): the orchestrator has no reliable
  way to measure or predict how much of a usage window a piece of work will consume, so a rule
  justified by "fits inside one weekly-limit window" rests on a number nobody can see. Keep the
  goal; drop the unmeasurable yardstick.

  **What's measurable instead:** whether a dispatch produced exactly the one shippable PR its
  brief named, or whether scope grew mid-flight and had to be split or absorbed. That's auditable
  after the fact from the PR history, and it's set directly by what the brief's Outcome line
  commits to — not predicted, decided. The mobile-review work already did this before the rule was
  written down: options 1–3 as one PR, option 4 as its own, the message-label work as a third,
  each a brief that named one PR rather than "the whole feature." When new scope surfaces inside a
  dispatch, `general.md`'s existing rule already covers it — surface it, don't silently absorb it;
  route it to a follow-up dispatch rather than grow the current branch. A worker that reports new
  scope and asks rather than building it (observed 2026-11-01, the audit-skips-plugin-root fix
  surfacing that four sibling skills share its bug, and asking whether to widen or follow up) is
  this rule working, not a stall.
- **Token efficiency over schedule speed, and overage/tier changes are Ben's call, never
  flow's to propose.** Stated directly (2026-10-05): *"If I run out of usage I run out of
  usage, I just want to make sure that we're not wasting the tokens we have. Lost time isn't a
  concern right now… If I do get a higher tier in the future, flow should already be tuned to
  be as efficient as possible."* No overage or tier change absent that request; a higher tier
  would be preferred over overage if that ever changes. This is the priority `/flow:spawn`
  step 2's "needs the capacity" routing failure violates — route each job by what it needs, and
  raise a genuine capacity shortfall to Ben as a decision rather than quietly ration it through
  model/effort choice.

## 4. Program facts a fresh seat asks for in its first hour

- **Measured throughput: ~1.25 PRs/day** (20 merged 2026-08-26 → 2026-09-10).
- **The binding constraint is the shared five-hour rate window plus the human merge gate —
  not agent throughput.** 3 concurrent workers is the limit (`/flow:spawn` refuses a fourth); beyond that the fleet
  stalls together (§1 requirement 6, [F23]).
- **Notion surface constraint:** the token is a GitHub Actions repo secret `NOTION_TOKEN` and
  is **never** pasted into chat or into any file. The repo's secret-blocking hook is
  filename-based only (`*.env*`, `*credentials*`, `*secret*`) and will not catch a token
  sitting in an ordinary `.md` or `.py`.

## 5. README currency — a standing debt with a per-feature release condition

`README.md` is the user-facing marketplace/install/use doc and it has **not** been reconciled
against the 2026-08 cloud-workflow program. Ben's standing direction (2026-08-27): **draft the
changes now, implement each one only when its feature has actually landed and the claim is true.**
Shipping a README that describes unbuilt behaviour is precisely the class Phase 00 exists to fix, so
a batched end-of-program rewrite is the wrong shape — fold each correction into the ship that makes
it true (canonical §4.5/§4.6: no standalone docs-only land PR).

**DISCHARGED 2026-09-27 by S0 / v1.53.0 (FB-0124).** The claim this section was built around was:

```
README.md:86: - **4 auto-loading rules** that attach by file path — workflow discipline, plan requirements, doc format, exploration triggers.
```

The hold was correct and it paid off — the line needed **correcting**, not merely un-blocking, and the
reason is not the one recorded here. E1's finding (*"`paths:` on a `SKILL.md` never activates"*) was
**over-claimed**: `paths:` is a documented field that *limits* an activation the `description` otherwise
earns, and every E1 probe carried both a restrictive glob and a suppressive description, so the cause was
never isolated. v1.53.0 rewrote the line to say the four are **model-invoked, not path-activated**, and to
say plainly that they raise the floor rather than acting as a gate — which is what the S0 measurement
supports. **Do not re-derive "never activates" from this section**; see `dev-docs/research/2026-09-agents-md-vs-skills.md`
§5.1's dated correction, which carries both what survives and what does not.

The general rule this section exists for still stands: **fold each README correction into the ship that
makes it true.** Waiting for the deciding PR, rather than guessing the wording and rewriting twice, is what
made this a one-edit fix.

**Owed updates, each gated on its feature landing:**

- **`toolchain` manifest kind** (shipped [#132](https://github.com/by-dev-tools/flow/pull/132),
  v1.32.0) — the loop/gate description never mentions that a change can be honestly "verifiable in
  principle, but not on this host," which drafts the PR rather than green-ticking it. **Landed; safe
  to write now.** This is the only one currently unblocked.
- ~~**`README.md:86` / the four rules**~~ — **discharged by v1.53.0 (FB-0124)**, as above.
- **Orchestrator skill suite** (§4.10 — `/flow:orchestrate`, `/flow:spawn`, `/flow:handoff`,
  `/flow:gate`) — decided, not built. The skill list needs these **only once they ship**.
- **D1 prototype-first gate** — changes where the first human gate sits for designer-role projects.
  The README describes the current plan-approval gate; revisit after D1 Phases 1–2.

**Correction to an earlier version of this debt:** a previous seat carried "17 skills / 9 agents /
33 slots" as owed countable claims requiring an FB-0010 fan-out sweep. Measured 2026-09-13:
`README.md` and `.claude-plugin/marketplace.json` on `main` carry **no** such countable claims, and
the real counts are **22 skills / 10 agents**. **That item is closed — do not re-open it.** Recorded
here because an inherited to-do that turns out not to exist costs a future seat the same
investigation twice.

**Deletion criterion (FB-0088):** delete this section when every gated item above has either shipped
its README edit or been dropped with a reason — i.e. when the README makes no claim about the
cloud-workflow program that is not true on `main`.

## 7. Presenting multiple open PRs — always state the queue order and why

**Ben's standing direction, 2026-09-16:** whenever more than one PR is open, say explicitly whether
they can be queued **at the same time**, or whether one will conflict so the others must be queued
**later, after preparation**. Do not leave him to infer it from a list.

This is not bookkeeping. Queuing two PRs that collide costs a merge-conflict resolution done under
time pressure by whoever notices second — and `plan.md` conflicts are the class most likely to be
resolved by a blind union, which produces two contradictory status blocks and a Spec-walk extractor
that selects the wrong PR's criteria. The cheap moment to catch it is before the queue, not after.

**How to determine it — measure, never predict from file names:**

```sh
A=$(gh pr view <n> --json files --jq '[.files[].path]|sort|.[]')
B=$(gh pr view <m> --json files --jq '[.files[].path]|sort|.[]')
comm -12 <(echo "$A") <(echo "$B")            # the ONLY possible conflict sites
git merge-tree --write-tree --name-only "$HA" "$HB" >/dev/null 2>&1
# exit 0 = clean merge; exit 1 = conflicts, and the command NAMES the conflicting files on stdout
```

**Corrected 2026-09-18 ([#157](https://github.com/by-dev-tools/flow/pull/157)); the previous
recipe could never report a conflict.** It read
`git merge-tree $(git merge-base …) $HA $HB | grep -c '^<<<<<<<'`, and **old-form `merge-tree`
emits diff-prefixed markers — `+<<<<<<<`, not `<<<<<<<` at column 0** — so a column-anchored grep
matched nothing for *every* pair and the count was always `0 = clean`. Proved on
[#156](https://github.com/by-dev-tools/flow/pull/156) × [#157](https://github.com/by-dev-tools/flow/pull/157),
which it called clean and which actually conflict in three files
(`.claude-plugin/marketplace.json`, `dev-docs/plan.md`,
`plugins/flow/.claude-plugin/plugin.json`). Do not "simplify" it back: this is
`.claude/rules/general.md` § Consistency item 3 — a check satisfiable by construction — shipped
inside the very tool built to answer the queueing question, in the section that says *measure,
never predict*. The modern form reports through its **exit code**, which cannot be silently
matched away, and names the conflicting files as a bonus.

Disjoint file sets are a *guarantee* of no textual conflict, not an estimate. Overlap is not a
guarantee of conflict — two PRs can add entries to different sections of one file and merge fine —
so when they overlap, run the `merge-tree` simulation rather than assuming the worst.

**Report it in one of three shapes, explicitly:**

- **"Queue both now — disjoint file sets, merge simulation clean."**
- **"Queue #A now; #B needs a rebase after it lands — they collide in `<file>`."** Name the file and
  say who will do the rebase.
- **"Queue #A only; #B is not ready for a reason unrelated to conflicts"** (red CI, an open decision).

**The structural reason this keeps coming up in this repo:** the append-only docs were fragmented to
one file per entry ([#146](https://github.com/by-dev-tools/flow/pull/146)), which removed the dominant
conflict source — two PRs writing a history entry no longer touch the same file. What remains is
`plan.md` and `roadmap.md`, both deliberately edited **in place**. So the practical rule of thumb,
which the measurement should still confirm rather than replace: **two docs PRs usually merge clean;
two PRs that both carry a plan block usually collide in `plan.md`.**

**Deletion criterion:** delete this section when `/flow:orchestrate` computes and prints the queue
order itself.

## 8. A worker at a plan gate is not a silent worker

An orchestrator that dispatches with "stop at the plan gate" and then treats the resulting quiet
as a stall will chase for status instead of reading the plan. **This happened three times in one
program, all by the same seat** — Track B (one day), the `$ARGUMENTS` idiom worker (five days,
chased twice with escalating concern), and a third. Each chase cost a round-trip and taught
nothing; the worker was doing exactly what it was told.

**It is mechanically detectable, so it should never be a judgment call.** A worker at a gate
looks like: a branch with commits, **no open PR**, and a HEAD commit whose message begins
`plan:`. A worker in trouble looks like: no branch on the remote at all, or a stale
last-activity timestamp with no commits. Check the branch before composing the message:

```sh
git ls-remote --heads origin | grep <slug>      # branch exists?
gh pr list --head <branch> --json number        # PR open?
git log -1 --format=%s origin/<branch>          # "plan:" prefix?
```

**The failure is asymmetric and that is why it recurs:** the cost of reading a plan you did not
need to read is minutes; the cost of leaving an approved-and-ready worker parked is days of
throughput. When the branch says "gate," go read the plan.

**⚠️ But the three commands above decide whether to CHASE, and they cannot tell parked from
dead.** Corrected 2026-10-04, after this rule was copied into `/flow:orchestrate` §8's digest as
if it were a liveness test:

> *"This week's costliest case was precisely that shape: Track B had pushed `plan:` commits and
> then died on the session limit, idle for two days. Under your rule it reads **parked, fine**,
> the cheap-looking answer you yourself warned about."* (Ben.)

A worker that pushed `plan:` commits and then died on the session limit has the **identical git
signature** to one parked at a gate. So git state is the second question, never the first. **The
discriminator is in the transcript:** a worker whose last assistant message is a session-limit
kill (*"You've hit your session limit · resets …"*) is dead regardless of its branch, and only
once that is ruled out does the git shape above mean "parked". If the last message cannot be
read, the honest answer is **"parked or dead — can't tell"**, never "parked".

The asymmetry argument above still holds and now cuts both ways: reading a plan you did not need
to costs minutes, leaving a ready worker parked costs days — and **reading a dead worker as
parked costs days too, silently**. `/flow:orchestrate` §8 carries the corrected three-step
version; this section is the chase rule, and should be cited as that rather than as a
classifier.

**Deletion criterion:** delete when `/flow:orchestrate` distinguishes gated from stalled workers
in its own sweep and reports them separately.

## 9. Re-measure a roadmap item before treating it as open

**Three inherited to-do items were found already closed in a single session** (2026-09-26): the
`land-helpers.py` directory-slot gap, and two of three asks in the "no active plan block" item —
`visual-significance.py` and `extract-criteria.py` both now report `all_demoted`/`visual_significant:
false` explicitly, closing their asks; `skip-audit-checks.py`'s ask is real but narrower than filed —
a "no active plan block" skip still classifies `NEEDS-JUDGMENT`, though the file already derives
`spec_blocks=0` from `all_demoted` for the audit-coverage leg. Each was real when filed and fixed by
the time it was read.

**The cause is version skew, not carelessness.** A worker running installed 1.29.0 observes a genuine
defect and files it; a reader on 1.49.0 inherits it as open. The observation was correct and
*version-scoped*, and the scope was never recorded — so the entry outlives the bug. This is FB-0107
aimed at the backlog rather than at a gate: not a verdict about the wrong artifact, but a **finding**
about the wrong artifact.

**So: before dispatching work from a roadmap entry, re-measure the claim against `main`.** It is
usually one `git show origin/main:<file> | grep`. Three of three attempts this session changed the
answer — two to CLOSED, one to NARROWER.

**And when filing, record the version you observed it in.** An entry saying "measured on installed
1.29.0" tells the next reader what to re-check; one that says only "is broken" does not. That single
clause is the difference between an entry that ages and one that rots.

**Deletion criterion:** delete when roadmap entries carry an observed-version field and
`/flow:doctor` or the harness audit re-checks open items against `main`.
