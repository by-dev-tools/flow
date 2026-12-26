## 2026-12-26 — SAFETY: `/flow:ship` says what has to be true, and one script does the shell

**Branch:** `conductor/p6b-warm` · **Plan:** `dev-docs/plan/conductor-p6b-warm.md`

`SAFETY` because ship is what stands between an open problem and a pull request that says "safe to merge".

**What.** `/flow:ship` was 937 lines, mostly shell the agent pasted in order. It is now 181 lines of goals and rules, and
`skills/ship/lib/ship.py` does the work in eight commands: `start`, `docs`, `check`, `waive`, `pr`, `ci`, `handoff`, `coherent`.
`/flow:ship-spike` is gone: `Mode: spike` in the feature record changes what ship asks for. The prompt-audit findings are fixed:
no model name in a commit trailer, no word or line caps in a brief, no skill description over 1,000 characters.

**Why.** Each block was right on its own, and the agent was the glue: it carried a path, a verdict or a finding's exact words from one
Bash call to the next. Most of ship's text warned about getting that wrong. A script can't.

**Size**

| | before (`b4564ba`) | after | change |
|---|---|---|---|
| Shipped plugin, without evals | 28,757 | 25,736 | −3,021 |
| Evals | 31,613 | 30,358 | −1,255 |

The program's target is 24,000 for the plugin, so 1,736 lines are still to go. The five files furthest over their size in
`dev-docs/research/2026-12-flow-inventory.md`:

| File | Lines | Its size there |
|---|---|---|
| `skills/verify-build/lib/visual-significance.py` | 761 | 0 |
| `skills/prototype/lib/prototype-gate.py` | 1,023 | 300 |
| `skills/autoplan/lib/gate.py` | 970 | 250 |
| `docs/workflow.md` | 754 | 250 |
| `skills/audit-coverage/SKILL.md` | 727 | 250 |

**What ship's gates do now (SAFETY)**

- **Kept:** anything open makes a draft that lists it. A check that has to pass can't be waived. Every write is read back from GitHub, but for the one that makes a draft when ship stops halfway. A red
  check gets a proposed fix and never an applied one. A leaked key is never pushed, and no answer waives one. The doc gate gives the same answers in every case its eval had.
- **Stricter:** a draft isn't marked ready until somebody read the checks on this very commit. Whatever stops ship from writing the
  pull request takes an older "safe to merge" down. A spike with something open is stopped by the script, where the old skill asked the agent to stop. An answer is tied to a finding's own words, so
  it can't land on another item, and a spike's answers are listed in its pull request, so another machine finds them. Only a pull request from the repo this branch is pushed to
  is ours. Anybody can open one from a fork with the same branch name and commit, with answers in its text; ship ignores it. Answers in a file the
  branch itself brought don't count either, nor those in a pull request somebody else opened. "Whatever stops" holds for a spike and for a write GitHub refused. "Ship it without the check" covers the code
  it was said about, so a later redesign asks again; the old text matched forever. A result read for one pull request, or onto one base branch, doesn't count for another, and the hand-off is
  refused while GitHub shows something else. `--base` moves a pull request that is already open, and the read-back covers it and the spike label.
- **An address in `pushRemote` doesn't count.** `gh pr checkout` of a contributor's pull request writes their address into `branch.<name>.pushRemote`, and `git push -u origin HEAD` leaves it there. Ship took
  that as the person's word, as the ship before it did, and could rewrite the contributor's pull request and call it ready to merge. Now the setting counts only when it names a remote with an address of its own. `git remote` isn't enough to ask:
  after `git fetch --filter=... <address>` it lists the bare address too.
- **When ship can't tell whose pull request is ours,** it touches none, and says that an open one may still show an old "safe to merge".
- **A command ship prints is safe to paste.** Git allows `;` and `$( )` in a branch's name, a contributor picks theirs, and a branch can bring its own `flow.config.json`. Names, prefixes and paths are quoted now,
  and an eval runs each printed command with such names. The old text had the same hole in its `git rebase` and `git fetch` hints.
- **What fails right after a new pull request opens makes it a draft,** a refused label too, and also when GitHub doesn't list it yet or opened it and answered with an error.
- **Nothing unread counts as an answer about whose it is.** When GitHub can't say who opened a pull request, or whether a renamed repo is ours, ship stops with "can't tell".
  Taken as a no, the first would have erased the person's answers and the second would have opened a second pull request.
