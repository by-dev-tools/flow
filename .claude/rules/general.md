# General Rules

These rules apply to all work in this project. They enforce the documentation workflow, not code style -- code style is project-specific and belongs in CLAUDE.md or a separate rule file.

**Relationship to `plugins/flow/skills/general/SKILL.md` (FB-0085, Phase 00 / 00c):** that file is the plugin's shipped, project-agnostic rule-skill for *consumers* of flow; this file is flow's own dev-side meta-rule for *building* flow, and the two audiences genuinely diverge in most sections (this file's Consistency discipline and dogfooding-specific Workflow discipline below would violate the plugin's project-agnostic quality bar if shipped there; the plugin's Mode flags and ship auto-advance predicate don't belong in a meta-rule about developing flow itself). Three sections are pure overlap that had drifted out of sync for no reason -- **Scope discipline**, **Decision tracking**, **Autonomous work guardrails** -- and were re-synced to the plugin's wording in this pass. If you edit any of those three here, mirror the edit in the plugin file (and vice versa) or note here why this occurrence is deliberately different. **Note the sections are mirrored, not byte-identical:** the plugin's Scope-discipline bullet closes with a pointer to its own shipped `workflow.md` step, which has no meaning dev-side. Mirror by *content*, and match the anchor you are actually appending to rather than assuming the two files agree character-for-character — they do not, legitimately.

## Documentation discipline

- Every non-trivial change must have a corresponding `dev-docs/history/` entry before committing — a new file, `YYYY-MM-DD-<slug>.md`, never an append to a rollup.
- This branch's feature record (`dev-docs/plan/<branch>.md`; `python3 plugins/flow/skills/flow/lib/record.py path`) must reflect reality. If you completed something, mark it done. If scope changed, raise the plan's revision.
- When the user corrects your approach or expresses a preference, turn it into a rule under `dev-docs/feedback/` before continuing: apply, broaden or replace an entry that exists, and add a new file (`YYYY-MM-DD-<slug>.md`) only when none covers it (`.claude/rules/documentation.md` § "Consolidate before you add"). Cite entries by filename; there is no number to pick.
- Before starting work, find the past corrections that touch it: `grep -rli '<keyword>' dev-docs/feedback` (try a few keywords) and read those entries. The folder holds 130+ entries, too many to read whole.

## Decision tracking

- When a change involves a non-trivial decision (a reasonable alternative existed), note the tradeoff so `/flow:ship` can capture it in `dev-docs/history/`. A one-line scratch note is fine; `/flow:ship` will write the formal entry.
- "What" goes in the code change itself. "Why" goes in the history doc at ship time.
- Tradeoffs are the most valuable part of the history doc -- they're what future sessions need to avoid re-litigating.

## Scope discipline

- Do what was asked. Don't refactor adjacent code, add unrequested features, or "improve" things that work.
- No dead code, commented-out code, unused imports, or placeholder files.
- If something isn't needed yet, don't create it.
- **New scope discovered mid-execution: surface to the user, don't silently absorb.** Update the plan with a fresh confidence verdict for the new assumption, get approval, then continue.
- **An orphaned rule earns its place on its own merits, not on homelessness.** When a doc section retires and leaves behind a rule nothing else covers, the test before adopting it into a skill is: *would you add this line to this skill if the doc it came from still existed?* If yes, add it. If no, it is being carried because it has nowhere else to go — and a skill that accumulates every retiring doc's orphans grows monotonically, one well-intentioned rescue at a time.

## Consistency discipline (FB-0010)

Most recurring bug class flow's own development has surfaced (6 incidents across PRs 1, B, D, E, F-pass-1, F-pass-2): "consistency that depends on author memory." The flavors below each have their own defense — deliberately *not* prefixed with a count, because this section said "Two flavors" while carrying three, and then four: a stale count inside the section about stale counts.

1. **Silent-skip on edge case.** Code that fails on an edge case without surfacing the failure (stale paths returning empty, unset vars expanding silently, slash-commands run in shell context, regex inversions, POSIX-vs-bash mismatches). Defense: pair every `2>/dev/null || true` / `// empty` / `|| ""` fallback with an explicit positive assertion or a `[WARN]` branch. If unset is fatal, fail-fast at the entrypoint with a clean install hint (FB-0009 pattern).

