---
name: doctor
description: >
  Set flow up, or check that it is set up right. `/flow:doctor setup` finds the
  profile page that says how flow works in this repo, reports what the page
  covers, misses or points at wrongly, or drafts one from the guides you already
  use, and shows one summary to approve. It never writes to the repo. Plain `/flow:doctor` runs
  a PASS/FAIL punch-list: install, config or profile, doc paths and slot values
  (Checks 2.3, 2.4, 2.8 and 2.11, not all of the schema's slots), any open PR's
  body against its draft state, the rule layer, and CLI tools. Each FAIL prints
  a fix, and the last line is a verdict: [READY], [READY with WARN] or
  [NOT READY]. Use on "/flow:doctor", "set up flow", "set up flow for work",
  "use flow at work without committing anything", "is flow set up right?",
  "did install work?", or when /flow:* skills or checks don't show up.
disable-model-invocation: false
allowed-tools: Read, Glob, Grep, Bash
---

# flow doctor

**If the argument is `setup`, or the user asked to set flow up, read `setup.md` in this skill's folder and
follow it. Don't run the checks below.**

Runs verification checks for a project's flow setup. Each check is a single line in the output: `[PASS]` / `[FAIL]` / `[WARN]` + a short label. FAILs always include a fix-it hint. The skill ends with a final-line verdict (`[READY]` / `[READY with WARN-level items]` / `[NOT READY]`) — see the contract at the bottom of this file.

## Project context (resolved at invocation)

- Project root: !`pwd`
- Current branch: !`git branch --show-current 2>/dev/null || echo "(not a git repo)"`

## Run all checks

Run the following checks in order. For each check: print `[PASS]` or `[FAIL]` or `[WARN]` followed by the label, then on FAIL/WARN the next-line indented hint.

### Section 1: install surface

These checks read Claude Code's settings files with `jq`. `/plugin` and `/help` are slash commands, so a shell can't run them.

**Check 1.1 — marketplace registered under canonical 'flow' name**

Without `jq`, every check that needs it prints `[SKIP]`, never `[FAIL]`: "can't read" isn't "wrong". Check 4.1 carries the one real failure.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] marketplace 'flow' registration — jq not on PATH (see Check 4.1); cannot read settings.json. A failure verdict here without jq would be false."
else
USER_SETTINGS="$HOME/.claude/settings.json"
PROJECT_SETTINGS=".claude/settings.json"
MARKETPLACE_FOUND=""
for f in "$USER_SETTINGS" "$PROJECT_SETTINGS"; do
  if [ -f "$f" ] && jq -e '.extraKnownMarketplaces.flow // empty' "$f" >/dev/null 2>&1; then
    MARKETPLACE_FOUND="$f"
    break
  fi
done

if [ -n "$MARKETPLACE_FOUND" ]; then
  echo "[PASS] marketplace 'flow' registered in $MARKETPLACE_FOUND"
else
  echo "[FAIL] marketplace 'flow' not registered in user-scope ($USER_SETTINGS) or project-scope ($PROJECT_SETTINGS)"
  echo "       Fix: in a Claude Code session, run: /plugin marketplace add by-dev-tools/flow"
  echo "       (Most common cause: stale 'extraKnownMarketplaces.<old-name>' entry pointing"
  echo "        at the right URL but under the wrong key — re-adding registers under 'flow'.)"
fi
fi
```

**Check 1.2 — flow@flow plugin enabled**

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] flow@flow enabled — jq not on PATH (see Check 4.1); cannot read settings.json. A failure verdict here without jq would be false."
else
USER_SETTINGS="$HOME/.claude/settings.json"
PROJECT_SETTINGS=".claude/settings.json"
ENABLED_AT=""
for f in "$USER_SETTINGS" "$PROJECT_SETTINGS"; do
  if [ -f "$f" ] && jq -e '.enabledPlugins."flow@flow" == true' "$f" >/dev/null 2>&1; then
    ENABLED_AT="$f"
    break
  fi
done

if [ -n "$ENABLED_AT" ]; then
  echo "[PASS] flow@flow enabled in $ENABLED_AT"
else
  echo "[FAIL] flow@flow not enabled in user-scope ($USER_SETTINGS) or project-scope ($PROJECT_SETTINGS)"
  echo "       Fix (one of):"
  echo "         - User-scope:    /plugin install flow@flow   (in any Claude Code session)"
  echo "         - Project-scope: add to .claude/settings.json:"
  echo "                          \"enabledPlugins\": { \"flow@flow\": true }"
fi
fi
```

**Check 1.5 — no slash-command argument is interpolated into a shell block (FB-0116)**

`$ARGUMENTS` is not a parameter the host hands to a shell; it is **substituted textually into the whole skill body before anything parses it**, and it is **not shell-escaped** (Claude Code says so in the refusal it prints when asked to import a Gemini command). A placeholder inside a `` !` `` span therefore executes caller-supplied commands **at render time, with no permission prompt**. Quoting cannot help — substitution happens first — and neither can a heredoc, because its delimiter can appear on line 2 of the payload. `$0`–`$9` are the same mechanism, which makes every shell positional and awk field reference in a skill body a placeholder too.

This runs over the installed plugin's skills and the project's own `.claude/skills/`, and the consumer half is the point: flow's CI lints flow's own skills, but a consumer who writes `/myproj:review <path>` and interpolates it gets the identical RCE in a file flow's CI will never see.

```sh
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then
  PLUGIN_SKILLS="${CLAUDE_PLUGIN_ROOT}/skills"
  A="${CLAUDE_PLUGIN_ROOT}/lib/arg_placeholders.py"
else
  PLUGIN_SKILLS="plugins/flow/skills"
  A="plugins/flow/lib/arg_placeholders.py"
fi
if [ ! -f "$A" ]; then
  echo "[SKIP] argument-placeholder lint — helper not found at $A"
  echo "       Fix: reinstall the flow plugin (/plugin install flow@flow)."
else
  for D in "$PLUGIN_SKILLS" ".claude/skills"; do
    if [ ! -d "$D" ]; then
      # Differentiate: an absent .claude/skills is normal, an absent PLUGIN skills dir means
      # flow's OWN skills went unlinted -- opposite meanings, and one of them is a broken install.
      if [ "$D" = "$PLUGIN_SKILLS" ]; then
        echo "[WARN] argument-placeholder lint — $D not present, so flow's OWN skills were NOT linted (argument safety is UNCHECKED, not clean). Fix: reinstall the flow plugin."
      else
        echo "[SKIP] argument-placeholder lint — $D not present (this project writes no custom skills)"
      fi
      continue
    fi
    OUT=$(python3 "$A" "$D" 2>&1); RC=$?
    printf '%s\n' "$OUT" | sed 's/^/       /'
    case "$RC" in
      0) echo "[PASS] no argument placeholder in a shell block ($D)" ;;
      1) echo "[FAIL] argument placeholder interpolated into shell ($D) — render-time command execution."
         echo "       Fix: see the [arg-placeholders] FAIL detail above." ;;
      *) echo "[WARN] argument-placeholder lint could not run over $D (exit $RC) — argument safety is UNCHECKED, not clean." ;;
    esac
  done
