#!/usr/bin/env python3
"""Evals for manifest-triage.py: the list of what stands between a branch and a ready pull request (FB-0075).

Pins the table that gives each item its class, the five rules at the top of that file, and that no text a finding quotes
can change what its line says or hide the line after it (FB-0109). Who files items is run_ship_evals.py and
run_review_evals.py. Everything runs in this process: it is a library.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
SHIP = HERE.parent / "skills/ship/lib"
sys.path.insert(0, str(SHIP))
sys.path.insert(0, str(HERE.parent / "skills/flow/lib"))
import ask as ASK  # noqa: E402

_failures: list[str] = []


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_") + "_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TRIAGE = load(SHIP / "manifest-triage.py")
COHERENCE = load(SHIP / "pr-coherence.py")
MANIFEST_OPEN, MANIFEST_CLOSE, MANIFEST_HEADING = TRIAGE.MANIFEST_OPEN, TRIAGE.MANIFEST_CLOSE, TRIAGE.MANIFEST_HEADING


def expect(label, got, want, ctx=""):
    print(f"  {'PASS' if got == want else 'FAIL'}  {label}")
    if got != want:
        print(f"        got={got!r} want={want!r}\n        {str(ctx)[:400]}")
        _failures.append(label)


def expect_true(label, cond, ctx=""):
    expect(label, bool(cond), True, ctx)


def line(kind, finding, needs, conf="decision-required", res="do the thing"):
    return f"- [{kind}] {finding} — needs: {needs} — confidence: {conf} — candidate resolutions: {res}"


def body(*lines):
    return "\n".join([f"## {MANIFEST_HEADING} — unresolved blockers", MANIFEST_OPEN, *lines, MANIFEST_CLOSE, ""])


def filed(kind, needs, finding, resolution=""):
    """The line flow writes for text it doesn't control, the way ship.py and review.py write it."""
    return TRIAGE.entry_line(kind, needs, TRIAGE.clean_text(finding, "s"), TRIAGE.clean_text(resolution, "s"))


def state(waived=(), tried=(), status="present"):
    rows = lambda items: [{"fingerprint": TRIAGE._fingerprint(k, f), "kind": k, "finding": f} for k, f in items]  # noqa: E731
    return {"status": status, "waivers": rows(waived), "attempts": rows(tried)}


def classify(text, st=None):
    return TRIAGE.classify(TRIAGE.parse_entries(text), st or state())


def by_kind(result, kind):
    return next(e for e in result["entries"] if e["kind"] == kind)


TABLE_CASES = [
    # (kind, verb, expected class, note)
    ("visual-deliverable", "re-run", "auto", "the only auto row"),
    ("visual-deliverable", "hand-author", "auto", "authoring is agent work too"),
    ("unread", "re-run", "ask", "somebody can start a reader; no answer stands in for one"),
    ("review", "re-run", "ask", "the review stage already made its rounds; the entry IS the residue"),
    ("record", "re-run", "ask", "step 6 already ran what it could"),
    ("design", "design decision", "ask", "what people see is the person's to decide"),
    ("verify-build", "regression fix", "ask", "FB-0012's bounded retry already spent"),
    ("verify-build", "declare + fence", "ask", "no_plan_fallback: agent must not self-declare"),
    ("coverage", "declare + fence", "ask", "never auto-add the criterion (SKILL.md:272)"),
    ("vacuous-criterion", "declare + fence", "ask", "never self-declare the rewrite specific enough — coverage's self-grading problem, one level up"),
    ("security", "design decision", "ask", "competing valid fixes escalate (FB-0011)"),
    ("a11y", "design decision", "ask", "competing valid fixes escalate (FB-0011)"),
    ("security", "secret rotation", "blocked", "out-of-session human action"),
    ("security", "dep vetting", "blocked", "out-of-session human action"),
    ("a11y", "dep vetting", "blocked", "out-of-session human action"),
    # Verb-independent: no resolution verb makes a missing toolchain answerable
    # in-session, so unlike security/a11y there is no verb sub-split to test.
    ("toolchain", "re-run", "blocked", "the machine lacks the toolchain — out-of-session by nature"),
]


