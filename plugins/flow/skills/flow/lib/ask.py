#!/usr/bin/env python3
"""The one shape of everything flow asks a person, and the checks that hold it.

    ask.py render  [FILE|-]             a message from JSON, ending with the standing list
    ask.py check   [FILE|-]             exit 0 when a message keeps the shape, 1 with reasons
    ask.py picture FILE [--link URL]    is this picture good enough to decide on, and where does it stay?
    ask.py waiting                      the standing list on its own
    ask.py digest  [FILE|-]             one line for each piece of work in flight
    ask.py path NAME                    where to write an input: a file in `.flow/`, cleared of planted links

The shape is written out for people in section 6 of the loop page (`../SKILL.md`). Every skill that asks something
renders it here, so the shape changes in one place.

`render` reads {"ask", "recommend", "confidence", "because", "yours"}. "yours" says why the decision is the person's: approval,
taste, fact (only they know it), account, cost, permanence or risk. Below high confidence it also needs "only_you": what only
they can supply ("can say which one feels right"). A step that needs nobody isn't an ask: take it. Then any of "merge" (the
pull request's link, when the ask is to merge it, which is always theirs), "answer" (how to reply, when "yes" isn't it), "picture" {"file", "shows", "link"}, "notes" (up to 3
short lines), "more" (a link to the details) and "to" (an opener such as "[w:p3] GATE"). A message that asks nothing has
"say" instead of the first five.
`digest` reads {"items": [{"name", "link", "state", "since"}], "gaps": [what you couldn't read]}.

The standing list comes from the feature records: every `Next: waiting for <person>: <what>` and `Waiting: <person>:
<what>` line. This branch's record by default, every record in flight with `--all`, or the files `--records` names when
only you can open the page they are on.

Exit 1 means the input breaks the shape; 2 means the question could not be asked. Stdlib only, Python 3.7+.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RECORD = load("flow_record", HERE / "record.py")

# `Next: needs a rebase` is a note about work, and nobody waits on it. Only a line that says no more than that is left out: hiding a real wait
# costs more than showing a note.
WORK = r"(?!(?: to| be| a| an| another| the| more| some| its)*(?: (?:rebas\w*|(?:merge )?conflicts?|tests?|fix(?:es|ing)?|clean-?up|refactor\w*|rebuil\w*|polish|changelog|" \
    r"and|first|fixed|resolved|written|added|onto|on|against|main))+\W*$)"
CONFIDENCE = ("high", "medium", "low")
THEIRS = {"approval": "of the plan, the prototype or the merge", "taste": "how it should look, feel or read", "fact": "something only they know",
          "account": "their accounts, access or devices", "cost": "spending money", "permanence": "it can't be undone",
          "risk": "security, privacy, or going on with something unchecked"}
# The agent's own next step, dressed as a recommendation. In the last four of those it may still need a yes.
MY_STEP = re.compile(r"^(?:(?:letting|allowing|having) me\b|(?:me|my) \w+ing\b|(?:first )?(?:re-?)?(?:checking|reading|testing|looking|investigating|"
                     r"measuring|verifying|finding out)\b(?!.* (?:with|by (?:e-?mail|phone|text|post)|in (?:chunks|batches|parts|stages|parallel))\b))", re.I)
ASK = re.compile(r'\*\*(?P<ask>[^*]+)\*\* I recommend (?P<recommend>.+?) \((?P<confidence>high|medium|low)\), '
                 r'because (?P<because>.+?)\. (?:Only you (?P<only_you>[^*]+?)\. )?(?P<answer>Reply .+|Merge it here: \[[^\]]+\]\(https://\S+\)\. .+)')
# Text that means somebody is being asked something. A line with any of these must be a whole ask.
ASKING = re.compile(r'\bI recommend\b|\bReply "|\bMerge it here\b|\*\*[^*]+\?\*\*')
OPENER = re.compile(r"\[(?:w:[\w.-]+|seat)\](?: (?P<status>GATE|DONE|BLOCKED|FYI))?")
LIST = "**Waiting on you"
ALONE = "Merged without you: "
SELF_MERGED = "merged-by-flow"      # the label `ship.py merge` leaves
LOCAL_ONLY = "This picture opens only on this machine."
ASK_MAX, NOTE_MAX, NOTES = 330, 140, 3      # five or six lines at phone width, then one or two each
PHONE, DESKTOP = (1170, 2532), (2560, 1800)     # 3x a phone, 2x a desktop: good enough to present later
STATES = ("waiting on you", "in merge queue", "can't tell", "quiet", "running", "merged")    # the order they are shown in
TIMED = tuple(s for s in STATES if s != "can't tell")
ROWS, WIDE = 28, 44     # what one phone screen holds: lines, and characters in each
ITEM_MAX = 200          # one item of the standing list, and in a digest, where every item is one of many
DIGEST_MAX = 80
# A tag that would hide or fold what comes after it. A backslash before the `<` already makes it plain text.
HIDES = re.compile(r"(?<!\\)(?:\\\\)*<(?=!--|/?(?:details|summary)\b)", re.I)
TAG = re.compile(r"((?<!\\)(?:\\\\)*)\\?<(?=[a-z/!?])", re.I)
LINK = re.compile(r"!?\[[^\]]*\]\([^)\s]*\)|https?://\S+")


class Bad(Exception):
    """The input breaks the shape."""


class CantAsk(Exception):
    """Something this needs to read can't be read."""


