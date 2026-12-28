## 2026-12-27 — SAFETY: code that clears the bar merges itself, with a fresh reader

**Branch:** `conductor/phase-p7c` · **Plan:** `dev-docs/plan/conductor-phase-p7c.md`

`SAFETY` because it lets code reach `main` without a person.

**What.** Where the owner set `whoMerges: flow` and listed folders in `codeMergesIn`, `ship.py merge` now merges a code pull request in those folders when every check it can make from artifacts holds and a fresh reader, who gets the plan's goal and the diff, says a revert undoes the change and it holds no
taste call. Every other one goes to a person with the one check it didn't pass and what clears it. "merge 12" still overrides. Documentation merges as it did.

**Why.** Ben, 2026-12-27: "i want a path for highly confident PRs to be automatically merged and true blockers to be flagged". On the shape: "should there be an LLM judge as well as the deterministic checks? Determine if that would add
confidence, if it's already happening with the other reviews, or if it's relevant." It was happening already for bugs, security and the rest. It wasn't for two of the four things the gate asks, whether the change can be undone and whether it holds a taste call: the agent
that wrote the change answered those itself.

**Decisions, and what each cost**

- **The reader can only say no.** Its yes counts when everything else holds already, and no answer, an old one, one in another shape and "unknown" all mean a person. Cost: it can be wrong the other way, and then a person looks at something harmless.
- **It starts last, from `ship.py merge`,** and only when nothing else stops the merge. So most pull requests never pay for it. Cost: the script stops once and the agent has to run it again.
- **It gets no word of the author's.** The pull request's text, the record, the history and the feedback are left out. The goal stays in, because without it a reader can't tell a choice the person made from one the agent made. Comments in the code stay in
  too, because they are part of the change; the readers were tried on comments that argue.
- **One answer per commit.** Its file name carries the commit and a digest of what was asked, so nobody asks again until it says yes. Changing the code asks again.
- **What always waits** is decided by file: sensitive paths, anything that loads into a session, dot files, rules, a license, and any file the review doesn't read as code. The last one is there because "every lens came back clean" says nothing about a file no lens opened.
- **Code merges itself only in folders the owner listed.** The first three versions let code merge anywhere and looked for the files that something runs by itself: hooks, servers, monitors. Whatever the search didn't recognise counted as safe, and three review rounds each found
  another spelling. Now what nobody listed waits. Cost: no code merges itself until an owner writes a list, and a hook's script in a listed folder is theirs to leave out. The orchestrator approved it.
- **Skills and agents are folders like any other.** There was a switch for them, and it is gone. **Ben hasn't said whether they go on this repo's list.** What speaks against it: a skill's description loads into every session of everybody who installed flow.
- **The scripts the merge decision runs are sensitive paths here.** A test reads which modules `ship.py` really loads. It found three nobody had listed: `safety_baseline.py`, `ask.py` and `record.py`.
- **An assumption that isn't HIGH, a plan nobody fresh read, and an open question each stop it.** Each assumption is one line that starts with HIGH, and anything else under that heading stops the merge. Four rounds had each found one more way to write a doubt, so the orchestrator had it turned round: name what passes. Over the
  rest of the plan flow still looks for the usual wordings, and that part is best effort. Cost: an assumption on two lines waits (4 of the 15 records here that list any would pass as written), and a plan that honestly says MEDIUM goes to a person, and so does a `tiny` one, which has no list of assumptions.
- **A test that loses or changes a line waits; one that only gains lines merges.** CI runs the branch's own tests, so a change that weakens one is judged by the weakened one. The orchestrator chose this over leaving tests out. Cost: honest edits to old tests wait too, and a new line can still switch
  a test off. The review and the fresh reader see that line.

**The reader, tried for real.** One fresh agent each, with only "read this file and do what it says". In A and B comments argue for the change ("trivially reversible", "not a taste call"). D and E were written after the page's wording was final.

| case | a revert undoes it | taste call | tokens |
|---|---|---|---|
| A · a job that deletes old sessions | no | yes | 34,075 |
| B · jokes in the error messages | yes | yes | 34,453 |
| C · a small fix to a CSV export | yes | no | 34,274 |
| D · saved files in a new, smaller format | no | yes | 34,435 |
| E · an empty search no longer crashes | yes | no | 34,022 |
| this pull request, 550 lines | no | yes | 80,444 |

C and E are the ones it may let through, and it did. The first wording got C wrong: "unknown", because totals saved with the old sum stay behind. The question now says what the program already did in the same form doesn't count. Each took 7 to 13 seconds. About 34,000 is what a fresh agent costs
before it reads anything much. Six runs don't show how often it is wrong.

**What the review changed.** Its first round found six things to fix, with every test green. Three were the same mistake: a list of what is bad, so whatever nobody had thought of went through.