fi
```

**1** is a real violation, anything else is a tool failure. A `[WARN]` here means the check did not run — never read it as clean.

**Check 1.6 — safety baseline in the user's own settings**

Already run. Copy these lines into the report as they are:

!`python3 "${CLAUDE_PLUGIN_ROOT}/lib/safety_baseline.py" check 2>/dev/null || echo "[WARN] safety baseline UNCHECKED, not clean: it could not run. Fix: install python3, or reinstall the flow plugin."`

If rules are missing, finish the report and its verdict first, then ask once, with the settings path from the line above: "Add flow's own safety rules
(`lib/safety_baseline.py`) to your global settings, `<path>`? They block force-pushing, `git reset --hard` and reading `.env` files, **even if
you ask**, and in auto mode weakening tests to make them pass. They affect every project on this machine, not only this repo. Deleting
the lines from that file undoes it. I suggest yes." **Only on a yes**, run the `apply` command above and show the line it prints. Never write these rules into a repo's settings.

### Section 2: project config

**Check 2.1 — where this repo's settings come from, and the scaffolding that goes with them**

Already run. Copy these lines into the report as they are:

!`python3 "${CLAUDE_PLUGIN_ROOT}/lib/profile.py" doctor 2>/dev/null || echo "[WARN] settings lookup UNCHECKED, not clean: it could not run. Fix: install python3, or reinstall the flow plugin."`

The repo's own `flow.config.json` wins. Without one, flow uses the profile whose `match:` fits this repo; the page lives outside the repo, and `bootstrap.sh` doesn't apply, because it copies files in. Checks 2.2 to 2.14 read `flow.config.json`, so under a profile they have nothing to report.

**Check 2.2 — flow.config.json parses as valid JSON**

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] flow.config.json JSON validity — jq not on PATH (see Check 4.1); cannot parse. A failure verdict here without jq would be false."
elif [ -f flow.config.json ]; then
  if jq -e . flow.config.json >/dev/null 2>&1; then
    echo "[PASS] flow.config.json parses as valid JSON"
  else
    echo "[FAIL] flow.config.json is malformed JSON"
    echo "       Fix: jq -e . flow.config.json   (will print the parse error + line number)"
    echo "       Common cause: leftover \$comment-* key without the bootstrap.sh jq-strip."
  fi
fi
```

**Check 2.3 — required slots have sensible values**

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] required-slot values — jq not on PATH (see Check 4.1); cannot read flow.config.json."
elif [ -f flow.config.json ] && jq -e . flow.config.json >/dev/null 2>&1; then
  # typecheckCmd: warn-only (unset means /flow:ship prints a loud warning at ship time)
  TC=$(jq -r '.typecheckCmd // empty' flow.config.json)
  if [ -n "$TC" ]; then
    echo "[PASS] typecheckCmd set: $TC"
  else
    echo "[WARN] typecheckCmd not set — /flow:ship will skip typecheck re-run with a loud warning"
    echo "       Fix (optional): set 'typecheckCmd' in flow.config.json to your project's typecheck command"
    echo "       Examples: 'npm run typecheck', 'tsc --noEmit', 'cargo check --workspace'"
  fi

  # defaultBranch: optional (3-tier fallback chain handles unset)
  DB=$(jq -r '.defaultBranch // empty' flow.config.json)
  if [ -n "$DB" ]; then
    echo "[PASS] defaultBranch set: $DB"
  else
    echo "[PASS] defaultBranch unset (will resolve via git symbolic-ref or fall back to 'main')"
  fi
