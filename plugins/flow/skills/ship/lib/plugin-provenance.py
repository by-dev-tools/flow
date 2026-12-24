#!/usr/bin/env python3
"""Report which copy of flow actually ran this pipeline.

A `/flow:*` skill invoked from the flow checkout does NOT run the working tree (FB-0107).
The measured rule, and the reason this prints four rows instead of one:

    Everything CLAUDE CODE resolves comes from the INSTALLED tree.
    Everything the BASH TOOL resolves comes from the WORKING TREE.

`CLAUDE_PLUGIN_ROOT` is unset in Bash-tool calls and set in `!`-preprocessor blocks, so one run
draws skill prose, agent prompts and `!`-block scripts from the installed tree, and fenced-block
helper scripts from the checkout. One "plugin version" line would imply the second half never ran.

Flow declares no version number, so a copy is identified by its COMMIT and compared by CONTENT.
Content, because Claude Code's marketplace clone is shallow (one commit), so its history cannot
say whether the newer commit touched the plugin: a docs-only commit moves the id and changes
nothing that runs. History is read in one place only, a flow checkout, to count how many plugin
commits the install is behind.

Two answers, deliberately not one boolean:

    report_drift      the copy that ran != this working tree  -> what the PR body reports
    update_available  the installed copy != the marketplace's -> what the updater hook acts on

A flow branch that edits the plugin always drifts, so an updater keyed on drift would update every
session and warn forever.

Reports; never gates. Exit 0 always: a traceback would fail a ship over a provenance line, and
every unreadable input becomes a row that says what could not be read. "Could not tell" is None in
the JSON and never reads as a match.

Deletion criterion (FB-0088): remove when `claude plugin update` applies without a restart AND
`CLAUDE_PLUGIN_ROOT` resolves the same way in the Bash tool and in `!`-blocks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

PROBE_LIB = "skills/ship/lib/manifest-triage.py"
CHECKOUT_PLUGIN = "plugins/flow"
# Not plugin content: Claude Code's own markers in an installed tree, and Python's caches.
NOT_CONTENT = {".in_use", ".orphaned_at", "__pycache__", ".DS_Store"}


def _clean(value: object, limit: int = 64) -> str:
    """Strip what could break out of a table cell. Registry values, directory names and exception
    text all reach a PR body verbatim: a `|` or newline forges a row (e.g. a fake "✓ same code as
    this branch") and `<!--` hides the real ones. Applied at read time so no renderer has to
    remember."""
    return re.sub(r"[|`\r\n<>]", "", str(value))[:limit]


def _git(root: Path, *args: str) -> str | None:
    """stdout, or None when git failed. None and "" are different answers."""
    try:
        out = subprocess.run(["git", "-C", str(root), *args],
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def _commit(value: object) -> str | None:
    """A commit id safe to hand to git, or None. The registry is not trusted to hold one."""
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{7,40}", value) else None


@lru_cache(maxsize=None)
def content_id(tree: Path, root: Path | None = None) -> str | None:
    """A hash of every file in a plugin tree, or None when it cannot be read in full.

    With `root`, the tree is part of that checkout and git says which files count, so an ignored
    cache in someone's working tree is not drift. Cached: the installed tree is compared twice."""
    try:
        if root is None:
            files = [p for p in tree.rglob("*") if not NOT_CONTENT.intersection(
                p.relative_to(tree).parts)]
        else:
            listed = _git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", str(tree))
            files = [root / f for f in (listed or "").split("\0") if f]
        h, seen = hashlib.sha256(), 0
        for p in sorted(files):
            if p.is_file():
                data = p.read_bytes()
                h.update(f"{p.relative_to(tree).as_posix()}\0{len(data)}\0".encode())
                h.update(data)
                seen += 1
    except (OSError, ValueError):
        return None
    return h.hexdigest() if seen else None


# ---------------------------------------------------------------- source reads
#
# Each reader returns a distinct `state`. Collapsing them into "unknown" is how a broken
# configuration reads as "nothing to report" (FB-0082).


def _load(path: Path, absent: str, malformed: str) -> tuple[dict, dict | None]:
    if not path.exists():
        return {"state": absent, "path": str(path)}, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        return {"state": malformed, "path": str(path), "error": str(exc)}, None
    if not isinstance(data, dict):
        return {"state": malformed, "path": str(path), "error": "top level is not an object"}, None
    return {}, data


# Which install Claude Code loads when several apply. The last three were measured on 2.1.355;
# `managed` first follows its settings precedence and was not.
SCOPES = ("managed", "local", "project", "user")


def entry_for(entries: list, root: Path) -> dict | None:
    """The registry entry that applies to `root`, or None when every one belongs to another project.

    The registry lists one entry per scope and project, in install order. Reading the first is how
    #193 reported flow 1.2.0 while running skills 1.2.0 does not have."""
    def applies(e: dict) -> bool:
        where = e.get("projectPath")
        if isinstance(where, str):
            return Path(where).resolve() == root.resolve()
        return e.get("scope") not in ("local", "project")

    def rank(e: dict) -> int:
        scope = e.get("scope", "user")
        return SCOPES.index(scope) if scope in SCOPES else len(SCOPES)
    return min((e for e in entries if isinstance(e, dict) and applies(e)), key=rank, default=None)


def read_installed(home: Path, root: Path) -> dict:
    """What the plugin registry records as installed now, for this checkout."""
    reg = home / ".claude" / "plugins" / "installed_plugins.json"
    bad, data = _load(reg, "registry_absent", "registry_malformed")
    if data is None:
        return bad
    plugins = data.get("plugins")
    entries = plugins.get("flow@flow") if isinstance(plugins, dict) else None
    if entries is None:
        return {"state": "plugin_absent", "path": str(reg)}
    entries = entries if isinstance(entries, list) else []
    e = entry_for(entries, root)
    if e is None and entries:
        return {"state": "other_projects_only", "path": str(reg)}
    e = e or {}
    # `version` is the short commit for a plugin that declares none, and a number for an install
    # that predates flow dropping its own. Either way the commit is the identity.
    sha = _commit(e.get("gitCommitSha")) or _commit(e.get("version"))
    version = _clean(e.get("version") or "") or (sha or "")[:12]
    if not version:
        return {"state": "no_versions", "path": str(reg)}
    ip = e.get("installPath")
    return {"state": "ok", "version": version, "git_sha": sha,
            "install_path": ip if isinstance(ip, str) else None}


def cached_versions(home: Path, installed: dict) -> list[str]:
    """Every copy of flow still on disk beside the installed one. `plugin update` leaves the old
    copy in place, so more than one means this session may be running an older one.

    Confined to `cache/<marketplace>/<plugin>/`: the path comes from the registry, and an
    unconfined scan once listed the root filesystem as plugin versions."""
    ip = installed.get("install_path")
    if not ip:
        return []
    try:
        parent = Path(ip).resolve().parent
        if parent.parent.parent != (home / ".claude" / "plugins" / "cache").resolve():
            return []
        return sorted(_clean(d.name) for d in parent.iterdir() if d.is_dir())
    except OSError:
        return []


def _ancestors() -> set[str]:
    """This process's ancestor pids. One of them is the Claude Code session."""
    pids, pid = set(), str(os.getpid())
    for _ in range(40):
        try:
            pid = subprocess.run(["ps", "-o", "ppid=", "-p", pid], capture_output=True,
                                 text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            break
        if not pid.isdigit() or pid in pids or int(pid) <= 1:
            break
        pids.add(pid)
    return pids


def read_running(home: Path, installed: dict, cached: list[str],
                 pids: set[str] | None = None) -> str | None:
    """The cached copy THIS session holds, or None when nothing pins it.

    The registry cannot answer this: an update rewrites it at once but applies on restart. Claude
    Code marks the copy a session loaded with `.in_use/<its pid>` (measured on 2.1.354, and
    undocumented), so the copy whose marker names one of our ancestors is the one that ran. If a
    future release drops the marker this returns None and the row says the reading is unpinned."""
    if not cached:
        return None
    base = Path(installed["install_path"]).resolve().parent
    pids = _ancestors() if pids is None else pids
    hits = [v for v in cached if any((base / v / ".in_use" / p).exists() for p in pids)]
    return hits[0] if len(hits) == 1 else None


def read_marketplace(home: Path) -> dict:
    """What an update would fetch, read from the local clone. The clone can itself be stale, which
    is why `plugin install` can look like a fix and change nothing."""
    root = home / ".claude" / "plugins" / "marketplaces" / "flow"
    bad, data = _load(root / ".claude-plugin" / "marketplace.json",
                      "clone_absent", "clone_malformed")
    if data is None:
        return bad
    sha = _git(root, "rev-parse", "HEAD") if (root / ".git").exists() else None
    if not _commit(sha):
        return {"state": "no_commit", "path": str(root)}
    return {"state": "ok", "version": sha[:12], "git_sha": sha, "path": str(root)}


def is_flow_checkout(root: Path) -> bool:
    """Ground truth from the repo, not an environment variable (FB-0085). Also the trust boundary:
    any other repo's plugin manifest is never read. Same marker file as every shipped call site."""
    try:
        text = (root / CHECKOUT_PLUGIN / ".claude-plugin" / "plugin.json").read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return bool(re.search(r'"name"\s*:\s*"flow"', text))


def read_branch(root: Path, ran_sha: str | None) -> dict:
    """This checkout, and how many released plugin commits the copy that ran is missing.

    Counted to the MERGE-BASE, not to HEAD: the branch's own commits are not released, so counting
    them would warn on every healthy flow PR."""
    if not is_flow_checkout(root):
        return {"state": "not_flow_checkout"}
    head = _git(root, "rev-parse", "HEAD")
    if not head:
        return {"state": "no_commit"}
    out: dict = {"state": "ok", "version": head[:12], "behind": None, "changed_files": None}
    ref = _git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "origin/main"
    base = _git(root, "merge-base", "HEAD", ref)
    if not base:
        return out
    diff = _git(root, "diff", "--name-only", base, "--", CHECKOUT_PLUGIN)
    new = _git(root, "ls-files", "-o", "--exclude-standard", "--", CHECKOUT_PLUGIN)
    if diff is not None and new is not None:
        out["changed_files"] = len(set((diff + "\n" + new).split("\n")) - {""})
    if ran_sha:
        n = _git(root, "rev-list", "--count", f"{ran_sha}..{base}", "--", CHECKOUT_PLUGIN)
        out["behind"] = int(n) if n and n.isdigit() else None
    return out


# ------------------------------------------------------------- executor arms


def resolve_libs(plugin_root: str | None, root: Path) -> dict:
    """Run the same two-arm ladder every fenced-block helper call uses, and say which arm fires.
    One probe file: a call site with no fallback is not covered by it."""
    if plugin_root and (Path(plugin_root) / PROBE_LIB).is_file():
        return {"state": "installed"}
    if (root / CHECKOUT_PLUGIN / PROBE_LIB).is_file():
        return {"state": "checkout"}
    return {"state": "unresolved"}


def _names(d: Path, suffix: str) -> set[str] | None:
    try:
        if suffix:
            return {p.name[: -len(suffix)] for p in d.iterdir() if p.name.endswith(suffix)}
        return {p.name for p in d.iterdir() if p.is_dir()}
    except OSError:
        return None


def surface_drift(tree: Path | None, reason: str | None, root: Path) -> dict:
    """Skills and agents this branch declares that the copy that ran does not have, so they could
    not be invoked at all. Compares directory listings: a surface present in both that fails to
    register is not detected here."""
    if tree is None:
        return {"state": "unknown", "reason": reason}
    if not tree.is_dir():
        return {"state": "install_path_missing", "path": str(tree)}
    if not is_flow_checkout(root):
        return {"state": "not_flow_checkout"}
    out: dict = {"state": "ok"}
    for kind, suffix in (("skills", ""), ("agents", ".md")):
        inst = _names(tree / kind, suffix)
        chk = _names(root / CHECKOUT_PLUGIN / kind, suffix)
        readable = inst is not None and chk is not None
        if not readable:
            out["state"] = "partially_unreadable"
            out.setdefault("unreadable", []).append(kind)
        out[f"{kind}_missing_from_installed"] = sorted(chk - inst) if readable else []
    return out


def _is_rule_skill(name: str) -> bool:
    """A rule-skill is loaded by the model's judgment, not invoked by name, so its absence means
    something different. One roster, in `lib/rule_skills.py`. If that cannot be loaded, call
    everything a command: the milder wording beats losing all four rows to a labelling helper."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "flow_rule_skills", Path(__file__).resolve().parents[3] / "lib" / "rule_skills.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.is_rule_skill(name)
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------- assembly


def _differ(a: str | None, b: str | None) -> bool | None:
    return None if a is None or b is None else a != b


def collect(home: Path, root: Path, plugin_root: str | None) -> dict:
    installed = read_installed(home, root)
    marketplace = read_marketplace(home)
    cached = cached_versions(home, installed)
    running = read_running(home, installed, cached)

    ip = installed.get("install_path")
    inst_tree = Path(ip) if ip else None
    ran = {k: installed.get(k) for k in ("version", "git_sha")}
    ran_tree, source = inst_tree, "registry" if ran["version"] else None
    if running:
        source = "session"
        if inst_tree and running != inst_tree.name:
            # A versionless copy's directory IS its short commit. An older, numbered copy has no
            # commit we can recover, and says so rather than borrowing the registry's.
            ran = {"version": running, "git_sha": _commit(running)}
            ran_tree = inst_tree.parent / running

    # Three-valued: "no restart is pending" and "nothing here could tell" are different claims.
    if source == "session":
        restart_pending = ran_tree != inst_tree
    else:
        restart_pending = None if len(cached) > 1 else False

    branch = read_branch(root, ran["git_sha"])
    mkt_tree = Path(marketplace["path"]) / CHECKOUT_PLUGIN if marketplace["state"] == "ok" else None
    inst_id = content_id(inst_tree) if inst_tree else None
    ran_id = content_id(ran_tree) if ran_tree else None
    same_commit = installed.get("git_sha") and installed.get("git_sha") == marketplace.get("git_sha")
    return {
        "installed": installed,
        "ran_version": ran["version"],
        "ran_sha": ran["git_sha"],
        "ran_version_source": source,
        "restart_pending": restart_pending,
        "marketplace_head": marketplace,
        "branch": branch,
        "libs": resolve_libs(plugin_root, root),
        "surface_drift": surface_drift(ran_tree, installed.get("state"), root),
        "report_drift": (_differ(ran_id, content_id(root / CHECKOUT_PLUGIN, root))
                         if branch["state"] != "not_flow_checkout" else None),
        "update_available": (False if same_commit else
                             _differ(inst_id, content_id(mkt_tree) if mkt_tree else None)),
    }


# -------------------------------------------------------------------- render
#
# Every row states its affirmative as well as its warning. A warning alone passes when the row has
# been deleted (FB-0010).

# Plain language per state: these render into a PR body a non-engineer reads (FB-0075).
_REASON = {
    "registry_absent": "Claude Code has no plugin registry on this machine",
    "registry_malformed": "the plugin registry file is corrupt",
    "plugin_absent": "the registry exists but flow is not installed in it",
    "other_projects_only": ("flow is installed on this machine only for other folders, so which copy ran is not "
                            "verified. `claude plugin install flow@flow` installs it for this one"),
    "no_versions": "flow is listed in the registry but records no commit or version",
    "clone_absent": "flow's marketplace has never been downloaded here",
    "clone_malformed": "the downloaded marketplace file is corrupt",
    "no_commit": "the copy on disk has no readable git commit",
}


def _why(state: str | None) -> str:
    return _REASON.get(state or "", f"an unrecognised problem ({_clean(state)})")


L_INSTALLED = "Flow version that ran this pipeline"
L_MARKET = "Latest released version available to this machine"
L_LIBS = "Helper scripts — which copy ran"
L_PRE = "Scripts Claude Code ran for itself"
ROW_LABELS = (L_INSTALLED, L_MARKET, L_LIBS, L_PRE)
L_SURFACES = "New skills + agents — were they available"

REMEDY = (
    "> To re-run these gates against current code: "
    "`claude plugin marketplace update flow && claude plugin update flow@flow`, "
    "restart Claude Code, then re-run `/flow:ship`. "
)
NO_GATE = "**Nothing here blocks this merge** — these rows report, they do not gate."
# Only flow's own repo has the check.
GATE = "**CI blocks this PR only if** the copy that ran is too old or not verified (`dev-docs/check-flow-drift.py`)."

UNPINNED = (
    "> **Note on the version that ran.** It is read from the plugin registry, which "
    "`claude plugin update` rewrites at once even though the update applies on **restart**, and an "
    "older copy is still on this machine. If flow was updated during this session, the older copy "
    "is what ran."
)


def _row(label: str, value: str, note: str) -> str:
    return f"| {label} | {value} | {note} |"


def _label(version: str, sha: str | None) -> str:
    """An install from before flow dropped its version records a number; name its commit too."""
    return version if not sha or sha.startswith(version) else f"{version} ({sha[:12]})"


def _files(n: int) -> str:
    return f"{n} flow file{'' if n == 1 else 's'}"


def _stale(d: dict) -> bool:
    """Is the copy that ran missing RELEASED plugin commits? Drift alone is the normal state of a
    flow branch, and a warning that is always on stops being read. An uncountable gap on a drifted
    run counts as stale: unknown must not render as fine."""
    return d["report_drift"] is not False and d["branch"]["state"] == "ok" \
        and d["branch"].get("behind") != 0


def _ran_note(d: dict) -> str:
    br, behind = d["branch"], d["branch"].get("behind")
    # The tick is a claim about what RAN, so an unpinned reading cannot earn it.
    ok = "ℹ️" if d["restart_pending"] is None else "✓"
    if br["state"] == "not_flow_checkout":
        note = f"{ok} installed and running."
    elif d["report_drift"] is False:
        note = f"{ok} same code as this branch."
    elif br["state"] != "ok" or d["report_drift"] is None:
        why = _why(br["state"]) if br["state"] != "ok" else "the copy that ran could not be read"
        note = f"⚠️ cannot compare with this branch — {why}."
    elif behind is None:
        note = ("⚠️ NOT this branch, and how far behind is UNKNOWN: the commit that ran is not in "
                "this checkout's history.")
    elif behind:
        note = (f"⚠️ NOT this branch: {behind} released plugin commit{'' if behind == 1 else 's'} "
                "behind, so older skill instructions and reviewers ran here. Updating applies on "
                "restart, so only a new session can fix this.")
    elif br.get("changed_files"):
        note = (f"ℹ️ expected — current with every release, but this branch changes "
                f"{_files(br['changed_files'])} and those changes did not run here.")
    else:
        note = "ℹ️ the installed copy is newer than the point this branch started from."
    if d["restart_pending"]:
        note += (f" **An update to {d['installed'].get('version')} is installed but NOT applied** "
                 "— it takes effect on restart.")
    elif d["restart_pending"] is None:
        note += " Read from the registry (see note)."
    return note


def render_rows(d: dict) -> list[str]:
    inst, mkt, libs = d["installed"], d["marketplace_head"], d["libs"]
    stale = _stale(d)
    rows = []

    if d["ran_version"]:
        rows.append(_row(L_INSTALLED, _label(d["ran_version"], d["ran_sha"]), _ran_note(d)))
    else:
        rows.append(_row(L_INSTALLED, "UNKNOWN",
                         f"⚠️ could not be read: {_why(inst.get('state'))}. Do not assume this run "
                         "was current; check `claude plugin list`."))

    if mkt["state"] != "ok":
        rows.append(_row(L_MARKET, "UNKNOWN", f"⚠️ could not be read: {_why(mkt['state'])}."))
    else:
        if d["update_available"] is None:
            note = "⚠️ cannot compare — the installed copy could not be read."
        elif d["update_available"]:
            note = "⚠️ differs from the installed copy — an update is available."
        elif stale:
            note = ("⚠️ nothing newer has been downloaded, yet the install is behind this branch — "
                    "refresh the marketplace before concluding it is current.")
        else:
            note = "✓ current — nothing newer to fetch"
            if _commit(d["ran_sha"]) and not d["restart_pending"] \
                    and d["ran_sha"][:12] != mkt["version"]:
                note += ". The commits differ, but flow's files are the same"
        rows.append(_row(L_MARKET, mkt["version"], note))

    installed = inst["state"] == "ok"
    if libs["state"] == "installed":
        rows.append(_row(L_LIBS, "the installed copy", "✓ same copy as the skill instructions"))
    elif libs["state"] == "checkout":
        rows.append(_row(L_LIBS, "your working tree",
                         "⚠️ TWO VERSIONS IN ONE RUN: these ran from your working tree while the "
                         "skill instructions above came from the older installed copy."
                         if installed and stale else "✓ ran from your working tree"))
    else:
        rows.append(_row(L_LIBS, "NOT FOUND",
                         "⚠️ the helper script this check looks for was in neither the installed "
                         "copy nor this checkout, so helper calls in this run may not have "
                         "resolved."))

    # `!`-blocks are expanded by Claude Code, so they always come from the installed copy.
    if installed:
        rows.append(_row(L_PRE, "the installed copy",
                         "⚠️ these came from the older installed copy, so any such script this "
                         "branch changed would not have run here."
                         if stale else "✓ same copy as the skill instructions"))
    else:
        rows.append(_row(L_PRE, "UNKNOWN",
                         f"⚠️ could not be determined: {_why(inst['state'])}."))

    sd = d["surface_drift"]
    if sd["state"] not in ("ok", "not_flow_checkout"):
        # "Could not check" must not look like "all of them were available".
        why = {
            "unknown": "the registry records no install location",
            "install_path_missing": "the recorded install location does not exist",
            "partially_unreadable": "a skills/agents directory could not be read "
                                    f"({', '.join(sd.get('unreadable') or [])})",
        }[sd["state"]]
        rows.append(_row(L_SURFACES, "UNKNOWN",
                         f"⚠️ could not be checked: {why}. This is NOT the same as 'all of this "
                         "branch's skills and agents were available'."))
    return rows


def render_block(d: dict) -> str:
    """The surfaces this branch adds that took no part in the run, split by how each kind fails.
    Names every one: a truncated list would be a quieter version of the failure it reports."""
    sd = d["surface_drift"]
    skills = [_clean(s) for s in sd.get("skills_missing_from_installed") or []]
    agents = [_clean(a) for a in sd.get("agents_missing_from_installed") or []]
    rules = [s for s in skills if _is_rule_skill(s)]
    commands = [s for s in skills if s not in rules]
    if sd["state"] != "ok" or not (skills or agents):
        return ""

    def bullet(names: list[str], lead: str, tail: str) -> list[str]:
        return [f"- **{lead}** " + ", ".join(f"`{n}`" for n in names) + f". {tail}"] if names else []

    return "\n".join([
        "<!-- flow:provenance -->",
        f"**⚠️ Surfaces this branch declares that were ABSENT from {d['ran_version']}, so they "
        "took no part in this run:**", "",
        *bullet(rules, "Rule-skills that did NOT load — this run was not governed by them.",
                "Nothing types their names -- the model loads them by judgment from their "
                "descriptions -- so nothing reports their absence: the rules simply were not "
                "applied."),
        *bullet(commands, "Skills that were not invocable.",
                "The runtime has no tool for them, so a model asked to run one would wrongly "
                "conclude it does not exist."),
        *bullet(agents, "Agents that were not spawnable.",
                "A reviewer lens or helper this branch adds could not have run."),
        "", "<!-- /flow:provenance -->"])


def render(d: dict) -> str:
    rows = render_rows(d)
    parts = ["\n".join(rows)]
    if d["ran_version"] and d["restart_pending"] is None:
        parts.append(UNPINNED)
    if any("⚠️" in r for r in rows):
        parts.append(REMEDY + (NO_GATE if d["branch"]["state"] == "not_flow_checkout" else GATE))
    parts.append(render_block(d))
    return "\n\n".join(p for p in parts if p)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Report which copy of flow ran this pipeline.")
    r = ap.add_subparsers(dest="cmd", required=True).add_parser(
        "report", help="Flow-run table rows, or --json")
    r.add_argument("--json", action="store_true", help="machine-readable provenance")
    r.add_argument("--home", default=None, help="override $HOME")
    r.add_argument("--root", default=None, help="override the repo root (default: git toplevel)")
    a = ap.parse_args(argv)

    home = Path(a.home) if a.home else Path(os.environ.get("HOME", "~")).expanduser()
    root = Path(a.root or _git(Path.cwd(), "rev-parse", "--show-toplevel") or Path.cwd())
    data = collect(home, root, os.environ.get("CLAUDE_PLUGIN_ROOT") or None)
    print(json.dumps(data, indent=2, sort_keys=True) if a.json else render(data))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"| Flow — provenance | UNKNOWN | ⚠️ the provenance reporter itself failed "
              f"({_clean(type(exc).__name__, 40)}: {_clean(exc, 160)}). Treat this run's flow "
              "version as UNKNOWN. |")
        sys.exit(0)
