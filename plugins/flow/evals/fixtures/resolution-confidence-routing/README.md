# Fixture: resolution-confidence-routing

`expected/ship-routing.md` is a draft PR's list with one open finding: a committed credential, which only a person can rotate.
`run_manifest_triage_evals.py` parses it, so the line shape and the `needs:` words can't drift from what people read.

The diff behind it, and a live reader's answer to it, are the `old-security` case in `review_cases.py`.
