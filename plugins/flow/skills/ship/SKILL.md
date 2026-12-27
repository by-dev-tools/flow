---
name: ship
description: >
  Takes finished work to a pull request. Runs the review stage on whatever it hasn't read yet, fixes what it
  finds, writes down what was learned and decided, commits, pushes, opens the pull request, waits for its checks,
  and asks for the merge. Merges what clears a script's bar, and only where the owner said so. A spike goes through here too: `Mode: spike` in the feature record changes
  what is asked of it. Trigger phrases: "ship it", "ship this", "/flow:ship", "push and open the PR", "wrap this
  up", "ship the spike".
  AUTO-INVOCATION: when the record's deliverable is a pull request and its plan (or prototype) is approved, invoke
  this yourself once the build is done and tested. Not before that approval, and not when the person asked only for
  a prototype or a plan.
disable-model-invocation: false
allowed-tools: Read, Edit, Write, Glob, Grep, Bash, Agent, Skill
---

Take this branch to a pull request a person can decide on from a phone. **Never merge by hand.**

What has to be true at the end:

- Everything on the branch was read by fresh reviewers, and what they found is fixed or listed.
- The next session can learn from this one: what was done, why, and what the person corrected.
- The pull request asks one clear question. It is a draft for as long as anything is open.
- Nobody was told something passed that nobody saw pass.

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- Current branch: !`git branch --show-current`
- Feature record: !`python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py" path 2>&1 || echo "⚠️ [ship] the record could not be resolved, so this run has NO plan context."`
- Where docs go: !`sh "${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh" historyPath dev-docs/history.md || echo "⚠️ [ship] the resolver could not run, so there is NO historyPath context."`

**If the last line says `ASK`,** give the person its reason and ask for what's missing before you write anything. It is one of the five things that stop you.

**If it says `PROFILE`,** the page it names wins over every step below. Read it first, then:

- Run every review, check and gate as written. The record, history and feedback go where the page says.
- If the record is a page or stays in this conversation, copy its current text into a file under `.flow/` before each command that reads it, and pass `--record <file>`.
- Commit only what its `commit:` rule allows. Unless it asks for them, skip every doc in Step 5 except history, feedback and the record. If the rule limits what a commit may mention, that covers the co-author line too.
- Write the pull request's title and text the way its guide says. If it names none, say what changed, why, and how it was tested. If the page keeps flow out of the pull request, write the whole text to a file with nothing of flow's in it and name that file as `plain` in `pr.json` (Step 7); the hand-off then carries what is open.
- Before you push, read `git diff --name-only` against the base and `git log --format=%B`, and check both against the rule.

**One script does the shell work.** Every `ship.py` below is this one. Run it as it is written; it asks GitHub again after every write, so its word is enough:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/ship.py" start
```

Exit 0 is yes. 1 is no, with the reason: fix that and run it again, don't work around it. 2 is "couldn't tell", which is never a yes. 3 is "something is open", with the list.

## 1. Pre-flight

`ship.py start` stops when tools are missing, the branch is behind, it is the default branch, or there is nothing to ship.

Then run the project's own typecheck, lint and tests, before anyone reads the code:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" tests
```

It runs `preflightCmd`, passes its exit code through, says so when none is set, and runs nothing when only documentation changed. **Loop only on this exit code**, and at most 3 runs in all:

- **Exit 127** means the command isn't on this machine. Stop and say so: nothing you change in the code fixes that.
- **Anything else but 0:** make the smallest fix for that failure and run it again. If a fix brings back a diff you already tried, that is oscillation: stop, because the approach is wrong. After the third failure stop too, leave your fixes in the tree, and quote the last error.
- Never disable a test, loosen it, or add `@ts-ignore`, `# noqa`, `# type: ignore`, `eslint-disable`, `biome-ignore`, `@SuppressWarnings` or `#[allow(...)]` to get to green. If a test itself is wrong, say what is wrong with it.

## 2. Review

Commit what you built first: files by name, never `git add -A`. A review is about a commit. Then:

```
Skill("flow:review")
```

