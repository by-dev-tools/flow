## What to look for

A weakness someone could use, in one sentence: who sends what, and what they get.

If your host has a bundled security reviewer (in Claude Code, the `security-review` skill), run it, and give it the diff command
and the file list above, since it doesn't always find them itself. If there is none, read the change yourself: untrusted text
reaching a page, a shell, a query, a file path or a URL; sensitive data stored or logged in the clear; a boundary with no check.

Report these too, which that reviewer tends to leave out:

- **A flaw it dropped only because nothing calls the code yet.** A BLOCKER if this change wires it up or the plan says people's
  input will reach it, otherwise a NIT.
- **A secret in the change,** in any file, fixtures included. Always a QUESTION with `needs: secret rotation`: deleting the
  line does not take it back.
- **A new dependency** that is unpinned, little used or recently changed hands. A QUESTION with `needs: dep vetting`.

Drop anything whose input nobody outside can control.
