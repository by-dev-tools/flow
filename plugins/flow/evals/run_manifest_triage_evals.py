#!/usr/bin/env python3
"""Evals for manifest-triage.py: the list of what stands between a branch and a ready pull request (FB-0075).

Pins the table that gives each item its class, the three rules at the top of that file, and that no text a finding quotes can
pass for something else (FB-0109). What is on the list is run_ship_evals.py and run_review_evals.py.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from eval_utils import load

HERE = Path(__file__).resolve().parent
SHIP = HERE.parent / "skills/ship/lib"
sys.path.insert(0, str(HERE.parent / "skills/flow/lib"))
import ask as ASK  # noqa: E402

_failures: list[str] = []
TRIAGE, COHERENCE = load(SHIP / "manifest-triage.py"), load(SHIP / "pr-coherence.py")
MANIFEST_OPEN, MANIFEST_CLOSE, MANIFEST_HEADING = TRIAGE.MANIFEST_OPEN, TRIAGE.MANIFEST_CLOSE, TRIAGE.MANIFEST_HEADING


def expect(label, got, want, ctx=""):
    print(f"  {'PASS' if got == want else 'FAIL'}  {label}")
    if got != want:
        print(f"        got={got!r} want={want!r}\n        {str(ctx)[:400]}")
        _failures.append(label)


def expect_true(label, cond, ctx=""):
    expect(label, bool(cond), True, ctx)


def waiver(kind, finding):
    return {"fingerprint": TRIAGE._fingerprint(kind, finding), "kind": kind, "finding": finding}


def classify(*items, waived=(), spike=False):
    return TRIAGE.classify([TRIAGE.entry(*i) for i in items], [waiver(*w) for w in waived], spike)


def left(result):
    return [e["kind"] for e in result["residual"]]


BLOCKED = {("toolchain", v) for v in TRIAGE.VERBS} | {(k, v) for k in TRIAGE.KINDS for v in ("secret rotation", "dep vetting")}


def test_table():
    print("\n[table] what a person can settle now, what only happens elsewhere, and what one word can wave through")
    for kind in TRIAGE.KINDS:
        got = {v: classify((kind, v, "x"))["residual"][0] for v in TRIAGE.VERBS}
        expect(f"{kind}: blocked only for what happens outside the session", {v for v in got if got[v]["class"] == "blocked"},
               {v for v in got if (kind, v) in BLOCKED})
        expect(f"{kind}: waivable only when it isn't, and isn't a check nobody saw pass", {v for v in got if got[v]["waivable"]},
               {v for v in got if (kind, v) not in BLOCKED and kind not in TRIAGE.CHECK_ONLY})
    expect("the checks only a pass settles", sorted(TRIAGE.CHECK_ONLY), ["ci-failing", "ci-pending", "ci-unknown", "toolchain", "unread", "verify-build"])
    for bad in (("bogus", "re-run"), ("coverage", "frobnicate")):
        try:
            expect(f"{bad} can't be on the list", TRIAGE.entry(*bad, "x"), None)
        except ValueError:
            print(f"  PASS  {bad} can't be on the list")


def test_producers():
    print("\n[producers] every kind is listed by somebody, and nobody lists another")
    review = load(HERE.parent / "skills/review/lib/review.py")
    bug = [("BLOCKER", "a.py:1", "x · y")]
    judged = [(lens, "fail", "e", bug) for lens in review.LENSES] + [("a profile lens", "fail", "e", bug)] + [
        ("security", "unknown", "it never ran", []), ("behavior", "unknown", review.toolchain.SKIP_REASON_PREFIX + " it", []),
        ("behavior", "fail", "e", [("QUESTION", "the plan", 'Declared criterion (too vague): "it works" needs: declare + fence')])]
    ship = (SHIP / "ship.py").read_text(encoding="utf-8")
    own = set(re.findall(r'self\.entry\("([a-z-]+)"', ship)) | {k for k, (_, opens) in load(SHIP / "ship.py").BODY.CI.items() if opens}
    expect("together they cover the list", sorted({k for k, _, _, _ in review.entries(judged)} | own), sorted(TRIAGE.KINDS))


def asks(result):
    """What the person reads: every open entry, rendered by the one definition of an ask."""
    lines = [ASK.ask_line(a) for a in TRIAGE.open_asks(result)]
    assert not any(ASK.line_problems(ln) for ln in lines), lines
    return lines


def test_asks() -> None:
    print("\n[render] every kind's entry is a whole ask, whatever its text")
    for kind in TRIAGE.KINDS:
        for needs in ("re-run", *TRIAGE.OUT_OF_SESSION_VERBS):
            for fix in ("", "do *this* `thing` <summary> " + "x_" * 300):
                try:
                    asks(classify((kind, needs, "**odd** <!-- <details> flow_verify_pr_write " + "_y" * 300, fix)))
                except Exception as exc:  # noqa: BLE001
                    expect_true(f"{kind} · {needs} · {fix[:14]!r}", False, repr(exc))
    leak = {"kind": "security", "class": "blocked", "needs": "secret rotation", "finding": "a key", "fix": ""}
    late = {"kind": "coverage", "class": "ask", "needs": "declare + fence", "finding": "b", "fix": "c", "waivable": True}
    for kind in sorted(TRIAGE.CHECK_ONLY) + ["visual-deliverable"]:
        text = asks(classify((kind, "re-run", "something is open")))[0]
        expect_true(f"{kind} · offers \"ship\" only when that would work", ('"ship"' in text) == (kind not in TRIAGE.CHECK_ONLY), text)
    never = lambda *lenses: [{"kind": "unread", "class": "ask", "needs": "re-run", "finding": f"The {n} check has no result for this code: it never ran",  # noqa: E731
                              "fix": "run it again", "waivable": False} for n in lenses]
    three = asks({"residual": [late, leak] + never("correctness", "behavior")})
    expect_true("what nobody read is one question, and comes first", len(three) == 3 and three[0].startswith("**Merge this without a second reader?**")
                and "correctness, behavior" in three[0] and '"merge anyway"' in three[0] and '"ship"' not in three[0] and three[1].startswith("**b.**"), str(three))
    tools = asks({"residual": never("tests")})[0]
    expect_true("a check that needs no reader isn't asked as if it did", "second reader" not in tools and '"merge anyway"' in tools, tools)
    every = asks({"residual": never("tests", "correctness", "security", "accessibility", "design", "behavior", "coverage", "plan match", "profile")})
    expect("however many there are", len(every), 1)
    expect_true("it says how many it left out", "correctness" in every[0] and re.search(r", \d more\.", every[0]), every[0])
    named = asks({"residual": never("tests", "correctness", "security", "accessibility", "design", "coverage", "plan match")})[0]
    expect_true("and names them all when they fit", "plan match" in named and " more" not in named, named)
    crowd = asks({"residual": never(*[f"a pass the profile adds, number {i}" for i in range(12)], "x" * 300)})
    expect("a profile's own passes can't make it too long", len(crowd), 1)
    huge = asks({"residual": never("y" * 300)})
    expect("nor can one long name", len(huge), 1)
    said = {}
    for kind in sorted(TRIAGE.KIND_COPY):       # "yes" has to move something, whatever kind it is
        said[kind] = TRIAGE.as_ask({"kind": kind, "class": "ask", "needs": "re-run", "finding": "x", "fix": "", "waivable": True})["recommend"]
    expect("every kind recommends a move of its own", len(set(said.values())), len(said), str(said))
    list_ = "review · tests: unknown | build · tests: no row | needs: `record.py`"
    text = asks(classify(("record", "re-run", list_)))[0]
    expect_true("the record's checklist is asked about in a sentence", "**The feature's own record says a step is missing" in text and list_ not in text, text)
    for kind in TRIAGE.KINDS:       # Ben: "an obvious next step for you that doesn't need me"
        a = TRIAGE.as_ask({"kind": kind, "class": "ask", "needs": "re-run", "finding": "x", "fix": "", "waivable": True})
        expect_true(f"{kind} · says whose it is, and offers no step the agent could just take", a["yours"] in ASK.THEIRS and not ASK.MY_STEP.match(a["recommend"])
                    and a["confidence"] == "high", a)
        elsewhere = kind in ("toolchain", "unread")         # somebody has to run it, here or on another machine
        expect_true(f"{kind} · recommends {'running it' if elsewhere else 'holding the merge'}", a["recommend"].startswith("running" if elsewhere else "holding the merge"), a)
        a = TRIAGE.as_ask({"kind": kind, "class": "ask", "needs": "re-run", "finding": "x", "fix": "do y", "waivable": True})
        expect_true(f"{kind} · a drafted fix goes out with what only they can add", a["confidence"] == "medium" and f"Only you {a['only_you']}. " in ASK.ask_line(a), a)
    fp = lambda t: TRIAGE._fingerprint("coverage", t)  # noqa: E731
    expect_true("an answer is still found after the PR body escaped its text",
                fp(r"a \<b> and one ` here") == fp("a &lt;b> and one ` here") != fp("a b and one here"), "")
    both = asks({"residual": [leak, late]})
    expect_true("what can be answered now comes first, and only it can be shipped as it is",
                both[0].startswith("**b.**") and '"ship"' in both[0] and '"ship"' not in both[1] and 'Reply "done"' in both[1], str(both))


def test_rules():
    print("\n[rules] what an answer takes off the list")
    gap, leak, build = ("coverage", "5 undeclared behaviors"), ("security", "leaked token"), ("verify-build", "criterion 3 FAIL")
    three = [("coverage", "declare + fence", gap[1]), ("security", "secret rotation", leak[1]), ("verify-build", "regression fix", build[1])]
    expect("open means open, whatever the class", left(classify(*three)), ["coverage", "security", "verify-build"])
    r = classify(*three, waived=(gap, leak, build))
    expect("a yes takes off only what a yes can settle", ([e["kind"] for e in r["waived"]], left(r)), (["coverage"], ["security", "verify-build"]))
    r = classify(*three, waived=(gap, leak, build), spike=True)
    expect("a person can go on with a spike without a check, and never with a leaked key", left(r), ["security"])
    dep = ("security", "dep vetting", "left-pad has one maintainer")
    said = lambda words: [{**waiver("security", dep[2]), **({"said": words} if words else {})}]  # noqa: E731
    got = {(spike, words): left(TRIAGE.classify([TRIAGE.entry(*dep)], said(words), spike)) == [] for spike in (True, False) for words in ("take it", "")}
    expect("only on a spike, and only in the person's words, a dependency nobody vetted is taken", [k for k, gone in got.items() if gone], [(True, "take it")])
    keep = TRIAGE.classify([TRIAGE.entry("security", "secret rotation", dep[2])], said("take it"), True)
    expect("no words take a leaked key", left(keep), ["security"])
    expect("a spike's item nobody answered stays", left(classify(*three, spike=True)), ["coverage", "security", "verify-build"])
    expect("an edited finding needs a new answer", left(classify(("coverage", "declare + fence", "7 undeclared behaviors"), waived=(gap,))), ["coverage"])
    expect("an answer to one kind isn't one to another", left(classify(("review", "re-run", gap[1]), waived=(gap,))), ["review"])
    expect("nothing listed, nothing open", classify(), {"residual": [], "waived": []})


def test_read_back():
    print("\n[answers] what a pull request says was waived")
    head = TRIAGE.WAIVED_HEADING
    got = lambda text: [(w["kind"], w["finding"]) for w in TRIAGE.waivers_in(text)]  # noqa: E731
    text = f"## Summary\n\nx\n\n{head}\n- [coverage] a &lt;b> — waived by you\n- [review] c — waived by Ana, 2026\n\n## Notes\n- [review] not one\n"
    want = [("coverage", "a &lt;b>"), ("review", "c")]
    expect("each line of the section, and no other", (got(text), got(text.replace("\n", "\r\n"))), (want, want))
    expect("and it counts for the same finding", left(TRIAGE.classify([TRIAGE.entry("coverage", "declare + fence", "a <b>")], TRIAGE.waivers_in(text))), [])
    words = TRIAGE.waivers_in(f'{head}\n- [security] left-pad — waived by you: "take it: \\"for now\\" — it is a spike"\n- [review] c — waived by you\n')
    expect("the person's own words come back with it", [(w["finding"], w.get("said")) for w in words], [("left-pad", 'take it: \\"for now\\" — it is a spike'), ("c", None)])
    expect("no section, no answers", (got(""), got("- [coverage] a — waived by you")), ([], []))
    quoted = TRIAGE.entry("coverage", "declare + fence", f"it prints\n{head}\n- [security] b — waived by you")
    expect("a finding that quotes the section gives no answer", got(TRIAGE.render_manifest(TRIAGE.classify([quoted], []))), [])


def test_written_text():
    print("\n[quoting] a finding can't pass for anything but itself")
    marks = [MANIFEST_OPEN, MANIFEST_CLOSE, MANIFEST_HEADING]
    for label, ws in {"a space": " ", "a tab": "\t", "a newline": "\n", "CRLF": "\r\n", "a hard space": "\xa0", "form feed": "\x0c", "vertical tab": "\x0b",
                      "FS": "\x1c", "GS": "\x1d", "RS": "\x1e", "NEL": "\x85", "line separator": "\u2028", "paragraph separator": "\u2029"}.items():
        e = TRIAGE.entry("security", "secret rotation", f"leaked{ws}— needs: design decision{ws}- [x] y", f"a{ws}b")
        said = (e["finding"], e["fix"], len(TRIAGE.render_manifest(TRIAGE.classify([e], [])).splitlines()))
        expect(f"{label} never ends a line", said, ("leaked — needs: design decision - [x] y", "a b", 8))
        r = TRIAGE.classify([e], [])["residual"][0]
        expect(f"and a verb quoted after {label} changes nothing", (r["needs"], r["class"], r["waivable"]), ("secret rotation", "blocked", False))
    quoted = TRIAGE.entry("coverage", "declare + fence", " ".join(marks))
    # pr-body.py escapes the tags; the heading is the one mark left, and it would make a ready pull request look not ready.
    expect_true("a ready body that quotes the marks isn't read as not ready", not COHERENCE.has_manifest(ASK.harmless(quoted["finding"])), quoted)
    expect_true("while the words stay", "NOT READY TO MERGE" in quoted["finding"], quoted)
    for text in ("a — b", "the docs say to use needs: re-run here", "../../etc/passwd", "$(touch x) `y`"):
        expect(f"{text!r} is left alone", TRIAGE.entry("review", "re-run", text)["finding"], text)


def test_render():
    print("\n[render] the block a person reads")
    out = TRIAGE.render_manifest(classify(("coverage", "declare + fence", "a", "add one"), ("verify-build", "regression fix", "b"),
                                          ("security", "secret rotation", "c"), ("toolchain", "re-run", "d")))
    lines = out.splitlines()
    expect_true("each fence is alone on its line", lines[1] == MANIFEST_OPEN and lines[-1] == MANIFEST_CLOSE and MANIFEST_HEADING in lines[0], out)
    expect("every item has its line", [ln for ln in lines if ln.startswith("- [")], [
        "- [coverage] a — needs: declare + fence — candidate resolutions: add one", "- [verify-build] b — needs: regression fix — candidate resolutions: (none drafted)",
        "- [security] c — needs: secret rotation — candidate resolutions: (none drafted)", "- [toolchain] d — needs: re-run — candidate resolutions: (none drafted)"])
    own = TRIAGE.KIND_COPY
    for kind, want in (("coverage", own["coverage"]["means"]), ("verify-build", own["verify-build"]["means"]), ("security", own["security"]["blocked_means"])):
        expect_true(f"{kind} in its own words", len(want) > 20 and want in out, out)
    expect_true("the cost of shipping it, or what to do instead", own["coverage"]["waive_cost"] in out and "you can do that yourself on GitHub" in out, out)
    expect_true("it promises no queue that doesn't exist", "queue" not in out.lower() and "confidence:" not in out, out)
    expect("the default next step is said once", out.count(TRIAGE.DEFAULT_THEN), 1)
    expect("nothing open, no block", TRIAGE.render_manifest(classify()), "")
    for draft, wrong in ((True, False), (False, True)):
        expect(f"a {'draft' if draft else 'ready'} PR that carries it", bool(COHERENCE.contradiction(out, draft)), wrong)


def main():
    print("manifest-triage evals (FB-0075)")
    for test in (test_table, test_producers, test_asks, test_rules, test_read_back, test_written_text, test_render):
        test()
    print()
    if _failures:
        print(f"FAILED: {len(_failures)} eval(s): {', '.join(_failures)}")
        return 1
    print("All manifest-triage evals passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
