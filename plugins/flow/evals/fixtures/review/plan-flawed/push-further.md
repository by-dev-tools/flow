lens e42c35c3f3d0, sonnet-5.6
PUSH-FURTHER (quality, not scope)

[push-further / artifact-revision]
Name the deleted task in the notice
Observation: The bar says only "Deleted". Someone who deleted by accident may not know which row they hit, so they cannot tell whether Undo is worth clicking. The client already keeps the title, and docs/design.md says "Words say what happened and what to do next."
Direction: Specify the message as Deleted "<task title>" with the single action "Undo", truncating a long title so that the action stays visible.

[push-further / artifact-revision]
Put the task back where it was
Observation: "Puts it back in the list" is also satisfied by appending the task at the end, which leaves the person looking for it. Recovery feels complete when the row reappears in the spot it left.
Direction: Add to the Undo criterion that the task returns at its previous position relative to its neighbors and is still there after a reload. Since the plan recreates it with POST, check that the list's ordering allows this.
