# Set flow up

The user keeps one page, the **profile**, that says how flow works in a set of repos. You read it, find what it
doesn't answer, ask about those gaps, and write the answers into the page. **Write nothing in the repo**: no config,
no docs, no `bootstrap.sh`.

`P` below is `lib/profile.py` in the flow plugin, so `../../lib/profile.py` from this file. Use its full path.

## 1. Find the page

Run `git status --short` and `python3 P find` in the repo.

- `CONFIG`: this repo has its own `flow.config.json`, which always wins. Say so, and stop unless the user still wants
  a profile for their other repos.
- `PROFILE`: use the page it names.
- `ASK` because two profiles match: ask which one covers this repo, then narrow or remove the other.
- `ASK` because of the `origin` remote: flow knows a repo by it, so ask the user to add or correct it first.
- `ASK` for any other reason: ask one question, "Where is your flow page, or should I start one?" If they have none,
  start it as a page in their doc system or a file outside the repo, with the first two lines `python3 P checklist`
  prints. Ask whether it should cover the whole org (`match: github.com/acme/*`). Everything is missing from a new
  page, so go to step 3.

Open the page with your own tools. If you can't, it is broken, not empty. Say what you saw, and ask which they'd like:
connect that tool to Claude and run this again, give you the page's new address, or keep the page as a file here.

## 2. Check it

`python3 P checklist` prints the questions. For each one, find the line on the page that answers it. Then open every
link in those lines, and note what you saw. **A sign-in screen, an error or an empty page is not opening it.** Leave a
link you couldn't open out of `opened`.

Write this to a temporary file outside the repo (delete it when setup ends), and run
`python3 P check --page <file, or - to pipe the page's text in> --answers <that file>`:

```json
{"quotes": {"review": "<the whole line, copied exactly>"},
 "opened": {"https://...": "<the title or first line you saw>"}}
```

- Leave out a question the page doesn't answer. Don't stretch a nearby line to fit it. One line may answer two
  questions; quote it for both.
- `docs` and `commit` need no quote; they are fixed lines.
- `P` finds skills and plugins installed on this machine. If it calls one broken but your own skill list has it, add
  its name to `opened` with its description.
- The script flags "our testing guide" with no link. If it misses a wording like that, call it broken yourself.
- The user always approves the plan (or the prototype). A page can add gates but can't remove that one. If a line
  tries to, call it broken, say why, and suggest the script's `gates` line in its place.

Show the user the result as three short lists: **covered** (with the line that covers it), **missing**, **broken**
(with why). Mention items marked new: flow added them since the last setup.

## 3. Ask about the gaps

Broken first, then missing. One question per message, answerable in a word. If one bad link or skill breaks two items,
ask about it once.

> **Which testing guidelines apply?** I suggest flow's default, which tries out each thing the plan promised.
> Reply "yes", or paste a link.

After each answer, write it into the page and read the page back to check it landed. For a suggested answer, use the
script's wording and fill in anything in `<...>`. For a missing skill or page, offer to fix it or use the script's
suggestion instead; "drop it" means the suggestion. A review, ship or test guideline names the step it plugs into
(`checklist` lists them). Anything else goes wherever it reads best. If the docs folder doesn't exist, create it once
the user agrees, outside the repo. Each repo gets its own folder
inside it, such as `github.com/acme/app`, which flow adds as it writes.

**Who merges** is the page's call: flow, for the kinds of change it names; a person; or another system. If the page
says flow merges but not which changes, ask. Nothing in flow merges yet, so tell a user who picks flow that it will
hand them the PR for now.

## 4. Save, and prove it

1. Run the check again. An edit can open a new gap; if it did, go back to step 3. Finish only when nothing is
   missing or broken, by the script's count or yours, or the user chose to leave a gap (never that approval).
2. Save the pointer, so every session finds the page:
   `python3 P save --name '<the org, such as acme>' --match '<the page's match>' --page '<link or path>'`. Keep the
   single quotes; if a value has one inside, don't run it, and ask the user for a plain value.
3. Run `python3 P find`. If it doesn't say `PROFILE <name>`, setup isn't finished: say why, and fix it.
4. Compare `git status --short` with what it showed before you started, and report that setup changed nothing here.

The pointer is a small skill in `~/.claude/skills/` on this machine (or `$CLAUDE_CONFIG_DIR/skills/`). On a host that
doesn't keep that folder, add the same file as a personal skill there.

Last, run `python3 <the folder P is in>/safety_baseline.py check`. If rules are missing, ask the question in
`SKILL.md`'s Check 1.6 as one more yes-or-no, and run the `apply` command it prints only on a yes.
