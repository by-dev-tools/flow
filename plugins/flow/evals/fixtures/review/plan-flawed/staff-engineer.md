lens 427648c463fc, sonnet-5.6
STAFF ENGINEER LENS
4 finding(s): 2 BLOCKER, 2 FOLLOW-UP

ISSUE 1 · BLOCKER · approach
It says:
> "`DELETE /tasks/:id` stays as it is and removes the row right away. [...] Undo sends `POST /tasks` with those fields, which makes a new task"
Problem: The delete cascades to `comments`, `attachments` and `assignments` (server/schema.sql), so they are gone before Undo is offered. The new task also has a new id, and the plan sends neither `list_id` nor `position`, so it cannot be relied on to return to its list or place. The person loses their work while the screen says they got it back.
Suggested: Replace the approach with a soft delete:
- Add a nullable `tasks.deleted_at`. Existing rows need no backfill.
- `DELETE` sets it, and a restore endpoint with a permission check clears it. Both call `announce_change`.
- Filter it in `visible_tasks`, which the lint rule makes the only read of `tasks`. Write it as `deleted_at is null and ({where})`, so that an `or` in a caller's clause cannot bring deleted rows back.
- Check that `can_delete`, or whatever guards restore, still finds a deleted row.
- Say how long deleted rows are kept. If they are to be removed later, add `tasks` to `purge_expired` (server/jobs.py) with its own condition. The existing loop deletes on `< now()`, so a `deleted_at` column passed to it as is would purge every deleted task at the next nightly run, inside no retention period at all.

ISSUE 2 · BLOCKER · proof
It says:
> "Clicking Undo within 4 seconds puts the task back in the list. *Verify:* click it"
Problem: This passes with the proposed re-create even though comments, attachments, assignees and position are lost.
Suggested: Make the check: delete a task in the middle of a list that has a comment, an attachment and an assignee, then undo. It has the same id, position and all three, a second open client sees it return, and it is still there after a reload.

ISSUE 3 · FOLLOW-UP · failure
It says:
> nothing about a delete or an undo request that fails
Problem: A failed delete could still show "Deleted". A failed undo could dismiss the bar and leave no way to retry, and a double click could send two restores.
Suggested: Show the bar only after the delete succeeds. Use `Notice`'s `busy` state while restoring, keep the notice until the restore succeeds, and on failure say so and offer a retry. Make restore safe to call twice.

ISSUE 4 · FOLLOW-UP · edge case
It says:
> "The client can keep one deleted task in memory."
Problem: Deleting a second task replaces the first one's undo, and a reload drops it. With the current hard delete, the first task is then unrecoverable.
Suggested: State that only the latest delete can be undone from the screen. With a soft delete the client needs only the task id, and earlier rows remain on the server.
