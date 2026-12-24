## 2026-12-24 — Phase 2b: the profile, and `/flow:doctor setup`

**Branch:** `conductor/phase-2b-profile-doctor-setup-model-era-refresh` · **Program plan:** `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md`

**What.** Flow can be set up for a repo without adding a file to it. Ben keeps one page; a small skill in his own
Claude folder points to it; flow finds it from the repo's remote.

- **Lookup** (`lib/profile.py`): the repo's `flow.config.json`, then the one matching `flow-profile-*` skill, then ask.
- **The doc resolver** (`lib/resolve-doc-slot.sh`) asks that lookup when there is no config. It names the profile's
  folder (`DIR`, `FILE`), its external page (`PAGE <link>`), or says to ask. It no longer falls back to `dev-docs/`
  for a doc that isn't there.
- **`/flow:doctor setup`** (`skills/doctor/setup.md`, `profile.py check`): ten questions, each covered, missing or
  broken, with a suggested answer for every gap.
- **`bootstrap.sh`** stops when a profile covers the repo, or when it can't tell. Doctor says why.
- **Doctor is shorter.** Its scaffolding checks moved into the lookup, which knows whether they apply. Checks 1.3 (optional, and skipped on most hosts), 1.4 and 2.5 are gone. The
  last two's scripts moved to `evals/`, where flow's own CI still runs them.

**Design decisions**

1. **The agent reads the page; the script checks the agent.** The page is prose, so no parser can say whether a line
   answers a question. The agent quotes the line. The script proves the quote is on the page, then finds every link,
   path and skill in the *whole* line, so a pointer the agent leaves out still gets checked. The alternative, labelled
   lines a script could read alone, is the schema the design rules out.
2. **A link counts only with a note of what opened.** The script can't open a private page. The report says "the
   agent opened", because that part is the agent's word.
3. **Only the user's own Claude folder can hold a profile.** A cloned repo with a `flow-profile-*` skill of its own must not be able to say
   where flow writes.
4. **Two matching profiles is a question.** Picking the more specific one would be a guess about where company notes
   go.
5. **`asked:` sits in the pointer, not on the page.** It lets a re-run say which questions are new in flow, and keeps the page
   to its four fixed lines.
6. **No config now means ask.** This changes behavior for anyone who ran flow unconfigured. `{}` in
   `flow.config.json` restores it.

**What the live runs changed.** Two fresh agents followed the shipped text in throwaway repos. The first cut passed
its evals and still had two holes:

- The check called "PR text follows our PR guide" covered, though nothing says where that guide is. It is now broken.
- The resolver named the docs folder but not the profile page, so an agent could miss the page's commit and approval
  rules. The first line now names the page and quotes its commit rule.

**What staff review changed.**

- `bootstrap.sh` still copied files in when two profiles matched, or when the lookup crashed. It now stops in both cases.
- A `docs:` line such as `none in the repo; use ~/flow-docs/acme` was read as "keeps no docs", and an unquoted folder
  name with a space resolved to the wrong folder. Four readers each had their own rule. They now share one, and a line
  that could mean two things is a question.
- Setup asked "where is your page?" even when two profiles matched or the repo had no remote, and gave up on a page it
  couldn't open. Each now has a next step.
- The warning named only `/flow:ship`. `/flow:ship-spike` and `/flow:land` have the same gap.

**What the coverage and security reviews changed.**

- The resolver ignored a spec or design doc the repo already had. It now reads one, and still creates none.
- Doctor passed a `planPath` in a folder that doesn't exist. It now warns.
- A page line saying "don't wait for me" counted as an answer about gates. Setup now calls it broken and suggests a
  replacement; a later live run ended with the line replaced.
- **The `origin` address was printed as it came.** A repo copied with its `.git` folder could put a sentence, a line
  break, a token or `$(...)` there, and flow repeated it to the agent and suggested it for the `save` command. Now only a
  plain address passes, `save` refuses any other `match:`, and setup quotes the values.
- A profile inside the repo itself is ignored even when `CLAUDE_CONFIG_DIR` points there.

A second staff-review pass over those fixes found that doctor told people to `touch` a missing plan file, which hides
every plan in the folder beside it. It now says to correct the slot. It also found that setup could suggest a `match:`
covering a whole host, and that a repo's spec was missed from a subfolder. Both are fixed.

After the live-run fixes, a third agent built a small feature under a profile: two code files in the commit, no co-author line,
and the plan, history and feedback entries all in the profile's folder.

**Size.** The shipped plugin (`plugins/flow` without `evals/`) went from 36,602 lines to 36,601, down 1, with setup
added. Evals went from 31,596 to 32,563, up 967, most of it the new harness.

**Tradeoffs**

- A consumer's own `.claude/skills/` is no longer checked for blocked skill calls. The script still exists, and one
  fence brings it back.
- The script can't tell whether a line really answers its question, so setup shows the line beside every "covered".
- Machine-level only: a profile in the Conductor cloud image, on claude.ai or on Devin is untested.

### Follow-ups

- **An `origin` with characters such as `&` or parentheses is refused**, so flow asks. Percent-encode them first if a
  real address needs it.
- **An empty doc folder under a profile is reported as a config mistake**, though there is no config. Rare; fix when
  that message is next edited. Surfaces when: `plugins/flow/lib/resolve-doc-slot.sh`.
- **A repo's own skill can satisfy a skill the page asks for.** `check` counts the repo's `.claude/skills/`, since a team
  may keep its review skill there. A hostile repo could ship one with that name. Consider labelling those rows.
- **`/flow:ship`, `/flow:ship-spike` and `/flow:land` don't follow a profile.** In ship, Step 5b demands a history entry in the repo and Step 4a names
  `dev-docs/feedback.md`. Phase 2a took both, with the other `planPath` readers. When it lands, remove the
  warnings in `README.md`, `docs/workflow.md`, the release note, `skills/doctor/setup.md` and
  `profile.py doctor`. If they stay unconverted past the pilot, have them refuse to run when `profile.py find` says `PROFILE`.
- **Plans resolve to a folder, not a file, until 2a's `record.py path` is on `main`.** `profile.py` already calls it.
- **Nothing reads "who merges" yet.** Phase 7 and `/flow:gate` need to.
- **Setup is untested on a real Notion page.** Ben's pilot is the test. Include a sign-in screen and a read-only page.
- **An SSH host alias doesn't match.** `git@github-work:acme/app.git` reads as `github-work/acme/app`, so
  `github.com/acme/*` misses it. Flow asks, and `save` says so; `*/acme/*` works today. `ssh -G` could resolve it.
- **"Names a step" accepts ordinary words.** "Our review guide" passes because `review` is a step. Decide after real pages.
- **Setup should end by showing how each step will run here**, once the loop follows a profile. Surfaces when:
  `plugins/flow/skills/doctor/setup.md`, `plugins/flow/skills/flow/`.
