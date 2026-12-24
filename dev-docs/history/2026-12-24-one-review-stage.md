# Each concern is reviewed once, as early as it can be seen (Phase 5)

- **Date:** 2026-12-24
- **Branch:** `conductor/phase-5-review-placement`
- **Commit / PR:** [this commit]
- **SAFETY** (replaces ship's reviewers and the skip audit; see "What stayed safe")

**Closes:** No artifact records the `/simplify` + `/flow:staff-review` BLOCKER count
**Closes:** `/flow:ship` Step 4c.iv guarantees a stale rigor marker on every lesson-harvesting ship (v1.61.0, measured on this PR)
**Closes:** Give the artifact-less reviewers a freshness breadcrumb — now the widest self-certification surface in the workflow (promoted from § Exploration at v1.38.0)
**Closes:** An executable harness for the `/flow:accessibility-review` shell gate
**Closes:** `/flow:staff-review`'s `/tmp` diff handoff collided across projects — live, this session (from the FB-0077 staff-review)
**Closes:** Extend the resolution-confidence axis to `/flow:staff-review` BLOCKERs (post-PR-U, push-further roadmap-concrete; Later)
**Closes:** The rigor gate's TRIGGER is still source-only, so a prose-only PR is never gated (v1.56.0)
**Closes:** Stamp the resolved repo root into the skip-audit handoff, don't just print it *(FB-0074 residual)*

## What was done

1. **Plans, briefs and prototypes get every point of view before anything is built.** `/flow:review-brief` starts seven
   readers at once: auditor, plan critic, experience, staff engineer, UX designer, design engineer, push-further. The last
   four used to read finished diffs. `/flow:autoplan` fails if one of them didn't come back.
2. **One review of the build, `/flow:review`.** `review.py pick` reads the diff, the settings and the plan, and says which
   lenses run and why the others don't. Each lens is a fresh reader given one job file. `review.py verdict` reads the
   reports and gives one answer: what to fix, what to ask, at most 5 nits.
3. **The design lens runs on every change people can see, `Mode: tiny` included.** It compares pictures of the build with
   the approved design. A layout or flow change nobody approved becomes a question with a picture.
4. **A profile can add, replace or drop a lens**, in its own words.
5. **Ship and ship-spike call that one stage.** `/flow:staff-review`, `/flow:security-review`,
   `/flow:accessibility-review`, `/flow:audit-skips`, the `skip-auditor` agent and `rigor-marker.py` are gone.
6. **Live readers were run on 12 planted cases** and their reads are kept. CI scores them.

## Why

Ben, 2026-12-23, on review placement: catch big mistakes at the plan or prototype, still review the build properly, and
the model never makes a layout or UX decision that goes unreviewed. Before this, a design flaw could first be seen by the
four lenses that ran after the code was written, and the build was then read by up to eight passes that overlapped.

## What stayed safe

| Check | Before | Now |
|---|---|---|
| A pass with nothing to show for it counts as a skip (FB-0062) | the skip audit, an agent reading a hand-written list | `verdict` needs a report for this code that names a file in the diff |
| "This machine can't build it" is checked | the skip audit | `needs()`, against the machine; still a draft |
| A docs-only change owes nothing (FB-0121) | the skip audit | `needs()`, before the machine is asked |
| A spike skips only the craft read (FB-0100) | prose in ship-spike | `needs()`: only `correctness` is left out |
| No helper runs out of the repo under review (FB-0142) | a two-arm lookup | no lookup: an unset plugin folder is an error |
| `.flow` links a branch planted are refused (CWE-59) | per writer | `review.py` refuses them; ship-spike's lesson step got its own guard back |

**Added:** a visible change nobody has a picture of can't pass. A fix after the review is unread code, and ship says so
again just before the PR. **Weaker:** nothing records that `/simplify` ran. No script could ever check that line.

## Design decisions

- **The script picks lenses, not the agent.** The old way let an agent say why it skipped something and then sent a second
  agent to check the excuse. With nobody able to claim a skip, there is nothing to audit.
- **Only the design lens has to ask before anything is settled.** Between "small gap" and "layout or flow" it must choose
  the second. A question costs one word; a decision nobody saw can't be taken back once people use it.
- **A plan reader may hold a plan up only over something still open that would cost a rebuild.** See lessons.

## Technical decisions

- Lenses are files, not agents, so the stage works on a host that can't register agents.
- Reports are stamped with the commit they read. After a fix, only lenses whose files changed run again, on what changed.
- `security` and `correctness` run the host's bundled reviewers and then ask for what those leave out.
- `audit-plan`, `audit-completion`, `critique-plan` and `audit-coverage` now name their agent `flow:auditor` or
  `flow:plan-critic`. Without the prefix the host loaded a general agent. **Not tested live:** this repo runs the installed
  plugin, so check it after the next install.

## Tradeoffs discussed

- **Recorded reads vs. live ones in CI.** CI has no login, so it scores what live readers wrote and says when a read is older
  than its lens. It can't tell whether today's model would do as well.
- **Merging the three diff classifiers now vs. later.** `visual-significance.py`, `file_patterns.py` and
  `doc_patterns.py` overlap. Folding them in here would have made this diff too big to review whole.
- **The old accessibility and security prompts' long checklists are gone.** The bundled reviewer finds the common flaws; the
  lens files keep only what it misses. The old fixtures' findings all still come back.

## Lessons learned

- **The live reads found what the scripted tests couldn't.** One finding covering three screens made the script throw out a good
  read as "unknown". Four readers served pages on the same port and photographed each other's work. Both came from
  real agents behaving sensibly, and I'd have scored neither from a made-up report.
- **My "sound" plan wasn't.** The readers showed it never said where keyboard focus goes after a delete, and that its error
  messages couldn't fit the space it gave them. I fixed the plan.
- **But they also reopened a choice it had already made.** That is how a review never ends. The plan lenses now say what is
  decided is decided, unless it breaks the project's rules or loses someone's work. The sound plan then passed.
- **The old security fixture came back as a nit.** An unsafe link was downgraded because nothing called it yet, though the plan
  said people's own links would reach it. The lens now reads the plan's intent. Found only because the brief asked for
  a replay.
- **Deleting a block deleted a guard nobody had named.** ship-spike's lesson step had been relying on the skip-audit block
  above it to refuse a planted `.flow` link. An old security test caught it.

## Left for later

- Fold the three classifiers into `diff_scope.py`; shrink `audit-coverage` and `manifest-triage.py`.
- Ship's other scripts still fall back to `plugins/flow/…` in the current folder (FB-0142's class).
- `record.py list` ignores `defaultBranch`, and `docs/workflow.md` still says one prototype phase "is not built".