2. **Fan-out contradiction.** A contract value (count, name, slot, version) referenced in N files, where a contract change only updated some of them. Defense: **grep first, edit second.** When changing a count or name, run `git grep -nE '<old-value>'` across the codebase before staging. Treat every survivor as a fix that ships with the contract change, not a follow-up. Specifically watch: schema slot counts (`N slots`), skill/agent counts (`N user-visible skills`), version strings, slot/flag/skill names, **and doc anchors cited by number from code** — a shipped comment that says "field manual T2" or "§ 6" is a contract with a document, and retiring that row or section leaves a citation resolving only to its own obituary. Before deleting a numbered doc section, `git grep -nE '<doc> (§ ?[0-9]+[a-z]?|T[0-9])'` and re-point every survivor.

3. **Prohibition satisfiable by deletion.** An assertion that only forbids something — `X not in <text>`, "no `Skill()` call names a disabled target", "the manifest is absent" — passes in two opposite worlds: the contract is honored, *or* the contract was removed. The check cannot tell them apart, so deleting the protected thing turns it green. Defense: **never ship a negative assertion alone.** Pair it with the positive assertion of the thing it protects (`"branch -d" in skill` **and** `"branch -D" not in skill`). The same applies to lint remediation text — if the advice names a fix that deletes the call site, it is telling the author to satisfy the detector rather than the contract.

   **A list built by searching can't show that a member left.** Deriving the sites by grepping for a
   property catches a new member that lacks it, but a member that stops matching leaves the set and
   takes its checks with it, and a count floor is met by any newcomer. Pin an explicit set too, and
   assert the derived set contains it.

   This is not hypothetical, and the repo contains both outcomes. `run_visual_history_evals.py`, retired since with the feature it checked, paired its negative with three positives and was correct. `skill-does-not-CALL-land` was the identical shape *without* the pairing, so when FB-0074 satisfied it by deleting `/flow:post-merge`'s composition call, CI went green over a feature that no longer existed — for four releases (FB-0077). Same repo, same class, opposite outcomes; the only variable was whether anyone remembered to add the positive.