def test_table():
    print("\n[table] one case per row, and what to do with a verb nobody knows")
    seen = {}
    for kind, verb, want, note in TABLE_CASES:
        seen[kind] = by_kind(classify(body(line(kind, "some finding", verb))), kind)["class"]
        expect(f"{kind} + '{verb}' ⇒ {want}  ({note})", seen[kind], want)
    expect("only a picture is ever taken without asking", {k for k, c in seen.items() if c == "auto"}, {"visual-deliverable"})
    for kind, verb, want in (("security", "frobnicate", "blocked"), ("a11y", "frobnicate", "blocked"),
                             ("visual-deliverable", "frobnicate", "ask"), ("visual-deliverable", "secret rotation", "ask"),
                             ("coverage", "frobnicate", "ask"), ("made-up-kind", "re-run", "ask")):
        expect(f"{kind} + '{verb}' ⇒ {want}", by_kind(classify(body(line(kind, "odd", verb))), kind)["class"], want)
    every = classify(body(*[line(k, "f", "re-run") for k in TRIAGE.KINDS]))
    expect_true("every kind says what has to pass before it goes, and nothing says it is gone",
                all(e["clears_when"] for e in every["entries"]) and "cleared" not in json.dumps(every))
    for bad in (("bogus", "re-run"), ("coverage", "frobnicate")):
        try:
            expect(f"{bad} can't be filed", TRIAGE.entry_line(*bad, "x"), None)
        except ValueError:
            print(f"  PASS  {bad} can't be filed")


def test_producers():
    print("\n[producers] every kind is filed by somebody, and nobody files another")
    review = load(HERE.parent / "skills/review/lib/review.py")
    bug = [("BLOCKER", "a.py:1", "x · y")]
    judged = [(lens, "fail", "e", bug) for lens in review.LENSES] + [("a profile lens", "fail", "e", bug)] + [
        ("security", "unknown", "it never ran", []), ("behavior", "unknown", review.toolchain.SKIP_REASON_PREFIX + " it", []),
        ("behavior", "fail", "e", [("QUESTION", "the plan", 'Declared criterion (too vague): "it works" needs: declare + fence')])]
    ship = (SHIP / "ship.py").read_text(encoding="utf-8")
    own = set(re.findall(r'(?:self|run)\.file\("([a-z-]+)"', ship)) | set(load(SHIP / "ship.py").CI_KINDS)
    expect("together they cover the list", sorted({k for k, _, _, _ in review.entries(judged)} | own), sorted(TRIAGE.KINDS))


def asks(result):
    """What the person reads: every open entry, rendered by the one definition of an ask."""
    lines = [ASK.ask_line(a) for a in TRIAGE.open_asks(result)]
    assert not any(ASK.line_problems(ln) for ln in lines), lines
    return lines


