lens 55d271a1149c, sonnet-5.6
EXPERIENCE LENS
4 finding(s): 1 BLOCKER, 2 REDIRECT, 1 FOLLOW-UP

---

ISSUE 1 · BLOCKER · Problem misframe
Artifact says:
> Undo sends `POST /tasks` with those fields, which makes a new task, and puts it back in the list.

Gap: Undo makes a lookalike, not the task the person deleted. The delete has already cascaded away its comments, attachments and assignments, and the plan resends only title, notes and due date, so its `position` is lost too. Both "Done means" checks would pass with all of that gone. The plan notes the cascades under "What we know" but never says what they mean for Undo.
Why it matters: Someone who presses Undo will believe they are safe and may find out much later that the discussion, files and owners are permanently gone, while others with the list open see the same stripped copy.
Suggested: Make delete a soft delete (for example, `deleted_at` on `tasks`), filtered in `visible_tasks`, which every read of `tasks` goes through. Undo clears it, so the same id, position and child rows come back, and the restore is announced to other viewers. Purge old rows in the nightly job in `server/jobs.py`. Add a "Done means" check that a task with a comment, an attachment and an assignee returns intact and in its old place.

---

ISSUE 2 · REDIRECT · Experience gap
Artifact says:
> a small bar at the bottom of the list says "Deleted" with an "Undo" link. It fades out after 4 seconds.

Gap: The only way back disappears on a timer, and the message does not say which task went. `docs/design.md` says a notice "stays until dismissed or replaced" and uses the `Notice` component, which already does this.
Why it matters: A person who notices the mistake late, or reaches Undo by keyboard or screen reader, can easily miss a 4-second window.
Suggested: Use `Notice`, naming the task (for example, Deleted "Book venue") with an "Undo" button, and no fade. Change "within 4 seconds" in "Done means" to match. A timed window would be a deliberate exception to the design rule for the person to approve.

---

ISSUE 3 · REDIRECT · Ambition ceiling
Artifact says:
> The client can keep one deleted task in memory.

Gap: Recovery lasts only until the next delete or a reload. The request is that people keep deleting tasks by accident, and the plan does not say whether a mistake noticed after either of those should still be recoverable.
Why it matters: Someone who deletes two tasks in a row, or spots the loss later, has no way back.
Suggested: Ask the person to choose between (a) undo from the notice only, with the latest delete replacing the earlier one, or (b) also a "Recently deleted" view with a stated retention period. With soft delete, (a) can ship now without blocking (b). The retention period before purge needs an answer either way.

---

ISSUE 4 · FOLLOW-UP · Experience gap
Artifact says:
> Clicking Undo within 4 seconds puts the task back in the list.

Gap: Only the success path is described. Nothing covers a failed delete or Undo, a second press while Undo is in flight, or where focus goes once the deleted row is gone.
Why it matters: A failed Undo that looks like nothing happened leaves the person unsure whether the task is safe.
Suggested: On delete, call `focusNotice()`. While restoring, set `busy` on the button. On failure, keep the notice up with what happened and a retry. After a restore, move focus to the returned row.

---
If a finding is wrong, just say so. Your pushback will be logged for prompt tuning.
