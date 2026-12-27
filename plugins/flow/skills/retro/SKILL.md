---
name: retro
description: >
  The workspace retro: "merged — anything left, or safe to archive?" Run it after PRs merge: one, a list
  (`/flow:retro 151 153 154`), or with no argument every PR merged since the last retro. Confirms each merge (a
  queued PR is "not yet", not a failure), saves what the person's comments at the merge taught, deletes the merged
  branches it safely can, says whether the workspace is safe to archive, and asks once whether anything about flow
  itself should change. Never merges. Trigger phrases: "retro", "run the retro", "close out what merged",
  "merged — safe to archive?", "workspace retro", "/flow:retro".
  AUTO-INVOCATION: when the user asks for a retro or close-out in words, or PRs have merged. NEVER invoke it
  mid-loop, at the end of /flow:ship, or ahead of a merge.
disable-model-invocation: false
allowed-tools: Read, Edit, Write, Glob, Grep, Bash, Skill, Agent
---

You are running the flow **post-merge close-out** for PRs that have already merged (or
that a human just queued to merge). It handles one PR or a **group of them in a single
run**. You **never merge anything**. This is the one command that answers the question
asked after essentially every merge — "merged — anything left to do here, or is it safe to
archive?" — and does the close-out work that question implies.

**Why this exists.** `/flow:ship` synthesizes feedback from the window that *closes
when the PR opens* — but your richest design-taste feedback lands *after*: you review
the PR + walkthrough at the merge gate, comment, the agent iterates, you merge. That
merge-gate window is structurally outside ship's synthesis, and there's no next ship
on the branch to catch it (FB-0072). `/flow:retro` captures it, along with the
stale-branch cleanup and the archive-safety check you'd otherwise do by hand.

**When to start this yourself.** When the user asks for a retro or close-out in words, when they tell
you PRs have merged, or when you just helped land a batch and the merge shows in the conversation or in
`gh`. Pass the PR numbers when the conversation names them. The question is "did a merge already happen",
never "is one about to": the PR `/flow:ship` just opened is open, not merged. § 2 refuses anything unmerged.

**The close-out writes nothing to the repo.** Docs need no pass after a merge: each PR carries its own
record, history entry and release note, and a roadmap item is done when a merged history entry
says `**Closes:** <item>`.

**Why it takes a group.** A batch of merged PRs is one event, not N. Shared work runs once per
group (the feedback synthesis, the verdict); the merge check and the branch cleanup run per PR.

**Why the model may invoke it.** The guard is §2, which refuses every PR that is not merged, not a
frontmatter flag: a flag only blocked the person who said "run the retro" in chat. What a mistaken
run can reach is memory entries and branches that §4 has proven are what the PR merged. The
AUTO-INVOCATION clause says *when*, and `run_skill_composition_evals.py` pins it.

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- Default branch: !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Current branch: !`git branch --show-current`
- Post-merge wait cap: !`cat flow.config.json 2>/dev/null | jq -r '.postMergeWaitSeconds // 150' 2>/dev/null || echo 150`

## Argument

`/flow:retro [<PR#> …]` — zero or more PR numbers (`151` or `#151`; space- or
comma-separated — a PR URL is refused, since it could name another repo).

- **One or more numbers** — exactly that group. Use this when the conversation names the PRs.
- **None** — **do not ask.** The group is every PR merged into the default branch since the
  last retro (§1b: a per-repo watermark; the first run in a repo looks back 7 days, capped at
  20 PRs). A bare `/flow:retro` after a batch of merges is the whole point of this skill — a
  confirmation prompt here is the per-PR chore it exists to remove. §1b prints the resolved
  group before anything runs, so a wrong set is visible, and every step after it is
  idempotent and non-destructive.

If a number can't be parsed, stop and say which token; never guess.

## 1. Pre-flight — external CLI check (BLOCKING)

Per FB-0009, fail fast at the entrypoint with a clean hint rather than a mid-run `exit 127`.

