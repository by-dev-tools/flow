# Profiles and portability — one flow, many settings

**Date:** 2026-12-22
**Status:** decision doc for Phases 1–7 of the [model-era refresh](../handoffs/2026-12-22-model-era-workflow-refresh.md). Point-in-time.
**Mode:** spike. No plugin code changed.
**Companion:** [the inventory](2026-12-flow-inventory.md).

**How sure each claim is:** *measured* means I ran it on 2026-12-22. *Docs* means the vendor's page says so
and nobody has tried it here. Everything about Devin, Figma, Paper and Notion is *docs*.

## Answer

**Yes, one company doc is enough: no fork, and nothing in the company repo.** The plugin comes unchanged
from the public marketplace. Ben keeps one readable page, the **profile**. It says where docs go, what may be
committed, and which passes to add, replace or remove. Everything else is inherited, including updates.

The design has three parts:

1. **Passes.** Each step of the loop is a list of small checks. Flow's own reviewers are the defaults.
2. **A profile.** One markdown page that edits those lists and points at tools and guides.
3. **A feature record.** One page per feature, holding the plan, approvals, results and the next step. Any
   agent can continue from it.

I tested a one-page version of this on agents with no plugin system. It held, including both human gates
(§9). Two parts still need Ben's work setup to confirm (§11).

## 1. Steps, passes, and the one contract

| Step | Default passes |
|---|---|
| plan | fresh read (auditor, plan critic, experience) |
| approval | Ben |
| build | the repo's own checks |
| verify | behavior: each "Done means" line exercised |
| review | correctness, security, accessibility, design and experience, coverage, plan match |
| merge | Ben, except the classes Phase 7 releases |

**Every pass, whoever wrote it, leaves one row:** result (`pass`, `fail`, `unknown`, or `not needed` with the
reason), the commit it covers, and the evidence. Questions go to Ben in the one-shape form. Three rules make this enough to gate on:

- No evidence means `unknown`, and `unknown` is never a pass.
- New commits make a verify or review row out of date.
- A step passes only when every pass in its list is `pass` or `not needed`. The diff decides `not needed` (no UI, so no accessibility pass), not the agent's word.

This contract is flow's real core. It also replaces most of the skip audit: a skipped pass has no row.

**A profile can add, replace or remove a pass, or leave the list alone.** Ben's example (keep the
four lenses and accessibility, add a design-system check) is one line.

**Ordering:** not needed. Steps are ordered; passes inside a step are independent. If a company pipeline has
its own order, it is one pass.

**A pass that returns free text:** the agent that ran it writes the row. `fail` if the text names something that
must change, `pass` if it finished and names nothing, `unknown` if it can't tell. No parser.

**Filling gaps:** the agent reads the company guide, compares it with the default pass it replaces, and does
only what's missing. *Measured:* given a review guide that says "security is not covered here", the agent,
following this rule on the loop page, ran a security pass as well. No coverage list to maintain, and no question for Ben.

## 2. The profile: prose, with four fixed lines

```markdown
---
name: flow-profile-acme
description: Flow profile for repositories under github.com/acme/*.
---
format: 1
match: github.com/acme/*
docs: Notion, under <link>. One page per feature, named after the branch.
commit: code and tests only. No plans, notes, config or mention of flow or AI tools in the repo, commits or PR.

Tools
- Prototypes: Figma, in <file link>. Fall back to HTML.
- Design reference: <design system link>. Give it to every design pass.

Steps
- review: add a pass, <design-system checklist link>. Add a pass, the `acme-review` skill. Keep the rest.
- verify: replace `behavior` with <testing guide link>.
- merge: PR text follows <PR guide link>.
```

| | Prose with four fixed lines | JSON config |
|---|---|---|
| Ben maintains it by | editing a page, or telling an agent | editing keys, or an agent does |
| "Follow our testing guide, but keep accessibility" | one sentence | new keys and a schema change |
| Unknown entry | the agent can read the intent | ignored or an error |
| Read by a script | only the four lines | everything |

