### FB-0066: Verification runs against the real surface, captured deliberately and judged by someone else

**Holds:** FB-0049, FB-0050
**Date:** 2026-06-11 to 2026-07-07 · **Source:** user direction, user correction, review feedback

**Rule.**
- **A verification or quality tool isn't validated until it runs, skill-driven and ideally cold, against a real surface.** Static contract tests and hand-driving the mechanism prove the parts, not that the tool drives them. If that gate is unavailable this session, open a draft that says so; never "ship now, validate later".
- **Keep output format and capture platform apart** (an HTML report of an iOS app).
- **Capture is a11y-state-gated, in order:** snapshot the tree, assert the state, then screenshot. An unassertable state is `Unknown`, not a guess. "Drive to each state" names a drive ladder (UI automation, launch-arg hook, else `Unknown`); never assume the MCP can drive.
- **An implementer never signs off its own screenshots;** they are for iterating. Visual verdicts go through a fresh judge.
- **"Obvious" defects need a fixed must-pass checklist on every frame,** independent of declared criteria, with FAIL (not a baseline-less Unknown) and a per-edge description written before the verdict.

**The user said** (FB-0049): *"which one is more true to the intention of the flow workflow?"* (FB-0066): *"You missed the obvious critical issues in the screenshots — that is the point of taking the screenshots and verifying the build."*

**Incidents**
- FB-0066: frames with white bands at safe-area edges passed as verified.
- FB-0049: a PR proposed on static tests plus hand-driven MCP calls.
- FB-0050: a cold run screenshotted a drifted state; the fresh judge failed it.

**Applies to:** verify-build capture and judging, any visual or behavioral tool.
