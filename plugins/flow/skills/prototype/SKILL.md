---
name: prototype
description: >
  The prototype phase and human gate 1 (D1 Phase 2, FB-0081/FB-0113/FB-0114).
  For a UI-surface change, the human's FIRST decision point becomes a
  prototype they can look at rather than a plan they have to read. Writes
  the design brief, runs /flow:review-brief over it, produces and
  self-evaluates an HTML prototype, presents it with the click-to-pin
  annotation layer, and captures the human's approval as a checkable
  record. Iterative and cheap by design: no ship pipeline, no evals, no
  doc synthesis. Never approves on the human's behalf, never merges.
  Trigger phrases: "/flow:prototype", "prototype this", "let's prototype
  before planning".
disable-model-invocation: false
allowed-tools: Read, Write, Edit, Bash, Agent, Skill
---

# Task: prototype first, then let the human approve a look — not a description of a look

This is D1's answer to a specific complaint (`dev-docs/roadmap.md` § Designer-signal track): *"I feel like I'm spending too much time approving things … too in the technical weeds for me to really understand. A lot of the messages I come to are too long and I don't really read them and I just end up approving anyway."* An approval that wasn't read is worse than no gate — it launders an unreviewed decision as a reviewed one.

So for a UI-surface change the gate **moves**. It does not multiply.

> **The invariant, and you are the part of the loop that holds it: exactly ONE pre-execution human gate, always.** Prototype approval XOR plan approval. Never both — that is the ceremony this removes. Never neither — that is a gate silently deleted. And a plan always exists before Execute.

**Iteration is the point.** No ship pipeline, no evals, no doc synthesis, no commits, no PR. The six-round annotation-layer rebuild is the reference case. If you find yourself running `/flow:ship`, `/flow:review`, `/simplify`, an eval harness, or writing a history entry, you have left this phase.

## 0. No jq required — and that is deliberate

Most config-reading flow skills fail loud on a missing `jq`, because they read `flow.config.json` through it and a silent degradation to hardcoded defaults would mean acting on the wrong config. **This skill reads no config in shell.** `prototype-gate.py` parses `flow.config.json` with Python's stdlib `json`, so there is no jq dependency to guard — and adding a guard for a tool this skill never invokes would be ceremony that implies a dependency it does not have.

The engine still refuses to guess: an unreadable `flow.config.json` yields `config_state: malformed` and **fails closed to the classic plan gate**, because `uiSurface` and `role` are then unknown and a human gate must not move on a guess. An *absent* config is different and legitimate — flow's documented defaults apply.

## 1. Resolve the repo root and the scratch home

```sh
ROOT=$(git rev-parse --show-toplevel 2>/dev/null)
{ [ -n "$ROOT" ] && [ -d "$ROOT" ]; } || ROOT="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$ROOT" ] || ! cd "$ROOT" 2>/dev/null; then
  echo "[prototype] ROOT-UNRESOLVED — the repo could not be located from cwd $(pwd); flow.config.json was not read, so the pre-execution gate CANNOT be resolved. This is not a clean pass. Re-run from the repo root, or set CLAUDE_PROJECT_DIR."
  exit 0
fi
FLOW_SCRATCH="$ROOT/.flow"
if [ -L "$FLOW_SCRATCH" ]; then
  echo "⚠️ BLOCKER: $FLOW_SCRATCH is a symlink — refusing to write flow scratch through it (CWE-59)." >&2
  exit 1
fi
mkdir -p "$FLOW_SCRATCH"
find "$FLOW_SCRATCH" -maxdepth 1 -type l -exec rm -f {} +   # a cloned branch can plant links here, and writes follow them
[ -f "$FLOW_SCRATCH/.gitignore" ] || printf '# Created by flow. Ephemeral scratch; never committed.\n*\n' > "$FLOW_SCRATCH/.gitignore"
SLUG=$(git branch --show-current 2>/dev/null | tr '/' '-' | tr -cd 'A-Za-z0-9._-'); [ -n "$SLUG" ] || SLUG="detached"
PROTO_DIR="$FLOW_SCRATCH/prototypes/$SLUG"
mkdir -p "$PROTO_DIR"
echo "PROTO_DIR=$PROTO_DIR"
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py arming --config "$ROOT/flow.config.json"
```

If `ROOT-UNRESOLVED` prints, **stop** and report it.

