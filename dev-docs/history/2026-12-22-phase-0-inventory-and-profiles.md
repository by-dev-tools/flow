## 2026-12-22 — Phase 0 of the model-era refresh: what flow keeps, and one profile page for work

**Branch:** `conductor/phase-0-inventory-profiles-model-era-refresh` · **SHA:** [this commit]
**Mode:** spike (research; no plugin code changed)

**Research question:** What can flow stop shipping, and how does one unmodified plugin serve home and work, across different agents?

**Recommendation:** proceed. Phase 1 is mostly deletion; Phase 2 builds the loop skill, the feature record and the profile.

**Disposability:** nothing to delete. The two docs feed Phases 1–7; the test repos were throwaway and never pushed.

**What was done:**
- [`research/2026-12-flow-inventory.md`](../research/2026-12-flow-inventory.md): a keep, compose or delete verdict for all 105 shipped files and 41 settings. Target: 38.0k shipped lines down to 24k or fewer.
- [`research/2026-12-profiles-and-portability.md`](../research/2026-12-profiles-and-portability.md): how one unmodified plugin serves home and work through one page Ben maintains, and how different agents share one feature.
- Four requirements Ben added during the phase, quoted in the program's Goal, and a roadmap Later entry for Codex and Cursor.

**Why:** Phases 1–7 build to these two docs, so a wrong call here would be repeated in six PRs.

**Design decisions:**
- **A step is a list of passes, and every pass leaves the same kind of row.** Company guides, skills and flow's own reviewers become the same thing, so a profile can add or swap one without flow changing.
- **The profile is prose with four fixed lines.** The gates read the feature record, never the prose, so loose wording can't weaken them.
- **The feature record is Phase 2's per-branch plan file,** not a new file. At work the same text is a Notion page.

**Technical decisions:**
- **Remove the plugin version instead of building `renumber`.** Measured in an isolated marketplace: an unversioned plugin updates on every commit; a pinned one ignored a content change.
- **No sink adapter for docs.** Adapters render shell commands, and a shell command can't call the agent's Notion connection.
- **Compose the bundled reviewers.** On ten planted defects, `/code-review` and flow's engineer lens each found ten, and both security reviews found all five in scope.

**Tradeoffs discussed:**
- The reviewer test was easy enough that everyone scored full marks. It rules out a gross gap and ranks nobody. Phase 5's fixture replay is still the deciding test.
- The portability test used Claude without plugins, not Devin. It shows the loop page is self-sufficient, not that another model follows it. One run on Ben's work Devin would settle that.
- A JSON profile was not built or tested. Prose was chosen because it worked in the three runs and suits a page Ben edits. Running the same probe with a JSON profile would compare them.
- At work, flow's gates are instructions plus a record. Real enforcement needs the company's own CI.

**Lessons learned:**
- `claude -p` isn't logged in on Conductor cloud hosts. A subagent type without the Skill tool is a workable "no plugin" stand-in, and it needs no login.
- A bundled skill run from a subagent reviews the session's own repo unless the target is passed as an argument. The first `/code-review` run read the wrong repo, and only the "which files did you read" check showed it.
- A fresh Conductor workspace's first session runs the flow saved in the machine image, whatever the repo's hook installs afterwards.
