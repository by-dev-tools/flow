# Every decision fits on a phone (Phase 3)

Branch: conductor/phase-3-phone-decisions
Deliverable: a PR
Next: waiting for the orchestrator: Finish Phase 3 with one more review round? The changes it covers are under Open questions

## Approvals

- plan revision 1: "go ahead and start phase 3", Ben, 2026-12-25
- plan revision 2: "Yes on 1 and 2", Ben, 2026-12-25, passed on by the orchestrator. Item 1 was "Add the eight 'Done means' lines to Phase 3, including the stricter hook rule?"
- plan revision 3: "Yes to 1 and 2", Ben, 2026-12-25, passed on by the orchestrator. Item 1 was "Add the seven lines to Phase 3, including 'merge anyway' for changes nobody could review?"

Ben handed plan approval to a machine check on 2026-12-22 ("Yes on all", decision 2: each phase's plan is approved by `/flow:critique-plan` and `/flow:audit-plan`; it returns to him only on a LOW call). Those checks have rows below. The spec is `dev-docs/handoffs/2026-12-22-model-era-workflow-refresh.md` § Phase 3, narrowed by the orchestrator's brief of 2026-12-25.

## Plan (revision 3)

**Mode:** feature · **Surface:** what Ben reads on his phone: chat messages and PR bodies

Goal. Ben steers from his phone. Every ask reaches him in one shape he can accept with "yes", with the picture in it, and he never has to ask where things stand.

**In**

1. **One ask, one script.** `skills/flow/lib/ask.py`, beside `record.py`. It renders an ask from a small JSON file, checks any text against the same rules, checks a picture's size and works out its lasting link, prints the "Waiting on you" list from the records, and prints the status digest. Loop page § 6 stays the readable definition and points to it. Its § 3 layout gains the optional `Waiting:` line.
2. **Every site that asks uses it:** ship, ship-spike, gate, orchestrate, spawn, prototype. Each drops its own description of the shape.
3. **One PR-body renderer.** `skills/ship/lib/pr-body.py` replaces the hand-filled template and `artifact-handoff.py`. The decision and picture come first. Everything else goes in one folded block whose summary line is the verdict.
4. **Pictures sit beside the record** at decision size (FB-0147), in `<planPath without .md>/<branch>/`. At home the lasting link is the commit. Under a profile it is the page the agent uploaded to, and a link into the code repo is refused. A profile that keeps docs in a folder, or keeps none, has nowhere lasting: the picture is shown in chat, and the ask says it opens only on this machine. A chat message shows a landscape copy, cropped from the top of the original by the script, and links to the original. The size rule applies to the original.
5. **The digest** gives one line per item, with its state and how long: running, quiet, waiting on you, in merge queue N min, merged.
6. **What the deleted page was holding up.** Ship §5c and §5d become one short step that saves the pictures. The visual gate in §7a, and its wording in `manifest-triage.py`, asks for a decision picture instead of a visual-history entry. Flow's own pictures stay out of two judgments, as today: `record.py` doesn't call a review old because of one, and `visual-significance.py` doesn't read one as proof that the change is visual.
7. **Deleted, per the approved inventory:** the visual-history writer and page skeleton, `capture_frames.py`, `preview_backend.py`, `serve-preview.sh`, their four settings, their evals, and doctor Checks 2.13 and 2.14. The orchestrator approved the doctor part on 2026-12-25 as two block deletions and nothing else in that file.

**Out**

- The rest of `skills/doctor/`, `lib/profile.py`, and ship's history and feedback steps: the setup-fix worker owns them.
- Every other step of ship (Phase 6), merge rules (Phase 7), the `/flow:handoff` deletion, and the shrinking of `pr-coherence.py` and `render-test-plan.py`. The inventory lists these last three under Phase 3 but the brief doesn't, so they are follow-ups.
- Any adapter that uploads to a page. The agent uses its own tools.
- `dev-docs/visual-history.html` stays as an archive. `CLAUDE.md`'s layout table: rows go in the PR body.

### Done means

- [ ] The ask is defined once. Every site that emits one produces output the definition accepts. *Verify:* `run_ask_evals.py` runs each scripted emitter, reads each skill's asks, and fails on a planted site that drifts.
- [ ] An ask with no recommendation, no confidence, no reason or no way to answer is refused, as is a message with no "Waiting on you" list. *Verify:* `run_ask_evals.py`, one case each, run against orchestrate, spawn and ship's hand-off.
- [ ] The "Waiting on you" list comes from the records' `Next:` lines, so an item stays, with its picture's link, until its record is answered. Something with no feature of its own goes on a `Waiting:` line in the sender's record. When an item leaves, the next message says so. *Verify:* an orchestrate case in `run_ask_evals.py` renders two messages and answers one record between them: that item is reported off the list, and the `Waiting:` item survives.
- [ ] Nothing drops off the list in silence. Records on a page are passed in as text, and leaving them out is an error. A `Next:` line that seems to wait on a person but isn't in the written form is shown as something to check. *Verify:* `run_ask_evals.py`, one case each.
- [ ] A PR body opens with the decision (or "Nothing, safe to merge") and the picture. Everything else is in one `<details>` whose summary is the verdict. "Safe to merge" can't be printed unless triage says ready and the checks passed. *Verify:* `run_pr_body_evals.py`, ready and draft.
- [ ] A visual change without a decision picture beside the record, or a page link under a profile, still opens as a draft. *Verify:* `run_pr_body_evals.py`, one case with the picture and one without, at home and under each kind of profile.
- [ ] A decision picture committed after the review leaves the review rows current and isn't proof of a visual change. A PNG anywhere else still counts for both. *Verify:* `run_record_evals.py` and `run_visual_significance_evals.py`.
- [ ] A body in the new layout still passes the readers of today's: `pr-coherence.py`, the CI drift check, doctor's open-PR check, the lesson marker and the waiver re-read. *Verify:* `run_pr_body_evals.py` runs each on a rendered body.
- [ ] A picture's link opens with the workspace asleep. At home it is a pushed commit; under a profile it is a page outside the code repo, and nothing is committed. *Verify:* `run_ask_evals.py` under both; a link that is only local is refused. A folder profile and a no-docs profile each get the "only on this machine" line and no link.
- [ ] A picture for a decision is lossless PNG, at least 1170×2532 for a phone or 2560×1800 for a desktop. *Verify:* `run_ask_evals.py`, with one too small and one JPEG refused, and a phone picture whose chat copy comes out landscape.
- [ ] The digest gives each item its state and duration, including minutes in the merge queue, and stays within one phone screen. *Verify:* the orchestrate cases in `run_ask_evals.py`.
- [ ] Visual-walk: a real PR body and a real status message at 390 px wide show the ask and the picture with no scrolling, with a phone picture in the status message. On GitHub that holds for the 844 px page. With a browser's bars showing (664 px) the whole ask fits and the picture sits at or just below the edge, which the PR says plainly. *Verify:* frames committed in this PR, for Ben to check on his phone.
- [ ] Nothing that ships refers to a deleted script or setting, apart from one line in doctor that the setup worker owns. *Verify:* a grep in the eval sweep, paired with a known hit.
- [ ] The PR reports the net line change for the plugin and for the evals. *Verify:* `git diff --numstat` against `origin/main`.

Added in revision 2, after the first review:

- [ ] **Spikes.** A spike's PR body and hand-off ask proceed, pivot or abandon first, whatever the checks say, and call it a draft only when it is one. *Verify:* `run_pr_body_evals.py`, scope spike, with checks passing, pending and failing, and with an item left over from an earlier ship.
- [ ] **Stop hook.** The standing list never decides whether a session may stop, whatever is on it. A real question above the list still does, and a merge request over failing checks is sent back. *Verify:* `run_finish_check_evals.py`.
- [ ] **Walkthrough.** The PR body no longer names the local walkthrough file; the committed picture replaces it. *Verify:* `run_pr_body_evals.py`, and `verify-build` no longer says otherwise.
- [ ] **Step table.** Every step row in the record appears in the PR with its result and evidence unchanged, `fail` included, and a missing table is stated. *Verify:* `run_pr_body_evals.py`, a record with a pass and a fail, and one with no table.
- [ ] **Second write.** Once the checks pass, ship rewrites the live body to ask for the merge. A re-ship takes "safe to merge" down until they pass again. *Verify:* `run_pr_body_evals.py` for both renders, and this PR's own body.
- [ ] **Digest.** Every state is the orchestrator's own conclusion, and "can't tell" is shown when the evidence doesn't settle it. The old `†` mark for "not reported by the worker" is gone. *Verify:* the orchestrate cases in `run_ask_evals.py`.
- [ ] **Recommendations.** Each kind of open item asks with its own recommendation, text flow didn't write is never recommended as flow's own, and an item that can't be waived never offers "ship". *Verify:* `run_manifest_triage_evals.py`.
- [ ] **Autoplan.** When its check stops, it asks the most pressing thing in the one shape and keeps the full list in the record. *Verify:* `run_autoplan_evals.py` and `run_ask_evals.py`.

Added in revision 3, after the second review:

- [ ] **Hand-off without a PR list.** When a profile keeps flow out of the PR, the hand-off names every open item, or says where they are listed. It never points to a PR that doesn't list them. *Verify:* `run_pr_body_evals.py`, a profile with three open items, one of them a secret.
- [ ] **"Merge anyway".** When nobody could read the change fresh, the ask recommends a second reader and also takes "merge anyway". The reply is quoted in the record, the person merges, and the PR still never says it was reviewed or is safe to merge. *Verify:* `run_pr_body_evals.py`, the `unreviewed` cases.
- [ ] **Prototype picture.** The prototype ask carries a picture of `prototype.html`, or says this host couldn't take one and where to open it. *Verify:* `run_prototype_gate_evals.py`, one case each.
- [ ] **Who said it is safe.** An unreviewed change is refused "safe to merge". One whose open items were all answered can say it, and the summary line says the person answered, never "Review clean". The answer covers only the code it was given for. *Verify:* `run_pr_body_evals.py`.
- [ ] **Private repos.** In a private repo, or one nobody can confirm is public, the body links the picture instead of showing it. *Verify:* `run_pr_body_evals.py`.
- [ ] **Too long, or quoting a tag.** An ask too long for a phone, a fourth note or a second ask is refused. A tag quoted in a finding is shown as text, hides nothing, and its answer is still read back. *Verify:* `run_ask_evals.py` and `run_pr_body_evals.py`.
- [ ] **Planted links.** Nothing is written through a link planted in `.flow`: a linked folder is refused, a linked file is replaced. *Verify:* `run_ask_evals.py`.

### Assumptions

- **HIGH** · GitHub renders an image linked by commit in a public repo. Measured on 2026-10-03: 200 for public, 404 for private when signed out. So a private repo gets a link instead of an inline image, as today.
- **HIGH** · GitHub's signed-out phone page puts the body about 575 px down an 844 px screen when the title takes four lines. Measured on 2026-12-25 with PR 206. A two-line title saves about 80 px. The ask, the picture and the title all have to be short, and the frames test that.
- **MEDIUM** · A phone browser's bars leave about 664 of those 844 px for the page (the usual figure for this iPhone size, not measured here). With a two-line title the ask then fits, and the picture starts at the bottom edge. GitHub's header is not ours to move, so the PR says this plainly.
- **MEDIUM** · Ben's signed-in page or the GitHub app has no more header than the signed-out page. Not measurable here. If it does, the picture drops below the first screen and the ask stays on it.
- **MEDIUM** · An agent can take its own screenshot at these sizes with the browser its host has, so flow needs no capture script. It worked here with one command. A host with no browser says so in the ask instead of showing a picture.
- **MEDIUM** · `Next:` lines are kept up to date well enough to be the only source of the standing list. The loop page already requires it. One line in this repo's own records (Phase 5's) didn't follow the written form, which is why odd lines are shown and not skipped.
- **MEDIUM** · Whether chat on a phone folds `<details>` is unmeasured, so a chat message links to its details and never uses the tag.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|
| plan | fresh read | pass | d18ed5f | /flow:critique-plan twice (4 findings, then 3) and /flow:audit-plan once (2 findings): all nine are folded into this plan |
| plan | revision 3 | pass | c821ec7 | /flow:critique-plan: one finding, a Decision that said every item offers "ship"; reworded |
| build | tests | not needed | 6576e8b | flow.config.json has no preflightCmd |
| review | correctness | pass | 6576e8b | a fresh reader, 22 of 22 files: 7 smaller findings |
| review | security | pass | 6576e8b | a fresh reader, 22 of 22 files: 3 smaller findings |
| review | accessibility | not needed | 6576e8b | no file with an accessibility surface changed |
| review | design | not needed | 6576e8b | no UI/asset files in the diff: not visually significant |
| verify | behavior | not needed | 6576e8b | platform is library, so there is nothing to run |
| review | coverage | fail | 6576e8b | a fresh reader, 62 of 62 files: 4 open |
| review | plan match | fail | 6576e8b | a fresh reader, 62 of 62 files: 4 open |

