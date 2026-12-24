# How flow works at Acme

format: 1
match: github.com/acme/*
docs: Notion, under https://notion.example/acme/flow. One page per feature, named after the branch.
commit: code and tests only. No plans, notes, `flow.config.json`, or mention of flow or AI tools in the repo, commits (including co-author lines) or PR.

## Tools
- Prototypes: HTML.
- Design reference: https://design.example/acme/system. Give it to every design pass.

## Steps
- review: keep flow's passes and follow https://wiki.example/acme/review-guide.
  - Add a pass: the `acme-design-system` skill, on any UI change.
- verify: replace `behavior` with https://wiki.example/acme/testing-guide.
- merge: PR text follows https://wiki.example/acme/pr-guide.
- Gates: I approve the plan before anything is built.
- Merging is done by the Acme merge queue once a code owner approves; flow never merges.
- Hand-off: the agent that wrote the plan builds it.
