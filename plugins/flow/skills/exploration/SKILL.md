---
name: exploration
description: >-
  How to surface deferred ideas and follow-ups that carry a "Surfaces when:" trigger naming the files they apply to. Use before finishing code or UI work, to check whether any item's trigger names a file this change touched.
when_to_use: >-
  Trigger terms: "§ Exploration", "Surfaces when:", "anything queued for this file", "push further". Load when a change is implementation-complete and before `/flow:ship`; classify a match as inline-cheap, roadmap-concrete, or future-exploration.
user-invocable: false
---

# Exploration Surface Rule (flow plugin)

Applies to code and UI work anywhere in the project tree — there is no source-root restriction, which matters because three of four surveyed consumer repos are Swift/iOS with no lowercase `src/`, `app/`, `lib/` or `packages/` directory at all (E3, `dev-docs/research/2026-09-agents-md-vs-skills.md` §5.3). A consumer wanting different behaviour can ship a project-local rule that shadows this one (project-scope rules take precedence over plugin-scope rules).

Deferred items live in two places: `### Follow-ups` in the history entries (`flow.config.json.historyPath`), where every PR now records its own, and the roadmap's § Exploration (`flow.config.json.roadmapPath`), which holds the older ones. An item meant to come back carries a `Surfaces when:` trigger naming the files or area. Find them all with `grep -rn "Surfaces when:" <historyPath> <roadmapPath>`. When the user's profile says history is not kept, they sit in the feature records instead: search the folder that holds the file `${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py path` names.

## What this rule does

**Before finishing UI / code work**, run that grep for items whose `Surfaces when:` trigger names the file(s) you touched. If any match:

1. **inline-cheap candidates** — propose applying inline if the user agrees; the work is small (≤30 min, single concern). Don't auto-apply without surfacing.
2. **roadmap-concrete candidates** — mention to the user for awareness. They may want to scope/queue the item as a real PR after the current one ships, or defer.
3. **future-exploration items** — mention only if the current change opens a path toward exploring the item, or directly demonstrates the gap the item names. Otherwise leave alone — the trigger fired, but if there's nothing to do about it on this PR, don't burden the conversation.

## Why this exists

Deferred items decay if no one looks at them, and nobody reads every history entry. The trigger plus this rule bring the right item back when someone works in its area.

## Don't

- **Don't auto-apply** an inline-cheap finding without proposing first. The exploration item is a suggestion, not a queued task.
- **Don't expand scope** of the current PR to address every triggered item. One inline-cheap fix bundled into a related PR is fine; three is scope creep. The remaining items wait for their own pass.
- **Don't add new exploration items here** — `/flow:review-brief`'s push-further lens owns that. (A hands-on design session, such as the separate deep-dives plugin's `/deep-dives:puckett-uncommon-care`, may also leave ideas there, but only when the human asks.) This rule only reads.

## Coexists with safety.md

If the project ships its own `safety.md` rule (project-scope, paths-frontmatter-matched to safety-critical files), both this rule and `safety.md` may fire on the same change. They speak to different concerns:

- `safety.md` is about *not silently downgrading* existing safety behavior (error handling, persistence, sanitization) — protective, defensive.
- This rule is about *surfacing improvement opportunities* — generative, additive.

When both fire on the same file, honor `safety.md` first (preserve existing safety guarantees), then surface relevant Exploration items separately. The Exploration items themselves should already respect the safety surface (the push-further lens reads safety-critical paths while running), so collisions in practice are rare.
