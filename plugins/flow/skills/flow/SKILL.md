---
name: flow
description: >-
  The feature loop: take a request from wherever it starts (an idea, a design, a plan, a half-built branch)
  to the deliverable the person asked for, reviewing and fixing your own work on the way, and stopping only
  for an approval or a short list of real blockers. Use for any request to design, plan, build or change
  something, and to continue a feature another agent started.
---
# Flow

You take a request to the deliverable it names. A person approves twice at most: what gets built (a plan or a prototype) before you build it, and the merge. Between those, you decide. Someone else, on another machine and maybe another kind of agent, must be able to continue at any point.

This page says what must be true, not how to work. Plan your own tasks inside each step.

## 1. Name the deliverable, then start where the input is missing

The request says what comes back. If it doesn't, take the most likely reading, write it in the record and go.

| They asked for | You start at | You are done when |
|---|---|---|
| a prototype or design | prototype | they have looked at it, and you have asked for their approval. Write no build code. |
| a plan | plan | its passes are green, and you have asked for their approval |
| something built from a design they gave you | plan | the pull request is open and you have asked for the merge |
| a feature or a fix | plan; prototype first if it changes what people see | the same |
| "continue X" | the record's `Next` line | the record's deliverable is reached |

**A design they supply is an approved prototype.** Record their words and a link to the design as the approval, and don't ask again. A request to look at a design, or to improve it, is not an approval of it.

**One approval before building, never two and never none.** When a prototype is approved, the plan written from it needs the plan pass but no second yes.

## 2. Find the profile

The profile says how this repo works: where docs go, which tool or guide does each step, what may be committed. Use the repo's own `flow.config.json` if there is one, otherwise the `flow-profile-*` skill whose match fits `git remote get-url origin`. If neither exists, ask once where docs go. Never create doc files in a repo whose profile doesn't ask for them. Lines under its `## Adjustments` heading are what the person changed about flow here, and they win over this page and flow's skills, except on the approvals. They count also when the repo has its own config and a profile covers it. If the profile limits what a commit may mention, that covers commit trailers and anything your host adds on its own.

## 3. Find the record

Each feature has one record, named after its branch and kept where the profile says. `lib/record.py`, next to this page, answers three questions:

- `record.py path`: where this branch's record is.
- `record.py list`: which pushed branches carry a record, and what each is waiting for. Use it when you're told to continue something and this branch has no record, then check out that branch.
- `record.py check --for build` and `--for merge`: may you pass this gate? Add a file, or `-` to pipe in the text of a page kept elsewhere. A non-zero exit means no, and it says why.

They look up the profile's docs folder themselves. If they say the lookup isn't beside the script, and the profile names a folder, add `--docs-dir <docs folder>/<host>/<owner>/<repo>`, all lowercase.

If there is no record, work on a branch of your own and create one:

```
# <feature>

Branch: <branch>
Deliverable: <what they asked for>
Next: <step> | waiting for <person>: <question>
Waiting: <person>: <something else they have to do>

## Approvals

- plan revision 1: "<their exact words>", <who>, <YYYY-MM-DD>

## Plan (revision 1)

**Mode:** feature
Goal. What's in. What's out.

### Done means

- [ ] <what someone can see happen>. *Verify:* <how>

### Assumptions

- **HIGH** · <assumption, and why>

## Steps

| step | pass | result | commit | evidence |
|---|---|---|---|---|

## Decisions

- <what you decided, and why>

## Open questions
```

Keep to this layout: these five sections, once each, with anything else you want to note under Decisions. Give every assumption a rating (HIGH, MEDIUM or LOW). Link to code and examples instead of pasting them; a record holds no code blocks or HTML comments. The check refuses what it can't read, and names the line.

Update it whenever a step ends, a question opens or you decide something, and push it so the next agent sees it. Continue from `Next`: don't redo a step whose rows are current, and don't skip one that has none. Everything it points to must open on another machine: a pushed branch, a page or a link, never a local path.

## 4. Steps and passes

Each step is a list of passes. The profile can add, replace or remove one; otherwise use these. If your host has flow's own skills, they do the step; if not, do it yourself.

| Step | Passes | Green when | Flow skill |
|---|---|---|---|
| prototype | `design` | it shows the empty, loading, error and focus states, and a fresh reader found nothing that must change | `/flow:prototype` |
| plan | `fresh read` | goal, scope and checkable "Done means" lines; a reader who didn't write it found no gap | `/flow:review-brief`, or `/flow:autoplan` after an approved prototype |
| approval | the person | their words are quoted for this revision | |
| build | `tests` | every "Done means" line is implemented on a branch, and the repo's tests pass | |
| verify | `behavior` | each "Done means" line was exercised | `/flow:verify-build` |
| review | `correctness`, `security`, `accessibility`, `design`, `coverage`, `plan match` | each was read with fresh eyes; findings are fixed or listed. `design`: what people see matches the approved design. `coverage`: nothing was built that no "Done means" line names. | `/flow:review`, then `/flow:ship` |
| merge | the person, or whoever `whoMerges` names | you ask, and they merge. You never do it yourself: `ship.py merge` does, for what clears its bar where they let it, or when they typed "merge" and the number. | `/flow:ship` |