```sh
MISSING=""
command -v gh >/dev/null 2>&1 || MISSING="$MISSING gh"
command -v jq >/dev/null 2>&1 || MISSING="$MISSING jq"
command -v git >/dev/null 2>&1 || MISSING="$MISSING git"
if [ -n "$MISSING" ]; then
  MISSING_TRIMMED=$(echo "$MISSING" | sed 's/^ //')
  echo "⚠️ BLOCKER: /flow:retro requires $MISSING_TRIMMED (missing on PATH)." >&2
  echo "   Install: macOS 'brew install$MISSING' · Debian/Ubuntu 'apt install$MISSING' · gh: https://cli.github.com" >&2
  case " $MISSING_TRIMMED " in *" gh "*) echo "   After install: gh auth login" >&2 ;; esac
  exit 1
fi
```

**Shell note for every block below.** Bash blocks do not share variables, so each one
re-declares its inputs as literals (`NUMS=`). Iteration is `while read` over a newline list, never
`for N in $LIST`: zsh does not word-split an unquoted variable, so that form silently runs
once with the whole list as one "number".

## 1b. Resolve the group

An explicit argument is normalized by the helper (which refuses anything that is not a PR
number); an empty one selects the default group from the per-repo watermark. Write the argument
as bare digits — the helper exists so that a stray token fails here, not inside `gh`.

```sh
H="${CLAUDE_PLUGIN_ROOT}/skills/retro/lib/merge-status.py"
[ -f "$H" ] || { echo "⚠️ BLOCKER: retro helper not found at $H — reinstall the flow plugin." >&2; exit 1; }
ARGS=''    # the PR numbers typed or passed, bare digits, e.g. ARGS="151 153 154"; leave EMPTY when none were given
DEFAULT_BRANCH=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@')
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=$(jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null)
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=main
if [ -n "$ARGS" ]; then
  NUMS=$(python3 "$H" parse-prs "$ARGS") || { echo "🚫 BLOCKER: could not read '$ARGS' as PR numbers — nothing was changed." >&2; exit 1; }
  echo "[retro] group (explicit): $(printf '%s' "$NUMS" | tr '\n' ' ')"
else
  REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)
  [ -n "$REPO" ] || { echo "🚫 BLOCKER: gh could not resolve this repo, so there is no way to find 'merged since the last retro'. Pass PR numbers, or fix 'gh auth status'." >&2; exit 1; }
  WM="$HOME/.claude/plugins/data/flow/last_retro.json"
  OLD="$HOME/.claude/plugins/data/flow/contributions/last_retro.json"   # where it lived before
  [ -f "$WM" ] || [ ! -f "$OLD" ] || cp "$OLD" "$WM"
  LISTJSON=$(gh pr list --state merged --base "$DEFAULT_BRANCH" --limit 100 --json number,mergedAt 2>/dev/null)
  # `gh pr list` orders by CREATION, so a long-lived PR merged recently can sit outside a full
  # page. Say so rather than let the watermark advance silently past it.
  [ "$(printf '%s' "$LISTJSON" | jq 'length' 2>/dev/null)" = "100" ] && echo "⚠️ [retro] 100 merged PRs came back (the page limit) — an older-created PR merged recently may be missing from the default group. Pass its number explicitly if so." >&2
  [ -n "$LISTJSON" ] || { echo "🚫 BLOCKER: 'gh pr list' returned nothing (auth/network?) — cannot tell what merged. Nothing was changed." >&2; exit 1; }
  NUMS=$(printf '%s' "$LISTJSON" | python3 "$H" select --watermark-file "$WM" --repo "$REPO") || { echo "🚫 BLOCKER: could not select the default group." >&2; exit 1; }
  if [ -z "$NUMS" ]; then
    echo "[retro] nothing has merged into $DEFAULT_BRANCH since the last retro — nothing to close out."
    exit 0
  fi
  echo "[retro] group (everything merged since the last retro): $(printf '%s' "$NUMS" | tr '\n' ' ')"
fi
```

Carry the printed list forward as `NUMS` — it is the group for every later step — and carry
whether it was **explicit** or **default**: only a default run moves the watermark (§5b).

## 2. Merge-detect — the MERGE-QUEUE-SAFE gate (BLOCKING on terminal, patient on transient)

