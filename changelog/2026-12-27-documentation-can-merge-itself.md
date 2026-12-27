## 2026-12-27 — Documentation can merge itself

- **Flow can merge pull requests that change only documentation,** once the review is clean and every check is green. It is off until you turn it on: `"selfMerge": "docs-only"`
  in `flow.config.json`, or pick it in `/flow:doctor setup`. Everything else still waits for you.
- **A script decides what counts, from the change itself.** Skills and the pages in their folders, agents and rules, `CLAUDE.md` and pages it imports, licenses, sensitive paths and dot folders wait for you, markdown or not. A branch can't turn the
  setting on for itself, and nothing written in a pull request or a file changes the answer.
- **You're told once:** "Merged without you: #7, docs-only." The pull request keeps the label `merged-by-flow`, because GitHub shows every merge as yours.

**Breaking changes:**

- **`gate-classify.py merge` takes no arguments** and answers `flow` or `human`. `--diff-class`, `--verify-verdict`, `--confidence`, `--plan-axes-green` and `--plan-result` are gone, with the fields
  `classification`, `would_delegate_at_walk_rung` and `rollout_rung`.
