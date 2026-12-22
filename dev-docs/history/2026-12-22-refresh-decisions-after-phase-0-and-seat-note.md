## 2026-12-22 — Model-era refresh: Ben's decisions after Phase 0, plus a seat note that survives compaction

**Branch:** `docs/refresh-decisions-and-seat-note` · **Feedback:** FB-0147, FB-0148

**What:** Recorded Ben's answers to Phase 0's four questions and the prompt-audit question in the
program plan, along with two feedback entries:
- the visual-history page is dropped, on the condition that frames are presentation-grade (≥3× phone,
  ≥2× desktop, lossless)
- lesson harvest is *replaced* by one `/flow:retro` question that opens a small flow PR; self-reflection
  must stay covered
- Devin plugin install: Ben is testing it
- Notion images: yes
- `/doctor prompt-audit`: Ben runs it at his laptop, and the seat keeps reminding him

Also added a "Seat note" section to the program plan: active workers, the standing reminder, and the
operational lessons from this session. Ben chose compaction plus a note to self over rotating the
orchestrator seat, so everything the next turn needs is in git rather than in the conversation.

**Why in git:** FB-0130. A decision that has to outlive the session (here, `/compact`) goes in git, not
in the seat.

**Tradeoffs:**
- **Rotate vs. compact.** Rotation would have given a guaranteed-small context. Compaction keeps the
  same session and is automatic. Ben judged rotation unnecessary if nothing depends on the chat, and the
  seat note makes that true.
- **Delete vs. replace harvest.** Phase 0 recommended deleting it. Ben's condition, that reflection
  stays covered, turned that into a replacement that keeps only the one thing nothing else did: carrying
  lessons from other repos back into flow.
