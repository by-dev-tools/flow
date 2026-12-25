### 2026-12-25 — Setup starts from what the user already has
**Source:** user direction

**What was said:** Ben ran `/flow:doctor setup` end to end on a throwaway repo. It worked, but it asked 14 questions, he accepted
every suggested answer, and three questions had to be asked twice because their wording was unclear. His direction: start from
what the user already has, and let the agent fit it into flow. He also asked to keep plans while skipping history and feedback,
which `docs:` didn't allow, and said yes to adding it.

**Synthesized rule:**
1. **Ask for the material, not for answers.** A setup step asks once for what the user already uses, and the agent sorts it
   into flow's items. Never walk a user through flow's own checklist.
2. **A default is shown, not asked.** Everything that falls back to a default goes in one summary with one yes. A question is
   for what the agent can't settle: a link that won't open, a conflict, something it can't place.
3. **Don't ask what the repo answers.** Record it with the reason, such as "no UI files here".
4. **A question stands on its own.** It says what the thing is, whose rules they are and how far the change reaches, so nobody has to
   ask back.
5. **Plans always, history and feedback by choice.** A doc the user chose not to keep is reported and never fails a gate. Dropping
   the plan is never silent.

**Applies to:** `/flow:doctor setup`, and any flow surface that collects settings or asks for consent. Builds on
`FB-0146-only-do-what-the-model-cant-one-loop-any-agent-any-tool.md` (rule 2, a profile set up by talking to flow).