- **Text a tool adds below ours is fine.** Ours has to come first and unchanged, and nothing below it may say it is safe to merge, or carry a list, a test plan or answers of its own.
- **A spike** passes the same doc gate as a feature. It isn't asked for the record's step rows or a walkthrough, as before. One that changes a screen and brings no picture says so in its opening
  lines; the old skill only asked for one "if there is something to look at", and nothing showed that it was missing.
- **Changed:** ship compares with the same base branch as the review: `defaultBranch` when it is set, then `origin`'s own. It used to ask `origin` first, against
  what the schema says, so the two could read different diffs. A picture counts as owed when verify-build saw a visible change, and `docs` now says so too.
- **A draft's checks are read twice.** Some projects skip their checks on a draft, and GitHub never calls a draft clean, so an answer read from one is enough to mark it ready
  ("checks still running") and never enough to say "safe to merge". Ship then looks again. An empty list of checks means "no CI" only when the same commit shows it twice.
- **New on GitHub:** a spike creates the `spike` label in a repo that has none, because `gh` refuses a label it doesn't know. The old skill failed there.
- **Looser in one place:** the walkthrough has to be of this code. It had to be of this exact commit, so committing the picture made it stale and it was made
  twice. A commit that only adds docs no longer does that; a change to code still does.

**Every rule that went, and what holds it now**

| Rule in the old text | Now |
|---|---|
| Never put a finding on a command line; write it with the Write tool to a path the script printed; check each exit code | No agent text passes through a shell, and no list is kept: each command asks every check again and holds the answers as data |
| Copy the finding word for word to waive it | `ship.py waive <id>`, with an ID made from those words |
| Never pipe a `gh` write into a filter; read it back; use the REST route when project boards make `gh` fail | `ship.py` does all three. `run_ship_evals.py` has a `gh` that says yes and changes nothing, and one that fails that way |
| Ask the review and the record again before each verdict, each replacing its own entries | Every `check` and `pr` does |
| The seven steps for a missing picture, in a fixed order | Goals in Steps 5 to 7. `check` says what is missing |
| A missing picture is `auto`: flow tries once, then asks | An `ask` like the rest. Trying changed only the wording, and flow counted a try when it listed the item, not when it made one. Step 6 says to do what `check` names before asking anybody |
| Clean a finding's text of markers, and read the list both ways around odd line breaks | Nothing reads a finding back out of text, so it can't forge a line or hide the next one. It is still put on one line, and its tags are shown as text |
| Each kind's "clears when" sentence | Gone: nothing ever showed it |
| `/flow:ship` skips the lessons and docs steps for `Mode: tiny` | Gone. The docs said so and ship never did it; the doc gate always asked for the entry |
| Ship's own table of config slots | `docs/workflow.md` has the one table. Ship's copy gave the wrong default for the release note |
| Which of three commands to run for a failing, pending or unknown check | `ship.py ci` |
| The way back in when an answer comes later (Step 7c) | Step 8: act on the answer, then the same commands |
| Hash the diff after each preflight try | One sentence: a fix that brings back a diff you already tried is oscillation, so stop. Nothing computed or checked the hash |
| Go on without the CI wait when `ci-gate.sh` or `timeout` is missing | The wait is Python's, and an unset plugin folder stops ship (FB-0142) |
| Spike: a list of open items is never written, and `CI failing` alone makes a draft | Kept, in `ship.py` |
| `/flow:ship-spike` as a name | Gone with no alias. `/flow:ship` reads the mode from the record |
| `pr-coherence.py readback` and its `--expect` text | `ship.py` compares the whole title, text and state with what it sent |
| A pull request's title stays under 50 characters | "Short enough for two lines on a phone". The reason tells an agent more than the number did, and nothing ever checked the number |
| Spawn's brief under 50 lines, the prototype brief at about 80 words | Gone. Each says what the brief is for. Numbers made agents cut what mattered |
| "Reviewers can be confidently wrong", "scope creep is a follow-up", "untracked files are invisible to `git diff`" | `/flow:review` says the first two, and its script reads untracked files |
| Reading a pull request falls back to REST when project boards make `gh` fail | Only writes need it. `gh` fails when it asks for the board, and ship names the fields it reads. A read that does fail is "can't tell" |
| A spike's pull request has sections of its own: research question, answer, recommendation, what happens to the code, the full write-up | It opens with the question the answer leaves and the recommendation, like every pull request. The rest is in the history entry, which is the deliverable, and in the plan |
| A spike's `Next` line holds the recommendation | It says what the person decides, as for a feature, so it shows on their "Waiting on you" list. The recommendation is in the entry and the pull request |
| "Don't double-document", and skip what is already written for this PR | "One entry per PR" in Step 5 |
| Mention follow-ups in the pull request too | Gone. A later session searches the history entry, and the pull request is for deciding |
| A test plan nobody could verify was filed as an open item, and the pull request opened as a draft | `ship.py` renders the plan itself, and `handoff` refuses one that was changed by hand. There is nothing to file |
| A yes on a check that has to pass was written down, and changed nothing | `ship.py waive` refuses it and says why |
| Precision and recall measurements in `docs/workflow.md`, version stories, and why each rule came to be | This entry, older entries, and the evals. A rule in a prompt doesn't need its history to work |