Read the `arming` verdict. `armed: false` means the project declares **no UI surface** — there is nothing to prototype. Say so plainly and hand back to the classic plan gate. Note that a `role: designer` under `uiSurface: false` is reported as **suppressed**, not silently dropped: tell the human their role setting was overridden and why, so a config contradiction surfaces instead of quietly picking a gate.

## 2. Write the design brief

The brief is the first artifact in this loop, and it is **where the trigger's inputs are declared**. Without it the trigger has nothing to read and fails closed to the classic plan gate.

Write it to the canonical path — `.flow/prototypes/<branch-slug>/brief.md`, which `$PROTO_DIR/brief.md` resolves to — or use the path passed as `$ARGUMENTS`. Brief and prototype share one scratch home so a single path resolves both, and `trigger` reads the brief from exactly there. Shape, per `${CLAUDE_PLUGIN_ROOT}/docs/workflow.md` § "D1 design-brief template":

```markdown
**Mode:** feature · **Surface:** visual

1. **Problem** — …
2. **Whose moment** — …
3. **Constraints** — …
4. **Intended scope** — …
5. **Deliberately excluded** — …
6. **Where this pushes past the literal request** — …
```

- **`Mode`** scopes *this phase only* and is **not inherited by the technical plan**, which declares its own. In a brief, `Mode: tiny` means *"this surface does not earn a prototype"* — a copy change, a spacing or token correction, a single-state tweak. It does not relax any classic-path consequence of `tiny`.
- **`Surface`** is `visual` or `non-visual`. `role: designer` implies `visual` when the line is absent. This is declared rather than inferred **on purpose**: before anything is built there is no diff, so nothing can be measured, and a per-run judgment call would be exactly the un-pinnable input this design rejects.
- **Keep it short**: one or two plain sentences a field, so the person reads all of it before the prototype. If it runs long, offer to tighten it. Never block on it.

## 3. Resolve the trigger

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py trigger \
  --brief "$PROTO_DIR/brief.md" --config "$ROOT/flow.config.json"
```

| `path` | What you do |
|---|---|
| `prototype-first` | continue to Step 4 |
| `collapsed` | **stop prototyping.** `Mode: tiny` — the surface does not earn a prototype. No review passes, no prototype. Hand back: the pre-execution gate is **plan approval**, unchanged |
| `classic` | **stop.** Hand back to the classic plan gate, unchanged |

State the resolved gate in **one line** ("This is going to prototype approval, not plan approval — because …"), and keep the raw `reasons[]` available if they ask. A mis-declared `Surface` is the one failure mode this design cannot prevent, so the resolved value must be visible before they commit — but a four-sentence engine dump competes with the gate-1 budget below for the same scarce attention, and loses to it.

## 4. Review the brief before building anything

```
Skill("flow:review-brief") with the brief path as its argument
```

**Tell it what it is reviewing** (`/flow:review-brief` § Call context): the artifact is a **design brief**, the next step on a clean pass is **the prototype phase**, and the caller is **`/flow:prototype`**. It is artifact-neutral and serves a second call site now (`/flow:autoplan`, with a technical plan), so naming these is what keeps its verdict pointed at the right phase. Without them it reports an unspecified next step and says it took the default.

Pass the path explicitly. Without an argument `/flow:review-brief` falls back to scanning the session transcript for a plan-shaped turn — which is the ambiguous state this phase exists to remove.

Resolve every `decision-required` finding **with the human** before prototyping. A brief that solves the wrong problem costs a discarded prototype; a question costs a moment.

## 5. Prototype — iteratively

**Read `flow.config.json.designLanguagePath` before you write any markup.** Build against its tokens, hue tiers, radii and type scale. Step 7 hands that same doc to two reviewers who grade the result by it — using it as a rubric but not as a build input guarantees at least one rework round on every run, spending exactly the attention this phase exists to conserve. If the project has no such doc, **say so in the hand-off**: the prototype is then ungrounded and the human's eye is the only standard, which they should know before they look.

Build an HTML prototype at `$PROTO_DIR/prototype.html`. Self-contained, no build step, openable via `file://`.

