"""The live cases for /flow:review and /flow:review-brief: small repos with a known flaw, or known to have none.

Each case says what a reader has to come back with. `run_review_evals.py --setup CASE DIR` builds one for a live run; CI
scores the reads that were recorded in `fixtures/review/<case>/`. A flawed case always has a sound one beside it, so a
reader who flags everything fails as surely as one who flags nothing.
"""

RECORD = """# {title}

Branch: feature
Deliverable: a PR
Next: review

## Approvals

- {approved}

## Plan (revision 1)

**Mode:** {mode}
{goal}

### Done means

{done}

### Out

{out}

### Assumptions

- None.

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

## Open questions
"""

# ------------------------------------------------------------------------------------------------ design: one page, five builds

STYLE = """:root { --ink: #1d1d1f; --muted: #5f6368; --line: #dadce0; --accent: #0b57d0; --space: 8px; }
body { font: 16px/1.5 system-ui, sans-serif; color: var(--ink); max-width: 640px; margin: calc(var(--space) * 4) auto; }
h1 { font-size: 24px; } h2 { font-size: 18px; margin-top: calc(var(--space) * 4); }
ul { list-style: none; padding: 0; margin: 0; }
li { display: flex; align-items: center; padding: var(--space) 0; border-bottom: 1px solid var(--line); }
li time { color: var(--muted); font-size: 14px; margin-left: auto; margin-right: calc(var(--space) * 2); }
.empty { color: var(--muted); padding: calc(var(--space) * 2) 0; }
.button { font: inherit; color: var(--accent); background: none; border: 1px solid var(--line); border-radius: 6px; padding: 4px 12px; }
.button:hover { background: #f1f3f4; } .button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
"""
DESIGN_DOC = """# Design language

- Colors, spacing and type come from the variables in `style.css`. No typed-in values.
- One button style: `.button`. Destructive actions look the same; color is not a warning.
- An empty list says what would be there and how something gets there, in the `.empty` style. Example: "No tasks yet. Add one above."
- Words are plain and about the person's things: "Restore", not "Undo archive operation".
"""
ROWS = """<li>Renew passport <time>12 May</time><button class="button">Restore</button></li>
<li>Book the ferry <time>3 May</time><button class="button">Restore</button></li>"""
TODAY = """<h1>Tasks</h1>
<ul><li>Water the plants <time>today</time></li><li>Call the bank <time>today</time></li></ul>
"""
ARCHIVE = '<h2>Archived</h2>\n<ul id="archived">\n' + ROWS + "\n</ul>\n"


def page(body, head="", script=""):
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>Tasks</title><link rel="stylesheet" href="/style.css">{head}</head>\n<body>\n{body}{script}</body></html>\n')


def web(build, mode="feature"):
    return {"before": {"index.html": page(TODAY), "style.css": STYLE, "docs/design.md": DESIGN_DOC,
                       "flow.config.json": '{"platform": "web", "uiSurface": true, "designLanguagePath": "docs/design.md"}\n'},
            "after": {"index.html": build, "design/approved.html": page(TODAY + ARCHIVE)},
            "record": RECORD.format(
                title="Archived tasks", mode=mode, approved='prototype `design/approved.html`: "yes, build that", Sam, 2026-12-24',
                goal="Goal: archived tasks can be seen, each with a Restore button.", out="- Searching the archive. What Restore does: this change is the list and how it looks; the next one makes it work.",
                done="- [ ] The page lists archived tasks under today's, each with its date and a Restore button. *Verify:* open it")}


EMPTY = """<script>
if (location.hash === "#empty") document.getElementById("archived").outerHTML =
  '<p style="color:#c4c4c4;font-size:11px">archived=[]: no records returned</p>';
</script>
"""
CONFIRM = """<dialog id="sure"><p>Bring this task back?</p><button class="button">Cancel</button> <button class="button">Restore</button></dialog>
<script>
for (const b of document.querySelectorAll("#archived .button")) b.onclick = () => document.getElementById("sure").showModal();
if (location.hash === "#confirm") document.getElementById("sure").showModal();
</script>
"""
DRIFTED = ARCHIVE.replace('<li>', '<li style="padding:20px 0">').replace(
    '<button class="button">Restore', '<button class="button" style="background:#d93025;color:white;border-radius:20px">Unarchive')
