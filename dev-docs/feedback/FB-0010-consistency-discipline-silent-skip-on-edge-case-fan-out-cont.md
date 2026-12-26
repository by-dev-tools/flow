### FB-0010: Consistency that depends on author memory fails: silent skips and fan-out contradictions

**Holds:** FB-0002, FB-0003, FB-0009, FB-0058, FB-0099, FB-0110, FB-0133
**Date:** 2026-05-24 to 2026-10-04 · **Source:** review feedback, user direction

**Rule.** Treat consistency across files as a first-class review concern, not an emergent property. The working statement lives in `.claude/rules/general.md` § Consistency discipline. The two shapes:

1. **Silent-skip on edge case.** Code that fails on an edge case without surfacing the failure. Pair every `2>/dev/null || true` / `// empty` / `|| echo ""` with an explicit positive assertion that the value is non-empty before the consumer uses it. If unset is acceptable, branch explicitly with a `[WARN]` / `[SKIP]` line; if unset is fatal, exit with a clean message at the entrypoint.
2. **Fan-out contradiction.** A contract value (count, name, slot) referenced in N places, updated in some. Grep first, edit second, and treat every survivor as a fix that ships with the change. In review, a contract change means grepping for the OLD form. When two derived and documented counts are cheap to introspect, compare them mechanically: a WARN beats waiting for adversarial review.

A deliberate skip of a discipline-required step ("would have been a no-op anyway") is a third shape: the discipline produces signal (a `STATUS: SKIPPED` line) whether or not the body runs.

**Forms of the same rule**
- **Declared and used must match.** A skill that invokes a tool lists it in `allowed-tools`; `claude plugin validate` checks manifest syntax, not the allowlist. (`run_skill_composition_evals.py` pins the `Skill` case only.)
- **No slot without a consumer.** Every `flow.config.schema.json` slot has a reader at landing time, or its description says it is not yet implemented.
- **External CLIs fail fast.** `gh`, `jq`, `git`, `node`: check at the workflow entrypoint with a clean install hint, never `exit 127` at the call site.
- **Never `jq '.X // <default>'` on a boolean slot.** `//` collapses an explicit `false` into the default and inverts the opt-out. Use `if .X == false then "false" else "true" end`. Grep for `.<slot> // ` on every new read.
- **The sweep must see new files.** Use `grep -rn` or `git grep --untracked`, never bare `git grep`, then check `git status --short` for added docs that restate the contract (changelog, history, feedback). Fewer hits reads as progress rather than as a narrower search.
- **Sibling artifacts copy wording.** When two artifacts in flight derive the same content from one source doc, the second copies the first's wording character for character, so a `diff` checks it. Don't build a shared source for a benefit this small.
- **A one-off portable prompt belongs in `dev-docs/`,** not the shipped plugin, when its realistic reader is the repo owner copying it out AND at least one real target repo isn't a flow consumer. Shipping something doesn't make it load.
- **Transcribe, don't design.** When a skill automates a practice already run by hand, every step is traceable to the written record; what you can't trace is a place to ask at runtime. **Where two records disagree, surface the disagreement** instead of picking: the later one is usually right, and "usually" is not authority.
- **"Read the record first" includes unmerged branches** (`git ls-remote` plus open branches), never `main` alone, before concluding something is absent.
- **A citation by number is a contract with a document.** Before retiring a numbered section, grep for citations; one that resolves only to its own obituary no longer carries its justification.
- **A silently empty corpus doesn't show in the output.** On anything that depends on rules (a gate, a policy, a shipped contract), verify the reviewer actually loaded its sources, instead of inferring it from findings that look good.

**The user said** (FB-0110): *"the spec has been field-tested by hand all week and the transcript is the evidence… Your job is to encode judgment that has already proven out, NOT to invent it. Where the spec and the field manual disagree, say so and ask — do not silently pick one."* (FB-0099): *"take your option (2) — make your five rule descriptions character-for-character identical to what #141 ships... it costs nothing, and it converts a silent-divergence risk into a mechanical diff anyone can run. Option (1) is the FB-0010 fan-out hazard we keep getting bitten by; option (3) is new machinery, which the spike's 'build almost nothing' thesis rules out for a benefit this small."* And: *"Ben's actual use case is handing this to an agent in another repo — he copies it out. Portability matters; install-path does not."* *"Adding a new doc beside a file nothing loads would be adding to a graveyard."*

**Incidents**
- FB-0010: nine across eight PRs, among them stale `core-docs/` paths giving the plan-critic zero docs, and `/plugin` slash commands run in a shell, inverting every doctor check.
- FB-0002: `/flow:ship` called `Skill(...)` without listing `Skill`; the validator passed.
- FB-0003: `memoryHardCap` and `branchPrefix` were documented slots nothing read.
- FB-0009: a worktree without `gh` hit `exit 127` at `gh pr create`.
- FB-0058: `verifyEnabled: false` resolved to `true` in four places.
- FB-0099: a portable brief paraphrased a doc its sibling quoted.
- FB-0110: the orchestrator skill suite; two records disagreed, and `/flow:critique-plan` resolved zero reference docs twice while returning good-looking findings.
- FB-0133: three untracked survivors, one the user-facing changelog, escaped `git grep`.

**Applies to:** workflow, review prompts, doctor checks, shipped skills, config slots, doc authoring.
