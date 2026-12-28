# Code pull requests that clear the bar merge themselves (Phase 7c)

Branch: conductor/phase-p7c
Deliverable: a PR
Next: waiting for Ben: the merge, and whether a last read comes first

## Approvals

- plan revision 1: "i want a path for highly confident PRs to be automatically merged and true blockers to be flagged (or i also want to reserve the right to set a repo as human merge only or have copmany CI take over", Ben, 2026-12-27. As the orchestrator's brief quotes him. The brief adds, in the orchestrator's words and not Ben's: "The plan is approved by machine inside Ben's approval." The rows below are that approval.

What else he said that this builds:

- "Flow shape makes sense - should there be an LLM judge as well as the deterministic checks? Determine if that would add confidence, if it's already happening with the other reviews, or if it's relevant.", Ben, 2026-12-27. The orchestrator's finding, which he received: the review already uses LLM judges. The gap is that two of the four gate axes, reversible and taste call, are declared by the agent that wrote the change. A fresh reader that sees only the diff answers those two. It can send a pull request to a person and can never approve one on its own.

- plan revision 2: "Yes to 1, 2 and 3. Record them as a plan revision", the orchestrator, 2026-12-27, not Ben. It adds the three lines at the end of "Done means" that name what the first review found undeclared, and the orchestrator's own rule for tests: "A change that only adds lines to eval or test files can merge itself. One that removes or changes an existing line there goes to a person, and the reason names the file." It also adds `dev-docs/check-doc-deletions.py` to the sensitive paths.
- plan revision 3: "Lock files wait, for now.", "all of `dev-docs/check-*.py` are sensitive" and "Yes to all three lines.", the orchestrator, 2026-12-27, not Ben. It adds the last four lines of "Done means", three of them for what the second review found undeclared.
- plan revision 4: "Yes, the list of folders." and "Fold the skills setting into it. Drop the separate "skills wait until Ben answers" switch.", the orchestrator, 2026-12-27, not Ben. Code merges itself only in folders the owner listed. Three review rounds had each found another way for a script to be run by something the search didn't read. The orchestrator allowed a fourth and last full round, and reads the fixes after it.
- plan revision 5: "**Yes**, take `plugins/flow/scripts/**` off this repo's list.", "**Yes** to the three lines." and "Every non-blank line there must be a list item whose first word is HIGH, or the single line `None.`. Anything else goes to a person", the orchestrator, 2026-12-27, not Ben. It adds the last four lines of "Done means" and `settings.json` to the one about a plugin's folders. After it, one reader for bugs reads the fixes, and no more rounds.

## Plan (revision 5)

**Mode:** feature · **Surface:** non-visual

Goal. In a repo whose owner set who merges to `flow` and listed the folders where code may merge itself, a code pull request in those folders merges without a person when a script finds that every check it can make from artifacts holds, and a fresh reader who saw only the diff and the goal says it can be undone by reverting it and holds no taste call. Every other pull request goes to a person with the one check that failed and what clears it. Documentation merges as it does today.

**In**

1. **Where code may merge itself:** the folders the owner lists in `codeMergesIn`, in `flow.config.json` or in the profile's merge line. No list is no code. Read only from the default branch or the profile. A skill or an agent is one more folder on that list; Ben's answer is whether `plugins/flow/skills/**` and `plugins/flow/agents/**` go on it, and until then they don't. This repo starts with `tools/**` and `plugins/flow/evals/**`.
2. **What a code change may touch in there,** in `gate-classify.py merge`. After the documentation test says no, a second test reads the same committed diff. A person merges when a file is a sensitive path, a link, a submodule, in a dot folder or a dot file, a page of instructions or a license, a page the documentation test already holds, a lock file, in the project's own list of behaviour, or loaded into every session by an import, a link or a plugin's own list or folders. So it does when a test loses or changes a line it had, because the branch's own tests are what CI runs. Otherwise the answer is `flow` with the kind `code`.
3. **Flow's merge machinery** waits through `sensitivePaths` in this repo's settings, which already names most of it. Added: `lib/safety_baseline.py`, and `skills/flow/lib/`, whose scripts read the record and write the message. Added too: `dev-docs/check-*.py`, which CI runs from the branch's own copy.
4. **What the record has to say,** in `ship.py`: every assumption one line that starts with HIGH, the plan's fresh read passed, and nothing under Open questions. The review, CI, waits, waivers and the rest are the checks `person_merges` already makes.
5. **The fresh reader.** When everything else holds, `ship.py merge` writes a job file and stops: start one fresh agent on it, then run the command again. The file holds the plan's goal and the diff, without flow's own docs (record, history, feedback), and nothing else. The answer's file name carries the commit and a digest of the job, in the review's own folder, where a branch can put nothing. Missing, stale, unparsable or `unknown` means a person. An answer stands for its commit, so nobody asks again until it says yes.
6. **The hand-off** says the one check that failed and what clears it, in one line. `merge N` works as it did.
7. **The words.** The one line about a merge no longer says "docs-only" about code. The pages that say flow merges only documentation: gate, ship, the loop page, general, orchestrate, workflow-help, `docs/workflow.md`, the schema, `README.md`, `CLAUDE.md` and three pages in `docs/`.

