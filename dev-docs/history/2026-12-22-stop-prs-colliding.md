## 2026-12-22 — Phase 1: two PRs merge in either order with no hand edit

**Branch:** `conductor/phase-1-stop-prs-colliding-model-era-refresh` · **Program plan:** `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md` · **SAFETY**

**What.** Every PR used to edit the same few lines: a version in three places, the next feedback number,
and a headline at the top of the roadmap. Two open PRs always collided there, and resolving one by hand
deleted a release note that had already shipped, twice (#187, #189). Those shared lines are gone.

- **No plugin version.** Claude Code uses the commit when a plugin declares none, so every merge is an
  update. Release notes are `changelog/YYYY-MM-DD-<slug>.md`.
- **No feedback numbers.** New entries are dated files, cited by filename. `FB-0001` to `FB-0148` keep
  their names and citations.
- **Ship writes only new files, or lines its own PR owns.** The rule for each doc is a table in Step 5.
  Follow-ups go in the PR's own history entry. The roadmap headline and the two scripts that copied
  status between docs are gone, with their gates and evals.
- **A PR can't silently delete a changelog, history or feedback file.** CI fails unless the PR body has
  a `Deletes: <path>` line.
- **`/flow:spawn` refuses a fourth worker, and a worker whose files an open PR already changes.** When it
  can't look, it says "not verified".

**Design decisions**

1. **Provenance compares content, and counts commits only in a flow checkout.** Claude Code's marketplace
   clone holds one commit, so its history can't say whether the newer commit touched the plugin. Comparing
   commit ids would report an update after every docs PR.
2. **The copy that ran is read from Claude Code's `.in_use/<pid>` marker, not from the registry.**
   `plugin update` rewrites the registry at once but applies on restart, so the registry can name a copy
   this session never loaded. The old signal (the plugin's `bin/` on PATH) never resolved, because flow
   ships no `bin/`. The marker is undocumented and was measured on 2.1.354 only. Without it, the row says
   the reading is unpinned and shows no tick.
3. **The deletion check runs in the `security` job.** The merge ruleset requires only `evals` and
   `security`; a separate job could go red without blocking anything. A rename counts as a deletion.
4. **The two-PR eval reads ship's own table.** It plays two PRs by those rules in a real repo and merges
   both ways. Putting back the headline rule or the number rule makes it conflict.

**SAFETY: what was kept, changed and removed**

- *Kept:* in provenance, "could not tell" is `None` and never reads as a match; the hook still refuses to
  run code from the checkout; values from the registry and directory names are still stripped before they
  reach a PR body.
- *Changed:* ship 5b blocks on a missing history entry, and on a missing release note with no
  `**Changelog:** none — <reason>` line. It used to block on a missing version string.
- *Removed:* the version checks in ship 5b, doctor 2.6 and `/flow:land`, and the `version provenance` CI
  job. All four compared docs with a version that no longer exists.

**Tradeoffs**

- A project with a versioned `package.json` loses those three checks. They are small, and can come back
  from the parent of this commit if someone misses them.
- Projects that set `statusDocs` or `statusSurfaceCandidates` lose that upkeep. Doctor warns while either
  is still set.
- Follow-ups leave the roadmap, which people scan, for history entries, which they don't. Phase 2's
  feature record is their next home.
- With auto-update on, users get every merge, not every release.

### Follow-ups

- **`/flow:land` still searches the roadmap for a PR number that ship no longer writes there**, and still
  rewrites history entries with the merge commit. Its Step 3 finds the item from `**Closes:**` instead.
  Left alone because Phase 2 removes the skill.
- **Doctor names the two retired settings one by one.** Warning on any setting the schema doesn't know
  would cover later retirements and typos too. Deferred: it would also warn about a project's own keys.
- **`.in_use` is undocumented.** Ship could print `CLAUDE_PLUGIN_ROOT` from a `!`-block and pass it to the
  provenance script. Deferred: an agent would have to copy the path across, and Phase 4 reworks this row.
  *Surfaces when:* `plugin-provenance.py`'s `read_running`.

**Known gap until Phase 2:** two branches that both add a plan block at the top of `dev-docs/plan.md`
still conflict there.

**When the new checks should go:** the spawn cap and overlap check, if the host enforces concurrency and
file overlap itself. The deletion check, once this repo's docs move to a profile sink, or after a quarter
with no hit.

**Verified:** installed from this branch into a throwaway config, committed, and updated: the recorded
commit moved. 44 mutations of the new code are each caught by the eval that owns them. Four got through at
first, and each got a new case. The deletion check goes red on the two real commits.