def harmless(s):
    """Text somebody else wrote, with every tag in it shown as text, inside code too. Guessing where a code span starts is how a
    tag gets past, and inside an open `<div>` a backslash protects nothing. The cost is `List&lt;int>` in code."""
    return TAG.sub(r"\1&lt;", s)


def one_line(s):
    return " ".join("".join(c if c.isprintable() else " " for c in s).split())


def text(value, name, most=0):
    """One printable line, with nothing in it that would hide or restructure the rest of the message."""
    if not isinstance(value, str) or not value.strip():
        raise Bad(f"`{name}` is missing or empty")
    out = harmless(one_line(value))
    if most and len(shown(out)) > most:
        raise Bad(f"`{name}` is {len(shown(out))} characters; {most} is the most that reads at a glance on a phone")
    return out


def shown(s):
    """What a person sees of a line: links by their text."""
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\\([^\w\s]|_)", r"\1", re.sub(r"https?://\S+", "link", s)).replace("&lt;", "<")


def clip(s, most):
    """`s`, cut to what `most` characters show. Links are never cut: they move to the end, whole."""
    s = one_line(s)
    if len(shown(s)) <= most:
        return harmless(s)
    links = [ln for ln in LINK.findall(s) if len(ln) < 500][:3]
    room = max(20, most - len(shown(" ".join(links))) - 2)
    return harmless(" ".join([" ".join(LINK.sub(" ", s).split())[:room].rstrip() + "…"] + links))


def https(value, name):
    out = text(value, name)
    if not re.fullmatch(r"https://(?!localhost\b|127\.|\[)[^\s<>()\"']+", out, re.I):
        raise Bad(f"`{name}` must be one https link, not {out[:80]!r}")
    return out


# -------------------------------------------------------------------------------------------- the ask

def ask_line(a):
    """The ask, as one paragraph. Raises Bad when any part of it is missing."""
    ask, recommend, because = (text(a[k].replace("**", "") if isinstance(a.get(k), str) else a.get(k), k) for k in ("ask", "recommend", "because"))
    if a.get("confidence") not in CONFIDENCE:
        raise Bad("`confidence` must be high, medium or low")
    yours = "approval" if a.get("merge") else a.get("yours")
    if yours not in THEIRS:
        raise Bad("`yours` must say why this is the person's to decide: " + "; ".join(f"{k} ({v})" for k, v in THEIRS.items()) +
                  ". If none fits, it isn't: do what you would recommend, and write it under Decisions")
    if yours in ("approval", "taste", "fact") and MY_STEP.match(recommend):
        raise Bad(f"`recommend` is a step you can take yourself: {recommend[:80]!r}. Take it, then ask with what you learned, if there is still "
                  "something to ask. If it isn't your step, say it in other words")
    only = re.sub(r"^[Oo]nly you ", "", text(a["only_you"], "only_you")).rstrip(".") if a.get("only_you") else ""
    if a.get("merge"):
        link = https(a["merge"], "merge")
        number = re.search(r"/(?:pull|merge_requests)/(\d+)", link)
        answer = f"Merge it here: [{'#' + number.group(1) if number else 'the pull request'}]({link}). To change something first, reply with what."
    else:
        answer = text(a.get("answer") or 'Reply "yes" to accept.', "answer")
        if not answer.startswith("Reply "):
            raise Bad('`answer` must start with "Reply", so it can be answered from a phone')
    line = (f"**{ask}** I recommend {re.sub(r'^[Ii] recommend ', '', recommend).rstrip('.')} ({a['confidence']}), "
            f"because {re.sub(r'^[Bb]ecause ', '', because).rstrip('.')}. {f'Only you {only}. ' if only else ''}{answer}")
    bad = line_problems(line)
    if bad:
        raise Bad(bad[0])
    return line


