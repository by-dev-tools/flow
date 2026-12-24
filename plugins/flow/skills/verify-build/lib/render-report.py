#!/usr/bin/env python3
"""Render a /flow:verify-build findings buffer into one self-contained ephemeral HTML report.

This is the V3a renderer of the Deliverable-quality track. It reads the JSON buffer
written by verify-build Step 8 (schema: lib/findings-schema.json) and emits a single
HTML file — the artifact the human opens at the merge gate. Its job is to surface the
real decisions/tradeoffs that need human input (the "Open questions for you" block),
backed by exhaustive evidence, so the human's job is *thinking*, not rubber-stamping
(FB-0040). The report is EPHEMERAL — written to a temp path (flow.config.json.verifyReportPath),
never committed.

Constraints (flow quality bar):
- Python stdlib ONLY. No Pillow / jinja / markdown. (Image resizing is the CAPTURE
  step's responsibility — frames are persisted pre-sized ~460-620px; this renderer
  base64-inlines them as-is and caps display width via CSS. A large file emits a warning.)
- Zero project-specific tokens. Neutral default theme; semantic colors only.
- Graceful on malformed / partial buffers: a missing optional field renders an honest
  gap, never a crash.

Usage:
    python3 render-report.py <buffer.json> [--out <report.html>] [--assets-dir <dir>]

If --out is omitted, writes alongside the buffer as <buffer-stem>.html and prints the path.
--assets-dir is the base for relative screenshot paths in observations[].content
(defaults to the buffer's directory).
"""

import argparse
import base64
import html
import json
import mimetypes
import os
import sys

# ---------------------------------------------------------------------------
# Semantic palette (neutral, no brand tokens). Verdicts + the four grounding types.
# ---------------------------------------------------------------------------
VERDICT_COLOR = {"PASS": "#1a7f37", "FAIL": "#b3261e", "Unknown": "#9a6700"}
GROUNDING_LABEL = {
    "need": "Relates to a need",
    "design-language": "Design language",
    "craft-commitment": "Craft commitment",
    "open-question": "Open question",
}
GROUNDING_COLOR = {
    "need": "#0a5fb0",
    "design-language": "#6f42c1",
    "craft-commitment": "#1a7f37",
    "open-question": "#9a6700",
}
ROUTING_LABEL = {"this-iteration": "this iteration", "future-planning": "future planning"}
# Plain-language labels for the evidence types (the raw buffer values read as jargon).
OBS_LABEL = {
    "screenshot": "Screenshot", "a11y_snapshot": "Accessibility tree", "network": "Network",
    "console": "Console", "log": "Log", "stdout": "Output", "exit_code": "Exit code", "narrative": "Note",
}
LARGE_IMAGE_WARN_BYTES = 500_000

# Provenance values that mean a fresh-context judge produced the verdict. Anything else
# — including absent/unrecognized (the untrusting default) — is implementer self-report.
_MACHINE_JUDGED = {"adversarial-judged", "spike-rubric"}


def provenance(crit):
    """Normalize a criterion's provenance; absent/unknown ⇒ 'hand-authored' (the
    load-bearing untrusting default — an un-stamped verdict reads as un-judged)."""
    p = str((crit or {}).get("provenance", "") or "").strip()
    return p if p in _MACHINE_JUDGED or p == "hand-authored" else "hand-authored"


def is_self_reported(crit):
    return provenance(crit) not in _MACHINE_JUDGED

