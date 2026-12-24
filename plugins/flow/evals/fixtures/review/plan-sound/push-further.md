lens e42c35c3f3d0, sonnet-5.6
PUSH-FURTHER (quality, not scope)

[push-further / prototype-target]
Make the returned task findable by eye, not only by focus
Observation: After Undo the task "returns to its old place and takes focus". A browser may not draw a focus ring after a mouse click, and in a long list the old place may be off screen. The one moment the feature exists for, seeing that the task is back, could pass unseen.
Direction: Scroll the restored row into view only if it is outside the viewport, and give it a brief, quiet highlight that fades. With reduced motion, hold a static tint and then remove it. No new control or message.

[push-further / prototype-target]
Let the list close and reopen around the same row
Observation: The plan keeps the row in place, marked busy, until the server confirms. After that nothing says how the row leaves or comes back, so an abrupt removal and reinsertion would make the rows below jump and weaken the sense that this is the same task.
Direction: Collapse the row's height when the delete is confirmed and expand it in the same spot on restore, short enough that it never delays focus moving or the next delete. No motion under reduced motion.