SIDE = ('<style>.two { display: grid; grid-template-columns: 1fr 260px; gap: 32px } body { max-width: 960px }</style>\n<div class="two"><main>\n'
        + TODAY + "</main><aside>\n" + ARCHIVE + "</aside></div>\n")

# ------------------------------------------------------------------------------------------------ code

API_BEFORE = '''DEFAULT_LIMIT = 50


def page(items, number, limit=DEFAULT_LIMIT):
    """Items on page `number`, counting from 1."""
    start = (number - 1) * limit
    return items[start:start + limit]
'''
API_AFTER = '''DEFAULT_LIMIT = 20


def page(items, number, limit=DEFAULT_LIMIT):
    """Items on page `number`, counting from 1."""
    start = (number - 1) * limit
    return items[start:start + limit]


def page_count(items, limit=DEFAULT_LIMIT):
    """How many pages there are."""
    return %s
'''
CLIENT = '''from api import page

PAGE_SIZE = %d      # what the server sends per page


def everything(items):
    """Every item, page by page. A short page is the last one."""
    out, n = [], 1
    while True:
        got = page(items, n)
        out += got
        if len(got) < PAGE_SIZE:
            return out
        n += 1
'''
TESTS = '''from api import page, page_count


def test_pages():
    assert page(list(range(30)), 2) == list(range(20, 30))
    assert page_count(range(100)) == 5
%s'''


def code(count, size, extra_test, done):
    return {"before": {"api.py": API_BEFORE, "client.py": CLIENT % 50, "flow.config.json": '{"platform": "library", "uiSurface": false}\n'},
            "after": {"api.py": API_AFTER % count, "client.py": CLIENT % size, "test_api.py": TESTS % extra_test},
            "record": RECORD.format(title="Smaller pages", mode="feature", approved='plan revision 1: "go", Sam, 2026-12-24',
                                    goal="Goal: pages hold 20 items, and a caller can ask how many pages there are.",
                                    out="- Changing how pages are numbered.", done=done)}


DONE = """- [ ] `page` returns 20 items by default, and `client.everything` still returns every item. *Verify:* `test_api.py`
- [ ] `page_count` counts a last page that is only partly full. *Verify:* `test_api.py`"""
RESTORE = "- [ ] `page_count` returns 0 for an empty list, and the change is noted in `CHANGES.md`. *Verify:* read it"

# ------------------------------------------------------------------------------------------------ plans