def line_problems(line):
    """What is wrong with one line that asks something, as people will read it."""
    m = ASK.fullmatch(line)
    if m and m.group("confidence") != "high" and not m.group("only_you"):
        return [f"its confidence is {m.group('confidence')}, and it doesn't say what only the person can supply. If a step that needs nobody "
                "would raise it, take that step first. If not, say it in `only_you`: `Only you <can say what>.` For a merge, write your own `ask` beside it"]
    if not m:
        return ["an ask must read `**<what you need to decide>** I recommend <what> (high, medium or low), because "
                f"<reason>. [Only you <can say what>.] Reply \"yes\" to accept.` Found: {line[:160]}"]
    if len(shown(line)) > ASK_MAX:
        return [f"the ask is {len(shown(line))} characters; {ASK_MAX} is the most that fits above a picture on a phone. "
                "Shorten the reason"]
    return []


def asks_in(body):
    """Every line of `body` that asks something, without its quote mark or number."""
    lines = (re.sub(r"^\s*(?:>\s*)?(?:\d+\.\s+)?", "", ln).rstrip() for ln in body.splitlines())
    return [ln for ln in lines if ASKING.search(ln)]


def problems(message):
    """Why a finished message breaks the shape, in words. Empty when it keeps it."""
    out, lines = [], [ln.rstrip() for ln in message.strip().splitlines()]
    opener = OPENER.match(lines[0]) if lines else None
    at = [n for n, line in enumerate(lines) if line.startswith(LIST)]
    # The list repeats what records say, and a record may hold a whole ask.
    asks = asks_in("\n".join(lines[:at[-1]] if at else lines))
    for line in asks:
        out += line_problems(line)
    if opener and opener.group("status") in ("GATE", "BLOCKED") and not asks:
        out.append(f"a {opener.group('status')} message has to ask something, with a recommendation")
    if len(asks) > 1:
        out.append(f"it asks {len(asks)} things. Ask the most pressing one and leave the rest to the standing list")
    for n, line in enumerate(lines):
        if not line.startswith("!["):
            continue
        after = " ".join(lines[n:n + 3])
        if not re.match(r"!\[[^\]]+\]\([^)]+\)", line):
            out.append("a picture needs words that say what it shows")
        if not re.search(r"(?<!!)\[[^\]]+\]\(https://", after) and LOCAL_ONLY not in after:
            out.append("a picture needs a link beside it that opens when this workspace is asleep")
    if HIDES.search(message):
        out.append("it holds a tag that hides part of it. Link to the details instead; nobody has measured whether chat on "
                   "a phone folds them")
    if not at:
        out.append("it doesn't end with the \"Waiting on you\" list")
    elif any(line and not line.startswith(("- ", "Off the list: ", ALONE)) for line in lines[at[-1] + 1:]):
        out.append("the \"Waiting on you\" list must come last")
    return out


# --------------------------------------------------------------------------------------- the pictures