CSS = """
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { margin: 0; font: 15px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  color: #1c1c1e; background: #f6f6f7; }
main { max-width: 880px; margin: 0 auto; padding: 32px 20px 96px; }
a { color: inherit; }
.eyebrow { font-size: 12px; letter-spacing: .06em; text-transform: uppercase; color: #6b6b70; margin: 0 0 6px; }
h1 { font-size: 30px; line-height: 1.15; margin: 0 0 10px; }
.lede { font-size: 17px; color: #46464b; margin: 0 0 18px; }
.pills { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 28px; }
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px; border-radius: 999px;
  font-size: 13px; font-weight: 600; background: #ececee; color: #1c1c1e; }
.pill .dot { width: 9px; height: 9px; border-radius: 50%; }
.card { background: #fff; border: 1px solid #e3e3e6; border-radius: 12px; padding: 18px 20px; margin: 0 0 16px; }
.legend { display: flex; flex-wrap: wrap; gap: 8px 16px; font-size: 13px; }
.legend .item { display: inline-flex; align-items: center; gap: 6px; }
.chip { display: inline-block; padding: 2px 9px; border-radius: 6px; font-size: 12px; font-weight: 600; color: #fff; }
nav.toc ol { margin: 6px 0 0; padding-left: 20px; }
nav.toc li { margin: 3px 0; }
section.criterion { scroll-margin-top: 16px; }
h2 { font-size: 20px; margin: 30px 0 8px; }
.grounding { border-left: 4px solid #e3e3e6; padding: 8px 14px; margin: 12px 0; background: #f6f6f7; border-radius: 0 8px 8px 0; }
.grounding .gtype { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
.grounding .cites { font-size: 12px; color: #6b6b70; margin-top: 4px; }
.timeline { list-style: none; margin: 10px 0; padding: 0; }
.obs { border: 1px solid #e3e3e6; border-radius: 8px; padding: 10px 12px; margin: 8px 0; }
.obs .meta { font-size: 11px; color: #6b6b70; text-transform: uppercase; letter-spacing: .04em; margin-bottom: 4px; }
.obs img { max-width: 600px; width: 100%; height: auto; border: 1px solid #e3e3e6; border-radius: 6px; display: block; }
.obs pre { margin: 0; white-space: pre-wrap; word-break: break-word; font: 12.5px/1.5 ui-monospace, Menlo, monospace; }
.missing { color: #b3261e; font-style: italic; font-size: 13px; }
.selfreport-banner { background: #fdeecd; border: 1px solid #e0b65c; border-left: 4px solid #b3261e;
  border-radius: 12px; padding: 14px 18px; margin: 0 0 24px; color: #5c3b00; }
.selfreport-banner strong { color: #8a1c12; }
.selfreport-banner code { font-family: ui-monospace, Menlo, monospace; font-size: .92em; }
/* Self-report chip uses the banner's deep-brick accent (#8a1c12), NOT the FAIL verdict
   red (#b3261e): the chip sits inline next to a verdict dot, so reusing the FAIL hue would
   read as "this verdict is FAIL" when it means "this PASS is unverified" (design-engineer
   finding). Tied to the provenance-warning surface, not a verdict token. */
.chip.selfreport { background: #8a1c12; }
.adversarial { font-size: 13.5px; }
.adversarial ul { margin: 4px 0 0; padding-left: 20px; }
.verdicts { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); margin-top: 12px; }
.vcard { border: 1px solid #e3e3e6; border-radius: 8px; padding: 10px 12px; }
.vcard .vhead { display: flex; align-items: center; gap: 8px; font-weight: 600; margin-bottom: 6px; }
.vcard blockquote { margin: 4px 0; padding-left: 10px; border-left: 3px solid #e3e3e6; font-size: 12.5px; color: #46464b; }
.vcard .notes { font-size: 12.5px; color: #6b6b70; margin-top: 4px; }
.fi-edges { font-size: 12.5px; color: #46464b; margin-top: 6px; }
.fi-edge { margin: 2px 0; }
.fi-fails { color: #b3261e; font-size: 13px; margin: 4px 0; }
.fi-fails ul { margin: 2px 0 0; padding-left: 18px; }
.oq { counter-reset: oq; }
.oq .q { border: 1px solid #e3e3e6; border-radius: 10px; padding: 14px 16px; margin: 0 0 12px; }
.oq .q h3 { margin: 0 0 6px; font-size: 16px; }
.oq .q h3::before { counter-increment: oq; content: counter(oq) ". "; color: #6b6b70; }
.oq .meta-row { font-size: 13px; margin: 3px 0; }
.oq .meta-row b { color: #46464b; }
.routing { display: inline-block; white-space: nowrap; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 6px; }
.routing.this-iteration { background: #fde7c7; color: #7a4d00; }
.routing.future-planning { background: #e4e4e7; color: #46464b; }
table.nt { width: 100%; border-collapse: collapse; font-size: 13.5px; }
table.nt td { padding: 5px 8px; border-bottom: 1px solid #e3e3e6; }
table.nt td.mark { width: 28px; text-align: center; }
footer { margin-top: 40px; font-size: 12.5px; color: #6b6b70; border-top: 1px solid #e3e3e6; padding-top: 14px; }
@media (prefers-color-scheme: dark) {
  body { color: #e6e6ea; background: #161618; }
  .card, .vcard, .obs, .oq .q { background: #1f1f22; border-color: #34343a; }
  .grounding { background: #232327; }
  .lede, .vcard blockquote, .fi-edges, .oq .meta-row b { color: #b7b7bd; }
  .missing, .fi-fails { color: #f3b0a6; }
  .pill { background: #2b2b30; color: #e6e6ea; }
  .routing.this-iteration { background: #4a3a1a; color: #f0d9a8; }
  .routing.future-planning { background: #2b2b30; color: #b7b7bd; }
  .selfreport-banner { background: #3a2a14; color: #f0d9a8; border-color: #7a5a1a; }
  .selfreport-banner strong { color: #f3b0a6; }
  .chip.selfreport { background: #c4533f; }  /* lifted from #8a1c12 for object-contrast on the dark page */
}
"""


