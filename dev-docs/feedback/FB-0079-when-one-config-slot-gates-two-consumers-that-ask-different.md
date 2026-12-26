### FB-0079: One config value or path filter answers one question; say what it assumed

**Holds:** FB-0053, FB-0126
**Date:** 2026-06-16 to 2026-09-30 · **Source:** user direction

**Rule.**
- **Before sharing a slot between consumers, ask what question each asks.** If they differ, split into per-consumer slots that fall back to the shared one, then sweep every derived value that also merged the two (watch names that survive while meaning changes).
- **Each derived check picks its own fail-safe:** a whole-diff claim takes the union, a single-consumer claim that consumer's pattern.
- **When comparing two implementations, enumerate the input space by the axis that distinguishes them** (JSON type × truthiness), not the examples in hand.
- **Grep the shape, not the value** (`[0-9]+ slots?`), and remember greps are line-oriented.
- **A path filter assumes a repo shape.** Make the assumption a declared slot defaulting to old behavior, and print on every run when it may be wrong (`WEAKENED · DOC-BLIND`). Before widening, check which clause actually excluded the file. Before reusing a filter, ask what question it was written for.
- **When a spec requires scaffolding at bootstrap but the gate depends on config that doesn't exist yet, create on first write.**
- **Reversing a rule's mechanism updates the rule and every cross-reference in the same PR.**

**The user said** (FB-0126): `sourceFilePatterns` and `EXCL` are a **published contract every consumer inherits**, the 60 KB evidence cap is real, and *"recall over what it sees"* stays separately measurable.

**Incidents**
- FB-0079: `uiFilePatterns` served both a11y and visual review, forcing over- and under-flagging; three rounds to get the jq/Python parity right.
- FB-0126: audit-coverage never selected `.md` (an inclusion gap, not the `.md` exclusion); ship's rigor fingerprint has the same gap (roadmap § Next).
- FB-0053: `bootstrap.sh` runs before `uiSurface` is known.

**Applies to:** schema slots, file patterns, any gate scoped by a path filter.
