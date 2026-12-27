## 2026-12-26 — SAFETY: flow runs only its own scripts, and the follow-ups from #208 to #211

**Branch:** `conductor/followups-fua` · **Record:** `dev-docs/plan/conductor-followups-fua.md`

`SAFETY` because it changes where flow's scripts are run from, what counts as the person's answer, what ship does when GitHub fails halfway, and the check
that keeps a private project out of a public pull request.

**What.** Every security or correctness follow-up in the history entries of #208, #209, #210 and #211 is fixed, each with a check that goes red without the fix.
Every other one is fixed, already done, or waits for a stated reason. The table is at the end.

**Why.** Ben, 2026-12-26: "Merge 211, then work on the follow ups".

**Flow's scripts run from the plugin's folder and nowhere else (SAFETY)**

- **The bug.** Claude Code writes the plugin's folder into a skill's text where it says exactly `${CLAUDE_PLUGIN_ROOT}`. It leaves
  `${CLAUDE_PLUGIN_ROOT:-plugins/flow}` alone, and the shell has no such variable. So 21 commands in gate, spawn, handoff, orchestrate, prototype and doctor looked for
  `plugins/flow/...` in the project they ran in, every time. Five more in retro and three in verify-build did the same behind a guard that was always false.
  In somebody else's repo they failed, or ran whatever that repo kept there.
- **How it was found.** A first fix for verify-build kept the guard `[ -n "${CLAUDE_PLUGIN_ROOT:-}" ]`, which this repo had called the correct form. A throwaway
  plugin showed the guard is never true in a command Claude runs. That fix would have stopped every verify-build run, and the evals would have stayed green,
  because they set the variable in the environment, which Claude Code doesn't do.
- **The fix.** The exact form everywhere, and a plain test that the file is there. The second-chance copies in the repo are gone too, including the ones behind
  "is this flow's own checkout?", since any repo can bring a `plugin.json` that says so.
- **What pins it.** One search over every shipped skill, agent and doc, paired with the list of scripts each skill must still call.
- **Snippets too.** `/flow:orchestrate` piped into `python3 -c`, which loads a `json.py` the repo brings before Python's own. It runs with `-I` now, and the same
  search refuses the open form in every skill and script.
- **The PR's "which copy ran" row** worked from the same wrong idea and said "your working tree" when the installed copy had run. The script now looks at where
  it is itself.

**The orchestrator's two decisions**

1. "A PR opened from a fork lets maintainers push to it again, as `gh pr create` did. Where GitHub refuses (for example an org-owned fork), ship warns and goes on; it never fails on this."
2. "On a spike, a dependency nobody vetted can be taken as it is, but only in the person's own quoted words. The PR lists it. A leaked key still can't be taken."

**Two things the review found undeclared,** approved by the orchestrator: "Yes to both. On 2: when the list hits the 500 cap, say so ("read 500, there may be more"),
so the old silent miss can't come back at a bigger number." The first is that `enterprise` counts as a name only as a company's own domain. The second is that
`/flow:orchestrate` and `/flow:spawn` read 500 open pull requests, not 60.

**Also here, for the pull request beside this one:** three sentences in `docs/workflow.md` say that work the agent does can settle a LOW assumption. The rule itself
changes in `[w:fub]`'s pull request; the orchestrator approved it and asked for the wording here.

**Technical decisions**

- **A refused `--base` leaves the pull request as it was.** Any other failure makes it a draft, because what it says may be about older code. A mistyped number
  says nothing about the code.
- **A finding that names a leaked key and a dependency is a key.** Letting a spike take a dependency made it matter which one `review.py` picks: it took the first
  it read, so a key quoted beside `needs: dep vetting` could have been taken too. That is one line in `review.py`, the same line as in `[w:fub]`'s pull request, which owns
  the file. A first try blocked it in ship and did nothing, because `review.py` takes the words out before ship sees them; its eval passed on text made by hand.
- **The person's words about a dependency are read once and deleted,** also when `waive` then fails. Writing them again is cheap; letting them answer for another
  dependency isn't.

- **`--base` takes a number, not a name.** A branch's name can hold a command. Quotes in a sentence are a habit every agent has to keep; a number can't hold one.
- **A pull request still opens ready when nothing is open.** Opening each one as a draft first would also close the "error, but it opened" gap. Some projects skip
  their checks on a draft, and some repos don't allow drafts.
- **Maintainers' access is asked for after the pull request is open,** in a call of its own, so a refusal can't stop it from opening.
- **Answers in a pull request's text count only when nobody else edited it.** GitHub lists the editors. One it can't name, or more than fit a page, counts as
  somebody else.