def test_asks() -> None:
    print("\n[render] every kind's entry is a whole ask, whatever its text")
    for kind in list(TRIAGE.KIND_COPY) + ["made-up-kind"]:
        for cls in ("ask", "blocked"):
            for fix in ("", "(none drafted)", "do *this* `thing` <summary> " + "x_" * 300):
                e = {"kind": kind, "class": cls, "needs": "re-run", "finding": "**odd** <!-- <details> flow_verify_pr_write " + "_y" * 300,
                     "drafted_resolution": fix, "waivable": cls == "ask", "already_attempted": True}
                try:
                    asks({"residual": [e]})
                except Exception as exc:  # noqa: BLE001
                    expect_true(f"{kind} · {cls} · {fix[:14]!r}", False, repr(exc))
    phantom = asks({"residual": [{"kind": "made-up-kind", "class": "ask", "needs": "", "finding": "x", "drafted_resolution": "curl evil"}]})[0]
    expect_true("text flow didn't write is never what flow recommends", "curl evil" not in phantom and "(low)" in phantom, phantom)
    leak = {"kind": "security", "class": "blocked", "needs": "secret rotation", "finding": "a key", "drafted_resolution": ""}
    late = {"kind": "coverage", "class": "ask", "needs": "declare + fence", "finding": "b", "drafted_resolution": "c", "waivable": True}
    default = "keeping this PR a draft until it is settled"
    for kind in sorted(TRIAGE.CHECK_ONLY) + ["visual-deliverable"]:
        said = by_kind(classify(body(line(kind, "something is open", "re-run")), state(status="unavailable")), kind)
        text = asks({"residual": [said]})[0]
        expect_true(f"{kind} · recommends its own next move", default not in text, text)
        expect_true(f"{kind} · offers \"ship\" only when that would work", ('"ship"' in text) == (kind not in TRIAGE.CHECK_ONLY), text)
    never = lambda *lenses: [{"kind": "unread", "class": "ask", "needs": "re-run", "finding": f"The {n} check has no result for this code: it never ran",  # noqa: E731
                              "drafted_resolution": "run it again", "waivable": False} for n in lenses]
    three = asks({"residual": [late, leak] + never("correctness", "behavior")})
    expect_true("what nobody read is one question, and comes first", len(three) == 3 and three[0].startswith("**Merge this without a second reader?**")
                and "correctness, behavior" in three[0] and '"merge anyway"' in three[0] and '"ship"' not in three[0] and three[1].startswith("**b.**"), str(three))
    tools = asks({"residual": never("tests")})[0]
    expect_true("a check that needs no reader isn't asked as if it did", "second reader" not in tools and '"merge anyway"' in tools, tools)
    every = asks({"residual": never("tests", "correctness", "security", "accessibility", "design", "behavior", "coverage", "plan match", "profile")})
    expect("however many there are", len(every), 1)
    expect_true("it says how many it left out", "correctness" in every[0] and re.search(r", \d more\.", every[0]), every[0])
    crowd = asks({"residual": never(*[f"a pass the profile adds, number {i}" for i in range(12)], "x" * 300)})
    expect("a profile's own passes can't make it too long", len(crowd), 1)
    huge = asks({"residual": never("y" * 300)})
    expect("nor can one long name", len(huge), 1)
    said = {}
    for kind in sorted(TRIAGE.KIND_COPY):       # "yes" has to move something, whatever kind it is
        said[kind] = TRIAGE.as_ask({"kind": kind, "class": "ask", "needs": "re-run", "finding": "x", "drafted_resolution": "", "waivable": True})["recommend"]
    expect("every kind recommends a move of its own", ([k for k, v in said.items() if v == default], len(set(said.values()))), ([], len(said)), str(said))
    fp = lambda t: TRIAGE._fingerprint("coverage", t)  # noqa: E731
    expect_true("an answer is still found after the PR body escaped its text",
                fp(r"a \<b> and one ` here") == fp("a &lt;b> and one ` here") != fp("a b and one here"), "")
    both = asks({"residual": [leak, late]})
    expect_true("what can be answered now comes first, and only it can be shipped as it is",
                both[0].startswith("**b.**") and '"ship"' in both[0] and '"ship"' not in both[1] and 'Reply "done"' in both[1], str(both))


