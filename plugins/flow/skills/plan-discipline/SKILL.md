---
name: plan-discipline
description: >-
  The required fields of a flow plan: mode, goal, scope in/out, Spec-walk and Visual-walk checkboxes, a HIGH/MEDIUM/LOW confidence verdict per load-bearing assumption, risks, and files touched. Use when writing, editing, or reviewing a plan, and before the pre-execution gate — plan approval, or prototype approval on D1's prototype-first path.
when_to_use: >-
  Trigger terms: "write a plan", "plan.md", "Spec-walk", "acceptance criteria", "confidence verdict", "mode: spike", "mode: tiny", "approve the plan". A LOW verdict is an automatic gate, so load this before recording one.
user-invocable: false
---

# Plan-discipline rule (flow plugin)

Applies when writing a plan in response to a user request (step 2 of the loop in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`), in the feature record of the branch the work is on. `${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py path` prints where that is, and the record's layout is on the loop page (`${CLAUDE_PLUGIN_ROOT}/skills/flow/SKILL.md` § 3). One record per branch, so two open PRs never edit the same plan.

## Before drafting a plan

Read the source-of-truth docs that govern the change. Paths come from `flow.config.json` slots with defaults:

- **Spec doc** (`flow.config.json.specPath`) — feature scope and decisions
- **Feedback doc** (`flow.config.json.feedbackPath`) — synthesized user preferences and corrections. A profile may keep none; say so and go on
- **Design-language doc** (`flow.config.json.designLanguagePath`) — visual and interaction rules (UI projects)
- **The feature record**, if the branch already has one — continue from its `Next` line
- Any doc the user pointed to in the request

A plan that contradicts one of these silently is a wasted iteration. Surface the conflict during Clarify (step 1) and resolve it before drafting.

## Required plan fields

Every plan must include:

1. **Mode** — `feature` (default), `spike`, or `tiny`. See `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` for what each skips.
2. **Goal** — 1–3 sentences in user terms.
3. **Scope (in)** / **Scope (out)** — what's deliberately not happening.
4. **"Done means" checkboxes** (`### Done means`; `**Spec-walk:**` reads the same) — every numbered/bulleted requirement from the spec or user request becomes a checkbox. For each: the user-perceptible behavior, and the test or verification step that pins it. Test-first for spec contracts.
5. **Confidence verdict per load-bearing assumption** — see below.
6. **Risks**. An open question goes under the record's own `## Open questions`, where it keeps code from merging itself until somebody answers it.
7. **Files touched** — anticipated paths.
8. **Visual-walk** *(UI changes only — when `flow.config.json.uiSurface` is true and the diff has a UI surface)* — declared visual/UX acceptance criteria, parallel to Spec-walk. Each is a checkable assertion naming a user-perceptible visual state and how it's checked. Cover more than the happy-path look — span static state, token/motion, AND interaction/a11y: e.g. "empty/loading/error state renders correctly, not a blank panel"; "primary button uses the accent token, not a hardcoded hex"; "enter motion ≤ 200ms"; "opening the dialog moves focus into it and Esc closes it"; "the submit control shows a loading state and is disabled while the request is in flight". Write them against the design-language doc (`flow.config.json.designLanguagePath`). These are the criteria the agent dials in against at Step 8/9 (`${CLAUDE_PLUGIN_ROOT}/docs/workflow.md`) and the human signs off on at the merge gate. **When there is no visual surface, write `**Visual-walk:** N/A — <reason>`** — this is a *contract* `/flow:verify-build` parses, not a style note. The exact rule, the four shapes that do **not** mean it, and one counter-intuitive case are in [§ Visual-walk: the N/A convention](#visual-walk-the-na-convention) below.

**Visual-walk criteria are declaration only** — they are not yet mechanically verified (that's a later link in the Deliverable-quality roadmap track); today's consumers are the agent's visual dial-in and the human at both gates.

`spike` mode replaces (4) with a single "Research question" line and (5) with a "Disposability" line. `tiny` mode skips (4) and (5) entirely but still names the file + the one-line change. `Visual-walk` (8) is appended, not inserted — it applies only to UI changes and is **N/A under `tiny`**. It is **N/A for a non-visual `spike`**, but a **visual/interaction `spike`** should still declare one: `/flow:verify-build` §5a captures frames + renders the ephemeral walkthrough only when a `Visual-walk` block is present (on a `uiSurface:true` project), independent of mode — so a visual spike without one gives §5a no declared states to capture and the walkthrough you wanted isn't produced (see `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § Spike mode). The (4)/(5) mode-override references above are unaffected by its addition.

**One list of each kind.** `/flow:verify-build` reads only the **first** "Done means" and the first Visual-walk block in the record, and warns if there are more. When the scope changes, raise the plan's revision number and edit the lists in place.

## Visual-walk: the N/A convention

Field 8 above is the only plan field a parser enforces, so its exact shape is written out here rather than inline.

**When there is no visual surface, write `**Visual-walk:** N/A — <reason>`.** This is a *contract*, not a style note: `/flow:verify-build` parses it, and getting the shape wrong makes `/flow:ship` demand a rendered walkthrough and a picture for a change that has no UI. Omitting the block entirely means exactly the same thing, so either is correct.

The rule, stated once: the heading text must **open** with `N/A`, `N.A.`, `NA`, `none`, `nil` or `not applicable`, that token must be followed by **nothing or a separator**, the block must list **no** `- [ ]` items, and **the reason must say WHY there is no surface** — not when one is coming, not where to find it. Four shapes therefore do *not* mean it:

- **A bare `**Visual-walk:**`** with no items means something different and deliberate: "there is a visual surface whose states I am not enumerating." §5a captures the launch state. It is not a denial, and it is not a typo.
- **A denial heading that still lists items** is read as listing items — the assertions win, and you get a warning naming the contradiction.
- **A deferral** — `None, will fill in later`, `N/A — TBD`, `NA: pending the prototype`, `N/A — deferred`, `N/A — awaiting design`, `N/A — in the next PR`. These say *when*, and a thing that arrives later exists.
- **A redirection** — `N/A, see the prototype for frames`, `N/A — mockups attached`, `N/A — see Figma`, `N/A — covered by #456`. These say *where*, and a thing kept elsewhere exists. Whether the review already happened is the human's call at the merge gate, not something a parser should infer from prose.

**The one counter-intuitive part, so you don't hit it:** naming a visual artifact in the reason reads as a redirection **even when you negate it**. `N/A — no frames needed`, `N/A — nothing to capture` and `N/A — no screenshots in this change` all keep forcing, because `frames` / `capture` / `screenshots` / `mockups` / `prototype` / `recording` are read as "these exist somewhere". Say why the surface is absent instead — `N/A — backend only`, `N/A — nothing visual`, `N/A — no file matching uiFilePatterns is in scope` all read correctly. `N/A for this PR` is also not recognised: the token has to be followed by a separator, not run into prose. For the deferral and redirection wordings the parser recognises, you get a `[WARN]` naming the line and which reading it took. **Be aware what that recognition is:** a word list, not an understanding. An unusual phrasing — `postponed`, `waiting on design`, `tracked in #200`, `storybook covers it` — is read as a plain denial and skips capture **with no warning at all**. That is a known limitation of the current implementation, not a judgment about your plan, and it is why the `N/A — <why the surface is absent>` form is worth preferring over a creative one.

**The same rule applies inside a qualifier on the label.** If you write
`**Visual-walk (TBD):** N/A` or `**Visual-walk (see Figma):** N/A`, the deferral or redirection
counts exactly as it would in the reason — the heading keeps forcing, and you get the same
`[WARN]`. A qualifier that carries no such word is fine and reads normally
(`**Visual-walk** *(UI only)*: N/A`, `**Visual-walk (post-merge):** N/A — backend only`).

Prefer the em-dash form, `**Visual-walk:** N/A — <reason>`.

## The moved gate (D1 prototype-first path)

On a UI-surface change routed through **`/flow:prototype`**, the human's pre-execution gate is **prototype approval**, not plan approval — the gate *moves*, it does not double. Three consequences for a plan written on that path:

1. **The plan is written AFTER the prototype is approved**, against a design that survived contact. Writing it first anchors both parties: the human reads a committed-looking plan and pushes back less on the prototype, which is backwards, since the prototype is the cheap thing to change.
2. **It anchors to the approval record.** The record's `## Approvals` carries two committed lines — `**Pre-execution gate:** prototype` and `**Prototype approved:** <sha256> · "<verbatim quote>" · <stamp>` — written at gate 1. `.flow/` is gitignored, so those lines are the durable half, and `prototype-gate.py gate-execute` reads them plus the active Spec-walk block before Execute may proceed.
3. **It gets no second human gate** — but that raises the bar rather than lowering it. Machine review is the only thing there, so it is `/flow:critique-plan` + `/flow:audit-plan` (+ `/flow:audit-coverage` in prototype-source mode once that ships). Until then it is a form-and-coherence check and **explicitly not a completeness check**; the completeness backstop is `/flow:audit-coverage` post-execution at `/flow:ship` Step 2.

A **design brief** also declares `Mode`, and that declaration scopes the pre-prototype phase **only** — it is not inherited here. `Mode: tiny` in a brief means "this surface doesn't earn a prototype"; the plan still declares its own mode against the usual 1–3-line bar.

## Confidence verdict

The trigger for a "load-bearing assumption": **would I plan a different feature if this assumption flipped?**

For each load-bearing assumption, declare:

```
- **HIGH** · <what you're assuming, and what supports the rating>. If it flips: <what would change>
```

One line each, and nothing else under that heading: where flow merges for the owner, a script lets only that pass. With none, write `- None.`

If "If it flips" answers "the entire approach," confidence is automatically **LOW**.

### Behavior per level

- **HIGH** — proceed on user approval, normal path.
- **MEDIUM** — proceed; surface the assumption in step 8 (Present) so the user can redirect before `/flow:ship`.
- **LOW** — **automatic gate.** The plan cannot proceed. First do what needs nobody: read the code, look it up, measure it, try it. If that settles it, write what you found and raise the rating. If what is left is something only the user can supply, surface the question to them in the Clarify/Plan conversation and wait for an explicit answer that resolves the assumption (which then upgrades to HIGH or MEDIUM). The workflow's actual enforcement is this gate; `/flow:critique-plan` is advisory.

Do not lower confidence to dodge the gate. If two reasonable answers would meaningfully change the implementation, that's MEDIUM at minimum.

## Why this matters

Three consumers benefit from these reads + structured output:
1. **You, the planner** — the plan is informed by documented decisions instead of inventing them.
2. **`/flow:critique-plan`** — the critic loads these docs deterministically via its preprocessor (using `flow.config.json.referenceGlob` to find them); planner-side reads help avoid violations in the first place. The critic treats LOW-confidence plans as REDIRECT findings, but the workflow's actual enforcement is the LOW gate above.
3. **The user** — confidence verdicts make the plan's risk surface visible without forcing the user to re-derive it from the prose.
