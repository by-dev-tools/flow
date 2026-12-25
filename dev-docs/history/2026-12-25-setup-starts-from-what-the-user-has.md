## 2026-12-25 — SAFETY: setup starts from what the user already has

**Branch:** `conductor/setup-starts-from-what-you-have` · **Feedback:** `dev-docs/feedback/2026-12-25-setup-starts-from-what-the-user-has.md`

`SAFETY` because it changes when ship's doc gate passes, and what happens to the plan when a profile keeps no docs.

**What.** `/flow:doctor setup` asks three things: is there a page, what do you use today, and does this summary look right. The agent sorts
the material into the checklist, and flow's defaults fill the rest. A profile can also keep plans without history or feedback.

**Why.** Ben's trial of setup worked, but it asked 14 questions, he accepted every default, and three had to be asked twice. Setup is
the first thing the work pilot meets.

**Design decisions**

1. **A default is shown, never asked.** Only a link that won't open, a conflict with plan approval, a page that says flow merges without
   saying which changes, or something the agent can't place gets a question.
2. **The page starts as a whole page of defaults** (`profile.py draft`), and the agent swaps in lines from the material. Asking the agent
   to write the page from the checklist would have it copy ten lines by hand, and `check` would then judge its typing.
3. **"Not applicable" names the repo.** One page can cover a whole owner, so the design line says which repo has no UI and what the others
   do. The plan critic caught that a plain "not applicable" would be wrong in the owner's UI repos.
4. **Flow says "no UI" only when every file is a kind it knows draws nothing.** The shared UI pattern doesn't list Swift or Kotlin, so
   "nothing matched" would have called an iOS app UI-free.
5. **A separate `keep:` line says which docs are kept**, and leaving it out keeps all three. The first version read endings such as `plans only` off
   the `docs:` line. `/simplify` showed that guess was wrong both ways: "just plans" kept everything, and "only I read them" was refused.
   The line takes four fixed values, and anything else makes flow ask.
6. **`docs: none` still works, and says what it costs** in setup's check, doctor, the resolver and `record.py`: the plan is lost when the
   conversation ends.
7. **When history isn't kept, its content moves to the feature record:** follow-ups, `**Closes:**` lines and a spike's answer.
8. **Pointers are named after their match, and a different match is refused.** An older pointer with the same match is reused, so nobody ends up
   with two that match one repo.

**Tradeoffs**

- The summary is long: about ten lines. It replaces ten questions, and one reply changes any of it.
- `check` can't tell that a line removes plan approval. The agent has to, so a recorded live run tests it, not a unit test.
- Refusing a different match means a changed match needs a hand edit of the pointer. That is rare, and overwriting was silent.
- The four recorded runs show the text worked with today's model. CI scores them and prints a note when `setup.md` has changed since.

**Lessons learned**

- **A live run found a hole the evals didn't.** Step 5 wrote the page to `~/flow-profiles/<owner>.md` without looking whether one was there.
- **An untouched default wasn't recognized from another repo.** The design default depends on the repo, so `check` called it missing in a
  sister repo. The eval had passed only because it supplied the quote. `/simplify` caught it.
- **The auditor found three readers my search missed.** I had looked for calls to the resolver; three skills name the slots only in prose.

- **The review found the "no UI" claim was only tested from the repo's top folder.** Run from `api/`, `git ls-files` lists that folder alone, so
  a repo with a web app was called UI-free. It also found that a repo named `playbook` failed flow's own draft, and that step 5's "never over a page"
  left an existing page with no way to be saved. Two more live runs now cover an existing page with gaps, and a file already at the default path.

### Follow-ups

- **A session that loaded old skills still runs them after an update** (trial item 8). The only sign is the startup hook's message. Surfaces
  when: `.claude/hooks/flow-plugin-currency.sh`, `plugins/flow/skills/doctor/SKILL.md`.
- **`/flow:orchestrate` searches a history that may not be kept** for `**Closes:**` lines, and never resolves the slot. Left because Phase 3 is editing
  that file. `/flow:retro` and `docs/workflow.md` also say only a history entry closes an item. Surfaces when:
  `plugins/flow/skills/orchestrate/SKILL.md`, `plugins/flow/skills/retro/SKILL.md`, `plugins/flow/docs/workflow.md`.
- **Two small rough edges in `profile.py`.** An unclear `keep:` line is reported without showing which line flow read. In a repo whose name
  contains a word such as "playbook", adding a note under the untouched "no UI" design line makes `check` call it broken. Both ask too much
  instead of guessing. Left because another code change needs another review round. Surfaces when: `plugins/flow/lib/profile.py`.
- **Only a profile can skip history or feedback.** A repo with a `flow.config.json` can't. Nobody has asked.
