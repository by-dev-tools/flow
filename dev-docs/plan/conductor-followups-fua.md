# Follow-ups A: fixes left by Phases 3, 6a and 6b

Branch: conductor/followups-fua
Deliverable: a PR
Next: waiting for Ben: merge the pull request

## Approvals

- plan revision 1: "Merge 211, then work on the follow ups", Ben, 2026-12-26, passed on by the orchestrator in its brief for this branch.

- plan revision 2: "Fix the plugin-root bug in this PR, everywhere: gate, spawn, handoff, orchestrate, retro and doctor, as well as the three you have. In someone else's repo it can run a file that repo supplies, so it shouldn't wait for its own PR. For gate, touch only those command lines; I'm telling fub.", the orchestrator, 2026-12-26

- two more Done-means lines, marked "added in review" below: "Yes to both. On 2: when the list hits the 500 cap, say so ("read 500, there may be more"), so the old silent miss can't come back at a bigger number.", the orchestrator, 2026-12-26

With revision 2 it asked for one eval over every shipped skill, and for the PR body to name this as a SAFETY fix.

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The decision also names `/flow:gate`. It sends anything under `sensitivePaths` to a person, as it should, and `ship/**`, `verify-build/**` and `sanitize_tokens.py` are among them. Ben's words above are that person's answer, as they were for 6a and 6b.

The orchestrator made two decisions Ben passed on, on 2026-12-26. They are the orchestrator's, not Ben's:

- "A PR opened from a fork lets maintainers push to it again, as `gh pr create` did. Where GitHub refuses (for example an org-owned fork), ship warns and goes on; it never fails on this."
- "On a spike, a dependency nobody vetted can be taken as it is, but only in the person's own quoted words. The PR lists it. A leaked key still can't be taken."

## Plan (revision 2)

**Mode:** feature · **Surface:** non-visual

Goal. Clear the follow-ups that #208, #209, #210 and #211 left in their history entries. Each security or correctness one is fixed, with an eval that fails without the fix. Each other one is fixed, already done, or waits for a stated reason. The pull request carries the whole table.

**In**

1. **What ship reads back (`ship.py`).** A pull request GitHub opened while answering with an error is looked for again before ship gives up. A draft made when ship stops halfway is read back. A pull request moved to another base waits for GitHub to say whether it conflicts. Text below ours, and a profile's own text, are compared more strictly. An old picture doesn't pass for new code.
2. **Whose pull request, and where (`ship.py`).** A remote with only a push address counts. `GH_REPO` means the same repo in every call. "No open pull request" names the repos the open ones come from.
3. **No branch name is typed into a command.** `ship.py pr --base` takes the number of the pull request below, or `default`, and looks the name up. `/flow:orchestrate` reads all branches with one command that holds no name. `docs/workflow.md` uses numbers for stacks.
4. **The two decisions above.**
5. **Whose answers count.** Answers in a pull request's text count only when nobody else ever edited it.
6. **What the pull request and the hand-off show (`pr-body.py`, `manifest-triage.py`).** Notes are never dropped in silence. With several questions, the picture comes before the list.
7. **Doctor.** A crash or a text flow can't judge is a warning. Two stale mentions go.
8. **The leak check (`sanitize_tokens.py`).** A main domain of `bb`, `gl` or `ghe`; an ssh alias with a forge's name at either end; colleagues named in any `…-by:` line, or with a name in a script that has no capitals; links without `https://`; absolute paths.
9. **`/flow:verify-build` never runs a script from the repo under review.** `/flow:prototype` and `/flow:spawn` get the path of `ask.json` from `ask.py`, which clears a planted link.
10. **Docs and small ones.** The "out of reach" paragraph is mirrored. `/flow:retro` clears `Next` of a merged feature whose record sits in a profile's folder. `/flow:orchestrate` says where finished items are when no history is kept. The template says three rule-skills.
11. **Flow's own scripts run from the plugin's folder and nowhere else (SAFETY, revision 2).** Claude Code fills in `${CLAUDE_PLUGIN_ROOT}` in a skill's text and leaves `${CLAUDE_PLUGIN_ROOT:-plugins/flow}` alone, and the shell has no such variable. So commands in eight skills never found flow in anybody's project, and ran whatever that project kept at that path. Every default, every guard on the variable and every copy looked for in the repo goes. The PR's "which copy ran" row stops guessing from the variable.
12. **Evals** for the gaps the entries name: `create` losing the pull request's ID or `--hostname`; the ssh aliases, `[bot]` authors, a colleague who only committed, a tool's address in capitals.

