## 2026-12-26 — SAFETY: lesson harvest becomes one question at the retro

**Branch:** `conductor/phase-6a-harvest-retro` · **Feedback:** `dev-docs/feedback/2026-12-26-lessons-consolidate-instead-of-piling-up.md`, `dev-docs/feedback/FB-0148-self-reflection-must-stay-covered-replace-harvest-with-one-retro-question.md`

`SAFETY` because it rewrites `sanitize_tokens.py`, the check that keeps a private project out of a public pull request.

**What.** `/flow:retro` ends by asking "Anything about flow itself that should change?" A yes becomes one short pull request to flow through
`/flow:ship`, never merged. Lesson harvest, its queue, its scoring and its drain are gone, with the memory-corpus check, the
`exploration` rule-skill and doctor's Checks 1.5 and 2.8. Lessons now sharpen a rule that exists before they add one.

**Size.** The shipped plugin goes from 31,037 lines to 28,757 (2,280 fewer), and its evals from 31,666 to 31,613 (53 fewer). The program's target is 24,000,
so 4,757 are still to go.

**Why.** Harvest was heavy and mostly idle: five pull requests ever. Ben asked for something lighter in its place, not a plain deletion.

**Closes:** Step 4c.iv has no ephemerality predicate — it commits `.flow-lessons/` on every host (FB-0102, staff-review UX lens)
**Closes:** E2 — `log-disagreement` capture rate, unresolved (`research/2026-09-agents-md-vs-skills.md` §5.2, 2026-09-04)
**Closes:** Fire-rate×recency memory ranking — blocked on flow controlling injection order (2026-08-27)
**Closes:** Lesson-contribution rung 2 — auto-ready / auto-merge high-confidence contributions (FB-0059; deferred from v1.11.0)
**Closes:** Lesson-harvest prescan recall for *taste* signals — the highest-value lesson is the easiest to miss (push-further exploration, from the FB-0059 staff-review)

They close because what they describe is gone, not because it was fixed.

**What the leak check does now (SAFETY)**

- **Kept:** it refuses when it finds a name, a path, a link, an address or a design token, and it never says "clean" when it couldn't look.
- **Stronger:** it works out the names itself, from the project's remotes, folder, log and work email. Before, it read a list that harvest filled in, and
  an unreadable list was a warning that let the text pass. Now that stops everything, and so does having no name to look for.
- **New:** a commit's author needs an address flow's history already shows, or a GitHub noreply one. A person whose project sits under their own account can
  use that account's address.
- **New:** the clone gets a pre-push hook that reads branch names, authors, messages, file names and added lines in every new commit, so a name
  added and then removed is still caught. `pr-body.py` runs the same check on the title and text.
- **Looser in one place:** a link, path, flag or address in a commit or the PR's text passes when flow's main already holds it. Flow's own files are full of
  them, and refusing all of them would have blocked every pull request. The brief still allows none.
- **What it can't see:** meaning. A brief can describe a private product without naming it, so the person gets the brief with the link.

**Design decisions**

1. **The question comes with a recommendation** when the session showed something, so "yes" is enough. No answer is a no.
2. **A fresh agent builds the pull request from the brief alone.** `/flow:ship` reads the conversation for feedback, and that conversation is about
   the other project.
3. **The person's own git name is allowed**, because flow's history already shows it.

**Technical decisions**

- **A hook, not an instruction.** The agent can forget to run a check. Git can't forget the hook, and the clone sets its own hooks path, so one set
  for every repo can't replace it.
- **The hook runs a copy inside `.git`**, so the pull request can't edit the check that judges it.
- **`lib/arg_path.py` is new.** Four skills used one part of `arg_placeholders.py` at run time. The rest only checks flow's own files, so it moved to
  `evals/`. Doctor's Check 1.5 went with it.
- **`Surfaces when:` lost its rule-skill, not its search.** The `documentation` skill now has the one command.

**Tradeoffs**

- A project named with an ordinary word ("app") blocks every push until the person clears the word. That errs the safe way.
- No queue means a lesson nobody raises is lost. The queue kept them, and mostly nobody read them.
- Ten saved lessons in `.flow-lessons/`, three of them also in `dev-docs/contributions-rescue/`, are still in the repo. Ben decides about them, because a lesson
  is the person's to delete.

**Lessons learned**

- **The plan review found the check would have blocked every pull request**, on the person's own name and on github.com. Nothing had tried a clean push yet.
  The eval now sends one through.