The load-bearing gate, per PR. It is **three-state**, not two — reserving fail-loud for a PR
that will *never* merge, and treating a still-`OPEN` PR as *not merged yet* (poll), so a merge
queue's 1–2 min delay never produces a false failure (FB-0072). The classification + poll
policy live in the deterministic helper; the loop's I/O (fetch + sleep) is here.

For a group the poll is **shared**: each round classifies every still-pending PR, merged ones
drop out, and the one `postMergeWaitSeconds` cap bounds the whole wait — N queued PRs do not
cost N × the cap. A closed-unmerged or still-queued PR does **not** abort the group: it is
named, left out of every later step, and reported in the verdict. Only if *nothing* in the group
merged does the run stop.

```sh
H="${CLAUDE_PLUGIN_ROOT}/skills/retro/lib/merge-status.py"
[ -f "$H" ] || { echo "⚠️ BLOCKER: retro helper not found at $H — reinstall the flow plugin." >&2; exit 1; }
NUMS='<the group from §1b, space-separated>'
CAP=$(jq -r '.postMergeWaitSeconds // 150' flow.config.json 2>/dev/null); [ -z "$CAP" ] && CAP=150
INTERVAL=20                                 # seconds between polls
ELAPSED=0
MERGED=""; CLOSED=""
PENDING=$(printf '%s' "$NUMS" | tr -s ' ,\n' '\n')
while : ; do
  STILL=""
  while read -r N; do
    [ -n "$N" ] || continue
    BLOB=$(gh pr view "$N" --json state,mergedAt,autoMergeRequest 2>/dev/null)
    STATE=$(printf '%s' "$BLOB" | python3 "$H" classify)   # merged | closed | open
    case "$STATE" in
      merged) MERGED="$MERGED $N"; echo "[retro] PR #$N is merged." ;;
      closed) CLOSED="$CLOSED $N"; echo "🚫 [retro] PR #$N is CLOSED without merging — left out of this close-out." >&2 ;;
      open)   STILL="$STILL $N" ;;
      *)
        # classify always prints one of the three words above, so this only fires if the helper
        # itself is broken (a bad edit / wrong Python). A FAILED `gh pr view` (unauthed/network)
        # yields an empty blob → classify 'open' → polled, absorbed as "not merged yet" (the
        # queue-safety default) — NOT this branch. Fail loud, don't guess.
        echo "🚫 BLOCKER: unexpected classification from the merge-status helper ('${STATE}') for #$N — the helper may be broken. Nothing was changed." >&2
        exit 1 ;;
    esac
  done <<EOF
$PENDING
EOF
  PENDING=$(printf '%s' "$STILL" | tr -s ' ' '\n')
  [ -n "$(printf '%s' "$PENDING" | tr -d '[:space:]')" ] || break
  VERDICT=$(python3 "$H" poll-verdict --state open --elapsed "$ELAPSED" --cap "$CAP")
  case "$VERDICT" in
    wait)
      echo "[retro] still open (queued/auto-merge?): $(printf '%s' "$PENDING" | tr '\n' ' ')— polling up to ${CAP}s; re-checking in ${INTERVAL}s…"
      sleep "$INTERVAL" ; ELAPSED=$((ELAPSED + INTERVAL)) ;;
    giveup-graceful) break ;;
    *) echo "🚫 BLOCKER: unexpected verdict from the merge-status helper ('${VERDICT}') — the helper may be broken. Nothing was changed." >&2; exit 1 ;;
  esac
done
STILL_OPEN=$(printf '%s' "$PENDING" | tr '\n' ' ')
echo "[retro] merged:${MERGED:- (none)}   closed-unmerged:${CLOSED:- (none)}   still open: ${STILL_OPEN:-(none)}"
if [ -z "$MERGED" ]; then
  if [ -n "$CLOSED" ]; then
    echo "🚫 BLOCKER: nothing in the group merged, and${CLOSED} closed without merging — nothing to close out." >&2
    echo "   (If you meant to merge, reopen + re-merge, then re-run '/flow:retro'.)" >&2
    exit 1
  fi
  echo "🕒 Still open after ${ELAPSED}s: ${STILL_OPEN}. If a merge queue is holding them they may just need more time —" >&2
  echo "   re-run '/flow:retro' once they land. (Nothing was changed; this is not a failure.)" >&2
  exit 0                                    # graceful, distinct from the terminal exit 1
fi
```

