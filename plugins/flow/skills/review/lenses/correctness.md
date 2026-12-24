## What to look for

Bugs and regressions: what breaks, on which input or state.

If your host has a bundled code reviewer (in Claude Code, the `code-review` skill), run it at `medium` and give it the diff
command above as its target, in words. Left to find the change by itself it can review something else and say nothing: check
that what it read is in the file list above, and read the change yourself if it isn't. If there is none, read the change yourself.

Then look for the two things that sit outside the diff, where a reviewer rarely goes:

- **An old value left behind.** For every name, path, count or default this change alters, search the whole repo for the old
  one. A survivor is a finding.
- **A failure that says nothing.** Code that carries on after an error with an empty value, or a check that can only answer
  "fine". Follow the empty value to where it is used.

A new check or test: break what it protects, in your head or in a scratch copy. If it would still pass, say so.
