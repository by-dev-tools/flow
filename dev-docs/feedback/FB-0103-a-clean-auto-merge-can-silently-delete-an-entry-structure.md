### FB-0103: Make loss visible by structure: one file per append-only entry

**Holds:** FB-0102
**Date:** 2026-09-06 · **Source:** user direction · `dev-docs/check-doc-deletions.py` enforces declared deletions.

**Rule.**
- **Classify documents by write pattern, not by reader.** Append-only ones (history, feedback, changelog) cause conflicts and fragment into one file per entry; edited-in-place ones (plan, roadmap, spec) stay whole.
- **A clean auto-merge can silently delete an entry.** Make the two worlds structurally different (a missing file, not a missing line). "It merged cleanly" is no evidence nothing was lost. Prefer structure that prevents the failure over protocol that asks people to notice.
- **Count references, then classify them:** structural (parses it), existence-testing (branches on whether the path resolves), nominal. Only the first two constrain. **When a path's shape changes, grep for existence tests** (`[ -f ]` is false on a directory) and give every fallback a loud branch; an explicitly set slot that resolves to nothing is never quiet. **Exception to the loud branch:** an unset slot whose default path doesn't exist stays quiet, because it really is ambiguous with "this project has none".
- **When a migration surfaces damage, take the reversible resolution and schedule the judgment;** no global `--force`.
- **Re-run a migration's census against `origin/main` at every rebase:** a one-shot check of a moving target checks the past.

**The user said** (FB-0102): the line is **APPEND-ONLY vs EDITED-IN-PLACE**, not prose vs machine input, and **reference COUNT is not COUPLING**.

**Incidents**
- FB-0103: a heading with its body dropped, and a history entry duplicated, both clean merges; four number collisions and lost releases during the migration.
- FB-0102: `feedbackPath` had 17 references and no parser; five existence tests would have failed silently.

**Applies to:** doc layout, migrations, path slots.
