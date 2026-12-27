## 2026-12-27 — SAFETY: documentation merges itself, where the owner says so

**Branch:** `conductor/phase-p7a` · **Plan:** `dev-docs/plan/conductor-phase-p7a.md`

`SAFETY` because it is the first thing in flow that writes to `main` without a person.

**What.** One setting per repo says who merges. With `whoMerges: flow`, `ship.py merge` merges a pull request that changes only documentation and hands over the rest with the reason. `person` hands over everything, and `repo` leaves it to the repo's own
checks, queue and approvals. No agent can type `gh pr merge` any more. When the person types "merge 12", the same script merges #12, whatever it changes.

**Why.** Ben approved it for documentation on 2026-12-22, and said on 2026-12-24 that who merges is a profile setting: at home flow merges low-risk pull requests itself, "with the judgment to do it confidently", and at work it may
never. With no setting, flow doesn't merge.
On 2026-12-27 he approved the three values, and one way to merge for every agent, the orchestrator included: "Flow shape makes sense". He asked that flow's own review run whoever merges, as "more of a baseline", so it does.

**Decisions, and what each cost**

- **A script decides, from the committed diff.** The old merge gate took the class, the confidence and the test result on the agent's word, which was safe only because its answer was always "a person". Now nothing is declared, so
  nothing an agent reads in a pull request or a file can change the answer. The "verified code" class went with it: it fed a log nobody read.
- **The setting counts only as the default branch has it.** `flow.config.json` must be byte for byte the default branch's copy, so a branch can't switch the setting on or shorten the list of sensitive paths. Cost: any pull request that
  touches that file waits for a person.
- **A profile says it in one exact line,** `- Merging: flow`, and `- Merging in owner/repo: person` for an exception. A repo's own `flow.config.json` beats both. A merge line nobody can read makes the answer `person`, because it may be the
  exception for this repo. `profile.py` never decides what a sentence means, and a merge can't be taken back. Cost: a page that says the same in other words gets a hand-off and a reason. `/flow:doctor setup` writes the line,
  so nobody types it.
- **The deny rule is for everybody.** It is in this repo's settings and in the baseline `/flow:doctor` offers. The seat used to merge on Ben's word, so the script had to learn to hear it: it looks in the session's own log for a message with
  Conductor's block naming the workspace owner, and takes only `merge 12` as the whole message, or with a list number beside other text. A numbered list the person pasted counts too; that is the price of hearing "2. merge 12". Cost: about 105 lines, a dependency on that block's wording, and outside Conductor the person merges from the link. A forged log gets past it.
- **The person's word covers what the pull request held when they typed it.** GitHub's activity list says when the branch last moved. A commit's own date only says when it was made, and its first check when it reached GitHub on any branch.
- **Whatever they type next takes it back,** except a message of nothing but merges. The first version had a list of words such as "wait" and "stop", and "never mind" merged. Cost: a chat in between means typing it again.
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
name.

A fifth round read everything since, the three values and the person's word included, and found six things to fix. Four of them were found by two readers or more. All were in code written that day: "never mind" didn't take a merge back, a line in
a pasted text counted as the person's word, "pushed since" could be fooled by a commit that was already on another branch, `repo` was read from the checkout and not the default branch, `gh -R owner/repo pr merge` got past the deny rule (one
reader ran it live, with `--help`), and a profile's exception for `my_app` was lost because `_` was taken out as markdown. The tests had passed because their cases used the words that were on the list.

The sixth and last round read those fixes and the line form, and found five things to fix, all in how the script hears the person. The text of a skill they started could pass for their word. A "wait" typed while the agent was busy, one without Conductor's
block, Stop, and a tool call they refused didn't take a merge back. A bare "merge 12" meant the repo the agent had last moved to, not the one the chat was opened in. And a branch that brought its own settings could get past a profile that says `repo`.
The script now goes by when a message was typed, which the log keeps, and only a plain message with the owner's block can say yes. All are fixed, and 28 parts were broken on purpose to see a test fail. **No fresh reader has seen these fixes.** The orchestrator read
their diff itself and found one more: the default branch's settings were asked only for `repo`, so a branch could still give itself `flow` where `main` says `person`. The gate stopped such a pull request for another reason. Now the stricter of the two
counts everywhere. It also narrowed what counts beside other text: "merge 12" with "but wait until 6 is in" below it merged #12.