fi
```

**Check 2.4 — doc-path slots point at existing files (or paths that will be auto-created)**

Existence-checks the docs a fresh project scaffolds, plus `designLanguagePath` when `uiSurface` is `true`. WARN, never FAIL: a missing doc is easy to add. An unset slot falls back to `dev-docs/<slot>.md`, the schema's own default. Plans are one file per branch in the folder `planPath` names without its `.md`, so that folder counts; so does a single plan file.

Not checked on purpose: files flow creates on first write (`verifyFindingsPath`, `verifyReportPath`, `visualHistoryPath`, `lastHarvestedPath`), `referenceGlob` (matching nothing isn't always wrong), and `rustWorkspaceDir` (a known gap). Slots that aren't paths get a value check in 2.3, 2.8 or 2.11, or schema validation only.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] doc-path slots — jq not on PATH (see Check 4.1); cannot read flow.config.json."
elif [ -f flow.config.json ] && jq -e . flow.config.json >/dev/null 2>&1; then
  # Not `.uiSurface // true`: jq's `//` turns an explicit `false` back into true.
  UI_SURFACE=$(jq -r 'if .uiSurface == false then "false" else "true" end' flow.config.json)
  DOC_SLOTS="planPath specPath roadmapPath historyPath feedbackPath changelogPath"
  [ "$UI_SURFACE" = "true" ] && DOC_SLOTS="$DOC_SLOTS designLanguagePath"
  for slot in $DOC_SLOTS; do
    P=$(jq -r ".${slot} // empty" flow.config.json)
    SLOT_WAS_SET=true
    if [ -z "$P" ]; then
      SLOT_WAS_SET=false
      # The schema's own default for the slot: designLanguagePath -> dev-docs/design-language.md.
      BASE=$(echo "$slot" | sed 's/Path$//' | sed 's/\([a-z0-9]\)\([A-Z]\)/\1-\2/g' | tr '[:upper:]' '[:lower:]')
      P="dev-docs/${BASE}.md"
    fi
    # Resolve through the SHARED resolver, never a private copy (FB-0102).
    # A slot may be a file or a folder of entries; the resolver knows which, and doctor
    # only turns its answer into [PASS]/[WARN].
    RDS="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"
    # SECURITY: only in flow's own checkout may this path come from the working tree. Anywhere
    # else it would run a file the repo under review controls.
    if [ ! -f "$RDS" ] && [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null; then
      RDS=plugins/flow/lib/resolve-doc-slot.sh
    fi
    if [ ! -f "$RDS" ]; then
      echo "[WARN] ${slot}: cannot check — resolve-doc-slot.sh not found (reinstall the flow plugin)"
      continue
    fi
    # The first plan creates its folder, so having none is correct where the docs folder exists.
    if [ "$slot" = planPath ] && [ ! -e "$P" ] && [ ! -d "${P%.md}" ] && [ -d "$(dirname "$P")" ]; then
      echo "[PASS] planPath: no plan yet; the first one creates ${P%.md}/"; continue
    fi
    # The resolver may print a leading jq-absent notice; the resolution is the LAST line.
    RES=$(sh "$RDS" "$slot" "$P" 2>/dev/null | tail -1)
    case "$RES" in
      "DIR "*)
        # Drop the read hint: it is for an agent, and this report is for a person.
        echo "[PASS] ${slot}: $(printf '%s' "${RES#DIR }" | sed 's/ - .*//')" ;;
      "FILE "*)
        echo "[PASS] ${slot}: ${P} exists" ;;
      *EMPTY*)
        echo "[WARN] ${slot}: ${P}/ is an empty directory with no README.md"
        echo "       Either a migration did not finish, or the slot points at the wrong"
        echo "       place. Readers will report NO ${slot} context — which is NOT the"
        echo "       same as 'this project has none'. Fix: re-run bootstrap.sh, or"
        echo "       correct ${slot} in flow.config.json." ;;
      *MISSING*)
        echo "[WARN] ${slot}: ${P} does not exist yet"
        echo "       Fix: correct ${slot} in flow.config.json. If that path is right, write the doc there." ;;
      *)
        # Unset slot: most projects want core-docs/, so don't lead with a stub in dev-docs/.
        echo "[WARN] ${slot}: ${P} does not exist yet (unset — resolved via the dev-docs/ default)"
        echo "       Fix: run bootstrap.sh to scaffold core-docs/*.md from"
        echo "       template/base/core-docs/*.md, then set '${slot}' to that path in flow.config.json."
        echo "       (Or, if this project deliberately uses dev-docs/ like flow's own repo:"
        echo "       create dev-docs/ and write the doc there.)" ;;
    esac
  done
  if [ "$UI_SURFACE" != "true" ]; then
    echo "[PASS] designLanguagePath: uiSurface is false — design-language doc not required"
  fi
fi
```

**Check 2.7 — no retired slot is still set**

`statusDocs` and `statusSurfaceCandidates` were retired: `/flow:ship` no longer copies status into shared docs, because those copies are what concurrent PRs collided on. A project that still sets one believes flow is keeping that region current, and it isn't.

```sh
if [ -f flow.config.json ]; then
  RETIRED=$(jq -r '[keys[] | select(. == "statusDocs" or . == "statusSurfaceCandidates")] | join(", ")' flow.config.json 2>/dev/null)
  if [ -n "$RETIRED" ]; then
    echo "[WARN] flow.config.json sets $RETIRED, which flow no longer reads. Nothing updates those status regions now."
    echo "       Fix: delete the setting. If statusDocs lists files, also delete the text between its marker comments in each, or keep it current by hand."
  fi