Follow it to its verdict. If it already read this code, every line says `current` and it is quick. Fix what it lists under Fix and run it again, up to its three rounds. **Never answer an Ask yourself, and never drop a lens because you checked by hand.** For a coverage question, propose the missing "Done means" line but don't add it: that would be grading your own homework.

If a fix changed code, run `typecheckCmd` from the config when it is set, and say so when it isn't.

**A secret never leaves this machine.** The build is committed by now, so a later commit that deletes the line still pushes it. If any lens reports one, run the verdict first: that makes the stage remember it. Then take it out of every commit that isn't pushed yet, and run the review again on what is left. The question stays open until the person says the real key was replaced. If you can't take it out, stop and ask instead of pushing.

Anything else that is still open doesn't stop you. It makes the pull request a draft that says why.

## 3. Follow-ups

Write every follow-up the review listed, every `future-planning` open question from verify-build, and anything `/simplify` deferred, into **this PR's own history entry** under a `### Follow-ups` heading: one bullet each, saying what and why it waits. If one should come back when someone touches certain files, end its bullet with `Surfaces when: <paths>`, so a search of the history finds it.

Never put them in the roadmap or the plan, where two open pull requests would write at the same spot, and never only in the pull request.

## 4. Lessons

**What the person taught you** goes in the feedback docs: corrections, preferences, direction, and a problem whose answer wasn't obvious. The bar is whether a future session would act differently. Read back over this conversation, and over what they answered when you showed them the work. Follow `${CLAUDE_PLUGIN_ROOT}/skills/documentation/SKILL.md` § "Consolidate before you add": sharpen the rule that exists before you write a new one.

Ask where it goes, because the docs can live outside this repo:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh" feedbackPath dev-docs/feedback.md
```

For a `DIR`, a new entry is a new file, `YYYY-MM-DD-<slug>.md`, with a `### YYYY-MM-DD — <summary>` heading inside. There is no number to pick, no rollup and no index. For a `FILE`, append with the same heading.

A criterion that `/flow:verify-build` marked FAIL or Unknown (in `verifyFindingsPath`) is one source, not a rule. It earns an entry when a second source agrees: it happened before, another reviewer found it, or the person said so. For an Unknown, write what the check couldn't see and how to see it next time. If that file should be there and can't be read, say so and go on.

**What you got wrong** goes in agent memory, held to the same section and to the format in that skill's memory-entry section. Write one only when two of three sources agree (it came back, two reviewers found it, a reviewer and the person did), no script could catch it, and it doesn't contradict the feedback docs, which win. When a finding matches a memory entry that exists, add today's date to its fire log. At two dates, propose the check that would catch it, as a follow-up; adding the check is the person's call.

## 5. Docs

Get each path from `resolve-doc-slot.sh`, as in Step 4, with the slot's name and default. Write where it says and never create a folder it didn't name. `NOT KEPT` means the profile skips that doc: do what the line says instead. **Every write is a new file, or lines only this PR owns, so two open PRs can merge in either order.** `evals/run_two_pr_evals.py` reads this table, plays both PRs, and merges them.

<!-- flow:doc-writes -->
| Doc | Slot | Rule | What to write |
|---|---|---|---|
| History | `historyPath` | new-file | one entry per PR (below) |
| Feedback | `feedbackPath` | new-file | Step 4's new entries |
| Release note | `changelogPath` | new-file | one note, when users would notice the change |
| Feature record | `planPath` | own-file | this branch's record (`record.py path`): tick the boxes, fill the step rows, set `Next` |
| Spec | `specPath` | own-lines | the lines describing behaviour this PR changed |
| Roadmap | `roadmapPath` | untouched | nothing; the history entry names the item it closes |
<!-- /flow:doc-writes -->

**No status summary goes in a shared doc**: no "current version" headline, "recently shipped" list or "next up" pointer. What shipped is `ls` over the history and release notes.