**The line is what loads itself.** The orchestrator drew it: a page every session starts with is behaviour, and one somebody looks up is documentation. `CLAUDE.md`, `AGENTS.md` and `.claude/` waited already. A page that one of them imports
(`@docs/style.md`), or that a symbolic link in `.claude/rules/` leads to, didn't, and does now. A markdown link doesn't count, or most of this repo's documents would wait. Cost: any `@` mention of a page in the repo counts, also one that is only an example.
A page in a folder with a `SKILL.md` waits too, whatever the folder is called: it shapes what the agent does once the skill runs. A page elsewhere that a skill only names still merges, or most of this repo's documents would wait.

**Size.** The plugin itself is 351 lines longer (558 added, 207 removed) and its evals 699. The plan hoped for less. The first build was 68 lines; the review rounds added about 120, the three values about 25, and merging on the person's word about 105.

**What isn't shown yet.** Every test runs against a stand-in for GitHub. The queue and its rules were read, and `gh`'s source was read for how it sends the commit, but no real pull request has merged this way: this one changes code, so it
can't be the first.

**Closes:** Merge-gate inputs are agent-declared where an artifact exists.

### Follow-ups

- When the owner turns the setting off while a pull request is queued, `ship.py merge` and `ship.py handoff` point at each other after it merged. Surfaces when: `plugins/flow/skills/ship/lib/ship.py`
- The message that asks for a merge offers only the link. It could also say "or type merge 12" where Conductor marks who sent a message. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- The setup recordings (`live-*.json`) were made before the three merge lines. Someone should run the four again. Surfaces when: `plugins/flow/skills/doctor/setup.md`
- `flow` merges documentation only. Code pull requests, with a reader who is independent of the author, are the next pull request. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`
- The review finds its base as `origin/main`, so a tag of that name can mislead it, and its file list leaves out an ignored submodule. The merge gate refuses both, but a person reading a review of such a branch isn't warned. It waits because
  another branch owns the review's files. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- `CLAUDE.md` and `AGENTS.md` belong in `doc_patterns.py`, and `CODEOWNERS` in `sensitive_paths.py`, not in the merge gate only. Both would widen the review and the plan gate for every project. Surfaces when: `plugins/flow/lib/doc_patterns.py`, `plugins/flow/lib/sensitive_paths.py`
- An orchestrator's seat reads `whoMerges` from its own checkout. On a branch from before the setting it says nothing about self-merges. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- `standing()` in ship and `classify()` in the retro's `merge-status.py` both read whether something merged, and only ship knows about the queue. Surfaces when: `plugins/flow/skills/retro/lib/merge-status.py`
- A question in the record that wraps onto a second line loses its second half, so "whether to merge this" with "or rename the guide first" below it counts as the merge. The record's format is one line. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- When GitHub refuses the label, nothing is merged and the command says no. No test covers it.
- `ship.py merge 12` writes the person's words on the pull request before it asks GitHub to merge. If GitHub then refuses, the comment stays. Surfaces when: `plugins/flow/skills/ship/lib/ship.py`
- A pull request moved to another branch and back after "merge 12" isn't noticed, only a push is. Surfaces when: `plugins/flow/skills/ship/lib/ship.py`
- If flow asked for auto-merge and stopped before switching it off, the next run takes it for the person's and leaves it on. Surfaces when: `plugins/flow/skills/ship/lib/ship.py`
- Where the repo merges by itself, the hand-off still words its question as asking for the merge. Surfaces when: `plugins/flow/skills/ship/lib/pr-body.py`
- A seat that ships its own documentation can say "Merged without you" twice, once from ship and once in its next message. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- An example with a "Merging" line in a profile that says `repo` makes the answer `person`. Surfaces when: `plugins/flow/lib/profile.py`
