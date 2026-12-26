#!/usr/bin/env python3
"""Shared helpers for eval harnesses that need to extract and execute a SKILL.md's
fenced shell blocks (as opposed to grepping its prose). One home, like
every other shared predicate here (`skill-composition-lint.py`, `slot_count_scan.py`).

Also home to the fixture builders: `git_repo()` / `commit()` for throwaway repos, and
`installed_registry()` for the host's `installed_plugins.json` shape (hoisted here because
that shape is host-private state with no stability contract and two harnesses stage it). Those are the
HOIST TARGET for a debt this repo has recorded rather than paid: five eval harnesses each
define their own temp-git-repo helper (`run_coverage_source_mode_evals.py` added the fifth
and said so in its PR rather than quietly fanning out a sixth). Deleting those five copies
touches four harnesses outside any one PR's scope, so the copies stay for now -- but new
harnesses import from here, so the eventual hoist is a deletion instead of a rewrite.

Stdlib only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path


def file_id(path):
    """Which version of a prompt a live run was recorded on."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def rest_from(text, heading_substr):
    """Slice `text` from `heading_substr` onward, or None if absent."""
    idx = text.find(heading_substr)
    return None if idx == -1 else text[idx:]


def fenced_block(text, heading_substr):
    """The first ```sh fenced block after `heading_substr` — the executable shell,
    not the surrounding prose. Used to actually RUN a doctor check rather than grep
    its text (a check whose text merely mentions the right thing is not the same as
    a check that DOES the right thing)."""
    rest = rest_from(text, heading_substr)
    if rest is None:
        return None
    m = re.search(r"```sh\n(.*?)\n```", rest, re.DOTALL)
    return m.group(1) if m else None


# The host's BANG-span shape (`!` + backtick ... backtick), as distinct from a ```sh fence.
# Five harnesses had independently spelled this; four agreed and one (added by CV1) did not --
# a looser non-greedy form that needed a content filter where the anchored form indexes
# directly. The divergence is the hazard: add one inline bang-span to a SKILL.md and you get
# one hard failure, one harness silently testing the WRONG block, and one still correct.
#
# NOTE the host cannot nest these: its own span regex is `[^`+]`-shaped, so a span ends at the
# first backtick inside it. `run_arg_safety_evals.py::test_no_backtick_in_bang_span` enforces
# that across every shipped skill; this function only finds the spans.
def bang_blocks(text):
    """Every `!`-span body in `text`, outermost-first, in document order."""
    return re.findall(r"^!`\n(.*?)^`$", text, re.MULTILINE | re.DOTALL)


def git(cwd, *args, check=True):
    """Run git in `cwd`, isolated from the machine's git config. Returns stdout, and RAISES on
    failure: a scaffold that half-built its repo makes the assertions about it meaningless.
    `check=False` returns the CompletedProcess instead, for a test whose subject is the exit code."""
    p = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
         "-c", "init.defaultBranch=main", "-C", str(cwd), *args], capture_output=True, text=True,
        env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})
    if not check:
        return p
    if p.returncode:
        raise RuntimeError(f"git {args}: {p.stderr}")
    return p.stdout.strip()


def git_repo(path, files, branch="main"):
    """A throwaway git repo with one commit. Returns `path`."""
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=path, capture_output=True)
    return commit(path, files, "init")