**Stories the old text carried**

- **#176 pushed four times over red CI.** Every gate in flow was green, because every gate read something this session had made. So ship reads the checks from GitHub. It
  does that after the pull request exists, because most projects run no checks before that. `gh pr checks` exits 1 for a red check, for no checks and for no
  pull request alike, so its exit code is no answer.
- **`gh pr edit … | tail -1 && gh pr ready`** marked a pull request ready over a write that had failed: the pipe's exit code was `tail`'s.
- **A finding that quoted a closing marker** cut the list short, and the failed build check after it vanished. A rejoined line did the same with eight odd line breaks.
  Both came from keeping the list as text. It isn't any more.
- **A test plan was once written and ticked by hand.** The renderer stamps it and counts its boxes, and ship checks both. That makes faking it work. It doesn't make it
  impossible, because the stamp has no secret in it.

**Design decisions**

1. **Exit codes carry the answer:** 0 yes, 1 no and why, 2 can't tell, 3 something is open. "Can't tell" is never a yes.
2. **No fallback to a copy in the repo.** Ship is pointed at code nobody trusts yet, so a missing plugin folder stops it.
3. **The spike differences sit in one section** of the skill and a handful of lines in the script.

**Technical decisions**

- **`manifest-triage.py`, `ship-readiness.py` and `pr-coherence.py` are libraries.** So is `pr-body.py`. Their command lines were for shell that is gone. Old and new coherence
  checks gave the same answer on 40,000 generated bodies.
- **Open items live in memory.** The first version of this change filed them in a text file, as before, and cleaned, parsed and re-read it. Passing them as data
  removed the parser and 170 lines, and the review runs once for each command and not twice.
- **The stamp and digest have one definition,** in `manifest_contract.py`. Two copies had to be kept equal by hand.
- **Evals run `ship.py`, not blocks cut out of prose,** against a `gh` that keeps one pull request in a file.

**Tradeoffs**

- Somebody who pushes to a fork that isn't called `origin` sets `branch.<name>.pushRemote` once, to a remote's name. A bare address stops ship. Before, ship tried to work it out, and could be wrong about whose pull request it wrote.
- Pull requests are opened through GitHub's API and not with `gh pr create`, which picks the fork itself and can't be told one that an organization owns. It doesn't tick "allow edits by maintainers" on a fork's pull request, which `gh` did.
- An agent sees less of how it works. When GitHub does something new, somebody has to read the script.
- A profile that keeps flow out of the pull request writes its text by hand, and the script can only check that the text says nothing of flow's.
- `ship-readiness.py` and `manifest-triage.py` keep their names, though neither is what the name says any more. Renaming them would have doubled the diff.

**Lessons learned**

- **Breaking ship on purpose found two missing cases** in 73: a link planted where `.gitignore` goes, and a leaked key that a pull request's own text says was accepted.
- **A stand-in that is kinder than the real thing hides bugs.** Ours called drafts clean, took any label and any `--head`, and every test passed. The review found many ways ship
  could stick or say the wrong thing, most of them at that seam. The stand-in now refuses what GitHub refuses.