**Tradeoffs**

- A bot that edits the pull request's text makes ship ask again about what was accepted, on a machine that doesn't remember the answer.
- When GitHub answers with an error, ship may look for up to 17 seconds before it stops. A plain refusal isn't waited on.
- The leak check refuses more: paths and links without `https://` that flow's main doesn't already hold. On this repo's last 12 merges that was 0 to 10 new
  refusals for a large merge, nearly all of them real links.
- Taking the same picture again needs a new file name, because to git an unchanged file is an old one.

**Lessons learned**

- **A check that sets up something the real host doesn't is a check of the wrong thing.** Evals that exported `CLAUDE_PLUGIN_ROOT` had kept this bug green. The new
  ones fill it into the text, as Claude Code does, and unset the variable.

**What became of each follow-up**

| From | Follow-up | Now |
|---|---|---|
| #211 | A pull request opened despite an error stays ready | Fixed. Ship looks again, makes it a draft, or says where to look |
| #211 | Making a draft isn't read back | Fixed |
| #211 | Branch names typed into commands (`/flow:orchestrate`, `--base` in ship and `docs/workflow.md`) | Fixed. `--base` takes a number; orchestrate types no name |
| #211 | A remote with only `pushurl` stops ship | Fixed |
| #211 | No eval when `create` loses the ID, or `--hostname` | Evals added |
| #211 | Maintainers can't push to a pull request from a fork | Fixed, as the orchestrator decided |
| #211 | A fork pushed without `-u` gets "no open pull request" | Fixed. It names the repos the open ones come from |
| #211 | With `GH_REPO`, ship looks in one repo and opens in another | Fixed |
| #211 | Tools that watch `gh pr create` don't see ship open one | Waits: it is for the tool to change. Conductor's command line doesn't say whether it linked this one (#214) |
| #211 | Gaps in how ship reads its text back | Fixed |
| #211 | On a spike, an unvetted dependency can't be taken | Fixed, as the orchestrator decided |
| #211 | A visible spike's reason isn't shown; the third note is dropped | Fixed |
| #211 | Doctor says `[FAIL]` when `ship.py` crashes | Fixed. It warns |
| #211 | A finding that quotes `needs:` is filed under it | With `[w:fub]`, who owns `review.py` |
| #211 | `/flow:verify-build` can run scripts from the reviewed repo | Fixed, and in every other skill |
| #211 | An old picture passes with a new walkthrough | Fixed where docs live in the repo. Under a profile it waits: nothing there dates a picture |
| #211 | Roadmap: draft-routing for `/flow:ship-spike` | Obsolete. Spikes go through `/flow:ship` |
| #211 | `UNKNOWN` merge state counts as no conflict | Fixed |
| #211 | Doctor calls a profile's own test plan a contradiction | Fixed. It warns |
| #211 | Two libraries need better names | Waits: it changes no behaviour and touches `[w:fub]`'s files |
| #211 | An answer isn't seen on a second machine with its own record | Waits: the person is asked again, never skipped |
| #211 | Five files over their size | The next phase's |
| #209 | A company called `bb`, `gl` or `ghe` is left off | Fixed, and `enterprise` |
| #209 | Colleagues in other lines, or with a name without a space | Fixed |
| #209 | An ssh alias hides the company | Fixed |
| #209 | "enterprise", and other two-letter shortcuts, count as names | "enterprise" fixed. The rest stay: they only refuse too much |
| #209 | Missing tests for aliases, bots, committers, capitals | Added |
| #209 | `pr-body.py` removes the last `pr-body.md` | Obsolete. #211 removed that code |
| #209 | The template says four rule-skills | Fixed |
| #209 | Two places where the host rules guess | Waits: no list settles it, and `--name` covers it |
| #209 | The title is typed again for `gh` | Done in #211 |
| #209 | Two skills work out the argument file in shell | Waits: an eval compares both ways, and one file is `[w:fub]`'s |
| #209 | Links without a scheme, unusual paths | Fixed |
| #209 | `gh repo fork --remote` was never tried | Waits: needs an account that can't push to flow |
| #209 | Ship's steps 4a and 4b | Done in #211 |
| #209 | `tools/rule-activation/` asks about four rule-skills | Waits for its next run, which has to change both sides |
| #209 | Harvest notes in the roadmap | Waits for the next regroom |
| #210 | Mirror the "out of reach" paragraph | Fixed |
| #210 | Two roadmap triggers fired | Wait: both need a yes from Ben |
| #208 | Delete `/flow:handoff`, shrink two libraries | Waits for the size phase |
| #208 | A merged feature stays on the list under a profile's folder | Fixed in `/flow:retro` |
| #208 | Doctor's two stale mentions | Fixed |
| #208 | `ask.py`: the picture message without a setup; a work note on the list | With `[w:fub]` |
| #208 | The second-reader question folds names that fit | With `[w:fub]`, as a patch |
| #208 | `8d6ae12` refuses more than it says | Nothing to do. It only set the record straight |
| #208 | The picture falls below the first screen | Fixed |
| #208 | The record's question shows its raw checklist | With `[w:fub]`, as a patch |
| #208 | "Merge anyway" isn't remembered | Waits: it asks again, which is the safe direction |
| #208 | Notes are left out without a word | Fixed |
| #208 | An editor can add a "waived by you" line | Fixed. Edited by somebody else means asking again |
| #208 | A planted link at `.flow/ask.json` | Fixed in `/flow:prototype` and `/flow:spawn` |
| #208 | Finished items when no history is kept | Fixed |
| #208 | Notes on deleted scripts in the roadmap | Waits for the next regroom |