ANNOTATION_LAYER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "annotation-layer.html")


def load_annotation_layer(warnings):
    """The self-contained click-to-pin overlay (annotation-layer.html) that turns the
    read-only report into a two-way review surface. Returns the markup to inject before
    </body>, or "" (graceful — the report stays read-only) if the file can't be read."""
    try:
        with open(ANNOTATION_LAYER, encoding="utf-8") as f:
            return f.read()
    except (OSError, ValueError) as e:
        # OSError = missing/unreadable; ValueError covers UnicodeDecodeError (a corrupt,
        # non-UTF-8 layer file) — either way render read-only, never crash the report.
        warnings.append(f"annotation layer not injected (could not read {ANNOTATION_LAYER}: {e}); "
                        "report renders read-only.")
        return ""


def esc(s):
    return html.escape("" if s is None else str(s))


def verdict_dot(v, self_reported=False):
    # SECURITY: `color` MUST come only from the hardcoded VERDICT_COLOR dict (or the
    # literal fallback) — it is interpolated raw into a style attribute. Never source it
    # from buffer/metadata fields (that would be a CSS-injection sink). (security-review)
    color = VERDICT_COLOR.get(v, "#888")
    if self_reported:
        # A self-reported verdict is not an independent result — render a HOLLOW ring
        # (no fill) so a glance at the heading / TOC / Overall pill doesn't read a solid
        # green "pass" while only the small chip dissents (UX-designer finding). Inset
        # box-shadow keeps the 9px box size unchanged.
        return f'<span class="dot" style="background:transparent;box-shadow:inset 0 0 0 2px {color}"></span>'
    return f'<span class="dot" style="background:{color}"></span>'


def render_hero(meta, overall, baseline_seeding=False, any_self_reported=False):
    eyebrow = " · ".join(
        x for x in [meta.get("branch"), meta.get("head_sha_short"),
                    meta.get("platform_hint"), f'flow {meta.get("plugin_version", "?")}'] if x
    )
    budget = meta.get("verify_budget_calls_used")
    # The Overall pill already encodes pass/fail (it's the gate signal) — no separate
    # "exit code" pill, which read as jargon with no extra information for a human.
    pills = [
        f'<span class="pill">{verdict_dot(overall, any_self_reported)}Overall: {esc(overall)}</span>',
    ]
    if budget is not None:
        over = " (budget exceeded)" if meta.get("verify_budget_overrun") else ""
        pills.append(f'<span class="pill">{esc(budget)} verification steps{over}</span>')
    if meta.get("spike_mode"):
        pills.append('<span class="pill">spike mode</span>')
    lede = ("This is what the app actually did when we ran it — checked against what the plan "
            "asked for — plus the decisions that still need your call.")
    if baseline_seeding:
        lede += (" This is a baseline-seeding run — visual-layout verdicts are Unknown by design until "
                 "the next run compares against the frames captured here; that is expected, not a failure.")
    return (f'<p class="eyebrow">{esc(eyebrow)}</p>'
            f'<h1>Verify-build walkthrough</h1>'
            f'<p class="lede">{esc(lede)}</p>'
            f'<div class="pills">{"".join(pills)}</div>')


