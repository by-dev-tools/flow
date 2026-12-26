### FB-0115: A precise reviewer with variable recall needs a wider first stage, not another filter

**Holds:** FB-0119
**Date:** 2026-09-26 · **Source:** user correction and direction

**Rule.**
- **Measure precision and recall separately before fixing;** the two failures take opposite fixes.
- With high precision and low recall, **separate enumeration from matching** and scope suppression rules to matching; **union across runs** (licensed only by measured precision); **emit the enumeration** so a clean result can be falsified; **compute what git can** (which hunks, which post-plan commits).
- A recall fix that adds a reviewer, agent, skill or slot is almost certainly wrong; the shape is subtractive.
- Ship a prompt change only against measured before/after on real ground truth, after validating the harness on a known positive; drop what doesn't move it, but first check the metric can see the thing you changed (observability has value recall can't show). Never fit a key to the outputs it scores; a recall number is then a floor.
- **Guard-testing exception to "never self-declare a criterion":** if the undeclared behavior guards something whose absence is invisible (sanitization, injection guard), write the test now; the criterion still waits for approval. Otherwise wait. Proposed, not in `/flow:ship`'s shipped text (FB-0119).
- **A narrow exception to a doctrine belongs in the same prose as the doctrine,** not only in feedback.

**The user said:** *"those gaps are huge; not really acceptable for an autonomous system that we're trusting."* and *"No overbuilding, no bloat, no new machinery we do not need."*

**Incidents**
- FB-0115: audit-coverage recall of 10-of-10, 5-of-10 and 2-of-5, plus one file-filter miss, with no false positive ever. Two of the five originally reported numbers didn't survive checking.
- FB-0119: the exception lives only in feedback.

**Applies to:** reviewer prompts, measurement, coverage gates.
