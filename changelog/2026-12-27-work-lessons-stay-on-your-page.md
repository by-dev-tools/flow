## 2026-12-27 — What flow learns at work stays at work, and it follows it there

- **A lesson from a work project goes on your profile page,** under `## Adjustments`, and no pull request is made. From then on flow follows it in that project: the loop, setup, every
  reviewer and ship. A bug in flow is written as a known issue with a way round it, and you can send one to flow later.
- **The page's `## Adjustments` count even where the repo has its own `flow.config.json`.** The config still decides everything else.
- **Flow asks when it can't tell whose project it is.** With no profile and no `flow.config.json`, a yes at the retro used to open a public pull request. A repo with its own config
  that no profile covers works as before.
- **Each second look leaves one line in the feature record:** who read, how many tokens it took, and how many things it found. From the tenth on, `/flow:retro` says how often they find something,
  and recommends reading only the screen when that is rare.

**Breaking changes:** a script that calls `sanitize_tokens.py checkout` from a project with a profile, or with neither a profile nor a config, now needs `--upstream <a file with the words that allow it>`.