**Out**

- `plugins/flow/skills/flow/`, `skills/review/`, `skills/review-brief/`, `skills/gate/`: `[w:fub]` owns them, and since 2026-12-26 also `NEXT_MOVE`, `as_ask` and `unread_ask` in `manifest-triage.py` and `own_ask` in `pr-body.py`. Three `ask.py` items, one `review.py` item, the second-reader names and the record's question go to that worker, the last two as a patch. In `gate` only the plugin-root command lines change here, and in `review.py` one line of `entries()`, the same as in that worker's pull request ("Yes. Copy fub's line and its test exactly", the orchestrator, 2026-12-26).
- Bigger pieces with a phase of their own: the five files over their size, deleting `/flow:handoff`, renaming the two libraries.
- Roadmap edits. They wait for the regroom, as the documentation rules say.

### Done means

Ship, on GitHub:

- [x] When GitHub opens a pull request, answers with an error and lists it only later, ship finds it and makes it a draft. If it never shows up, ship says one may be open and where to look. A plain refusal isn't waited on. *Verify:* `run_ship_evals.py`, `just_opened`.
- [x] When ship stops halfway and GitHub says yes to making a draft but doesn't, ship says the pull request is still marked ready. *Verify:* same file, `stale`.
- [x] `create` can't lose the pull request's ID or `--hostname` unseen. *Verify:* same file: `just_opened` also with the project-board error, and a stand-in that refuses an API call without the right host.
- [x] A new pull request from a fork lets maintainers push to it. If GitHub refuses or doesn't do it, ship warns and the run still succeeds. One from the project's own repo isn't touched. *Verify:* same file, `forks`.
- [x] `--base` takes an open pull request's number, or `default`. A branch's name, a closed pull request, or one from a fork is refused with the reason, and nothing is written: one that is ready stays ready. *Verify:* same file, `stacked_and_plain`.
- [x] While GitHub hasn't worked out whether a pull request can merge, ship looks again. If it never says, that is "couldn't tell" and a draft. *Verify:* same file, `not_green`.
- [x] A remote with only `pushurl` works. *Verify:* same file, `whose_it_is`.
- [x] With `GH_REPO` set, ship opens the pull request in the repo it looked in, and asks that repo whether a picture can be shown. *Verify also:* `run_pr_body_evals.py`. *Verify:* same file.
- [x] When the only open pull requests for this branch's name come from other repos, `start`, `ci`, `handoff` and `coherent` name those repos and the setting that claims one. *Verify:* same file.
- [x] A profile's own text that got shorter isn't taken as sent when GitHub kept the old one. `__safe__ to merge`, and a heading with up to three spaces in front, are refused below ours. *Verify:* same file, `added_below` and `stacked_and_plain`.
- [x] On a visible change, a picture committed before the screen's code last changed doesn't count. A new one under a new name does. A spike goes on without one, and its opening lines say there is no picture of the screen as it is now. *Verify:* same file, `visible`.

Answers:

- [x] On a spike, `waive` takes an unvetted dependency only with the person's words in `.flow/said.txt`. The words show in the pull request and survive another machine. Without words it is refused, whoever wrote the answer. A leaked key is refused with or without words, and the refusal doesn't speak of a draft. A finding that names a key and a dependency is a key. Words are read once, so they never answer for a second item. On a feature nothing changes. *Verify:* same file, `spike`, `run_manifest_triage_evals.py`, and `run_review_evals.py` for the key beside a dependency.
- [x] Answers in a pull request's text count only when the signed-in person opened it and nobody else is among its editors. An editor GitHub can't name, or more edits than one page shows, counts as somebody else. Otherwise ship says so and asks again. *Verify:* `run_ship_evals.py`, `something_open`, with a second editor, an unnamed one and a second page.

What people see:

- [x] An agent's notes always reach the pull request: above the fold when nothing is open and on a spike, inside it otherwise. The hand-off says how many it left out. *Verify:* `run_pr_body_evals.py` and `visible_spike`.
- [x] With several questions, the picture comes before the list. With one, it stays below it. *Verify:* `run_pr_body_evals.py`.
- [x] Doctor warns, and doesn't fail, when `ship.py` crashes, and when a test plan isn't flow's and this machine has no `pr.json`. A contradiction still fails. *Verify:* `run_ship_evals.py`, `doctor`.

The leak check:

- [x] It keeps out a company whose main domain is `bb`, `gl` or `ghe`; one named in an ssh alias beside a forge's name (`gh-acmepay`, `acmepay-github`); a colleague in any `…-by:` line anywhere in a message; and one whose name is in a script without capitals. *Verify:* `run_retro_question_evals.py`, each paired with a case that must pass.
- [x] `enterprise` in front of a company's domain (`github.enterprise.acmepay.com`) isn't a name, and as the main domain (`enterprise.com`) it still is. *(added in review)* *Verify:* same file.
- [x] It refuses a link without `https://` and an absolute path outside the system folders, and lets flow's own through. *Verify:* same file.

Skills and docs:

- [x] No command in ship's skill, `/flow:orchestrate` or `docs/workflow.md` has a place where an agent types a branch's name. (`gh stack init` and `gh stack add` take a new name the agent makes up itself.) *Verify:* `run_arg_safety_evals.py`, a lint over every shipped page, shown to fail on the old text.
- [x] No shipped page gives `CLAUDE_PLUGIN_ROOT` a default or a guard, or names a flow script by a path in the repo. The skills still call each script they called, at `${CLAUDE_PLUGIN_ROOT}/...`, and each one exists. *Verify:* `run_plugin_desc_evals.py`, one search over every skill, agent and doc, and a pinned list of calls.
- [x] `/flow:orchestrate` and `/flow:spawn` read up to 500 open pull requests, and say there may be more when they reach that. *(added in review)* *Verify:* `run_ping_label_evals.py` runs both commands with 0, 499, 500 and 900 open.
- [x] No snippet a skill runs picks up a Python module from the repo it runs in. *Verify:* `run_plugin_desc_evals.py`, shown to fail on `python3 -c` without `-I`.
- [x] The PR's row about helper scripts names the copy that ran, without the variable. It says so when it can't tell. *Verify:* `run_plugin_provenance_evals.py`, run from an installed copy and from a checkout.
- [x] With the plugin folder missing, `/flow:verify-build` runs none of the three scripts a reviewed repo could bring, and says the check didn't run. *Verify:* `run_scratch_isolation_evals.py` runs its blocks with planted scripts.
- [x] `/flow:prototype` and `/flow:spawn` get the path of `ask.json` from `ask.py`. *Verify:* same file, a link planted there.
- [x] The "out of reach" paragraph is in the plugin's documentation skill, and the note about its absence is gone from the dev-side copy. *Verify:* `run_retro_question_evals.py`.
- [x] `/flow:retro` takes a merged feature whose record is in a profile's folder off the "Waiting on you" list, and `/flow:orchestrate` says where finished items are when no history is kept. *Verify:* `run_retro_question_evals.py`; the `Next` line it writes is run through `ask.py waiting`.
- [x] Every follow-up in the four entries has a line in the pull request's table and in the history entry: fixed, already done, or waiting and why. *Verify:* count them against the entries.
- [ ] Every eval is green by exit code here and in CI, and the pull request reports the net line change for plugin and evals. *Verify:* the sweep and the PR's checks.

### Assumptions

