## 2026-12-25 — Setup starts from what you already use

- **`/flow:doctor setup` asks for your guides once.** Paste or link what you use today, or say none. It sorts that into your
  page, fills the rest with flow's defaults, and shows one summary to approve. It asks more only about a link it can't
  open, a conflict, or something it can't place.
- **You can keep plans without history or feedback.** Add `keep: plans` to the page (or `plans and history`, or
  `plans and feedback`). `/flow:ship` then says "not kept by this profile" and carries on. `docs: none` still works, and
  flow now says that the plan is lost when the conversation ends.
- **Two profiles can't overwrite each other.** The pointer is named after the repos it covers, and saving over one that covers
  different repos is refused.
- **The safety question says whose rules they are** and that they apply to every project on your machine.

**Breaking changes:** none.
