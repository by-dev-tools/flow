## 2026-12-23 — Prompt-audit fixes to the project config, and the dev-only `/ship` retired

- **Branch:** `docs/prompt-audit-fixes`
- **Commit / PR:** [this commit]

### What was done
Applied the project-file findings from `/claude-api prompt-audit` (run 2026-12-23, target Opus 5.5) and
retired the project-only `/ship` command, both approved by Ben ("yes").

- `.claude/rules/general.md` no longer tells every session to `cat dev-docs/feedback/*.md` — the folder is
  134 entries / ~450 KB (~110k tokens). It now says to grep the folder for the topic and read the matches.
  `planner.md` and `domain.md` carried the same line and got the same fix.
- Stale facts removed: `safety.md` pointed at "line ~90" (the handler is ~line 199) and called the
  security/a11y reviewers placeholders "until PR 2"; `CLAUDE.md` said the template directory ships "in
  PR 3" (it exists: `template/base/core-docs/`), that `/flow:ship` lands "in PR 2", and called the ship
  skill "new".
- The project agents dated from the 2026-04-21 template: `docs.md` named `history.md`/`feedback.md` (both
  are one-file-per-entry folders) and required a commit SHA that `documentation.md` lets be a forward
  reference; `planner.md` targeted an "Active work items" section `plan.md` does not have, with a plan
  shape that predates the plan-discipline fields; `domain.md` read "UX goals" that `plan.md` never had.
  `preship`'s report labels named the old files.
- `.claude/skills/ship/SKILL.md` deleted. It ran `gh pr create` and `gh pr merge` directly, which
  contradicts `general.md` ("Never invoke `gh pr create` directly… Always invoke `/flow:ship`") and the
  human merge gate. Its one rule not stated elsewhere — a new skill is registered at three catalog sites,
  never the manifests — moved into `safety.md` beside the manifest-description rule. The
  `run_prototype_gate_evals.py` exemption that named the file was pruned (the eval's own
  `gate-exemptions-still-exist` check requires it).

### Why
Ben asked for the audit (a step of the model-era refresh); stale instructions are followed literally by
current models, and the feedback read was the single largest per-session token cost in the config.

### Tradeoffs
- **Grep-by-topic can miss a relevant correction** that `cat`-all would have shown. Accepted: no session
  was actually reading 450 KB, so the old rule was unenforced in practice; the grep is the read that
  happens. The plugin's security-review skill already uses the same browse/select pattern.
- **Not changed here, deliberately:** the incident narratives inside `general.md` and `CLAUDE.md` (flagged,
  not rewritten — each rule is still correct, and trimming them is Phase 6's diet), the category-scoped
  approval gates in `general.md` (a gate Ben set; flagged for him), and every plugin finding (stale
  `Co-Authored-By` model pins in ship/ship-spike/land, numeric word caps in reviewer prompts, 1.6–2k-char
  skill descriptions carrying auto-invocation rules, `ship/SKILL.md` size) — those are Phase 6 inputs.
