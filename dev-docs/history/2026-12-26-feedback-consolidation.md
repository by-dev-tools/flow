## 2026-12-26 — Say each feedback rule once

**Branch:** conductor/fbc-warm · **PR:** #210
**Changelog:** none — dev-tracking docs and this repo's own rules; nothing a flow user installs changes

**What.** 139 feedback entries became 35 (3,772 lines to 908, README aside). Entries stating one rule were merged into a holder that lists the ids it holds; six were retired because code or a later decision covers them (`dev-docs/feedback/README.md` names what). Four of the ten saved lessons were folded into `.claude/rules/`; `.flow-lessons/` and `dev-docs/contributions-rescue/` are gone.

**Why.** Ben approved a one-time pass (2026-12-24), under the rule of 2026-12-23: "the goal is to evolve and keep efficient and not messy."

**Decisions and tradeoffs.**
- A merged entry keeps one old filename, so most citations need no edit. The cost is that some holder filenames now describe only part of what they hold.
- Paths cited in history entries and old plan records were left as they were written.
- Incident narration was cut to a line each. The full text stays in git history.

**The six lessons dropped.** A version-bump question (versions are gone). Lesson saving making a review look stale (both parts are gone). A sweep must include new files (FB-0010 says it). A stated rule is not a followed one (`general.md` item 4 says to test where the claim is made). Identifier uniqueness (FB-0092 says it). Wrap-up archiving (FB-0130 says it).

**Lesson learned.** A scripted check of quoted text missed two of the user's quotes that sat outside the field it read. A fresh reader found them.

**Restored after two outside reads.** A reader compared all 139 old entries with the result: retirements and quotes held, but 12 rules had lost meaning, and a second reader found 4 more, mostly a second condition or corollary dropped while compressing. All 16 are back in their holders. The four reviews had not compared entry by entry, so merging rules needs that comparison as its own pass.

### Follow-ups

- Mirror the "something was out of reach" paragraph from `.claude/rules/documentation.md` into the plugin's copy; `plugins/` was out of scope here. Surfaces when: plugins/flow/skills/documentation/SKILL.md
- Editing the two rule files fires two roadmap triggers, not acted on: "Promote FB-0124's layer ladder" and "Mechanize the rules/skill sync obligation". Both need a yes before any widening.