def render_legend():
    verdict_items = "".join(
        f'<span class="item">{verdict_dot(v)}{v}</span>' for v in ("PASS", "FAIL", "Unknown")
    )
    grounding_items = "".join(
        f'<span class="item"><span class="chip" style="background:{GROUNDING_COLOR[k]}">{esc(GROUNDING_LABEL[k])}</span></span>'
        for k in GROUNDING_LABEL
    )
    return (f'<div class="card legend"><strong style="width:100%">Legend</strong>'
            f'<div style="width:100%;color:#6b6b70;margin:-2px 0 2px">Each criterion below gets a '
            f'verdict, and each screen a tag for <em>why</em> it looks the way it does:</div>'
            f'{verdict_items}{grounding_items}</div>')


def slug(i):
    return f"criterion-{i}"


def render_toc(criteria, frame_integrity_fail=False):
    # A frame-integrity FAIL is the reason the whole run failed (Step 7) but lives in
    # its own section above the criteria — link it first so a human navigating the TOC
    # lands on the actual failure, not just the (possibly all-green) criteria (ux-designer
    # finding: the TOC had no way to reach the one section that failed the run).
    fi_item = (
        f'<li><a href="#frame-integrity">{verdict_dot("FAIL")} Frame integrity</a></li>'
        if frame_integrity_fail else ""
    )
    items = "".join(
        f'<li><a href="#{slug(i)}">{verdict_dot(c.get("aggregated_verdict", "Unknown"), is_self_reported(c))} {esc(c.get("text", "(untitled)"))}</a></li>'
        for i, c in enumerate(criteria)
    )
    return f'<nav class="toc card"><strong>Criteria</strong><ol>{fi_item}{items}</ol></nav>'


def render_grounding(g):
    if not g:
        return ""
    gtype = g.get("type", "open-question")
    color = GROUNDING_COLOR.get(gtype, "#888")
    cites = g.get("citations") or []
    cite_html = (f'<div class="cites">Grounded in: {esc(", ".join(cites))}</div>' if cites else "")
    dtest = (f'<div class="cites">Decision test: {esc(g["decision_test"])}</div>'
             if g.get("decision_test") else "")
    return (f'<div class="grounding" style="border-left-color:{color}">'
            f'<div class="gtype" style="color:{color}">{esc(GROUNDING_LABEL.get(gtype, gtype))}</div>'
            f'<div>{esc(g.get("statement", ""))}</div>{cite_html}{dtest}</div>')


def render_observation(obs, assets_dir, warnings, label):
    otype = obs.get("type", "narrative")
    content = obs.get("content", "")
    off = obs.get("timestamp_offset_ms")
    when = ""
    if off is not None:
        when = f" · {off / 1000:.1f}s in" if off >= 1000 else f" · {off}ms in"
    meta = OBS_LABEL.get(otype, otype) + when
    if otype == "screenshot":
        body = render_screenshot(content, assets_dir, warnings, label)
    else:
        body = f"<pre>{esc(content)}</pre>"
    return f'<li class="obs"><div class="meta">{esc(meta)}</div>{body}</li>'