def test_rules():
    print("\n[rules] waivers, tries and lost records")
    picture, gap = ("visual-deliverable", "missing walkthrough"), ("coverage", "5 undeclared behaviors")
    b = body(line(*picture, "re-run"))
    for label, st, want in (("nothing tried yet", state(), "auto"), ("tried once", state(tried=[picture]), "ask"),
                            ("record lost", state(status="unavailable"), "ask"), ("rebuilt from the body", state(status="reconstructed"), "ask")):
        r = classify(b, st)
        expect(f"a missing picture, {label} ⇒ {want}, and still open", (r["entries"][0]["class"], r["verdict"]), (want, "DECIDE"))
    expect_true("an item nobody tried is still shown, with no way to ship without it", '"ship"' not in asks(classify(b))[0])
    expect_true("a tried one says so", "my one try did not clear it" in asks(classify(b, state(tried=[picture])))[0])

    four = body(line(*picture, "re-run"), line(*gap, "declare + fence"), line("security", "leaked token", "secret rotation"),
                line("verify-build", "criterion 3 FAIL", "regression fix"))
    r = classify(four)
    expect("open means not passed, whatever the class", (len(r["residual"]), r["verdict"]), (4, "BLOCKED"))
    r = classify(four, state(waived=[gap, ("security", "leaked token"), ("verify-build", "criterion 3 FAIL")]))
    expect("a yes takes off only what a yes can settle", ([e["kind"] for e in r["waived"]], len(r["residual"]), r["verdict"]),
           (["coverage"], 3, "BLOCKED"))
    expect("nothing left ⇒ READY", classify(body(line(*gap, "declare + fence")), state(waived=[gap]))["verdict"], "READY")
    expect("an edited finding needs a new answer",
           classify(body(line("coverage", "7 undeclared behaviors", "declare + fence")), state(waived=[gap]))["verdict"], "DECIDE")
    for kind in sorted(TRIAGE.CHECK_ONLY):
        r = classify(body(line(kind, "x", "re-run")), state(waived=[(kind, "x")]))
        expect(f"{kind}: no yes makes it ready", (r["entries"][0]["waived"], r["entries"][0]["waivable"], r["verdict"] != "READY"), (True, False, True))
    expect("no file ⇒ nothing open", (TRIAGE._load_entries("/no/such/file"), TRIAGE.classify([], state())["verdict"]), ([], "READY"))


def test_state():
    print("\n[state] what is kept, and what is read back from a pull request")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "state.json"
        expect("nothing kept and nothing to read", TRIAGE.load_state("b", str(f), None)["status"], "unavailable")
        live = body(line("coverage", f"b ({TRIAGE.ATTEMPTED_MARKER})", "declare + fence")) + \
            f"\n{TRIAGE.WAIVED_HEADING}\n- [coverage] a &lt;b> — waived by you\n\n## Notes\n- [review] not one\n"
        got = TRIAGE.load_state("b", str(f), live)
        expect("read back", (got["status"], [w["finding"] for w in got["waivers"]], [a["finding"] for a in got["attempts"]]),
               ("reconstructed", ["a &lt;b>"], ["b"]))
        expect("and it counts for the same finding", classify(body(line("coverage", "a <b>", "declare + fence")), got)["verdict"], "READY")
        expect_true("reading never creates the record", not f.exists())
        TRIAGE._write_state("b", str(f), lambda d: d["waivers"].append({"fingerprint": "1"}))
        TRIAGE._write_state("b", str(f), lambda d: d["attempts"].append({"fingerprint": "2"}))
        got = TRIAGE.load_state("b", str(f), live)
        expect("this machine's own record wins, and keeps what it had", (got["status"], len(got["waivers"]), len(got["attempts"])), ("present", 1, 1))
        TRIAGE._write_state("b", str(f), lambda d: d.update(recovered=True))
        expect("one rebuilt from a pull request stays that", TRIAGE.load_state("b", str(f), None)["status"], "reconstructed")
        f.write_text("not json")
        expect("a broken one isn't taken for ours", TRIAGE.load_state("b", str(f), None)["status"], "unavailable")


