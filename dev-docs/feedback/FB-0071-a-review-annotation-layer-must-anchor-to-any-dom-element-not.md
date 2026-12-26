### FB-0071: A review overlay anchors to any element, comments by default, and ships as a reusable partial

**Holds:** FB-0076
**Date:** 2026-07-15 to 2026-07-29 · **Source:** user direction · `skills/verify-build/lib/annotation-layer.html`

**Rule.**
- Point at the element the reader means, not a coordinate inside an image. Anchor identity (author `data-pin-id`, else nearest heading + tag + role + text) never uses DOM position, since artifacts are regenerated.
- A generically useful affordance ships as a self-contained partial with an injection contract.
- Embedded browsers suppress native modals and block the async clipboard on `file://`: hard requirements.
- **Commenting is the default state, not a mode you re-arm.** A control that changes what a click does outranks view controls; feedback appears on the control that caused it, never floating over it; always-on capture needs modifier-click passthrough, a text-selection guard and keyboard dismiss.

**The user said** (FB-0076): *"I wish I didn't have to click Comment again every time… commenting should just be on all the time. That makes me think we don't actually need a separate comment button."* and *"it has no state — it should be something more prominent like a toggle switch"*, *"the way that Delete all has a confirmation state without adding another element — I don't like how the toast covers the buttons"*.

**Incidents**
- FB-0071: pins could only land on screenshots.
- FB-0076: six rounds annotating the prototype with itself.

**Applies to:** any flow HTML a human reviews.
