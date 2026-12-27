#!/usr/bin/env python3
"""Does a change made after the reviews need a second look, and from whom? One rule, two users: `review.py pick --iteration`
sorts what a branch changed since it was last read, and `prototype-gate.py second-look` what a prototype changed since it was shown.

`perspectives(diff, ...)` returns {perspective: the fact that asks for it}; empty means a tweak, which nobody needs to read
again before `/flow:ship` does:

    ux         layout, flow or visuals changed. The UX designer and the design engineer read it
    approach   the approach, data or failure handling changed. The staff engineer reads it

A tweak changes values or words where they stand, or a few lines that add no structure. Anything else gets its readers, so a kind
of change nobody listed here is read rather than waved through. Stdlib only, Python 3.7+.
"""

import re
from collections import Counter

VALUES = 12     # lines whose values or words may change before it is a restyle
SCREEN = 8      # other lines of a screen that may change, when none of them is layout or flow
CODE = 20       # lines of code, or of a prompt, that may change

TEST = re.compile(r"(^|/)(tests?|__tests__|specs?|evals|fixtures)/|(^|/)test_[^/]*$|[._-](test|tests|spec|evals)\.\w+$", re.I)
NEEDS = re.compile(r"(^|/)(package\.json|requirements[^/]*\.txt|pyproject\.toml|go\.mod|Cargo\.toml|Gemfile|Podfile|Package\.swift|"
                   r"build\.gradle(\.kts)?|pom\.xml|composer\.json)$")
OURS = re.compile(r"\s*\"(version|name|description|author|license|homepage|keywords)\"\s*:")      # in a package.json, about the project itself
LOCK = re.compile(r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|[^/]+\.lock|go\.sum|Package\.resolved)$")
DATA = re.compile(r"\.(sql|prisma|proto|graphql|gql|avsc)$|(^|/)(migrations?|schemas?|models?|entities)(/|\.\w+$)", re.I)
FAILS = re.compile(r"\b(try|except|catch|finally|rescue|raise|throws?|retry|retries|timeouts?|backoff|rollback|(?<![.<])fallback|transaction|abort|"
                   r"on_?error|panic|recover)\b", re.I)
LAYOUT = re.compile(r"</?(?!meta\b|link\b|title\b|script\b)[A-Za-z][\w.-]*|@(?:media|container)\b|\bon[A-Z]\w+|\b(?:(?<!-)position|float|order|columns?|"
                    r"display|(?:inline-)?(?:grid|flex)[\w-]*|overflow[\w-]*|absolute|fixed|sticky|hidden|[HVZ]Stack|Navigation\w*|sheet|"
                    r"dialog|modal|route|router|navigate|href|onclick|addEventListener)\b")
# Something is stored, or sent to another place.
SENDS = re.compile(r"\b(fetch|axios|XMLHttpRequest|WebSocket|EventSource|sendBeacon|localStorage|sessionStorage|indexedDB|AsyncStorage|UserDefaults|"
                   r"URLSession|SharedPreferences|writeFile(?:Sync)?|write_text|write_bytes|urlopen|requests\.\w+)\s*[.(\[]|\bdocument\.cookie\b|"
                   r"\b(?:INSERT\s+INTO|DELETE\s+FROM)\b")
