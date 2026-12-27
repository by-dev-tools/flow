## 2026-12-27 — SAFETY: documentation merges itself, where the owner says so

**Branch:** `conductor/phase-p7a` · **Plan:** `dev-docs/plan/conductor-phase-p7a.md`

`SAFETY` because it is the first thing in flow that writes to `main` without a person.

**What.** `ship.py merge` merges a pull request that changes only documentation, in a repo whose owner turned that on. Everything else is handed over as before.

**Why.** Ben approved it for documentation on 2026-12-22, and said on 2026-12-24 that who merges is a profile setting: at home flow merges low-risk pull requests itself, "with the judgment to do it confidently", and at work it may
never. With no setting, flow doesn't merge.

**Decisions, and what each cost**

- **A script decides, from the committed diff.** The old merge gate took the class, the confidence and the test result on the agent's word, which was safe only because its answer was always "a person". Now nothing is declared, so
  nothing an agent reads in a pull request or a file can change the answer. The "verified code" class went with it: it fed a log nobody read.
- **The setting counts only as the default branch has it.** `flow.config.json` must be byte for byte the default branch's copy, so a branch can't switch the setting on or shorten the list of sensitive paths. Cost: any pull request that
  touches that file waits for a person.
- **A profile says it in one exact line.** `profile.py` never decides what a sentence means, and a merge can't be taken back. Cost: a page that says the same in other words gets a hand-off and a reason. `/flow:doctor setup` writes the line,
  so nobody types it.
- **Two scripts.** `/flow:gate` classifies and can't merge; `ship.py` merges and has no second definition of documentation.
- **A label says who merged.** The 2026-08 design wanted a second GitHub identity first, because every merge shows as the person whose login it is. The label `merged-by-flow` does that job without an account to look after. Cost: anybody with
  write access can add or remove it.
- **The commit that was read is the one that merges:** the call names it, and GitHub refuses any other. If the queue drops the pull request, the label goes and a person decides.
- **Pull requests from the clones `/flow:retro` makes always wait,** because the person was promised a look at those.

**What the review changed.** Its first round found twelve things to fix, none of which a test had caught. The ones worth remembering:

- **Git reads a tag before a remote branch of the same name.** Somebody who may push but not merge could push a tag called `origin/main`, and code would have counted as documentation. The merge gate now refuses when the two differ. The
  review finds its base by the same short name (follow-up).
- **A submodule marked `ignore = all` is missing from `git diff`,** so a moved one went in unseen.
- **`origin` can be a fork.** Its setting and its `main` were compared, and the pull request went somewhere else.
- **A question in the feature record, a reviewer's "changes requested", and a profile page inside the repo** each failed to stop the merge.
- **A merge nobody waited for.** A pull request still queued when the wait ended kept its label, and a later merge by hand would have been called flow's. `ship.py merge` now says it isn't finished and goes on waiting when it runs again, and
  `pr`, `ci` and `handoff` take the label off once GitHub isn't merging it. What is left: if nobody runs any of them again, the label stays.
- **A quiet weekend hid what was merged.** The two-day limit is for a seat with no notes only.

Its second round found six more, and four were in the fixes for the first: running `ship.py merge` again could call the work merged when the newest commit wasn't in it, `handoff` offered a pull request that was still queued, a question
that mentioned a merge counted as the merge, and a second pull request could still be opened for merged work. `merge` now looks for one it already asked for before it decides anything. The other two were older: the branch's own settings
named the default branch it was compared with, and on a Mac `Skills/` is `skills/`.

The third found three that had to be fixed. Three readers met the same one: imports were looked up on the branch only, so a page `main` had begun to import since still counted as documentation. "Whether to merge #12" counted as this pull
request's merge. And this branch's own tests were red, because an older test counted lookups; the full run now goes before the push, not after.

The fourth and last round, by correctness and security only, found nothing that had to be fixed. It found that three of the third round's fixes had no test that failed without them, though this entry said they all did. They have one now, and so does each
small thing it found: an imported page with a non-ASCII name on a machine set to ASCII, imports in any file git calls binary, the merge line inside a comment or an example, and pages that a plugin's manifest names in a folder of another
name. **Nobody has read those last changes.** They only send more to a person, except two in `ship.py` about when the label comes off.

**The line is what loads itself.** The orchestrator drew it: a page every session starts with is behaviour, and one somebody looks up is documentation. `CLAUDE.md`, `AGENTS.md` and `.claude/` waited already. A page that one of them imports
(`@docs/style.md`), or that a link in `.claude/rules/` leads to, didn't, and does now. Cost: any `@` mention of a page in the repo counts, also one that is only an example.

**Size.** The plugin itself is 184 lines longer (379 added, 195 removed) and its evals 463. The plan hoped for less. The first build was 68; the rest is what the review rounds found missing.

**What isn't shown yet.** Every test runs against a stand-in for GitHub. The queue and its rules were read, and `gh`'s source was read for how it sends the commit, but no real pull request has merged this way: this one changes code, so it
can't be the first.

**Closes:** Merge-gate inputs are agent-declared where an artifact exists.

### Follow-ups

- A page that sits beside a `SKILL.md` outside a `skills/` folder, such as `pdf/reference.md`, merges as documentation: an agent looks it up, and it doesn't load itself. The security reader would hold it (70% sure). It is a decision, so it isn't built. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`
- Agents and commands that only `marketplace.json` names, not the plugin's own manifest, aren't recognised. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`

- The review finds its base as `origin/main`, so a tag of that name can mislead it, and its file list leaves out an ignored submodule. The merge gate refuses both, but a person reading a review of such a branch isn't warned. It waits because
  another branch owns the review's files. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- `CLAUDE.md` and `AGENTS.md` belong in `doc_patterns.py`, and `CODEOWNERS` in `sensitive_paths.py`, not in the merge gate only. Both would widen the review and the plan gate for every project. Surfaces when: `plugins/flow/lib/doc_patterns.py`, `plugins/flow/lib/sensitive_paths.py`
- An orchestrator's seat reads `selfMerge` from its own checkout. On a branch from before the setting it says nothing about self-merges. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- `standing()` in ship and `classify()` in the retro's `merge-status.py` both read whether something merged, and only ship knows about the queue. Surfaces when: `plugins/flow/skills/retro/lib/merge-status.py`
- A question in the record that wraps onto a second line loses its second half, so "whether to merge this" with "or rename the guide first" below it counts as the merge. The record's format is one line. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- When GitHub refuses the label, nothing is merged and the command says no. No test covers it.