- **HIGH** · GitHub's update call takes `maintainer_can_modify` and answers with its value. Read in its REST reference on 2026-12-26. Ship asks after the pull request is open and warns on any answer but `true`, so an unexpected refusal costs one line.
- **HIGH** · `userContentEdits` lists everyone who edited a pull request's text. Queried on 2026-12-26 with every edit read. Known positives in public repos show a second person (cli/cli #15223), a bot (cli/cli #15294) and a bot's user account (rust-lang/rust #168052). On this repo's #211 all 11 edits are `byamron`'s. An editor GitHub can't name, or more than 100 edits, counts as somebody else.
- **HIGH** · `git remote get-url --push` works for a remote with only `pushurl`. Run with git 2.50.1.
- **HIGH** · Claude Code fills in only the exact `${CLAUDE_PLUGIN_ROOT}`. Run on 2026-12-26 with a throwaway plugin: the exact form became the plugin's path, `${CLAUDE_PLUGIN_ROOT:-}` and `${CLAUDE_PLUGIN_ROOT:-plugins/flow}` stayed as written. Its plugin reference says the Bash tool has no such variable.
- **MEDIUM** · Searching for a pull request for some seconds after an error finds most of them. If it flips: the warning still tells the person where to look.
- **MEDIUM** · Refusing absolute paths and links without a scheme costs few false refusals. If it flips: the same words can be said another way, and what flow's main already has passes. Measured on this repo's last merges before it ships.

### Risks

- `ship/**` and `sanitize_tokens.py` are sensitive. Each fix gets its own planted break: undo it, and the named check must go red.
- This PR is shipped by the installed ship (2bdc4ab), not by this branch's. The new one is proven by its evals.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | d005a32 | two readers who didn't write it, in the rows below; they read revision 1. Item 11 came later, as the orchestrator's instruction |
| plan | plan critic | pass | d005a32 | `/flow:critique-plan`: approved (revision 1) |
| plan | auditor | pass | d005a32 | `/flow:audit-plan`: 1 unverified assumption, 1 recall; both folded in (revision 1) |
| build | tests | not needed | 529b0fe | flow.config.json has no preflightCmd. All 49 eval files run on this commit, green by exit code |
| verify | behavior | not needed | 529b0fe | platform is library, so there is nothing to run |
| review | correctness | pass | 529b0fe | 4 rounds; the last: a fresh reader, 7 of 7 files: 7 smaller findings |
| review | security | pass | 529b0fe | 4 rounds; the last: a fresh reader, 7 of 7 files: 1 smaller finding |
| review | coverage | pass | 529b0fe | 4 rounds; the last: a fresh reader, 36 of 36 files: nothing found |
| review | plan match | pass | 529b0fe | 4 rounds; the last: a fresh reader, 36 of 36 files: 2 smaller findings |
| review | accessibility | not needed | 529b0fe | no file with an accessibility surface changed |
| review | design | not needed | 529b0fe | no UI/asset files in the diff: not visually significant |

## Decisions

- 2026-12-27: "A finding that names a key and a dependency is a key" has one exception today. A reader who breaks the format and writes both after one `needs:` marker, dependency first, gets a dependency. `[w:fub]` owns that file and has been told.
- 2026-12-27: round 4 found only nits, so they are follow-ups in the history entry. Fixing them would change code that has just been read, and the orchestrator wants to be asked before another round.
- 2026-12-26: `docs/workflow.md` also carries three sentences about the LOW gate in `[w:fub]`'s words, to match its change. The orchestrator approved that change and asked for the wording exactly as sent.
- 2026-12-26: a refused `--base` leaves the pull request as it was. Everything else that fails still makes it a draft: what it says may then be about older code, and a mistyped number says nothing about the code. If newer code was pushed meanwhile, the pull request was out of date before the command too, and the next run of ship takes that up.
- 2026-12-26: the check "is this repo flow's own?" goes together with the plain defaults. It read a `plugin.json` that any repo can bring, and it only ever ran when the plugin's folder was missing, where a clear message is better. (Same choice as FB-0142: remove the default, don't add a second arm.)
- 2026-12-26: `--base` stops taking a branch's name instead of gaining quotes. Quotes in a sentence are a habit each agent has to keep; a number can't hold a command. (FB-0108: fix the interface, not the call sites.)
- 2026-12-26: a new pull request still opens ready when nothing is open. Opening each one as a draft first would also close the "error, but it opened" gap, but some projects skip their checks on a draft, and some repos don't allow drafts at all.
- 2026-12-26: maintainers' access is asked for after the pull request is open, in a call of its own. Then a refusal can't stop the pull request from opening, whatever words GitHub uses for it.

## Open questions