PICTURE = re.compile(r"\.(png|jpe?g|gif|svg|webp|avif|ico|bmp|woff2?|ttf|otf|eot)$", re.I)
# What a screen's file holds besides logic: markup, attributes, style objects, and in a file that isn't a script, styles.
MARKUP = re.compile(r"^\s*[\w$-]+:\s*(?:\"[^\"]*\"|'[^']*'|-?[\d.]+),?\s*$|^\s*(?:return\s*\(?\s*)?<|</|/>|^\s*[\w:@.-]+=(?:[\"'{]|$)|^[\s{}()\[\];,>]*$")
STYLES, STYLED = re.compile(r"\.(css|scss|sass|less|styl)$", re.I), re.compile(r"^\s*[\w$-]+\s*:.*;\s*$|^[^=()]*\{\s*$|^\s*[.@&]")
# A layout property and its value: `display: none` to `block` moves things as much as adding it does.
PLACED = re.compile(r"(?<![\w-])((?:display|position|float|order|columns|visibility|overflow[\w-]*|(?:grid|flex)(?![\w-]*gap)[\w-]*)\s*:\s*[^;}]+?)\s*(?=;|\}|$|,\s*[\w-]+\s*:)")
SCRIPT = r"(//|/\*|\*(?![\w.#])|<!--"
COMMENTS = ((re.compile(r"\.(md|mdx|markdown|txt|rst)$", re.I), re.compile(r"^\s*<!--")),        # a `*` is a bullet and a `#` a heading
            (re.compile(r"\.(css|scss|sass|less|styl)$", re.I), re.compile(r"^\s*(//|/\*|\*(?!.*[{,]))")),       # `* {` and `#nav` are rules
            (re.compile(r"\.(html?|vue|svelte|astro|[cm]?[jt]sx?|hbs|njk|ejs)$", re.I), re.compile(r"^\s*" + SCRIPT + ")")),
            (re.compile(""), re.compile(r"^\s*" + SCRIPT + r"|#(?![\w-]+\s*[{,.:>]|include|if|define|e(lse|ndif)))")))
CLASSES = re.compile(r"(?:class(?:Name)?|style)\s*=\s*\{?\s*[\"'`]|\b(?:cn|clsx|cva|twMerge)\(")


