## 2026-12-25 — Every decision fits on a phone (Phase 3)

**Branch:** `conductor/phase-3-phone-decisions` · **SHA:** [this commit]
**SAFETY** (replaces the PR body's writer, the check for a missing picture, and ship's hand-off; see "What stayed safe")

**Closes:** Captured frames: eight findings from v1.65.0's two staff-review rounds, deliberately not fixed at ship
**Closes:** A gate-1 sentence is adjusted by exact-string match, so a reword silently stops the adjustment
**Closes:** `render_template`'s two trailing hint parameters stopped being honest at the third adapter
**Closes:** Lineage between durable visual-history entries that revisit the same surface (V3b push-further exploration)
**Closes:** TOC date-grouping for the durable visual record at scale (V3b design-engineer exploration)

The code those five describe is deleted here, so there is nothing left to fix.

### What was done

1. **One script writes every ask.** `skills/flow/lib/ask.py` renders the ask, checks any text against the same rules, sizes
   a picture and works out its lasting link, builds the "Waiting on you" list from the feature records, and prints the status
   digest. Ship, ship-spike, gate, autoplan, orchestrate, spawn and prototype all use it, and dropped their own versions.
2. **One script writes the PR body.** `skills/ship/lib/pr-body.py` puts the decision and the picture first, and everything else
   in one folded block whose summary line is the verdict. It also writes the hand-off message from the same facts.
3. **A picture lives beside the feature record.** The agent takes its own screenshot. The visual-history page, the capture and
   preview adapters, four settings and their evals are gone, with doctor Checks 2.13 and 2.14.
4. **The stop hook** says the same thing as the loop page about where a waiting item is written down.

### Why

Ben steers from a phone. The approved spec (`dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md` § Phase 3) asks for one
shape he can accept with "yes", with the picture in it. The shape had been written on the loop page since Phase 2a, and the
places that ask still differed: each had its own prose copy.

### What stayed safe

| Check | Before | Now |
|---|---|---|
| A PR isn't called ready unless it is | the agent filled in a template from the triage verdict | only `pr-body.py` can write "safe to merge", from triage, the review and CI together. An agent's own ask that says it is refused |
| An unread CI state isn't a pass | prose | `--ci` has no default, and pending or unknown is an open item |
| A visible change needs something to look at | a walkthrough and a visual-history entry | a decision-size picture beside the record, or the page link under a profile. Missing, it is a draft |
| Finding text can't break the page | escaped in two places | still `md_safe.py`, one definition |
| A waiver isn't lost between machines | read back from the PR body | the same section, now inside the fold, and tested there |
| "Ship it as it is" can't cover code nobody read | answers never reached the PR body's own verdict | "ship" settles what a reader found. A check that never ran and a leaked key can't be settled by any answer, even one written into the PR body, so new code is unread again and the PR is a draft |
| A picture link opens for the reader | an image only when the repo is confirmed public | the same rule. A link that works only on this machine is refused |

### Design decisions

- **The standing list has no store of its own.** Feature records already hold what each one waits for, and they outlive a chat.
  A second list would need keeping in step. The cost: a stale `Next:` line shows as a stale item, so odd lines are shown to
  check and never skipped.
- **In a PR the picture is capped at 160 px tall** and links to the full one. At full width a phone screenshot is the whole
  screen, and pushes the ask off it.
- **In chat a phone screenshot is cropped to a landscape strip** by the script. A tall image is unreadable at message width.
- **The digest's words are not the worker's message words.** The old page needed two paragraphs and a footnote mark to explain
  one word used in two senses. Different words need no explaining.
- **Autoplan was converted too.** The plan didn't list it, but it asks, and one leftover copy of the shape is how it drifts.

### Technical decisions

- PNGs are read and cropped with the standard library, so there is no new dependency.
- The step table in a PR is copied from the feature record. It used to be filled in from memory.
- `render_template` stays in `dispatch_backend.py`, its only remaining user.

### Tradeoffs

- **GitHub's own header takes about 575 px of a phone page before the body starts.** With the browser's bars showing, the ask fits
  and the picture starts at the bottom edge. Flow can't move that header. A short PR title is the one lever, so ship says so.
- **No served preview any more.** A prototype can still be opened through the host's own tools, and the picture is what's needed
  to answer. If a clickable prototype on the phone turns out to matter, that is a new request with its own evidence.
