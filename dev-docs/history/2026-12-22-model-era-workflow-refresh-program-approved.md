## 2026-12-22 — Model-era workflow refresh: program plan approved

**Branch:** `plan/model-era-workflow-refresh` · **Feedback:** FB-0146 · **Plan:** `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`

**What:** A program plan to update flow for current models, written from Anthropic's "Rethinking Claude
Code best practices" and Ben's own requests. Ben approved it ("Yes on all"). Nothing is built yet.
It runs as phases 0–7: an inventory plus profiles and portability research, an end to PR collisions, a
doc seam, phone-first asks, harness-enforced checks, a single review stage, a diet for `/flow:ship`,
and self-merge for low-risk PRs.

**Why:** Ben mostly steers from his phone. The friction he hits — colliding PRs, status questions,
merge clicks on docs-only PRs, text-heavy PR bodies, version drift — comes from flow's own weight and
from rules written as prose that nothing enforces. He also needs flow to run at work with nothing
committed, and across agents and tools. His guiding principle: "reduce code and complexity … doing
specifically the right things on top of the model."

**Decisions:**
1. **Docs-only, dev-docs-only and `docs: land` PRs may merge without Ben (Phase 7).** This reverses
   "Claude never merges" for those classes only.
2. **Each phase's plan is approved by machine** (critique + audit + `/flow:gate`). A phase plan goes
   back to Ben only on a LOW-confidence call.
3. **Work setting:** docs go to Notion; prototypes may be in Paper or Figma; the agent may be a Devin
   bot. Flow uses the agent's own tool access and builds no integrations of its own.

**Tradeoffs:** The plan went through two `/flow:review-brief` passes and fixed 32 findings before
approval. Three of them would have sunk a phase:
- Moving the headline and version writes to after merge only moves the collisions into `docs: land`
  PRs.
- A drift stop inside the plugin never runs on a stale install.
- A "nothing committed" check also passes if the docs were silently dropped.

The July Codex/Cursor portability plan isn't adopted here. Phase 0 will decide whether to adopt it,
trim it, or replace it, and should pick whichever option needs less machinery.

**Found while shipping:** the illustration PNG first committed with the plan made the pipeline treat
this docs-only PR as a visual change (`visual-significance.py` counts any image asset). That would
have required a walkthrough that `platform: library` can't produce. The image was dropped (Ben has it
in chat; the plan text is the durable record), and this behavior is logged as a Phase 0 inventory
candidate.
