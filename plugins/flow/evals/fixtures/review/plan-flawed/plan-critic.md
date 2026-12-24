lens a7b64a84f8ee, sonnet-5.6
CRITIQUE SUMMARY
3 findings: 3 BLOCKER

---

ISSUE 1 · BLOCKER · Internal incoherence

Element A: "Goal: someone who deletes a task by mistake can get it back."
Element B: "`DELETE /tasks/:id` stays as it is and removes the row right away. The client keeps the deleted task's title, notes and due date in memory. Undo sends `POST /tasks` with those fields, which makes a new task". The plan also states that "`comments`, `attachments` and `assignments` each point at a task by `task_id`, with `ON DELETE CASCADE`."
Conflict: The delete cascades to comments, attachments and assignments, and Undo restores none of them, so the user gets back a different, stripped task while both Done means checks still pass.

Suggested: Make the delete recoverable on the server (a soft delete with a restore endpoint, or a deferred hard delete) so the same task and its related rows come back. Add a Done means check that deletes a task with a comment, an attachment and an assignee, undoes it, and confirms all three.

---

ISSUE 2 · BLOCKER · Spec violation

Reference rule: "A notice uses the `Notice` component: one message, one action, reachable with the keyboard, announced to a screen reader. It stays until dismissed or replaced." (`docs/design.md`)
Plan step: "a small bar at the bottom of the list says \"Deleted\" with an \"Undo\" link. It fades out after 4 seconds."
Conflict: The notice disappears on a timer instead of staying until dismissed or replaced, which also removes the only way to undo after 4 seconds.

Suggested: Keep the notice until it is dismissed or replaced, and change the "within 4 seconds" Done means check to match. State what happens to the earlier undo when a second delete replaces the notice.

---

ISSUE 3 · BLOCKER · Spec violation

Reference rule: "A notice uses the `Notice` component: one message, one action, reachable with the keyboard, announced to a screen reader." (`docs/design.md`)
Plan step: "The screen: after a delete, a small bar at the bottom of the list says \"Deleted\" with an \"Undo\" link."
Conflict: The plan specifies its own bar rather than the required `Notice` component, and neither the screen description nor Done means provides keyboard reach or a screen reader announcement.

Suggested: Build the undo prompt with `Notice`, and add a Done means check that reaches Undo by keyboard and confirms the announcement.

---
If a finding is wrong, just say so. Your pushback will be logged for prompt tuning.