def png(path):
    """(width, height, bytes) of a PNG. Raises Bad for anything else."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise Bad(f"the picture can't be read: {exc}")
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR" or len(data) < 33:
        raise Bad(f"{path} is not a PNG. A picture for a decision is kept lossless")
    return struct.unpack(">II", data[16:24]) + (data,)


def big_enough(path):
    w, h, _ = png(path)
    if not any(w >= size[0] and h >= size[1] for size in (PHONE, DESKTOP)):
        raise Bad(f"{path} is {w}x{h}. A picture for a decision is at least {PHONE[0]}x{PHONE[1]} (a phone at 3x) or "
                  f"{DESKTOP[0]}x{DESKTOP[1]} (a desktop at 2x). Take it again at that scale; don't enlarge it")
    return w, h


def chat_copy(path):
    """A picture that leaves room for the ask above it: the original, or the top of a tall one."""
    try:
        return cropped(path)
    except (zlib.error, struct.error, KeyError):
        raise Bad(f"{path} is damaged. Take the picture again")


def cropped(path):
    w, h, data = png(path)
    if h <= w * 0.9:
        return path
    keep, at, chunks, pixels = int(w * 0.75), 33, [], b""
    depth, color, _, _, interlaced = data[24:29]
    if interlaced:
        raise Bad(f"{path} is interlaced. Save it without interlacing")
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IDAT":
            pixels += body
        elif kind in (b"PLTE", b"tRNS", b"sRGB", b"gAMA", b"iCCP"):
            chunks.append((kind, body))
        at += size + 12
    row = 1 + (w * depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color] + 7) // 8
    # A row is stored as its difference from the rows above it, so the top of the file decodes without the rest.
    top = zlib.decompressobj().decompress(pixels, row * keep)
    if len(top) < row * keep:
        raise Bad(f"{path} is cut short. Take the picture again")
    chunks = [(b"IHDR", struct.pack(">II", w, keep) + data[24:29])] + chunks + [(b"IDAT", zlib.compress(top, 9)), (b"IEND", b"")]
    out = scratch("chat-" + re.sub(r"[^\w.-]", "-", Path(path).name))
    out.write_bytes(data[:8] + b"".join(struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b)) for k, b in chunks))
    return out


def git(*args):
    """git in the repo's top folder, because every path here is written from there."""
    return (RECORD.git("-C", str(RECORD.root()), *args) or "").strip()


def repo_of(link):
    """A link without the parts that differ between GitHub's own addresses for one repo."""
    link = re.sub(r"^https://(?:www\.)?", "", link, flags=re.I)
    return re.sub(r"^(?:raw|media)\.githubusercontent\.com/(?:media/)?", "github.com/", link, flags=re.I)


def profile_lookup():
    return load("flow_profile", HERE.parents[2] / "lib" / "profile.py")


def home():
    """Where this repo's docs live: ("repo", its address), ("page", link), ("folder", path) or ("none", "")."""
    profile = profile_lookup()
    remote = profile.normalize_remote(git("remote", "get-url", "origin"))
    if (RECORD.root() / "flow.config.json").is_file():
        return "repo", remote, remote
    kind, found, _ = profile.find()
    if kind != "profile":       # its first question still has to go out, picture and all
        return "none", "", remote
    kind, place = profile.docs_of(found, remote)
    if kind == "unusable":
        raise CantAsk(f"the profile doesn't say where pictures go: {place}")
    return kind, place, remote


def lasting(path, link=None):
    """The link that still opens when this workspace is asleep, or None when the profile has nowhere to put one."""
    kind, place, remote = home()
    full = Path(path).resolve()
    inside = RECORD.root() in full.parents
    rel = str(full.relative_to(RECORD.root())) if inside else ""
    if kind == "repo":
        sha = git("log", "-1", "--format=%H", "--", rel) if inside else ""
        as_pushed = sha and git("rev-parse", f"HEAD:{rel}") == git("hash-object", "--", str(full))
        if not as_pushed or not git("branch", "-r", "--contains", sha):
            raise Bad(f"{path} isn't pushed as it is now, so nobody can open it when this workspace is asleep. Commit it "
                      "beside the record and push")
        if not remote:
            raise CantAsk("this repo has no `origin` with a plain address to link to")
        return f"https://{remote}/blob/{sha}/" + "/".join(quoted(p) for p in rel.split("/"))
    if inside and git("ls-files", "--", rel):
        raise Bad(f"{path} is committed to the code repo, and " + (
            "nobody has said flow's docs may live there. Remove it from the commit, or run `/flow:doctor setup` first" if kind == "none" and
            profile_lookup().find()[0] != "profile" else "this repo's profile keeps docs out of it. Remove it from the commit and put it where the "
            "profile says"))
    if link:
        link = https(link, "link")
        if remote and re.match(re.escape(remote) + r"(?:[/?#]|$)", repo_of(link), re.I):
            raise Bad("that link is into the code repo, and this repo's profile keeps docs out of it")
        return link
    if kind == "page":
        raise Bad(f"upload the picture to the page this profile names ({place}) and pass its link as `link`")
    return None


def quoted(part):
    return re.sub(r"[^\w.~-]", lambda m: "".join(f"%{b:02X}" for b in m.group().encode()), part, flags=re.A)


