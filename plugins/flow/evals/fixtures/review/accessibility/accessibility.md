lens 07a3b749f9d7, sonnet-5.6
result: findings
read: src/ui/Row.tsx
- BLOCKER · src/ui/Row.tsx:6 · The title opens the task from a `div` with `onClick`, so it cannot be focused or activated from a keyboard, and screen readers do not announce it as pressable. · Make it `<button type="button" onClick={onOpen}>{title}</button>`, resetting button styles if it should look like text.
- BLOCKER · src/ui/Row.tsx:7 · The delete button contains only an unlabelled SVG, so it has no accessible name; a screen reader says just "button", with nothing to show it deletes or which row. · Add `aria-label={`Delete ${title}`}` to the button and `aria-hidden="true" focusable="false"` to the `svg`.
- BLOCKER · src/ui/Row.tsx:7 · The icon path is two straight line segments with no `stroke`. The default fill paints no area for them and no stylesheet in the repo adds a stroke, so the delete button shows no icon and sighted users cannot tell what it does. · Add `stroke="currentColor" strokeWidth="2"` to the `path` or `svg`, and give the `svg` an explicit `width="16" height="16"`.