def render_screenshot(content, assets_dir, warnings, label):
    # `label` (the criterion text) is the alt text — a filename tells a screen-reader nothing.
    alt = esc(f"Captured frame: {label}")
    if isinstance(content, str) and content.startswith("data:"):
        # Allowlist raster image data URIs only. Reject data:image/svg+xml (SVG can carry
        # markup/handlers) and any non-image payload. SVG-in-<img> is already non-scripting
        # in browsers, but this is cheap defense-in-depth + aligns with "no base64 in context".
        mediatype = content[5:].split(",", 1)[0].split(";", 1)[0].lower().strip()
        if mediatype not in ("image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"):
            return (f'<p class="missing">Screenshot not inlined — data URI media type '
                    f'{esc(mediatype) or "(none)"} is not in the raster-image allowlist.</p>')
        return f'<img class="annot-shot" src="{esc(content)}" alt="{alt}" />'
    # Resolve relative to assets_dir and reject absolute paths or any path that escapes it
    # (the buffer is self-authored, but the renderer should not read arbitrary files).
    if not isinstance(content, str) or os.path.isabs(content):
        return f'<p class="missing">Screenshot not captured (absolute or invalid path rejected: {esc(content)})</p>'
    base = os.path.realpath(assets_dir)
    path = os.path.realpath(os.path.join(base, content))
    if path != base and not path.startswith(base + os.sep):
        return f'<p class="missing">Screenshot not captured (path escapes the assets dir: {esc(content)})</p>'
    if not os.path.isfile(path):
        return f'<p class="missing">Screenshot not captured (no file at {esc(content)})</p>'
    try:
        raw = open(path, "rb").read()
    except OSError as e:
        return f'<p class="missing">Could not read screenshot {esc(content)}: {esc(e)}</p>'
    if len(raw) > LARGE_IMAGE_WARN_BYTES:
        warnings.append(f"{content} is {len(raw)//1024}KB — capture should resize frames (~460-620px) before persisting.")
    mime = mimetypes.guess_type(path)[0] or "image/png"
    b64 = base64.b64encode(raw).decode("ascii")
    return f'<img class="annot-shot" src="data:{mime};base64,{b64}" alt="{alt}" />'


def render_observations(obs_list, assets_dir, warnings, label):
    if not obs_list:
        return '<p class="missing">No observations captured for this criterion — it was not exercised (see the coverage checklist below).</p>'
    items = "".join(render_observation(o, assets_dir, warnings, label) for o in obs_list)
    return f'<ul class="timeline">{items}</ul>'


def render_adversarial(cases):
    if not cases:
        return ""
    items = "".join(f"<li>{esc(c)}</li>" for c in cases)
    return f'<div class="adversarial card"><strong>Adversarial cases probed</strong><ul>{items}</ul></div>'


def render_vcard(verdict, label, body_html):
    """The shared `.vcard` shell (verdict dot + colored verdict text + label,
    followed by caller-supplied body) — factored out of render_verdict_cards()
    and render_frame_integrity(), which built the identical header markup
    independently before this pass. `label` is escaped HERE, not by the
    caller — the escaping contract lives with the function that emits the
    HTML, not with each call site's memory to pre-escape (staff-review /
    design-engineer finding: two callers agreed by accident, not by contract).
    `body_html` is pre-built markup and is NOT escaped again."""
    return (
        f'<div class="vcard"><div class="vhead">{verdict_dot(verdict)}'
        f'<span style="color:{VERDICT_COLOR.get(verdict, "#888")}">{esc(verdict)}</span>'
        f'<span style="color:#6b6b70;font-weight:400">· {esc(label)}</span></div>{body_html}</div>'
    )


def render_verdict_cards(verdicts):
    cards = []
    for dim in ("correctness", "regression", "scope-creep"):
        v = (verdicts or {}).get(dim)
        if not v:
            continue
        verdict = v.get("verdict", "Unknown")
        ev = v.get("evidence") or []
        quotes = "".join(f"<blockquote>{esc(q)}</blockquote>" for q in ev)
        notes = f'<div class="notes">{esc(v["notes"])}</div>' if v.get("notes") else ""
        cards.append(render_vcard(verdict, dim, quotes + notes))
    return f'<div class="verdicts">{"".join(cards)}</div>' if cards else ""


def render_self_report_banner(any_self_reported):
    """A prominent top-of-report warning when ANY criterion's verdict is implementer
    self-report (provenance not machine-judged) — the forgery-defense banner mirroring
    render-test-plan.py's. Empty string when every verdict was judged."""
    if not any_self_reported:
        return ""
    return (
        '<div class="selfreport-banner"><strong>⚠️ Some verdicts below are implementer '
        'self-report — not adversarially judged.</strong> A criterion tagged '
        '<span class="chip selfreport">self-reported</span> was marked PASS/FAIL by the '
        'implementing agent itself, NOT by a fresh-context judge that actually ran the app. '
        'Treat those verdicts as unverified claims, not confirmed results — re-run '
        '<code>/flow:verify-build</code> against a plan, or verify manually, before merging.</div>'
    )


