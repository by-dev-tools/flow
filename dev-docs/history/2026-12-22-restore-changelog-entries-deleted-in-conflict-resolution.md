## 2026-12-22 — Restore two changelog entries deleted during hand conflict resolution

**Branch:** `fix/restore-deleted-changelogs` · **Commit / PR:** [this commit]

**What was done:** Restored `changelog/v1.65.0.md` (#186, captured still frames in chat and PR body)
and `changelog/v1.66.0.md` (#187, cheap worker reads / workspace-vs-subagent table / routing by job
fit) to `main`, from the commits just before the ones that deleted them (`bf5e4ef^`, `110a666^`).
No version bump; this restores records, nothing ships.

**Why:** both were deleted by the orchestrator while hand-resolving conflicts. When #187, and later
#189, merged `main` in, git reported an add/add conflict on `changelog/vX.Y.Z.md` because two PRs had
claimed the same version. The resolution renamed the PR's own entry to its re-swept version, but it
also ran `git rm` on the original path. That deleted `main`'s legitimate file of the same name: #186's
entry in the #187 squash, #187's in the #189 squash. Nothing flagged it. `changelog/v1.58.0.md` and
`changelog/v1.63.0.md` are also absent from `main`, but neither ever existed there. v1.63.0 was #186's
pre-rebase claim, renumbered to v1.65.0, and v1.58.0 was never claimed in any commit. Both are
legitimate gaps.

**Lesson:** FB-0102's one-file-per-entry design assumed that "a text merge can drop an entry with no
conflict markers, but cannot silently drop a FILE". That holds for git's merge machinery. It does not
hold for a person resolving an add/add conflict, because the obvious resolution (rename ours, `git rm`
the path) removes theirs. The model-era workflow refresh program, at its plan gate as of this
entry, has a Phase 1 that replaces hand renumbering with one verified command. That phase should also
add a guard that every released version on `main` keeps its changelog entry.
