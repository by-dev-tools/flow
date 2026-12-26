### FB-0085: Verify a claim against the runtime and its source, not against a description of it

**Holds:** FB-0089, FB-0123, FB-0124, FB-0125
**Date:** 2026-08-12 to 2026-09-29 · **Source:** user direction, user correction

**Rule.**
- **A claim that a mechanism works is only as good as the runtime check behind it.** Before proposing a structural change to a shipped artifact, exercise the real loader, not the docs about it.
- **When an approach rests on a runtime format, produce that shape and look at it** before writing code against a description.
- **Name the layer you verified and the layer you claim:** registration, activation, delivery, compliance. Each looks like the guarantee one layer down. When a layer is unobservable, print `[UNCHECKED] … Checkable by: …`, never PASS or WARN, outside the verdict arithmetic with the count shown. "The mechanism is inert" is not "I never exercised it". Segment a measurement by turn when it asks about itself.
- **Take a claim from the artifact that defines it,** never from prose describing it (a PR title, a chat line, a merge subject).
- **A claim read from the right source is still wrong if read at the wrong time.** Sweep `main` AND every unmerged remote branch, claim at ship time after the rebase, and re-sweep even when someone just told you the value.
- **A point-in-time doc is buried by default:** index it at creation with a `Status:` line that is true now.
- **A leading-slash-free `.gitignore` pattern matches at every depth,** and only blocks untracked files. Check `git check-ignore -v` and existing tracked precedent; `git add -f` beats relocating.

**The user said** (FB-0085): *"make sure we do not risk the existing plugin running correctly (several projects rely on this)"* and *"make sure that this doc is easily findable... I don't want research docs buried... we should make sure there aren't stale docs."* (FB-0124, the orchestrator): *"We asserted **registration** and meant **activation**; the hook would assert **delivery** and still not be **compliance**. Each layer looks like the guarantee from one layer down."* (FB-0125, the orchestrator): *"Two numbers to fix before you ship… Take the next free FB and version at ship time, after rebasing, and **re-sweep them rather than trusting this message — they will have moved again**."*

**Incidents**
- FB-0085: plugin `rules/` and `hooks/default-hooks.json` were advertised and never loaded.
- FB-0089: subagent usage lives in sidecar files, not inline, and `usage` repeats per `message.id`; `tools/` was gitignored.
- FB-0124: doctor Check 3.2 verified registration and printed activation for twenty releases.
- FB-0123: a PR titled v1.46.0 shipped as v1.48.0 and the roadmap copied the title.
- FB-0125: three version sweeps in two days gave three answers. (Versions and feedback numbers are gone; the freshness rule stays.)

**Applies to:** plugin packaging, doctor checks, transcript parsing, docs and status claims.
