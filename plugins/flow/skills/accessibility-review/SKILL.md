---
name: accessibility-review
description: >
  Cold-reads the current workspace diff vs the project's default branch
  for accessibility issues: semantic HTML, keyboard navigation, focus
  management, ARIA labels, color contrast (WCAG 2.1 AA), reduced-motion
  support, screen-reader announcements, zoom/responsive behavior, form
  labeling. Returns BLOCKER / NIT / FOLLOW-UP findings. Use during
  /flow:ship's final-pass review, on demand for any UI change, or when
  the user says "a11y", "accessibility review", or similar. Honors
  `flow.config.json.uiSurface`: if `false`, exits early with a clean
  "no UI surface declared" message. Invokable directly by the user
  (`/flow:accessibility-review`) or programmatically by `/flow:ship`
  via the Skill tool.
allowed-tools: Read, Glob, Grep, Bash, Agent
---

# Accessibility review

Cold-read the workspace diff for accessibility issues. Target: **WCAG 2.1 AA** for a web app rendered in modern browsers (or the project's stated user-agent baseline if different — check the spec). This skill is invoked by `/flow:ship` as a final pass and can be invoked directly.

## When to invoke

- `/flow:ship` invokes this automatically as one of the two final-pass reviews.
- The user asks for an "accessibility review" or "a11y check".
- Any UI change ships — new component, new interaction, new modal/popover, new keyboard shortcut, new visual state.

Skip if the diff is non-UI (data layer, build config, doc-only).

## Project context (resolved at invocation)

- Project config: !`cat flow.config.json 2>/dev/null || echo "(no flow.config.json — using built-in defaults)"`
- UI surface declared: !`cat flow.config.json 2>/dev/null | jq -r 'if .uiSurface == false then "FALSE (skip a11y review)" else "TRUE (run review)" end' 2>/dev/null || echo "TRUE (default — no flow.config.json found)"`
- Default branch: !`git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@' || cat flow.config.json 2>/dev/null | jq -r '.defaultBranch // "main"' 2>/dev/null || echo "main"`
- Design-language doc (for context): !`R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }; [ -f "$R" ] && sh "$R" designLanguagePath dev-docs/design-language.md || echo "⚠️ [resolve-doc-slot] not found — designLanguagePath was NOT resolved, so this run has NO designLanguagePath context. Reinstall the flow plugin."`
- Feedback doc (for context): !`R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }; [ -f "$R" ] && sh "$R" feedbackPath dev-docs/feedback.md || echo "⚠️ [resolve-doc-slot] not found — feedbackPath was NOT resolved, so this run has NO feedbackPath context. Reinstall the flow plugin."`
- History doc (this PR's entry goes here): !`R="${CLAUDE_PLUGIN_ROOT}/lib/resolve-doc-slot.sh"; [ -f "$R" ] || { [ -f plugins/flow/.claude-plugin/plugin.json ] && grep -q '"name": *"flow"' plugins/flow/.claude-plugin/plugin.json 2>/dev/null && R=plugins/flow/lib/resolve-doc-slot.sh; }; [ -f "$R" ] && sh "$R" historyPath dev-docs/history.md || echo "⚠️ [resolve-doc-slot] not found — historyPath was NOT resolved, so this run has NO historyPath context. Reinstall the flow plugin."`

## 0. Preflight — `jq` required (BLOCKING)

The `uiSurface` gate below and every `flow.config.json` slot read (`defaultBranch`,
`a11yFilePatterns`→`uiFilePatterns`, design-language + feedback paths) depend on `jq`. If
it is absent, each read silently falls back to a default — worst of all `uiSurface` reads
as TRUE, so a project that declared `uiSurface: false` gets reviewed anyway, and the scan
scopes the wrong files. Silent wrong-scope masquerades as a real review. Fail fast, same
shape as `/flow:ship` Step 1.5 (FB-0009). See `dev-docs/research/jq-absence-handling-2026-06.md`.

```sh
MISSING=""
command -v jq >/dev/null 2>&1 || MISSING="$MISSING jq"
if [ -n "$MISSING" ]; then
  MISSING_TRIMMED=$(echo "$MISSING" | sed 's/^ //')
  echo "⚠️ BLOCKER: /flow:accessibility-review requires $MISSING_TRIMMED (missing on PATH)." >&2
  echo "   Install: brew install$MISSING (macOS) | apt install$MISSING (Debian/Ubuntu) | https://jqlang.org (jq)" >&2
  exit 1
fi
```

## 0.1. Honor uiSurface=false (project-wide gate)

If `flow.config.json.uiSurface` is `false`, exit early with this message and stop:

```
✅ Project declares uiSurface: false. Accessibility review skipped — no UI surface to audit.
   If this is wrong, set "uiSurface": true in flow.config.json.
```

This lets backend-only projects (CLI tools, libraries, build systems) declare a11y N/A without false-positive findings.

## 1. Save the diff (with per-diff non-UI early-exit)

```sh
# Resolve default branch via the 3-tier fallback chain with [ -z ] guards
# (NOT the pipe-OR form; see /flow:ship Step 1a + FB-0008 lesson).
BASE=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@')
[ -z "$BASE" ] && BASE=$(jq -r '.defaultBranch // "main"' flow.config.json 2>/dev/null)
[ -z "$BASE" ] && BASE=main

# Per-diff a11y-surface detection (PR D / FB-0007). Pairs with the project-wide
# uiSurface=false gate above — that gate catches non-UI PROJECTS; this gate catches
# docs-only PRs in UI-surface PROJECTS.
#
# SLOT RESOLUTION (FB-0079): a11yFilePatterns → uiFilePatterns → built-in default.
# This review asks "does the diff touch something with an ACCESSIBILITY SURFACE?",
# which is NOT the same question /flow:verify-build's visual-significance predicate
# asks ("does this change what the app DRAWS?"). A file can have one and not the
# other — a store that builds the string a screen reader announces has an a11y
# surface but no render path; a mock-data file that decides a chart's shape has a
# render path but no a11y surface. Set a11yFilePatterns to scope THIS review
# independently; leave it unset and the shared uiFilePatterns still applies exactly
# as it did before the split. The Python side of this chain is
# verify-build/lib/file_patterns.py; the two are held together by an eval, not by this
# comment (see the NOTE below).
#
# Default covers TSX/JSX/Vue/Svelte/Astro/MDX/CSS/SCSS/Sass/Less/HTML/template files
# (extension-only — the prefix-with-extension branch was redundant, since any file
# matching the prefix-form also matches the extension-only form).
#
# SHARED-EXTENSION LANGUAGES (Swift .swift, Kotlin .kt): UI and non-UI code share one
# extension, so an extension-only pattern (\.swift$) mislabels data-layer code as UI and
# false-triggers this review on headless PRs. Scope to conventional UI dirs instead,
# e.g. (^|/)(App|Views|DesignSystem)/.*\.swift$.
# Resolve the SLOT NAME first, then look the value up by it — so the precedence
# rule exists in exactly one expression. (An earlier cut spelled the rule twice,
# once per variable, in two different jq dialects.)
#
# NOTE the explicit non-empty filter rather than the shorter `.a // .b // empty`:
# jq's `//` only falls through on null/false, so an a11yFilePatterns set to ""
# would skip uiFilePatterns and land on the built-in default — diverging from
# file_patterns.resolve(), which treats "" as unset and falls through. This is not
# a comment-enforced contract: run_visual_significance_evals.py extracts the
# UI_PATTERN_SRC expression BELOW from this file and asserts it agrees with
# resolve() on every config shape, so a drift here fails CI.
# flow:jq-slot-resolution — extracted + parity-checked by run_visual_significance_evals.py.
# The `type == "string"` guard is load-bearing, not defensive: jq counts [], {} and 0
# as "!= \"\"" while Python's truthiness does not, so without it a hand-edited array
# value makes the a11y gate resolve one slot while the audit resolves another — the
# exact wrong-ruler failure this split exists to remove.
UI_PATTERN_SRC=$(jq -r '. as $c | (["a11yFilePatterns","uiFilePatterns"] | map(select(($c[.] | type) == "string" and $c[.] != "")) | first) // "built-in default"' flow.config.json 2>/dev/null)
[ -z "$UI_PATTERN_SRC" ] && UI_PATTERN_SRC="built-in default"
# Pure lookup — carries no precedence logic. "built-in default" is not a real key,
# so it yields empty and the [ -z ] fallback below supplies the default pattern.
UI_PATTERN=$(jq -r --arg s "$UI_PATTERN_SRC" '.[$s] // empty' flow.config.json 2>/dev/null)
[ -z "$UI_PATTERN" ] && UI_PATTERN='\.(tsx|jsx|vue|svelte|astro|mdx|css|scss|sass|less|html|njk|hbs|ejs)$'

# Validate the regex before using it. Invalid regex → empty result → silent skip
# (FB-0008 class). Capture grep's raw exit code; exit 2 means regex error.
echo "" | grep -qE "$UI_PATTERN" 2>/dev/null
GREP_RC=$?
if [ "$GREP_RC" -gt 1 ]; then
  echo "⚠️ [a11y-review] flow.config.json.$UI_PATTERN_SRC is invalid as an extended regex (grep exit $GREP_RC); falling back to default." >&2
  UI_PATTERN='\.(tsx|jsx|vue|svelte|astro|mdx|css|scss|sass|less|html|njk|hbs|ejs)$'
  UI_PATTERN_SRC="built-in default"
fi

# Three checks (not two): committed + uncommitted-modified + untracked. The uncommitted-
# modified check catches the 'iterate locally, then ship' loop that the two-check form
# missed (work-in-progress UI files weren't seen by the reviewer).
UI_FILES_IN_DIFF=$(git diff "origin/$BASE..HEAD" --name-only 2>/dev/null | grep -E "$UI_PATTERN" || true)
UI_MODIFIED=$(git diff HEAD --name-only 2>/dev/null | grep -E "$UI_PATTERN" || true)
UNTRACKED_UI=$(git ls-files --others --exclude-standard 2>/dev/null | grep -E "$UI_PATTERN" || true)
if [ -z "$UI_FILES_IN_DIFF" ] && [ -z "$UI_MODIFIED" ] && [ -z "$UNTRACKED_UI" ]; then
  echo "[a11y-review] STATUS: SKIPPED — no UI files in diff (committed+uncommitted+untracked). Pattern: $UI_PATTERN (from $UI_PATTERN_SRC). Override via flow.config.json.a11yFilePatterns (scopes this review only) or .uiFilePatterns (shared with visual-significance)."
  exit 0
fi

# Canonical repo-local scratch idiom — keep in sync with scripts/flow_scratch.py
# (pinned by evals/run_scratch_isolation_evals.py). NOT /tmp: that is one global
# namespace shared with every other project on the machine, so a concurrent session
# on another repo clobbers this reviewer's input (FB-0082).
FLOW_ROOT=$(git rev-parse --show-toplevel 2>/dev/null)
[ -n "$FLOW_ROOT" ] && FLOW_SCRATCH="$FLOW_ROOT/.flow" || FLOW_SCRATCH="${TMPDIR:-/tmp}/flow-detached"
# SECURITY (CWE-59): refuse to write scratch through a symlink. `.flow` is an ordinary
# repo path with none of git's .git/.gitmodules special-casing, so an untrusted clone can
# ship `.flow` as a symlink; `mkdir -p` on an existing symlink-to-dir exits 0 and FOLLOWS
# it, so every write below would land in an attacker-chosen directory outside the repo
# (e.g. truncating a `.gitignore` in ~ or a sibling repo). Moving the sink into
# repo-controlled namespace is what introduced this, so the guard ships with it.
if [ -L "$FLOW_SCRATCH" ]; then
  echo "⚠️ BLOCKER: $FLOW_SCRATCH is a symlink — refusing to write flow scratch through it, because writes would land outside the repo (CWE-59). Replace it with a real directory." >&2
  exit 1
fi
mkdir -p "$FLOW_SCRATCH"
# Self-ignore so flow never dirties the consumer's git status. Written HERE, not only
# in flow_scratch.py: the shell sites do their own mkdir and never call the Python
# helper, so a gitignore created only there would never exist in production.
find "$FLOW_SCRATCH" -maxdepth 1 -type l -exec rm -f {} +   # a cloned branch can plant links here, and writes follow them
[ -f "$FLOW_SCRATCH/.gitignore" ] || printf '# Created by flow. Ephemeral scratch; never committed.\n*\n' > "$FLOW_SCRATCH/.gitignore"
FLOW_BR=$(git branch --show-current 2>/dev/null); FLOW_HEAD=$(git rev-parse --short HEAD 2>/dev/null)
printf '# flow-review-context repo=%s branch=%s head=%s base=origin/%s\n' \
  "$FLOW_ROOT" "$FLOW_BR" "$FLOW_HEAD" "$BASE" > "$FLOW_SCRATCH/a11y-diff.patch"
{ git diff "origin/$BASE..HEAD"; git diff HEAD; } >> "$FLOW_SCRATCH/a11y-diff.patch"
git ls-files --others --exclude-standard > "$FLOW_SCRATCH/a11y-untracked.txt"
```

## 2. Run focused greps

These surface mechanical patterns the model reviewer often misses:

```sh
git diff "origin/$BASE..HEAD" | grep -nE '<div[^>]*onClick|<span[^>]*onClick' || true
git diff "origin/$BASE..HEAD" | grep -nE 'tabIndex\s*=\s*\{?-?[2-9]' || true
git diff "origin/$BASE..HEAD" | grep -nE 'role=["'\'']button["'\'']' || true
grep -rEn 'prefers-reduced-motion' --include='*.{css,scss,less}' . 2>/dev/null | head -5 || true
```

Treat survivors AND absences (e.g. new animations with no `prefers-reduced-motion` check anywhere in the codebase) as candidate findings.

## 3. Launch the a11y reviewer

Single `Agent` call with `subagent_type: Explore`. Cap at ~1000 words. Prompt scaffold:

> You are a staff accessibility engineer cold-reading a diff. Target: WCAG 2.1 AA in modern web browsers (or the project's stated baseline — check the spec doc if accessible). The project's tech stack and product domain are documented in the spec doc and `flow.config.json`; read those first to ground your audit.
>
> **Inputs:**
> - Diff: `<repo-root>/.flow/a11y-diff.patch`
> - Untracked files (Read in full): `<repo-root>/.flow/a11y-untracked.txt`
> - Design-language doc (path injected above; may be absent — many projects don't have one)
> - Feedback doc (path injected above; may be absent)
>
> **Hunt for:**
> 1. **Semantic HTML** — `<div onClick>` / `<span onClick>` for interactive elements (should be `<button>` or `<a>`). Heading hierarchy gaps (h1 → h3 skipping h2). Lists not using `<ul>`/`<ol>`. Forms without labels.
> 2. **Keyboard navigation** — Every interactive element reachable via Tab? Logical tab order? Custom keyboard shortcuts conflict with browser/AT defaults (e.g. blocking `/` or Cmd+F)? Escape closes modals/popovers? Enter/Space activate buttons?
> 3. **Focus management** — Modal/popover traps focus on open and restores on close? Focus rings visible on all focusable elements (no `outline: none` without a replacement)? Newly mounted content receives focus when appropriate?
> 4. **ARIA & screen reader** — Icon-only buttons have `aria-label`. Live regions for dynamic content (saves, errors). `aria-expanded` on disclosure controls. No redundant or wrong ARIA roles.
> 5. **Color contrast** — Text vs background meets 4.5:1 (or 3:1 for large text / UI components). If the project has a design-language doc, check muted colors / quiet text against background tokens. State indicators (focus, hover, selected) distinguishable without color alone.
> 6. **Reduced motion** — Animations and transitions respect `prefers-reduced-motion: reduce`. Check stylesheets for media queries; absence is a finding for any new animation.
> 7. **Renderer accessibility** — Headings produce real heading tags. Images have alt text. Links describe their destination. Code blocks have a language label where useful.
> 8. **Zoom & responsive** — Layout holds at 200% browser zoom and at a narrow window (< 600px). No overflow that hides interactive elements.
> 9. **Form & input** — Inputs have associated `<label>` (visible or `aria-labelledby`). Placeholders are not labels. Error states are announced to AT, not just visually colored.
>
> **Tag every BLOCKER with a resolution-confidence axis** (orthogonal to severity) — it decides whether the agent fixes in-tree or routes the finding to ship's manifest triage (Step 7a.5), which turns it into a decision the human can answer — or, when it needs an action outside the session, a draft PR:
> - `[auto-fixable]` — single clear fix, mechanically verifiable afterward (e.g. add the missing `aria-label`, swap `<div onClick>` for `<button>`).
> - `[decision-required]` — more than one valid fix (a design/markup-structure choice — e.g. reordering the DOM to fix tab order when several orderings are valid), needs a visual/design judgment call, or can't be auto-fixed with confidence (e.g. a contrast failure whose fix is a palette decision). **Default to `[decision-required]` when unsure** — over-escalating is safe.
>
> **Output format**, grouped by severity:
> ```
> ## BLOCKER
> - [auto-fixable|decision-required] <description> — `path:line` — WCAG criterion if applicable — suggested fix. For [decision-required]: candidate fixes + what human/design input is needed.
>
> ## NIT
> - <description> — `path:line` — suggested fix
>
> ## FOLLOW-UP
> - <description> — why deferred — proposed owner/horizon
> ```
>
> Bar: WCAG 2.1 AA is the floor, not the ceiling. **Honesty over polish** — if a category has nothing of consequence, say so.

## 4. Triage and act

When invoked standalone (not via `/flow:ship`):

- **BLOCKER `[auto-fixable]`** — fix in workspace. Re-run typecheck via `flow.config.json.typecheckCmd` (loud-warning fallback if unset). Manually verify keyboard nav for the fix where applicable.
- **BLOCKER `[decision-required]`** — do **not** best-effort it; surface candidate fixes + the design/human input needed. (Via `/flow:ship`, this routes to the draft-PR manifest — accumulated at Step 2, triaged at Step 7a.5, and, if still unresolved, carried into the Step 8 decision list.)
- **NIT** — fix if cheap.
- **FOLLOW-UP** — capture in this PR's own history entry (the History doc under Project context) under `### Follow-ups`. **Never only in the PR body.**

## 5. Report

Same convention as `/flow:security-review`: standalone → user; via `/flow:ship` → return findings.

## Gotchas

- **Contrast must include hover/focus states**, not just resting state. A muted resting color that becomes invisible on hover is still a finding.
- **Tab order follows DOM order**, not visual order. A grid-laid-out toolbar may tab in an unexpected sequence.
- **`prefers-reduced-motion` is not optional** — it's a user preference exposed by every modern OS. Any transition longer than ~150ms or any non-essential animation must check it.
- **Icon-only buttons need `aria-label`**, but the label should describe the **action**, not the icon ("Open menu", not "Three dots").
- **Reviewers can be confidently wrong.** Spot-check before fixing — especially contrast claims, which depend on the exact rendered color.
- **Don't add ARIA when semantic HTML works.** `<button>` beats `<div role="button" tabindex="0" onKeyDown=...>` every time.

## Config slots used

| Slot | Default | Used in |
|---|---|---|
| `flow.config.json.uiSurface` | `true` | Step 0.1 (skip-early gate) |
| `flow.config.json.defaultBranch` | `git symbolic-ref` → `main` | Step 1 (diff base) |
| `flow.config.json.typecheckCmd` | unset → loud warning | Step 4 (post-fix re-check) |
| `flow.config.json.designLanguagePath` | `dev-docs/design-language.md` | Project context (optional doc) |
| `flow.config.json.feedbackPath` | `dev-docs/feedback.md` | Project context — file or one-file-per-entry directory |
| `flow.config.json.historyPath` | `dev-docs/history.md` | Step 4 (FOLLOW-UP routing) |
