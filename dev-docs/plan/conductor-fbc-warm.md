# Feedback consolidation pass

Branch: conductor/fbc-warm
Deliverable: a PR
Next: waiting for Ben: merge the pull request, which approves the deletions

## Approvals

- plan revision 1: "1. Yes", Ben, 2026-12-24
- plan revision 1: "Yes on 1 and 2", Ben, 2026-12-26

## Plan (revision 1)

**Mode:** tiny (docs only) · **Surface:** non-visual

Goal. Flow's own feedback entries and saved lessons say each rule once. Ben's rule, 2026-12-23: "It shouldn't be outlawed from appending if it's justified, but the goal is to evolve and keep efficient and not messy."

**In:** `dev-docs/feedback/`; the four lessons #209's table folds into `.claude/rules/`; deleting `.flow-lessons/` and `dev-docs/contributions-rescue/`; re-pointing citations outside `plugins/`; the history entry.

**Out:** anything under `plugins/` (another worker owns it); changing what any rule says.

### Done means

- [x] The four lessons #209's table names are folded into the rules it names, the other six are dropped, and `.flow-lessons/` and `dev-docs/contributions-rescue/` are gone. *Verify:* read the diff of `.claude/rules/`; list both folders.
- [x] Entries that state the same rule are one entry that keeps the general rule and cites each incident in a line; entries superseded by a later decision or enforced by code are retired and what enforces them is named. *Verify:* read `dev-docs/feedback/` and its README.
- [x] Ben's quoted words are kept wherever an entry quoted him. *Verify:* compare the quotes in the old "What was said" sections with the new entries.
- [x] Every old FB id still resolves to an entry or to the README's retired table. *Verify:* search the feedback folder for each id.
- [x] Citations of retired files outside `plugins/` and outside records of the past are re-pointed; shipped files under `plugins/` that cite a retired entry are listed in the PR, not edited. *Verify:* `git grep` for each retired filename.
- [x] The PR body leads with one kept / merged into / retired-because table, one row per entry, has a `Deletes:` line for each deleted file, and reports entries and lines before and after. *Verify:* read the PR body. The table is first inside the folded block, because flow's renderer puts the decision above it.

### Assumptions

- **HIGH** · An old id cited in code or a record still resolves, because each merged entry lists the ids it holds and a search of the folder finds it.
- **MEDIUM** · The grouping changes where rules live and not what they say. It is a judgment over 139 entries; the table lets Ben check each move.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | 8e8f625 | /flow:critique-plan: APPROVED, no findings |
| build | tests | not needed | ae607cc | flow.config.json has no preflightCmd; tools/eval-sweep.sh run by hand: 48 of 48 harnesses green |
| review | correctness | pass | ae607cc | a fresh reader, 2 of 2 files: 2 smaller findings |
| review | security | pass | ae607cc | a fresh reader, 2 of 2 files: nothing found |
| review | accessibility | not needed | ae607cc | no file with an accessibility surface changed |
| review | design | not needed | ae607cc | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | ae607cc | platform is library, so there is nothing to run |
| review | coverage | pass | ae607cc | a fresh reader, 2 of 2 files: nothing found |
| review | plan match | pass | ae607cc | a fresh reader, 2 of 2 files: 1 smaller findings |

## Decisions

- **What the two approvals answered.** The first: a one-time consolidation of flow's own feedback entries. The second: #209's lesson table. Both as relayed in the dispatch brief.
- **Merged entries keep one old filename** and list the ids they hold, so filename and id citations need the fewest edits.
- **Paths cited in history entries and old plan records are left alone.** They record what was true then.
- **The plugin's copy of the documentation rule is not mirrored** for the lesson folded into `.claude/rules/documentation.md`, because `plugins/` is out of scope.

## Open questions

None.
