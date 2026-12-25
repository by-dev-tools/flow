## 2026-12-25 — The orchestrator runs on your top model

- **`/flow:spawn` now routes the orchestrator to the top tier at medium effort.** It said mid-tier. The orchestrator approves low-risk plans, checks merges before you decide and catches workers' mistakes, so a cheaper model there is a false saving.
- **To save tokens on the orchestrator, rotate it with `/flow:handoff`.** A fresh context is the saving. Use low effort only when it's just passing messages along.
- **Starting a job one tier down is for workers only.**

**Breaking changes:** none. An orchestrator that's already running keeps its model until you rotate it.
