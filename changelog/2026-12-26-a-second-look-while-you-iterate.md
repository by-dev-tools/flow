## 2026-12-26 — A second look while you iterate, and only the questions that need you

- **Give feedback on work that was already reviewed, and the right perspectives read the change.** You don't ask for it. New layout,
  flow or looks go to a design reader and a UX reader; a new approach, data or failure handling goes to an engineering reader. A tweak
  inside what you approved goes to nobody. A script decides, from the diff.
- **You don't wait for it.** The readers get only that change and the approved plan or prototype, and work goes on while they read.
  `/flow:ship` counts what they read, so they don't read the same change twice.
- **Prototypes get the same,** compared with the version you were last shown.
- **Flow asks only what is yours to decide:** an approval, taste, a fact only you know, your accounts, cost, something that can't be undone,
  or a risk. When it isn't sure and could find out by itself, it does that first. When only you can settle it, the question says what you can
  add: "Only you know who else opens those files."
- **A low-confidence assumption still stops the plan,** but it no longer always waits for you. The agent settles it with work and writes down what it found, or asks when only you can.
- **The question about an unfinished feature record is a sentence now,** not a raw checklist.

**Breaking changes:**

- **`ask.py render` needs `yours`,** why the decision is the person's, and below high confidence `only_you`, what only they can supply. A message to
  merge a pull request needs no `yours`. If your own skill calls it, add them; it says what is missing.
- **`/flow:gate` sends back a plan held up only by its own confidence or by an axis nobody declared,** unless you say what only the person can supply.
- **`/flow:autoplan` asks about a LOW assumption only when it carries `only_you`.** Without it the build is still blocked, and the agent is told to settle it.
