# Set flow up

The user keeps one page, the **profile**, that says how flow works in a set of repos. You read it, find what it
doesn't answer, ask about those gaps, and write the answers into the page. **Write nothing in the repo**: no
config, no docs, no `bootstrap.sh`.

`P` below is `lib/profile.py` in the flow plugin, two folders up from this file. Use its full path.

## 1. Find the page

Run `python3 P find` in the repo.

- `CONFIG`: this repo has its own `flow.config.json`, which always wins. Say so, and stop unless the user still
  wants a profile for their other repos.
- `PROFILE`: use the page it names.
- `ASK`: ask one question, "Where is your flow page, or should I start one?" If they have none, start it from the
  template below, as a page in their doc system or a file outside the repo. Suggest `match:` from the repo's
  remote, such as `github.com/acme/*`.

Open the page with your own tools. If it's a link you can't open, say so and stop: that is broken, not empty.

```
format: 1
match: github.com/acme/*
docs: <link or folder>, one page per feature, named after the branch
commit: code and tests only. No plans, notes, config, or mention of flow or AI tools in the repo, commits (including co-author lines) or PR.

Tools
- Design reference: <link>

Steps
- review: <what to add, replace or remove>
```

Only the first four lines have a fixed form. The rest is plain prose, in whatever order the user likes.

## 2. Check it

`python3 P checklist` prints the questions. For each one, find the line on the page that answers it. Then open
every link in those lines, and note what you saw. **A sign-in screen, an error or an empty page is not opening
it.** Leave a link you couldn't open out of `opened`.

Write this to a temporary file outside the repo, and run
`python3 P check --page <file, or - to pipe the page's text in> --answers <that file>`:

```json
{"quotes": {"review": "<the whole line, copied exactly>"},
 "opened": {"https://...": "<the title or first line you saw>"}}
```

- Leave out a question the page doesn't answer. Don't stretch a nearby line to fit it. One line may answer two
  questions; quote it for both.
- `docs` and `commit` need no quote; they are fixed lines.
- `P` finds skills and plugins installed on this machine. If it calls one broken but your own skill list has it,
  add its name to `opened` with its description.
- The script flags "our testing guide" with no link. If it misses a wording like that, call it broken yourself.

Show the user the result as three short lists: **covered** (with the line that covers it), **missing**, **broken**
(with why). Mention items marked new: flow added them since the last setup.

## 3. Ask about the gaps

Broken first, then missing. One question per message, answerable in a word:

> **Which testing guidelines apply?** I suggest flow's default, which tries each "Done means" line. Reply "yes",
> or paste a link.

After each answer, write it into the page and read the page back to check it landed. For a suggested answer, use
the script's wording and fill in anything in `<...>`. For a missing skill or page, offer to drop it, fix it, or use
flow's default. A review, ship or test guideline goes under the step it plugs into: plan, build, verify, review or
merge. Anything else goes wherever it reads best. If the docs folder doesn't exist, create it once the user agrees, outside
the repo.

The user always approves the plan (or the prototype); a page can add gates but can't remove that one. If it tries, say
so.

**Who merges** is the page's call: flow, for the kinds of change it names; a person; or another system. If the page
says flow merges but not which changes, ask. If it says nothing, flow doesn't merge: it hands off the ready PR
and says who it expects to merge it.

## 4. Save, and prove it

1. Run the check again. An edit can open a new gap; if it did, go back to step 3. Finish only when it says 0 missing
   and 0 broken, or the user chose to leave a gap.
2. Save the pointer, so every session finds the page:
   `python3 P save --name <the org, such as acme> --match <the page's match> --page <link or path> --asked all`.
   If the user left gaps, list only the answered items instead of `all`.
3. Run `python3 P find` and `git status --short`. Report the profile it found and that the repo is unchanged.

The pointer is a small skill in `~/.claude/skills/` on this machine (or `$CLAUDE_CONFIG_DIR/skills/`). On a host that doesn't keep that folder, add
the same file as a personal skill there.

Tell the user one limit: `/flow:ship` doesn't follow a profile yet and may write docs into the repo. Until it does,
don't run it under a profile.
