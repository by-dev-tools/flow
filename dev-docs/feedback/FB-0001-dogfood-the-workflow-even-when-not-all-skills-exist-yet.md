### FB-0001: Run the whole loop on every change to flow, whatever its size

**Holds:** FB-0070
**Date:** 2026-05-24 to 2026-07-06 · **Source:** user direction, user correction · `.claude/rules/general.md` § Workflow discipline

**Rule.** When building the workflow itself, dogfood every step that can be run, emulating a missing skill's prompt with subagents; the value is the steps, not the packaging. Manual cold-read is the fallback when even manual review isn't feasible, not the default. Every PR (docs-only, lightweight, contribution) goes through `/flow:ship`; each stage self-skips on its own predicate, and the `SKIPPED` trail is signal.

**The user said** (FB-0001): *"even though all the skills may not be officially built out yet, follow the prompts from the skills in workflow.md to review the PR, taking it through all the stages of the intended workflow that we are implementing."* (FB-0070): *"Why wouldn't you run the full pipeline for a contribution feature? Run everything so the quality stays high."*

**Incidents**
- FB-0001: the manual walk caught three blockers the cold read missed.
- FB-0070: a contribution PR opened with a hand-rolled `gh pr create`.

**Applies to:** flow's own development and ship discipline.