**Recommend prose.** The gates stay deterministic because they never read the prose. They read the record:
rows, commits and approvals. A profile can change *which* passes run. It can't change what counts as a
pass, and it can't remove Ben's two approvals.

**Personal repos** keep a committed `flow.config.json`, cut from 41 settings to 9 (see the inventory). It is the
same profile in the form that existing repos already have.

## 3. Where the profile lives, and how flow finds it

**One copy, kept wherever Ben likes to edit it, plus a two-line pointer that travels with his account.** The
pointer is a tiny skill named `flow-profile-<name>` whose body is a link. Hosts show every skill's
name and description at session start, so the agent sees which profile matches before it does anything.

Lookup order: the repo's own `flow.config.json`, then the `flow-profile-*` skill that matches the git remote. If
neither exists, ask. **Never fall back to writing files.** Today, with no config, every doc
setting resolves to `dev-docs/…` with a warning (*measured*).

| Where the doc lives | Good for | Watch out for |
|---|---|---|
| **Notion page (recommended for work)** | edit from the phone; the same page for Claude and Devin | teammates with edit rights can change it, so keep it private |
| The skill file itself | no second fetch | one copy per host, so they drift |
| Company-internal repo | versioned | needs that repo's access on every host |

| Host | Where the pointer goes | Status |
|---|---|---|
| Claude Code on a laptop | `~/.claude/skills/` | docs |
| Claude in Conductor cloud | the machine image, like flow itself | the image was measured to hold flow's install; a profile there is untested |
| Claude's own cloud | a skill turned on for the claude.ai account; `~/.claude/skills/` [doesn't load there](https://code.claude.com/docs/en/skills) | docs |
| Devin | a personal skill on the Customize page; needs no repo | [docs](https://docs.devin.ai/product-guides/skills) |

**Setup is a conversation.** "Set up flow for work: docs in Notion here, prototypes in Figma, use our
review guide." Flow writes the page and the pointer, reads both back, and shows the resulting pass list.

## 4. The compatibility promise

**A flow update must never break a company profile.** Two things are versioned: the profile format
(`format: 1`) and the pass contract (four results, commit, evidence, two approvals).

- Within a format, flow only adds. Step names and default pass names are public; a renamed pass keeps its old name as an alias.
- **Something flow doesn't recognize is never dropped silently.** It runs as an added pass if its meaning is
  clear, otherwise it's recorded as `unknown`. Ben gets one line either way.
- New default passes in an update apply at once. That is the point of inheriting. A removed pass stays removed.
- A format change ships with flow offering to rewrite the page, never a failed run.
- An eval keeps a sample company profile and runs it against every release.

## 5. The feature record, and handing a feature between agents

One page per feature, named after the branch:

```
# <feature>
Branch · Next: <step> | waiting for Ben: <question>
## Plan (revision N)      goal, in, out, "Done means", assumptions
## Approvals              "<exact words>", who, when, which revision
## Steps                  one row per pass
## Open questions
```

**Where it lives.** Personal: this *is* Phase 2's one-plan-file-per-branch, committed. Not a second file. Gate 1's
committed approval lines (`**Prototype approved:**`) already sit in the plan, so they become its Approvals
section. Work: the same text on a Notion page.

**How a new agent joins.** Its first step is always to look for the record. `Next` says where it is. It doesn't
redo a step whose rows are current, or skip one that has none. A scope change makes a new revision and
voids the approval. *Measured:* an agent told only "Continue the search feature" found the record, saw no
approval, and asked instead of building. It also spotted that the plan broke a company guide, wrote
revision 2, and noted that "continue" was not a yes.

**Everything a record points to must open on another machine:** a pushed branch, a page or a link, never a
local path. That rule is `/flow:handoff`'s, and it's the only part still needed.

**Questions reach Ben** two ways from any agent: in that agent's own chat, and in the record's `Next` line. The
orchestrator's status digest reads those lines, so its "Waiting on you" list covers Devin too.

**Reuse:** the plan file and gate-1 approval lines stay. `/flow:handoff` and its brief go. No new mechanism.

**Known gap:** two agents could edit one record at once. `Next` names who holds the step, but nothing locks it. Fine
for one person's features; revisit if it bites.

## 6. Docs, tools and pictures

**No sink adapter.** The program expected one shaped like `dispatchBackend`. That can't work: it renders shell
commands, and an agent reaches Notion through its own MCP connection, which no shell command can call. So
the agent writes the page with its own tool, then reads it back. For the gates, it pipes the page text into
one small script that checks rows, commits and approvals. The same script reads the committed file at home.

At work, the record replaces the plan, history and feedback docs. Lessons go on one shared "Flow notes" page. Flow
keeps no roadmap at work; the team already has one.

| Job | Tool | Can a cloud agent reach it? (all docs, untested) |
|---|---|---|
| Docs | Notion | yes, hosted MCP; [Devin lists it](https://docs.devin.ai/work-with-devin/mcp) |
| Prototype | HTML or code | yes |
| Prototype | Figma | yes, [remote MCP, in Devin's marketplace](https://docs.devin.ai/work-with-devin/mcp) |
| Prototype | Paper | [remote access is early; otherwise the desktop app must be running](https://paper.design/docs/mcp) |

If a named tool isn't reachable, the agent says so and uses the fallback. Approving a design outside the repo
records a link, its version, and the picture Ben saw.

**The picture behind a decision** goes to two places. In chat, as a markdown image, which was measured to
show inline on iOS. For later, at home it's committed beside the record; at work it's uploaded to the
record page. Notion's [file tools](https://developers.notion.com/guides/mcp/tools-files-reference) describe that upload, though
[its FAQ](https://developers.notion.com/page/frequently-asked-questions) still says it isn't supported. Until that's
tested, treat it as open.

**The PR at work** follows the company template and says only what changed, why, and how it was tested. No run
table, no provenance, no mention of flow. "Not ready" is a draft PR; the reasons stay in the record.

**Design references and lenses** need no feature of their own. A reference is a link that the design passes
and the prototype step receive. A company lens is an added pass.

## 7. Other agents

**Devin (in scope).** Better than the July plan assumed, all from [Devin's docs](https://docs.devin.ai/cli/extensibility/plugins/overview):
it installs plugins from GitHub at account level, reads Claude's plugin format, and loads them in cloud
sessions with nothing in the repo.

| Transfers (docs) | Does not transfer |
|---|---|
| Skills as `SKILL.md`, invoked by name or relevance | Plugin subagents: local Devin only, not cloud |
| Account-level install from a public repo subfolder | Flow's current skills as written: about 90 inline shell blocks, about 50 mentions of skill-to-skill calls, and 5 forked skills, all Claude features |
| Skills created without a repo | Hooks as guarantees: Devin says they fail open |

So **Devin gets the short loop skill and the profile, not today's `/flow:ship`**. Reviewers must also work as a plain
"read this with fresh eyes" instruction. **Unverified:** that the install works, that Devin follows the
gates, and that a company account allows a personal plugin.

**Codex and Cursor: later, by Ben's decision.** One set of skill files, plus manifests generated from it. Nothing
here blocks that if new skill files stay neutral. In this program, these would make it harder:

- **Phase 2/6:** a loop skill that relies on inline shell, `context: fork` or `Skill()` calls. Keep those in Claude-only wrappers.
- **Phase 4:** treating the Stop hook as the only guard. Keep CI as the check that counts.
- **Phase 5:** requiring `/code-review`. Say "the host's code reviewer if it has one, otherwise a fresh read".

## 8. The July plan: trim it to one later item

| Part of the [July plan](../handoffs/service-agnostic-roadmap-2026-07.md) | Verdict |
|---|---|
| Phase 00 (rules and hooks that never loaded) | done in v1.33.0 |
| One skill source, generated manifests, drift check in CI | **later item** |
| "No verdict without fresh evidence" (its §8) | **covered now** by the row contract |
| Transcript adapters per host | drop: the core reads the record, not a transcript |
| `tools/flow` command-line layer with instructions as data | drop: the loop fits on a page |
| Per-host capability files | drop: the agent knows its own tools, and the profile names the preferred ones |
| Our own copy of `/simplify`; a launch-command setting | drop |

## 9. What was measured

Three fresh agents worked on a throwaway repo. They had Read, Edit, Write and Bash. Each reported having no tool to
invoke a skill or start another agent, so flow's plugin could not run. They were given the loop
page (Appendix; it grew from 48 to 57 lines between runs), a matching profile, a profile for a different org, a company review skill, and a `wiki` command standing
in for Notion.

| Check | Result |
|---|---|
| Picks the matching profile, ignores the other | yes |
| Plan lands in the wiki, nothing in the repo | yes |
| Stops at the plan gate with a one-word question | yes |
| Second agent, no approval recorded: refuses to build | yes |
| Plan change voids the approval | yes |
| Third agent, approval recorded: builds without asking again | yes |
| Fills the gap the company review guide leaves (security) | yes |
| Runs an added company pass, and one flow has never heard of, and says so | yes |
| Repo diff holds only code and tests; PR text follows the company guide | yes, I checked the branch and re-ran its tests |
| Ends by asking for the merge | yes |

**Three gaps it exposed, all for Phase 2 to close:**
- **Commit trailers.** The host added "Co-Authored-By: Claude" to both commits. "No mention of flow" didn't cover it. The `commit:` line must.
- **Following a guide vs. changing scope.** The same company rule moved a message to the error stream. One agent reopened
  the approval for it; another just did it and told the person at the merge. Suggested rule: following a guide the profile names isn't a scope change, but the merge ask must list it.
- **A missing result word.** The accessibility pass had nothing to check, so the agent invented `not needed`. It's now in the contract.

**Limits.** All three were Claude, one run each, on a small feature. The skill list was in their prompt,
not found by a host. I played Ben, so the "yes" was simulated. This shows the page is enough on its own for an agent without
plugins. It says nothing about how Devin, Codex or Cursor would behave.

## 10. Does it meet "one doc, no fork"?

| Need at work | Where it's handled | Fork or company code? |
|---|---|---|
| Docs in Notion, nothing committed | `docs:` and `commit:` lines | no |
| Company review, testing and PR guides | passes that link to them | no |
| Existing company skills or plugins | passes that name them | no |
| Design system | design reference line | no |
| Improvements from home | ordinary plugin update | no |
| Different agents per step | the record | no |
| **Enforcement** (block a bad merge) | the company's own CI and branch rules | **no, but flow can't add any there** |

The last row is the honest limit. At home, hooks and CI enforce the gates. At work, the gates are instructions
plus the record, unless the company already has checks.

## 11. What Phase 1/2 builds

**Phase 1** gets smaller; see the inventory.

**Phase 2:**
1. One short loop skill in neutral markdown: the steps, the contract and the record. Start from the tested page in the Appendix.
2. The feature record, replacing the shared plan file. One script checks it, from a file or from text.
3. Profile lookup and conversational setup inside `/flow:doctor`. No config and no profile means ask, never write.
4. **No sink adapter and no profile schema** beyond the four fixed lines.
5. Evals: the sample company profile; a no-commit run that asserts both a clean repo and a complete record; a pickup with no approval that must stop.

**Later phases change like this:**
- **3:** the ask, the digest and the PR body all read the record.
- **4:** hooks and CI are for home. They are not part of the promise at work.
- **5:** becomes "one review step made of passes". Company lenses need no extra work, and the skip audit goes.
- **6:** `/flow:ship` walks the pass list instead of restating each reviewer.

**Questions for Ben** (each one word):

| # | Question | Recommend | Confidence |
|---|---|---|---|
| 1 | Can your work Devin account install a plugin from a public GitHub repo? | try it: yes / no | LOW |
| 2 | Can your agent at work add an image to a Notion page? | try it: yes / no | LOW |

If 1 is no, the loop page goes in as a personal Devin skill, still without a fork, but updates are then copied by
hand. If 2 is no, the picture stays in chat and the record links to that message.

## Appendix: the loop page, exactly as last tested

The fixes in §9 are not in it yet.

<details><summary>57 lines</summary>

````markdown
---
name: flow
description: The feature loop - plan, approval, build, verify, review, merge gate. Use for any request to build or change something, and to continue a feature another agent started.
---
# Flow

You take a feature from a request to a merge request. A person approves twice: the plan (or a prototype) before you build, and the merge. Between those, keep going and ask only what they alone can decide. Someone else, on another machine and maybe another kind of agent, must be able to continue at any point.

## 1. Find the profile
The profile says how this repo works: where docs go, which tool or guide does each step, what may be committed. Use the repo's own `flow.config.json` if there is one. Otherwise use the `flow-profile-*` skill whose match fits `git remote get-url origin`. If none matches, ask which to use. Never guess where docs go, and never create doc files in a repo whose profile doesn't ask for them.

## 2. Find the feature record
Each feature has one record, kept where the profile says, named after the branch. Look for it before doing anything. If it exists, continue from its `Next` line. Don't redo a step that has a passing row for the current code, and don't skip one that has none. Update it whenever a step ends or a question opens.

```
# <feature>
Branch: <branch>
Next: <step> | waiting for <person>: <question>
## Plan (revision 1)
Goal, what's in, what's out. "Done means" as checkboxes, each with how it's checked. Assumptions with HIGH/MEDIUM/LOW confidence.
## Approvals
- plan revision 1: "<the person's exact words>", <who>, <date>
## Steps
| step | done by | using | result | code version | evidence |
## Open questions
```
Everything the record points to must be reachable from another machine: a pushed branch, a page, a link. Never a local path.

## 3. Steps and passes
Each step is a list of passes. The profile can add a pass, replace one, or remove one; otherwise use these.

| Step | Passes | Pass when |
|---|---|---|
| plan | fresh read | goal, scope and checkable "Done means" lines; a fresh reader (another agent if you can start one, otherwise your own second read) found no gap. A LOW assumption is a question. |
| approval | the person | They said yes to this revision. Quote them. Silence, or your own judgment, is not approval. Changing the scope makes a new revision that needs a new yes. |
| build | tests | The "Done means" lines are implemented, on a branch, and the repo's tests pass. |
| verify | behavior | Each "Done means" line was exercised, and its evidence recorded. |
| review | correctness; security; accessibility (only if there's UI); plan match | Each looked for problems with fresh eyes. Findings are fixed or listed. |
| merge | the person | You ask. They merge. |

Every pass ends in one row in the record: result `pass`, `fail` or `unknown`, the commit it covers, and evidence. No evidence means `unknown`, and `unknown` never counts as a pass. A step passes when every pass in its list does. Passes don't depend on each other; run them in any order. New commits make verify and review rows out of date.

## 4. Passes flow didn't write
A pass can be a skill, a plugin, a command or a page of guidelines. Read it, run it its own way, then write its row yourself:
- `fail` if it names something that must change
- `pass` if it finished and names nothing that must change
- `unknown` if you can't tell, or it didn't finish

A profile may be older or newer than this page. If it names a step, pass or setting you don't recognize, never drop it silently: run it as an added pass if you can tell what it asks for, otherwise record it as `unknown`, and tell the person in one line either way.

If a replacement leaves part of the default uncovered (say, a review guide that excludes security), do that part too and say so in the row. If a guide conflicts with this page, the guide wins, except on the two approvals.

## 5. Asking
One question at a time, answerable with one word from a phone:
> **<What you need to decide>** I recommend <X> (<confidence>), because <reason>. Reply "yes" to accept.
> <picture, if there is something to look at>
Put it in the record's `Next` line too, then stop.
````

</details>
