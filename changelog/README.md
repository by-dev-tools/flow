# Changelog

All notable changes to flow are recorded here.

This is the **consumer-facing changelog** — read this before upgrading. For per-PR design decisions + tradeoffs, see [`dev-docs/history/`](../dev-docs/history/) (verbose, internal-tracking).

## One file per release note

**Every note is its own file: `YYYY-MM-DD-<slug>.md`**, starting with a `## YYYY-MM-DD — <headline>` heading. There is no rollup and no index, deliberately — either would recreate the merge conflict this structure exists to remove. Newest first: `ls -r changelog/2*`.

Notes up to v1.70.0 are named `vX.Y.Z.md` (`ls -v changelog/v*` sorts them) and stay as they are.

Format: each entry has a date, headline, 2-4 bullets, and an explicit "Breaking changes:" callout.

To upgrade: see [`../docs/upgrade.md`](../docs/upgrade.md).

## Flow has no version number

Claude Code uses the git commit as the version when a plugin declares none, so every commit to `main` is an update. `claude plugin list` shows the commit you have. A version was one more line every PR had to claim, and two open PRs always claimed the same one.

Deleting a note needs a `Deletes: changelog/<file>` line in the PR body, or CI fails (`dev-docs/check-doc-deletions.py`).