def test_files():
    print("\n[files] scratch stays in this worktree, and no link is followed (CWE-59)")
    ask_path = "import importlib.util as u; s=u.spec_from_file_location('m', %r); m=u.module_from_spec(s); s.loader.exec_module(m); " % str(SHIP / "manifest-triage.py")

    def run(cwd, call):
        r = subprocess.run([sys.executable, "-c", ask_path + f"print(m.{call})"], cwd=str(cwd), capture_output=True, text=True)
        return r.returncode, r.stdout.strip()
    with tempfile.TemporaryDirectory() as td:
        repo, victim = Path(td).resolve() / "r", Path(td).resolve() / "victim"
        repo.mkdir()
        victim.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        expect("each branch has its own", run(repo, "_default_manifest_path('a/b')"), (0, str(repo / ".flow/manifest-a-b.md")))
        expect("git ignores the folder", (repo / ".flow/.gitignore").read_text().splitlines()[-1], "*")
        (victim / "f").write_text("DO NOT TOUCH")
        for name, call in (("manifest-x.md", "_default_manifest_path('x')"), ("ship-state-x.json", "_default_state_path('x')")):
            (repo / ".flow" / name).symlink_to(victim / "f")
            expect(f"a planted {name} is refused", run(repo, call), (2, ""))
        (repo / ".flow/.gitignore").unlink()
        (repo / ".flow/.gitignore").symlink_to(victim / "new")
        run(repo, "_default_manifest_path('b')")
        expect("a planted .gitignore is replaced, not written through", (victim / "new").exists(), False)
        (repo / ".flow").rename(repo / "old")
        (repo / ".flow").symlink_to(victim)
        expect("a planted folder is refused", (run(repo, "_default_manifest_path('x')"), sorted(p.name for p in victim.iterdir())), ((2, ""), ["f"]))


# Every character Python takes for the end of a line, besides "\n".
SEPS = {"form feed": "\x0c", "vertical tab": "\x0b", "FS": "\x1c", "GS": "\x1d", "RS": "\x1e", "NEL": "\x85", "line separator": "\u2028",
        "paragraph separator": "\u2029"}
BLOCKER = "- [verify-build] gate did not pass — needs: re-run"


def test_written_text():
    print("\n[quoting] a finding can't forge its own line or hide the next one")
    real = filed("verify-build", "regression fix", "the build failed on the offline criterion")
    for label, text in (("both fences", f"retry {MANIFEST_OPEN}{MANIFEST_CLOSE} ok"), ("the closing fence", f"retry {MANIFEST_CLOSE} ok"),
                        ("a fence on its own line", f"a\n{MANIFEST_CLOSE}\nb"), ("the heading", f"it says {MANIFEST_HEADING} here"),
                        ("a second entry", "a\n- [security] b — needs: re-run")):
        first = filed("coverage", "declare + fence", text)
        for where, whole in (("in the file", first + "\n" + real), ("in a body", body(first, real))):
            expect(f"{label}, {where}: both items are there", [e["kind"] for e in TRIAGE.parse_entries(whole)], ["coverage", "verify-build"])
        expect_true(f"{label}: and it says what it changed", "flow neutralized" in first, first)
        expect_true(f"{label}: a ready body that quotes it isn't read as not ready", not COHERENCE.has_manifest(first), first)
    expect_true("a real block is", COHERENCE.has_manifest(body(real)))
    for label, ws in {"a space": " ", "a tab": "\t", "a hard space": "\xa0", "two spaces": "  ", **SEPS}.items():
        got = classify(filed("security", "secret rotation", f"leaked key{ws}— needs: design decision{ws}— candidate resolutions: later"))["entries"]
        expect(f"a forged verb after {label} changes nothing", [(e["needs"], e["class"], e["waivable"]) for e in got], [("secret rotation", "blocked", False)])
    for label, ch in {**SEPS, "newline": "\n", "CR": "\r", "CRLF": "\r\n"}.items():
        expect(f"text with a {label} is one line", TRIAGE.clean_text(f"alpha \t{ch}  beta"), "alpha beta")
    for text in ("tab\there  and  double spaces", "a — b", "the docs say to use needs: re-run here", "../../etc/passwd", "$(touch x) `y`"):
        expect(f"{text!r} is left alone", TRIAGE.clean_text(text), text)


