lens a63b1b89645e, sonnet-5.6
UX LENS
5 finding(s): 0 BLOCKER, 0 REDIRECT, 5 FOLLOW-UP

ISSUE 1 · [FOLLOW-UP] · [words]
It says:
> "Deleting fails: "Couldn't delete 'Call the bank'. Check your connection and try again.", button "Try again"."
Problem: Restore has its own 403 words, but delete does not. `delete_task` checks `can_delete`, so someone who loses that right while the list is open is told to check their connection, and "Try again" can never succeed.
Suggested: Add "Deleting answers 403: "You can't delete 'Call the bank' any more. Ask someone who manages this list.", no button."

ISSUE 2 · [FOLLOW-UP] · [path]
It says:
> "It stays until it is dismissed or the next notice replaces it"
Problem: Nothing says how a person dismisses it. `Notice` has one message and one action (here "Undo" or "Try again") and no dismiss control. The 403 and 404 notices have no button, so they could stay on screen until a reload.
Suggested: Either say it stays until replaced or reloaded, or name the dismiss control, its keyboard key and where focus goes afterwards. The second changes `Notice`, which the design language limits to one action.

ISSUE 3 · [FOLLOW-UP] · [path]
It says:
> "It stays until it is dismissed or the next notice replaces it, and a reload clears it; only the latest delete can be undone."
Problem: Someone deletes A, then tries to delete B and it fails. "Couldn't delete B" replaces A's "Undo". A is still the latest task actually deleted, but the person can no longer bring it back, including after B's "Try again" also fails.
Suggested: State what happens here. For example, if the notice for a failed delete is dismissed or cannot be retried, A's "Undo" notice comes back. If losing it is intended, say so.

ISSUE 4 · [FOLLOW-UP] · [reach]
It says:
> "It appears once the server has confirmed the delete; until then the row stays, marked busy. Focus then goes to the next task, else the previous one, else the notice's button."
Problem: On a slow connection the person may have moved on to another task or a text field before the server answers. Moving focus then pulls them away mid-action, and typing or Enter lands on the wrong thing.
Suggested: "Focus moves only if it is still on the deleted row (or was lost with it); otherwise it stays put." Apply the same rule when Undo finishes.

ISSUE 5 · [FOLLOW-UP] · [missing state]
It says:
> nothing about what the notice does when the person switches to another list without reloading
Problem: If "Undo" is still showing on another list, pressing it restores a task that is not on screen. "Returns to its old place and takes focus" cannot happen.
Suggested: Say whether the notice clears on switching lists or stays. If it stays, say that Undo there restores the task, leaves focus where it is and still says "'Call the bank' is back."
