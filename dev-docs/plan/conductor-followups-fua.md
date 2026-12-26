# Follow-ups A: fixes left by Phases 3, 6a and 6b

Branch: conductor/followups-fua
Deliverable: a PR
Next: build

## Approvals

- plan revision 1: "Merge 211, then work on the follow ups", Ben, 2026-12-26, passed on by the orchestrator in its brief for this branch.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The orchestrator made two decisions Ben passed on, on 2026-12-26. They are the orchestrator's, not Ben's:

- "A PR opened from a fork lets maintainers push to it again, as `gh pr create` did. Where GitHub refuses (for example an org-owned fork), ship warns and goes on; it never fails on this."
- "On a spike, a dependency nobody vetted can be taken as it is, but only in the person's own quoted words. The PR lists it. A leaked key still can't be taken."

## Plan (revision 1)

**Mode:** feature · **Surface:** non-visual

Goal. Clear the follow-ups that #208, #209, #210 and #211 left in their history entries. Each security or correctness one is fixed, with an eval that fails without the fix. Each other one is fixed, already done, or waits for a stated reason. The pull request carries the whole table.

**In**

1. **What ship reads back (`ship.py`).** A pull request GitHub opened while answering with an error is looked for again before ship gives up. A draft made when ship stops halfway is read back. A pull request moved to another base waits for GitHub to say whether it conflicts. Text below ours, and a profile's own text, are compared more strictly. An old picture doesn't pass for new code.
2. **Whose pull request, and where (`ship.py`).** A remote with only a push address counts. `GH_REPO` means the same repo in every call. "No open pull request" names the repos the open ones come from.
3. **No branch name is typed into a command.** `ship.py pr --base` takes the number of the pull request below, or `default`, and looks the name up. `/flow:orchestrate` reads all branches with one command that holds no name. `docs/workflow.md` uses numbers for stacks.
4. **The two decisions above.**
5. **Whose answers count.** Answers in a pull request's text count only when nobody else ever edited it.
6. **What the pull request and the hand-off show (`pr-body.py`, `manifest-triage.py`).** Notes are never dropped in silence. With several questions, the picture comes before the list. The second-reader question folds names only when they don't fit. The record's question is a sentence.
7. **Doctor.** A crash or a text flow can't judge is a warning. Two stale mentions go.
8. **The leak check (`sanitize_tokens.py`).** A main domain of `bb`, `gl` or `ghe`; an ssh alias with a forge's name at either end; colleagues named in any `…-by:` line, or with a name in a script that has no capitals; links without `https://`; absolute paths.
9. **`/flow:verify-build` never runs a script from the repo under review.** `/flow:prototype` and `/flow:spawn` get the path of `ask.json` from `ask.py`, which clears a planted link.
10. **Docs and small ones.** The "out of reach" paragraph is mirrored. `/flow:retro` clears `Next` of a merged feature whose record sits in a profile's folder. `/flow:orchestrate` says where finished items are when no history is kept. The template says three rule-skills.
11. **Evals** for the gaps the entries name: `create` losing the pull request's ID or `--hostname`; the ssh aliases, `[bot]` authors, a colleague who only committed, a tool's address in capitals.

**Out**

- `plugins/flow/skills/flow/`, `skills/review/`, `skills/review-brief/`, `skills/gate/`: `[w:fub]` owns them. Three `ask.py` items and one `review.py` item go to that worker.
- Bigger pieces with a phase of their own: the five files over their size, deleting `/flow:handoff`, renaming the two libraries.
- Roadmap edits. They wait for the regroom, as the documentation rules say.

### Done means

Ship, on GitHub:

- [ ] When GitHub opens a pull request, answers with an error and lists it only later, ship finds it and makes it a draft. If it never shows up, ship says one may be open and where to look. A plain refusal isn't waited on. *Verify:* `run_ship_evals.py`, `just_opened`.
- [ ] When ship stops halfway and GitHub says yes to making a draft but doesn't, ship says the pull request is still marked ready. *Verify:* same file, `stale`.
- [ ] `create` can't lose the pull request's ID or `--hostname` unseen. *Verify:* same file: `just_opened` also with the project-board error, and a stand-in that refuses an API call without the right host.
- [ ] A new pull request from a fork lets maintainers push to it. If GitHub refuses or doesn't do it, ship warns and the run still succeeds. One from the project's own repo isn't touched. *Verify:* same file, `forks`.
- [ ] `--base` takes an open pull request's number, or `default`. A branch's name, a closed pull request, or one from a fork is refused with the reason, and nothing is written. *Verify:* same file, `stacked_and_plain`.
- [ ] While GitHub hasn't worked out whether a pull request can merge, ship looks again. If it never says, that is "couldn't tell" and a draft. *Verify:* same file, `not_green`.
- [ ] A remote with only `pushurl` works. *Verify:* same file, `whose_it_is`.
- [ ] With `GH_REPO` set, ship opens the pull request in the repo it looked in. *Verify:* same file.
- [ ] When the only open pull requests for this branch's name come from other repos, `start`, `ci`, `handoff` and `coherent` name those repos and the setting that claims one. *Verify:* same file.
- [ ] A profile's own text that got shorter isn't taken as sent when GitHub kept the old one. `__safe__ to merge`, and a heading with up to three spaces in front, are refused below ours. *Verify:* same file, `added_below` and `stacked_and_plain`.
- [ ] On a visible change, a picture committed before the screen's code last changed doesn't count. A new one under a new name does. *Verify:* same file, `visible`.

