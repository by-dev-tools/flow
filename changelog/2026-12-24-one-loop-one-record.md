## 2026-12-24 — Ask for what you want, and any agent can pick it up

- **New: `/flow:flow`.** Ask for a prototype, a plan, a build from a design you already have, or a finished
  PR. The loop starts where your input stops, reviews and fixes its own work, and stops only for your
  approval or one of four real blockers.
- **One record per branch replaces the shared plan file.** It lives beside the old one, at
  `core-docs/plan/<branch>.md`, and holds the plan, your approvals, every check's result and what happens next.
  Another agent, on another machine, can continue from it. Two open PRs no longer edit the same plan.
- **Ship no longer waits for "ship it".** If you asked for a PR and approved the plan or prototype, flow opens
  the PR when the work is done. If a check can't pass, or the record says a step is missing, the PR is a draft that
  says why. Flow still never merges.
- **Docs can live outside the repo.** `/flow:ship` writes history, feedback and release notes wherever the
  settings point, and its doc check looks there too.
- **Ship works in repos covered by your own page** (`/flow:doctor setup`). It commits only what the page allows and
  writes the PR the page's way. If your docs go in a folder, each repo gets its own inside it, such as
  `github.com/acme/app`. If flow already wrote `plan`, `history` or
  `feedback` folders at the top of your docs folder, move each repo's files into its own.
- **Safer in repos you don't trust.** A cloned branch could plant a link in `.flow/` that made a review overwrite a file
  outside the repo. Flow now removes such links first.

**Breaking changes:**

- Flow no longer reads `core-docs/plan.md`. Move the plan of each open branch into its own record
  ([how](../docs/upgrade.md)). Until you do, ship and verify-build warn that there is no plan and name the file
  to create, ship opens a draft, and the plan reviews read the plan in your session instead. No setting changes.
- Flow opens the PR without asking again. To stop earlier, ask for "just a plan" or "just a prototype".
- `/flow:land` is removed. Nothing needs doing to the docs after a merge. `/flow:retro` still closes out.
- The `planner` and `docs` agents are removed.
