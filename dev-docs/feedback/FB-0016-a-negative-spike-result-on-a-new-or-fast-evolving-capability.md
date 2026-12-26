### FB-0016: A reason not to do something covers only what it says, and names what would reverse it

**Holds:** FB-0100, FB-0122
**Date:** 2026-05-28 to 2026-09-27 · **Source:** user direction, user decision

**Rule.**
- **A negative or surprising result from a spike, eval, or experiment on a new or fast-evolving capability is one data point, not a verdict.** Record it with the limitation that bounds it; add a roadmap § Exploration entry with a `Surfaces when:` trigger naming the problem types not yet sampled (UI especially); capture the most promising untested variant; and scope experiments to substantive, human-judgeable targets up front.
- **A skip rationale is scoped to what it literally claims and inherits nothing.** "The code is disposable" licenses skipping reviews of that code's quality, not of its commit (a secret survives), of patterns a human approves while looking at it, or of near-free read-only audits. Write the boundary where the rationale lives, and where widening would silently lose a gate, enforce it with an **allowlist of what the rationale reaches, never a denylist**.
- **When a decision is conditional on a property of your own work, test the property against the artifact,** not your description of it, and re-test after every later edit to the file.
- **Every justification for an omitted check names the condition that reinstates it.** `git grep` cannot find a premise that just became false. Prefer "deliberately, unless X" over "deliberately". Rank by what depends on the claim, not by how wrong the sentence reads.

**The user said** (FB-0016): *"this feature is going to evolve so we don't want to completely write it off yet ... it will be important to test in some other projects with UI as well."* and wanted the experiment run on *"something useful and substantive where I will be able to judge the result."* (FB-0100): *"flow is actively moving the human gate ONTO prototypes... If prototypes become the artifact where visual and interaction decisions actually get made, then an accessibility flaw in a prototype does not die with the throwaway code — it propagates into the real PR as an approved pattern. That is the opposite of theater."* And: *"ship-spike's stated 'disposable' rationale is specifically about /simplify and staff-review — code quality on code that gets deleted. It does not extend to the accessibility of a PATTERN. Do not let the existing prose be read as covering more than it says."* On the scope, the decision was *"spike-only, don't expand into `/flow:ship`"*. On the condition: *"verify that your pin actually covers the preflight row, not just the rows that existed before... Do not silently pick whichever is easier."* (FB-0122): *"This is the third surface in a week where the same discipline was missing, so it goes in as one rule and not three incidents: a claim that something need not be done must carry the condition under which it must."* *"`git grep` cannot find a premise that just became false, which is why item 2's grep-first defence does not reach this class."*

**Incidents**
- FB-0016: blind refutation did not help on one shell diff.
- FB-0100: a denylist let the next stage inherit the spike skip; the drift pin would have passed with an unknown stage row, and was later destroyed by an unrelated splice.
- FB-0122: a "deliberately no diff condition" comment, made false by the feature beside it, produced a PR that could not merge through any sanctioned path.

**Applies to:** spikes, skip and exemption rationales, doctor `[UNCHECKED]` lines, conditional approvals.