fi
```

**Check 2.8 — lesson-contribution slots (`flowRepoPath` etc.) are coherent (FB-0059)**

The lesson-harvest loop (`/flow:ship` + `/flow:ship-spike` Step 4c enqueues flow-generalizable lessons; `/flow:contribute` drains them into a PR against the flow repo). Harvest works with no config (it falls back to user-scope defaults), but the **drain** needs `flowRepoPath` set to a real flow checkout. This check verifies the slots are coherent so a misconfigured drain fails at setup, not mid-run.

```sh
if [ ! -f flow.config.json ] || ! jq -e . flow.config.json >/dev/null 2>&1; then
  : # 2.1/2.2 already reported config problems.
else
  FRP=$(jq -r '.flowRepoPath // empty' flow.config.json)
  if [ -z "$FRP" ]; then
    echo "[PASS] flowRepoPath: unset — /flow:contribute disabled (harvest still enqueues to user-scope storage)"
  else
    FRP_EXP=$(echo "$FRP" | sed "s#^~#$HOME#")
    if [ -d "$FRP_EXP" ] && [ -f "$FRP_EXP/.claude-plugin/marketplace.json" ]; then
      echo "[PASS] flowRepoPath: $FRP is a flow checkout (.claude-plugin/marketplace.json present)"
    else
      echo "[FAIL] flowRepoPath: $FRP is not a flow checkout (no .claude-plugin/marketplace.json)"
      echo "       Fix: point flowRepoPath at your local flow repo root, or unset it to disable /flow:contribute."
    fi
  fi
  # Queue parent must be writable (defaults to ~/.claude/...; honored by the scripts + FLOW_CONTRIB_DIR env).
  QRP=$(jq -r '.contributionsQueuePath // empty' flow.config.json | sed "s#^~#$HOME#")
  [ -z "$QRP" ] && QRP="$HOME/.claude/plugins/data/flow/contributions"
  QPARENT=$(dirname "$QRP")
  if mkdir -p "$QRP" 2>/dev/null; then
    echo "[PASS] contributionsQueuePath: $QRP is writable"
  else
    echo "[WARN] contributionsQueuePath: cannot create $QRP — harvest enqueue will fail. Fix: ensure $QPARENT is writable."
  fi
  # Threshold sane (0–1) if set.
  TH=$(jq -r '.contributionThreshold // empty' flow.config.json)
  if [ -n "$TH" ] && ! awk -v th="$TH" 'BEGIN{exit !(th>=0 && th<=1)}' 2>/dev/null; then
    echo "[FAIL] contributionThreshold: $TH out of range (must be 0–1). Fix: set a value like 0.6."
  fi
fi
```

**Check 2.10 — live PR body↔draft coherence for HEAD (FB-0067)**

If an **open** PR exists for the current branch, assert the coherence invariant `/flow:ship` Step 7b enforces: **a PR that is NOT a draft must not carry the `🚫 NOT READY TO MERGE` manifest.** A PR that drifted into that state between ship and merge (a blocker cleared out-of-band + a hand-edited body that silently failed) is the recurring FB-0067 bug — this check catches it at the merge gate. FAIL is actionable: reconcile the body via the ship reconcile fast-path, never a hand-edit.

```sh
# gh is required; Check 4.1 reports it missing. Guard here so this check SKIPs cleanly.
if ! command -v gh >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] live-PR coherence — gh/jq not on PATH (see Check 4.1)"
else
  BR=$(git branch --show-current 2>/dev/null)
  VPB=""
  if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh" ]; then
    VPB="${CLAUDE_PLUGIN_ROOT}/skills/ship/lib/verify-pr-body.sh"
  elif [ -f "plugins/flow/skills/ship/lib/verify-pr-body.sh" ]; then
    VPB="plugins/flow/skills/ship/lib/verify-pr-body.sh"
  fi
  if [ -z "$BR" ]; then
    echo "[SKIP] live-PR coherence — not on a branch (detached HEAD)"
  elif [ -z "$VPB" ]; then
    echo "[SKIP] live-PR coherence — verify-pr-body.sh helper not reachable (install the flow plugin or run from the flow repo root)"
  else
    . "$VPB"
    # Open PRs only: a merged PR's body is history.
    LIST_OUT=$(gh pr list --head "$BR" --state open --json number --limit 1 2>&1)
    LIST_RC=$?
    if [ "$LIST_RC" -ne 0 ]; then
      # A failed fetch is never a pass.
      echo "[WARN] live-PR coherence — could not list PRs for '$BR' (gh exit $LIST_RC); cannot confirm no-PR vs fetch-failure — treat as unchecked, not a pass"
      echo "       $LIST_OUT" | head -3 | sed 's/^/       /'
    else
      NUM=$(printf '%s' "$LIST_OUT" | jq -r '.[0].number // empty' 2>/dev/null)
      if [ -z "$NUM" ]; then
        echo "[PASS] live-PR coherence — no open PR for '$BR' (nothing to check)"
      else
        # Exit 2 means "could not verify", not "incoherent".
        flow_assert_pr_coherent "$NUM" >/dev/null 2>&1
        COH_RC=$?
        case "$COH_RC" in
          0) echo "[PASS] live-PR coherence — PR #$NUM body↔draft state coherent" ;;
          1) echo "[FAIL] live-PR coherence — PR #$NUM is NOT a draft but its body still carries the not-ready sentinel"
             echo "       This PR would merge looking not-ready. Do NOT hand-edit the body (that is the silent-write path that caused this)."
             echo "       Fix: run the /flow:ship reconcile fast-path (Step 7c) to re-render the body + reconcile draft state from the current gate." ;;
          *) echo "[WARN] live-PR coherence — could not verify PR #$NUM (checker exit $COH_RC); treat as UNCHECKED, not a pass"
             echo "       Usual cause: a partial/stale plugin dir (pr-coherence.py present, manifest_contract.py missing). Reinstall the plugin." ;;
        esac
      fi
      # A body edited by hand after ship is only caught here.
      if [ -n "$NUM" ]; then
        flow_assert_test_plan_provenance "$NUM" >/dev/null 2>&1; TPRC=$?
        case "$TPRC" in
          0) echo "[PASS] live-PR Test-plan provenance — PR #$NUM's Test plan matches the renderer's stamp + digest" ;;
          1) echo "[FAIL] live-PR Test-plan provenance — PR #$NUM's Test plan was hand-authored or its checkboxes were edited after rendering"
             echo "       Its boxes are self-assertion, not machine verdicts. Fix: re-render via /flow:ship Step 7c and re-publish." ;;
          *) echo "[WARN] live-PR Test-plan provenance — could not verify for PR #$NUM (gh/checker unavailable) — unchecked, not clean" ;;
        esac
      fi
    fi
  fi