Carry **`MERGED`** forward as the working group for §3–§5. `CLOSED` and `STILL_OPEN` are not
close-out inputs; they go straight to the §5 verdict as PRs that are **not** closed out. A group
of one PR behaves exactly as the single-PR skill always did: closed → BLOCKER, still-open →
graceful exit.

`autoMergeRequest` in the fetched blob is a *confidence* signal that a merge is intended —
you can trust the poll on a queue repo. A non-queue repo merges instantly, so `classify`
returns `merged` on the first pass and the loop never sleeps. `postMergeWaitSeconds: 0`
makes an OPEN PR give up immediately (fail-fast) instead of polling.

## 3. Merge-gate feedback synthesis — ONCE, agent memory only

Capture the feedback `/flow:ship` couldn't see: the person's review → iterate → merge comments on
this group since the last ship. Run it **once for the whole group**, because the session's
conversation doesn't divide by PR. A session that never saw those comments has nothing to capture;
say so.

**Lessons sharpen the rules that exist.** Take each lesson to agent memory
(`~/.claude/projects/<canonical>/memory/`) by the rule in `documentation` § "Consolidate before you
add". The bar for writing at all is `/flow:ship`'s own (its Lessons step). This step does **NOT** write the repo `feedbackPath`
doc, which would mean a commit to a branch that has already merged.

**Prune here too.** Look for entries that are out of date, say the same thing twice, or never
changed what anyone did, in memory and among the project's own rules and feedback. Propose them in
the hand-off, one line each with why. **The person approves every deletion.** A yes about a file in
the repo goes in a PR that names each file it deletes.

End with one honest line: `[retro] feedback: N sharpened, M added (why), P proposed to prune`, or
`[retro] no merge-gate feedback this session`.

## 4. Stale-branch cleanup — per PR (gated on the §2 merge confirmation)

For each PR in `MERGED`, decide with the helper and then act on its verdict. The helper
**decides and never deletes**; this block executes only what it approved. Use the **safe** delete
(`git branch -d`, which refuses if the branch isn't fully merged) — **never** the force delete.

Three facts shape this step, each learned from a real batch:

- **A squash-merged branch always makes `git branch -d` refuse.** The merged content is on the
  default branch under a *different* commit, so git cannot see the branch as merged — in a batch
  of squash-merges, `-d` refuses *every* local branch. That refusal is **not** evidence of
  unmerged work (§2 already proved the PR merged), and it is not licence to force-delete.
  Report each such branch as **left behind**, with whether its tip equals what the PR merged, and
  let the human delete it. Never `-D`.
- **The remote head may only be deleted if it is still what the PR merged.** The helper compares
  the remote tip to the PR's `headRefOid` from `gh pr view`. Equal → delete. Different → someone
  pushed after the merge; those commits were never reviewed, so the branch stays (`moved`).
  A fork PR's head ref names a branch on the contributor's repo — deleting the same name on `origin`
  would destroy an unrelated upstream branch — so a fork is never deleted from here.
- **A branch checked out in another worktree is somebody's live workspace.** `worktree:<path>`
  verdicts are skipped and *named*, never touched. In a batch this is the common case: the
  orchestrator's own worktrees are exactly where the merged branches are still checked out.

**Resolve each branch from the PR, not from `git branch --show-current`:** the current branch is
whatever this session happens to be on. The helper takes the name from `gh`'s `headRefName`.

A merged PR's branch can also be the **base of another open PR** (a stacked PR whose parent just
landed — see workflow.md § "Stacked PRs"). Deleting the head would retarget or close the child, so
the block leaves it and names the dependent.

