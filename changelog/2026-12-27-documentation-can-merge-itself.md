## 2026-12-27 — Documentation can merge itself

- **Flow can merge pull requests that change only documentation,** once the review is clean and every check is green. It is off until you turn it on: `"whoMerges": "flow"`
  in `flow.config.json`, or pick it in `/flow:doctor setup`. The rest comes to you with the reason. `person`, the default, leaves every merge to you, and `repo` leaves it to the repo's own checks and approvals.
- **A script decides what counts, from the change itself.** Skills and the pages in their folders, agents and rules, `CLAUDE.md` and pages it imports, licenses, sensitive paths and dot folders wait for you, markdown or not. A branch can't turn the
  setting on for itself, and nothing written in a pull request or a file changes the answer.
- **Type `merge 12` as your whole message, or `2. merge 12` as an answer in a list, and flow merges #12,** whatever it changes, if it is ready and green and nothing was pushed since. This works in Conductor, which marks who sent each message.
- **You're told once:** "Merged without you: #7, docs-only." The pull request keeps the label `merged-by-flow`, because GitHub shows every merge as yours.

**Breaking changes:**

- **`/flow:doctor` now offers a rule that stops every agent from running `gh pr merge`,** also when you ask for it. If you add it, merge by typing "merge" and the number in Conductor, or on GitHub.
- **`gate-classify.py merge` takes no arguments** and answers `flow` or `human`. `--diff-class`, `--verify-verdict`, `--confidence`, `--plan-axes-green` and `--plan-result` are gone, with the fields
  `classification`, `would_delegate_at_walk_rung` and `rollout_rung`.