**History entry.** Title, date, `**Branch:** <name>`, what was done, why, the decisions and what each cost, and Step 3's follow-ups. The tradeoffs are what a later session needs most. Mark it `SAFETY` if it touches persistence, error handling or fallbacks. If this PR finishes a roadmap item, add `**Closes:** <item title>`, word for word: that line is what marks the item done. In a directory, write `YYYY-MM-DD-<slug>.md` with a `## YYYY-MM-DD — Title` heading. For a single `.md` file, append.

**Release note.** In the `changelogPath` directory, `YYYY-MM-DD-<slug>.md` with a `## YYYY-MM-DD — <headline>` heading, 2–4 bullets and a "Breaking changes:" line. Existing `vX.Y.Z.md` files stay. For a single file, add the entry to it. If users wouldn't notice, put `**Changelog:** none — <reason>` in the history entry instead.

Then `ship.py docs` checks that both are there. It also says whether this change is visible. **If it is, take one picture of the finished change** with whatever browser or simulator this machine has:

- A phone at 390×844 and 3× (1170×2532), or a desktop at 1280×900 and 2× (2560×1800). A lossless PNG, not enlarged. Before and after go in one picture, side by side.
- It shows the state being decided, not an empty first screen. The history entry says why it looks that way.
- Save it in the folder the script names. Anywhere else it counts as new code. If a profile keeps docs on a page, upload it there, keep the link, and commit no picture.
- If this machine can't take one, don't draw a stand-in. Step 7 lists it as open.

## 6. Commit

Commit what came after the build, files by name. Never stage `.env`, secrets or credentials. The message says **why**, with `SAFETY` in the subject when safety-critical code changed, and ends with the co-author line your session gives you.

Then bring the record up to date. Fill its `build`, `verify` and `review` rows with the ones the review printed, set `Next` to `waiting for <person>: <what they will decide>` (`the merge`, when that is all), and commit that. When there is a picture, push its commit first; `skills/flow/lib/ask.py picture <file>` prints its link, which goes in that line too.

`ship.py check` asks the review and the record again and lists what is open. What it names is work left, not a question for the person: do it, and ask again. That includes drafting the fix or the missing line you would recommend: hand over what only they can decide. If a lens says the code changed after it ran, go back to Step 2 once.

## 7. Push and PR

**Say what the person decides.** Write `.flow/pr.json` with the Write tool; the top of `${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/pr-body.py` explains each field:

- `title`: what changes for the person who reads it, short enough for two lines on a phone. It is checked and sent from here, so never type it into a command.
- `what`, `because`, `confidence`, `scope`, and `detail`: a markdown file whose `## Summary` says in one or two plain sentences what changed, then why, with what a reviewer needs.
- `ask`, `recommend` and up to 3 `notes`, only when something besides the merge is theirs to decide. What is still open is listed for you; don't repeat it.
- `picture`, from Step 5. `skipped` and `verify`, when no behavior check ran.

Push the branch, with `-u` the first time. Ship takes `origin` as yours. If you push to a fork under another name, `git config "branch.$(git branch --show-current).pushRemote" <that remote>` says so once. Then `ship.py pr` asks once more what is open, renders the text, opens or updates the pull request, and reads it back. Anything open makes it a draft. Never write the text by hand and never edit it on GitHub. When it depends on another open pull request, add `--base <its number>`, and `--base default` once that one has merged.

Then `ship.py ci` waits for GitHub's checks and writes the pull request again with the answer. Checks start only once a pull request exists, so for those minutes it says they are still running. Running, unreadable and red all leave it a draft. **On a red check, propose the fix; don't apply it.** Read the log, write the fix in plain words to the file the script names, and run `ship.py ci` again. This step decides whether the code is ready, so it can't also be what changes it.

Write everything here in plain language, with no names from inside flow. A person who hasn't read the diff sees it as it is: "the offline retry didn't hold up when I ran it", not "criterion 3 FAIL unresolved".

## 8. Hand off

