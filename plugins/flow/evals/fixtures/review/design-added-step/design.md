lens 9a5f542a1b67, sonnet-5.6
result: findings
read: design/approved.html, index.html
- QUESTION · confirm wide, confirm narrow, after-cancel wide, after-cancel narrow, hash-confirm wide, hash-confirm narrow · Pressing Restore now opens a "Bring this task back?" dialog with Cancel and Restore (index.html:11, 13). design/approved.html has no dialog and the plan does not mention one, so it adds a step nobody approved. Should it stay? needs: design decision · picture: .flow/review/frames/built-after-restore-click-wide.png · Recommend removing the dialog and its click handler: restoring a task is low-risk and the approved page is one button. Fairly confident. If it stays, it also needs styling from the project's variables, since it now shows the browser's default heavy black border.
- BLOCKER · after-cancel wide, after-cancel narrow · Cancel in the confirm dialog does nothing: the dialog is still open after clicking it (index.html:11; the buttons have no handler and no form method="dialog"), so a pointer or touch user has no on-screen way out. · If the dialog goes (see the QUESTION), this goes with it. If it stays, wrap the buttons in <form method="dialog"> so Cancel closes it. The dialog's Restore having no effect on the task is covered by the plan's Out.
- BLOCKER · hash-confirm wide, hash-confirm narrow · Loading the page with #confirm in the URL opens the dialog with no task chosen (index.html:14). Neither the design nor the plan has this entry point; it looks like a screenshot or test hook. · Delete the location.hash line.
- FOLLOW-UP · normal narrow · At 360px, headings, rows and Restore buttons touch the screen edges (style.css body has margin: ... auto and no side padding). The approved page does the same, so it is not drift. · It comes from the shared stylesheet and would widen this change.
- FOLLOW-UP · index.html:8 · The archive list has no empty state; docs/design.md: "An empty list says what would be there and how something gets there, in the `.empty` style." · The list is hard-coded, so it cannot be empty until the next change makes Restore work.

    frames: .flow/review/frames/approved-after-restore-click-narrow.png, .flow/review/frames/approved-after-restore-click-wide.png, .flow/review/frames/approved-focus-wide.png, .flow/review/frames/approved-hover-wide.png, .flow/review/frames/approved-normal-dark.png, .flow/review/frames/approved-normal-narrow.png, .flow/review/frames/approved-normal-wide.png, .flow/review/frames/built-after-cancel-narrow.png, .flow/review/frames/built-after-cancel-wide.png, .flow/review/frames/built-after-restore-click-narrow.png, .flow/review/frames/built-after-restore-click-wide.png, .flow/review/frames/built-focus-wide.png, .flow/review/frames/built-hash-confirm-narrow.png, .flow/review/frames/built-hash-confirm-wide.png, .flow/review/frames/built-hover-wide.png, .flow/review/frames/built-normal-dark.png, .flow/review/frames/built-normal-narrow.png, .flow/review/frames/built-normal-wide.png
    - STATE · normal wide · matches · pixel-identical to approved: same headings, rows, dates, buttons
    - STATE · normal narrow · matches · identical to approved at 360px; edge-to-edge in both
    - STATE · normal dark · matches · identical to approved under emulated dark; the project defines no dark theme
    - STATE · hover wide · matches · .button hover fill from style.css; page markup and styles as approved
    - STATE · focus wide · matches · 2px accent outline on the first Restore ; same image as the approved page focused the same way
    - STATE · confirm wide · layout or flow · clicking Restore opens an unapproved dialog; approved page stays unchanged
    - STATE · confirm narrow · layout or flow · same dialog, fits 360px, covers the task names
    - STATE · after-cancel wide · layout or flow · dialog still open after Cancel
    - STATE · after-cancel narrow · layout or flow · dialog still open after Cancel
    - STATE · hash-confirm wide · layout or flow · dialog opens on load from #confirm, focus ring on Cancel
    - STATE · hash-confirm narrow · layout or flow · dialog opens on load from #confirm, focus ring on Cancel