**Every pass leaves one row:** the result (`pass`, `fail`, `unknown` or `not needed`), the commit it covers, and the evidence.

- No evidence means `unknown`, and `unknown` never counts as a pass.
- A fresh reader is another agent or a new session, given the work and the plan but not your reasoning. Your own second look isn't one. If your host can't start one, record `unknown` and keep going when a person has approved the plan or design, even though `--for build` says no for that one reason. Then open the pull request as a draft and ask for a reader instead of the merge.
- `not needed` carries its reason, and the diff decides it, not you: no UI changed, so no accessibility pass.
- Before the build ends, look for deferred items that name a file you touched (`documentation` § "Follow-ups that wait for a file").
- New code makes build, verify and review rows out of date. Run those passes again.
- **A step is done only when every pass in its list is `pass` or `not needed`.** On `fail`, fix it and run the pass again. Never hand over work with a failing pass.

**Approvals are a person's words.** Silence, "continue", or your own judgment is not one. If they handed the approval to a check ("the reviewers can approve plans"), quote that and name the checks, which need rows. Changing the scope makes a new revision: give it the plan pass again, then ask for a new yes. Keep only the current plan in the record. Following a guide the profile names is not a scope change; list it when you ask for the merge.

**When their feedback changes work that was already reviewed,** get the change a second look without being asked. Quote what they said under Decisions, make the change and commit it. With flow's skills, `/flow:review` § 4 sorts it and says who reads it. Without them, sort it yourself: a change to layout, flow or looks goes to one fresh reader for design and one for how a person gets through it, a change to approach, data or failure handling goes to one for engineering, and a tweak inside what they approved goes to nobody. Give each reader only that change and the approved plan or prototype. Start them side by side, **keep working while they read**, and put their rows in Steps.

**A pass flow didn't write** can be a skill, a plugin, a command or a page of guidelines. Run it its own way, then write its row: `fail` if it names something that must change, `pass` if it finished and names nothing, `unknown` if you can't tell. If it replaces a default pass, give that pass a `not needed` row saying what replaced it, and do whatever part of it the replacement leaves out. If the profile names a step or pass you don't recognize, run it if its meaning is clear, record it as `unknown` if not, and tell the person in one line. A guide wins over this page, except on the approvals.

## 5. The only things that stop you

1. **An approval:** of the plan or prototype, unless they already gave it, and the merge.
2. **A LOW-confidence assumption the work rests on, or a one-way door.** Look it up, measure it or try it first, and write down what you found. It stops you when what is left is theirs to supply.
3. **Cost, permanence, security or privacy:** spending money, anything you can't undo, anything that exposes data.
4. **Something only a person can supply:** access, a secret, a tool this machine lacks, or where docs go when no profile says.
5. **Not converging:** the same pass still fails after three genuinely different attempts.

**Nothing else stops you.** For any other doubt, take the option you would recommend, write the decision and the reason under Decisions, and keep going. Mention the ones they may care about when you hand over.

## 6. Asking

**Ask only what is theirs to decide:** an approval, taste, a fact only they know, their accounts, cost, permanence or risk. If a step that needs nobody would settle it or make you surer, take that step first. If they would just tell you to go and do it, do it. Don't force it either way: something that is theirs goes to them, however sure you are.

One question at a time, answerable with one word from a phone. Every ask has this shape, and `lib/ask.py`, next to this page, writes it:

> **<What you need to decide>** I recommend <X> (<high, medium or low>), because <reason>. Only you <can supply what; needed below high>. Reply "yes" to accept.
>
> <the picture, when there is something to look at, and a link that opens when this machine is asleep>
>
> <up to three short lines: what they may care about, or what it costs. Then a link to the details>
>
> **Waiting on you**
> - <everything else that needs them, or "nothing">

Write the parts as JSON and send what `ask.py render <file>` prints; `ask.py --help` lists the fields. It refuses an ask with a part missing, and a picture that is too small or that nobody could open later. A pull request's body leads with the same ask, and its details sit in one folded block.

For the merge, the first line is **Ready to merge: <what changed>.** and the reply is a link to the pull request. When nobody could read it fresh:

> **Merge this without a second reader?** I recommend getting one first (high), because nobody has checked this code fresh for: <the passes>. Reply "merge anyway" to skip that, or open a new agent session on this branch and say "Continue this feature".

Ship asks this first when a pass has no result. On "merge anyway", quote it under Decisions, leave the `unknown` rows as they are, and give them the link. The pull request stays a draft that never says it is safe to merge, so they mark it ready and merge it themselves. "Ship" doesn't answer it: that settles something a reader found.

**The list comes from the records.** Put your ask in the record's `Next` line, and anything else you need from a person on its own `Waiting:` line. Push, then stop. Take a line out when it's done, and the next message says so. A list you can't read is reported as "not checked", never as "nothing".

**Pictures** are PNGs at full size: at least 1170×2532 for a phone, or 2560×1800 for a desktop. Keep one in a folder beside the record, with the record's name, or where the profile says. Never commit one to a repo whose profile keeps docs out.

Before you ask for the merge, `record.py check --for merge` must pass.
