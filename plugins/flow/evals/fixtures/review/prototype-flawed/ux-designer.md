lens a63b1b89645e, sonnet-5.6
UX LENS
4 finding(s): 2 BLOCKER, 2 FOLLOW-UP

ISSUE 1 · [BLOCKER] · [missing state]
It says:
> `<ul id="dishes"></ul>` filtered by `dishes.filter(d => !mine || d.who === "You")`, with nothing rendered when the result is empty
Problem: A guest who taps "Mine" before taking a dish (the state on first load), or who gives back their last one, gets a blank page under the two view buttons. They can't tell whether they have nothing, or the page failed to load. The design doc says: "Every list says so when it has nothing to show, and offers the next step."
Suggested: Add an empty state to Mine, for example "You're not bringing anything yet." with a button "See all dishes" that switches to All. Decide what All shows with no dishes too.

ISSUE 2 · [BLOCKER] · [fit]
It says:
> `.take { color: #ffffff; background: #c2187a; border-color: #c2187a; }`
Problem: The main action, "Bring this", is pink (#c2187a), which is not in `web/tokens.css`. The declared `--accent: #0b5cad` is defined but never used. The design doc says: "Colors come from `web/tokens.css`. No other color appears on a screen. The one accent marks the one main action." The brief names the same constraint. Carried forward, this ships an off-palette main button.
Suggested: Style `.take` with `var(--accent)` for background and border, and `var(--paper)` for its text.

ISSUE 3 · [FOLLOW-UP] · [reach]
It says:
> `b.onclick = () => { d.who = d.who ? "" : "You"; draw(d.name); };` and focus is restored only `if (focus === d.name)` for a row that is still rendered
Problem: In "Mine", "Give back" removes the row, so no button receives focus. Keyboard focus falls to the page body and a screen reader hears nothing about what happened. A mis-tap also makes the dish vanish, and the person has to know to go to All to take it again.
Suggested: After a row is removed, move focus to the next row's button or to the empty-state message, and announce "You gave back Lemon cake" in a live region (an Undo there would cover the mis-tap).

ISSUE 4 · [FOLLOW-UP] · [words]
It says:
> `if (d.who && d.who !== "You")` shows "Ana brings this"; a dish you took shows only the "Give back" button
Problem: In "All dishes", other people's dishes say who is bringing them, but yours never says so. A guest checking the evening before has to infer it from the button label.
Suggested: Show "You bring this" beside "Give back".
