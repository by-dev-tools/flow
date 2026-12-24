# Changelog

Consumer-facing release notes. For per-PR design decisions + tradeoffs, see the history doc (verbose, internal-tracking).

## One file per release note

**Every note is its own file: `YYYY-MM-DD-<slug>.md`**, starting with a `## YYYY-MM-DD — <headline>` heading. There is no
rollup, index or version number in the name, deliberately: each is something two open PRs would both have to edit or claim.
Newest first: `ls -r`.

Format: each entry has a date, headline, 2-4 bullets, and an explicit "Breaking changes:" callout.

Point `flow.config.json.changelogPath` at this directory. `/flow:ship` accepts a directory or a
single file, so a project that prefers one `CHANGELOG.md` can keep it.