def shape(line, screen):
    """A line without its values and words, so two lines that differ only in those look the same."""
    keep = screen and CLASSES.search(line)      # `flex` to `grid` is inside quotes, and is a layout
    if screen:
        line = re.sub(r">[^<>{}]+(?=<|$)", ">T", line)
        if not re.search(r"[<>{}()=;:\[\]]", line):
            return "T"
    if not keep:
        line = re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`",
                      lambda m: m.group() if screen and re.fullmatch(r".(?=[^ ]*-)[a-z0-9:\[\]/.%#!_ -]+.", m.group()) else "S", line)
    return " ".join(re.sub(r"#[0-9a-fA-F]{3,8}\b|(?<![A-Za-z_])\d[\d._]*", "N", line).split())


def logic(line, f):
    """Is this line of a screen's file code, and not markup, style or text?"""
    return not (STYLES.search(f) or MARKUP.search(line) or shape(line, True) == "T" or not re.search(r"\.[jt]sx?$", f) and STYLED.search(line))


def files(diff):
    """[(path, "new" | "gone" | "", removed, added)] of a `git diff -U0 -M`. A line is (its hunk, its text); blank lines and
    comments are left out, and a file git calls binary has one line that stands for all of it."""
    out = []
    for part in re.split(r"(?m)^diff --git ", diff)[1:]:
        head, *hunks = re.split(r"(?m)^@@ .*$\n?", part)
        name = lambda mark: re.search(rf"(?m)^{mark} \"?(?:[ab]/)?(.*?)\"?\t?$", head)  # noqa: B023,E731
        at = next((m.group(1) for m in map(name, (r"\+\+\+", "---", "rename to")) if m and m.group(1) != "/dev/null"), None) \
            or head.split("\n")[0].split(" b/")[-1]
        comment = next(marks for name, marks in COMMENTS if name.search(at))
        lines = [(n, ln) for n, h in enumerate(hunks) for ln in h.split("\n") if ln[1:].strip() and not comment.match(ln[1:])]
        binary = re.search(r"(?m)^Binary files ", head)
        lines += [(0, "+binary")] if binary else []
        out.append((at, "new" if re.search(r"(?m)^new file", head) else "gone" if re.search(r"(?m)^deleted file", head) else "replaced" if binary else "",
                    [(n, ln[1:]) for n, ln in lines if ln[0] == "-"], [(n, ln[1:]) for n, ln in lines if ln[0] == "+"]))
    return out


def reshaped(old, new, screen):
    """The lines that changed by more than a value or a word: (removed, added)."""
    a, b = ([(shape(ln, screen), ln) for _, ln in some] for some in (old, new))
    left = [s for s, _ in a]
    added = [ln for s, ln in b if s not in left or left.remove(s)]
    left = [s for s, _ in b]
    return [ln for s, ln in a if s not in left or left.remove(s)], added


def one(lines):
    return " ".join(lines[0].split())[:60]


def relaid(old, new):
    """What changed about where things are or what a person can do there, or None."""
    words = lambda some: Counter(w for _, ln in some for w in LAYOUT.findall(ln))  # noqa: E731
    was, now = words(old), words(new)
    for w in sorted(set(was) | set(now)):
        if was[w] != now[w]:
            return f"{'adds' if now[w] > was[w] else 'removes'} `{w}`"
    was, now = ([m for _, ln in some for m in PLACED.findall(ln)] for some in (old, new))
    if was != now:          # in order, so two rules that trade values count
        return f"changes `{one([m for m in now if m not in was] or [m for m in was if m not in now] or now)}`"
    # The same line taken out in one place and put back in another has moved. In one place, it was only indented.
    gone = {(n, ln.strip()) for n, ln in old}
    for n, ln in new:
        if LAYOUT.search(ln) and ln.strip() in {t for _, t in gone} and (n, ln.strip()) not in gone:
            return f"moves `{one([ln])}`"
    return None


def perspectives(diff, is_screen, is_prose=lambda f: False):
    """{"ux" | "approach": the first fact that asks for it}."""
    out, values, screen, code = {}, 0, 0, 0
    ask = lambda who, why: out.setdefault(who, why)  # noqa: E731
    for f, state, old, new in files(diff):
        if PICTURE.search(f) and not TEST.search(f):        # it may have no lines to compare
            if is_screen(f):
                ask("ux", f"{f} is a picture or a font, and it changed")
            continue
        if TEST.search(f) or LOCK.search(f) or not old + new:
            continue
        ui, removed, added = is_screen(f), *reshaped(old, new, is_screen(f))
        size = max(len(removed), len(added))
        if state:
            ask("ux" if ui else "approach", f"{f} is {state}")
        if ui:
            values, screen, how = values + max(len(old), len(new)), screen + size, relaid(old, new)
            if how:
                ask("ux", f"{f} {how}")
            code += max(sum(logic(ln, f) for ln in some) for some in (removed, added))
        else:
            code += size
            if DATA.search(f):
                ask("approach", f"{f} says what data looks like")
            if NEEDS.search(f) and any(not (f.endswith(".json") and OURS.match(ln)) for _, ln in old + new):
                ask("approach", f"{f} changes what this depends on")
        said = (lambda ln: ln if logic(ln, f) else re.sub(r"(?<!=)>[^<>{}]+(?=<|$)", ">", ln)) if ui else str       # without the text people read
        moved = sorted(ln.strip() for _, ln in old) == sorted(ln.strip() for _, ln in new)      # nothing but in or out
        hit = None if is_prose(f) else next((ln for ln in removed + added if FAILS.search(said(ln))), None)
        sent = None if is_prose(f) else next((ln for _, ln in new + old if not moved and SENDS.search(said(ln))), None)     # a new address too
        if sent:
            ask("approach", f"{f} changes what is stored or sent: `{one([sent])}`")
        if hit:
            ask("approach", f"{f} changes what happens when something fails: `{one([hit])}`")
    if screen > SCREEN or values > VALUES:
        ask("ux", f"{max(screen, values)} lines of the screen changed")
    if code > CODE:
        ask("approach", f"{code} lines of code changed")
    return out
