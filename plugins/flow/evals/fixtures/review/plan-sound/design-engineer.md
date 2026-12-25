lens 9b7c7439ded2, sonnet-5.6
DESIGN ENGINEER LENS
2 finding(s): 2 FOLLOW-UP

ISSUE 1 · [FOLLOW-UP] · [hierarchy]
It says:
> "When the last task is deleted, the list shows `ListState`'s empty state under the notice, which is outside the list."
Problem: This puts the notice above the list, but the plan never says whether it stays in view, and `web/Notice.tsx` says nothing about position. If it sits in the page flow, someone who deletes a task far down a long list may never see "Undo", especially since focus goes to the next task and not to the notice.
Suggested: Add to "The screen": "The notice is visible at any scroll position and covers no row or control", or name the existing placement if `Notice` already provides one.

ISSUE 2 · [FOLLOW-UP] · [interaction state]
It says:
> "until then the row stays, marked busy."
Problem: `Notice` has a `busy` state, but I found none for a task row (`web/TaskList.tsx` is only a stub here). Without a stated treatment, one may be made up for this feature, and a busy row may not be distinguishable from a disabled or selected one.
Suggested: Name the existing row or button busy treatment to reuse. If there is none, say what it looks like, using existing tokens, and that the row's delete control cannot be pressed again meanwhile.
