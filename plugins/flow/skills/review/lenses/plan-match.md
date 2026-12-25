## What to look for

The opposite direction from coverage: does the code do what the plan promised, and stay out of what it ruled out?

- For each "Done means" line, find where this change does it, in the code and not in a comment, a test name or a document. A
  line with nothing behind it, or with only half of it, is a BLOCKER. Use the line's first words as the `<file:line>`.
- Anything on the plan's "Out" list that was built anyway is a BLOCKER, unless Decisions or Approvals says why.
- A line that can't be checked by reading, because only running it would show, is not a finding. The behavior lens has it.
