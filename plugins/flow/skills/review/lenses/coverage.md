## What to look for

Behavior this change adds, alters or removes that no "Done means" line in the plan would make someone test.

If your host has flow's `audit-coverage` skill, run it (in Claude Code, `flow:audit-coverage`). Each `ISSUE` it returns is a
QUESTION with `needs: declare + fence`, and what you recommend is the line you would add to the plan. If it says `WEAKENED`,
it did not read everything: read the files it names yourself before you call anything clean. If you can't, the
result is `unknown`. If it says it could not find the repo, the plan or the base, that is `unknown` too.

If there is no such skill, go through the diff hunk by hunk. For each thing a person or a caller would notice, name the line that
covers it. No line, one finding. Don't write the line into the plan yourself: that would be grading your own work.