```sh
H="${CLAUDE_PLUGIN_ROOT}/skills/retro/lib/merge-status.py"
[ -f "$H" ] || { echo "⚠️ BLOCKER: retro helper not found at $H — reinstall the flow plugin." >&2; exit 1; }
NUMS='<MERGED from §2, space-separated>'
DEFAULT_BRANCH=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@')
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=$(jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null)
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=main
# `gh` resolves a PR number in ITS repo; the delete below goes to `origin`. In a fork/upstream layout
# those can differ, so only delete when origin is the repo gh resolved (exact owner/name, case-insensitive).
GH_REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)
ORIGIN_URL=$(git remote get-url origin 2>/dev/null)
REPO_MATCH=no
# Exact owner/name from the origin URL (ssh or https), NOT a substring: `me/repo` must not match `me/repo-fork`.
ORIGIN_SLUG=$(printf '%s' "$ORIGIN_URL" | sed -E 's#^.*[:/]([^/:]+/[^/]+)$#\1#; s#\.git$##' | tr 'A-Z' 'a-z')
[ -n "$GH_REPO" ] && [ "$ORIGIN_SLUG" = "$(printf '%s' "$GH_REPO" | tr 'A-Z' 'a-z')" ] && REPO_MATCH=yes
git fetch origin --quiet 2>/dev/null || echo "⚠️ [retro] 'git fetch origin' failed — remote tips below may be stale; deletes are verified against the live remote anyway." >&2
while read -r N; do
  [ -n "$N" ] || continue
  BLOB=$(gh pr view "$N" --json headRefName,headRefOid,isCrossRepository 2>/dev/null)
  if [ -z "$BLOB" ]; then
    echo "⚠️ [retro] #$N: gh could not read the PR — branch cleanup skipped for it (re-run once gh is reachable)." >&2
    continue
  fi
  PLAN=$(printf '%s' "$BLOB" | python3 "$H" branch-plan --default-branch "$DEFAULT_BRANCH")
  BR=$(printf '%s' "$BLOB" | jq -r '.headRefName // empty')
  RPLAN=$(printf '%s' "$PLAN" | jq -r '.remote')
  LPLAN=$(printf '%s' "$PLAN" | jq -r '.local')
  TIPOK=$(printf '%s' "$PLAN" | jq -r '.tip_matches')
  DETAIL=$(printf '%s' "$PLAN" | jq -r '.detail')

  # A merged parent's branch can be the base of an open child PR — leave it, name the child.
  if [ -n "$BR" ]; then
    # Fail CLOSED: a gh error (rate limit, network) must not read as "no dependents" — that is the
    # exact case this guard exists for, and it would delete the base out from under a stacked child.
    if ! DEPS=$(gh pr list --state open --base "$BR" --json number --jq '[.[].number] | map("#" + tostring) | join(" ")' 2>/dev/null); then
      echo "⚠️ [retro] #$N: could not check whether open PRs are based on '$BR' (gh failed) — branch left in place." >&2
      continue
    fi
    if [ -n "$DEPS" ]; then
      echo "⚠️ [retro] #$N: '$BR' is the base of open PR(s) $DEPS — branch left in place so they are not retargeted/closed under you." >&2
      continue
    fi
  fi

  case "$RPLAN" in
    delete)
      # Second line of defence behind the helper's long-lived-name list: ask GitHub. Fail CLOSED — an
      # unanswered question is not "unprotected".
      PROT=$(gh api "repos/{owner}/{repo}/branches/$BR" --jq '.protected' 2>/dev/null)
      OID=$(printf '%s' "$BLOB" | jq -r '.headRefOid // empty')
      if [ "$PROT" != "false" ]; then
        echo "⚠️ [retro] #$N: remote $BR left in place — GitHub did not confirm it is unprotected (protected=${PROT:-unknown})." >&2
      elif [ "$REPO_MATCH" != "yes" ]; then
        echo "⚠️ [retro] #$N: remote $BR left in place — 'origin' does not match the repo gh resolved PR #$N in." >&2
      else
        # Fully-qualified ref + a lease on the exact tip the PR merged: a push that landed between
        # the check and now makes this fail instead of discarding commits nobody reviewed.
        git push origin --force-with-lease="refs/heads/$BR:$OID" ":refs/heads/$BR" 2>/dev/null \
          && echo "[retro] #$N: deleted remote branch $BR (was ${OID%${OID#???????}}; restorable from that SHA)." \
          || echo "[retro] #$N: could not delete remote $BR (moved, protected, or no permission); left in place." >&2
      fi ;;
    gone)         echo "[retro] #$N: remote branch $BR already gone (auto-deleted on merge?)." ;;
    moved)        echo "⚠️ [retro] #$N: remote $BR left in place — $DETAIL (pushed after the merge)." >&2 ;;
    skip-fork)    echo "[retro] #$N: fork PR — its head branch lives on the contributor's repo; nothing to clean up on origin." ;;
    skip-default) echo "[retro] #$N: head is the default branch — nothing to delete." ;;
    skip-long-lived) echo "[retro] #$N: head '$BR' looks like a long-lived branch (release/develop/…) — never deleted from here." ;;
    *)            echo "⚠️ [retro] #$N: remote branch left in place (${RPLAN}${DETAIL:+: $DETAIL})." >&2 ;;
  esac

  case "$LPLAN" in
    delete|current)
      if [ "$LPLAN" = "current" ]; then
        # Checked out in THIS worktree: try to step off first. In a linked worktree the default
        # branch is usually checked out in the primary one, so this can fail — then it is left.
        if ! git checkout "$DEFAULT_BRANCH" >/dev/null 2>&1; then
          echo "⚠️ [retro] #$N: local $BR is checked out here and '$DEFAULT_BRANCH' is not available to switch to (another worktree, or a dirty tree) — left in place." >&2
          continue
        fi
      fi
      # Safe delete only. `-d` refuses a squash-merged branch even though §2 proved the PR merged.
      if git branch -d -- "$BR" >/dev/null 2>&1; then
        echo "[retro] #$N: deleted local branch $BR."
      else
        echo "⚠️ [retro] #$N: local $BR LEFT BEHIND — 'git branch -d' refuses (a squash/rebase merge isn't visible to git as merged). Local tip equals the merged head: ${TIPOK}. Delete it by hand once you've checked it; this skill never force-deletes." >&2
      fi ;;
    absent)      echo "[retro] #$N: no local branch $BR." ;;
    worktree:*)  echo "⚠️ [retro] #$N: local $BR is checked out in another worktree (${LPLAN#worktree:}) — skipped. Archive or remove that worktree, then delete the branch." >&2 ;;
    skip-*)      : ;;
    *)           echo "⚠️ [retro] #$N: local branch left in place (${LPLAN}${DETAIL:+: $DETAIL})." >&2 ;;
  esac
done <<EOF
$(printf '%s' "$NUMS" | tr -s ' ,\n' '\n')
EOF
```

