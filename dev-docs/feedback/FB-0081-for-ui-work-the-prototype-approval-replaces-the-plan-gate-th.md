### FB-0081: For UI work the prototype approval replaces the plan gate; the technical plan follows and is machine-gated

**Holds:** FB-0113, FB-0114
**Date:** 2026-08-02 to 2026-09-16 · **Source:** user direction · Engine: `skills/prototype/lib/prototype-gate.py`.

**The loop** (a gate moves, none is added): Clarify (ask 2–4 questions) → short design brief (problem, whose moment, constraints, scope, exclusions, where to push) → review the brief before building (assumptions, scope drift and missing requested elements, experience lens) → prototype, iterative and cheap → **prototype approval, gate 1** → technical plan written after approval, reviewed, clean proceeds, auto-fixable fixed and re-reviewed **once**, decision-required asked as a question (loop only on mechanical signals) → execute, review, ship → **merge, gate 2**.

- The plan never comes first or alongside: a committed-looking plan makes the human push back less on the cheap artifact, and prototype revisions invalidate it.
- A plan always exists (coverage, verify-build and ship anchor to it), so it can't be silently skipped.
- With no human behind it, the machine gate is the only thing there: review it more strictly.

**The medium is HTML for web AND mobile, so the feasibility read is load-bearing.** It is required unless `platform == "web"` (define the complement, never a list of native platforms; unset fails closed). The content required follows how the UI is delivered, not the `platform` value: a browser-delivered surface declares one line (a webview UI counts, even when `platform` is `library` / `none` / `cli` / `tauri`), and a proxied surface needs the full read, with no one-line exit for `ios` / `android` (proxy disclosure plus one row per affordance: `native-standard | native-custom | expensive | infeasible`, with the mechanism). The gate refuses without it, and non-standard rows lead the gate-1 message.

**Whenever a mechanism decides where a human gate sits, prefer a declaration over a measurement or a judgment:** it can be inspected beforehand, pinned by a fixture, and doesn't drift. So proportionality here is declared. The brief header declares `**Mode:** … · **Surface:** …`; under `mode: tiny` the loop collapses to Clarify + brief, with no review passes. No size threshold (a tuned number drifts) and no per-run judgment (can't be pinned). A declaration nobody can reach is not a trigger: in a brief, `Mode: tiny` means "this surface does not earn a prototype", scopes the pre-prototype phase only, and leaves the shipped `tiny` definition untouched. Print the resolved path and reasons in the hand-off so a mis-declaration is visible before the human commits.

**The user said** (FB-0081): *"could the prototype and the plan be presented together? … that feels clean, unless we expect more iteration in the prototyping phase, in which case better to build that out than commit to writing the whole plan first — once the prototype is approved, write the corresponding plan and execute."* *"agreed — keep two gates."* *"we do need to make sure that there is a clear understanding of the problem and the constraints/intended scope before prototypes are built — flow agent should still be asking me questions for clarity, and it needs some review steps for its own work similar to audit and critique before prototyping."* *"shouldn't the technical plan still have a review stage, but if it passes the automated skill gates (and/or required changes are made), it can proceed automatically?"* (FB-0113): **HTML prototypes for the first build, for BOTH web and mobile projects**, against a recommendation of web-only. (FB-0114): a size threshold is a tuned number that drifts and needs maintaining forever, and judgment *cannot be pinned by a fixture*; he chose **explicit `mode: tiny`**.

**Incidents**
- FB-0081: the session's central request was never built or written down (FB-0080).
- FB-0113: the native-surface medium question.
- FB-0114: the first draft rejected a size threshold, then wrote "the request is visual" as the other arm; `tiny`'s "1–3 line bug fix" definition made the collapse undeclarable for design work.

**Applies to:** `/flow:prototype`, `/flow:autoplan`, workflow Steps 1–2, plan-discipline, planner.