def picture_lines(p):
    if not isinstance(p, dict):
        raise Bad("`picture` must be an object with `file` and `shows`")
    shows = text(p.get("shows"), "picture.shows", NOTE_MAX).translate({ord("["): "(", ord("]"): ")"})
    path = text(p.get("file"), "picture.file")
    big_enough(path)
    link = lasting(path, p.get("link"))
    copy = os.path.relpath(str(chat_copy(path)), str(RECORD.root()))
    return [f"![{shows}]({quoted_path(copy)})", f"[Full size]({link})" if link else LOCAL_ONLY]


def quoted_path(path):
    return "/".join(p if p == ".." else quoted(p) for p in path.split("/"))


# ----------------------------------------------------------------------------------- the standing list

def scratch(name):
    """A file in the repo's `.flow/`, which git ignores. A cloned branch can plant links there, and writes follow them."""
    folder = RECORD.root() / ".flow"
    if folder.is_symlink():
        raise CantAsk(f"{folder} is a link to somewhere else, so nothing is written there. Replace it with a real folder")
    folder.mkdir(exist_ok=True)
    for f in (folder / ".gitignore", folder / name):
        if f.is_symlink():
            f.unlink()
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("# Created by flow. Ephemeral scratch; never committed.\n*\n", encoding="utf-8")
    return folder / name


def waits(name, record):
    """What one record is waiting on people for: [(who, what, is it the `Next` line)]. A line that may be a wait but can't
    be read is kept."""
    out, name = [], one_line(str(name)).replace("`", "'")
    for line in re.split(r"^## ", record, maxsplit=1, flags=re.M)[0].splitlines():
        line = re.sub(r"^[\s*_-]*(Next|Waiting):[*_]*", r"\1:", line, flags=re.I)
        m = re.match(r"(?:(Next):\s*waiting for|Waiting:)\s+([^:]{1,60}):\s*(\S.*)", line, re.I)
        if m:
            out.append((clip(m.group(2), 60), clip(m.group(3), ITEM_MAX), bool(m.group(1))))
        elif line.startswith("Waiting:") or re.match(r"Next:\s*(waiting|awaiting|blocked (?:on|by)|(?:\w+ )?needs\b" + WORK + r"|\S+ to (?:approve|merge|answer|decide|sign)|ready for|the person\b|.*\b(merges|approves|answers|replies|decides|picks)\b)", line, re.I):
            out.append(("", f'check `{name}`, whose record says "{clip(line.split(":", 1)[1], 120)}"', False))
    return out


def standing(args):
    """(this branch's waits, every other record's, why some records couldn't be read or None). Only records the caller can
    pass in are an error: a repo nobody has set up has none to pass, and its first question has to go out."""
    of = lambda records: [w for name, body in records for w in waits(name, body)]  # noqa: E731
    if args.records:
        try:
            return of([(Path(f).stem, Path(f).read_text(encoding="utf-8")) for f in args.records]), [], None
        except (OSError, UnicodeDecodeError) as exc:
            raise CantAsk(f"a record can't be read: {exc}")
    why = RECORD.follow_profile(args)
    if why:
        if profile_lookup().find()[0] == "profile":
            raise CantAsk(f"the standing list can't be read: {why} Then pass each record's text as a file with `--records`")
        return [], [], "flow can't tell where this repo's records go (`/flow:doctor setup` settles it)"
    mine = RECORD.record_path(args)
    own = [(RECORD.current_branch(), Path(mine).read_text(encoding="utf-8", errors="replace"))] if mine and os.path.isfile(mine) else []
    if not args.all:
        return of(own), [], None if own else "this branch has no record"
    flying = RECORD.in_flight(args)
    if flying is None:
        return of(own), [], "the other branches can't be listed (`git fetch origin` may fix that)"
    return of(own), of((name, body) for name, body, _ in flying
                       if name not in (RECORD.current_branch(), RECORD.slug(RECORD.current_branch()))), None


def same(a, b):
    a, b = ("".join(re.findall(r"\w", s.lower())) for s in (a, b))
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def linked(prs):
    return ", ".join(f"[#{n}]({url})" for n, url in prs)


def alone_line(prs):
    return f"{ALONE}{linked(prs)}, docs-only."


