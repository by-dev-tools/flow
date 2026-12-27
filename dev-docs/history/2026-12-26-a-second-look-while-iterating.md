## 2026-12-26 — SAFETY: a second look while iterating, and asks that only need a human

**Branch:** `conductor/followups-fub` · **Plan:** `dev-docs/plan/conductor-followups-fub.md`

`SAFETY` because it changes what the review counts as read, and which questions reach a person at a gate.

**What.** When a person's feedback changes work the reviews already read, `review.py pick --iteration` sorts that change and names who reads it.
Everything flow asks now says why the decision is the person's, and when flow isn't sure, what only they can add.

**Why.** Ben, 2026-12-26: "I probably shouldn't have to ask for this. If I make a major change through an iteration, it should use the relevant
perspectives", and "I only want to do this when necessary." On asks: "It doesn't make sense to present something to me that isn't high confidence when
the reason it isn't high confidence is because you haven't done enough work to figure it out", and "don't force it. If something needs me then I'd
rather see it." The rules are in `FB-0092` and `2026-12-24-the-request-names-the-deliverable.md`.

**Decisions, and what each cost**

- **A script sorts the change, not the agent** (`skills/review/lib/iteration.py`). Values and words changed where they stand are a tweak. New
  layout, flow or looks call for `design` and `ux`; a new approach, data or failure handling for `approach`. A kind of change it doesn't know gets its readers.
  On 539 commits of five public repos, 47% sorted as tweaks. That is a rate; it doesn't show each one was right. Cost: a small change with a large meaning reads as a tweak. The agent
  can add a reader by name, and the review at ship still reads everything.
- **Readers of the review stage, not a new stage.** Aging, leaked keys, the verdict and the record's rows come with them. The questions come from the plan-stage agents' pages, so there is no second copy.
- **Tweaks add up.** The change is measured from the last read, so ten small ones that amount to a redesign are read once.
- **A fix for something a reader found, in the review or in the second look itself, calls for nobody but that reader,** until the record holds new words from the person. Cost: the agent has to quote their feedback in the
  record, or a major change made straight after a review that found something isn't read until ship.
- **One reader who can't finish doesn't switch this off (SAFETY).** Found while measuring: the starting point was saved only when every reader had succeeded. Now a reader who came back without
  finishing counts as having had the code, and one who never came back doesn't. It is still reported as having no result.
- **An ask needs `yours`,** one of approval, taste, fact, account, cost, permanence or risk, and below high confidence `only_you`. An ask that
  recommends the agent's own next step is refused for the first three and allowed for the last four, where the step itself may need a yes. Cost: the check reads words, so an
  agent can still claim a reason that isn't true.
- **What would have asked, and now doesn't (SAFETY).** `/flow:gate` sends back a plan held up only by its confidence or by an axis nobody declared. `/flow:autoplan`
  blocks on a LOW assumption without asking about it. Neither lets anything through: the plan stays unapproved until the work is done or the person's part is named.
- **The LOW gate can be cleared by work (SAFETY).** It used to need the person's explicit answer. It still stops the plan; now the agent settles what work can settle and writes down what it
  found, and asks when only the person can. The orchestrator approved this on the condition that every place describing the gate says the same, and an eval checks that. Cost: nothing
  mechanical stops an agent from raising a rating without doing the work; the plan's readers and the gate's confidence axis are what would notice.
- **Ship recommends holding the merge while the agent works,** where it used to ask for permission to do the work.

**What a second look costs.** Measured once, on a small web app: a form was added and reviewed, then the person asked for it at the bottom of the page and for
drafts that survive a reload. Tokens as the host reports them for each reader.

| | readers | tokens |
|---|---|---|
| The full review | correctness 47k, security 49k, accessibility 43k, design 71k, coverage 49k, plan match 40k | 299k |
| The second look, all three readers | design 77k, ux 53k, approach 56k | 186k, 62% of the review |
| When only the screen changed | design and ux, from the same run | 130k, 44% |
| When only the approach changed | approach, from the same run | 56k, 19% |
| A tweak | nobody | 0 |

The plan expected three readers to cost "much less" than a full review. On an app this small they don't. The review grows with the branch and a second look with the iteration: this
branch's own review took 545k with four readers. The design read isn't extra either, because ship would have read that change for design anyway. Side by side, the full review
took 2m13s and the second look 2m41s, and work goes on meanwhile. The behavior check was off in both. One run each, so take these as sizes, not averages.

The second look found two real breakages in the change: the form wasn't at the bottom when the list is short, and Add stopped working in a browser that
blocks storage. All three found the second.

**The handed-over follow-ups**

1. A committed picture in a repo with no setup got a message about a profile: fixed, it says nobody has set flow up.
2. "Next: needs a rebase" was listed as waiting on a person: fixed, and "needs Ben's yes" still is.
3. `/flow:prototype` and `/flow:spawn` wrote `.flow/ask.json` directly: fixed, `ask.py path ask.json` clears a planted link first.
4. The record's question showed its raw checklist: fixed, it is a sentence.
5. The second-reader question said "1 more" when every name fits: fixed, with the patch the ship worker wrote.
6. A review finding that quotes `needs: <verb>` was filed under the quote: fixed, except for a leaked key and a dependency, on purpose: those two always count, quoted or not, and
   the key wins, where it used to lose when the other came first. Telling a reader's words from a committed line's was tried three times, and each time something could be waved through. The cost: a finding that
   only quotes those words is asked about as a key or a dependency. Two needs after one marker ("needs: dep vetting and secret rotation") count both; only the first was read before.

