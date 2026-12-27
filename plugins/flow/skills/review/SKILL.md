---
name: review
description: >-
  The one review of a finished change: bugs, security, accessibility, design, behavior, coverage and plan match, plus any check
  the project's profile adds. A script picks the lenses from the diff, fresh readers run them side by side, and you get one
  verdict. Use when the code is written and before a pull request, or on "review this", "staff review", "security review" or
  "accessibility review". Plans and prototypes go to /flow:review-brief instead.
allowed-tools: Read, Edit, Write, Glob, Grep, Bash, Agent, Skill
---

# Review a finished change

Approach and design were reviewed when they were a plan or a prototype. This stage reads what only the built change can show, once.
A script decides what has to be read and whether it was; you start the readers and fix what they find.

$ARGUMENTS

If lenses are named above, the person wants those looked at now: add `--also <lens>` for each to the first command below.

## 1. Pick

Commit your work first, so every report is about a commit. Then:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" pick
```

It prints one line per lens: `RUN`, `current` (already read, and nothing it cares about changed since) or `not needed`, with the
fact behind it. You can add a lens with `--also`. You can't leave one out: only the diff, the config or the profile does that.

**If it asks about the profile,** read the page it names and run it again with what the page adds, replaces or drops. If the plan
lives on a page, save its text to a file and add `--record <file>` here and in step 3. Lines under the page's `## Adjustments` go to every
reader; when only you can open the page, save them to a file and add `--adjustments <file>`.

## 2. Read, all at once

In one message, start one agent for each line that names a job file:

> Read `<job file>` and do what it says.

Give it nothing else: no summary, no opinion of the change. Use a general agent that can run commands and other skills. For
`RUN /flow:verify-build`, run that skill yourself while they read; for a spike, tell it so. If the design lens and
verify-build both run, start the design lens once verify-build has its pictures. For `RUN review.py tests`, run that.

If you can't start agents here, do the jobs yourself, one at a time. Your own reading isn't a fresh one, so start each report with
`result: unknown: read by the author` and list what you found under it. The verdict then says so instead of calling it clean.

## 3. Verdict

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" verdict
```

Exit 0 means nothing is open. Exit 3 lists what is. Any other exit means it could not tell, which is not a pass.

- **Fix:** check it against the code, because a reader can be wrong. If it is right, fix it. If it isn't, put the reason under
  Decisions in the record and run `pick --again <lens>`; the next reader sees the reason.
- **Ask:** ask the person now, in the loop page's form (`/flow:flow` § 6), with the picture if there is one. Don't answer
  it yourself, and don't go on as if they had. Put their words in the record, then `pick --again <lens>`. If you are inside
  `/flow:ship`, leave it: ship puts it in the draft pull request.
- **A leaked key:** run the verdict before you take one out, so the stage remembers it. It stays under Ask after the line is gone, whatever later readers say. When the person answers that it was replaced, or
  isn't a real key, quote their answer under Decisions and run `pick --replaced "<that quote>" <the file:line it asked about>`. One
  answer can settle several places; two keys on one line need the start of each one's text too, as the verdict shows it.
- **Nits:** fix the cheap ones. **Follow-ups:** one bullet each in this change's history entry, under `### Follow-ups`.
- **`unknown`:** that lens has no result. Run it again. If it fails twice for the same reason, say so instead of a third try.
- **A gap in the project's own rules** is fixed in the project's docs, wherever its profile or config keeps them, never in flow.

After fixing, commit and go back to step 1. Only the lenses whose files changed run again, on what changed. Stop after three
rounds that didn't get it clean and hand over what is left.

Then copy the rows it prints into the feature record's Steps. Never merge.

## 4. A second look, while they iterate

When the person's feedback changes work this stage already read, run this yourself, every time. They never have to ask, and don't ask
them whether to. Quote what they said under Decisions in the record, make the change, commit both, then:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/skills/review/lib/review.py" pick --iteration
```

It measures the change since the last read. A tweak starts nobody. Neither does a fix for something a reader found, unless the person has said more since the readers started, but when it was `design`, `ux`
or `approach` that found it, that one checks the fix. New layout, flow or looks
start `design` and `ux`; a new approach, data or failure handling starts `approach`. If you can see that a "tweak" changes more than it
looks, name the reader with `--also`.

Start them as in step 2, in the background, and **keep working on what the person asked for next.** They read at their own commit. When
they are back, run `verdict --iteration --tokens design=<count> ux=<count>`, with the count your host showed for each reader. If it showed none,
leave that reader out, and never guess one. Handle what it lists as in step 3, and copy its rows into the record, and the lines it prints for Decisions. Tell the person in a
line only what changes something for them. `/flow:ship` counts these reports, so it doesn't read the same change for them again.