- **Each fix for "whose pull request is this?" left another hole.** It once let the remote with the most of the branch win, then the one the branch follows, and a
  stranger's fork can be both. Now it is `origin`, or what git's push settings name; the remote itself is asked whether it has the commit; and a new pull request names where it comes from.
  Even that wasn't the end: a setting
  that reads as the person's own word can be written by a tool. After the second patch in the same place, look for what makes the guess necessary, and for everything that writes what you trust.
- **Measure an assumption on the real thing.** Conductor adds a link below a pull request's text the moment it opens. No stand-in did, so the comparison with what was sent would have failed on a good write.
- **Checking a rule in the text says nothing about what runs.** Several evals looked for a sentence in the old skill, and stayed green for shell that had moved elsewhere.

**Every group of eval checks that went, and what holds it now**

The new files are `run_ship_evals.py` (whole runs of `ship.py`) and `ship_with.py` (runs it with items a test planted).

| Checks that went | Held now by |
|---|---|
| `run_manifest_triage_evals.py`: which class each item gets, what an unknown verb does, what a waiver takes off, the build check no waiver clears | The same file, against the library: `[table]`, `[rules]` |
| Same file: the exact words of each item and block | The same file: `[render]` |
| Same file: every kind has a step in the skill that files it | The same file: `[producers]`, read from the scripts that file them |
| Same file: hostile text against `add-entry`, the list's fences and its line shape | `[quoting]` there for what a person reads. The text format, its parser and its command line are gone, so there is nothing else to attack |
| Same file: the list's file per branch, the state file, attempts, `auto`, "clears when", a missing sibling script | Nothing: none of those exist any more. A damaged, linked or planted answers file is in `run_ship_evals.py` |
| Same file: the skill's text names the step, the order and the surfaces | `run_ship_evals.py` runs the steps and reads the pull request that comes out |
| `run_ship_readiness_evals.py`: what each check state adds up to, against recorded GitHub answers | The same file, `[every state]` |
| Same file: what `ci-gate.sh` and the two skills' text say about waiting, settings, a missing helper and which command to run | `run_ship_evals.py`: green, red, running, none, late and other-commit checks. `[schema]` still holds the setting's default. The wait is one `gh … --watch` call, so there is no loop to look for |
| `run_pr_coherence_evals.py`: `readback`, and a missing body file | `run_ship_evals.py`: a write that changed nothing, and the whole text compared with what was sent |
| `run_pr_body_evals.py`: the picture gate and the live text read back, cut from the skill | `run_ship_evals.py`: `visible`, `an-answer-survives-another-machine`, `a-contradiction-is-named` |
| `run_record_evals.py`: ship drafts when the record says no | `run_ship_evals.py`: `record_not_ready`, `skipping_check` |
| `run_review_evals.py`: what the review files, and ship's two blocks that asked for it | The same file for `--list`; `run_docs_only_evals.py` runs the real review through ship |
| `run_scratch_isolation_evals.py`: the skill's blocks that wrote a finding to a file | Nothing: no finding is written to a file by hand. Links planted under `.flow/` are still tried there and in `run_ship_evals.py` |
| `run_arg_safety_evals.py`: ship's `written()` keeps its `${1}` | Nothing: that shell is gone. The lint over every skill stays |
| `run_ping_label_evals.py`: spawn's stated line budget matches its brief | Nothing: the budget is gone |
| `run_profile_evals.py`: ship and ship-spike each act on a profile's docs line | The same file, against `ship.py` in both modes |
| `run_skill_composition_evals.py` and `run_finish_check_evals.py`: ship-spike calls the review, and a session that skipped it is sent back | The same files, for `/flow:ship`. The other name is gone |
| `run_coverage_inventory_evals.py`: the audit-coverage description carries its measured number | Reversed on purpose. The number is in the skill's body, and `run_plugin_desc_evals.py` holds the 1,000 characters |
| The fixture `resolution-confidence-routing/expected/ship-routing.md` | `[render]` in `run_manifest_triage_evals.py` holds the words it pinned |
| `test_preflight_retry.py`: ship-spike's copy of the retry rules | The same file, for the one skill |

**Tried on GitHub.** This branch's ship opened #212 as a draft from a scratch branch. The title, the text and the draft state came back exactly as sent, and in a second run as a spike the label did too. #212 is closed and its branch is deleted.

### Follow-ups

