# Roadmap

Where the product is going over the next few horizons. Active work lives in `plan/`, one record per branch; this is what's queued + what's being explored.

---

## Now

<!-- What we'd pick up immediately after the features in flight ship. Sized + scoped enough to start in 1-2 sessions. -->

## Next

<!-- The PR after that. Less detailed than Now; more shape, fewer specifics. -->

## Later

<!-- Direction without a concrete shape yet. Becomes Next when scope sharpens. -->

---

## § Exploration

Items surfaced by `/flow:review-brief`'s push-further lens. These don't have a concrete shape yet — they describe a direction worth investigating when relevant code is touched. Each entry includes a **`Surfaces when:`** trigger naming the file paths or area that should re-surface the item, so the `exploration` rule-skill — which Claude loads by judgment, not by path match — can grep this section for trigger matches.

### Template

```markdown
### [Short title]

**Surfaces when:** editing <path glob> or working on <area>
**Direction:** <2-3 sentence sketch of what's worth exploring>
**Origin:** <which PR / review surfaced this>
```

<!-- Real entries go here. -->
