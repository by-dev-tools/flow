# SAFETY: refuse a leading-'-' doc path in the resolver

Branch: conductor/fix-delete-docs-path
Deliverable: a PR
Next: waiting for Ben: merge the pull request (#204)

## Approvals

- plan revision 1: "yes", Ben, 2026-12-24

## Plan (revision 1)

**Mode:** tiny — no separate plan gate · **Surface:** non-visual

Goal. `resolve-doc-slot.sh` refuses any resolved doc path that begins with `-` before that path reaches `find`, `ls`, or `grep`. Callers degrade gracefully (exit 0 + warning message).

**In**
1. `plugins/flow/lib/resolve-doc-slot.sh`: add `case "$P" in -*)` guard after the planPath adjustment.
2. `plugins/flow/evals/run_doc_slot_resolution_evals.py`: add sec 3 (UNSAFE PATH output) and sec 4 (sentinel file at depth 1 survives a resolution of `P=-delete`).

**Out:** no changes to callers, ship's doc-gate guard, or profile code.

### Done means

- [x] The resolver refuses a path beginning with `-` (e.g. `historyPath: "-delete"`) with an UNSAFE PATH warning, before any `find`, `ls`, or `grep` call. *Verify:* `run_doc_slot_resolution_evals.py` sec 3 passes.
- [x] A directory named `-delete` on disk is unharmed: its files at depth 1 survive resolution. *Verify:* sec 4 passes (sentinel at depth 1 from cwd survives — the actual `find -maxdepth 1` attack zone).
- [x] The fix mutates correctly: revert the guard → sec 3 goes red. *Verify:* manual revert + `run_doc_slot_resolution_evals.py`.
- [x] No other `plugins/flow/**/*.sh` file uses `find`, `ls`, or `grep -r` with a config- or profile-derived path unguarded. *Verify:* `git grep -nE 'find |ls |grep -r' plugins/flow/**/*.sh` returns only the fixed file.
- [x] History entry has SAFETY marker. *Verify:* `dev-docs/history/2026-12-24-safety-refuse-leading-dash-doc-path.md` exists.

### Assumptions

- **HIGH** · `case "$P" in -*)` is POSIX-portable and matches any value whose first character is `-`; no shell in the test environment will interpret it differently.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | e263af0 | conductor brief reviewed; no open assumptions — tiny mode, no separate plan-critic run |
| build | tests | pass | e263af0 | run_doc_slot_resolution_evals.py: all cases pass including sec 3 + sec 4; mutation test (revert fix → sec 3 red) confirmed |
| verify | behavior | not needed | e263af0 | platform=library, no runnable target |
| review | correctness | pass | e263af0 | /flow:security-review: 0 BLOCKERs, 2 pre-existing NITs (unquoted $P in BROWSE, jq --arg style); APPROVED |
| review | security | pass | e263af0 | /flow:security-review APPROVED — injection vector closed; command-line sites table in history entry |
| review | accessibility | not needed | e263af0 | diff contains only .sh and .py; no UI files touched |
| review | design | not needed | e263af0 | no visual/UI surface in diff |
| review | coverage | pass | e263af0 | /flow:audit-coverage: 1 behavior (B1), 1 declared criterion covers it, 0 gaps |
| review | plan match | pass | ea70486 | all Done means lines completed; fix matches plan in/out; no undeclared behaviors |

## Decisions

- **Refuse, not prefix `./`**: consistent with ship's own guard at lines 973-976, simpler, and covers profile-derived paths that ship's config-only guard does not reach.
- **Exit 0**: the resolver provides context for a reader, it does not gate. Callers degrade gracefully.
- **Guard after planPath adjustment**: covers the final resolved value regardless of source.

## Open questions

None.