**It MUST declare `<meta charset="utf-8">` in its `<head>`.** Not style — a measured defect. A page served without a charset *header* (Python's `http.server` sends none, and that is what `.claude/launch.json` uses) leaves the browser to guess, and Safari on iOS falls back to Latin-1: measured 2026-10-04, a `✓` rendered as `âœ“`. Step 8 then injects the annotation layer into this file, and both that layer's UI and flow's own copy are full of non-ASCII glyphs — so the page the human is asked to approve is the one that garbles. `verify-build/lib/render-report.py` already declares it; an agent-authored prototype is the one surface with nothing enforcing it.

- **Show the states the surface actually has** — empty, loading, error, focus — not only the happy path. Step 7's UX lens grades them, and a prototype that only shows the good case hides the decisions most worth a designer's opinion.
- **Frame a mobile prototype at a realistic viewport.** FB-0113 makes HTML the first build medium for mobile too, so a desktop-width page can pass the feasibility read as an honest proxy while being a poor one. The feasibility read covers native *translation*; it does not cover viewport *fidelity*.

**HTML for the first build on every platform, web and mobile alike** — a human decision (FB-0113), taken deliberately and broader than the web-only option. The cost it accepts is that infeasibility now surfaces *after* a look has been approved, which is exactly why Step 6 is not optional.

Iterate freely. This is the cheap artifact; changing it is the point.

## 6. The feasibility read — asserted, not advisory

Write `$PROTO_DIR/feasibility.md`. **Required unless `platform` is exactly `web`** — including when `platform` is **unset**, which is the default an iOS consumer most commonly ships and therefore the case a hand-kept list of native platforms would silently miss.

It lives in a sibling file, not inside the HTML: an HTML-comment-embedded block is invisible to the human looking at the rendered page — precisely the reader it exists to warn.

**When the prototype IS the delivery medium**, one line is the whole read. Eligible platforms are an **allowlist** — `web`, `library`, `none`, `cli`, `tauri` — so a platform value nobody has considered yet (a future `react-native`, `flutter`, `macos`, `electron`) **cannot** declare its way out of the guard; it is treated as a proxy until someone deliberately adds it here:

```markdown
**Feasibility** — Delivery medium: browser (the prototype is the artifact, not a proxy). No native translation required.
```

**When it is a proxy** (`ios`, `android`, or anything you do not declare otherwise), the full read — and `ios`/`android` **cannot** take the one-line exit:

```markdown
**Feasibility** — this is an HTML proxy of an ios surface; type rendering, motion and system chrome will differ.

- <affordance> — native-standard | native-custom | expensive | infeasible — <reason naming the platform mechanism>
```

`ios` and `android` are outside the allowlist above, so they always need the full read. Every row needs a verdict from that closed set. `contract` returns each non-`native-standard` row in `must_surface[]`, and **those rows lead your gate-1 message**: a look the human cannot afford must not be approved before its price is stated.

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py contract \
  --dir "$PROTO_DIR" --config "$ROOT/flow.config.json"
```

`approve` re-runs this and **refuses** on a failure, so a native prototype with no feasibility read cannot reach gate 1 at all. That is what "asserted, not advisory" buys.

## 7. Self-check before spending the human's attention

Spawn both in **one tool message**, fresh context, against the rendered prototype:

| Reviewer | `subagent_type` | Looks for |
|---|---|---|
| Design engineer | `flow:lens-design-engineer` | geometry, spacing rhythm, palette fidelity, motion quality, token use vs hardcoded values |
| UX designer | `flow:lens-ux-designer` | empty/loading/error states, keyboard reachability, focus, contrast, copy |

Give each the **absolute path** to `$PROTO_DIR/prototype.html`, the design-language doc path, **`$PROTO_DIR/brief.md`**, and the workspace identity (`repo=… branch=… head=…`). The brief matters: it holds *Constraints* and *Deliberately excluded*, and without it the UX lens will flag states the brief deliberately scoped out on purpose. Iterate on what they find, then present.

**This is not a verdict, and the distinction matters.** FB-0066 forbids an implementer *self-certifying* shipped visual work from frames it read itself. Nothing here is certified: the verdict at gate 1 is the **human's**. This pass exists to raise the floor before spending their attention. Run it once on the candidate you intend to present — not once per edit.

**After their feedback, only what changed is read, and only when it matters.** Make the change, then before you `present` again:

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py second-look --file "$PROTO_DIR/prototype.html"
```

It compares the file with what they were last shown and names who reads the difference: both reviewers, or nobody for a tweak. Don't ask the person whether to. Start the ones it names together, with the `diff` it prints, the brief and what the person said, word for word, and tell them to judge only that change. Keep working while they read, and put one row in the record's Steps: `prototype`, `design`, the result, and what they read.

*Optional strengthening where a browser is available:* capture a frame and run it through `${CLAUDE_PLUGIN_ROOT}/skills/verify-build/lib/frame-integrity-checklist.md`. Deliberately **not** required — that checklist is written for captured frames and demands a per-edge description; applying it to source HTML is a different activity.

## 8. Present — human gate 1

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py present --file "$PROTO_DIR/prototype.html"
```

This writes **`prototype.presented.html`**: the prototype plus flow's click-to-pin comment layer. `prototype.html` stays as it is, because that is the file `approve` hashes and the person approves.

**Take the picture they'll decide from.** Screenshot `prototype.html` with whatever tool this host has, in the state that shows the design best, with realistic content:

- a phone at 3x (at least 1170×2532 pixels) for a phone design, or a desktop at 2x (at least 2560×1800);
- a PNG. Look at it before you send it: garbled text or a half-loaded page means taking it again.

Save it next to the feature record, in a folder with the record's name (`skills/flow/lib/record.py path` without `.md`). Commit it with the record and push. If the profile keeps docs out of this repo, put it where the profile says instead, and pass its link as `picture.link`.

**Ask with `ask.py`.** This prints the file to write, cleared of any link a cloned branch left there:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/ask.py" path ask.json
```

Write this to it with the Write tool:

```json
{"ask": "Build this <what it is>?", "recommend": "building it as shown", "confidence": "<high, medium or low>",
 "because": "<one reason>", "yours": "approval", "only_you": "<below high confidence: what only they can supply, like: can say whether it feels calm enough>",
 "answer": "Reply \"yes\", or say what to change.",
 "picture": {"file": "<path>", "shows": "<what they're looking at>"},
 "notes": ["<each expensive or infeasible thing in must_surface[], and what it costs>"],
 "more": "<a link that opens the prototype itself, if there is one>"}
```

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/flow/lib/ask.py" render .flow/ask.json
```

**When nothing here can take a screenshot,** or the prototype won't render in one, leave `picture` out and say so in the first note, with where to look instead. Never send the ask with neither:

```json
{"notes": ["I couldn't take a picture here. Open <a link, or the full path of prototype.html>"]}
```

Send what it prints as it is. A cost you found in step 6 must be in `notes`; if there are more than three, name the costliest and say how many are left. Put the ask in the record's `Next` line too, and push.

**If they are at this machine**, add one line: they can open `prototype.presented.html`, click an element to pin a comment, press **"Copy all"** and paste it back. Quote that label exactly.

**If `present` returned `injected: false`, say so and change the ask.** The overlay could not be loaded, so the page is view-only: tell them it takes no pins and ask for feedback in chat instead. Silently repeating "pin comments on the page" sends them clicking at a page that cannot respond, at the one moment their attention was budgeted for.

**You may not approve on their behalf, under any circumstances.** There is no inference from silence, no "looks good so proceeding", no treating a stylistic remark as sign-off.

## 9. Capture the approval

Only after the human states approval. Write their **verbatim** words to a file with the `Write` tool, then:

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py approve \
  --dir "$PROTO_DIR" --quote-file "$PROTO_DIR/approval-quote.txt" --config "$ROOT/flow.config.json"
```

The quote arrives **only as a file path**. There is deliberately no `--quote` string flag: untrusted text does not belong on a command line (FB-0108), and this is the first new interface since that rule landed.

`approve` prints **both** committed lines; paste them verbatim under `## Approvals` in this branch's feature record (`skills/flow/lib/record.py path`), which sits **above its criteria list** — `gate-execute` requires both, and it reads them only from the header region above that heading. That scoping stops an older approval lower in the same file from satisfying this PR's gate:

```markdown
**Pre-execution gate:** prototype
**Prototype approved:** `<sha256>` · "<verbatim quote>" · repo=… branch=… head=…
```

`.flow/` is gitignored, so `approval.json` does not survive the workspace. **These committed lines are the durable half**, and `gate-execute` reads them and nothing else. Skipping this step leaves the guard armed on state that can vanish — which is how a lost workspace turns into no human gate at all.

## 10. Hand off — `/flow:autoplan` writes the plan and gates it, then `gate-execute` asserts one exists

The human has approved a prototype. That was **the** pre-execution gate, and it is spent. What follows is D1 Phase 3:

```
Skill("flow:autoplan")
```

Pass it the plan-file path through its stamped argument file (`arg_path.py autoplan`, then `Write` the path — see its `## Argument`). It writes the technical plan **against the approved prototype** and gates it by machine.

**Then, and only after it returns, assert a plan exists:**

```sh
python3 ${CLAUDE_PLUGIN_ROOT}/skills/prototype/lib/prototype-gate.py gate-execute --plan "$PLAN_PATH"
```

**The order is load-bearing.** `gate-execute` reads its markers from *everything above the **first** `Spec-walk` heading*, and `/flow:autoplan` places its new block first — so running the guard before the plan exists asserts against the wrong region, and running it after is what makes the assertion mean anything.

**Do not proceed to Execute on `ok: false`.** It means the plan declares a prototype gate but carries no approval digest, or resolves no active Spec-walk block — in both cases nothing has been approved and nothing exists to build against. That is the condition FB-0080 named.

**There is no second human gate here, and that is not a reduction.** The human already gated — on a prototype, which is strictly *more* information than a written plan: they looked at the thing and clicked it rather than reading a description and imagining it. Control at the gate went **up**. The plan that follows is machine-reviewed, by `/flow:autoplan`'s three arms:

- **Arm A — criterion quality.** Deterministic: `extract-criteria.py` + `criterion-specificity.py` (vacuity) and `walk-pin-lint.py` (pinning), scoped to the active block, read by output rather than exit status.
- **Arm B — completeness.** `/flow:audit-coverage` **in source mode** against the approved prototype's source, run at the declared union depth and unioned.
- **Arm C — conformance + experience.** `/flow:review-brief` pointed at the plan: evidence, scope, approach, UX, design, experience and push-further readers over one extraction.

**Arm B has a measured limitation, on a different axis from the gate you just moved.** It answers *"did the implementation declare everything it built?"*, not *"did the human see the design?"* — the limitation is pre-existing and orthogonal, not the price of the move. Tell the human this much and no more:

> **What this reviewer catches, measured.** Three runs where the real answer was known and the reviewer could actually see the code: it found **10 of 10**, **5 of 10**, and **2 of 5** of the undeclared behaviours — and **never once reported a gap that was not real**. So: **treat a flag as reliable; do not treat silence as evidence nothing was missed.** Recall is known-weak and is being worked on.

**Separately, and larger: it cannot see `.md` files at all.** Its behaviour-diff filter excludes `\.md$` along with `evals/` and `docs/`. On a plugin that ships mostly prompts that is not weak recall, it is a **blind spot** — on this PR, **4 of 63 changed files** reached the reviewer, and the excluded set included `prototype/SKILL.md`, the main deployed artifact here. A fourth run (#159) returned "no issues" over five real gaps that all lived in a `.md`; that run measures the filter, not the judgment, and **no prompt change could have moved it**, so it is not in the series above.

Silence is weak evidence for a structural reason too: **behaviour added after a plan is written — during `/simplify` and review fixes — is exactly the behaviour least likely to be declared**, and coverage runs after those stages. That is why `/flow:autoplan` is **GREEN only when every arm RAN**, and never on silence alone.

The backstop is unchanged: `/flow:audit-coverage` against a real diff at `/flow:ship` Step 2, so a gap is caught **late, not never**.

**The one guarantee here that is not judgment** is `gate-execute`'s: a plan *exists*. Mechanical, deterministic, and the reason it was pulled forward rather than left to Phase 3.

## Gotchas

- **Never run the ship pipeline from this phase.** No `/flow:ship`, no `/flow:review`, no `/simplify`, no eval harness, no history or feedback entry. Iteration is the point, and each of those turns a cheap artifact into an expensive one.
- **Never approve on the human's behalf.** The one rule with no exception.
- **A `collapsed` or `classic` verdict is a success, not a failure.** Proportionality is a first-class constraint: three review passes and a prototype cost more than a small change is worth. Hand back cleanly.
- **Don't skip the brief because the change "seems obviously visual."** The brief is where `Mode` and `Surface` are declared; skipping it leaves the trigger with nothing to read, and it fails closed to the classic plan gate.
- **Don't edit the prototype after approval without re-approving.** `verify` detects it by sha256, and the record stops describing what the human actually saw. (Re-running `present` is safe — it writes a separate file and leaves the source alone.)
- **The committed digest evidences an approval; it does not prove one.** `gate-execute` asserts the plan doc carries a well-formed `**Prototype approved:**` line — a sha-shaped token and a non-empty verbatim quote — plus an active Spec-walk. It cannot re-verify the sha, because the artifact it hashes lives in gitignored `.flow/`. So it is a real check against *the line being absent, empty, or hand-waved*, and not a cryptographic proof that a human looked. Say that honestly rather than implying more.