def render_criterion(i, c, assets_dir, warnings):
    chip = ('<span class="chip selfreport">self-reported</span> '
            if is_self_reported(c) else "")
    return (
        f'<section class="criterion" id="{slug(i)}">'
        f'<h2>{verdict_dot(c.get("aggregated_verdict", "Unknown"), is_self_reported(c))} {esc(c.get("text", "(untitled)"))} {chip}</h2>'
        f'{render_grounding(c.get("grounding"))}'
        f'{render_observations(c.get("observations"), assets_dir, warnings, c.get("text", "this criterion"))}'
        f'{render_adversarial(c.get("adversarial_cases"))}'
        f'{render_verdict_cards(c.get("verdicts"))}'
        f'</section>'
    )


def render_frame_integrity(items):
    """The FB-0066 must-pass frame-integrity section — one card per captured frame,
    audited against the fixed checklist independent of the plan's declared criteria.
    A FAIL is gate-blocking (Step 7); the renderer surfaces the failing items + the
    described edge/corner evidence so the human sees WHY. Empty ⇒ nothing rendered
    (non-visual / frameless reports are unaffected)."""
    if not items:
        return ""
    cards = []
    for it in items:
        verdict = it.get("verdict", "FAIL")
        label = it.get("state") or it.get("frame") or "captured frame"
        edges = it.get("edges") or {}
        desc_rows = []
        for edge in ("top", "bottom", "left", "right"):
            if edges.get(edge):
                desc_rows.append(f'<div class="fi-edge"><b>{esc(edge)}:</b> {esc(edges[edge])}</div>')
        if it.get("corners"):
            desc_rows.append(f'<div class="fi-edge"><b>corners:</b> {esc(it["corners"])}</div>')
        if it.get("background_continuity"):
            desc_rows.append(f'<div class="fi-edge"><b>background:</b> {esc(it["background_continuity"])}</div>')
        fails = it.get("failing_items") or []
        fail_html = ""
        if fails:
            lis = "".join(f"<li>{esc(f)}</li>" for f in fails)
            fail_html = f'<div class="fi-fails"><strong>Failing checks:</strong><ul>{lis}</ul></div>'
        notes = f'<div class="notes">{esc(it["notes"])}</div>' if it.get("notes") else ""
        body = f'{fail_html}<div class="fi-edges">{"".join(desc_rows)}</div>{notes}'
        cards.append(render_vcard(verdict, label, body))
    intro = ("Every captured frame is audited against a fixed, must-pass checklist — edge-to-edge "
             "background, no seam, no clipped text, no collisions, palette fidelity, safe-area respect — "
             "independent of what the plan declared. A FAIL here blocks the gate on its own.")
    return (f'<section id="frame-integrity"><h2>Frame integrity</h2>'
            f'<p class="lede">{intro}</p>'
            f'<div class="verdicts">{"".join(cards)}</div></section>')


def render_open_questions(questions):
    if not questions:
        return ('<section><h2>Open questions for you</h2>'
                '<p class="lede">None raised — the agent had no subjective/taste calls needing your input this run.</p></section>')
    # Questions about this change first: the work already went ahead on an answer to each.
    questions = sorted(questions, key=lambda q: 0 if q.get("routing") == "this-iteration" else 1)
    blocks = []
    for q in questions:
        routing = q.get("routing", "future-planning")
        rows = []
        if q.get("rationale"):
            rows.append(f'<div class="meta-row"><b>Our view:</b> {esc(q["rationale"])}</div>')
        now = routing == "this-iteration"
        if q.get("recommended_default"):
            label = "Went ahead with:" if now else "Recommended default:"
            rows.append(f'<div class="meta-row"><b>{label}</b> {esc(q["recommended_default"])}</div>')
        elif now:
            rows.append('<div class="missing">No default recorded, so this report can\'t say what was built.</div>')
        if q.get("user_need_lens"):
            rows.append(f'<div class="meta-row"><b>User-need lens:</b> {esc(q["user_need_lens"])}</div>')
        blocks.append(
            f'<div class="q"><h3>{esc(q.get("question", ""))} '
            f'<span class="routing {esc(routing)}">{esc(ROUTING_LABEL.get(routing, routing))}</span></h3>'
            f'{"".join(rows)}</div>'
        )
    note = ('<p class="lede">Where a <b>this iteration</b> question shows an answer, the work went ahead on it. '
            'If one is wrong, say so and it gets changed. <b>Future planning</b> is a follow-up for later.</p>')
    return f'<section class="oq"><h2>Open questions for you</h2>{note}{"".join(blocks)}</section>'


