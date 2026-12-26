### FB-0065: Write for the human reader: plain, self-contained, glanceable, honest, and true today

**Holds:** FB-0017, FB-0019, FB-0052, FB-0057, FB-0078, FB-0093
**Date:** 2026-05-30 to 2026-08-27 · **Source:** user direction, user correction

**PR body**
- Opens with a **Scope** label (`docs-only | new feature | bugfix | refactor | test | chore | mixed`; `spike`) and one or two plain sentences readable without the diff. This is an added top layer; no detail is cut to make room.
- A `## Flow run` table: one row per loop step, ran or skipped with the reason named, a note only when real (`—` otherwise). **Honesty cuts both ways:** never imply a step ran that didn't, or was skipped that ran; evaluate a conditional (FB-0019, the user: *"if security/a11y are not-yet-shipped in this flow version, say so"*) against the code before encoding it. The table points at follow-ups; the roadmap holds them.

**Any human-facing artifact**
- Understandable on its own: no internal codes, exit codes or enum names in the chrome.
- Demo with a realistic example, never synthetic placeholders; if the repo has nothing real for a domain feature, say so.

**Public copy and manifests**
- README: direct and concrete, no metaphors, no "not-X-but-Y", no rule of three; inverted pyramid; keep the gates and Execute when listing skills; no version stamps or internal ids up top; move cut detail to a linked doc.
- Skill catalogs list in **loop order**, mark AUTO / MANUAL / BOTH and the human pauses, and say plainly what fires on a bare "build me X".
- **A field a UI renders is a UI surface:** `description` says what the plugin does; `CHANGELOG.md` holds versions; never hand-maintain what the host generates; read it rendered before appending; mechanize caps against a real corpus (`run_plugin_desc_evals.py`). Check the docs rather than reasoning about what a field is for.
- **A fix PR corrects claims that are false today,** not claims about work tracked elsewhere.

**The user said** (FB-0017): *"a full overview of the expected user experience when they open a Claude session with this plugin installed and try to build something, assuming they aren't an expert in the plugin and don't manually invoke skills"*, and *"make sure this is clearly indicated in the readme. right now, the skills aren't listed in workflow order, which is confusing."* (FB-0052): *"this isn't really a visual PR, the html file is incredibly vague and I have no idea what I'm looking at … even still, the copy isn't clear or really understandable."* (FB-0057) rejected *"Flow turns Claude Code into a disciplined teammate, not an eager intern"* as *"performative, corny, and AI generated"*, and proposed *"just the order of skills as the phases."* (FB-0065): a PR body should open, *"in addition to what's currently there,"* with *"a concise, plain-language summary of what changed (and the scope of change: docs only, new feature, refactor, etc.)."* and *"make sure this format doesn't reduce necessary detail, just that it includes a plain-language summary at the top"*. (FB-0078): the description *"is way too long — we need to fix this."*; is it *"supposed to be a list of all the skills (since that exists elsewhere in the plugin UI) or just a clear, concise description"*. (FB-0093): *"Do NOT update README.md's user-facing claims beyond what is true when your PR lands; README currency is being tracked separately and must not describe unbuilt behavior."*

**Incidents**
- FB-0078: a 27,711-character manifest description built from appended release notes.
- FB-0052: a jargon report demoed with colored rectangles.
- FB-0019 / FB-0065: PR bodies with a bare reviews line and no scope.

**Applies to:** PR bodies, reports, README, manifests, skill catalogs.