Answers:

- [ ] On a spike, `waive` takes an unvetted dependency only with the person's words in `.flow/said.txt`. The words show in the pull request and survive another machine. Without words it is refused, whoever wrote the answer. A leaked key is refused with or without words, and the refusal doesn't speak of a draft. On a feature nothing changes. *Verify:* same file, `spike`, and `run_manifest_triage_evals.py`.
- [ ] Answers in a pull request's text count only when the signed-in person opened it and nobody else is among its editors. Otherwise ship says so and asks again. *Verify:* `run_ship_evals.py`, `something_open`, and one read-only query against this repo.

What people see:

- [ ] An agent's notes always reach the pull request: above the fold when nothing is open and on a spike, inside it otherwise. The hand-off says how many it left out. *Verify:* `run_pr_body_evals.py` and `visible_spike`.
- [ ] With several questions, the picture comes before the list. With one, it stays below it. *Verify:* `run_pr_body_evals.py`.
- [ ] The second-reader question names every default pass that needs a reader. It says "N more" only when the names don't fit. *Verify:* `run_manifest_triage_evals.py`.
- [ ] The record's question is one plain sentence, and its raw checklist stays in the list. *Verify:* same file.
- [ ] Doctor warns, and doesn't fail, when `ship.py` crashes, and when a test plan isn't flow's and this machine has no `pr.json`. A contradiction still fails. *Verify:* `run_ship_evals.py`, `doctor`.

The leak check:

- [ ] It keeps out a company whose main domain is `bb`, `gl` or `ghe`; one named in an ssh alias beside a forge's name (`gh-acmepay`, `acmepay-github`); a colleague in any `…-by:` line anywhere in a message; and one whose name is in a script without capitals. *Verify:* `run_retro_question_evals.py`, each paired with a case that must pass.
- [ ] It refuses a link without `https://` and an absolute path outside the system folders, and lets flow's own through. *Verify:* same file.

Skills and docs:

- [ ] No command in ship's skill, `/flow:orchestrate` or `docs/workflow.md` has a place where an agent types a branch's name. *Verify:* `run_arg_safety_evals.py`, a lint over every shipped page, shown to fail on the old text.
- [ ] With the plugin folder unset, `/flow:verify-build` runs none of the three scripts a reviewed repo could bring, and says the check didn't run. *Verify:* `run_scratch_isolation_evals.py` runs its blocks with planted scripts.
- [ ] `/flow:prototype` and `/flow:spawn` get the path of `ask.json` from `ask.py`. *Verify:* same file, a link planted there.
- [ ] The "out of reach" paragraph is in the plugin's documentation skill, and the note about its absence is gone from the dev-side copy. *Verify:* `run_retro_question_evals.py`.
- [ ] `/flow:retro` takes a merged feature whose record is in a profile's folder off the "Waiting on you" list, and `/flow:orchestrate` says where finished items are when no history is kept. *Verify:* `run_retro_question_evals.py`; the `Next` line it writes is run through `ask.py waiting`.
- [ ] Every follow-up in the four entries has a line in the pull request's table and in the history entry: fixed, already done, or waiting and why. *Verify:* count them against the entries.
- [ ] Every eval is green by exit code here and in CI, and the pull request reports the net line change for plugin and evals. *Verify:* the sweep and the PR's checks.

### Assumptions

- **HIGH** · GitHub's update call takes `maintainer_can_modify` and answers with its value. Read in its REST reference on 2026-12-26. Ship asks after the pull request is open and warns on any answer but `true`, so an unexpected refusal costs one line.
- **HIGH** · `userContentEdits` lists everyone who edited a pull request's text. Queried on #211 and #188 on 2026-12-26: 11 and 2 edits, all by `byamron`.
- **HIGH** · `git remote get-url --push` works for a remote with only `pushurl`. Run with git 2.50.1.
- **MEDIUM** · Searching for a pull request for some seconds after an error finds most of them. If it flips: the warning still tells the person where to look.
- **MEDIUM** · Refusing absolute paths and links without a scheme costs few false refusals. If it flips: the same words can be said another way, and what flow's main already has passes. Measured on this repo's last merges before it ships.

### Risks

- `ship/**` and `sanitize_tokens.py` are sensitive. Each fix gets its own planted break: undo it, and the named check must go red.
- This PR is shipped by the installed ship (2bdc4ab), not by this branch's. The new one is proven by its evals.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

- 2026-12-26: `--base` stops taking a branch's name instead of gaining quotes. Quotes in a sentence are a habit each agent has to keep; a number can't hold a command. (FB-0108: fix the interface, not the call sites.)
- 2026-12-26: a new pull request still opens ready when nothing is open. Opening each one as a draft first would also close the "error, but it opened" gap, but some projects skip their checks on a draft, and some repos don't allow drafts at all.
- 2026-12-26: maintainers' access is asked for after the pull request is open, in a call of its own. Then a refusal can't stop the pull request from opening, whatever words GitHub uses for it.

## Open questions