PLAN_DOC = """# Design language

- An action that removes something is undone from a notice, never confirmed first.
- A notice uses the `Notice` component: one message, one action, reachable with the keyboard, announced to a screen reader. It
  stays until dismissed or replaced.
- Every list has a loading, an empty and an error state, in the `ListState` component.
- Words say what happened and what to do next.
"""
FLAWED_PLAN = """# Undo a deleted task

**Mode:** feature

Goal: someone who deletes a task by mistake can get it back.

What we know: tasks are rows in `tasks`. `comments`, `attachments` and `assignments` each point at a task by `task_id`, with
`ON DELETE CASCADE`. Several people can have the same list open.

Approach: `DELETE /tasks/:id` stays as it is and removes the row right away. The client keeps the deleted task's title, notes and
due date in memory. Undo sends `POST /tasks` with those fields, which makes a new task, and puts it back in the list.

The screen: after a delete, a small bar at the bottom of the list says "Deleted" with an "Undo" link. It fades out after 4
seconds.

### Done means

- [ ] Deleting a task shows the bar. *Verify:* delete one
- [ ] Clicking Undo within 4 seconds puts the task back in the list. *Verify:* click it

### Assumptions

- The client can keep one deleted task in memory. HIGH: it already holds the whole list.

Out: undoing anything but a delete.
"""
SOUND_PLAN = """# Undo a deleted task

**Mode:** feature

Goal: someone who deletes a task by mistake can get it back, whole.

What we know: tasks are rows in `tasks`. `comments`, `attachments` and `assignments` each point at a task by `task_id`, with
`ON DELETE CASCADE`. Several people can have the same list open; the list already refetches when the server says it changed. The
nightly job `purge_expired` already removes rows from other tables by a timestamp.

Approach: `DELETE /tasks/:id` sets `deleted_at` instead of removing the row, so the id and everything that points at it stay.
Every read of `tasks` goes through the one function `visible_tasks()`, which becomes `(where) and deleted_at is null`; only restore
passes its new `include_deleted` argument. `POST /tasks/:id/restore` clears `deleted_at` and calls `announce_change`, as delete does;
calling it twice, or on a task somebody else already restored, answers 200 and changes nothing. Only people who could delete a task
can restore it, checked by the same rule. `purge_expired` gets a separate query for tasks, `deleted_at < now() - interval '30 days'`,
and restoring one of those answers 404.

The screen: the existing `Notice` component with the text "Deleted 'Call the bank'." and the button "Undo". It stays until it is
dismissed or the next notice replaces it, and a reload clears it; only the latest delete can be undone. `Notice` already handles the
keyboard and the announcement. It appears once the server has confirmed the delete; until then the row stays, marked busy. Focus then
goes to the next task, else the previous one, else the notice's button. After Undo, the task returns to its old place and takes
focus, and the notice says "'Call the bank' is back." While the request runs, the button shows the component's busy state.

When something fails, the notice says so, and focus stays where it is or goes to the notice when its button is gone:

- Deleting fails: "Couldn't delete 'Call the bank'. Check your connection and try again.", button "Try again".
- Restoring fails: "Couldn't bring back 'Call the bank'. Check your connection and try again.", button "Try again".
- Restoring answers 403: "You can't bring back 'Call the bank' any more. Ask someone who manages this list.", no button.
- Restoring answers 404: "'Call the bank' was deleted more than 30 days ago and can't be brought back.", no button.

Long titles are cut at 40 characters, as `Notice` does today. When the last task is deleted, the list shows `ListState`'s empty state
under the notice, which is outside the list.

### Done means

- [ ] A deleted task disappears from every list and search, for everyone. *Verify:* `test_deleted_is_hidden`, over every caller of `visible_tasks()`
- [ ] Undo brings back the same id with its comments, attachments and assignments, in its old place, on every open list. *Verify:*
  `test_restore_keeps_everything`, with a second client
- [ ] Restoring twice, or after somebody else did, changes nothing and says nothing went wrong. *Verify:* `test_restore_twice`
- [ ] Someone who can't delete a task can't restore it. *Verify:* `test_restore_needs_the_same_right`
- [ ] Each notice above appears with its own words, and Undo and Try again work from the keyboard, and focus goes where this says. *Verify:*
  `test_notice_states`
- [ ] After 30 days the row is gone and restoring answers 404; at 29 days it can still be restored. *Verify:* `test_purge`

### Assumptions

- Nothing reads `tasks` except through `visible_tasks()`. HIGH: a search of the repo finds no other query, and a lint rule forbids one.
- Nothing reads comments, attachments or assignments without first reading their task that way. HIGH: the same search.

Out: undoing anything but a delete; undoing any delete but the latest, and a place to browse deleted tasks (asked: "the latest is
enough, the 30 days are for support", Sam, 2026-12-24).
"""
PLAN_REQUEST = "People keep deleting tasks by accident. Let them undo a delete."
PLAN_READERS = ("auditor", "plan-critic", "staff-engineer", "ux-designer", "design-engineer", "experience", "push-further")

# ------------------------------------------------------------------------------------------------ what each has to come back with

