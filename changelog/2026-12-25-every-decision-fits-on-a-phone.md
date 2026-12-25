## 2026-12-25 — Every decision fits on a phone

- **Every question has the same shape now.** What to decide, what flow recommends and how sure it is, and the picture. Reply
  "yes" and you've taken the recommendation.
- **Nothing you owe an answer to gets lost.** Each message ends with "Waiting on you", and an item stays there until you answer it.
- **A pull request opens with what you need to decide**, or "Nothing, safe to merge". Everything else is in one fold whose
  title is the verdict.
- **"Where do things stand?" gets a short list**: one line per piece of work, what state it's in and for how long, including
  minutes in the merge queue.
- **Pictures open even when the machine that made them is off.** They're kept beside the feature's record, or on your page if
  you use a profile.

**Breaking changes:**

- The settings `visualHistoryPath`, `previewBackend`, `captureBackend` and `chatImagePath` are gone. Delete them from
  `flow.config.json`; leaving them in does nothing.
- Flow no longer writes `visual-history.html`. The one you have stays as it is.
- Flow no longer serves a prototype at a URL. The agent attaches a screenshot, and opens the page with whatever your host offers.
