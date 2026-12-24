## 2026-12-24 — A ship can't quietly stop halfway

- **A session that ran `/flow:ship` no longer stops with that branch's commits unpushed or its PR's CI failing.** Claude is sent back
  to finish: once per commit for failing CI, once per branch for unpushed commits, five times a session at most. It still asks before pushing a fix for failing CI. It stops normally
  when it's waiting on you, asking a question, blocked, or waiting on background work. If the hook misses one of those, it costs one extra turn. This hook is on by default and does nothing in other sessions.
- **`/flow:doctor` offers safety rules for your own Claude settings:** no force pushes (`--force-with-lease` still works), no
  `git reset --hard`, no reading `.env` files, and, in auto mode, no weakening tests to make them pass. With them, Claude refuses even when
  you ask. Doctor asks before adding them, and never writes to a repo.
- **The PR's version row names the flow that this project uses.** With flow installed for several projects on one
  machine, it could name another project's copy.

**Breaking change:** `hooks/default-hooks.json` is gone. If you copied its hooks into your settings, they keep working.
