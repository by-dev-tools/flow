## 2026-12-26 — SAFETY: `/flow:ship` says what has to be true, and one script does the shell

**Branch:** `conductor/p6b-warm` · **Plan:** `dev-docs/plan/conductor-p6b-warm.md`

`SAFETY` because ship is what stands between an open problem and a pull request that says "safe to merge".

**What.** `/flow:ship` was 937 lines, mostly shell the agent pasted in order. It is now 180 lines of goals and rules, and
`skills/ship/lib/ship.py` does the work in eight commands: `start`, `docs`, `check`, `waive`, `pr`, `ci`, `handoff`, `coherent`.
`/flow:ship-spike` is gone: `Mode: spike` in the feature record changes what ship asks for. The prompt-audit findings are fixed:
no model name in a commit trailer, no word or line caps in a brief, no skill description over 1,000 characters.

**Why.** Each block was right on its own, and the agent was the glue: it carried a path, a verdict or a finding's exact words from one
Bash call to the next. Most of ship's text warned about getting that wrong. A script can't.

**Size**

| | before (`b4564ba`) | after | change |
|---|---|---|---|
| Shipped plugin, without evals | 28,757 | 25,527 | −3,230 |
| Evals | 31,613 | 29,760 | −1,853 |

The program's target is 24,000 for the plugin, so 1,527 lines are still to go. The five files furthest over their size in
`dev-docs/research/2026-12-flow-inventory.md`:

| File | Lines | Its size there |
|---|---|---|
| `skills/verify-build/lib/visual-significance.py` | 761 | 0 |
| `skills/prototype/lib/prototype-gate.py` | 1,023 | 300 |
| `skills/autoplan/lib/gate.py` | 970 | 250 |
| `docs/workflow.md` | 754 | 250 |
| `skills/audit-coverage/SKILL.md` | 727 | 250 |

**What ship's gates do now (SAFETY)**

- **Kept:** anything open makes a draft that lists it. A check that has to pass can't be waived. Every write is read back from GitHub. A red
  check gets a proposed fix and never an applied one. A leaked key is never pushed, and no answer waives one. The doc gate gives the same answers in every case its eval had.
- **Stricter:** a draft isn't marked ready until somebody read the checks on this very commit. A title or text that is refused takes an older "safe to merge"
  down. A spike with something open is stopped by the script, where the old skill asked the agent to stop. An answer is tied to a finding's own words, so
  it can't land on another item, and a spike's answers are listed in its pull request, so another machine finds them. A branch of the same name in somebody
  else's fork is left alone.
- **Changed:** ship compares with the same base branch as the review: `defaultBranch` when it is set, then `origin`'s own. It used to ask `origin` first, against
  what the schema says, so the two could read different diffs. A picture counts as owed when verify-build saw a visible change, and `docs` now says so too.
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
| Spawn's brief under 50 lines, the prototype brief at about 80 words | Gone. Each says what the brief is for. Numbers made agents cut what mattered |
| "Reviewers can be confidently wrong", "scope creep is a follow-up", "untracked files are invisible to `git diff`" | `/flow:review` says the first two, and its script reads untracked files |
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

- An agent sees less of how it works. When GitHub does something new, somebody has to read the script.
- A profile that keeps flow out of the pull request writes its text by hand, and the script can only check that the text says nothing of flow's.
- `ship-readiness.py` and `manifest-triage.py` keep their names, though neither is what the name says any more. Renaming them would have doubled the diff.

**Lessons learned**

- **Breaking ship on purpose found two missing cases** in 73: a link planted where `.gitignore` goes, and a leaked key that a pull request's own text says was accepted.
- **Checking a rule in the text says nothing about what runs.** Several evals looked for a sentence in the old skill, and stayed green for shell that had moved elsewhere.

### Follow-ups

- **`ship-readiness.py` and `manifest-triage.py` need names that say what they do.** Waiting because a rename on top of this rewrite would hide it. Surfaces when: plugins/flow/skills/ship/lib/**
- **An answer given on one machine isn't seen on another that has its own record of answers.** Reading both would cost a GitHub call per command. The person is asked again, never skipped. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **The five files above.** The next phase's, not this one's.
