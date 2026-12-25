# One review of the build, and design mistakes caught before it

- **Your plan or prototype now gets the design, UX and engineering readers too**, at the same time as the plan critic and
  the auditor. Mistakes in approach or flow come back before any code is written.
- **`/flow:review` replaces four separate reviews.** A script picks the checks your change needs, fresh readers do them at the
  same time, and you get one answer: what to fix, what to decide, and at most five nits.
- **Flow never changes your layout or steps without asking.** The build is compared with the design you approved. If something
  moved, or a step was added, you get a question with a picture, even on a tiny change.
- **Your profile can add its own check.** Write a line such as "review: add a pass, the token checklist at <link>", and it runs
  with the others.
- **A check that didn't run can't look like a pass.** Anything unread, or changed after it was read, makes the PR a draft
  that says so.
- **A password or key the review finds is taken out before anything is pushed.** If that can't be done, flow stops and asks.

**Breaking changes:**

- `/flow:staff-review`, `/flow:security-review`, `/flow:accessibility-review` and `/flow:audit-skips` are gone. Use
  `/flow:review`. To have one area read whatever changed, name it: `/flow:review accessibility`.
- If you wrote your own skill or hook that calls one of those, point it at `/flow:review`. No setting changes.