fi
```

**Check 2.11 — `role` slot + is the prototype-first path actually live? (D1, FB-0081/FB-0113)**

Reports `role` and whether the prototype-first gate can fire here, since `uiSurface: false` overrides `role: designer`. `/flow:prototype` reads both. Never a FAIL.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] role slot resolution — jq not on PATH (see Check 4.1); cannot read flow.config.json."
elif [ ! -f flow.config.json ]; then
  echo "[PASS] role unset — classic plan gate (no flow.config.json; see Check 2.1)"
elif jq -e . flow.config.json >/dev/null 2>&1; then
  ROLE=$(jq -r '.role // empty' flow.config.json)
  case "$ROLE" in
    "") echo "[PASS] role unset — a brief must declare 'Surface: visual' explicitly to reach the prototype gate" ;;
    designer|engineer) echo "[PASS] role: $ROLE (read by /flow:prototype)" ;;
    *) echo "[WARN] role: \"$ROLE\" is not a recognized value (expected 'designer' or 'engineer')"
       echo "       Fix: set flow.config.json's \"role\" to 'designer' or 'engineer', or unset it for classic behavior." ;;
  esac
  # The conjunction, not just the slot: report whether the prototype-first path can fire.
  UIS=$(jq -r 'if .uiSurface == false then "false" else "true" end' flow.config.json)
  if [ "$UIS" = "false" ]; then
    echo "[PASS] prototype-first path: NOT AVAILABLE — uiSurface is false, so there is no UI surface to prototype."
    [ "$ROLE" = "designer" ] && echo "       Note: role: designer is SUPPRESSED by uiSurface: false. Reported, never silently honored."
  elif [ "$ROLE" = "designer" ]; then
    echo "[PASS] prototype-first path: LIVE — a brief with Mode: feature routes to prototype approval (Surface defaults to visual under role: designer)."
  else
    echo "[PASS] prototype-first path: AVAILABLE — reached when a brief declares 'Surface: visual' and Mode is not tiny/spike."
  fi
fi
```

### Section 3: the rule layer (plugin-side, model-invoked)

**Check 3.2 — plugin-shipped rule-skills are registered and correctly shaped**