def render_not_tested(items):
    if not items:
        return ""
    rows = "".join(
        f'<tr><td class="mark">{"✓" if it.get("tested") else "✗"}</td>'
        f'<td>{esc(it.get("item", ""))}'
        f'{(" — " + esc(it["rationale"])) if it.get("rationale") else ""}</td></tr>'
        for it in items
    )
    return f'<section><h2>Coverage — what we did and did not test</h2><div class="card"><table class="nt"><tbody>{rows}</tbody></table></div></section>'


def render(buffer, assets_dir):
    warnings = []
    meta = buffer.get("metadata", {})
    criteria = buffer.get("criteria", []) or []
    not_tested = buffer.get("not_tested") or []
    overall = buffer.get("overall_verdict", "Unknown")
    # Hospitality (FB-0040): if the only reason for an Unknown is "no baseline yet", say so up front
    # so the first glance isn't a quiet alarm for the expected baseline-seeding run.
    baseline_seeding = overall == "Unknown" and any(
        "baseline" in it.get("item", "").lower() and not it.get("tested") for it in not_tested
    )
    any_self_reported = any(is_self_reported(c) for c in criteria)
    frame_integrity = buffer.get("frame_integrity") or []
    frame_integrity_fail = any(str(f.get("verdict")) == "FAIL" for f in frame_integrity if isinstance(f, dict))
    body = (
        render_hero(meta, overall, baseline_seeding, any_self_reported)
        + render_self_report_banner(any_self_reported)
        + render_legend()
        + render_toc(criteria, frame_integrity_fail)
        + render_frame_integrity(frame_integrity)
        + "".join(render_criterion(i, c, assets_dir, warnings) for i, c in enumerate(criteria))
        + render_open_questions(buffer.get("open_questions"))
        + render_not_tested(buffer.get("not_tested"))
        + f'<footer>Ephemeral verify-build report · branch {esc(meta.get("branch", "?"))} '
          f'@ {esc(meta.get("head_sha_short", "?"))}. Not committed — regenerated every iteration. '
          f'The durable record lives in the project history.</footer>'
    )
    # Inject the click-to-pin annotation layer into every rendered report. Since FB-0071
    # the layer anchors a pin to ANY DOM element (hover-picked), not just a captured frame,
    # so a text-only report (open questions, criteria, coverage) is a valid annotation
    # surface too — hence unconditional, gated only on the layer file being readable.
    # The layer makes the report two-way: the human comments on an element, and "Copy all"
    # returns located, descriptor-based feedback.
    layer = load_annotation_layer(warnings)
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width, initial-scale=1">'
           f'<title>Verify-build walkthrough · {esc(meta.get("branch", ""))}</title>'
           f'<style>{CSS}</style></head><body><main>{body}</main>{layer}</body></html>')
    return doc, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a verify-build findings buffer to a self-contained HTML report.")
    ap.add_argument("buffer", help="Path to the findings buffer JSON.")
    ap.add_argument("--out", help="Output HTML path (default: <buffer-stem>.html).")
    ap.add_argument("--assets-dir", help="Base dir for relative screenshot paths (default: buffer's dir).")
    args = ap.parse_args(argv)

    try:
        buffer = json.load(open(args.buffer))
    except (OSError, json.JSONDecodeError) as e:
        print(f"[render-report] cannot read buffer {args.buffer}: {e}", file=sys.stderr)
        return 2

    assets_dir = args.assets_dir or os.path.dirname(os.path.abspath(args.buffer))
    out = args.out or (os.path.splitext(args.buffer)[0] + ".html")
    doc, warnings = render(buffer, assets_dir)
    try:
        with open(out, "w", encoding="utf-8") as f:
            f.write(doc)
    except OSError as e:
        print(f"[render-report] cannot write report {out}: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"[render-report] WARN: {w}", file=sys.stderr)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