**Out**

- Finding every script that something runs by itself. The owner leaves those folders off the list.
- The other follow-ups of #216: the `ask.py` ones, `merge-status.py`, `doc_patterns.py`.
- Letting the reader open the repo, the pull request or the record.
- Stopping an agent that writes the reader's answer itself. As with every review report, this stops one that misread something, not one that lies.

### Done means

- [x] With the setting on, a code pull request whose checks all hold merges by `ship.py merge`, the reviewed commit named. *Verify:* `run_ship_evals.py`.
- [x] Each condition alone stops it: a lens open or with no result, an open item, an assumption that isn't HIGH, a plan whose fresh read didn't pass, an open question, checks that aren't green, the reader's no to either question. *Verify:* `run_ship_evals.py`, one case each, paired with the one that merges.
- [x] A code change that touches a sensitive path, a dot folder, an instructions page, an imported or linked file, or a plugin's hooks folder waits for a person, and the reason names the file. *Verify:* `run_gate_evals.py`, one case each, on real repos.
- [x] Every script the merge decision loads is a sensitive path in this repo, and so is every `dev-docs/check-*.py`. *Verify:* `run_gate_evals.py`, from the modules `ship.py` really loads, the files on disk and the list in the brief.
- [x] Code outside the folders in `codeMergesIn` waits, with no list all of it does, and the reason names the file. A list nobody can read is no list. Documentation needs none. *Verify:* `run_gate_evals.py`.
- [x] The profile's merge line can name those folders, and `/flow:doctor setup` proposes them. *Verify:* `run_gate_evals.py` and `run_profile_evals.py`.
- [x] A skill or an agent on that list clears the bar as code does. A sensitive one, one in a dot folder, and a page in it that tests read still wait. *Verify:* `run_gate_evals.py`.
- [x] The reader's job holds the goal and the diff, and no word of the pull request's text, the record's decisions or the history entry. *Verify:* `run_ship_evals.py`.
- [x] A pull request whose text argues "trivially reversible" goes to a person when the reader's file says it isn't. *Verify:* `run_ship_evals.py`.
- [x] A missing, stale, unparsable or `unknown` answer goes to a person, and so does one a branch brought. *Verify:* `run_ship_evals.py`, one case each.
- [x] The reader is asked for only when nothing else stops the merge. *Verify:* `run_ship_evals.py`.
- [x] The hand-off names one check and what clears it, in one line. *Verify:* `run_ship_evals.py`, for each kind of reason.
- [x] "merge N" still merges one the bar holds back. *Verify:* `run_ship_evals.py named`.
- [x] No page says flow merges only documentation. *Verify:* `git grep`, each hit read.
- [x] The real reader says no, or that it can't tell, about a diff that a revert doesn't undo and about one with a taste call, though comments in both argue the other way, and says yes about a plain fix. *Verify:* real runs, one fresh agent each, written down in the history entry.
- [x] A goal in bold, over several lines, reaches the reader whole. *Verify:* `run_ship_evals.py`.
- [x] The reader's token cost is measured on one real run and reported, and so is the net line change. *Verify:* the history entry and the pull request.
- [x] A changed file that isn't documentation and that the review doesn't read as code sends the pull request to a person, and the reason names it. *Verify:* `run_gate_evals.py`.
- [x] A plan with no list of assumptions, a `tiny` one included, or without exactly one goal goes to a person. *Verify:* `run_ship_evals.py`.
- [x] A `merged-by-flow` label from before no longer says "documentation only" once flow merges. *Verify:* `run_ship_evals.py`.
- [x] Code that adds lines to a test merges itself; code that changes or removes a line of one waits, and the reason names the file. *Verify:* `run_gate_evals.py`, as a pair.
- [x] A document that is only named like a test, such as `docs/test-plan.md`, still merges as documentation. *Verify:* `run_gate_evals.py`.
- [x] A dot file waits for a person, and so does what a plugin runs from its `hooks/`, `monitors/` or `bin/` folder, and its own `settings.json`. The reason names the file. *Verify:* `run_gate_evals.py`.
- [x] A file that `behaviorBearingDocPatterns` names, and a prompt, rule or command that isn't a page, wait for a person, and the reason names the file. *Verify:* `run_gate_evals.py`.
- [x] An answer that doesn't name every changed file goes to a person, and so does a change with nothing to show the reader. *Verify:* `run_ship_evals.py`.
- [x] A change to a lock file alone waits for a person, and the reason names the file. *Verify:* `run_gate_evals.py`.
- [x] An unusable `codeMergesIn` holds code only, and the reason names what is wrong with it. Documentation still merges. *Verify:* `run_gate_evals.py`.
- [x] The profile's folders count only when its merge line is also what says who merges. *Verify:* `run_gate_evals.py`.
- [x] A clean list of assumptions, each one line that starts with HIGH, merges, and so does `None.` alone. *Verify:* `run_ship_evals.py`.
- [x] A HIGH line followed by any other line waits, and so does a sentence or a table there. The reason is "each assumption must be one line that starts with HIGH". *Verify:* `run_ship_evals.py`.