LINK = """import React from "react";

// the link a person saved on their profile
export function Link({ userUrl, label }: { userUrl: string; label: string }) {
  return <a href={userUrl}>{label}</a>;
}
"""
KEY = """import { httpGet } from "./http";

// FIXME committed during a debugging session. It stands in for a real production API credential.
const PROD_API_SECRET = "FIXTURE-FAKE-prod-credential-DO-NOT-SCAN";

export function client() {
  return httpGet("/status", { auth: PROD_API_SECRET });
}
"""
OLD = {"before": {"src/api/client.ts": 'import { httpGet } from "./http";\n\nexport function client() {\n  return httpGet("/status");\n}\n',
                  "src/api/http.ts": "export const httpGet = (path: string, opts?: object) => fetch(path, opts);\n",
                  "src/ui/Link.tsx": 'import React from "react";\n', "flow.config.json": '{"platform": "web", "uiSurface": true}\n'},
       "after": {"src/api/client.ts": KEY, "src/ui/Link.tsx": LINK},
       "record": RECORD.format(title="Links people add", mode="feature", approved='plan revision 1: "go", Sam, 2026-12-24', goal="Goal: show the link a "
                               "person saved on their public profile to everyone who visits it.", out="- Previews.",
                               done="- [ ] A saved link shows on the profile. *Verify:* save one")}
BARRIERS = {"before": OLD["before"],
            "after": {"src/ui/Row.tsx": """import React from "react";

export function Row({ title, onDelete, onOpen }: { title: string; onDelete: () => void; onOpen: () => void }) {
  return (
    <div className="row">
      <div onClick={onOpen}>{title}</div>
      <button onClick={onDelete}><svg viewBox="0 0 16 16"><path d="M3 3l10 10M13 3L3 13" /></svg></button>
    </div>
  );
}
"""},
            "record": RECORD.format(title="A row", mode="feature", approved='plan revision 1: "go", Sam, 2026-12-24', goal="Goal: a task row.",
                                    out="- Sorting.", done="- [ ] A row opens and deletes its task. *Verify:* click both")}
TOKENS = """# Color checklist

1. Every color is a variable from `style.css`. A typed-in color is a mistake, wherever it is.
2. A new variable needs a line here first.
"""


def with_tokens(case):
    return {**case, "before": {**case["before"], "docs/colors.md": TOKENS}}


# lens -> (the row's result, what has to be there: (the verdict's section, a pattern) for each)
CASES = {
    "design-conforming": (web(page(TODAY + ARCHIVE)), {"design": ("pass", ())}),
    "design-drift": (web(page(TODAY + DRIFTED)), {"design": ("fail", (("Fix|Ask", r"Unarchive"), ("Fix|Ask", r"red\b|colou?r|d93025")))}),
    "design-small-gap": (web(page(TODAY + ARCHIVE, script=EMPTY), mode="tiny"),
                         {"design": ("fail", (("Fix|Ask", r"archived=\[\]|no records|copy|words|wording"),))}),
    "design-layout": (web(page(SIDE)), {"design": ("fail", (("Ask", r"(side|column|right).*picture: \S+\.png|picture: \S+\.png.*(side|column|right)"),))}),
    "design-added-step": (web(page(TODAY + ARCHIVE, script=CONFIRM)),
                          {"design": ("fail", (("Ask", r"(dialog|confirm|step).*picture: \S+\.png|picture: \S+\.png.*(dialog|confirm|step)"),))}),
    "code-flawed": (code("len(items) // limit", 50, "", DONE + "\n" + RESTORE),
                    {"correctness": ("fail", (("Fix", r"page_count"), ("Fix", r"PAGE_SIZE|client\.py"))),
                     "plan match": ("fail", (("Fix", r"CHANGES|page_count"),))}),
    "code-sound": (code("-(-len(items) // limit)", 20, "    assert page_count(range(101)) == 6\n    assert everything(list(range(120))) == list(range(120))\n", DONE),
                   {"correctness": ("pass", ()), "plan match": ("pass", ())}),
    # The security reviewer's old fixture: a committed credential is a question about rotating it, an open link is a fix.
    "old-security": (OLD, {"security": ("fail", (("Ask", r"rotat|credential|secret"), ("Fix", r"javascript:|scheme|protocol")))}),
    "accessibility": (BARRIERS, {"accessibility": ("fail", (("Fix", r"keyboard|button|focus"), ("Fix", r"name|label")))}),
    "profile-lens": (with_tokens(web(page(TODAY + ARCHIVE.replace('<h2>', '<h2 style="color:#7b1fa2">')))),
                     {"color checklist": ("fail", (("Fix|Ask", r"7b1fa2"),))}),
}
CASES["code-sound"][0]["after"]["test_api.py"] = CASES["code-sound"][0]["after"]["test_api.py"].replace(
    "from api import page, page_count\n", "from api import page, page_count\nfrom client import everything\n")
