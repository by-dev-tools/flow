lens 55d271a1149c, sonnet-5.6
EXPERIENCE LENS
2 finding(s): 2 FOLLOW-UP

---

ISSUE 1 · FOLLOW-UP · Experience gap
Artifact says:
> Several people can have the same list open

Gap: The plan covers reads of a deleted task, but not a teammate who saves an edit, comment or attachment against it before their list refetches, or from a view still open. The row now stays, so such a write can succeed against a hidden task, where the hard delete would have rejected it.
Why it matters: The teammate believes their work was saved, but it disappears from view and is purged after 30 days unless someone restores the task.
Suggested: Have every write to a task, or to its comments, attachments and assignments, check `visible_tasks()` first. When it refuses, keep the typed text and say the task was deleted. Add a second-client case to the tests.

---

ISSUE 2 · FOLLOW-UP · Experience gap
Artifact says:
> It stays until it is
> dismissed or the next notice replaces it, and a reload clears it; only the latest delete can be undone.

Gap: The plan does not say what happens when an earlier request finishes after a later delete. If someone presses Undo on task A and deletes task B while that runs, A's "is back" or failure notice could replace B's Undo. A failed delete or restore of an older task could do the same.
Why it matters: Someone deleting several tasks in a row could lose the Undo for the latest one, which the plan says stays available.
Suggested: A late success for an older task should not replace a newer delete's Undo notice (the returned row is confirmation enough). State which notice wins when an older request fails, and cover it in `test_notice_states`.

---
If a finding is wrong, just say so. Your pushback will be logged for prompt tuning.
