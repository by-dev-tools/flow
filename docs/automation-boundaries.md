# Automation boundaries & known limitations

The README describes the happy path: drive the loop and it advances on its own between the two human gates. This doc covers the edges — what runs automatically, what doesn't, and where the seams are. Read it before relying on any step firing by itself.

## What fires on its own, and what doesn't

Each skill has an invocation mode:

- **AUTO** — fires by itself when its trigger condition is met. You never type it. Two skills are AUTO: `/flow:log-disagreement` captures pushback when you dispute a finding in plain language; `/flow:contribute` (v1.11.0) drains the lesson-harvest queue into a draft PR back to the flow plugin, self-triggered by a flow-repo `SessionStart` hook (and an optional local job) so harvested lessons flow upstream without you running anything. `/flow:contribute` still never merges — you gate that.
- **BOTH** — you can type it, *and* it runs when `/flow:ship` calls it or when a matching phrase plus a diff-to-review triggers it. It won't cold-start on a bare "build me X".
- **`/flow:ship`** runs itself at the end of a driven loop, when you asked for a pull request, your plan or prototype approval is recorded, and the build is done. A check that can't pass (or can't run here) opens the PR as a draft that says so. It never starts from a cold request.

There is no MANUAL-only skill: every skill is at least model-invocable. Two things always need a person: the approval of a plan or prototype, and the merge. The work also stops for a person when an assumption it rests on is shaky, when it would cost money, expose data or can't be undone, when it needs access only you have, or when the same check keeps failing.

## Starting from a bare request

Install flow, open a session, and say "build me X" with no slash commands, and Claude may load `/flow:flow` or one of the four rule-skills. Their descriptions are always in its context; whether it pulls one in is its judgment, not a path match (a plugin cannot ship path-activated rules — see § "Rules" in `plugins/flow/docs/workflow.md`). To be sure, type `/flow:flow` and what you want.

If it loads `/flow:flow`, it writes a plan or a prototype and asks for your approval before it builds. After your yes it goes on to what you asked for, which can include pushing a branch and opening a pull request. It never merges. The plugin's one hook does nothing in a session that hasn't run `/flow:ship` or `/flow:ship-spike`.

Otherwise nothing else runs: no audit, plan critique, review, verify-build or ship pipeline, until you or a phrase trigger invokes it. The plugin registers no hooks by default.

`/flow:critique-plan`, `/flow:audit-plan`, `/flow:audit-completion`, and `/flow:ship-spike` are all model-invocable within a driven loop (Claude fires them at the plan / present / spike-end points), but none of them starts from a bare request on its own. `/flow:ship` runs only after the loop has been driven all the way to Step 8; it won't start itself from a cold request either.

## Soft enforcement

What counts as ready is *guidance* — a rule plus the skill descriptions — not a hard hook. The mechanical backstop is `/flow:verify-build` inside the ship pipeline: a FAIL or Unknown regression routes to a draft PR with a pinned `🚫 NOT READY TO MERGE` manifest, never a merge-ready PR on a non-PASS build. An Edit|Write scope check is planned but not yet shipped.

The two human gates never move: **plan approval** (Step 2) and **merge** (Step 11).

## Hard enforcement

- **Finishing a ship: a Stop hook.** Once a session has run `/flow:ship` or `/flow:ship-spike`, it can't stop with that branch's commits unpushed or its PR's CI failing. It is sent back once per commit for failing CI and once per branch for unpushed commits, at most five times a session, and it still asks before pushing a fix. It stops normally when it's waiting on you, asking a question, blocked, or waiting on background work; a wait the hook doesn't recognize costs one extra turn. It ignores uncommitted edits and work on other branches. Without `gh` or a network it lets the session stop and says so.
- **Commands an agent never runs: Claude Code deny rules**, only if you say yes when `/flow:doctor` offers them. They cover force pushes (not `--force-with-lease`), `git reset --hard` and reading `.env` files, plus an auto-mode rule against weakening tests. They match the text of a command, so a script or `git -C dir push --force` gets past them. Claude refuses these even when you ask for them; to undo, remove them from `~/.claude/settings.json`. Protect shared branches on the server too.

## Known limitations

- Regex artifact detection misses files with no extension or unusual paths.
- Tool-call history truncates at 50 calls.
- Bounding logic occasionally grabs the wrong user turn on short follow-ups.
- Plan/completion mode detection is heuristic.
- SwiftUI proxy handling is hardcoded; other frameworks need explicit additions.
- The eval harness reads pre-recorded `.expected.txt` files for the auditor + plan-critic — regression-only, not live correctness validation.
- `/flow:init` (auto-create scaffolding with detection + prompting) is deferred; today's path is `bootstrap.sh` plus manual placeholder fill.
- The PR `## Test plan` is rendered from the verify-build findings buffer, so a checked box attests **behavioral/text** verification by an adversarial judge — *not* visual correctness. Rendered-visual judging is on the roadmap. The attestation also only covers criteria the plan **declared** in its `**Spec-walk:**` block; `/flow:audit-coverage` closes the worst of that under-declaration hole but is best-effort LLM judgment, not a deterministic guarantee. It is not a substitute for the human read at the merge gate.

## Lineage

This repo was previously published as `byamron/llm-auditor` (marketplace) hosting the `assumption-auditor` plugin. It was renamed to `by-dev-tools/flow` on 2026-05-23 and restructured into the marketplace + plugin shape in v1.0.0. Pre-v1.0.0 content is recoverable via `git checkout pre-flow-plugin`. GitHub redirects `byamron/llm-auditor` → `by-dev-tools/flow`, so old clones still pull from the same place.

Per-version detail: [`changelog/`](../changelog/) — one file per release note.
