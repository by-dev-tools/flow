lens 9b7c7439ded2, sonnet-5.6
DESIGN ENGINEER LENS
2 finding(s): 1 BLOCKER, 1 FOLLOW-UP

ISSUE 1 · [BLOCKER] · [existing part]
It says:
> "a small bar at the bottom of the list says "Deleted" with an "Undo" link. It fades out after 4 seconds."
Problem: This builds a second notice beside `web/Notice.tsx` and breaks `docs/design.md`: a notice uses `Notice`, and it "stays until dismissed or replaced". A 4-second fade can remove Undo before someone using a keyboard or screen reader reaches it, or anyone who looked away. The plan also gives the one-off bar no keyboard access or announcement, both of which `Notice` already has.
Suggested: Replace the bar with `<Notice>` with one action, Undo, that stays until dismissed or replaced, and call `focusNotice()` after a delete. Drop the fade, and change "within 4 seconds" in Done means to match.

ISSUE 2 · [FOLLOW-UP] · [interaction state]
It says:
> nothing about what Undo looks like while the restore request is in flight or after it fails
Problem: Undo sends a `POST`. With no pending state, a second press can create the task twice. With no failure state, the person can't tell that the task did not come back.
Suggested: Pass `busy` to `Notice` while the request runs. On failure, keep the notice up with a message that says the restore failed and an action to try again.
