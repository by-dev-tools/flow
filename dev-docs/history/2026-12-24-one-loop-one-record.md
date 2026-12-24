# The loop fits on one page, and each feature keeps its own record

- **Date:** 2026-12-24
- **Branch:** `conductor/phase-2a-loop-feature-record-model-era-refresh`
- **Commit / PR:** [this commit]
- **SAFETY** (changes what stops an agent before it builds and ships)

**Closes:** Handoff / land-elimination (2026-08-24) — canonical plan §4.5
**Closes:** `plan.md` carries 38 Spec-walk blocks and the active one is chosen by position alone (from the FB-0078 ship run)
**Closes:** `/flow:land`'s coherence gate is skipped silently when `mktemp` fails (from the FB-0075 integration review)
**Closes:** `/flow:land` merge-event auto-trigger — close the forget-rate (FB-0063; the rung-2 of FLOW-1)
**Closes:** `/flow:land` positioning — "optional convenience" vs first-class loop step (#60 ux FOLLOW-UP)
**Closes:** Three CI evals grade the LIVE `plan.md` active block, so CI is coupled to whatever a PR writes there

## What was done

1. **`/flow:flow`, the loop on one page.** It says what each kind of request ends in, where to start, what a
   finished step leaves behind, and the only five things that stop the work. It is plain markdown, so an agent
   on another host can follow it from the file alone.
2. **A feature record per branch**, `<planPath without .md>/<branch>.md`: the plan, approvals in the person's
   words, a row per check, decisions, and what happens next. `record.py` finds it, checks it (from a file or
   from text) and lists what is in flight.
3. **Every skill that read the shared plan reads the record.** A lint fails on any other way of finding a plan.
4. **`/flow:land` is gone**, with the `planner` and `docs` agents. Nothing in the docs is waiting for a merge
   any more: each PR carries its own record, history entry and release note.
5. **Ship no longer waits for "ship it"** when a PR was asked for and the plan or prototype was approved.
6. **Ship writes and checks history, feedback and release notes where `resolve-doc-slot.sh` says**, including a
   folder outside the repo.
7. **One definition of ready.** Step 8 runs `record.py check --for merge`. The six-condition predicate in
   `ship-readiness.py` is removed: two of its conditions could never pass, so agents overruled it every time.
   Its CI half stays. An open taste question no longer stops the work: the recommended default is used, written
   down, and named at hand-over. When the record says "not ready", ship opens a draft that says why.
8. **Every plan review reads the same plan.** `extract_session.py --mode plan` finds the branch's record itself,
   so `/flow:review-brief` no longer reviews a different plan than `/flow:critique-plan` does.
9. **`/flow:audit-coverage` dates the plan by its last changed criterion.** A record is rewritten at every step, so
   the old date (last edit to the file) would have put every hunk before the plan and hidden what came after it.
10. **The record and `/flow:ship` follow a profile** (Phase 2b's page for repos where flow's files don't belong). The
   record goes in the page's folder, under the repo's address (`github.com/acme/app`). Ship commits only what the page allows and writes the PR its way. With neither a
   config nor a profile, both ask where docs go and write nothing. The "don't run ship here" warnings are gone.

## Why

Ben, 2026-12-24: "Flow should use the right parts for each task … It keeps going until it has something good or
hits a real blocker from a narrow set — not stopping for little things." The shared plan file was also the last
file two PRs always both edited, and `/flow:land` existed only to tidy it after the merge.

## Design decisions

- **The page states outcomes, not a procedure.** Models plan their own work; what they need from flow is the
  bar, the gates and the format others read.
- **A person's words are the only approval.** The record quotes them per revision, and a scope change needs new
  ones. "Continue" is not an approval; one of the live scenarios tests exactly that.
- **No evidence means `unknown`, and `unknown` never passes.** The agent that did the work can't certify it.
- **With nobody available to read the work fresh**, the agent keeps going if a person approved the plan, but
  opens a draft and asks for a reader. It doesn't call its own second look a review.

## Technical decisions

- `check` compares each row's commit with the working tree and ignores doc paths, so writing the record or the
  history entry doesn't make a review old, and changing code does.
- `## Approvals` sits above the plan, which lets `prototype-gate.py gate-execute` read a record unchanged.
- `record.py` runs `profile.py` when it sits beside it and never imports it, so the loop page and its script still work
  copied to another host. Passing `--docs-dir` from every caller would have been 17 places to remember it.
- Outside the repo there is no diff to read, so the doc gate counts an entry whose `**Branch:**` line names this
  branch.
- `planPath` keeps its name and default. It names the folder beside it, so no project has to change config.

## Tradeoffs discussed

- **One file per branch vs. a section per branch in one file.** Sections still collide when two branches add one
  at the same spot. `run_two_pr_evals.py` now plays that case as the known conflict.
- **Removing a finished roadmap item in its own PR vs. a `Closes` line.** Removal is tidier, but two neighbouring
  items finishing together conflict. Finished items stay in the roadmap until someone regrooms it.
- **Reading the old shared plan when there is no record vs. a warning.** Falling back would bring the shared file
  back for good. A project updating mid-feature gets one clear message and moves its plan.
- **What went with `/flow:land`:** a second chance to write a visual-history entry after the merge, and the
  after-the-fact warning that a PR merged while marked not ready. Ship and `/flow:doctor` still check the second
  before the merge.

## Lessons learned

- **The first live run failed two of four scenarios.** Both agents built the right thing and couldn't pass the
  merge gate, because my test prompt forbade starting another agent and the page didn't say what to do without a
  reader. The page now does. All four held on the second run, and a fifth, on a host that can't start another
  agent, ended as it should: a draft PR, the unread checks marked `unknown`, and one question asking for a reader.
  After each later change to the page, all five ran again and held, twice so far. That is evidence, not a guarantee. One sentence changed after the last
  run: where the record is when a profile names a docs folder. None of the five repos has a profile.
- **The scorer printed the failing condition and exited 0**, which read as success. It now prints `NOT MET` and
  exits 1.
- **The merge gate read only the first plan section**, so a second one nobody approved passed. The staff review found
  it; my own evals only broke one thing at a time inside a well-formed record. The same review found that ship asked
  the record and ignored the answer.
- **My fixes for those holes had holes too.** A second reader given only the fixes found that hiding comments also hid
  a failing row between two quoted markers, and that rewriting the manifest could drop another blocker's entry. Fixes
  to a gate need their own review, and tests that try to get a bad record through, not only good ones.
- **A third round found more, and patching each one was the mistake.** Every hole was the same shape: markdown has many
  ways to write a thing, and the check knew some of them. Now what opens a gate must match the page's layout exactly,
  and what should close one counts however it's written. That removed the comment and code-fence handling, which had
  caused most of the holes. The cost: a record with an extra section or a pasted code block is refused until it's
  moved, and the message names the line.
- **Ship would have refused its own screenshots.** It commits them after its reviews, and the record check counted
  them as new code, so those reviews looked out of date. Found while checking something else: this PR is flow's first
  with real frames. The check now knows the two folders ship writes them to, and still counts any other picture.
- **The security review found an open LOW assumption that passed** when it sat under bold text instead of a heading.
  The plan now needs the heading, and a LOW rating is refused anywhere in the plan. It also found a line that could
  stall the check for seconds, control characters printed to the terminal, and links a cloned branch could plant where
  flow reads and writes. All are refused now, each with a test.
- A real-history control in the coverage evals was wrong, not the new dating: #158's last commit fixed a bug without
  changing a criterion, which is exactly "added after the plan".
- `Path.is_file()` raises on an over-long name; `os.path.isfile` doesn't. An old eval's odd case caught it.

- **Putting the two phases together found three things neither saw alone.** A plan review refused a record kept outside
  the repo. Ship's doc gate didn't recognise the resolver's answer for a folder that doesn't exist yet. And the profile
  evals listed their tests by hand, so my new test was skipped while the file reported success. It now collects them.
- **Then a fresh reader found three more, all in repos covered by a profile.** A record committed to the branch was read
  instead of the page, so a branch could approve itself. Ship checked the record without the page's text, so every PR
  there opened as a draft. And two repos sharing a docs folder shared a record when their branches had the same name.
  My evals had tried each piece, but only one repo at a time and never a repo that wanted to cheat. A second reader then
  got past my first fixes: an odd remote address skipped the profile, and two hosts still shared a folder. So the rule is
  now simpler. With no config, a record in the repo is never read, and the folder is the repo's whole address.
- **The same reader found an older hole.** `.flow/` is an ordinary folder, so a branch can commit a link inside it, and
  every reviewer skill would write its diff through that link, over any file of yours. Two of the eleven places cleared
  the names they write. The other nine now clear every link first, and the test runs each skill's own lines.

### Follow-ups

- `walk_extract.py` still guards against several PRs' blocks in one plan file (`co_located`, `anchor_label`), which a
  record can't have. Remove it with its tests. Surfaces when: `skills/verify-build/lib/walk_extract.py`.
- Ship's doc gate reads the resolver's sentences with `sed`. A path-only mode in the resolver, and the gate as a
  script, would remove that. Surfaces when: `lib/resolve-doc-slot.sh`, `skills/ship/SKILL.md` § 5b.
- The `coverage` and `plan match` passes overlap (built without a criterion, criterion without a build). One pass could
  do both; the names are in the owner's spec, so that is Ben's to change. Surfaces when: `skills/flow/SKILL.md` § 4.
- `dev-docs/design-language.md` covers the HTML report but not the messages flow sends in chat, which now have two
  fixed shapes on the loop page. Surfaces when: `skills/flow/SKILL.md` § 6.
- `tools/coverage-recall/recall.py render pr159` refused once, finding no criteria, and then worked in 40 further
  renders. Cause unknown; the refusal now prints what it saw. Surfaces when: `tools/coverage-recall/**`.
- A new plan revision needs a new plan pass, but the row doesn't say which revision it covers, so `record.py check`
  can't tell. It needs a format decision. Surfaces when: `skills/flow/lib/record.py`.
- `tools/coverage-recall/recall.py render spike` renders a branch diff instead of the named file, on `main` too, so its
  score means nothing yet. Surfaces when: `tools/coverage-recall/**`.
- `docs/workflow.md` says a bare `${CLAUDE_PLUGIN_ROOT}` path in a fenced block fails. Claude Code fills it in when it
  loads the skill, as seen in this PR's own ship run. Correct the text and drop fallbacks that only guard against that.
  Surfaces when: `plugins/flow/docs/workflow.md`, `skills/*/SKILL.md`.
- `/flow:audit-coverage` treats evidence added under a ticked criterion as a changed criterion, which dates the plan
  later than it should. Surfaces when: `skills/audit-coverage/lib/change-inventory.py`.
- The HTML report still shows a verdict as a coloured dot alone in its contents list and headings, and six older dark-mode
  colours miss 4.5:1 (question numbers 3.10, footer 3.41, PASS 3.24, Unknown 3.38, the two grounding labels about 2.4).
  `design-language.md` says they pass; correct it with them. Surfaces when: `skills/verify-build/lib/render-report.py`.
- With docs outside the repo, the gate checks the history entry but not the release note, and says so.
- Ship and verify-build ask for the visual-significance verdict in five near-identical blocks. Phase 6.
- `prototype-gate.py` and `autoplan/lib/gate.py` still carry the old approval format next to the record's. Merge
  them. Surfaces when: `skills/prototype/lib/prototype-gate.py`, `skills/autoplan/lib/gate.py`.
- With the record outside the repo, `/flow:audit-coverage` can't date the plan from git, so it says its hunk checklist is
  unavailable and that the result is weaker. It could list the hunks without dates. Surfaces when:
  `skills/audit-coverage/lib/change-inventory.py`.
- With the record on a web page, the skills that read criteria from a file can't. The agent has to save the page's text and
  pass that file. Surfaces when: `skills/verify-build/SKILL.md`, `skills/audit-coverage/SKILL.md`.
- `lib/resolve-doc-slot.sh` runs `find` on the configured path, so a slot set to `-delete` would delete files if a
  folder has that name. Ship refuses such a value first; the resolver's other callers don't.
  Surfaces when: `lib/resolve-doc-slot.sh`.
- A repo's own `flow.config.json` wins over a matching profile, without a word (Phase 2b's rule). So a branch that adds one
  can move the record into the repo and bring its own approval. Flow could warn, or ignore a config that isn't on the
  default branch. Surfaces when: `lib/profile.py`, `skills/flow/lib/record.py`.
- `.flow-lessons/` has the same hole: committed as a link, it makes the lesson flush write outside the repo. Links deeper
  inside `.flow/`, such as in `assets/`, aren't cleared either. Surfaces when: `scripts/harvest_lesson.py`.
- Two hosts' ports are ignored, so `host:8443/acme/app` shares a docs folder with `host/acme/app`. Fine while ssh and https
  differ only by port. Surfaces when: `lib/profile.py`.
- `/flow:retro` could run `pr-coherence.py` on the PRs it closes out, which would bring back the warning lost with
  `/flow:land`. Surfaces when: `skills/retro/SKILL.md`.
- In the prototype-only live run the agent marked `design` as passed while naming only the empty state. The page
  should say "the states that apply", and ask for a reason for the rest. It should also ask for a link to the pushed file, so a picture opens on
  a phone. Not changed here, because the live runs are tied to the page's exact text. Surfaces when: `skills/flow/SKILL.md`.