**Closes:** Apply PR U draft-routing to `/flow:ship-spike` (post-PR-U)
**Closes:** The other four forked skills cannot reach their helpers from an installed plugin (FB-0142)
**Closes:** The cwd-relative arm is ~38 call sites, and 19 of them are UNGATED (security)
**Closes:** One shared resolver for plugin libs, so a cwd-relative fallback is unrepresentable (v1.53.0, security-review)

The first closes because spikes ship through `/flow:ship` since #211. The next closes because the premise was wrong: those four use the exact form, which
Claude Code fills in. FB-0142 saw the variable "unset" in one skill and "set" in another because one used a guarded form and the other the exact one. The eval that
listed the four as known broken is gone. The last two close because no such call is left, and the search keeps it so.

### Follow-ups

- **The leak check still misses some spellings.** An alias like `acmepay_gh_work` or `work_github_acmepay`; two people as "Haddad, Omar <…>, Moss, Lena <…>" or with a slash; a
  path in bold or glued to a flag (`-I/opt/acme`). `--name` covers a company or a person until then. Surfaces when: plugins/flow/scripts/sanitize_tokens.py
- **It also refuses too much in one place.** "Signed-off-by: Dana Fox on behalf of the team" or a tool named beside a person makes those words a name. `--allow` lets them
  through. Surfaces when: plugins/flow/scripts/sanitize_tokens.py
- **On a visible spike, a `picture` in `pr.json` that is plain text ends in a traceback** instead of a sentence. Nothing is published. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **The "which copy ran" row can point at "the one named above" when none is named.** It says UNKNOWN, which is right. Surfaces when: plugins/flow/skills/ship/lib/plugin-provenance.py
- **The search for loose Python snippets knows the common forms only.** `x | python3 2>/dev/null` gets past it. No shipped page has one. Surfaces when: plugins/flow/evals/run_plugin_desc_evals.py
- **The overlap check in `/flow:spawn` stops at 100 open pull requests.** It says so and doesn't guess. It reads every file of each one, so a higher limit costs a call per pull
  request. Surfaces when: plugins/flow/skills/spawn/lib/admission.py
- **A reader who writes two needs after one marker** ("needs: dep vetting and secret rotation") still gets the first. `[w:fub]` owns that file and has been told. Surfaces
  when: plugins/flow/skills/review/lib/review.py
- **An old picture still passes under a profile that keeps docs outside the repo.** Ship dates a picture by its commit, and there is none there. It needs another way to
  tell. Surfaces when: plugins/flow/skills/ship/lib/ship.py
- **The two ship libraries keep their old names.** Renaming them changes no behaviour and touches files another worker owns. Surfaces when: plugins/flow/skills/ship/lib/manifest-triage.py
- **Ship and the record each show a raw list for an unfinished record** in two places. One plain list needs `record.py` to return data. Surfaces when: plugins/flow/skills/flow/lib/record.py
- **A leftover from the leak check:** `gh repo fork --remote`, for a person who can't push to flow, was never tried. It needs an account without that right. Surfaces when: plugins/flow/skills/retro/SKILL.md
- **The leak check still guesses at some hosts,** such as `acmepay.design` or `hp.eng.corp.net`. No list settles it, and `--name` covers it. Surfaces when: plugins/flow/scripts/sanitize_tokens.py
- **`tools/rule-activation/` still names four rule-skills.** Its next run has to change it anyway. Surfaces when: tools/rule-activation/
