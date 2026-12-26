---
paths:
  - "dev-docs/**"
---

# Documentation Format Rules

These rules ensure consistent formatting across dev-docs files.

**Relationship to `plugins/flow/skills/documentation/SKILL.md` (FB-0085 / Phase 00 / 00c):** that file is the plugin's shipped, project-agnostic counterpart; this one is scoped to this repo's own `dev-docs/` paths. The history.md/feedback.md field lists below were synced to the plugin's more evolved wording in this pass (it had since gained fields this file never backported). Keep the two in sync going forward, or note here why this occurrence is deliberately different. One is, for now: the plugin copy lacks the "something was out of reach" paragraph under Recorded rejections, because the 2026-12-26 consolidation could not edit `plugins/`.

## history.md format

Every entry must include:
- **Date** (YYYY-MM-DD)
- **Branch** (the branch the work shipped from)
- **Commit / PR reference** when available. `/flow:ship` writes the entry before committing, so this field can be a forward reference ("[this commit]" or "[range pending push]") at write time; `git log` and the PR link recover the SHAs later. Don't block on the SHA -- branch + entry content are the load-bearing parts.
- **What was done** in user-facing terms
- **Why** -- the problem or goal
- **Design decisions** with reasoning
- **Technical decisions** with reasoning
- **Tradeoffs discussed** -- the most valuable part for future reference
- **Lessons learned** (optional but high-value)

Entries that modify error handling, persistence, fallback behavior, or sanitization (markdown rendering, HTML sanitizer config, etc.) must include a `SAFETY` marker in the title or body.

## Recorded rejections

When any narrative entry (history, roadmap, plan) records that an alternative was rejected -- "we did not do X because Y", "chose A over B because..." -- Y must be a *measured* result, or the entry must state plainly that X is unevaluated and name the cheap experiment that would settle it. An unverified prediction may not, on its own, carry a rejection: a future reader inherits "X is closed" as settled fact and never re-opens it. A hedge word ("plausibly", "likely", "probably") does not discharge this -- it flags the claim as exactly the unmeasured kind that must not close an alternative by itself.

A note that something was out of reach (a blocked page, a rate limit, a missing tool) needs a date to check it again. The limit is usually temporary; the weaker claims written around it stay. Test the access again before trusting the workaround.

## feedback.md format

Every entry must include:
- **Filename** `YYYY-MM-DD-<slug>.md`, cited by that name. There is no number to pick; older `FB-<number>-…` files keep theirs.
- **Date** (YYYY-MM-DD)
- **Source type** (user correction, user preference, user direction, review feedback)
- **What was said** -- factual summary, not raw quote
- **Synthesized rule** -- the actionable takeaway
- **Applies to** -- which areas of the project this affects

## Consolidate before you add

Apply, broaden or replace an entry that exists before you add one. The rule is in `plugins/flow/skills/documentation/SKILL.md` § "Consolidate before you add". Here, a PR that deletes an entry says `Deletes: <path>` in its body.

## Feature records

`dev-docs/plan/<branch>.md`, one per branch; the layout is on the loop page (`plugins/flow/skills/flow/SKILL.md` § 3). Edit only your own branch's record. `dev-docs/plan.md` is an archive: don't add to it. Never add a shared status line ("current version", "recently shipped", "next up") to any doc -- what shipped is `ls` over the history.

## Finished roadmap items

A PR never edits the roadmap to say something shipped. Its history entry says `**Closes:** <item title>`, word for word, and that marks the item done. List them with `grep -rhF '**Closes:**' dev-docs/history`; delete finished items when the roadmap is next regroomed.

## Follow-ups that wait for a file

An item that ends with `Surfaces when: <paths>` should come back when someone touches those files. Before you finish a change, list them with `grep -rn "Surfaces when:" dev-docs/history dev-docs/roadmap.md` and raise any that names a file you touched. Don't widen the change for one without a yes.
