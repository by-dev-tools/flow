### FB-0108: Fix the root, not the call sites; untrusted text never becomes shell source or a boundary

**Holds:** FB-0055, FB-0098, FB-0109, FB-0116, FB-0117, FB-0128
**Date:** 2026-06-21 to 2026-10-01 · **Source:** user direction, user correction, adversarial findings

**Fix the root**
- **A safety fix applied per call site is a convention; only an interface change is a fix.** Close the unsafe door (remove the parameter, keep a rejection arm that teaches the new spelling), don't just add a safe one beside it.
- **Prefer the durable structural fix over an author-memory convention.** When relaxing a matcher, check what depended on its strictness. Never gate one independent capture path on a sibling extraction's success.
- **When a check disagrees with the contract it enforces, fix the check, not the data that exposed it.** Ask whether the fix makes the check correct or only makes this case stop complaining.
- **A fix that does not address its own stated evidence is not a fix.** Enumerate a cited failure's causes before scoping; if you fix a subset, say so at the plan gate. Grep for a second implementation of a shared primitive.
- **A fix that looks correct is not verified until you attack it,** with payloads designed against the chosen mechanism, named in the PR body.
- **Test the field the decision actually turns on.** Measuring the field next to the load-bearing one gives a confident, wrong answer that is cheap to believe.

**Text is never a boundary**
- **Every text-based boundary can appear in the text** (heredoc delimiter, sentinel, fence, marker). The safe channels are ones the interpreter never parses: a file written out of band, or `jq -n --arg`. Ask what string inside the payload would break the mechanism.
- **A delimiter that can legally appear in its payload is a suggestion.** Anchor it (line anchoring) so the payload can't produce it. A boundary claim is only as narrow as the API that computed it (`splitlines()` is not `split("\n")`), and "only X remains" is a measurement, never a reading. Degrade toward the gate. Reachability claims need the same rigor as the bug.
- **Count every structural token before claiming a class is closed,** by grepping every shared literal matched against free text, not by asking which look dangerous: the ones found last fail safe.
- **Two layers of one mechanism can need opposite fixes.** Ask which way each fails before copying a fix (the fence scan wants the narrowest line definition, the entry parser the widest: use the union).
- **A guard shares its consumer's matcher,** not a literal drawn from it. Widen in the direction that defangs more.
- **Re-verify at every rebase any claim naming another branch as an owner,** and compile every mutant before believing its count.

**Slash-command arguments** (`docs/workflow.md` § "Skill arguments: the prose rule")
- **`$ARGUMENTS` is a macro, not a parameter:** a flat replace over the whole skill body with no shell escaping, and `` !` `` blocks run at render time. The argument must leave shell source: `context: fork` agents `Read` it; otherwise `Write` it and read a fixed path, refusing a multi-line value.
- **`$0`–`$9` are the same mechanism.** Use `${1}` in shell and `$(0)` in awk (`${0}` is an awk syntax error); reserve `\$` for prose about placeholders.
- **Classify by measurement, including the exclusion list;** a site list you were handed is a hypothesis. A detector for a host behavior is tabulated against it in both directions, and two models of one boundary are asserted to agree row by row. Pinned by `run_arg_safety_evals.py`.
- **When a value's shape changes, every reader is a call site,** and the quiet ones are the ones happy-path tests miss.

**The user said** (FB-0108): *"The narrow fix made the CURRENT call sites safe by quoting them. The interface fix is supposed to make the NEXT call site safe by construction, so a future caller cannot reintroduce the injection by passing raw argv. If what you have built still accepts raw argv as an equal-status path, it has not done that job — the unsafe door has to be closed, not merely joined by a safe one."* The worker's lesson: **"reading the code is not the same as running it"**. (FB-0055): *"is option 2 what we ultimately want? do the most robust fix in line with our intent."* (FB-0098): *"THE ROOT CAUSE IS NOT flow's unset config. It is that doctor disagrees with the schema... doctor is simply wrong — one outlier against the schema and 16 other call sites... setting flow's six slots explicitly would make the WARNs disappear on flow's repo while leaving every OTHER consumer with unset slots getting the same false WARNs. It masks the symptom on the dogfood repo and ships the defect."* (FB-0128, the orchestrator): **"A fix that doesn't address its own stated evidence isn't a fix."** (FB-0116, the orchestrator): *"No delimiter, quoting, or in-block guard can work, because substitution precedes parsing — a quoted-delimiter heredoc was tried and defeated by a payload whose second line equals the delimiter, and the guard then printed a clean-looking refusal after the command had run. The argument must leave the block."* And: *"That premise was mine and it was wrong. I classified block types and then inferred that substitution skips fenced blocks; I never measured it. Excluding a known hole on a false premise is worse than the hole."* (FB-0117): *"This is the most valuable thing in your ping and it is a live bug on `main`… It is broader than `$ARGUMENTS` — if `$0` is substituted, every `$N` inside a block is suspect, which means awk, sed and shell positional usage across every skill. And the specific victim is the provenance block, i.e. the one artifact CLAUDE.md § 3 instructs every session to read before trusting a green pipeline. Shipped, believed to work, silently wrong."*

**Incidents**
- FB-0108: `manifest-triage.py add-entry` took finding text as argv; the heredoc fix broke on a bare `FLOWEOF` line.
- FB-0109: a marker inside a finding truncated the NOT-READY region and turned DECIDE into READY; forged field separators made a leaked secret waivable.
- FB-0055: Spec-walk extraction, scoped to the active block instead of relying on heading qualifiers.
- FB-0098: doctor defaulted to `core-docs/`; the same edit hit the jq boolean trap.
- FB-0116 / FB-0117: `/flow:ship <any argument>` rewrote the provenance block's awk.
- FB-0128: a red pin gate had two causes and the plan fixed one.

**Applies to:** any CLI or skill taking model-composed text, parsers of human-editable text, fix scoping.
