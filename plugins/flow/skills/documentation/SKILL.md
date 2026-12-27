---
name: documentation
description: >-
  Flow's entry formats for a project's narrative docs — history, feedback, feature record, roadmap, spec — including one-file-per-entry naming. Use when adding a history entry, turning a user correction into a feedback entry, or updating the roadmap or spec.
when_to_use: >-
  Trigger terms: "history entry", "feedback entry", "record the decision", "the user corrected me". Load before creating or editing any narrative doc, not after — including one-file-per-entry layouts, where a fragmented doc is `history/<date>-<slug>.md`.
user-invocable: false
---

# Documentation Format Rules (flow plugin)

These rules ensure consistent formatting across the project's narrative docs (history, feedback, roadmap, spec), wherever the project keeps them (`flow.config.json.{history,feedback,roadmap,spec}Path`; defaults `dev-docs/<name>.md`; consumer projects typically `core-docs/<name>.md`). Both single-file and one-file-per-entry layouts are supported — a fragmented doc is `history/2026-09-06-<slug>.md`.

**Relationship to `.claude/rules/documentation.md` (this repo's own dev-side copy, FB-0085 / Phase 00 / 00c):** the history.md/feedback.md format sections below are mirrored there, scoped to this repo's own `dev-docs/` paths. Keep both in sync.

## history.md format

Every entry must include:
- **Date** (YYYY-MM-DD)
- **Branch** as `**Branch:** <name>` (the branch the work shipped from). `/flow:ship`'s doc gate reads this line when the docs live outside the repo
- **Commit / PR reference** when available. `/flow:ship` writes the entry before committing, so this field can be a forward reference ("[this commit]" or "[range pending push]") at write time; `git log` and the PR link recover the SHAs later. Don't block on the SHA — branch + entry content are the load-bearing parts.
- **What was done** in user-facing terms
- **Why** — the problem or goal
- **Design decisions** with reasoning
- **Technical decisions** with reasoning
- **Tradeoffs discussed** — the most valuable part for future reference
- **Lessons learned** (optional but high-value)

Entries that modify error handling, persistence, fallback behavior, or sanitization (markdown rendering, HTML sanitizer config, etc.) must include a `SAFETY` marker in the title or body.

## Recorded rejections

When any narrative entry (history, roadmap, plan) records that an alternative was rejected — "we did not do X because Y", "chose A over B because…" — Y must be a *measured* result, or the entry must state plainly that X is unevaluated and name the cheap experiment that would settle it. An unverified prediction may not, on its own, carry a rejection: a future reader inherits "X is closed" as settled fact and never re-opens it. A hedge word ("plausibly", "likely", "probably") does not discharge this — it flags the claim as exactly the unmeasured kind that must not close an alternative by itself.

A note that something was out of reach (a blocked page, a rate limit, a missing tool) needs a date to check it again. The limit is usually temporary; the weaker claims written around it stay. Test the access again before trusting the workaround.

## Consolidate before you add

This covers feedback entries, memory entries and the `## Adjustments` on a profile's page. The goal is a few rules that build judgment, not one entry per incident. When a correction or lesson arrives, find the rule closest to it and take the first of these that fits:

1. **Apply it.** The rule already covers this, so nothing is written. If it was missed, fix where it is read, not the rule.
2. **Broaden it.** Edit the rule so it covers both cases, and add the date.
3. **Replace it.** The new rule makes the old one wrong or redundant. Deleting the old one needs the person's yes.
4. **Add an entry.** Nothing covers it. Say why in the entry, in one line.

Pruning happens at `/flow:retro`.

## feedback.md format

Every entry must include:
- **Filename** `YYYY-MM-DD-<slug>.md`, cited by that name. There is no number to pick; older `FB-<number>-…` files keep theirs.
- **Date** (YYYY-MM-DD)
- **Source type** (user correction, user preference, user direction, review feedback)
- **What was said** — factual summary, not raw quote
- **Synthesized rule** — the actionable takeaway
- **Applies to** — which areas of the project this affects

## Feature record

Each branch's plan, approvals, step results and decisions live in one record (`${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py path`). Its layout is on the loop page (`${CLAUDE_PLUGIN_ROOT}/skills/flow/SKILL.md` § 3), and the plan's fields are in `plan-discipline`. Edit only your own branch's record. Never add a shared status line ("current version", "recently shipped", "next up") to any doc: what shipped is `ls` over the history.

## Finished roadmap items

A PR never edits the roadmap to say something shipped, because that is the line PRs collide on. Its history entry says `**Closes:** <item title>`, word for word, and that marks the item done. List them with `grep -rhF '**Closes:**' <historyPath>`; delete finished items when you next regroom the roadmap. When the user's profile says history is not kept, the line goes in the feature record, and you search the folder of records.

## Follow-ups that wait for a file

An item that ends with `Surfaces when: <paths>` should come back when someone touches those files. Before you finish a change, list them with `grep -rn "Surfaces when:" <historyPath> <roadmapPath>` and raise any that names a file you touched. Don't widen the change for one without a yes. When the user's profile says history is not kept, search the folder of records.

## memory entry format (failure-pattern memory)

Memory entries live at `~/.claude/projects/<canonical-project>/memory/feedback_<short_snake_name>.md`. They are written at `/flow:ship` only when the guardrails in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Continuous improvement" pass. Required fields:

- **Source** — which review surfaced it
- **First seen** — YYYY-MM-DD on branch <name>
- **Source-diversity evidence** — which 2-of-3 sources (recurrence in time / two reviewers / one review + user correction) support this entry
- **Pattern** — the failure mode in 1–3 sentences
- **Why I missed it** — one line on the assumption or shortcut that led to the bug
- **How to catch it next time** — concrete check
- **Promotion target** — what the preflight rule would look like if this graduates
- **Fire log** — append YYYY-MM-DD on each subsequent firing; 2+ entries = promotion candidate (user-approved, not automatic)
