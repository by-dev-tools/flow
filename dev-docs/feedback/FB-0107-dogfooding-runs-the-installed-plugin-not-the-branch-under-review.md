### FB-0107: Know which copy of flow ran, and never let the thing being checked decide whether it is checked

**Holds:** FB-0082, FB-0131, FB-0142
**Date:** 2026-07-29 to 2026-12-26 · **Source:** review feedback, user correction · `CLAUDE.md` § How to Work 3

**Rule.**
- **This repo's self-review executes the installed plugin, not the branch under review,** so a skill change is not exercised by the PR that ships it, and the green pipeline manufactures the belief that it was. Skills, agents and the scripts they call all come from the installed tree: Claude Code writes its folder into the text. Make the versions visible where the claim is made (the PR body); don't force the working tree, which would make ship grade its own homework. A listing diff detects inventory drift, not a loading failure.
- **A mechanism that updates X must not depend on X to decide whether to run.** When the predicate ships inside the artifact, its absence is the answer. A self-check names a before and after value so "I acted" and "I declined" differ. Put a warning on a channel its reader gets (a hook's stderr on exit 0 reaches nobody). Write the oldest-state (bootstrap) case first; pin acting and staying quiet, and the success-shaped no-op (`… is STILL X`).
- **A severity decision belongs in the renderer, not the predicate:** the predicate says what is true (undeterminable), and the renderer decides how loudly to say it.
- **"It refused" and "it never executed" are different claims;** only the second rules out the code path.
- **An eval can pin a bug as correct:** when fixing one, grep for assertions phrased "must not act". Mutate the mechanism an assertion depends on, not only the branch it describes. A warning keyed on a permanent condition is no warning. Never key pass/fail on output text when the tool exits non-zero (`tools/eval-sweep.sh`, with `--selftest`); a green local sweep is not CI. A clean merge is not evidence a positionally-parsed doc is right: run the parser and check it picked your block. Doubt the instrument first when it disagrees with an independent authority.
- **A handoff between a parent shell and a forked skill goes in repo-local `.flow/`, never `/tmp`,** carries a `flow_stamp` (repo, branch, head), and is refused loudly on mismatch or absence; `absent` / `invalid` / `stale` / `ok` stay four states. An empty resolution (a glob matching nothing) is a configuration failure, not an empty set.
- **A fallback that resolves only inside this repo is not a fallback,** and the checkout may not be assumed. In a skill write exactly `${CLAUDE_PLUGIN_ROOT}`: Claude Code replaces only that spelling, and the shell has no such variable, so a default is always taken and a guard is always false. **An eval fills it into the text and unsets the variable;** one that exports it stays green over the bug. Elsewhere, resolve through the host's install record, identity-check each candidate, never glob the cache, and test install-path bugs from a simulated install with its mutation beside it. **The cwd-relative `./plugins/flow` arm is deleted, not narrowed** (it executes Python from the repo under review), and so is every default; `run_plugin_desc_evals.py` keeps them out. A content check is not an identity check: write what the gate detects, not what you hope it prevents. Scope a census grep to all of `plugins/flow`. When a gate says it couldn't verify, suspect its own resolution first.

**Reported** (FB-0082): collisions should be *"at least made detectable (stamp + refuse-on-mismatch), ideally namespaced."*

**Decided by Ben** (FB-0142, 2026-11-02): option C, delete the cwd fallback. Install record already resolves wherever flow is used; the only population served was "cloned but not installed"; an opt-in env var keeps the risk and adds a step. Accepted: `/flow:audit-skips` can't run from an uninstalled checkout and refuses loudly. **A gate that cannot locate its own engine must not guess.**

**Incidents**
- FB-0107: 1.29.0 installed against `main` at 1.41.0; the run auditing this very plan resolved zero reference docs.
- FB-0082: forked skills could not see `/tmp`, so the skip gate was inert on every ship since v1.13.0; a lens read another project's diff. `run_scratch_isolation_evals.py` pins it.
- FB-0131: the currency hook's engine shipped inside the plugin it updated, so it never updated anything for 26 releases; repo-defined Conductor setup scripts don't run in a cloud org.
- FB-0142: `audit-skips` could not reach its checker on an installed copy, for 35 releases.
- 2026-12-26: 21 commands in six skills carried the default, so they never found flow in anybody's project and ran what that project kept there. Why one skill saw the variable "set" and another "unset": one used the exact spelling.

**Applies to:** ship provenance rows, hooks, forked skills, helper resolution, evals.
