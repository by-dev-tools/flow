### FB-0092: The orchestrator seat is the one decision surface: decide in scope, escalate briefly, keep asks visible

**Holds:** FB-0090, FB-0105, FB-0106, FB-0132, FB-0135
**Date:** 2026-08-26 to 2026-12-26 · **Source:** user direction, user correction · Built into the §4.10 skills and `research/2026-08-23-flow-cloud-workflow-plan.md` §4.8.

**Every message to the human**
1. Decide within the green quadrants and advance the worker; escalate only what a red axis forces.
2. Every escalation is **recommendation, confidence (high/medium/low) and justification**, unprompted, trimmed, never a transcript. This applies to gates, design forks and open questions.
3. Progressive disclosure: lead with the decision.
4. One decision at a time, with a one-line pointer to other open threads.
5. The seat is the single surface in both directions; the human never has to go into a worker workspace, even for decisions the seat may not approve.
6. **First classify ships-or-paperwork:** if the choice changes no behavior, consumer surface or gate verdict, decide it. A well-formed escalation can still be worthless. When unsure, decide, act and mention it in one line.
   **Then ask only what is theirs:** an approval, taste, a fact only they know, their accounts, cost, permanence or risk. When confidence is below high because work is left that needs nobody, do that work first. When it is below high because only they can settle it, ask, and say what only they can supply. Don't force it: what needs them goes to them.
7. **End with the standing "Waiting on you" list:** short, only what the human can do, kept even when the message is about something else; drop an item only when done, and say so.

**Channels and labels**
- **Prefer push over poll, but re-address a push channel when the identity it targets rotates,** and say who does it: the successor's first action is to re-derive the worker list and broadcast its session id. A dead channel reads as "nothing needs you". A ping is not coverage: a rate-limited worker can't send one, so sweep silent workers.
- **Openers are `[w:<short-name>] <STATUS>`; the watcher is `[watcher]`.** When you design an identifier, **state its uniqueness scope with its format and name what checks it** (`/flow:spawn` §3 checks the live-worker list). Authoring a rule confers no compliance with it.
- A worker whose last message is a session-limit kill is SILENT whatever git says.

**The user said** (FB-0090): *"I want what I asked for by default: recommendations with confidence scores and justifications for why — that will help me make the decisions."* (FB-0132): *"Fix your own label: you've been sending `[w:mobile]`, which is the research worker's name. Two workers on one label defeats the point. Yours is `[w:status]`. Since a name collision just happened, make sure the convention text says short-names must be unique across live workers."* (FB-0135): *"End every orchestrator message to Ben with a short standing 'Waiting on you' list of the manual tests and decisions only he can do, kept even when the message is about something else, so worker and [watcher] messages can't push them out of view."* *"the watcher's label is '[watcher]'."*
(2026-12-26): *"when something isn't high confidence, I want you to get it there yourself if you can. If something isn't high confidence and only I can solve it, it makes sense to present that to me. It doesn't make sense to present something to me that isn't high confidence when the reason it isn't high confidence is because you haven't done enough work to figure it out. Only give me things that I need to act on."* And then: *"But don't force it. If something needs me then I'd rather see it. I just don't want to see things where there's an obvious next step for you that doesn't need me that I'm going to ask for anyway"*

**Incidents**
- FB-0092: the communication contract.
- FB-0090: asked to supply confidence scores after the fact.
- FB-0105: worker pings addressed a session id that rotation retires.
- FB-0106: a declare-or-waive escalation whose two options were the same diff.
- FB-0132: the convention's author broke it in the plan that proposed it.
- FB-0135: open manual tests got buried.
- 2026-12-26: flow's own hand-off recommended "letting me draft a fix" and asked for a yes. `skills/flow/lib/ask.py` now refuses that.

**Applies to:** `/flow:orchestrate`, `/flow:spawn`, `/flow:handoff`, `/flow:gate`, every seat message, and every ask `ask.py` writes.