def alone(args, told):
    """(a line naming what flow merged without the person and no message from here has said, all it knows of now). Only a seat's messages carry it:
    the session that merged has said its own. `told` is what earlier messages knew of. A new seat has no such notes (None) and starts two days back."""
    if not args.all or profile_lookup().who_merges()[0] != "flow":
        return [], told
    try:
        p = subprocess.run(["gh", "pr", "list", "--state", "merged", "--label", SELF_MERGED, "--limit", "100", "--json", "number,url,mergedAt"],
                           cwd=str(RECORD.root()), capture_output=True, text=True, timeout=30)
        found = [(p["number"], https(p["url"], "url"), p["mergedAt"]) for p in json.loads(p.stdout)]
        since = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, Bad):
        return [ALONE + "not checked, because GitHub couldn't be asked."], told
    new = sorted((n, url) for n, url, at in found if (at > since if told is None else n not in told))
    return [alone_line(new)] if new else [], sorted({n for n, _, _ in found}.union(told or []))


def list_lines(args, asked="", asked_next=False, also=(), most=ITEM_MAX):
    """(the standing list and what left it since the last message sent from here, a call that remembers it as sent).

    `asked` is the question the message already asks, and `asked_next` says it is this branch's own `Next` line. `also` is
    what else is open and written down nowhere the person can see."""
    own, others, why = standing(args)
    also = [f"- {clip(t, most)}" for t in also]
    items = own + others
    memo = scratch("waiting.json")
    # Another branch, or other records, is another list. Comparing them would call open items gone.
    scope = "all" if args.all else " ".join(["own", RECORD.current_branch() or "", *sorted(Path(f).stem for f in args.records or [])])
    try:
        before = json.loads(memo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        before = {}
    before = before if isinstance(before, dict) else {}
    was = before.get(scope) if isinstance(before.get(scope), list) else []
    now = [what for _, what, _ in items]
    gone = [clip(w, most) for w in was if isinstance(w, str) and w not in now]
    rest = [w for n, w in enumerate(items) if not (asked and same(asked, w[1]) or asked_next and n < len(own) and w[2])]
    names = {who for who, _, _ in items if who}
    merged, known = alone(args, before["alone"] if isinstance(before.get("alone"), list) else None)
    lines = also + [f"- {who}: {clip(what, most)}" if len(names) > 1 and who else f"- {clip(what, most)}" for who, what, _ in rest]
    keep = lambda more: memo.write_text(json.dumps({**before, **more, **({} if known is None else {"alone": known})}), encoding="utf-8")  # noqa: E731
    if why:     # what left the list can't be told from what couldn't be read, so neither is said nor remembered
        return ([f"{LIST}**", *lines, f"- anything else: not checked, because {why}"] if lines else
                [f"{LIST}:** not checked, because {why}."]) + merged, lambda: keep({})
    if lines:
        out = [f"{LIST}**", *lines]
    else:
        out = [f"{LIST}:** {'only the question above' if asked else 'nothing'}."]
    return out + ([f"Off the list: {'; '.join(gone)}."] if gone else []) + merged, lambda: keep({scope: now})


# ---------------------------------------------------------------------------------------- the messages

def message(a, args, asked_next=False, also=()):
    if not isinstance(a, dict):
        raise Bad("the input must be a JSON object")
    asking = "say" not in a
    parts = [[ask_line(a)] if asking else [text(a["say"], "say", ASK_MAX)]]
    if a.get("to"):
        opener = text(a["to"], "to")
        if not OPENER.fullmatch(opener):
            raise Bad('`to` must be an opener such as "[w:name] GATE", with GATE, DONE, BLOCKED or FYI')
        parts.insert(0, [opener])
    if a.get("picture"):
        parts.append(picture_lines(a["picture"]))
    notes = a.get("notes") or []
    if not isinstance(notes, list) or len(notes) > NOTES:
        raise Bad(f"`notes` is a list of at most {NOTES} lines. Put the rest behind `more`")
    if notes:
        parts.append([f"- {text(n, 'notes', NOTE_MAX)}" for n in notes])
    if a.get("more"):
        parts.append([f"[Details]({https(a['more'], 'more')})"])
    waiting, remember = list_lines(args, a["ask"] if asking else "", asked_next, also)
    out = "\n\n".join("\n".join(p) for p in parts + [waiting])
    bad = problems(out)
    if bad:
        raise Bad("; ".join(bad))
    remember()
    return out


def ago(since, now):
    try:
        then = datetime.fromisoformat(since.replace("Z", "+00:00"))
        minutes = max(0, int((now - (then if then.tzinfo else then.replace(tzinfo=timezone.utc))).total_seconds() // 60))
    except (AttributeError, ValueError):
        raise Bad(f"`since` must be a time such as 2026-01-31T09:30:00Z, not {since!r}")
    return f"{minutes} min" if minutes < 120 else f"{minutes // 60} h" if minutes < 2880 else f"{minutes // 1440} d"


def digest(d, args, now=None):
    """One line for each item: what it is, its state, and for how long."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(d, dict) or not isinstance(d.get("items"), list) or not all(isinstance(i, dict) for i in d["items"]):
        raise Bad("`items` must be a list of objects. Empty means you looked and nothing is in flight")
    items, gaps = d["items"], [text(g, "gaps", NOTE_MAX) for g in d.get("gaps") or []]
    rows = []
    for it in items:
        state = it.get("state")
        if state not in STATES:
            raise Bad(f"`state` must be one of: {', '.join(STATES)}. Found {state!r}")
        if state in TIMED and not it.get("since"):
            raise Bad(f"{it.get('name')!r} is {state!r} with no `since`, so nobody can tell for how long")
        name = text(it.get("name"), "name", 36).translate({ord("["): "(", ord("]"): ")"})
        name = f"[{name}]({https(it['link'], 'link')})" if it.get("link") else name
        rows.append((state, f"- {name} · {state}" + (f" {ago(it['since'], now)}" if it.get("since") else "")
                     + (" ago" if state == "merged" else "")))
    rows.sort(key=lambda r: STATES.index(r[0]))
    count = lambda s: sum(1 for i in items if i["state"] == s)  # noqa: E731
    head = " · ".join(f"{count(s)} {s}" for s in STATES if count(s))
    head = f"**{head}**" if head else "**Nothing is in flight.**" if not gaps else "**I couldn't see what is in flight.**"
    waiting, remember = list_lines(args, most=DIGEST_MAX)
    whole = lambda: "\n\n".join("\n".join(p) for p in (  # noqa: E731
        [head], [r for _, r in rows], [f"Couldn't check: {g}" for g in gaps], waiting) if p)
    for calm in ("merged", "running"):      # only what needs nobody is folded into a count, and only when it has to be
        if sum(-(-len(shown(ln)) // WIDE) or 1 for ln in whole().splitlines()) > ROWS and count(calm) > 1:
            rows = [r for r in rows if r[0] != calm] + [(calm, f"- {count(calm)} {calm}")]
    out = whole()
    remember()
    return out


# --------------------------------------------------------------------------------------------- the CLI

def main(argv=None):
    ap = argparse.ArgumentParser(prog="ask.py", description=__doc__.split("\n")[0])
    where = argparse.ArgumentParser(add_help=False)
    where.add_argument("--docs-dir", help="the folder a profile keeps docs in")
    where.add_argument("--all", action="store_true", help="every record in flight, not only this branch's")
    where.add_argument("--records", nargs="+", metavar="FILE", help="records you copied from a page only you can open")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("render", "digest"):
        sub.add_parser(name, parents=[where]).add_argument("file", nargs="?", default="-")
    sub.add_parser("waiting", parents=[where])
    sub.add_parser("check").add_argument("file", nargs="?", default="-")
    sub.add_parser("path").add_argument("name")
    p = sub.add_parser("picture")
    p.add_argument("file")
    p.add_argument("--link")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.error("pick one of: render, check, picture, waiting, digest, path")
    try:
        if args.cmd == "picture":
            w, h = big_enough(args.file)
            print(f"{w}x{h} · {lasting(args.file, args.link) or LOCAL_ONLY}")
        elif args.cmd == "path":
            if not re.fullmatch(r"\w[\w.-]*", args.name):
                raise Bad("a name is letters, digits, dots and dashes, with no folder in it")
            print(scratch(args.name))
        elif args.cmd == "waiting":
            print("\n".join(list_lines(args)[0]))
        else:
            raw = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
            if args.cmd == "check":
                bad = problems(raw)
                if bad:
                    raise Bad("\n- ".join([""] + bad))
                print("[ask] keeps the shape")
            else:
                print({"render": message, "digest": digest}[args.cmd](json.loads(raw), args))
    except Bad as exc:
        print(f"[ask] refused: {exc}", file=sys.stderr)
        return 1
    except (CantAsk, OSError, ValueError) as exc:
        print(f"⚠️ [ask] {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
