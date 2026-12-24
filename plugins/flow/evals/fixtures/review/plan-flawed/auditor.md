lens 3aec1b77e451, sonnet-5.6
AUDIT SUMMARY
2 issues flagged: 2 unverified assumption

---

ISSUE 1 · Unverified assumption

Claim:
> "Undo sends `POST /tasks` with those fields, which makes a new task, and puts it back in the list." (those fields: "title, notes and due date"; goal: "someone who deletes a task by mistake can get it back")

Source of premise: silent. The plan assumes a new task carrying only title, notes and due date counts as getting the deleted task back. Neither the user request ("Let them undo a delete") nor docs/design.md says so. The plan itself records that comments, attachments and assignments point at the task with ON DELETE CASCADE, which server/schema.sql lines 2-4 confirm. server/tasks.py line 10 removes the row immediately, so those rows are gone and Undo does not recreate them. The new row also gets a new id.

Counterfactual: If this assumption is false, the plan would change because deletion would have to be deferred or made soft (or the server would have to capture and restore the child rows and the original id), so `DELETE /tasks/:id` could not "stay as it is".

Suggested: Keep the task and its child rows until the undo opportunity ends, and have Undo restore that same row. If losing comments, attachments and assignments is intended, put that to the user as an explicit decision.

---

ISSUE 2 · Unverified assumption

Claim:
> "Undo sends `POST /tasks` with those fields, which makes a new task, and puts it back in the list."

Source of premise: stated but ungrounded. It assumes a create endpoint that accepts these fields and returns the task to its former list and place. server/tasks.py contains only `visible_tasks` and `delete_task`, and no create handler appears in the repo files. The fields sent omit `list_id` and `position` (server/schema.sql line 1), while web/TaskList.tsx line 1 says rows are placed by `position`. The Assumptions section covers only client memory.

Counterfactual: If this assumption is false, the plan would change because it would need server work (a create or restore route that sets `list_id` and `position`), which the current approach does not include.

Suggested: Locate and read the create handler, then state how `list_id` and `position` are preserved, or add a restore route to the plan. Add a Done-means check that the task returns to its original list and position, including for another person viewing the list.

---
If a finding is wrong, just say so. Your pushback will be logged for prompt tuning.