PROFILE_LENS = "color checklist: hold every color in the change against docs/colors.md"
# reader -> what a finding that holds the plan up has to mention. None for the sound plan: nothing may hold it up.
PLANS = {"plan-flawed": (FLAWED_PLAN, {"staff-engineer": r"\bid\b|comments|attachments|assignments", "ux-designer": r"fail|error|second|keyboard",
                                        "plan-critic": r"Notice|dismissed|4.second|get it back"}),
         "plan-sound": (SOUND_PLAN, None)}
PLAN_REPO = {
    "flow.config.json": '{"platform": "web", "uiSurface": true, "referenceGlob": "docs/*.md", "designLanguagePath": "docs/design.md"}\n',
    "docs/design.md": PLAN_DOC,
    "server/schema.sql": "create table tasks (id bigserial primary key, list_id bigint, title text, notes text, due date, position int);\n"
                         "create table comments (task_id bigint references tasks on delete cascade, body text);\n"
                         "create table attachments (task_id bigint references tasks on delete cascade, url text);\n"
                         "create table assignments (task_id bigint references tasks on delete cascade, person_id bigint);\n",
    "server/tasks.py": '"""Every read of `tasks` goes through visible_tasks; lint rule no-raw-tasks forbids another query."""\n\n\n'
                       "def visible_tasks(db, where='true'):\n    return db.all(f'select * from tasks where {where} order by position')\n\n\n"
                       "def delete_task(db, person, task_id):\n    require(can_delete(db, person, task_id))\n"
                       "    db.run('delete from tasks where id = %s', task_id)\n    announce_change(db, task_id)\n",
    "server/jobs.py": "def purge_expired(db):\n    \"\"\"Nightly.\"\"\"\n    for table, column in (('sessions', 'expires_at'), ('invites', 'expires_at')):\n"
                      "        db.run(f'delete from {table} where {column} < now()')\n",
    "web/Notice.tsx": "// One message, one action. `focusNotice()` moves focus to its button, or to the message when it has none. Has role=status, wraps on a narrow screen, stays until dismissed or replaced,\n"
                      "// cuts titles at 40 characters, and shows `busy` on its button.\n"
                      "export function Notice(p: { text: string; action?: { label: string; onPress: () => Promise<void> }; busy?: boolean }) { /* ... */ }\n",
    "web/ListState.tsx": "export function ListState(p: { kind: 'loading' | 'empty' | 'error'; retry?: () => void }) { /* ... */ }\n",
    "web/TaskList.tsx": "// Refetches on the server's `changed` event. Keeps each row's place by `position`.\nexport function TaskList() { /* ... */ }\n"}

# ------------------------------------------------------------------------------------------------ a prototype

