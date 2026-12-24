## 2026-12-24 — Set flow up without adding a file to the repo

You can now use flow in a repo where its files don't belong, such as one at work.

- **`/flow:doctor setup`** starts from one page you keep: a file, or a page in your team's doc system. It says where
  docs go, what may be committed, who merges, and which review, testing and PR guides to follow. Flow reports what
  the page covers, misses or points at wrongly, then asks about the gaps one at a time. Answers go on the page.
- **A pointer that doesn't work is reported as broken.** That covers a page nobody could open, a skill that isn't
  installed, a missing file, and "our review guide" with no link.
- **Flow finds the page by itself** in every repo whose remote matches, through a small skill in your own
  `~/.claude/skills/`. A repo's own `flow.config.json` still wins.
- **With no config and no page, flow asks where docs go** instead of assuming `dev-docs/`.

**Not ready yet:** `/flow:ship`, `/flow:ship-spike` and `/flow:land` don't follow the page, and may commit docs to the
repo. Don't run them there.

**Breaking changes:**

- A repo with no `flow.config.json` used to get docs under `dev-docs/`. Flow now asks first. To keep the old
  behavior, add a `flow.config.json` (`{}` is enough).
- `bootstrap.sh` copies nothing in a repo your page covers, or when it can't tell, and exits with code 3.
- `/flow:doctor` no longer checks your own `.claude/skills/` for calls to skills that Claude can't run (Check 1.4), counts
  "N slots" in your docs (Check 2.5), or compares `/help` with the installed skills (Check 1.3, which was optional). Checks 3.1 and 5.1 to 5.3 are now part of Check 2.1.
