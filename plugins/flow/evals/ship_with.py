#!/usr/bin/env python3
"""`ship.py` for the evals: the real script, plus the open items a test put in `.flow/test-items.json`, listed as the review's.

    ship_with.py body|message --ci STATE [--pr URL] [--pr-body FILE] [--record FILE] [--spike]
                                 only the text of the pull request, or of the message, from the facts given here
    ship_with.py ...             anything else is `ship.py ...`
"""

import argparse
import json
import os
import sys
from pathlib import Path

from eval_utils import load

SHIP = load(Path(__file__).resolve().parent.parent / "skills/ship/lib/ship.py")
real = SHIP.Run.reviewed


def reviewed(run):
    found, said = real(run)
    at = Path(".flow/test-items.json")
    return found + [run.entry(*e) for e in (json.loads(at.read_text(encoding="utf-8")) if at.exists() else [])], said


def words(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("what")
    for name in ("--ci", "--pr", "--pr-body", "--record", "--docs-dir"):
        ap.add_argument(name)
    ap.add_argument("--spike", action="store_true")
    args = ap.parse_args(argv)
    args.all, args.records = False, [args.record] if args.record else None
    os.chdir(str(SHIP.RECORD.root()))
    run = SHIP.Run(args)
    run._live = {"url": args.pr, "body": Path(args.pr_body).read_text(encoding="utf-8") if args.pr_body else ""} if args.pr else {}
    run.answers_there = lambda: SHIP.TRIAGE.waivers_in(run._live.get("body", ""))      # who opened it is run_ship_evals.py's to test
    run.record, run.spike, run.owed = run.record, args.spike, lambda: []
    run.checks = lambda: {"state": args.ci, "said": SHIP.BODY.CI[args.ci][1], "early": False}
    a, facts = SHIP.pr_input(), run.facts()
    text = SHIP.BODY.body(a, facts) if args.what == "body" else SHIP.BODY.handoff(a, facts)
    SHIP.BODY.keep_out(SHIP.BODY.title(a, run.spike), text)
    print(text)


if __name__ == "__main__":
    SHIP.Run.reviewed = reviewed
    if sys.argv[1] not in ("body", "message"):
        sys.exit(SHIP.main())
    try:
        words(sys.argv[1:])
    except (SHIP.No, SHIP.ASK.Bad) as exc:
        sys.exit(f"refused: {exc}")
    except (SHIP.CantTell, SHIP.ASK.CantAsk) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
