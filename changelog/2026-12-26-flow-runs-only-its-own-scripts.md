## 2026-12-26 — Flow runs only its own scripts, and ship checks more of what GitHub did

- **Security: flow's commands no longer run a script your project supplies.** In `/flow:gate`, `/flow:spawn`, `/flow:handoff`, `/flow:orchestrate`,
  `/flow:retro`, `/flow:doctor` and `/flow:verify-build`, some commands looked for flow inside the project you were in. There they usually failed, and a
  hostile repo could have put its own script in that place. They now use the installed plugin and nothing else, so those commands also work.
- **Ship checks that a draft really became a draft,** and looks again when GitHub returns an error but opens the pull request anyway.
- **A pull request from your fork lets the project's maintainers push to it again.** When GitHub doesn't allow that, ship says so and goes on.
- **On a spike, you can take a dependency nobody vetted, in your own words.** The pull request quotes you. A leaked key still can't be taken.
- **`/flow:orchestrate` and `/flow:spawn` read up to 500 open pull requests,** not 60, and tell you when there may be more.
- **The leak check knows more names and shapes:** companies called `bb`, `gl` or `ghe`, reviewers named in commit messages, names without a space, paths, and
  links without `https://`.

**Breaking changes:**

- **`ship.py pr --base` takes the number of the pull request below, or `default`,** and no longer a branch's name.
- **Somebody else edited your pull request's text?** Ship asks you again about anything you had already accepted, because they could have added an answer.
- **On a visible change, a picture older than the code it shows doesn't count.** Take it again under a new file name.