- **`/simplify` found two leaks.** A repo called `live` or `source` was dropped from the list, because one filter for host names ran over every name. And the
  brief and the clone were checked by two commands that each took `--name`, so a name given to one could be missing from the other. Now the filter only
  sees hosts, and one command does both.
- **The review found four more**, each a rule that dropped a name without saying so: flow as a second remote made a private repo count as flow itself, any
  word of the person's git name cancelled a real name, text after a lone carriage return went unread, and people older than 5,000 commits were
  skipped. A list of names to keep out has to say what it leaves out.
- **A fix opened the next leak.** Reading `git remote -v` found the owner behind a shortened address, and lost the owner a rewrite hides. The next review round caught
  it. The list now takes both addresses: for a list of things to keep out, a second source is added, not swapped in.
  The round after that found a two-letter company dropped on `<company>.ghe.com`, by a rule the same fix had added to cut noise. Every rule that leaves
  something off the list needs a case where leaving it off would be wrong.
- **Breaking the check on purpose found a missing case.** Fifteen of sixteen breaks were caught. A new empty file, whose name appears nowhere but
  the diff's header, was not tested.

### Follow-ups

- **The fourth review round found small gaps in the list of names, left as they are.** Fixing them would have needed a fifth round, and `--name` covers each of them.
  Surfaces when: `plugins/flow/scripts/sanitize_tokens.py`.
  - A company whose main domain is `bb`, `gl` or `ghe` is left off, against the plan's own decision on two-letter names. Leave those out only when they are the whole host
    (`ghe` only in `ghe.com`).
  - A colleague is left off when their `Co-authored-by` line isn't in the last paragraph, when only `Reviewed-by` or `Signed-off-by` names them, or when their full name
    has no space, as in Chinese or Japanese.
  - An ssh alias such as `gh-acmepay` or `acmepay-github` hides the company, unless the repo's owner or the work email names it.
  - In the safe direction: `github-enterprise.acmepay.com` makes "enterprise" a name, and so does any two-letter shortcut other than `gh`, `gl` and `bb`.
  - No test yet for the `org`, `gitlab` and `bitbucket` aliases, `[bot]` authors, a colleague who only committed, and a tool's address in capitals.
- **`pr-body.py` removes the last `pr-body.md` before it renders, in every project.** Only a clone the retro made has a test for it. Surfaces when: `plugins/flow/evals/run_pr_body_evals.py`.
- **The template says "the plugin's four rule-skills"; there are three.** Surfaces when: `template/base/CLAUDE.md.template`.
- **The host rules guess in two places.** An unusual ending (`acmepay.design`) counts as a name, so a brief can't say "design" until the person allows it. And a two-letter
  company deep inside a host (`hp.eng.corp.net`) is taken for a region and left out; `--name` covers it. Surfaces when: `plugins/flow/scripts/sanitize_tokens.py`.
- **The PR's title is checked from `pr-body.py`'s input, and ship types it again for `gh`.** The retro passes the checked one
  for its own PRs. Ship should do so for every PR. Left because Phase 6b owns ship. Surfaces when: `plugins/flow/skills/ship/SKILL.md`, `plugins/flow/skills/ship/lib/pr-body.py`.
- **`audit-coverage` and `review-brief` still work out the argument-file name in shell**, beside `lib/arg_path.py`. Left because it was so before, and nothing
  here changed it. Surfaces when: `plugins/flow/lib/arg_path.py`.
- **Two kinds of leak the shapes don't know:** a link without `http(s)://`, and a path that starts anywhere unusual. Names inside either are still caught.
  Surfaces when: `plugins/flow/scripts/sanitize_tokens.py`.
- **Nobody has tried the way through a fork** (`gh repo fork --remote`, for someone who can't push to flow). The hook runs whatever the remote is, so this is about
  the pull request getting opened, not about a leak. Surfaces when: `plugins/flow/skills/retro/SKILL.md`.
- **Ship's Step 4a still says "Add new entries"**, and 4b still writes a memory entry per finding. Both should point at "Consolidate before you add". Left
  because Phase 6b owns the rest of ship. Surfaces when: `plugins/flow/skills/ship/SKILL.md`, `plugins/flow/skills/ship-spike/SKILL.md`.
- **`tools/rule-activation/` still asks about four rule-skills.** Its prompts match its recorded runs, so change both when it next runs. Surfaces when:
  `tools/rule-activation/`.
- **Smaller roadmap notes about harvest** sit inside larger items (the #119 drain list, `dismissed.json`, draft-and-park). Delete them at the next regroom.
  Surfaces when: `dev-docs/roadmap.md`.
