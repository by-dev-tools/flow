## 2026-12-22 — Flow drops its version number, and ship stops writing to shared lines

Two PRs opened from the same `main` can now merge in either order with no conflict in the docs flow
writes.

- **Flow has no version number.** Every commit to `main` is an update, and `claude plugin list` shows the
  commit you have. Release notes are named by date.
- **`/flow:ship` writes only new files, or lines your PR owns.** History, feedback and release notes are
  dated files, and feedback entries have no numbers. Follow-ups go in the PR's own history entry instead
  of the roadmap.
- **`/flow:spawn` checks before it dispatches.** It refuses a fourth worker, and a worker whose files an
  open PR already changes. When it can't look, it says "not verified".
- **The `## Flow run` rows name a commit** and no longer report an update when only docs changed. In flow's
  own repo they also count how many plugin commits behind the run was.

**Breaking changes:**

- `/flow:ship` now stops if a PR adds no history entry. If `changelogPath` exists, it also stops when there
  is no release note. When users wouldn't notice the change, put `**Changelog:** none — <reason>` in the
  history entry. To turn off the release-note check, remove `changelogPath`.
- `statusDocs` and `statusSurfaceCandidates` are no longer read, so flow doesn't keep a status block in
  your `CLAUDE.md` or `README.md` current. `/flow:doctor` warns if either is still set. Delete the
  setting, and delete or hand-maintain the block.
- Updating flow doesn't change docs its template already created. In `CLAUDE.md`, delete the note saying
  ship keeps the status block current. In `core-docs/feedback/README.md`, replace the sections on claiming
  and numbering with "name entries `YYYY-MM-DD-<slug>.md`". Existing `FB-####` files keep their names.
- If your project has a versioned `package.json`, `/flow:ship`, `/flow:doctor` and `/flow:land` no longer
  check that your docs mention that version.
- Projects that keep history or feedback in one file still work, but two open PRs can still collide on
  that file. A directory avoids it.
