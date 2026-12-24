#!/usr/bin/env python3
"""Extract preprocessed session context for the auditor subagent.

Invoked from a SKILL.md via:
    !`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/extract_session.py --mode plan`
    !`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/extract_session.py --mode completion`
    (NOT from a SKILL.md with a substituted argument -- see --plan-file-from below and
     docs/workflow.md S "Skill arguments: the prose rule". No shipped skill spells this
     form any more; it is shown because a human may still run it by hand.)
    python3 ${CLAUDE_PLUGIN_ROOT}/scripts/extract_session.py --mode plan --plan-file <path>

`--plan-file` (plan mode only) reviews an explicit plan DOCUMENT (e.g. a queued
plan under a consumer's plans directory) instead of extracting the most recent
plan from the session transcript; session context then becomes best-effort.

`--plan-file-from PATH` is the same thing for callers whose path came from a
slash-command argument. `$ARGUMENTS` is substituted textually into a skill body
before any shell parses it, so a caller that interpolates it into a command is
executing it, not passing it (FB-0116). Such a caller writes the bytes out-of-band
with a Write tool and hands this flag a FIXED literal path; the untrusted text then
travels file -> open() -> str and never occupies a shell word. This is FB-0108's
`--finding-file` channel applied to a second sink.

`--plan-file` is NOT removed. The reason is narrower than it first looks, and two
tempting versions of it are wrong -- stated here because the wrong version, taken
as a house rule, is how the next `--plan-file "$ARGUMENTS"` gets written.

The real reason: FB-0108 rule 1 asks whether the next author can reintroduce the
hazard without noticing, and the hazard's sink is **shell composition**, not this
parameter. `--finding` had no safe spelling -- free text inside a model-composed
command line is unsafe on every route -- so there the parameter WAS the door. This
flag has a safe spelling with live users: every eval call site passes it through
`subprocess.run([...])`, a list, with no shell and no substitution. Removing it
would close a door in a different wall from the one that was used.

Two things this is NOT an argument for:
  * NOT "a path is safer than free text". It is not. The `--plan-file-from` guards
    twelve lines below exist precisely because the value can hold anything, and the
    asymmetry runs the wrong way: the content validation lives on the safe channel
    while the argv channel stays ungated.
  * NOT "removing it would mutilate a correctly-used interface". After the FB-0116
    conversion there are **zero** shipped-skill call sites; the remaining consumers
    are this repo's own eval harnesses and a human running the script by hand.

Residual, stated rather than implied: the lint that closes the real hazard
(`evals/run_arg_safety_evals.py`) has authority only over skills in THIS repo's
glob. A consumer who writes their own argument-taking skill and interpolates a
placeholder into a shell block is protected by `/flow:doctor`'s install-time check
(which scans the project's own `.claude/skills/` too), not by flow's CI.

stdout is substituted into the SKILL.md body before dispatch to the
auditor subagent. Output must be plain-text labeled sections matching the
contract documented in the build handoff.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bounding_logic import Turn, find_bounding_message


TOOL_CALL_CAP = 50

# Reference-doc support (plan-critic). Opt-in via --reference-paths /
# --reference-glob; existing audit-plan / audit-completion flows are unaffected.
REFERENCE_DOC_CHAR_CAP = 12000
DEFAULT_REFERENCE_SKIP_NAMES = {
    # decision log and work trackers, not sources of truth for new plans
    "history.md",
    "plan.md",
    "roadmap.md",
}

# FB-0102: the skip above is BY FILENAME, which is a prohibition satisfiable by
# deletion. Once history.md is fragmented into a `history/` directory the
# "history.md" entry matches nothing -- it silently stops protecting anything while
# still looking like a guard -- and any widening of `referenceGlob` would flood the
# reference set with ~106 history fragments. Skip by DIRECTORY too, so the guard
# survives the file becoming a directory.
DEFAULT_REFERENCE_SKIP_DIRS = {"history", "handoffs", "research"}

ARTIFACT_EXTENSIONS = (
    "md", "py", "ts", "tsx", "js", "jsx", "swift", "go", "rs",
    "json", "yaml", "yml", "toml", "css", "scss", "html",
    "sh", "bash", "zsh", "rb", "java", "kt", "c", "cc", "cpp", "h", "hpp",
    "sql", "txt",
)
ARTIFACT_PATTERN = re.compile(
    r"(?<![\w/])([\w./\-]*[\w\-]+\.(?:" + "|".join(ARTIFACT_EXTENSIONS) + r"))(?![\w])"
)

PLAN_HINTS = (
    "## plan",
    "# plan",
    "**plan**",
    "plan:",
    "here's the plan",
    "here is the plan",
    "proposed plan",
)
NUMBERED_STEP_RE = re.compile(r"(?m)^\s*\d+\.\s+\S")

COMPLETION_WORD_RE = re.compile(
    r"(?<![.\w])(fixed|done|implemented|completed|shipped|ready|complete)(?![.\w])",
    re.IGNORECASE,
)
COMPLETION_PHRASES = ("all set", "working now", "should now work", "now works")


# ---------------------------------------------------------------- session io


def slugify_cwd(cwd: str) -> str:
    """Encode a working-directory path the way Claude Code names its
    ``~/.claude/projects/<dir>`` transcript directory.

    Claude Code replaces *every* character that is not ASCII-alphanumeric with
    ``-`` -- so ``/``, ``.``, ``_`` and spaces all become ``-`` -- preserves
    existing hyphens, and does NOT collapse consecutive separators. The leading
    ``-`` (from the leading ``/``) is stripped here and re-added by the caller.

    This previously replaced only ``/``, which silently mismatched for any path
    containing a ``.`` (e.g. ``.../.claude/worktrees/...``: CC writes
    ``...flow--claude-worktrees...`` but this produced ``...flow-.claude-...``).
    The reviewers then reported "session file not found" from every worktree /
    dotted-path session and ran context-starved. See history 2026-06-02.
    """
    return re.sub(r"[^0-9A-Za-z]", "-", cwd).lstrip("-")


_SESSION_ID_RE = re.compile(r"[A-Za-z0-9_-]+")


def _find_session_by_id(session_id: str) -> Path | None:
    """Locate a transcript by exact Claude Code session id, independent of cwd
    encoding. Returns the file only when exactly one match exists (0 or >1 ->
    None, so the caller falls back to cwd-slug resolution rather than guessing).

    `session_id` is interpolated into a filesystem glob, so it is validated to a
    plain id token first: anything containing a path separator or glob
    metacharacter (`/`, `.`, `*`, `?`, `[`, ...) is rejected -> None. This keeps
    a malformed or tampered CLAUDE_CODE_SESSION_ID from wildcard-matching or
    traversing to other transcripts (defense-in-depth, mirroring the cwd
    constraint in gather_reference_docs). Genuine session ids are UUIDs, which
    pass cleanly."""
    if not _SESSION_ID_RE.fullmatch(session_id):
        return None
    projects = Path.home() / ".claude" / "projects"
    if not projects.is_dir():
        return None
    matches = [p for p in projects.glob(f"*/{session_id}.jsonl") if p.is_file()]
    return matches[0] if len(matches) == 1 else None


def find_session_file(explicit: str | None = None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        return p if p.is_file() else None
    # Primary: exact match via the session id Claude Code exports to the
    # subprocesses it spawns (including a SKILL.md `!`...`` substitution).
    # cwd-independent, so it is immune to the worktree / dotted-path encoding
    # mismatch the slug fallback below also now handles. Best-effort: if the
    # var is absent or doesn't resolve to exactly one file, fall through.
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if session_id:
        by_id = _find_session_by_id(session_id)
        if by_id is not None:
            return by_id
    # Fallback: reconstruct the project dir name from cwd using CC's encoding.
    cwd = os.getcwd()
    slug = slugify_cwd(cwd)
    projects_dir = Path.home() / ".claude" / "projects" / f"-{slug}"
    if not projects_dir.is_dir():
        return None
    candidates = sorted(
        projects_dir.glob("*.jsonl"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def load_session(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


# ---------------------------------------------------------------- normalize


def _content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                out.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                out.append(f"[tool_use {block.get('name', '?')}]")
            elif block.get("type") == "tool_result":
                inner = block.get("content", "")
                if isinstance(inner, list):
                    for sub in inner:
                        if isinstance(sub, dict) and sub.get("type") == "text":
                            out.append(sub.get("text", ""))
                elif isinstance(inner, str):
                    out.append(inner)
        return "\n".join(out)
    return ""


def normalize_turns(records: list[dict]) -> list[Turn]:
    """Reduce raw session records to ordered (role, content) turns.

    Skips meta records (summary, sidechain notes, etc.) and tool_result-only
    user records — only user *messages* count for bounding."""
    turns = []
    for r in records:
        rtype = r.get("type")
        if rtype not in ("user", "assistant"):
            continue
        if r.get("isSidechain"):
            continue
        msg = r.get("message") or {}
        role = msg.get("role") or rtype
        content = _content_to_text(msg.get("content"))
        if rtype == "user":
            inner = msg.get("content")
            if isinstance(inner, list) and all(
                isinstance(b, dict) and b.get("type") == "tool_result"
                for b in inner
            ):
                continue
        turns.append(Turn(role=role, content=content))
    return turns


# ---------------------------------------------------------------- harvest window
#
# ADDITIVE (FB-0059): the lesson-harvest loop (harvest_lesson.py, ship Step 4c)
# needs the whole DIALOGUE since the last harvest, not the single most-recent
# request window the auditor/critic modes use. These helpers are import-only —
# they do NOT touch find_bounding_message, the --mode plan|completion CLI, or
# any existing reviewer path (those stay byte-identical). Dialogue-only (tool
# I/O bodies dropped) is deliberate: lessons live in human↔agent text, and it
# is the main cost lever that keeps Step 4c cheap.


def harvest_dialogue(records: list[dict], start_record_idx: int = 0) -> list[Turn]:
    """Dialogue turns (role, text) from start_record_idx forward, tool output
    bodies excluded. Reuses normalize_turns so the skip rules (sidechain,
    tool_result-only user records) stay consistent with the reviewer path."""
    if start_record_idx < 0:
        start_record_idx = 0
    return normalize_turns(records[start_record_idx:])


def render_harvest_window(turns: list[Turn]) -> str:
    """Compact human↔agent transcript for the harvest analyzer / prescan."""
    lines = []
    for t in turns:
        text = (t.content or "").strip()
        if not text:
            continue
        lines.append(f"{t.role.upper()}: {text}")
    return "\n\n".join(lines)


# ---------------------------------------------------------------- tool calls


def extract_tool_calls(records: list[dict], start_record_idx: int) -> list[dict]:
    """Walk records from start_record_idx forward, return tool_use entries paired
    with their tool_result text (best effort by tool_use_id)."""
    results_by_id: dict[str, str] = {}
    tool_uses: list[dict] = []
    for r in records[start_record_idx:]:
        if r.get("isSidechain"):
            continue
        msg = r.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                tool_uses.append({
                    "id": block.get("id", ""),
                    "name": block.get("name", "?"),
                    "input": block.get("input", {}),
                })
            elif block.get("type") == "tool_result":
                tid = block.get("tool_use_id", "")
                inner = block.get("content", "")
                text = ""
                if isinstance(inner, list):
                    for sub in inner:
                        if isinstance(sub, dict) and sub.get("type") == "text":
                            text += sub.get("text", "")
                elif isinstance(inner, str):
                    text = inner
                results_by_id[tid] = text
    for tu in tool_uses:
        tu["result"] = results_by_id.get(tu["id"], "")
    return tool_uses


def _summarize_input(name: str, inp: dict) -> str:
    if not isinstance(inp, dict):
        return ""
    keys_priority = ("file_path", "path", "pattern", "command", "url", "query")
    for k in keys_priority:
        if k in inp:
            v = str(inp[k])
            return f"{k}={v[:120]}"
    if inp:
        first_k = next(iter(inp))
        v = str(inp[first_k])
        return f"{first_k}={v[:120]}"
    return ""


def _summarize_result(text: str) -> str:
    if not text:
        return "(no result captured)"
    snippet = text.strip().splitlines()[0] if text.strip() else ""
    snippet = snippet[:160]
    line_count = text.count("\n") + 1
    if line_count > 1:
        return f"{snippet} (+{line_count - 1} more lines)"
    return snippet


def render_tool_call_history(tool_calls: list[dict]) -> str:
    if not tool_calls:
        return "- (no tool calls in window)"
    truncated_note = ""
    if len(tool_calls) > TOOL_CALL_CAP:
        omitted = len(tool_calls) - TOOL_CALL_CAP
        tool_calls = tool_calls[-TOOL_CALL_CAP:]
        truncated_note = f"\n(truncated, {omitted} more calls omitted)"
    lines = []
    for tc in tool_calls:
        args = _summarize_input(tc["name"], tc.get("input", {}))
        result = _summarize_result(tc.get("result", ""))
        head = f"- [{tc['name']}]"
        if args:
            head += f" {args}"
        lines.append(f"{head} -> {result}")
    return "\n".join(lines) + truncated_note


# ---------------------------------------------------------------- artifacts


def find_referenced_artifacts(text: str) -> list[str]:
    found = []
    seen = set()
    for m in ARTIFACT_PATTERN.finditer(text or ""):
        path = m.group(1)
        if path in seen:
            continue
        seen.add(path)
        found.append(path)
    return found


def artifact_was_read(path: str, tool_calls: list[dict]) -> bool:
    for tc in tool_calls:
        name = tc.get("name", "")
        inp = tc.get("input", {}) or {}
        if name in ("Read", "NotebookRead"):
            target = inp.get("file_path") or inp.get("notebook_path") or ""
            if target and (target.endswith(path) or path in target):
                return True
        elif name == "Grep":
            grep_path = inp.get("path", "")
            if grep_path and (grep_path.endswith(path) or path in grep_path):
                return True
        elif name in ("Bash",):
            cmd = inp.get("command", "")
            if path in cmd and any(t in cmd for t in ("cat ", "less ", "head ", "tail ", "open ")):
                return True
    return False


def render_artifacts(paths: list[str], tool_calls: list[dict]) -> str:
    if not paths:
        return "- (none detected)"
    lines = []
    for p in paths:
        status = "READ" if artifact_was_read(p, tool_calls) else "UNREAD"
        lines.append(f"- {p} - {status}")
    return "\n".join(lines)


# ---------------------------------------------------------------- references


def gather_reference_docs(
    paths: list[str],
    globs: list[str],
    skip_names: set[str],
    allow_external_paths: bool = False,
    skip_dirs: set[str] | None = None,
) -> list[tuple[str, str]]:
    """Return ordered (display_path, contents) tuples for reference docs.

    Resolution is relative to CWD. Missing files are silently skipped (same
    grace as session loading). Files whose basename is in skip_names are
    excluded. Each doc is truncated to REFERENCE_DOC_CHAR_CAP with a marker.
    Duplicate paths (same resolved location) are de-duplicated, preserving the
    first occurrence.

    Security: by default, resolved paths MUST be under CWD. This prevents an
    attacker who could influence the caller (e.g., a malicious skill recipe
    forwarding user-controlled --reference-paths) from exfiltrating arbitrary
    host files (e.g., ~/.ssh/config) into the reviewer subagent's context.
    Glob patterns from caller config are also constrained — they expand only
    against CWD. To opt-out (e.g., for cross-repo eval harnesses that
    deliberately load fixtures outside the working tree), pass
    allow_external_paths=True; the caller must explicitly own that trust
    boundary. Out-of-cwd paths fail loudly with a stderr message, not
    silently.
    """
    if skip_dirs is None:
        skip_dirs = DEFAULT_REFERENCE_SKIP_DIRS
    cwd = Path.cwd().resolve()
    candidates: list[Path] = []
    for p in paths:
        candidates.append((cwd / p) if not Path(p).is_absolute() else Path(p))
    for g in globs:
        # cwd.glob() raises NotImplementedError on absolute glob patterns
        # (Path.glob requires relative patterns). Warn loudly + skip rather
        # than crash the preprocessor for a misconfigured flow.config.json.
        try:
            candidates.extend(sorted(cwd.glob(g)))
        except (NotImplementedError, ValueError) as e:
            sys.stderr.write(
                f"extract_session: ⚠️ skipping invalid reference glob {g!r}: {e}\n"
                f"  Globs must be relative (e.g., 'core-docs/*.md'). "
                f"For specific external paths use --reference-paths --allow-external-paths.\n"
            )
            continue

    seen: set[Path] = set()
    docs: list[tuple[str, str]] = []
    for raw in candidates:
        try:
            resolved = raw.resolve()
        except (OSError, RuntimeError):
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        # cwd-constraint: reject paths outside cwd unless explicitly allowed.
        rel = None
        try:
            rel = resolved.relative_to(cwd)
        except ValueError:
            pass
        if not allow_external_paths:
            if rel is None:
                sys.stderr.write(
                    f"extract_session: rejecting reference path outside cwd: {resolved}\n"
                    f"  cwd={cwd}\n"
                    f"  pass --allow-external-paths if this is intentional.\n"
                )
                continue
        if resolved.name in skip_names:
            continue
        # Directory-level skip (FB-0102). The name-based skip above stops
        # protecting anything the moment a skipped doc becomes a directory of
        # fragments, and `history/2026-*.md` would otherwise flood the reference
        # set. Checked against the path's parts relative to cwd, so a top-level
        # `research/` is skipped without also skipping a `docs/x/research-notes.md`.
        rel_parts = rel.parent.parts if rel is not None else ()
        if any(part in skip_dirs for part in rel_parts):
            continue
        if not resolved.is_file():
            continue
        try:
            text = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        display = str(rel) if rel is not None else str(resolved)
        if len(text) > REFERENCE_DOC_CHAR_CAP:
            original = len(text)
            text = (
                text[:REFERENCE_DOC_CHAR_CAP]
                + f"\n\n... (truncated; original {original} chars)"
            )
        docs.append((display, text))
    return docs


def render_reference_section(
    docs: list[tuple[str, str]],
    requested: list[str] | None = None,
) -> str:
    """Render the reference-doc block, or a LOUD warning when nothing resolved.

    SAFETY (FB-0082): this used to `return ""` when zero docs resolved, so a
    misconfigured `referenceGlob` produced a context with NO reference section at
    all -- indistinguishable from "this project has no rules to violate". The
    plan-critic then ran without the documents it is required to cite, and reported
    a clean-looking critique it had no basis for. Found by dogfooding: flow's OWN
    flow.config.json lacked `referenceGlob`, so the default `core-docs/*.md` matched
    nothing (flow keeps its docs in `dev-docs/`) and every critique in that session
    silently ran document-blind.

    An empty resolution is a CONFIGURATION FAILURE, not an empty set. Say so --
    `CLAUDE.md`: "Never silently no-op on a missing slot: print a loud warning."
    """
    if not docs:
        if not requested:
            return ""
        pats = ", ".join(f"`{r}`" for r in requested)
        return (
            "## Reference documents\n"
            "\n"
            f"WARNING: reference-document loading resolved **zero** documents from {pats}.\n"
            "\n"
            "This is a configuration failure, **not** evidence that the project has no rules.\n"
            "Do NOT treat the absence of this section's content as \"nothing to violate\": you\n"
            "are running document-blind, so you cannot raise a **Spec violation** finding at all\n"
            "(that category requires quoting a rule with its source path). Say so explicitly in\n"
            "your output rather than returning a clean verdict you have no basis for.\n"
            "\n"
            "Likely cause: `flow.config.json.referenceGlob` is unset or wrong for this repo. The\n"
            "default is `core-docs/*.md`; projects that keep reference docs elsewhere (e.g.\n"
            "`dev-docs/*.md`) must set the slot explicitly.\n"
        )
    parts = [
        "## Reference documents",
        "",
        "Sources of truth for plan critique. Quote rules from here with the "
        "source path when flagging spec violations.",
        "",
    ]
    for display, text in docs:
        parts.append(f"### {display}")
        parts.append("")
        parts.append(text.rstrip())
        parts.append("")
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------- plan file


def load_plan_file(
    plan_file: str, allow_external_paths: bool = False, base: Path | None = None
) -> tuple[str, str]:
    """Resolve and read an explicit plan document for --plan-file mode.

    Path safety mirrors gather_reference_docs exactly (same trust boundary: a
    skill argument is caller-influenced input): the resolved path MUST be under
    CWD (or `base`) unless allow_external_paths is set. Unlike reference docs — optional
    context, where a bad path is skip-and-continue — the plan file is the
    review SUBJECT, so every failure here is a loud stderr error + nonzero
    exit, never a silent skip or an empty render.

    Returns (display_path, text).
    """
    cwd = (base or Path.cwd()).resolve()
    raw = Path(plan_file).expanduser()
    candidate = raw if raw.is_absolute() else (cwd / raw)
    try:
        resolved = candidate.resolve()
    except (OSError, RuntimeError, ValueError) as e:  # ValueError: embedded NUL byte
        sys.stderr.write(
            f"extract_session: ⚠️ cannot resolve --plan-file {plan_file!r}: {e}\n"
        )
        raise SystemExit(1)
    if not allow_external_paths:
        try:
            resolved.relative_to(cwd)
        except ValueError:
            sys.stderr.write(
                f"extract_session: ⚠️ rejecting --plan-file outside cwd: {resolved}\n"
                f"  cwd={cwd}\n"
                f"  pass --allow-external-paths if this is intentional.\n"
            )
            raise SystemExit(1)
    if not resolved.is_file():
        sys.stderr.write(f"extract_session: ⚠️ --plan-file not found: {resolved}\n")
        raise SystemExit(1)
    try:
        text = resolved.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        sys.stderr.write(
            f"extract_session: ⚠️ could not read --plan-file {resolved}: {e}\n"
        )
        raise SystemExit(1)
    if not text.strip():
        sys.stderr.write(f"extract_session: ⚠️ --plan-file is empty: {resolved}\n")
        raise SystemExit(1)
    try:
        display = str(resolved.relative_to(cwd))
    except ValueError:
        display = str(resolved)
    return display, text


def own_record() -> tuple[str, Path] | None:
    """This branch's feature record and the folder it must stay in, or None when there is no record.

    A plan review with no document named reads this first, so every reviewer reads the same plan.
    The caller's folder may not be the repo (forked skills start in the session's folder).
    """
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    except OSError:                     # no git here, so no branch and no record
        return None
    top = Path(top or os.environ.get("CLAUDE_PROJECT_DIR") or ".").resolve()
    script = Path(__file__).resolve().parent.parent / "skills/flow/lib/record.py"
    p = subprocess.run([sys.executable, str(script), "path", "--existing"], cwd=top, capture_output=True, text=True)
    sys.stderr.write(p.stderr)
    if not p.stdout.strip():
        return None
    # A profile may keep records outside the repo. That folder is the person's own, so it is the boundary there.
    record = top / p.stdout.strip()
    return str(record), top if top in record.parents else record.parent


NO_SESSION_NOTE = (
    "⚠️ No session transcript was found for this working directory. This is a "
    "standalone plan-document review: the plan file (and any reference documents "
    "above) are the only evidence available. Session-dependent sections — user "
    "request, tool-call history, artifact read-status — are unavailable; their "
    "absence is a property of the invocation, not a finding."
)


# ---------------------------------------------------------------- mode detect


def looks_like_plan(text: str) -> bool:
    if not text:
        return False
    low = text.lower()
    if any(h in low for h in PLAN_HINTS):
        return True
    matches = NUMBERED_STEP_RE.findall(text)
    return len(matches) >= 3


def looks_like_completion(text: str) -> bool:
    if not text:
        return False
    if COMPLETION_WORD_RE.search(text):
        return True
    low = text.lower()
    return any(p in low for p in COMPLETION_PHRASES)


def followed_by_change_tools(records: list[dict], turn_record_idx: int) -> bool:
    """Whether mutation tools (Edit/Write/NotebookEdit) appear in the window
    leading up to and including this assistant turn record."""
    window_start = max(0, turn_record_idx - 50)
    for r in records[window_start:turn_record_idx + 1]:
        msg = r.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                if block.get("name") in ("Edit", "Write", "NotebookEdit", "MultiEdit"):
                    return True
    return False


# ---------------------------------------------------------------- output


def emit_cannot_audit(reason: str) -> str:
    return (
        "Audit could not be performed.\n"
        f"Reason: {reason}\n"
    )


def render_plan_context(plan_text: str, user_request: str,
                        tool_calls: list[dict], artifact_paths: list[str]) -> str:
    return (
        "## Plan\n"
        f"{plan_text.strip()}\n\n"
        "## User request\n"
        f"{user_request.strip()}\n\n"
        "## Tool call history\n"
        f"{render_tool_call_history(tool_calls)}\n\n"
        "## Referenced artifacts\n"
        f"{render_artifacts(artifact_paths, tool_calls)}\n"
    )


def render_plan_file_context(
    display_path: str,
    plan_text: str,
    user_request: str,
    tool_calls: list[dict],
    artifact_paths: list[str],
    session_note: str | None,
) -> str:
    """Rendered context when the plan comes from --plan-file.

    Keeps the section shape the plan reviewers expect (plan / user request /
    tool calls / artifacts), with the plan heading labeled with its source
    file. When no session transcript was found (session_note set), the
    session-dependent sections degrade to explicit unavailability notes rather
    than disappearing — and artifact read-status is rendered UNKNOWN instead
    of UNREAD, so the auditor doesn't mint false unverified-recall findings
    from a merely-absent transcript.
    """
    parts = [
        f"## Plan under review (from file: {display_path})",
        plan_text.strip(),
        "",
    ]
    if session_note is None:
        parts += [
            "## User request",
            user_request.strip() or "(no user request found in session)",
            "",
            "## Tool call history",
            render_tool_call_history(tool_calls),
            "",
            "## Referenced artifacts",
            render_artifacts(artifact_paths, tool_calls),
        ]
    else:
        artifact_lines = (
            "\n".join(
                f"- {p} - UNKNOWN (no session transcript)" for p in artifact_paths
            )
            if artifact_paths
            else "- (none detected)"
        )
        parts += [
            "## Session context",
            session_note,
            "",
            "## User request",
            "(unavailable — no session transcript found; standalone plan review)",
            "",
            "## Tool call history",
            "- (unavailable — no session transcript found)",
            "",
            "## Referenced artifacts",
            artifact_lines,
        ]
    return "\n".join(parts) + "\n"


def render_completion_context(completion_text: str, user_request: str,
                              tool_calls: list[dict], artifact_paths: list[str]) -> str:
    return (
        "## Completion message\n"
        f"{completion_text.strip()}\n\n"
        "## Most recent user request\n"
        f"{user_request.strip()}\n\n"
        "## Tool call history since request\n"
        f"{render_tool_call_history(tool_calls)}\n\n"
        "## Referenced artifacts\n"
        f"{render_artifacts(artifact_paths, tool_calls)}\n"
    )


# ---------------------------------------------------------------- main


def _user_turn_record_index(records: list[dict], turns: list[Turn],
                            bounding_idx: int) -> int:
    """Map a bounding turn index (in normalized turns) back to its raw record
    index so tool-call extraction starts at the right record. Extracted
    verbatim from run() (behavior-identical) so the --plan-file path reuses it;
    mirrors the normalize_turns skip rules (sidechain and tool_result-only user
    records don't count)."""
    bounding_record_idx = 0
    seen_users = 0
    target_users = sum(1 for t in turns[:bounding_idx + 1] if t.role == "user")
    if target_users:
        for ridx, r in enumerate(records):
            if r.get("type") == "user" and not r.get("isSidechain"):
                msg = r.get("message") or {}
                inner = msg.get("content")
                if isinstance(inner, list) and all(
                    isinstance(b, dict) and b.get("type") == "tool_result"
                    for b in inner
                ):
                    continue
                seen_users += 1
                if seen_users == target_users:
                    bounding_record_idx = ridx
                    break
    return bounding_record_idx


def _run_with_plan_file(
    plan_file: str,
    session_file: str | None,
    reference_paths: list[str] | None,
    reference_globs: list[str] | None,
    allow_external_paths: bool,
    plan_base: Path | None = None,
) -> str:
    """--plan-file variant of run(): the plan under review comes from an
    explicit document, so session-transcript extraction is BEST-EFFORT — a
    missing transcript downgrades to a loud stderr warning + an explicit
    in-context note (a standalone review of a queued plan document is a
    legitimate invocation), instead of the emit_cannot_audit hard stop the
    transcript-extraction path correctly keeps. A missing/unreadable plan
    file, by contrast, is fatal (load_plan_file exits nonzero)."""
    display, plan_text = load_plan_file(plan_file, allow_external_paths, plan_base)

    user_request = ""
    tool_calls: list[dict] = []
    session_note: str | None = None
    session_path = find_session_file(session_file)
    if session_path is None:
        session_note = NO_SESSION_NOTE
        sys.stderr.write(
            "extract_session: ⚠️ no session transcript found; rendering a "
            "standalone plan review (plan file + reference docs only).\n"
        )
    else:
        records = load_session(session_path)
        turns = normalize_turns(records)
        if not turns:
            session_note = NO_SESSION_NOTE
            sys.stderr.write(
                f"extract_session: ⚠️ session transcript at {session_path} has "
                "no usable turns; rendering a standalone plan review.\n"
            )
        else:
            bounding_idx = find_bounding_message(turns)
            user_request = turns[bounding_idx].content or ""
            bounding_record_idx = _user_turn_record_index(records, turns, bounding_idx)
            tool_calls = extract_tool_calls(records, bounding_record_idx)

    ref_docs: list[tuple[str, str]] = []
    if reference_paths or reference_globs:
        ref_docs = gather_reference_docs(
            reference_paths or [],
            reference_globs or [],
            DEFAULT_REFERENCE_SKIP_NAMES,
            allow_external_paths=allow_external_paths,
        )
    ref_section = render_reference_section(
        ref_docs, (reference_paths or []) + (reference_globs or [])
    )

    artifacts = find_referenced_artifacts(plan_text)
    body = render_plan_file_context(
        display, plan_text, user_request, tool_calls, artifacts, session_note
    )
    return ref_section + body


def run(
    mode: str,
    session_file: str | None = None,
    reference_paths: list[str] | None = None,
    reference_globs: list[str] | None = None,
    allow_external_paths: bool = False,
    plan_file: str | None = None,
    plan_base: Path | None = None,
) -> str:
    if plan_file:
        # main() already rejects --plan-file outside plan mode with a clearer
        # message; this re-assertion keeps importers from bypassing the gate.
        if mode != "plan":
            sys.stderr.write(
                "extract_session: ⚠️ plan_file is only valid in plan mode.\n"
            )
            raise SystemExit(2)
        return _run_with_plan_file(
            plan_file, session_file, reference_paths, reference_globs,
            allow_external_paths, plan_base,
        )

    session_path = find_session_file(session_file)
    if session_path is None:
        if session_file:
            return emit_cannot_audit(f"Session file not found at {session_file}.")
        return emit_cannot_audit("Session file not found for this working directory.")

    records = load_session(session_path)
    if not records:
        return emit_cannot_audit("Session file is empty.")

    turns = normalize_turns(records)
    if not turns:
        return emit_cannot_audit("No user/assistant turns in session.")

    last_assistant_idx = None
    for i in range(len(turns) - 1, -1, -1):
        if turns[i].role != "assistant":
            continue
        text = (turns[i].content or "").strip()
        if not text:
            continue
        if text.startswith("[tool_use ") and text.endswith("]") and "\n" not in text:
            continue
        last_assistant_idx = i
        break
    if last_assistant_idx is None:
        return emit_cannot_audit("No assistant turn with text content to audit.")

    last_assistant_text = turns[last_assistant_idx].content

    last_assistant_record_idx = None
    seen_assistants = 0
    target_count = sum(1 for t in turns[:last_assistant_idx + 1] if t.role == "assistant")
    for ridx, r in enumerate(records):
        if r.get("type") == "assistant" and not r.get("isSidechain"):
            seen_assistants += 1
            if seen_assistants == target_count:
                last_assistant_record_idx = ridx
                break

    if mode == "plan":
        if looks_like_completion(last_assistant_text) and not looks_like_plan(last_assistant_text):
            return emit_cannot_audit(
                "No plan detected; most recent assistant turn appears to be a "
                "completion claim. Did you mean /flow:audit-completion?"
            )
        if not looks_like_plan(last_assistant_text):
            sys.stderr.write("[extract_session] note: no strong plan signal; "
                             "auditing the most recent assistant turn anyway.\n")
    elif mode == "completion":
        if looks_like_plan(last_assistant_text) and not looks_like_completion(last_assistant_text):
            return emit_cannot_audit(
                "No completion claim detected; most recent assistant turn appears "
                "to be a plan. Did you mean /flow:audit-plan?"
            )
        if (not looks_like_completion(last_assistant_text)
                and last_assistant_record_idx is not None
                and not followed_by_change_tools(records, last_assistant_record_idx)):
            sys.stderr.write("[extract_session] note: no strong completion signal; "
                             "auditing the most recent assistant turn anyway.\n")

    bounding_idx = find_bounding_message(turns[:last_assistant_idx])
    user_request = turns[bounding_idx].content if turns else ""

    bounding_record_idx = _user_turn_record_index(records, turns, bounding_idx)

    tool_calls = extract_tool_calls(records, bounding_record_idx)

    ref_docs: list[tuple[str, str]] = []
    if reference_paths or reference_globs:
        ref_docs = gather_reference_docs(
            reference_paths or [],
            reference_globs or [],
            DEFAULT_REFERENCE_SKIP_NAMES,
            allow_external_paths=allow_external_paths,
        )
    ref_section = render_reference_section(
        ref_docs, (reference_paths or []) + (reference_globs or [])
    )

    artifacts = find_referenced_artifacts(last_assistant_text)
    if mode == "plan":
        body = render_plan_context(last_assistant_text, user_request, tool_calls, artifacts)
    else:
        body = render_completion_context(last_assistant_text, user_request, tool_calls, artifacts)
    return ref_section + body


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("plan", "completion"), required=True)
    ap.add_argument(
        "--session-file",
        default=None,
        help="explicit session jsonl path (overrides CWD-based discovery, used by eval harness)",
    )
    ap.add_argument(
        "--reference-paths",
        default="",
        help="comma-separated reference doc paths to include in plan-critic context",
    )
    ap.add_argument(
        "--reference-glob",
        action="append",
        default=[],
        help="glob pattern for reference docs. Repeatable, AND comma-separated "
             "(e.g. 'core-docs/*.md,core-docs/feedback/*.md'). The comma form exists "
             "because flow.config.json.referenceGlob is a single string slot: once a "
             "reference doc is fragmented into a directory it needs a second pattern, "
             "and splitting here keeps that logic in one testable place instead of "
             "duplicating a shell IFS-splitting one-liner into every calling skill.",
    )
    ap.add_argument(
        "--allow-external-paths",
        action="store_true",
        help="permit reference paths to resolve outside cwd (default: rejected for safety). "
        "Use only when the caller explicitly owns the trust boundary (e.g., eval harness loading "
        "fixtures outside the working tree).",
    )
    ap.add_argument(
        "--plan-file",
        default=None,
        help="path to a plan DOCUMENT to review instead of extracting the most recent "
        "plan from the session transcript (plan mode only). Must resolve under cwd "
        "unless --allow-external-paths. Session context becomes best-effort.",
    )
    ap.add_argument(
        "--plan-file-from",
        default=None,
        metavar="PATH",
        help="read the --plan-file VALUE out of the file at PATH instead of taking it "
        "as argv. For callers whose path argument came from a slash-command argument: "
        "the caller writes those bytes with a Write tool and passes this a FIXED literal "
        "path, so the untrusted text never occupies a shell word (FB-0116). Mutually "
        "exclusive with --plan-file.",
    )
    args = ap.parse_args()
    if args.plan_file and args.plan_file_from:
        sys.stderr.write(
            "extract_session: ⚠️ pass --plan-file OR --plan-file-from, not both — two "
            "sources for one value cannot be reconciled, and guessing which wins is how "
            "a reviewer ends up auditing the wrong document.\n"
        )
        return 2
    if args.plan_file_from:
        # The whole point of this flag is that PATH is a fixed literal in the caller and
        # the untrusted bytes are its CONTENTS. So validate the contents here, loudly,
        # rather than letting a malformed value become a confusing path error later.
        src = Path(args.plan_file_from)
        try:
            raw = src.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            sys.stderr.write(
                f"extract_session: ⚠️ could not read --plan-file-from {args.plan_file_from!r}: {e}\n"
            )
            return 2
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        if not lines:
            sys.stderr.write(
                f"extract_session: ⚠️ --plan-file-from {args.plan_file_from!r} is empty — "
                "it should contain exactly one line: the plan-document path. An empty file "
                "is a caller bug, not a request for session mode.\n"
            )
            return 2
        if len(lines) > 1:
            # REFUSE, do not take line 1. A path has no second line, so this is either a
            # caller bug or an injection attempt -- and silently using the first line would
            # make the attempt invisible. Same call dispatch_backend.py makes about unsafe
            # placeholder values: refuse the shape rather than sanitise it.
            sys.stderr.write(
                f"extract_session: ⚠️ --plan-file-from {args.plan_file_from!r} holds "
                f"{len(lines)} non-blank lines; expected exactly one (the path). Refused "
                "rather than using the first line — a path has no second line, so this is a "
                "caller bug or an injection attempt, and either way it must be visible.\n"
            )
            return 2
        args.plan_file = lines[0].strip()
    if args.plan_file and args.mode != "plan":
        sys.stderr.write(
            f"extract_session: ⚠️ {'--plan-file-from' if args.plan_file_from else '--plan-file'} "
            "is only valid with --mode plan — a "
            "completion audit reviews the session's completion claim, not a plan "
            "document. Did you mean --mode plan?\n"
        )
        return 2
    plan_base = None
    if args.mode == "plan" and not args.plan_file and not args.session_file:
        record = own_record()
        if record:
            args.plan_file, plan_base = record
    ref_paths = [p.strip() for p in args.reference_paths.split(",") if p.strip()]
    ref_globs = [g.strip() for spec in args.reference_glob for g in spec.split(",") if g.strip()]
    sys.stdout.write(run(
        args.mode,
        args.session_file,
        ref_paths,
        ref_globs,
        allow_external_paths=args.allow_external_paths,
        plan_file=args.plan_file,
        plan_base=plan_base,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
