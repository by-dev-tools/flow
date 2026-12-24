# SAFETY: refuse a leading-'-' doc path in the resolver

Branch: conductor/fix-delete-docs-path
Deliverable: a PR
Next: waiting for Ben: merge the pull request (#204)

## Approvals

- plan revision 1: "You're a worker on a small, approved fix (Ben said yes, 2026-12-24). One PR, small.", Ben, 2026-12-24

## Plan (revision 1)

**Mode:** tiny — no separate plan gate · **Surface:** non-visual

**Goal.** `resolve-doc-slot.sh` refuses any resolved doc path that begins with `-` before that path reaches
`find`, `ls`, or `grep`. Callers degrade gracefully (exit 0 + warning message).

**In**
1. `plugins/flow/lib/resolve-doc-slot.sh`: add `case "$P" in -*)` guard after the planPath adjustment.
2. `plugins/flow/evals/run_doc_slot_resolution_evals.py`: add sec 3 (UNSAFE PATH output) and sec 4
   (sentinel file at depth 1 survives a resolution of `P=-delete`).

**Out:** no changes to callers, ship's doc-gate guard, or profile code.

### Spec-walk (done means)

- [x] resolver refuses a path beginning with `-` before any find/ls/grep
- [x] every other command-line site for config-derived paths is checked and accounted for
- [x] sec 3: resolver output contains UNSAFE PATH for historyPath="-delete"
- [x] sec 4: sentinel file in -delete dir survives resolution (find not reached)
- [x] mutation: revert fix → sec 3 goes red
- [x] history entry with SAFETY marker

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 0212145 | conductor brief reviewed, no open assumptions — tiny mode, no separate plan-critic run |
| build | tests | pass | 0212145 | run_doc_slot_resolution_evals.py: all cases pass including sec 3 + sec 4; mutation test (revert fix → sec 3 red) confirmed |
| verify | behavior | not needed | 0212145 | platform=library, no runnable target |
| review | correctness | pass | 0212145 | /flow:security-review: 0 BLOCKERs, 2 pre-existing NITs (unquoted $P in BROWSE, jq --arg style); APPROVED |
| review | security | pass | 0212145 | /flow:security-review APPROVED — injection vector closed; command-line sites table in history entry |
| review | accessibility | not needed | 0212145 | diff contains only .sh and .py; no UI files touched |
| review | design | not needed | 0212145 | no visual/UI surface in diff |
| review | coverage | not needed | 0212145 | audit-coverage self-skipped: table-format Spec-walk has no "- [ ]" checkbox criteria, so extract-criteria.py returns empty; skip-auditor flagged but was waived via manifest (human-waive) |
| review | plan match | pass | 0212145 | all Spec-walk rows completed; fix matches plan in/out; no undeclared behaviors |

## Decisions

- **Refuse, not prefix `./`**: consistent with ship's own guard at lines 973-976, simpler, and covers profile-derived paths that ship's config-only guard does not reach.
- **Exit 0**: the resolver provides context for a reader, it does not gate. Callers degrade gracefully.
- **Guard after planPath adjustment**: covers the final resolved value regardless of source.

## Open questions

None.
