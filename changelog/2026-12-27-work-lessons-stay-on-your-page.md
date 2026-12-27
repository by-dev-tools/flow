## 2026-12-27 — What flow learns at work stays at work, and it follows it there

- **A lesson from a work project goes on your profile page,** under `## Adjustments`, and no pull request is made. From then on flow follows it in that project: the loop, setup, every
  reviewer and ship. A bug in flow is written as a known issue with a way round it, and you can send one to flow later.
- **The page's `## Adjustments` count even where the repo has its own `flow.config.json`.** The config still decides everything else.
- **Nothing goes public without your yes.** Unless a profile covers every remote of the repo, a yes at the retro now asks where the lesson may go, also in a repo with its own
  `flow.config.json`. It used to open a public pull request there. Only flow's own repo skips the question.
- **Each second look leaves one line in the feature record:** who read, how many tokens it took, and how many things it found. From the tenth on, `/flow:retro` says how often they find something,
  and recommends reading only the screen when that is rare.

**Breaking changes:** a script that calls `sanitize_tokens.py checkout` from any project but flow itself now needs `--upstream <a file with the words that allow it>`.
