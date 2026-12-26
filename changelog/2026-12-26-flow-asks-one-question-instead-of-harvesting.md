## 2026-12-26 — Flow asks one question instead of harvesting lessons

- **`/flow:retro` ends with "Anything about flow itself that should change?"** A yes becomes one short pull request to flow, for its
  maintainer to merge or close. No answer is a no, and nothing is queued.
- **That pull request can't name your project.** It is made in a fresh clone of flow. Every push from it, and the pull request's title and
  text, is checked for your repo's owner and name, your colleagues' names, paths and links. When the check can't run, nothing goes out.
- **Lessons sharpen the rules you have.** Flow first applies, broadens or replaces a rule, and adds one only when nothing covers it. The
  retro proposes what to prune, and deletes only what you say yes to.

**Breaking changes:**

- **Gone:** `/flow:contribute`, the automatic logging of disagreements, `tools/memory/check.mjs` and the `exploration` rule-skill. Lessons an older flow saved
  on your machine stay in `~/.claude/plugins/data/flow/` (`contributions/` and `disagreements/`). Nothing reads them now: raise what still matters at your next
  retro, then delete them.
- **Five settings are gone:** `memoryHardCap`, `flowRepoPath`, `contributionsQueuePath`, `lastHarvestedPath` and `contributionThreshold`. Leaving
  them in `flow.config.json` does no harm.
- **`/flow:doctor` no longer runs Check 1.5** (skill files where the host could substitute an argument into a command). It also read your
  project's own skills. Flow still runs it on its own.
- **`/flow:retro` remembers where it stopped in a new file,** `~/.claude/plugins/data/flow/last_retro.json`. It carries the old one over, unless you
  had moved it with a setting. In that case the first bare run looks back 7 days.
