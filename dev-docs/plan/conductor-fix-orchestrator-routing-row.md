# The orchestrator routes to the top tier

Branch: conductor/fix-orchestrator-routing-row
Deliverable: a PR
Next: waiting for Ben: merge the pull request

## Approvals

- plan revision 1: "yes", Ben, 2026-12-25

## Plan (revision 1)

**Mode:** tiny — no separate plan gate · **Surface:** non-visual

Goal. `/flow:spawn`'s routing table sends the orchestrator to the top tier at medium effort, because the seat now judges on the human's behalf.

**In:** the row and a short reason in `plugins/flow/skills/spawn/SKILL.md` § 2; one dated line in `research/2026-08-22-conductor-orchestration.md` § 6; a feedback entry; the history entry and release note that ship writes.

**Out:** every other row, the sensitive-path floor, and the research note's own table.

### Done means

- [x] The orchestrator row in `/flow:spawn` § 2 reads top-tier, long-context, medium effort. The reason, a fresh context as the token lever, and low effort only for pure relay turns (with its cache cost) sit under the table, in tier names and with no model ids. *Verify:* read § 2.
- [x] The escalation rule says that starting one tier down is for workers, and that the orchestrator starts at its row. *Verify:* read § 2.
- [x] No shipped file still calls the orchestrator mid-tier. *Verify:* `git grep -niE 'orchestrator.*mid[- ]tier' -- plugins template README.md` prints nothing, and the same pattern does match the old row on `origin/main`.
- [x] The research note keeps its table and carries one dated line pointing to the feedback entry. *Verify:* `git diff origin/main -- research` shows only added lines.
- [x] The feedback entry states the rule and cites FB-0091 and FB-0140. *Verify:* read `dev-docs/feedback/2026-12-25-orchestrator-runs-top-tier.md`.
- [x] The eval harnesses pass. *Verify:* `tools/eval-sweep.sh`.

### Assumptions

- **HIGH** · No eval pins the old row: a grep for the row and for "mid-tier" finds nothing under `plugins/flow/evals`.
- **MEDIUM** · Top tier beats mid-tier for this seat. It is a judgment Ben approved, not a measurement; the feedback entry says so and names the test that would settle it.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 7bb3563 | /flow:critique-plan: APPROVED, no findings |
| build | tests | pass | 192f83c | all 53 eval harnesses exit 0 |
| verify | behavior | not needed | 192f83c | platform is library, so there is nothing to run; each Done means line was checked by its own Verify step |
| review | correctness | pass | 192f83c | fresh reader: nothing must change; its one wording nit is applied and re-read |
| review | security | pass | 192f83c | fresh reader: no gate, floor or approval weakened, no secrets; /flow:security-review skipped itself (no source files) |
| review | accessibility | not needed | 192f83c | no UI files in the diff |
| review | design | not needed | 192f83c | nothing people see changed |
| review | coverage | pass | 192f83c | /flow:audit-coverage: 6 behaviors, all covered |
| review | plan match | pass | 192f83c | fresh reader: the diff does what Done means says and nothing outside it |

## Decisions

- **A new feedback entry, not an edit to FB-0091.** FB-0091 says to route the seat from the table and log why. It doesn't say which tier, and it still holds.
- **The escalation rule now excludes the orchestrator.** "Start one tier down" sits right under the table and would otherwise contradict the new row.
- **The low-effort line names its cache cost.** The same section says that changing effort mid-session breaks the prompt cache, so advice to drop effort for some turns has to carry that cost.

## Open questions

None.