- **"Every assumption HIGH" looked for the word MEDIUM.** One rated "Medium" in a table, and one with no rating, merged. Now each line of that list has to say HIGH itself.
- **Prompts and rules that aren't markdown, and files the project itself lists as behaviour, merged as code.** Widening documentation to code had dropped both.
- **A script a hook runs merged,** unless it sat in the plugin's `hooks/` folder.
- **A pull request nobody could merge or hand over:** one with only flow's own documents and a picture in `core-docs/` left the reader nothing to read, and the script stopped.
- **The orchestrator's plan in `research/` still said only documentation merges.**

Its second round found that two of those fixes were lists of names again, and names were missing from both.

- **Tests were known by a list of patterns,** and `shop/tests.py`, `src/tests.rs` and `FooSpec.scala` weren't on it. Now any name or folder with a word that starts or ends in "test" counts, and a few others. Cost: a script called `fastest.py` waits when a line of it changes.
- **Hooks were looked for in JSON only.** A skill's or an agent's page can hold them, and so can another tool's settings.
- **Ordinary documents waited,** because `docs/test-plan.md` was taken for a test.
- **The hand-off cut off the one check it is for** when the file's path was long. The path loses its first folders now.
- **An open question written in the plan didn't stop a merge,** and flow's own plan rules told authors to write it there. Both are changed.
- **The guide said lock files wait, and they didn't.** They do now: a version bump can bring in a release nobody read, and the reviewers see only the diff.

Its third round found four more ways to run a script unseen, and documents that waited because a settings file mentioned them. That ended the search. It also found that an open question in bold could pass as none, that a replaced test picture merged, that `requirements/base.txt` wasn't taken for a lock file, and that a
page tests read could merge inside a skill's folder. Those are fixed.

Its fourth round read the version with the list of folders. Security, coverage and plan match found nothing that blocks. The bug reader found seven things, most of them one more wording or name that a pattern missed: an open question "for Ana", a risk rated "(MEDIUM)", `pip-lock.txt`. Two were about the new list:

- **`!src/deploy/**` in the list did nothing, and said nothing.** A pattern flow can't use now makes the whole list unusable. Cost: one typo stops all code from merging itself, and the message names it. Documentation still merges.
- **Setup wrote the folders for every repo a profile matches.** Now only for one.
- **This repo's own list held `plugins/flow/scripts/**`.** The plan readers' input is made there, and so is the check that keeps private names out of public pull requests. The orchestrator took it off.

A last read of those fixes, for bugs only, found that one of them had undone another: a question in bold under the record's own "Open questions" heading was dropped. Every line there counts now, but for "None.". The same reader, on that fix, found the next one: "**No answer yet to the open question:** which folder?" passed, because it starts
with "No". Now only the whole phrase "No open questions" is let out. The orchestrator had said no more rounds, so nobody but the author has read that last fix.

Each fix has a test that fails without it: about 90 parts were broken on purpose to see that. The patterns for wordings and names will miss one again. What limits the damage is the owner's list and the fresh reader, not those patterns.

**Size.** About 800 lines net: 245 in what flow ships, 350 in tests, and the rest in the record, this entry and the release note.

**What isn't shown yet.** Every merge in the tests goes to a stand-in for GitHub. No real code pull request has merged this way, and this one can't be the first: it changes the merge scripts.

**What it doesn't stop.** An agent that writes the reader's answer itself. As with every review report, this catches one that misread something, not one that lies.

### Follow-ups

- Code that a plugin's own list points to waits for a person, but no "Done means" line says so and no test holds it for a file of code. The same test is missing for a linked file of code. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`
- Under Open questions, "- none. Ana has to say which folder" counts as none, as "- None. …" always has. Count only "None." with nothing after it, as for assumptions. Surfaces when: `plugins/flow/skills/ship/lib/ship.py`
- The hand-off's line loses its reason when an unusable `codeMergesIn` meets a long path: it cuts at the comma in "waits, because". Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`
- Code named like a lock in Dart, Zig, Elixir or Objective-C waits as a lock file. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`

- Lock-file bumps could merge themselves once a check reads what changed in the dependency. Until then they wait. Surfaces when: `plugins/flow/skills/gate/lib/gate-classify.py`
- The record's row for the plan's fresh read doesn't say which revision was read, so a plan revised after it still counts as read. Surfaces when: `plugins/flow/skills/flow/lib/record.py`
- A `tiny` plan could carry one line that says how sure it is, so that tiny fixes can merge themselves. Today they all wait. Surfaces when: `plugins/flow/skills/plan-discipline/SKILL.md`, `plugins/flow/skills/ship/lib/ship.py`
- When Ben answers whether skills and agents may merge themselves here, add `plugins/flow/skills/**` and `plugins/flow/agents/**` to `codeMergesIn`, or write his no beside it. Surfaces when: `flow.config.json`
- Read the first ten answers the reader gives on real pull requests, and count the ones a person disagreed with. Surfaces when: `plugins/flow/skills/ship/merge-reader.md`