def commit(path, files, message):
    """Write `files` into `path` and commit them; a body of None deletes the file. Returns `path`.

    Separate from `git_repo` because a single-commit repo cannot exercise anything that
    depends on commit ORDER -- and the ordering of plan edits against source edits is
    exactly what `change-inventory.py`'s POST-PLAN tier is computed from. A helper that
    can only build one commit forces a harness to either shell out by hand or skip the
    case, and skipping it is how the tier would have shipped unmeasured.
    """
    for rel, body in files.items():
        f = path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if body is None:
            f.unlink()
        else:
            f.write_text(body, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=path, capture_output=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", message], cwd=path, capture_output=True)
    return path

def installed_registry(version, install_path="/nonexistent", *, scope="user"):
    """A fake `installed_plugins.json` payload, in the host's shape.

    Hoisted here because that shape is HOST-PRIVATE state with no stability contract
    (`"version": 2` today) and two harnesses now stage it. Two spellings means a host
    change updates one and leaves the other testing the retired shape while printing
    PASS -- the fan-out class, on the one structure flow cannot control.
    """
    return {"version": 2, "plugins": {"flow@flow": [
        {"scope": scope, "installPath": str(install_path), "version": version,
         "gitCommitSha": "abcdef1234567890"}]}}



def png(path, width, height, top=1, rest=2):
    """A real greyscale PNG whose first third is `top` and the rest `rest`, so a crop can be told from a squeeze."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + bytes([top if y < height // 3 else rest]) * width for y in range(height))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b""))
    return path


class Asker:
    """A repo on branch `feat/a` with a record, an `origin` address and its own Claude config folder."""
    REPO = "https://github.com/acme/app"

    def __init__(self, tmp, next_line="building", more="", home=True, profile=""):
        self.base = Path(tmp).resolve()
        self.at = git_repo(self.base / "app", {"app.py": "a = 1\n", **({"flow.config.json": "{}\n"} if home else {})})
        git(self.at, "remote", "add", "origin", self.REPO + ".git")
        git(self.at, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.at, "checkout", "-qb", "feat/a")
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.base / "claude"), "HOME": str(self.base),
                    "GIT_CONFIG_GLOBAL": os.devnull}
        if profile:
            skill = self.base / "claude/skills/flow-profile-acme/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(f"---\nname: flow-profile-acme\nmatch: github.com/acme/*\n---\nformat: 1\nmatch: github.com/acme/*\n"
                             f"docs: {profile}\ncommit: code only\n", encoding="utf-8")
        if home:
            self.record(next_line, more)

    def record(self, next_line, more="", branch="feat-a"):
        text = f"# {branch}\n\nBranch: {branch}\nDeliverable: a PR\nNext: {next_line}\n{more}\n## Approvals\n\n## Steps\n"
        commit(self.at, {f"dev-docs/plan/{branch}.md": text}, "record")
        self.push()

    def push(self):
        git(self.at, "update-ref", "refs/remotes/origin/feat/a", "HEAD")

    def run(self, script, *args, **given):
        p = subprocess.run([sys.executable, str(script), *map(str, args)], cwd=str(self.at), env=self.env,
                           input=json.dumps(given["data"]) if "data" in given else given.get("text"),
                           capture_output=True, text=True)
        return p.returncode, p.stdout.strip(), p.stderr.strip()


def png_rows(path):
    """(width, height, rows) of a greyscale PNG written with no filtering, checksums verified."""
    data, at, pixels, size = path.read_bytes(), 8, b"", None
    while at < len(data):
        n, kind = struct.unpack(">I4s", data[at:at + 8])
        body, crc = data[at + 8:at + 8 + n], struct.unpack(">I", data[at + 8 + n:at + 12 + n])[0]
        assert crc == zlib.crc32(kind + body), f"{kind} has a bad checksum"
        size = struct.unpack(">II", body[:8]) if kind == b"IHDR" else size
        pixels += body if kind == b"IDAT" else b""
        at += 12 + n
    raw, step = zlib.decompress(pixels), size[0] + 1
    return size[0], size[1], [raw[i + 1:i + step] for i in range(0, len(raw), step)]


class OpenItems:
    """Ship's list of open items for one branch of the repo at `at`, and the answers given to them."""

    def __init__(self, at, branch="feat/a"):
        self.triage = load(Path(__file__).resolve().parent.parent / "skills/ship/lib/manifest-triage.py")
        self.branch, slug = branch, self.triage._slug(branch)
        self.list, self.state = Path(at) / f".flow/manifest-{slug}.md", Path(at) / f".flow/ship-state-{slug}.json"

    def fresh(self):
        self.list.parent.mkdir(exist_ok=True)
        (self.list.parent / ".gitignore").write_text("*\n", encoding="utf-8")
        self.list.write_text("", encoding="utf-8")
        self.state.unlink() if self.state.exists() else None
        self.triage._write_state(self.branch, str(self.state), lambda d: None)

    def add(self, kind, needs, finding, fix=""):
        with self.list.open("a", encoding="utf-8") as f:
            f.write(self.triage.entry_line(kind, needs, self.triage.clean_text(finding), self.triage.clean_text(fix)) + "\n")

    def waive(self, kind, finding):
        said = {"fingerprint": self.triage._fingerprint(kind, finding), "kind": kind, "finding": finding}
        self.triage._write_state(self.branch, str(self.state), lambda d: d["waivers"].append(said))

    def answer(self):
        """What ship makes of the list."""
        return self.triage.classify(self.triage._load_entries(self.list), self.triage.load_state(self.branch, str(self.state), None))


def load(path):
    """Import a script by path. Many of flow's have a hyphen in the name."""
    spec = importlib.util.spec_from_file_location(Path(path).stem.replace("-", "_"), str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
