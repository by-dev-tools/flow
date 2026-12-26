## 2026-12-26 — `/flow:ship` is shorter, and a spike goes through it too

- **Ship says what has to be true, and one script does the rest.** The same checks run before a pull request is called ready. Anything open still makes it a
  draft that says why.
- **Your answers land where you meant them.** "Ship it as it is" is tied to the item you were asked about. If its wording changes, you are asked again.
- **A draft becomes ready only after its checks were read,** on the commit you are looking at.
- **Adding the picture no longer makes the walkthrough stale,** so it isn't made twice.

**Breaking changes:**

- **`/flow:ship-spike` is gone.** Put `**Mode:** spike` in the feature record and run `/flow:ship`. It still titles the pull request `spike:`, labels it, and
  makes the history entry the deliverable.
- **Scripts of your own that call flow's helpers** need a change: `ci-gate.sh` and `verify-pr-body.sh` are gone, and `manifest-triage.py`, `ship-readiness.py` and
  `pr-coherence.py` no longer run on their own. `ship.py` does what they did.
