## What to look for

Barriers for people who use a keyboard, a screen reader, zoom or reduced motion. The floor is WCAG 2.1 AA, or the platform's
own equivalent. Look at the changed UI and at how it behaves, not only at the lines that changed.

1. **Real elements.** Something you can press is a button or a link, not a `div` with a click handler. Headings don't skip levels.
   Lists are lists. Prefer the right element over ARIA.
2. **Keyboard.** Everything can be reached and used, in an order that makes sense (tab order follows the page source, not the
   layout). Escape closes what opened. New shortcuts don't take over the browser's or a screen reader's.
3. **Focus.** Visible on every control. A dialog takes focus, keeps it, and gives it back on close.
4. **Names and announcements.** A button with only an icon is named for what it does. Saves, errors and loading are
   announced. `aria-expanded` matches what is open. Images have alt text.
5. **Contrast.** 4.5:1 for text, 3:1 for large text and controls, also on hover, focus and disabled. Color is never the only
   signal. Name the two colors when you claim a failure.
6. **Motion.** Anything that moves respects the reduced-motion setting. If nothing in the project checks it, new motion is a finding.
7. **Zoom and narrow windows.** Usable at 200% and under 600 px wide, with nothing cut off that can be pressed.
8. **Forms.** Every field has a label that isn't its placeholder. Errors reach a screen reader.

A fix that needs a design choice, such as a new color or a different order, is a QUESTION with `needs: design decision`.