Note this often runs inside a **linked git worktree** — if the default branch is checked out in
the primary worktree, a `current` verdict cannot be acted on and takes the "left in place" path
(which is why §5's verdict must reflect what was actually deleted, not assume it).

**Take it off their list.** A record in this repo leaves the "Waiting on you" list when its branch merges. One in a profile's docs folder doesn't, because nobody merges that. So when `record.py path` (`${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/record.py`) names a file outside this repo, run `record.py list`, and in the record of each branch in `MERGED` set the `Next:` line to `Next: merged in #<number>` and delete its `Waiting:` lines that are done.

## 5. Archive-safety verdict — the answer to "safe to archive?"

The verdict covers **every PR in the group**, including the ones §2 left out. **Do NOT print a
blanket success string**: §4 has failure paths that fall through to here (in a batch of squash
merges, `-d` refuses *most* branches), so a fixed "✅ … branches cleaned" can contradict a warning
printed seconds earlier. Assemble it from three inputs:

1. **Git state (deterministic, from the helper)** — any uncommitted / unpushed / stray-untracked
   work archiving *this worktree* would lose. It names each reason and never deletes anything:
   ```sh
   H="${CLAUDE_PLUGIN_ROOT}/skills/retro/lib/merge-status.py"
   [ -f "$H" ] || { echo "⚠️ BLOCKER: retro helper not found at $H — reinstall the flow plugin." >&2; exit 1; }
   python3 "$H" archive-check    # prints `safe` (exit 0) or `not-safe: <reason(s)>` (exit 1)
   ```
2. **Branch cleanup (from §4, which you just ran)** — per PR, did §4 delete the local and remote
   branches, or leave them (squash-merge refusal, another worktree, moved remote, open dependent)?
   Name *which* branch and *why*.
3. **PRs not closed out (from §2)** — each `CLOSED` or still-open PR is a `🚫` item by itself.
   Likewise, if §1b said `N more merged PR(s) beyond the cap`, the group is not complete: that is a
   `🚫` item (`N more merged PRs waiting — re-run`), never a ✅.

**Assemble:** print `✅ safe to archive` ONLY when ALL hold — git state `safe`; §4 left no local
branch behind for a PR in `MERGED`; and §2 left nothing out. Otherwise print
`🚫 not fully closed out —` and each SPECIFIC leftover with its PR: the git-state reason(s);
`local branch <name> (#N) left in place — <why>`; `#N still open / closed unmerged`.
**Never claim a step happened that didn't.**

### 5b. Advance the retro watermark (default-group runs only)

Move the per-repo watermark past this group so the next bare `/flow:retro` starts after it —
**only** when this run's group was the **default** one (not an explicit list) **and** §2 left
nothing out **and** §1b did not warn that the page of merged PRs was full (a full page can omit an
older-created PR, and advancing would drop it for good). Not advancing costs only a harmless,
idempotent re-pick. An explicit-list run never moves it: a hand-picked subset says nothing about
the PRs it skipped. Skip this block otherwise.

```sh
H="${CLAUDE_PLUGIN_ROOT}/skills/retro/lib/merge-status.py"
NUMS='<MERGED from §2, space-separated>'
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)
WM="$HOME/.claude/plugins/data/flow/last_retro.json"
CLOSED_JSON=$(while read -r N; do [ -n "$N" ] && gh pr view "$N" --json number,mergedAt 2>/dev/null; done <<EOF
$(printf '%s' "$NUMS" | tr -s ' ,\n' '\n')
EOF
)
[ -n "$REPO" ] && printf '%s' "$CLOSED_JSON" | jq -s '.' | python3 "$H" advance --watermark-file "$WM" --repo "$REPO"
```

## 6. Hand off

**Lead with the verdict.** The reader's question at this moment is one question — "am I done?" —
so answer it on the first line, before any detail: `✅ #151 #153 #154 closed out — nothing left.`
or `🚫 9 merged — 3 local branches left behind: <names>`. The 🚫 list names **actions the human
must take**, not steps that ran.

Then the detail block — **one line per PR** where the answer differs by PR (merge status, branch
outcome), **one line** where the step ran once for the group (the feedback synthesis, the git
state), each reflecting what ACTUALLY happened this run. List what §3 proposes to prune, if
anything. **Do not merge anything.**

**Say what the second looks cost.** Run this and put what it prints in the detail block: one line while it is only a count, and from
the tenth look on, the rate, the tokens and where they come from.

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" looks
```

If it says they weren't counted, pass the records in the way it says, or report "not counted", never "none". When it recommends cutting
back, that is §7's recommendation, unless they already said to keep it.

End with §7's question.

## 7. The question about flow itself: once per run

Ask it once, for the whole group, never per PR, as the last line of the hand-off:

> Anything about flow itself that should change?

If the session showed something, such as a check that stopped the wrong thing or a finding the
person overruled, add the strongest one as your recommendation, so that "yes" is enough. No answer
is a no: don't ask again, and save nothing for later.

**On a yes, find out where the lesson may go:**

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sanitize_tokens.py" where
```

- **`PR`:** this is flow itself. Make the pull request below.
- **`PAGE`:** the lesson stays on the profile's page, below, and there is no PR. The exception is a page that says lessons go to flow,
  or whose `commit:` rule lets flow into the repo: then make the PR, with that line as the allowance (below). In doubt, it stays.
- **`ASK`:** flow can't be certain whose project this is. Give the reason and ask: send this lesson to flow in public, put it on the page
  the reason names, or set up a profile first (`/flow:doctor setup`)? Never decide it yourself, however public the project looks. A yes
  to "in public" is the allowance (below).

### On the profile's page

Open the page. Put the lesson under one heading, `## Adjustments`, by the rule in `documentation` § "Consolidate before you add":
sharpen a line that is there before you add one. A line is a bullet that says what flow should do differently here, and at which step.
The page is private, so it can name things.

A line there can't fix a bug in flow's own code. Write that as `- Known issue: <what goes wrong>. Until it's fixed: <the workaround>.`

Read the page back and show the person the line. If you can't edit the page, give them the line to paste and say it isn't saved.
**When they say to send one to flow,** now or at a later retro, make the PR, with their words as the allowance.

### A pull request against flow

**Make one short PR against flow.** Flow is public and this project may not be, so nothing in that PR may show where the lesson
came from.

1. **Write a brief for a stranger**: what flow does now, what it should do, and why, with an
   invented example if one helps. No name, path, link, code or quote from this project.
2. **Check the brief and get a clone of flow.** Run this here, because the names to keep out come
   from this repo. Add `--name <word>` for each product, customer or person git
   can't know about. **The allowance** is a file: write the page's line or the person's words to it with your file tool, never on a
   command line, and put its path in `SAID`. Without one this refuses, except in flow itself.
   ```sh
   SAID=''
   D=$(mktemp -d)
   cat > "$D/brief.md" <<'EOF'
   <the brief>
   EOF
   T="${CLAUDE_PLUGIN_ROOT}/scripts/sanitize_tokens.py"
   python3 "$T" checkout "$D/flow" --brief "$D/brief.md" --upstream "$SAID" && echo "$D"
   ```
   If it says this project is flow itself, there is nothing to hide: do step 3 on a branch here.
3. **Have a fresh agent build and ship it.** Give it the path to the brief and the clone, and
   nothing else from this conversation: `/flow:ship` reads the conversation for feedback, and this
   one is about the other project. If you can't start one, do it yourself from the brief alone. Tell it:
   - Work only in the clone, and start every command with `cd <clone> &&`. The project settings
     `/flow:ship` prints at the top may be the other project's; the clone's `flow.config.json` is
     the one that counts.
   - Branch, make the change as the clone's `CLAUDE.md` asks, and record the person's yes as the
     plan's approval. No right to push? `gh repo fork --remote` first.
   - Open the PR with `/flow:ship`, which sends `gh` the title it checked. Never merge it.
   - Every push is checked, and so are the PR's title and text. When a check refuses, say it
     another way; for a commit's author, set the clone's `user.email` to a GitHub noreply address.
     Never pass `--no-verify`, and never turn the hook off.
   - `NOT CHECKED` means the check could not run. Stop and report it.
4. **Hand back** the PR link with the brief under it. The check reads names, not meaning, so the
   person should see what was said. `--allow <word>` lets an ordinary word through; use it only
   when the person says that word is fine.

## Gotchas

- **Merge queue = wait, not fail.** The single most important behavior: a queued-but-unlanded
  PR is `open` → poll, never `terminal`. Only a `CLOSED`-unmerged PR fails loud — and in a group it
  fails *that PR*, not the run.
- **One run, one group.** Never loop the whole skill per PR.
- **This skill is model-invocable; the AUTO-INVOCATION clause is the only thing saying when.**
  The merge gate bounds *what* it can touch (merged PRs only), but nothing mechanical stops a
  premature call — only the clause does. Do not fire it at the end of `/flow:ship` (the PR is open)
  or in anticipation of a merge. If it was invoked early, §2 will report the PR `still open` and
  change nothing; say so and stop.
- **`git branch -d`, never `-D` — and expect `-d` to refuse after a squash merge.** The safe delete
  is a backstop even after the merge check. Left-behind local branches are reported, not forced.
- **A remote head is deleted only if its tip equals the PR's `headRefOid`.** "The PR merged" is not
  enough: commits pushed after the merge were never reviewed.
- **Skip and name, don't fight, a branch checked out elsewhere.** Another worktree's checkout is
  not this skill's to disturb.
- **Idempotent.** A re-run after a partial close-out is safe: a lesson already kept is matched, and a
  branch delete is skipped if already gone.

## Config slots used

| Slot | Default | Used in |
|---|---|---|
| `flow.config.json.postMergeWaitSeconds` | `150` (`0` = fail-fast) | §2 merge-detect poll cap (one cap for the whole group) |
| `flow.config.json.defaultBranch` | `git symbolic-ref` → `main` | §1b default group, §4 cleanup target |
