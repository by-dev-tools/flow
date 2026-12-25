# Every decision fits on a phone (Phase 3)

Branch: conductor/phase-3-phone-decisions
Deliverable: a PR
Next: building; the plan passes come first

## Approvals

- plan revision 1: "go ahead and start phase 3", Ben, 2026-12-25

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The spec is `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md` § Phase 3, narrowed by the orchestrator's brief of 2026-12-25.

## Plan (revision 1)

**Mode:** feature · **Surface:** what Ben reads on his phone: chat messages and PR bodies

Goal. Ben steers from his phone. Every ask reaches him in one shape he can accept with "yes", with the picture in it, and he never has to ask where things stand.

**In**

1. **One ask, one script.** `skills/flow/lib/ask.py`, beside `record.py`. It renders an ask from a small JSON file, checks any text against the same rules, checks a picture's size and works out its lasting link, prints the "Waiting on you" list from the records, and prints the status digest. Loop page § 6 stays the readable definition and points to it.
2. **Every site that asks uses it:** ship, ship-spike, gate, orchestrate, spawn, prototype. Each drops its own description of the shape.
3. **One PR-body renderer.** `skills/ship/lib/pr-body.py` replaces the hand-filled template and `artifact-handoff.py`. The decision and picture come first. Everything else goes in one folded block whose summary line is the verdict.
4. **Pictures sit beside the record** at decision size (FB-0147), in `<planPath without .md>/<branch>/`. At home the lasting link is the commit. Under a profile it is the page the agent uploaded to, and a link into the code repo is refused.
5. **The digest** gives one line per item, with its state and how long: running, quiet, waiting on you, in merge queue N min, merged.
6. **Deleted, per the approved inventory:** the visual-history writer and page skeleton, `capture_frames.py`, `preview_backend.py`, `serve-preview.sh`, their four settings, their evals, and doctor Checks 2.13 and 2.14. The orchestrator approved the doctor part on 2026-12-25 as two block deletions and nothing else in that file.

**Out**

- The rest of `skills/doctor/`, `lib/profile.py`, and ship's history and feedback steps: the setup-fix worker owns them.
- Ship's other steps (Phase 6), merge rules (Phase 7), the `/flow:handoff` deletion, and the shrinking of `pr-coherence.py` and `render-test-plan.py`. The inventory lists these last three under Phase 3 but the brief doesn't, so they are follow-ups.
- Any adapter that uploads to a page. The agent uses its own tools.
- `dev-docs/visual-history.html` stays as an archive. `CLAUDE.md`'s layout table: rows go in the PR body.

### Done means

- [ ] The ask is defined once. Every site that emits one produces output the definition accepts. *Verify:* `run_ask_evals.py` runs each scripted emitter, reads each skill's asks, and fails on a planted site that drifts.
- [ ] An ask with no recommendation, no confidence, no reason or no way to answer is refused, as is a message with no "Waiting on you" list. *Verify:* `run_ask_evals.py`, one case each, run against orchestrate, spawn and ship's hand-off.
- [ ] The "Waiting on you" list comes from the records' `Next:` lines, so an item stays, with its picture's link, until its record is answered. *Verify:* an orchestrate case in `run_ask_evals.py` renders two messages, answers one record between them, and sees only that item go.
- [ ] A PR body opens with the decision (or "Nothing, safe to merge") and the picture. Everything else is in one `<details>` whose summary is the verdict. "Safe to merge" can't be printed unless triage says ready and the checks passed. *Verify:* `run_pr_body_evals.py`, ready and draft.
- [ ] A body in the new layout still passes the readers of today's: `pr-coherence.py`, the CI drift check, doctor's open-PR check, the lesson marker and the waiver re-read. *Verify:* `run_pr_body_evals.py` runs each on a rendered body.
- [ ] A picture's link opens with the workspace asleep. At home it is a pushed commit; under a profile it is a page outside the code repo, and nothing is committed. *Verify:* `run_ask_evals.py` under both; a link that is only local is refused.
- [ ] A picture for a decision is lossless PNG, at least 1170×2532 for a phone or 2560×1800 for a desktop. *Verify:* `run_ask_evals.py`, with one too small and one JPEG refused.
- [ ] The digest gives each item its state and duration, including minutes in the merge queue, and stays within one phone screen. *Verify:* the orchestrate cases in `run_ask_evals.py`.
- [ ] Visual-walk: a real PR body and a real status message at 390 px wide show the ask and the picture with no scrolling. *Verify:* frames committed in this PR, for Ben to check on his phone.
- [ ] Nothing that ships refers to a deleted script or setting, apart from one line in doctor that the setup worker owns. *Verify:* a grep in the eval sweep, paired with a known hit.
- [ ] The PR reports the net line change for the plugin and for the evals. *Verify:* `git diff --numstat` against `origin/main`.

### Assumptions

- **HIGH** · GitHub renders an image linked by commit in a public repo. Measured on 2026-10-03: 200 for public, 404 for private when signed out. So a private repo gets a link instead of an inline image, as today.
- **HIGH** · GitHub's signed-out phone page puts the body about 575 px down an 844 px screen when the title takes four lines. Measured on 2026-12-25 with PR 206. The ask, the picture and the title all have to be short, and the frames test that.
- **MEDIUM** · Ben's signed-in page or the GitHub app has no more header than the signed-out page. Not measurable here. If it does, the picture drops below the first screen and the ask stays on it.
- **MEDIUM** · An agent can take its own screenshot at these sizes with the browser its host has, so flow needs no capture script. It worked here with one command. A host with no browser says so in the ask instead of showing a picture.
- **MEDIUM** · `Next:` lines are kept up to date well enough to be the only source of the standing list. The loop page already requires it, and a message can add an item that has no record.
- **MEDIUM** · Whether chat on a phone folds `<details>` is unmeasured, so a chat message links to its details and never uses the tag.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

- **The standing list has no store of its own.** Records already hold what each feature waits for, travel with git and outlive a seat.
- **A script, not only prose.** § 6 has been the written shape since Phase 2a and the sites still differ. A renderer that refuses a bad ask is what holds them together.
- **The PR's step table is copied from the record.** It was filled in by hand from memory, and the record already carries a row with evidence for each pass.
- **In a PR the picture is capped at 200 px tall and links to the full one.** A phone screenshot at full width would fill the screen on its own.

## Open questions

None.