## Decisions

- **The standing list has no store of its own.** Records already hold what each feature waits for, travel with git and outlive a seat. A scratch copy of the last list, in `.flow/`, only serves to say what left it. Losing it loses that one line.
- **A script, not only prose.** § 6 has been the written shape since Phase 2a and the sites still differ. A renderer that refuses a bad ask is what holds them together.
- **The PR's step table is copied from the record.** It was filled in by hand from memory, and the record already carries a row with evidence for each pass.
- **In a PR the picture is capped at 160 px tall and links to the full one.** A phone screenshot at full width would fill the screen on its own.

- **The two frames are stand-ins until the PR exists.** They are the real text on PR 206's page and in GitHub's markdown. They are retaken from this PR's own page once it is open.
- **Text somebody else wrote is shown, never refused.** The first review found that one finding quoting an HTML comment stopped the whole PR body. A tag that would hide what follows it is now written as text, in the ask, the standing list and the folded list.
- **"ship" counts as an answer to a review finding.** Every item that can be waived offers it, so a review whose open items were all answered lets the PR be merged. Its summary line says who answered, and never "Review clean". One that can't be waived (a leaked key, a failing check) keeps the PR a draft until it is fixed. An answer covers only the code it was given for.
- **"Off the list" is kept per branch.** A new wording of the same item still shows as the old one leaving, because only the text says which item it is.

