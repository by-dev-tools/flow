### FB-0040: Spend human review on intent, assumptions, taste and rationale; keep design and experience lenses

**Holds:** FB-0037, FB-0038, FB-0039, FB-0046
**Date:** 2026-06-03 to 2026-06-09 · **Source:** user direction

**North star.** Ground decisions in user needs; make assumptions explicit and confidence-rated; raise subjective questions for the human; carry rationale for everything; then automate from clear intent; and catalogue feedback and decisions. More value is not more gates but richer ones: what a fan-out depends on is resolved at the gate before it, never guessed inside it.

**Design and experience lenses**
- `lens-ux-designer`, `lens-design-engineer`, `lens-push-further` and the `designLanguagePath` doc stay **distinct, named** lenses through any orchestration change; fan out more per lens, never merge them into a general reviewer. `reviewLenses` is the opt-out, with a documented reason.
- **Experience and craft ambition are plan-gate quality gates,** beside the conformance reviewers (auditor, plan-critic), skipped only when they truly don't apply: an experience lens (right experience, ambition, edge states, feel) and push-further on **quality, not scope**, with "nothing to push" a valid output.

**Dynamic workflows**
- "Should this be a workflow?" is a predicate, not a default: fan-out scale must earn the cost; a small task gets one subagent pass. No standing ultracode. Keep the existing cost gates and size spend on a slice first.
- The artifacts are part of a stage's contract: the per-step `## Flow run` table, the visual report a human opens before merge, and the history/plan/roadmap/feedback/memory trail. A workflow returns one answer, so these must be explicit outputs or they vanish. Parallel writers to shared docs need collision-proof naming.

**The user said** (FB-0040): *"we're working towards maximizing the value of human review (grounding decisions in user needs, making assumptions clear, raising subjective questions for the human to give input on, and having rationale for everything, then automating the implementation based on clear intent and cataloguing feedback and decisions for future reference to improve the process)."* (FB-0037): *"flow's structure intentionally centers designer perspectives, which I want to preserve even as we fully adopt workflows."* (FB-0038): *"I want the flow process to be able to use dynamic workflows to the fullest extent, but I don't necessarily want to force it off [if] it's not necessary. I want to keep token efficiency and cost in mind."* (FB-0039): *"the format of human review and self learning from feedback (pr structure and companion html files showing visual changes, as well as flow's core docs system and feedback entities) is very important, and I want to preserve that as we adopt dynamic workflows."* (FB-0046) first framed push-further as *"could the *quality* be higher,"* not "could we add more", then: *"the value is not in pixels but in experience, which is the most important thing… Maybe it's more of a product designer (or even design-minded product manager) than a strict UX designer, but experience is the most important thing here and should be a quality gate for plans."*

**Incidents**
- FB-0037 to FB-0040: the dynamic-workflows alignment conversation.
- FB-0046: corrects a dismissal of a UX lens before pixels exist.

**Applies to:** plan and merge gates, review lenses, workflow adoption, PR artifacts.