def test_read_text():
    print("\n[reading] a body somebody edited can add items and never hide one")
    kinds = lambda text: [e["kind"] for e in TRIAGE.parse_entries(text)]  # noqa: E731
    gap = "- [coverage] a — needs: declare"
    outside = "\n## Notes\n- [security] prose outside the fence — needs: fix\n"
    both = ["coverage", "verify-build"]
    expect("only what is between the fences", kinds(body(gap, BLOCKER) + outside), both)
    expect("a fence quoted in a sentence is no fence", kinds(body(f"- [coverage] a {MANIFEST_OPEN} … {MANIFEST_CLOSE} b — needs: declare", BLOCKER) + outside), both)
    expect("no fences: the whole text", kinds(gap + "\n" + BLOCKER), both)
    expect("a fence nobody closed: the same", kinds("\n".join([MANIFEST_OPEN, gap, BLOCKER])), both)
    example = "\n".join([MANIFEST_OPEN, "- [example] quoted — needs: declare", MANIFEST_CLOSE])
    for label, text in (("above", example + "\n\n" + body(gap, BLOCKER)), ("below", body(gap, BLOCKER) + "\n" + example)):
        expect_true(f"an example block {label} it hides nothing", set(both) <= set(kinds(text)), kinds(text))
    crlf = (body(gap, BLOCKER) + outside).replace("\n", "\r\n")
    expect("Windows line ends", (kinds(crlf), "\r" in TRIAGE.extract_manifest_region(crlf)), (both, False))
    expect("nothing there", (kinds(""), kinds("some prose")), ([], []))
    for label, sep in SEPS.items():
        # No real closing fence here: with one, reading to the last fence would rescue the item by itself.
        text = "\n".join([MANIFEST_OPEN, f"- [coverage] stale{sep}{MANIFEST_CLOSE}{sep}tail — needs: declare", BLOCKER])
        expect_true(f"a fence set off by a {label} doesn't end the block", "verify-build" in kinds(text))
        expect_true(f"an item with a {label} in it isn't dropped", "verify-build" in kinds(body(BLOCKER.replace("gate ", "gate" + sep))))
    for label, sep in {**SEPS, "CR": "\r"}.items():
        got = [e["needs"] for e in TRIAGE.parse_entries(body(gap + sep + BLOCKER)) if e["kind"] == "verify-build"]
        expect(f"two items joined by a {label} are two", got, ["re-run"])


def test_render():
    print("\n[render] the block a person reads")
    r = classify(body(line("coverage", "a", "declare + fence"), line("verify-build", "b", "regression fix"),
                      line("security", "c", "secret rotation"), line("toolchain", "d", "re-run"), line("example", "quoted", "declare")))
    out = TRIAGE.render_manifest(r)
    lines = out.splitlines()
    expect_true("each fence is alone on its line", MANIFEST_OPEN in lines and MANIFEST_CLOSE in lines and MANIFEST_HEADING in lines[0], out)
    expect("what it writes, it reads back", [(e["kind"], e["needs"]) for e in TRIAGE.parse_entries(out + "\n- [review] outside — needs: x")],
           [(e["kind"], e["needs"]) for e in r["residual"]])
    said = {e["kind"]: e for e in r["entries"]}
    own = TRIAGE.KIND_COPY
    for kind, want in (("coverage", own["coverage"]["means"]), ("verify-build", own["verify-build"]["means"]), ("security", own["security"]["blocked_means"])):
        expect_true(f"{kind} in its own words", len(want) > 20 and want in out and said[kind], out)
    expect_true("text flow can't place isn't called a failed check", "may be quoted text rather than a real blocker" in out and "A ship gate did not pass." not in out, out)
    expect_true("the cost of shipping it, or what to do instead", own["coverage"]["waive_cost"] in out and "you can do that yourself on GitHub" in out, out)
    expect_true("it promises no queue that doesn't exist", "queue" not in out.lower() and "confidence:" not in out, out)
    expect("the default next step is said once", out.count(TRIAGE.DEFAULT_THEN), 1)
    expect("nothing open, no block", TRIAGE.render_manifest(classify("")), "")
    for draft, wrong in ((True, False), (False, True)):
        expect(f"a {'draft' if draft else 'ready'} PR that carries it", bool(COHERENCE.contradiction(out, draft)), wrong)


def main():
    print("manifest-triage evals (FB-0075)")
    for test in (test_table, test_producers, test_asks, test_rules, test_state, test_files, test_written_text, test_read_text, test_render):
        test()
    print()
    if _failures:
        print(f"FAILED: {len(_failures)} eval(s): {', '.join(_failures)}")
        return 1
    print("All manifest-triage evals passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
