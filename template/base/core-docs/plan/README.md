# Feature records

One file per branch, named after it (`claude/search` becomes `claude-search.md`). It holds what was asked for, the plan, who approved it, what each check returned, the decisions made, and what happens next. Any agent can pick a feature up from its record, and two open pull requests never edit the same one.

- Where is this branch's record? Which features are in flight? `/flow:flow` has the commands and the layout.
- Finished features need no cleanup here. What shipped is in `history/`.