- **A pull request GitHub opened stays ready when GitHub answers with an error and doesn't list it yet, both at once.** Ship can't know it is there until it runs again. Its text says the checks are still running. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **Making a draft when ship stops halfway isn't read back.** If GitHub says yes and changes nothing, a ready pull request stays ready and nobody is told. Ship still ends with an error, and the next run corrects it. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **`/flow:orchestrate` has an agent fill a branch's name into two commands, between single quotes.** A name with a quote in it gets out of them. Ship's skill and `docs/workflow.md` have the same kind of place in `--base <that branch>`, where only somebody who can push to the project's repo picks the name. All are older than this change. Surfaces when: plugins/flow/skills/orchestrate/SKILL.md, plugins/flow/skills/ship/SKILL.md, plugins/flow/docs/workflow.md
- **A remote with only a push address (`pushurl`, no `url`) stops ship.** It is safe, and stricter than it has to be. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **No eval fails when `create` loses the pull request's ID,** which the project-board route needs to make a draft. Run the `just_opened` cases with `cards=True` too. Surfaces when: plugins/flow/evals/run_ship_evals.py
- **A pull request from a fork no longer lets maintainers push to it.** The orchestrator decides in the follow-up whether it should again. Recommended: yes. Send `maintainer_can_modify` for a fork, after testing one an organization owns. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **A branch pushed to a fork without `-u` gets "no open pull request", not "can't tell".** Name the repos the open ones come from. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **With `GH_REPO` set, ship looks in one repo and opens in another.** `gh repo view` ignores it and `gh pr list` doesn't. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **No eval fails when `create` loses `--hostname`,** which decides the host on a company's own GitHub. Surfaces when: plugins/flow/evals/run_ship_evals.py
- **Tools that watch for `gh pr create` don't see ship open a pull request.** Conductor's `gh` wrapper is one. Whether it links the workspace another way isn't known. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **Small gaps in how ship reads its text back:** a profile's own text with its end cut off passes when GitHub dropped the write, and `__safe__ to merge` or a heading with a space in front gets through below a draft. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **On a spike, a dependency nobody vetted is refused like a leaked key,** and the refusal talks about a draft that isn't there. The orchestrator decides in the follow-up whether the person may take it as it is, because that loosens a security refusal. Recommended: yes, in their own words, and listed in the pull request. Surfaces when: plugins/flow/skills/ship/lib/manifest-triage.py
- **A visible spike's reason for having no picture** isn't shown while GitHub's checks are running, and the hand-off drops the third of three notes. Surfaces when: plugins/flow/skills/ship/lib/pr-body.py
- **Doctor says `[FAIL]` when `ship.py` crashes,** because Python exits 1 for that too. The old check warned. Surfaces when: plugins/flow/skills/doctor/**
- **A review finding that quotes `needs: <verb>` is filed under the verb it quotes.** A question about spikes was filed as a security item. It errs on the strict side. Surfaces when: plugins/flow/skills/review/lib/review.py
- **`/flow:verify-build` still falls back to scripts in the repo under review** in three places when the plugin folder is unset. Older than this change; the roadmap tracks the same fallback in other skills. Surfaces when: plugins/flow/skills/verify-build/SKILL.md
- **An old picture passes with a new walkthrough.** After a code change the walkthrough has to be made again, but the picture is only checked for size, place and being pushed. The old ship was the same. Surfaces when: plugins/flow/skills/ship/lib/**
- **"Apply PR U draft-routing to `/flow:ship-spike`" is still open on the roadmap, under a name that is gone.** A spike with something open still stops and asks, by design of this change; making it a draft would now be a few lines in `ship.py`. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **Right after `--base` moves a pull request, GitHub can still be working out whether it conflicts.** It reports `UNKNOWN`, which counts as no conflict, as it always did. Looking again while it says that would close it. Surfaces when: plugins/flow/skills/ship/lib/ship-readiness.py
- **Doctor can call a healthy pull request contradictory** when a profile's own text has a `## Test plan` and this machine has no `pr.json` that says the text is its own. The old check did the same. A warning would do there. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **`ship-readiness.py` and `manifest-triage.py` need names that say what they do.** Waiting because a rename on top of this rewrite would hide it. Surfaces when: plugins/flow/skills/ship/lib/**
- **An answer given on one machine isn't seen on another that has its own record of answers.** Reading both would cost a GitHub call per command. The person is asked again, never skipped. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **The five files above.** The next phase's, not this one's.