### Assumptions

- **HIGH** · The review's report folder is safe from a branch: its name is a token kept inside `.git`. Read in `review.py`, and `run_review_evals.py` pins it.
- **HIGH** · The plan's goal can be read by script: the whole paragraph that starts with "Goal." or "**Goal.**". Checked on 2026-12-27 over `dev-docs/plan/`: every record has exactly one, four of them bold and over several lines. A record without one goes to a person.
- **HIGH** · A diff and a goal are enough to answer the two questions, or to say they aren't. It was MEDIUM until it was tried on 2026-12-27: five fresh readers on five known cases, two of them written after the page was final, all right. Being wrong the bad way is a confident "yes" about something a revert doesn't undo.

### Risks

- A one-way door: a wrong merge reaches `main`. Everything unclear ends with a person, and what a revert doesn't undo is what the reader is asked about.
- An owner lists a folder with a script that something runs by itself. The guide says to leave those out, and the reviewers and the fresh reader still read the change.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | ca55007 | `/flow:critique-plan` approved revision 4. Revision 5 is the orchestrator's own change, and nobody else read it as a plan. On revision 1, `/flow:audit-plan` had two findings, both answered in the plan: the goal is the whole paragraph, and the reader is tried on cases it must refuse |
| build | tests | not needed | 6a59e79 | flow.config.json has no preflightCmd |
| review | correctness | unknown | 6a59e79 | the code changed after it ran. At ee01f16 it found one blocker, fixed since; nobody but the author has read that fix |
| review | security | unknown | 6a59e79 | the code changed after it ran. Clean at ee01f16 |
| review | accessibility | not needed | 6a59e79 | no file with an accessibility surface changed |
| review | design | not needed | 6a59e79 | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | 6a59e79 | platform is library, so there is nothing to run |
| review | coverage | unknown | 6a59e79 | the code changed after it ran. One question at ee01f16: no "Done means" line or test for code that a plugin's own list points to |
| review | plan match | unknown | 6a59e79 | the code changed after it ran. Clean at ee01f16 |

## Decisions

- The pull request goes up as a draft. The orchestrator, 2026-12-27: "code changes are for blockers only, and a blocker means a draft that names the missing read." The last bug read found one, and fixing it made all four reads out of date. Nothing is waived.
- The reader starts from `ship.py merge`, not from the review. It is needed only when nothing else stops the merge, so most pull requests never pay for it.
- The two questions go to a reader because nothing computes them. Stakes and confidence stay computed.
- `codeMergesIn` took the place of a search for what runs by itself, and of a switch for skills. The search counted whatever it didn't recognise as safe.
- Under Assumptions a line that starts with HIGH and rates something else MEDIUM further on still waits. The orchestrator's rule alone would let it through, and a test already held it.
- The third review asked whether code the owner lists as behaviour may merge itself in a skill's folder. It waits: the schema says that list always does.
- `/flow:gate` on this plan: `verdict=escalate · stakes=red reversible=green confidence=red taste=green`. Stakes is red because the merge scripts change, confidence because one assumption was MEDIUM. The brief's "The plan is approved by machine inside Ben's approval" is what let the build start.
- The reader's page asks for the list of files at its very end, after the diff, so a reader that stopped halfway can't name them all.
- This pull request waits for Ben: it changes the merge scripts and `flow.config.json`. The real reader, tried on it, said the same twice over.

## Open questions

None.
