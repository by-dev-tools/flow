### FB-0147 — Visuals flow captures must be presentation-grade, with room to spare

**Date:** 2026-12-22

**Source type:** user preference

**What was said:** Phase 0 proposed dropping the visual-history page and keeping pictures beside each
feature. Ben agreed on one condition: "Just make sure the images are high enough quality to use in a
presentation. Ideally more than high enough quality so there's some leeway." Today's captures are 1×
(390 px wide, ~10 KB), so they don't qualify.

**Synthesized rule:** Any frame flow captures for a human (prototype, walkthrough, before/after) is
captured at presentation grade or better. That means ≥3× device pixel ratio for phone viewports (390×844 →
1170×2532), ≥2× for desktop (1280×900 → 2560×1800), and lossless PNG. A smaller copy for chat or PR
display may be derived from it, but the stored original stays full-resolution, so it can be cropped or
dropped into slides.

**Applies to:** `lib/capture_frames.py` and `captureBackend` (e.g. Chrome's
`--force-device-scale-factor`); `/flow:prototype` gate-1 frames; Phase 3's phone-first hand-offs; the
per-feature picture store that replaces the visual-history page.