- **The stop hook ignores the standing list in every message** (revision 2). Every message carries the list now, so counting it would let a session stop over failing checks whenever anything at all was open.

## Open questions

Three review rounds are used. Each found less: 11 blockers, then 4, then 3. The third found no bug in the code by correctness or security. Recommended: make the changes below, then run a fourth and last round over them (high confidence).

**Three fixes with one right answer**

1. "Merge anyway" is written on the loop page and never reaches the person. When nobody has read the code, the PR body and the hand-off must ask that question first.
2. Seven kinds of open item share one recommendation, "keep it a draft until it is settled", so a "yes" settles nothing. Each gets its own.
3. The gate's message adds two lines nobody checks. A quoted tag in one could hide the "Waiting on you" list. Both get cleaned, and the finished message checked.

**One decision**

4. Can "ship" answer a check that never ran? Today it can, and the PR then says "safe to merge" over code nobody read. Recommended: no (medium-high confidence). Only "merge anyway" does, and that PR stays a draft that never says it is safe. "ship" keeps working for findings a reader made.

**Four more "Done means" lines**

5. **No list, still an ask.** When the records can't be read because the repo isn't set up or its branches can't be listed, the ask still goes out and the list says "not checked" and why. Records on a page still have to be passed in. *Verify:* `run_ask_evals.py`, one case each, and the same through `/flow:gate`. (Fails today.)
6. **Quiet workers.** The orchestrator's first message names every worker that has gone quiet, also when it asks something. *Verify:* `run_ping_label_evals.py`, on step 7. (Fails today.)
7. **A full digest.** When it is too long for one screen, merged and then running work is folded into a count. Anything waiting, queued, quiet or unclear is always named, even past one screen. *Verify:* `run_ask_evals.py`.
8. **Leaked keys.** An answer recorded for an item that can't be waived is ignored wherever it was written, and the PR stays a draft. *Verify:* `run_manifest_triage_evals.py`.

The nine smaller findings (wording that is refused by mistake, a note too long by ten characters, tags shown oddly inside code) get fixed in the same pass.
