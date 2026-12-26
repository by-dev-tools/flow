### FB-0112: A measurement that can only return "clean" is not a measurement

**Holds:** FB-0004, FB-0086, FB-0104, FB-0118, FB-0120, FB-0127, FB-0134, FB-0136, FB-0138
**Date:** 2026-05-25 to 2026-10-09 · **Source:** review feedback, user correction · The working statement is `.claude/rules/general.md` § Consistency items 3 and 4.

**Rule.** Before trusting an instrument's negative result, run it against a case you KNOW is positive. A detector validated only where it should stay quiet cannot be told from a broken one. This covers anything whose output you will act on: a grep, a merge simulation, a mutation run, a corpus load. Prefer a tool's own exit code over a grep of its output (`git merge-tree --write-tree`, read by exit status).

- **Assert on what would leak, not a proxy.** A real leak of `/etc/hosts` prints loopback addresses, not the path. When in doubt, break the implementation and watch the test fail.
- **A negative case must reach the code it claims to protect.** For `A AND NOT B`, at least one fixture has `A` true and `B` saving it. **A documented counter-example is a claim until someone executes it;** it belongs in the eval suite.
- **The known positive comes from outside the instrument's own enumeration.** When a detector is a list, at least one case shares no token with any entry. With N assertions, the mutation shows EACH going red, named individually. An allow-list over attacker-influenced text matches by equality with a shared constant, never substring. If a detector leaks repeatedly despite good tests, check whether its default is on the expensive side.
- **Enumerate the shapes a parsed tool actually emits** (unified diff: text AND binary, add/modify/delete). A fail-safe direction is a decision, not an accident. A fixture that has never been red is a regression control, not a proof; label it so.
- **A disclosed confound is still a confound.** A disclosure is a note to the human, not to the subject. When a harness must modify what it measures, make the change invisible to the subject or call the result confounded. "It cannot affect X" is a claim needing a measurement.
- **A gate reading a declaration's presence, not its content, punishes being explicit.** Ask whether the content could say the opposite of what presence implies (grep `is not None`, `exists()`, `len(...) > 0` on prose). Read a natural-language denial; a denial that defers or redirects is not one. Name which direction is safe and then check the other. Publish the convention a parser enforces.
- **Ask a reviewer to find a shape the table misses.** An accept/reject table pins the shapes its author thought of, not the class.
- **A borrowed rule answers the question it was written for.** State that question and yours, and check the evidence determines yours; resolve under-determination toward the alarming answer.
- **Pin a claim at the layer where it is CLAIMED.** A test one layer below can be green while the surface is false.
- **A lesson learned building flow that applies to any project goes in both places:** the dev-side rule and the shipped general rule-skill.
- **A lint says a contract is violated, not which side to change,** and a check that passes whether a contract is honored or deleted needs a positive assertion beside it. **Renaming satisfies a prohibition as deletion does:** the positive assertion must pin current behavior, not the old string.
- **A whole-file substring test can't tell a declaration from a mention of one.** Anchor to the frontmatter block and a line-anchored regex.

**The user said** (FB-0134): *"One correction to #3 before you declare it, because as drafted it hides exactly the failure SILENT exists for. 'Branch exists, no open PR, latest commit starts with `plan:` → parked at a gate' is the field-manual rule for *chasing*, and git can't tell parked from dead. This week's costliest case was precisely that shape: Track B had pushed `plan:` commits and then died on the session limit, idle for two days. Under your rule it reads **parked, fine**, the cheap-looking answer you yourself warned about. The discriminator lives in the transcript, not git: a worker whose last assistant message is a session-limit kill (`You've hit your session limit · resets …`) is SILENT regardless of git state."* So an unreadable transcript renders "parked or dead — can't tell".

**Incidents**
- FB-0112: `grep -c '^<<<<<<<'` over diff-prefixed `merge-tree` output, "validated" on a disjoint pair. Family: an unapplied mutation scored "survived"; a SyntaxError mutant scored zero failures; `strings` on a packed binary.
- FB-0004: a security test asserted the path string was absent.
- FB-0086: a binary font edit has no `+++` header and read as no visual change.
- FB-0104: none of five negatives reached the escape hatch, and the cited counter-example was never run.
- FB-0118: proposed: add consistency items 3 and 4 to the shipped `general` rule-skill. FB-0120: proposed: name renaming in item 3.
- FB-0127: the harness's own injected config hunk became the reviewer's only finding.
- FB-0134: a parked-or-chasing rule reused as a liveness test.
- FB-0136: a 33-row table without the word `deferred`; one of two assertions dead while `selftest: OK`.
- FB-0138: `Visual-walk: N/A` set `visual_significant: true`; omitting the block gave the right answer.
- A conceded contract (FB-0077, held in FB-0144): three harnesses false-passed on prose quoting the old flag.

**Applies to:** evals, gates, lints, parsers, harnesses, any one-liner whose output you act on.