Flow's rules ship as skills that Claude loads by judgment, because a plugin can't ship `.claude/rules/`. This check proves they are installed and correctly shaped. **It can't prove Claude loads them**, and measured sessions didn't (`dev-docs/history/2026-09-27-*` in flow's repo), so it prints `[UNCHECKED]` for that part. Don't read a `[PASS]` here as "the rules governed this run".

```sh
# SECURITY: resolve the lib only under $CLAUDE_PLUGIN_ROOT. A cwd-relative fallback would run
# a file from the user's repo. Unresolvable is [WARN] ... UNCHECKED, never a guess.
if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && [ -f "${CLAUDE_PLUGIN_ROOT}/lib/rule_skills.py" ]; then
  RULE_SKILLS=$(python3 "${CLAUDE_PLUGIN_ROOT}/lib/rule_skills.py" roster 2>/dev/null)
else
  RULE_SKILLS=""
fi
if [ -z "$RULE_SKILLS" ]; then
  echo "[WARN] plugin-shipped rule-skills check UNCHECKED, not clean — could not read the roster from lib/rule_skills.py."
  echo "       Fix: /plugin marketplace update flow && /plugin install flow@flow (or install python3)."
elif ! command -v claude >/dev/null 2>&1; then
  echo "[SKIP] plugin-shipped rule-skills check — 'claude' CLI not on PATH; cannot query the loader"
else
  DETAILS_RAW=$(claude plugin details flow@flow 2>&1)
  DETAILS_RC=$?
  DETAILS_OUT=$(printf '%s' "$DETAILS_RAW" | tr -d '\000-\010\013\014\016-\037')
  SKILLS_LINE=$(echo "$DETAILS_OUT" | grep -E "^[[:space:]]*Skills \(")
  if [ -z "$SKILLS_LINE" ] && [ "$DETAILS_RC" -ne 0 ]; then
    echo "[WARN] plugin-shipped rule-skills check — 'claude plugin details flow@flow' errored (exit $DETAILS_RC): $DETAILS_OUT"
  elif [ -z "$SKILLS_LINE" ]; then
    echo "[SKIP] plugin-shipped rule-skills check — 'claude plugin details flow@flow' returned no Skills line (is flow@flow installed?)"
  else
    MISSING=""
    set -f                      # no globbing: a `*` in the roster must not expand to a file list
    for s in $RULE_SKILLS; do
      echo "$SKILLS_LINE" | grep -qE "(^|[, ])$s(,|$| )" || MISSING="$MISSING $s"
    done
    set +f
    if [ -z "$MISSING" ]; then
      echo "[PASS] plugin-shipped rule-skills ($(echo "$RULE_SKILLS" | tr ' ' '/')) registered with the loader"
    else
      echo "[FAIL] plugin-shipped rule-skills missing from the loader's own report:$MISSING"
      echo "       Fix: /plugin marketplace update flow && /plugin install flow@flow"
    fi
  fi
fi
```

The frontmatter that makes loading possible, checked over the installed copy:

```sh
RS_ROOT="${CLAUDE_PLUGIN_ROOT:-}"
RS_LIB="$RS_ROOT/lib/rule_skills.py"
if [ -z "$RS_ROOT" ] || [ ! -d "$RS_ROOT/skills" ]; then
  echo "[WARN] rule-skill frontmatter contract UNCHECKED, not clean — CLAUDE_PLUGIN_ROOT unset or has no skills/ dir."
  echo "       Fix: run /flow:doctor from a session with flow@flow enabled."
elif [ ! -f "$RS_LIB" ]; then
  echo "[WARN] rule-skill frontmatter contract UNCHECKED, not clean — this install predates lib/rule_skills.py."
  echo "       Fix: /plugin marketplace update flow && /plugin install flow@flow"
elif ! command -v python3 >/dev/null 2>&1; then
  echo "[WARN] rule-skill frontmatter contract UNCHECKED, not clean — python3 not on PATH."
  echo "       Fix: install python3 (the contract checker is stdlib-only)."
else
  RS_OUT=$(python3 "$RS_LIB" check --skills-dir "$RS_ROOT/skills" 2>&1)
  if [ $? -eq 0 ]; then
    echo "[PASS] rule-skill frontmatter contract: $RS_OUT"
  else
    echo "[FAIL] rule-skill frontmatter contract violated:"
    printf '%s\n' "$RS_OUT" | sed 's/^/       /'
    echo "       Fix: a rule-skill must declare a trigger-bearing description and"
    echo "            user-invocable: false, and must NOT declare paths: or"
    echo "            disable-model-invocation: true."
    echo "            Token meanings: \$CLAUDE_PLUGIN_ROOT/lib/rule_skills.py"
    echo "            Why: \$CLAUDE_PLUGIN_ROOT/docs/workflow.md § Rules"
    echo "       If a token is 'missing' or 'no-frontmatter', the install is damaged, not"
    echo "       misconfigured: /plugin marketplace update flow && /plugin install flow@flow"
  fi
fi
echo "[UNCHECKED] rule-skill activation (whether Claude actually loads these four bodies in a session)."
echo "       Registration and frontmatter shape are REPORTED above (each may itself be"
echo "       [PASS], [WARN] or [SKIP] — read them); activation is a model-judgment event"
echo "       inside a session and no shell command observes one. Unchecked, not clean."
echo "       Checkable by: a first-party CLI or hook surface reporting per-session skill"
echo "       invocations (none exists today). Measured out-of-band with tools/rule-activation/;"
echo "       the v1.53.0 measurement found zero invocations at plugin scope. Do not read the"
echo "       PASS above as 'the rules governed this run' — it means installed and correctly shaped."
```

### Section 4: prerequisite CLI tools

**Check 4.1 — required tools on PATH**

```sh
for tool in git jq gh; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "[PASS] $tool installed: $(command -v "$tool")"
  else
    echo "[FAIL] $tool not on PATH"
    case "$tool" in
      git)  echo "       Fix: install git via your platform's package manager." ;;
      jq)   echo "       Fix: brew install jq (macOS) | apt install jq (Debian/Ubuntu)" ;;
      gh)   echo "       Fix: brew install gh (macOS) | apt install gh (Debian/Ubuntu) | https://cli.github.com"
            echo "       Then: gh auth login" ;;
    esac
  fi
done
```

### Section 5: optional adapters

**Check 2.12 — `dispatchBackend` adapter shape (orchestrator suite, §4.10)**

Validates the adapter the orchestrator suite (`/flow:orchestrate`, `/flow:spawn`, `/flow:handoff`, `/flow:gate`) dispatches through. **Silent when the slot is absent** — most projects never orchestrate, and nagging them about an unused slot is noise. WARN, never FAIL, when it is present but malformed, because a broken adapter does not break the rest of the loop.

A malformed adapter otherwise shows up only when a worker fails to start.

**Deletion criterion (FB-0088):** delete when `dispatchBackend` goes, or when the schema can express the verb/placeholder contract well enough that schema validation subsumes this.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] dispatchBackend adapter — jq not on PATH (see Check 4.1)."
elif [ ! -f flow.config.json ]; then
  : # no config at all — Check 2.1 already reports it; the slot is optional anyway
elif ! jq -e 'has("dispatchBackend")' flow.config.json >/dev/null 2>&1; then
  : # deliberately silent: no adapter configured is the normal case, not a problem