**Size.** 1,467 lines added and 140 removed. The plugin itself is 453 longer, its evals 604, and the docs 270. The sort is a new file, and an ask now has two more things to check; nothing old could go in exchange.

**What the review changed.** Its first round found twelve things that had to be fixed. The ones worth remembering: the sort missed a changed picture, `display: none` turned into `block`, a
swapped dependency and logic inside a component's file, because each had been left to a rule about something else; a second look on one branch asked for readers on another; and the first
fix for item 6 let a leaked key be waived. The second round found that the key fix still could be fooled, that `design` still mixed up two branches of one checkout, and that "needs a merge" had
left the waiting list. The third found that a fix for the second look's own finding called everyone back, that a late report on an older commit
answered for a newer one, and that a dependency question could still be waved through. Each has an eval now. Undoing a fix in a copy to see its eval fail also showed that a whole new block in `run_ask_evals.py` was never called.

**The fourth round** was to be the last, and it found four things to fix and one question. The pull request opened as a draft that named them, with the fixes drafted and tested in a copy. They were
then applied, with an eval each, and read once more on their own.

- Only a finding that must be fixed counted as "what the review found", so fixing a small one with new structure started readers again.
- What the person said while the readers read was saved as already dealt with. Their words now count from when the readers started.
- A network call or a write inside an arrow function, in a screen's file, sorted as a tweak.
- So did taking a call that sends data out from under its condition.
- The question: a prototype change to only its approach, data or failure handling starts nobody, because autoplan has an engineer read the plan. The "Done means" line said "the same way"; it now says this.

The last three of the four came from the third round's own fixes. Two of those narrowed the sort for one harmless case and let a real one through, and their evals tried only the harmless case.

**The read of those four fixes** found three of them half done:

- The person's words, said while the readers read, could still be missed: the script kept one value for the whole branch, so starting any reader again marked them as heard by all.
- A call that sends data, moved out of its condition, still sorted as a tweak when the condition itself stayed.
- A network call on a line of markup, such as a one-line `<script>`, still sorted as a tweak.

**How they were settled, and the lesson.** The last two came back in two rounds running, because each fix covered the case that was reported. Both came from two exemptions the third round added, for a line that was only
indented and for words that look like a call. The commit before them (0ffef4b) caught these cases. So both exemptions are gone and not patched again: any changed line that sends or stores calls for the engineer. The cost is
a read for a re-indented call, or for text people read that says "fetch (". For the first, each report keeps the words that were in the record when its job was written, and a reader has heard only those. Nothing is kept per
branch. The cost: when the person has said something more, a structural fix can start a reader who hasn't reported since, where it used to start only the one who found the problem.

Correctness read this last change and found nothing that has to be fixed. Security, coverage and plan match did not read it: a read by all four was put at about 500k tokens, and the orchestrator judged that too much for a change that mostly deletes.

### Follow-ups

- **A fix can call back a reader who has heard everything,** when the review took more than one round with the person's words in between. It costs a read and misses nothing. Two parts of the rule about
  their words have no eval yet: a full review with readers started on both sides of them, and words not committed yet. The sentence on the review page about when a fix starts nobody leaves out a reader
  who had nothing to read before. Surfaces when: `plugins/flow/skills/review/**`
- **A call behind a comment on the same line,** `/* go */ fetch('/x')`, sorts as a tweak. Older than the last change. Surfaces when: `plugins/flow/skills/review/lib/iteration.py`

- **One small finding in a second look keeps "a fix is open" on** until the person says something new, so a later change the agent makes without quoting them starts nobody. Surfaces when: `plugins/flow/skills/review/lib/review.py`

- **Tweaks stop adding up once a second look's fix is closed,** for a reader who never read them. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- **`pick --also approach` can write a job with no files** while a second look's fix is open. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- **A question whose advice only mentions a leaked key is filed as one.** Safe, and one more thing for the person to answer. Quote marks or brackets around the verb, next to a quoted one, still go the
  other way, as on main. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- **"Testing for free accounts only" is refused as the agent's own step** when it is the person's choice. It says so, and can be reworded. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- **For a finding that came back after its fix, autoplan's line still suggests "the resolution you would recommend",** which is the one that failed. Its page says to take another way. Surfaces when: `plugins/flow/skills/autoplan/lib/gate.py`
- **`docs/workflow.md` still has the old rule for a low-confidence assumption,** and the ship page doesn't name `yours` and `only_you`. Both files are the other worker's; the sentences are with the orchestrator. Surfaces when: `plugins/flow/docs/workflow.md`, `plugins/flow/skills/ship/SKILL.md`

- **The review's other readers mix up two branches of one checkout too.** A first review on a new branch can start from another branch's last read. The code it reads is right; the "what changed since" isn't.
  Older than this change; `ours()` in `review.py` would settle it. Surfaces when: `plugins/flow/skills/review/lib/review.py`
- **The loop's recorded test runs are older than its page.** `run_loop_evals.py` notes it and passes. Running the scenarios again needs live agents. Surfaces when: `plugins/flow/skills/flow/SKILL.md`
- **`/flow:audit-coverage` reads the repo the session started in.** A reader sent to another checkout can't point it there. Found while measuring. Surfaces when: `plugins/flow/skills/audit-coverage/**`
- **On a page with one script, `ux` and `approach` can find the same problem.** Seen once, in the measurement. Telling each reader who else is reading might help. Surfaces when: `plugins/flow/skills/review/lib/review.py`