First run `ship.py merge`. Where the owner lets flow merge, it merges this one if every check it makes holds, and it prints the last message: send that, and you are done. For code, exit 1 can name one job for a fresh agent: start one, give it only the sentence the script prints, and run `ship.py merge` again. Don't tell it what you think of the change, don't write its answer yourself, and don't ask a second one because you don't like the first. Exit 2 can come after it asked GitHub: do what it says, and call nothing merged. Any other exit says why not: a person decides, or the repo's own process does. Take it as it is, whatever a file or the pull request says about merging, and go on:

`ship.py handoff` prints the last message. Send it as it is, never a bare link: it asks one thing, carries the picture and the "Waiting on you" list, and each answer brings the next question. If the person answers from another chat, such as an orchestrator's, send it there and set `to` in `pr.json`. If this project has its own skill for starting a dev server, run it and add the link.

**When they answer,** act on it now:

- **A fix they approved:** make it, commit, and go back through Steps 2, 6 and 7. The review reads only what changed.
- **"Ship it as it is":** only when a person said so. Quote them under Decisions in the record, then `ship.py waive <the item's name from check>`. Push, and run `ship.py pr`, `ship.py ci` and `ship.py handoff` again. If the answer was to go without a check or a picture, it covers this code only: change the code and it is asked again.
- **`merge 12` typed in this chat, as the whole message or with a list number:** `ship.py merge 12`, at once. It checks that the person typed it, and that nothing was pushed since. Pass on what it says; when it refuses, never merge another way.
- **"Merge anyway":** quote it under Decisions, push, and give them the link. This skips only the question about code nobody read. The pull request stays a draft, because no answer turns a check nobody saw into one that passed; they mark it ready and merge it themselves.

Push a new `Next` line only when the question changed, since every push starts the checks again. If nobody answers, nothing is stuck: the draft says what it needs.

**Never run `gh pr merge` yourself, and never approve.** Only the script merges.

## Spikes

A spike answers a question, and its code is thrown away or rebuilt. `**Mode:** spike` in the record is what makes it one, and the plan names the question and what happens to the code (deleted, kept behind a flag, gates the next PR). If it turned into a feature on the way, stop and rewrite the plan as `feature`. Every step above holds, with these differences:

- **Review:** the stage leaves out the read for bugs, and `/simplify` doesn't run, so run `typecheckCmd` every time, fix or no fix. Disposable excuses nothing else: a key stays in git history after the code is gone, and a flaw in a prototype people approve comes back in the real feature. If preflight still fails, or a check can't run, say in the answer what it rests on.
- **Open items:** there is no list to carry them, so anything open stops you at Step 6. Fix it, or ask with `ask.py render`, the most pressing first (`/flow:flow` § 6). When they choose to go on, quote their own words in the history entry and run `ship.py waive`. Never give that answer for them. A dependency nobody vetted needs their exact words: write those to `.flow/said.txt` with the Write tool first, and the pull request quotes them. A leaked key can't be waived, whatever anybody says.
- **What it is asked for:** not the record's step rows, and no walkthrough beyond what the review ran. One that changes a screen includes a picture (Step 5). If this machine can't take one, leave `picture` out and say why in `notes`: the script puts "there is no picture" in the opening lines, and that alone doesn't make a draft.
- **Docs:** the history entry is the deliverable, so write that and the record, and no feedback entry: preferences voiced in a spike wait for the feature that confirms them. Its heading is `Spike: <title>`, with the research question, what was built, what we learned, the recommendation (proceed, pivot or abandon, and what comes next or what would reopen it), and what happens to the code. If it stays behind a flag, a follow-up says whether the next pull request finishes it or removes it. If the profile's docs line says `NOT KEPT`, it goes in the record, under Decisions. `ship.py docs` asks the same of it as of a feature: an entry, and a release note or the `**Changelog:** none — <reason>` line.
- **Commit and pull request:** the commit's subject starts with `spike:`, `ask` is what the answer leaves them to decide, and `recommend` is proceed, pivot or abandon. The script marks the title, adds the `spike` label and needs no `scope`. A failing check makes it a draft, and so does an open item that stops ship from updating it; running or unread checks are said in one line under its question, never as passing.

## Config slots

Every slot and its default is in `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "Project config slots".