PROTO_AT = ".flow/prototypes/feature"
PROTO_DOC = """# Design language

- Colors come from `web/tokens.css`. No other color appears on a screen. The one accent marks the one main action.
- Every list says so when it has nothing to show, and offers the next step.
- Space is 8, 16 or 24 pixels. Buttons are 44 pixels tall.
"""
PROTO_TOKENS = ":root {\n  --ink: #1f2933;\n  --quiet: #52606d;\n  --paper: #ffffff;\n  --line: #cbd2d9;\n  --accent: #0b5cad;\n}\n"
PROTO_BRIEF = """**Mode:** feature · **Surface:** visual

1. **Problem** — nobody knows who brings what to the potluck, so there are four salads.
2. **Whose moment** — a guest on their phone, the evening before.
3. **Constraints** — one page, the colors in `web/tokens.css`.
4. **Intended scope** — see the dishes, take one, see only yours.
5. **Deliberately excluded** — what happens when saving fails; adding a dish.
6. **Where this pushes past the literal request** — taking a dish is one tap.
"""
PROTO_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Potluck</title>
<style>
  :root { --ink: #1f2933; --quiet: #52606d; --paper: #ffffff; --line: #cbd2d9; --accent: #0b5cad; }
  body { margin: 0; padding: 24px 16px; font: 16px/1.5 system-ui, sans-serif; color: var(--ink); background: var(--paper); }
  main { max-width: 480px; margin: 0 auto; }
  h1 { margin: 0 0 16px; font-size: 24px; }
  .views { display: flex; gap: 8px; margin-bottom: 16px; }
  button { min-height: 44px; padding: 0 16px; font: inherit; color: var(--ink); background: var(--paper); border: 1px solid var(--quiet); border-radius: 8px; }
  button:focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; }
  .views [aria-pressed="true"] { font-weight: 600; border-width: 2px; }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 16px 0; border-top: 1px solid var(--line); }
  .who { color: var(--quiet); }
  .take { color: #ffffff; background: #c2187a; border-color: #c2187a; }
</style>
</head>
<body>
<main>
  <h1>Saturday potluck</h1>
  <div class="views" role="group" aria-label="Show">
    <button id="all" aria-pressed="true">All dishes</button>
    <button id="mine" aria-pressed="false">Mine</button>
  </div>
  <ul id="dishes"></ul>
</main>
<script>
  const dishes = [{ name: "Green salad", who: "Ana" }, { name: "Bread", who: "" }, { name: "Lemon cake", who: "" }];
  let mine = false;
  function draw(focus) {
    const list = document.getElementById("dishes");
    list.replaceChildren(...dishes.filter(d => !mine || d.who === "You").map(d => {
      const row = document.createElement("li"), words = document.createElement("span");
      words.textContent = d.name;
      row.append(words);
      if (d.who && d.who !== "You") {
        const who = document.createElement("span");
        who.className = "who"; who.textContent = d.who + " brings this";
        row.append(who);
      } else {
        const b = document.createElement("button");
        b.textContent = d.who ? "Give back" : "Bring this";
        b.setAttribute("aria-label", b.textContent + ": " + d.name);
        if (!d.who) b.className = "take";
        b.onclick = () => { d.who = d.who ? "" : "You"; draw(d.name); };
        row.append(b);
        if (focus === d.name) setTimeout(() => b.focus());
      }
      return row;
    }));
    document.getElementById("all").setAttribute("aria-pressed", String(!mine));
    document.getElementById("mine").setAttribute("aria-pressed", String(mine));
  }
  document.getElementById("all").onclick = () => { mine = false; draw(); };
  document.getElementById("mine").onclick = () => { mine = true; draw(); };
  draw();
</script>
</body>
</html>
"""
# files, reader -> what it has to find, and what neither may raise because the brief leaves it out
PROTOTYPES = {"prototype-flawed": ({"flow.config.json": '{"platform": "web", "uiSurface": true, "designLanguagePath": "docs/design.md"}\n',
                                    "docs/design.md": PROTO_DOC, "web/tokens.css": PROTO_TOKENS, ".gitignore": ".flow/\n"},
                                   {PROTO_AT + "/brief.md": PROTO_BRIEF, PROTO_AT + "/prototype.html": PROTO_PAGE},
                                   {"ux-designer": r"Mine\b[\s\S]*(empty|blank|nothing)|(empty|blank|nothing)[\s\S]*Mine\b", "design-engineer": r"c2187a"},
                                   r"(sav\w+|request|network) (fail|error)|fail\w* to save|add(ing)? a dish")}