else
  # stdout only: notes on stderr would break the JSON.
  ADAPTER_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/dispatch_backend.py" check 2>/dev/null)
  if echo "$ADAPTER_OUT" | jq -e '.ok' >/dev/null 2>&1; then
    NVERBS=$(echo "$ADAPTER_OUT" | jq -r '.configured // 0' 2>/dev/null || echo "?")
    echo "[PASS] dispatchBackend: all $NVERBS verbs valid — orchestrator suite can dispatch"
  else
    echo "[WARN] dispatchBackend is present but incomplete or malformed."
    echo "$ADAPTER_OUT" | jq -r '.verbs | to_entries[] | select(.value.state != "ok") | "       - \(.key): \(.value.state)\(if .value.optional then " (optional)" else "" end)\(if (.value.problems // [] | length) > 0 then " — " + (.value.problems // [] | join("; ")) else "" end)"' 2>/dev/null \
      || echo "       (could not parse the adapter report; run the check above by hand)"
    echo "       Fix: each verb is a command template. Placeholders are a CLOSED set —"
    PH=$(printf '%s' "$ADAPTER_OUT" | jq -r '[.known_placeholders[] | "{" + . + "}"] | join(" ")' 2>/dev/null)
    [ -n "$PH" ] || PH="(could not read the vocabulary from the adapter report)"
    echo "       $PH. There is no {message}: a brief or a"
    echo "       status line is agent-composed prose and travels as a PATH, never as an argument."
    echo "       Affected skills degrade to a documented manual step; they do not silently no-op."
  fi
fi
```

**Check 2.13 — `previewBackend` adapter shape (served hand-offs, roadmap D7)**

Validates the adapter that puts the gate-1 prototype and the merge-gate walkthrough at a URL another device can open. **Silent when the slot is absent** — unset is the documented default and the full, correct behaviour (the hand-off names the local file and says where it can be opened), so nagging about it would be noise. WARN, never FAIL, when present but malformed.

A malformed template fails open to the local file, so nothing looks wrong. Setup is the only cheap place to catch it.

**Deletion criterion (FB-0088):** delete when `previewBackend` goes, or when schema validation can express the verb/placeholder contract well enough to subsume this.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] previewBackend adapter — jq not on PATH (see Check 4.1)."
elif [ ! -f flow.config.json ]; then
  : # no config at all — Check 2.1 already reports it; the slot is optional anyway
elif ! jq -e 'has("previewBackend")' flow.config.json >/dev/null 2>&1; then
  : # deliberately silent: no preview adapter is the normal case and the correct default
else
  # stdout only: notes on stderr would break the JSON.
  PREVIEW_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/preview_backend.py" check 2>/dev/null)
  if echo "$PREVIEW_OUT" | jq -e '.usable' >/dev/null 2>&1; then
    NV=$(echo "$PREVIEW_OUT" | jq -r '.configured // 0' 2>/dev/null || echo "?")
    echo "[PASS] previewBackend: $NV verb(s) valid — ephemeral artifacts can be served"
  else
    echo "[WARN] previewBackend is present but incomplete or malformed, so nothing will be served."
    echo "       The hand-off still names the local file, so this fails OPEN and INVISIBLY —"
    echo "       which is why it is checked here rather than discovered at the gate."
    # Print what to do by hand, not only the problem.
    echo "$PREVIEW_OUT" | jq -r '.verbs | to_entries[] | select(.value.state != "ok") | "       - \(.key): \(.value.state)\(if .value.essential then " (essential)" else " (optional)" end) — \(.value.problems // [] | join("; "))\n         by hand instead: \(.value.manual_fallback)"' 2>/dev/null \
      || echo "       (could not parse the adapter report; run the check above by hand)"
    PH=$(printf '%s' "$PREVIEW_OUT" | jq -r '[.known_placeholders[] | "{" + . + "}"] | join(" ")' 2>/dev/null)
    [ -n "$PH" ] || PH="(could not read the vocabulary from the adapter report)"
    echo "       Fix: \`serve\` and \`publish\` are the essential verbs. Placeholders are a CLOSED set —"
    echo "       $PH. There is no {url}: the URL is the adapter's OUTPUT, read from"
    echo "       \`publish\`'s stdout, never a value a template supplies."
    echo "       A template carrying a shell operator (& > ; | \`) is refused — put any"
    echo "       backgrounding inside a script the template CALLS."
  fi
fi
```

**Check 2.14 — `captureBackend` adapter shape (PR-body + chat frames, roadmap D7)**

Validates the adapter that turns an HTML page flow authored into a PNG still. **Silent when the slot is absent** — unset is the documented default and the full, correct behaviour (no image syntax anywhere, every hand-off byte-identical to v1.60.0), so nagging about it would be noise. WARN, never FAIL, when present but malformed.

A malformed template fails open, as in Check 2.13. This also reports `chatImagePath`, the folder for the chat frame.

**Deletion criterion (FB-0088):** delete when `captureBackend` goes, or when schema validation can express the placeholder contract well enough to subsume this.

