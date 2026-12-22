### FB-0146 — Only do what the model and harness can't; one loop, configured per setting, for any agent and any tool

**Date:** 2026-12-22

**Source type:** user direction

**What was said:** Ben started the model-era workflow refresh from Anthropic's "Rethinking Claude Code
best practices". The goal is a workflow "as simple/lightweight as possible" that "lets the models
operate at their full potential but still follow a core workflow of planning and verifying and giving
predictable outputs that I can easily approve at the right moments." He then added, in successive
messages:
- His main mode is kick-off-then-steer from mobile, after a laptop design session he handles
  separately.
- He wants a version that works at work with "no code from the work side": docs go to Notion, review is
  tuned to the company's design system, and he can "just start using the plugin and tell it what I
  need".
- Its purpose is to "kick off more autonomous feature planning and design work that I can approve for
  a cloud agent to take over and come back to me with specific questions/gates".
- "The goal is probably to reduce code and complexity in the long term, and just make sure we are
  doing specifically the right things on top of the model."
- It should work across agents (Claude in Conductor or locally; possibly a Devin bot at work) and tools
  (HTML or code prototypes, Paper, Figma, Notion) "seamlessly ... without added complexity".

He approved the program ("Yes on all"). That includes letting docs-only, dev-docs-only and `docs: land`
PRs merge without him, which reverses flow's founding "Claude never merges" rule for those classes
only.

**Synthesized rule:**
1. **Net reduction is the default.** A change to flow should delete more than it adds, unless it names
   why it can't. Before building something, check whether the model, Claude Code itself, or a bundled
   skill already does it; if one does, compose with it or delete flow's copy.
2. **One loop, configured per setting.** The loop is the same everywhere: plan, review, one approval,
   build, verify, review, merge gate. Where docs go, which gates and lenses run, and which design
   references apply come from a profile the user sets up by talking to flow. Nothing is required in the
   host repo.
3. **Use the agent's own tools; never build integrations.** When the user says what's available for
   design or docs (Figma, Paper, Notion, code), flow routes each step to that tool through the agent's
   existing access. Flow should not grow a connector per tool.
4. **Low-risk PRs may merge without Ben.** This covers docs-only, dev-docs-only and `docs: land` PRs on
   green CI and a clean review. Each such merge is mentioned once in the next message. Everything else
   still waits for him.

**Applies to:** every phase of `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`; any new
skill, slot or mechanism proposed for flow (it must say what it deletes or why it can't); `/flow:gate`'s
merge classification; the orchestrator's merge behavior.
