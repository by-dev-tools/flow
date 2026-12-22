## 2026-12-22 — Flow drops its version number, and ship stops writing to shared lines

Two PRs opened from the same `main` can now merge in either order with no conflict in the docs flow
writes.

- **Flow has no version number.** Every commit to `main` is an update, and `claude plugin list` shows the
  commit you have. Release notes are named by date.
- **`/flow:ship` writes only new files, or lines your PR owns.** History, feedback and release notes are
  dated files, and feedback entries have no numbers. Follow-ups go in the PR's own history entry instead
  of the roadmap. Ship stops if the PR has no history entry, or has no release note and gives no reason.
- **`/flow:spawn` checks before it dispatches.** It refuses a fourth worker, and a worker whose files an
  open PR already changes. When it can't look, it says "not verified".
- **The `## Flow run` rows name a commit**, say how many plugin commits behind the run was, and no longer
  report an update when only docs changed.

**Breaking changes:**

- `statusDocs` and `statusSurfaceCandidates` are no longer read, so flow doesn't keep a status block in
  your `CLAUDE.md` or `README.md` current. `/flow:doctor` warns if either is still set. Delete the
  setting, and delete or hand-maintain the block.
- If your project has a versioned `package.json`, `/flow:ship`, `/flow:doctor` and `/flow:land` no longer
  check that your docs mention that version.
- Projects that keep history or feedback in one file still work, but two open PRs can still collide on
  that file. A directory avoids it.
