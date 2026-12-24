# SAFETY: refuse a leading-'-' doc path in the resolver

- **Date:** 2026-12-24
- **Branch:** `conductor/fix-delete-docs-path`
- **Commit / PR:** [this commit]
- **SAFETY** (closes a path-injection vector in resolve-doc-slot.sh)

## What was done

`resolve-doc-slot.sh` now refuses any resolved doc path that begins with `-` and exits 0 with an `⚠️ UNSAFE PATH` message. Two eval cases (`sec 3`, `sec 4`) pin the fix.

## Why

`find "$P" -maxdepth 1 ...` with `P=-delete` causes GNU find to interpret `-delete` as its delete-action primary (using `.` as the implicit start path), potentially deleting `.md` files in the working directory. The same value in the printed `ls -r $P` and `grep -rl ... $P` suggestions would be equally dangerous if a model ran them. A cloned repo can commit a directory named `-delete` and set `historyPath: "-delete"` in `flow.config.json`.

This was noted in the Phase 2a follow-ups (`dev-docs/history/2026-12-24-one-loop-one-record.md` § Follow-ups, last item in the security cluster).

## Design decisions

- **Refuse, not prefix `./`**: Ship already refuses a leading-`-` path at its doc-gate for config-set values (lines 973-976 of `skills/ship/SKILL.md`). Refusing in the resolver is consistent, simpler, and covers profile-derived paths that ship's config-only guard does not reach. `./` prefixing would make the path safe for `find` but the printed suggestions (`ls -r $P`, `grep -rl ... $P`) would still carry the unquoted raw value.

## Technical decisions

- The check is placed after the planPath special-case adjustment (which may strip `.md` from a path) so it covers the final resolved value regardless of source (default, config, profile).
- Exit 0 matches the resolver's contract: it resolves context for a reader, it does not gate. The loudness is in the text.

## Tradeoffs discussed

- **Also fix ship's `written()` `find "${1}"`**: `written()` in ship receives `$HIST`/`$CLOG` from the resolver's `where()` extractor. When the resolver refuses and outputs only the warning line, `where()` returns empty, so `written()` returns early at `[ -n "${1}" ] || return 0` before reaching `find`. Ship is also protected by its own independent guard (lines 973-976). No additional fix needed.

## Command-line sites checked

| site | verdict |
|------|---------|
| `plugins/flow/lib/resolve-doc-slot.sh:128` — `find "$P" -maxdepth 1 ...` | **fixed**: case check exits before this line for leading-`-` paths |
| `plugins/flow/lib/resolve-doc-slot.sh:131` — `BROWSE="ls -r $P"` (suggestion) | **safe**: same exit, never reached |
| `plugins/flow/lib/resolve-doc-slot.sh:132` — `grep -rl ... $P` (suggestion) | **safe**: same exit, never reached |
| `plugins/flow/skills/ship/SKILL.md:995` — `find "${1}" ...` in `written()` | **safe**: `where()` returns empty for a refused path; `written("")` returns 0 at the first guard. Ship's config-file guard (lines 973-976) also applies. |

No other shell file in `plugins/flow` uses `find`, `ls`, or `grep -r` with a config- or profile-derived path (`git grep -nE 'find |ls |grep -r' plugins/flow/**/*.sh` — only `resolve-doc-slot.sh` matched).

## Reviewer notes (security review)

Security review APPROVED. One NIT applied: `sec 4` originally placed its sentinel file inside `_w2 / "-delete" / "sentinel.md"` (depth 2 from the cwd), which `find -maxdepth 1` cannot reach — the test passed vacuously whether or not the fix existed. Fixed by adding a `canary.md` directly in `_w2` (depth 1 = the actual attack zone), and the check now asserts `_w2 / "canary.md"` survives. Without the fix, `find -delete -maxdepth 1 -type f -name '*.md'` would delete it.

### Pre-existing NITs (not fixed by this PR)

Security review surfaced two pre-existing style issues that the SAFETY fix did not introduce and are non-blocking:
1. `resolve-doc-slot.sh`: `jq` filter uses `--argjson`/inline slot name rather than `--arg` injection — cosmetic, not a security gap.
2. `resolve-doc-slot.sh`: `BROWSE="ls -r $P"` — unquoted `$P`; safe here because the leading-`-` exit fires before this line, but a future change that re-orders the guards should quote it.

### Follow-ups

- None for this fix. Ship's doc-gate guard (lines 973-976) covers only `flow.config.json`-set values, not profile-derived ones; this resolver fix closes that gap. If a future change adds another caller that bypasses the resolver, it should add its own guard or call the resolver.
