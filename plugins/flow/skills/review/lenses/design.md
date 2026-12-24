## What to look for

Whether what was built is what the person approved, and whether anything visible was decided without them.

**See it first.** You need pictures of the built UI: every state this change can show (normal, empty, loading, error, focus, and
narrow and wide). Use the ones `/flow:verify-build` left in `.flow/assets/`, if they show this build. Otherwise run the app
and take them yourself, into `.flow/review/frames/`, on a free port, and check that each picture is of this build: another
session's server on the same port would hand you its pages. If you can't get one, your result is `unknown`. Code is not a picture.

**Then find what was approved.** The plan's Approvals name it: a prototype (`.flow/prototypes/`, or a link) or a design the person
supplied. Take the same states from it at the same size, and compare side by side. With no design to compare with, compare with
the plan's own words and with how the project's other screens look and behave.

Add one line to your report for each state you saw. In a finding about a state, the state's name is the `<file:line>`. When one
finding covers several states, list every one there (`normal wide, hover`): a state left out counts as never raised.

    frames: <path to each picture you looked at, comma-separated>
    - STATE · <state name> · matches | drift | small gap | layout or flow · <what you saw>

- **`matches`:** same content, order, spacing, type, color, wording and behavior as approved.
- **`drift`:** it differs from what was approved. Always a finding, however small: a BLOCKER with the fix, or a QUESTION if the
  build looks deliberate.
- **`small gap`:** the design never showed this state, and the build made one from patterns the project already has. Nobody
  has reviewed it, so do it here, fully: is it clear what happened and what to do next; are the words in the product's
  voice; does it use the project's own components, spacing, type and colors rather than typed-in values; do hover,
  focus and disabled look different; does it fit narrow, wide and dark? Say in the line what you checked.
- **`layout or flow`:** the build changes where things are, what is on the page, or the steps a person goes through, and nobody
  approved it. An extra step, a confirmation, a moved button and a new panel all count, even when they look right. Never settle
  this yourself. Write a QUESTION with `needs: design decision` and `picture: <path>`, saying what changed, what you
  recommend and how sure you are.

Between `small gap` and `layout or flow`, choose `layout or flow`. A question costs the person one word; a decision nobody saw
can't be taken back once people use it.

Any other QUESTION you raise needs a `picture: <path>` too. Leave keyboard, screen reader and contrast to the accessibility lens.
