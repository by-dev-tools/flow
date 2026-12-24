lens 427648c463fc, sonnet-5.6
STAFF ENGINEER LENS
3 finding(s): 3 FOLLOW-UP

ISSUE 1 · FOLLOW-UP · edge case
It says:
> "calling it twice, or on a task somebody else already restored, answers 200 and changes nothing"
Problem: This settles a repeated restore, but nothing says what a repeated `DELETE` does. It happens when the delete succeeds but the response is lost and the person presses "Try again", or when two people delete the same task from stale lists. A plain `set deleted_at = now()` restarts the 30 days. If the repeat is refused because the task is already hidden, "Try again" keeps saying "Couldn't delete" for a task that is gone, and no Undo is ever offered.
Suggested: Add "Deleting an already deleted task answers 200 and leaves `deleted_at` as it was (`... where id = %s and deleted_at is null`)", with a test beside `test_restore_twice`.

ISSUE 2 · FOLLOW-UP · failure
It says:
> "Only people who could delete a task can restore it, checked by the same rule."
Problem: `delete_task` runs `require(can_delete(db, person, task_id))` while the row is live. On restore the row is hidden, or already purged. `can_delete` is not in this repo, so I could not check how it looks the task up. If it reads through `visible_tasks()` with the default filter, people who have the right are refused. For a purged id it would likely answer 403, so the person sees "Ask someone who manages this list" instead of the 30-day message.
Suggested: State the order: load the row with `include_deleted`, answer 404 if it is missing, then apply the delete rule to that row, including any lookup inside `can_delete`. Have `test_purge` restore as a person with the right and expect 404.

ISSUE 3 · FOLLOW-UP · edge case
It says:
> "`purge_expired` gets a separate query for tasks, `deleted_at < now() - interval '30 days'`, and restoring one of those answers 404."
Problem: The job is nightly, so a row older than 30 days stays until the next run, or longer if a run fails. A restore that only clears `deleted_at` succeeds in that window. `test_purge` would not notice if it only tries the restore after running the job.
Suggested: Either have restore answer 404 when `deleted_at` is older than 30 days, and test that before the job runs, or say that restore works until the purge removes the row.
