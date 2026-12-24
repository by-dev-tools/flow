lens a63b1b89645e, sonnet-5.6
UX LENS
4 finding(s): 2 BLOCKER, 1 REDIRECT, 1 FOLLOW-UP

ISSUE 1 · BLOCKER · path
It says:
> "Undo sends `POST /tasks` with those fields, which makes a new task, and puts it back in the list."
Problem: Delete removes the row at once, and `comments`, `attachments` and `assignments` cascade with it. Undo restores only title, notes and due date, so anyone who deletes by mistake permanently loses the rest even after pressing Undo. The new task also has a new id, and the listed fields include neither `position` nor `list_id`, so it may not return to its place or even its list. A reload or closed tab loses the in-memory copy too.
Suggested: Keep the row. Mark it deleted (for example `deleted_at`), filter it out in `visible_tasks` (`server/tasks.py` says every read goes through it), have Undo clear the mark, and say when marked rows are purged (`server/jobs.py` already runs nightly). Add a Done-means line: after Undo the task has its comments, attachments, assignees and position.

ISSUE 2 · BLOCKER · fit
It says:
> "a small bar at the bottom of the list says "Deleted" with an "Undo" link. It fades out after 4 seconds."
Problem: `docs/design.md` says a notice "uses the `Notice` component" and "stays until dismissed or replaced". A 4-second custom bar breaks both. A keyboard or screen reader user may not reach Undo in time, and the plan gives no announcement or focus behavior while the deleted row (and likely the focus on it) disappears. "Deleted" also does not say which task.
Suggested: Use `Notice` with text naming the task (for example `Deleted "<title>"`) and an "Undo" action, kept until dismissed or replaced. Say that focus moves there with `focusNotice()` after a delete, and where it goes after Undo (the restored row). Replace "within 4 seconds" in Done means.

ISSUE 3 · REDIRECT · missing state
It says:
> nothing about a second delete, or about getting a task back once the bar is gone
Problem: `Notice` is replaced by the next one, so deleting two tasks by accident leaves only the second undoable. After a dismiss or reload there is no way back. The person needs to choose what "get it back" covers, because a recovery view is extra surface that the code should not decide on.
Suggested: State one of: (a) only the latest delete can be undone, and only while its notice is showing; or (b) there is also a "Recently deleted" view with a stated retention period. (a) fits the current scope.

ISSUE 4 · FOLLOW-UP · missing state
It says:
> nothing about Undo or delete being slow or failing
Problem: If the Undo request fails (offline, permission changed), the person may think the task is back when it is not. A failed delete could likewise show "Deleted" for a task that still exists.
Suggested: Show the notice only after the delete succeeds. While Undo runs, set `busy` on its button. On failure say what happened and keep a retry, for example `Couldn't restore "<title>". Try again.`