4. **A measurement that can only return "clean" is not a measurement.** Before trusting an instrument's negative result, run it against a case you KNOW is positive. This applies to anything whose output you will act on — a grep, a merge simulation, a mutation run, a corpus load — **not only to assertions that ship**. Validating a detector solely on inputs where it should stay quiet cannot distinguish a working detector from a broken one: both hypotheses predict the same output.

   **Corollary — prefer a tool's own exit code over a grep of its output.** `grep -c` returning `0` is ambiguous between "no matches" and "my pattern is wrong"; an exit code is a signal the tool's author designed and maintains against their own output format. This is the stronger defense because it *removes* the judgment call instead of adding one more thing to remember.

   **Corollary — pin a claim at the layer where it is CLAIMED, not the layer where it is
   implemented.** A criterion verified one layer below the surface it describes can be green while
   the surface is false, and nothing will notice, because the passing test is real — it is just
   testing somewhere else. Measured, v1.49.0: `/flow:audit-coverage`'s engine asserts that an
   unresolvable base ref yields a distinct "I could not look" line and never the skip line, and an
   eval pins that **in the engine**. But the engine's empty-file-list path is *unreachable from the
   shipped shell*, and the shell's substitute printed `SKIPPED` — "there was nothing to audit",
   non-blocking at `/flow:ship` Step 2 — for a whole PR's behaviour. The criterion was green at the
   unit layer and false at the composed surface. The fix is not a better engine test; it is a test
   at the composed layer. Ask: *if the surface were broken and the unit were perfect, would anything
   fail?*

   **Corollary — pin the DECISION, not a string that currently implies it.** An assertion that
   greps for the literal a mechanism happens to be spelled with today goes green when the mechanism
   is replaced rather than removed, because the literal is still sitting there with nothing reading
   it. Measured, CV1: `tools/coverage-recall/cases.py`'s `structural_blindness` key asserted that
   `|\.md$'` still appeared inside `EXCL`, and its own comment promised that "if the exclusion is
   ever fixed this fails loudly and the case is re-classified". It did not fail. The fix unioned
   doc-pattern matches back in **after** that filter, so the literal survived untouched while the
   blindness it stood for was lifted — and the case kept describing itself as structurally unmeasurable
   for a release. Worse, the literal named the **wrong mechanism**: a `.md` path never matched
   `sourceFilePatterns` to begin with, so deleting the clause the pin guarded would have changed
   nothing. The replacement replays the shipped block's own extracted regexes and asserts the
   selection **outcome** for one path in both config states, paired. Ask: *if someone rewrote this
   mechanism instead of deleting it, would my assertion notice?*

   **Corollary — the known positive must come from OUTSIDE the instrument's own
   enumeration, and every assertion needs its own mutation.** This is the failure that
   survives after someone has diligently followed the rule above. Measured, v1.62.0,
   three times in one release (FB-0136):

   A detector that IS a list — a regex alternation, a token set, an allow-list — and is
   validated on inputs drawn from that list has been tested for transcription accuracy,
   not for coverage. "The list is complete" and "the list is missing a whole class"
   predict identical output on in-list inputs. `_UNDENIAL_RE`'s 33-row accept/reject
   table did not contain the word `deferred` — the word whose definition *is* the class
   the guard is named after — and every reject row hit a marker the regex already had,
   so the table was green for four releases. **At least one case must share no token
   with any entry in the list.** If you cannot write one, you do not yet know what the
   list is for.

   And when a test carries N assertions, the mutation that validates it must show
   **each** of them going red. A leak test's selftest validated one of its two
   assertions, so the one that generalized was dead on half its inputs while the harness
   printed `selftest: OK` — the suite going red is not evidence that the assertion you
   care about is alive. Name them individually in the failure message.

   Finally: when a detector leaks **repeatedly** despite good tests, stop auditing the
   vocabulary and check the polarity. All four leaks in that guard were a blacklist on
   the expensive side, so unenumerated input defaulted to the dangerous answer. No
   amount of list-auditing fixes a default.

   **When a check covers less than it says, measure the whole gap before fixing one case.** Report
   N covered of M advertised, then choose the scope. Fixing only the instance you noticed leaves the
   false guarantee standing.

   **Name a planted break after what it does, and check that it does it.** A mutation called
   `message-set-opened` deleted the sentence forbidding a fifth value instead of adding one, so the
   real regression passed. Make the forbidden change itself, and where a rule is a relation over
   values, assert the relation, not the prose.

   Not a duplicate of item 3, and the difference decides the fix: item 3 is about an assertion's **logical shape** (a negative-only assertion passes whether the contract is honored *or* deleted); item 4 is about **instrument validation** (the detector was never exercised on a positive). Same symptom — unearned green — different defenses: pair with a positive assertion, versus run against a known positive. Live instance: a queue-conflict recipe shipped in `research/orchestrator-field-manual.md` § 7 grepped `'^<<<<<<<'` over old-form `merge-tree` output, which is diff-prefixed (`+<<<<<<<`), so it printed `0 = clean` for every pair. It was "validated" on a genuinely-disjoint pair, where `0` was right for the wrong reason (FB-0112).

When in doubt, ask: "If a colleague greps for the old value tomorrow, will they find a contradiction?" If yes, fix it now. And: "If someone deleted the thing this check protects, would the check still pass?" If yes, it isn't a check yet.

## Workflow discipline (FB-0010 workflow-step sub-class)

This repo dogfoods the flow plugin it ships. When opening a PR from this repo:

- **Always invoke `/flow:ship`** (or `/flow:ship-spike` for spike-mode PRs) at the end of the loop. `/flow:ship` runs `/flow:review` on any code it hasn't read, then feedback synthesis into both layers, doc updates, then PR open.
- **Never invoke `gh pr create` directly.** Doing so bypasses the entire ship pipeline. Even on docs-only PRs, where the review needs no lens, its verdict is the record that somebody looked: it names the fact behind each skip. (See `plugins/flow/docs/workflow.md` § "Never bypass `/flow:ship`" for the cross-shipped contract.)
- If `/flow:ship` errors at a pre-flight gate, fix the root cause; don't route around it. Pre-flight failures are signal.

## Autonomous work guardrails

This workflow is **hybrid managed autonomy** -- human-gated at the **pre-execution gate** (plan approval, or prototype approval on D1's prototype-first path) and Merge, with autonomy-friendly primitives between. Even inside the autonomous portion, always confirm with the user before proceeding if the action involves:

1. **Cost exposure** -- API calls that could hit rate limits or incur charges, adding paid services
2. **Permanence** -- irreversible changes (deleting data models, breaking migration paths, force pushes, `rm -rf`)
3. **Risk** -- security-sensitive changes, privacy implications, anything where a reasonable person might disagree

Bug fixes, spec compliance, reliability work, and polish can proceed autonomously (still requires a plan + user approval at the plan gate).