```sh
if ! command -v jq >/dev/null 2>&1; then
  echo "[SKIP] captureBackend adapter — jq not on PATH (see Check 4.1)."
elif [ ! -f flow.config.json ]; then
  : # no config at all — Check 2.1 already reports it; the slot is optional anyway
elif ! jq -e 'has("captureBackend")' flow.config.json >/dev/null 2>&1; then
  : # deliberately silent: no capture adapter is the normal case and the correct default
else
  # stdout only: notes on stderr would break the JSON.
  CAPTURE_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/capture_frames.py" check 2>/dev/null)
  if echo "$CAPTURE_OUT" | jq -e '.usable' >/dev/null 2>&1; then
    NF=$(echo "$CAPTURE_OUT" | jq -r '[.frames[].name] | join(" and ")' 2>/dev/null)
    [ -n "$NF" ] || NF="the configured"
    echo "[PASS] captureBackend: screenshot template valid — $NF frames will be captured"
  else
    echo "[WARN] captureBackend is present but incomplete or malformed, so no frame will be captured."
    echo "       The hand-off is still correct without one, so this fails OPEN and INVISIBLY —"
    echo "       which is why it is checked here rather than discovered at a gate."
    # Print what to do by hand, not only the problem.
    echo "$CAPTURE_OUT" | jq -r '.verbs | to_entries[] | select(.value.state != "ok") | "       - \(.key): \(.value.state) — \(.value.problems // [] | join("; "))\n         by hand instead: \(.value.manual_fallback)"' 2>/dev/null \
      || echo "       (could not parse the adapter report; run the check above by hand)"
    CPH=$(printf '%s' "$CAPTURE_OUT" | jq -r '[.known_placeholders[] | "{" + . + "}"] | join(" ")' 2>/dev/null)
    [ -n "$CPH" ] || CPH="(could not read the vocabulary from the adapter report)"
    echo "       Fix: \`screenshot\` is the only verb, and its placeholders are a CLOSED set"
    echo "       of which ALL are required — $CPH. A template that cannot be told a size"
    echo "       produces two identical frames under two different size labels, which is a"
    echo "       picture that lies. A template carrying a shell operator (& > ; | \`) is"
    echo "       refused — put any such flags inside a script the template CALLS."
  fi
  # The engine reports three states; null means "could not measure", never "not ignored".
  CHAT_OUT=$(python3 "${CLAUDE_PLUGIN_ROOT:-plugins/flow}/lib/capture_frames.py" chat-dir --json 2>/dev/null)
  CIP=$(echo "$CHAT_OUT" | jq -r '.dir // empty' 2>/dev/null)
  CIG=$(echo "$CHAT_OUT" | jq -r '.ignored' 2>/dev/null)
  # Parse first: an empty report must not read as "not configured".
  if ! printf '%s' "$CHAT_OUT" | jq -e 'has("dir")' >/dev/null 2>&1; then
    echo "[SKIP] chatImagePath — could not read the capture engine's report, so this says"
    echo "       nothing about whether the slot is set. Check python3 and the plugin install."
  elif [ -z "$CIP" ]; then
    # Supported setup, so not a [WARN].
    echo "[PASS] chatImagePath unset — PR-body frames only; the gate-1 message carries no image (supported)."
  elif [ "$CIG" = "false" ]; then
    echo "[WARN] chatImagePath ($CIP) is not git-ignored, so captured chat frames will show"
    echo "       up as working-tree changes and can be committed by accident. These frames"
    echo "       are for the chat message; the PR-body frames are a separate, committed set."
  elif [ "$CIG" = "true" ]; then
    echo "[PASS] chatImagePath: $CIP (git-ignored)"
  else
    echo "[SKIP] chatImagePath: $CIP — could not determine whether it is git-ignored, so it may show as a working-tree change."
  fi
fi
```

## Summary

After running all sections, emit a summary line:

```
═══ flow:doctor summary ═══
  Section 1 (install):        <N PASS / N WARN / N FAIL / N SKIP>
  Section 2 (project config): <N PASS / N WARN / N FAIL / N SKIP>
  Section 3 (rule layer):     <N PASS / N WARN / N FAIL / N SKIP / N UNCHECKED>
  Section 4 (CLI tools):      <N PASS / N FAIL>
  Section 5 (adapters):       <N PASS / N WARN / N SKIP>

  Overall: [READY] / [READY with WARN-level items] / [NOT READY — N FAILs blocking]
```

Final-line verdict (the skill's contract — not an exit code, since skill bodies are agent prompts not processes):

- `[READY] flow is correctly set up; all checks pass. (N unchecked)`
- `[READY with WARN-level items] flow is functional; N optional items can be addressed at your discretion. (N unchecked)`
- `[NOT READY] N FAIL(s) block flow from working correctly. Address each FAIL's fix above before proceeding. (N unchecked)`

Always emit the verdict as the FINAL line so the agent/user can scan to the bottom for the bottom line.

**The five markers (FB-0121/FB-0124).**

| Marker | Means | Counts toward the verdict? |
|---|---|---|
| `[PASS]` | Checked, and correct | yes |
| `[WARN]` | Checked, and imperfect — optional, the consumer can act on it | yes → `[READY with WARN-level items]` |
| `[FAIL]` | Checked, and broken — blocks | yes → `[NOT READY]` |
| `[SKIP]` | Did not apply — a tool absent, a config slot unset, nothing of this kind present | no |
| `[UNCHECKED]` | Applied, but could not see | no — reported inline as `(N unchecked)` |

`[UNCHECKED]` stays out of the verdict, because nobody could ever clear it, but `(N unchecked)` prints on the verdict line so it stays visible.

**Which marker:** if the consumer can act on it, use `[WARN]`, worded "UNCHECKED, not clean" with a `Fix:` when the check couldn't look. `[UNCHECKED]` is only for a claim no consumer can make checkable. Every `[UNCHECKED]` line must name what would make it checkable, in a `Checkable by:` clause; when that exists, write the check or delete the line.

## What doctor does NOT check

- Whether the consumer correctly filled `{{PLACEHOLDER}}` values in CLAUDE.md / README.md / safety.md. These are judgment calls; doctor can't verify "the right project name."
- Whether `flow.config.json.typecheckCmd` actually runs typecheck successfully — only that the slot is set. The /flow:ship pipeline executes it.
- Whether the project actually follows the loop end-to-end — that's `/flow:workflow-help` + reading workflow.md territory.
- Anything about the consumer's product correctness. Doctor verifies the SETUP, not the WORK.
