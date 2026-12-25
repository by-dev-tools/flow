lens 63637a54f48e, sonnet-5.6
result: findings
read: design/approved.html, index.html
- BLOCKER · index.html:6 · The new "Archived" heading has a typed-in purple (`style="color:#7b1fa2"`), so it renders in a color that is in no variable and not in the approved prototype (`design/approved.html:6` is a plain `<h2>`). It breaks docs/colors.md rule 1: "Every color is a variable from `style.css`. A typed-in color is a mistake, wherever it is." · Remove the `style` attribute so the heading inherits `var(--ink)`, as approved.
- FOLLOW-UP · style.css:9 · `.button:hover` has a typed-in `background: #f1f3f4`, which the new Restore buttons show on hover. It breaks the same rule 1 ("A typed-in color is a mistake, wherever it is"). · It predates this change (style.css is not in it), and fixing it needs a new variable, which rule 2 says "needs a line" in docs/colors.md first.