- **Under a profile that keeps no docs, a picture has nowhere lasting to live.** The ask says it opens only on this machine.

### Lessons

- A rule that lives in prose at seven sites is seven rules. Writing the shape down once, on the loop page, didn't stop the sites
  differing; a script that refuses a bad ask can.
- Letting an answer count is as risky as refusing it. The first review found that "ship" led nowhere. The fix matched answers by
  text, and text that never changes ("it never ran") went on answering for code written later. The second review caught that,
  and the third asked the better question: why can anybody answer for a check that never ran? Now nobody can, which took less
  code than tying each answer to a version.
- Four reviews found 11, 4, 3 and 1 blockers. Most of the later ones were in code written to fix the earlier ones. The fourth
  round's fixes went out unread by agreement, so the pull request opened as a draft that says so. A second reader has since read them and found no blockers.
- Measure the page someone will read, not the text. The body was short and still started two thirds of the way down a phone.

### Follow-ups

- Delete `/flow:handoff`, and shrink `pr-coherence.py` and `render-test-plan.py`. The approved inventory lists them under this
  phase, and the brief for it didn't, so they were left alone. Surfaces when: `plugins/flow/skills/handoff/`,
  `plugins/flow/skills/ship/lib/pr-coherence.py`, `plugins/flow/skills/ship/lib/render-test-plan.py`
- When a profile keeps docs in a folder, a merged feature stays on the "Waiting on you" list, because nothing clears its `Next`
  line. `/flow:retro` should do that when it closes a feature out. Surfaces when: `plugins/flow/skills/retro/`
- `skills/doctor/SKILL.md` still names the deleted `visualHistoryPath`, and says "Checks 2.2 to 2.14" though 2.13 and 2.14 are
  gone. This branch was only allowed to delete those two blocks. Surfaces when: `plugins/flow/skills/doctor/SKILL.md`
- In a repo with no setup, a committed picture is refused with a message about a profile, though there is none. That contradicts
  the message on `8d6ae12`, and only the uncommitted case is tested. Surfaces when: `plugins/flow/skills/flow/lib/ask.py`
- The second-reader question can fold "coverage, plan match, profile" into "3 more" when the full list would still fit, which
  hides that coverage never ran. Surfaces when: `plugins/flow/skills/ship/lib/manifest-triage.py`
- A work note such as "Next: needs a rebase" lands on the "Waiting on you" list, and no eval covers it. Surfaces when:
  `plugins/flow/skills/flow/lib/ask.py`
- `8d6ae12` also made PR details refuse "fine/ok/good to merge" and "safe to ship/land", which its message doesn't say. It is
  stricter and tested, so this only sets the record straight. Surfaces when: `plugins/flow/skills/ship/lib/pr-body.py`
- When a draft lists several questions, the picture falls below a phone's first screen, because the body puts it after the whole
  list. Seen on this branch's own pull request. Surfaces when: `plugins/flow/skills/ship/lib/pr-body.py`
- The feature record's question shows its raw checklist ("NOT ready to merge: - review: …") instead of a plain sentence, and
  mostly repeats the second-reader question. Surfaces when: `plugins/flow/skills/ship/lib/manifest-triage.py`
- "Merge anyway" isn't remembered, so a later hand-off asks it again. Surfaces when: `plugins/flow/skills/ship/lib/manifest-triage.py`
- An agent's `notes` are left out of the PR body without a word while anything is open. Surfaces when: `plugins/flow/skills/ship/lib/pr-body.py`
- Somebody who can edit the PR body can add a "waived by you" line for a reader's finding, and a workspace with no saved state
  believes it. It never worked for a leaked key or a check that didn't run. Surfaces when: `plugins/flow/skills/ship/lib/manifest-triage.py`
- `/flow:prototype` and `/flow:spawn` write `.flow/ask.json` directly. `ask.py path ask.json` would clear a planted link first.
  Surfaces when: `plugins/flow/skills/prototype/SKILL.md`, `plugins/flow/skills/spawn/SKILL.md`
- The orchestrator looks for finished roadmap items in the history folder, which a profile may now not keep. Only partly checked.
  Surfaces when: `plugins/flow/skills/orchestrate/SKILL.md`
- The roadmap still has notes about the deleted scripts inside larger items (D7, V3b). They can go when it is next cleaned up.
