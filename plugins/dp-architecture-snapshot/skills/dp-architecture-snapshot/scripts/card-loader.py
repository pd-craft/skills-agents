#!/usr/bin/env python3
"""Path-scoped rule card loader: a Claude Code hook for Read, Edit and Write.

The first time a session (main or subagent) reads or edits a file that a card's `paths:`
globs match, the card's text is added to the session as context. The cards are the
`cards.card_globs` files of the docs repo in the project's check config (`docs/architecture/
arch-check.json` in `CLAUDE_PROJECT_DIR`, unless `--config` or the environment names another:
`DP_ARCHITECTURE_SNAPSHOT_CONFIG`, absolute or relative to `CLAUDE_PROJECT_DIR`), plus the
profile cards of its `profiles` list (`profiles/<name>/cards/*.md` of this
skill); a project card of the same file name replaces a profile card. A card's `include:` names
Markdown files of this skill's dir (`code-rules.md`) that go out once, before the card. The globs are relative to the
code repo's configured dir. A file counts when it is in that dir of any checkout with the code
repo's git common dir, so every worktree counts and docs and code may be one repo; when the code
repo is no git repository, a file under its dir counts. Any other file gets nothing.

The cards of one call go out as one context string of at most `HOOK_CONTEXT_LIMIT_CHARS` characters
(`arch_common.py`): in card order, each card that fits together with those before it. A card that
does not fit waits for the next matching call; of a card or an included file longer than the limit alone only the
path is sent, for the reader to open.

Per session and agent the injected cards are kept in a state dir, which SessionStart and
PreCompact clear: one agent's when the payload names it, else all of the session. A failure is
one stderr line, exit 0 and no output: a hook never breaks a tool call.
On SessionStart a project whose snapshot is not clean gets one context line, from the check
script's `status` mode.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Isolated mode (-I) and a load by file path do not put this dir on sys.path; resolve() makes
# a symlinked start import arch_common from the real dir.
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from arch_common import (
    CARD_SEPARATOR,
    DEFAULT_PROFILES_DIR,
    HOOK_CONTEXT_LIMIT_CHARS,
    STATUS_LINE_PREFIX,
    card_includes,
    card_portion,
    child_env,
    compile_glob,
    front_matter_list,
    hook_text,
    match_any_glob,
    own_dirs,
    parse_frontmatter,
    profile_cards,
)

CONFIG_ENV = "DP_ARCHITECTURE_SNAPSHOT_CONFIG"
STATE_DIR_ENV = "DP_ARCHITECTURE_SNAPSHOT_STATE_DIR"
LOG_ENV = "DP_ARCHITECTURE_SNAPSHOT_LOADER_LOG"
PLUGIN_DATA_ENV = "CLAUDE_PLUGIN_DATA"
PROJECT_DIR_ENV = "CLAUDE_PROJECT_DIR"
DEFAULT_CONFIG_REL = Path("docs/architecture/arch-check.json")
DEFAULT_STATE_REL = Path(".local/state/dp-architecture-snapshot/card-loader-state")
TOOLS = ("Read", "Edit", "Write")
RESET_EVENTS = ("SessionStart", "PreCompact", "session-start", "pre-compact")
SESSION_START_EVENTS = ("SessionStart", "session-start")
GIT_TIMEOUT_S = 5
STATUS_TIMEOUT_S = 10
GLOB_META = "*?[{"


@dataclass(frozen=True)
class Setup:
    """The cards part of a project's check config."""

    docs_root: Path
    code_root: Path
    card_globs: tuple[str, ...]
    profiles: tuple[str, ...]


@dataclass(frozen=True)
class Card:
    card_id: str  # docs-repo-relative path, the key for the dedup state and the context header
    patterns: list[re.Pattern[str]]
    text: str
    path: Path  # the card's file
    includes: list[tuple[str, Path]]  # (id, file) of what the card's `include:` names


# ---------------------------------------------------------------------------
# Config and card discovery
# ---------------------------------------------------------------------------

def resolve_config_path(option: str | None, payload_cwd: Path) -> Path:
    if option:
        return Path(option).resolve()
    project = os.environ.get(PROJECT_DIR_ENV) or str(payload_cwd)
    return (Path(project) / (os.environ.get(CONFIG_ENV) or DEFAULT_CONFIG_REL)).resolve()


def load_setup(config: Path) -> Setup | None:
    """None when there is no config or it names no cards: a project without a snapshot."""
    if not config.is_file():
        return None
    raw = json.loads(config.read_text(encoding="utf-8"))
    cards = raw.get("cards") or {}
    globs = tuple(cards.get("card_globs") or ())
    if not (cards.get("repo") and cards.get("code_repo") and globs):
        return None
    repos = {alias: (config.parent / rel).resolve() for alias, rel in (raw.get("repos") or {}).items()}
    return Setup(
        docs_root=repos[cards["repo"]],
        code_root=repos[cards["code_repo"]],
        card_globs=globs,
        profiles=tuple(raw.get("profiles") or ()),
    )


def _walk_files(base: Path) -> list[Path]:
    if base.is_file():
        return [base]
    files: list[Path] = []
    if base.is_dir():
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = own_dirs(dirpath, dirnames)
            files.extend(Path(dirpath, name) for name in filenames)
    return files


def _literal_base(docs_root: Path, glob: str) -> Path:
    """The leading part of a glob without wildcards: the only dir a walk for its files needs."""
    parts: list[str] = []
    for part in glob.split("/"):
        if any(ch in GLOB_META for ch in part):
            break
        parts.append(part)
    return docs_root.joinpath(*parts)


def _make_card(card_id: str, path: Path, profiles_dir: Path) -> Card | None:
    """The card of a file, or None when it names no paths: such a card is never injected by path."""
    text = path.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    paths = front_matter_list(fm, "paths")
    if not paths:
        return None
    includes = [(include_id, path) for include_id, path in card_includes(fm, profiles_dir) if path is not None]
    return Card(card_id, [compile_glob(g) for g in paths], text, path, includes)


def load_cards(setup: Setup, profiles_dir: Path) -> list[Card]:
    patterns = [compile_glob(g) for g in setup.card_globs]
    card_ids: set[str] = set()
    for base in {_literal_base(setup.docs_root, g) for g in setup.card_globs}:
        for path in _walk_files(base):
            rel = path.relative_to(setup.docs_root).as_posix()
            if match_any_glob(rel, patterns):
                card_ids.add(rel)
    cards: list[Card] = []
    for card_id in sorted(card_ids):
        card = _make_card(card_id, setup.docs_root / card_id, profiles_dir)
        if card is not None:
            cards.append(card)
    for card_id, path in profile_cards(profiles_dir, setup.profiles, card_ids):
        card = _make_card(card_id, path, profiles_dir)
        if card is not None:
            cards.append(card)
    return cards


# ---------------------------------------------------------------------------
# File to code-repo path
# ---------------------------------------------------------------------------

def _rev_parse(directory: Path, *flags: str) -> list[str] | None:
    """One output line per flag; None when the directory is in no git repository (or, for its top, in no checkout)."""
    proc = subprocess.run(
        ["git", "-C", str(directory), "rev-parse", "--path-format=absolute", *flags],
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
        env=child_env(),
        timeout=GIT_TIMEOUT_S,
    )
    return proc.stdout.split("\n") if proc.returncode == 0 else None


def _existing_dir(path: Path) -> Path | None:
    """The path's directory, or the nearest existing ancestor of a file not written yet."""
    anchor = path if path.is_dir() else path.parent
    while not anchor.exists() and anchor != anchor.parent:
        anchor = anchor.parent
    return anchor if anchor.is_dir() else None


def _relative(path: Path, root: Path) -> str | None:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return None


def repo_rel_path(path: Path, code_root: Path) -> str | None:
    """The path relative to the code repo's dir in the path's checkout, or None when it is not in it."""
    code = _rev_parse(code_root, "--git-common-dir", "--show-prefix")
    if code is None:
        return _relative(path, code_root)
    anchor = _existing_dir(path)
    here = _rev_parse(anchor, "--git-common-dir", "--show-toplevel") if anchor else None
    if here is None or Path(here[0]).resolve() != Path(code[0]).resolve():
        return None
    # The code repo's dir may lie below its git root: the prefix, empty at the root
    return _relative(path, Path(here[1], code[1]).resolve())


# ---------------------------------------------------------------------------
# State (per session_id + agent_id) and log
# ---------------------------------------------------------------------------

def resolve_state_dir(option: str | None) -> Path:
    if option:
        return Path(option).resolve()
    env = os.environ.get(STATE_DIR_ENV)
    if env:
        return Path(env).resolve()
    plugin_data = os.environ.get(PLUGIN_DATA_ENV)
    if plugin_data:
        return Path(plugin_data).resolve() / "card-loader-state"
    return Path.home() / DEFAULT_STATE_REL


def resolve_log(option: str | None) -> Path | None:
    value = option or os.environ.get(LOG_ENV)
    return Path(value).resolve() if value else None


def _safe_key(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", value or "default")


def _state_file(state_dir: Path, session_id: str, agent_id: str) -> Path:
    return state_dir / f"{_safe_key(session_id)}__{_safe_key(agent_id)}.txt"


def fit_portions(portions: list[tuple[str, str]]) -> list[str]:
    """The ids of the (id, portion) pairs that go out in one context string, in order.

    A portion is taken when the string with it stays within the limit; one that does not fit is passed over,
    so a later, smaller one may still be taken. A portion longer than the limit alone is never taken.
    """
    taken: list[str] = []
    built_chars = 0
    for card_id, portion in portions:
        grown_chars = len(portion) if not taken else built_chars + len(CARD_SEPARATOR) + len(portion)
        if grown_chars <= HOOK_CONTEXT_LIMIT_CHARS:
            taken.append(card_id)
            built_chars = grown_chars
    return taken


def claim_cards(state_dir: Path, session_id: str, agent_id: str, portions: list[tuple[str, str]]) -> list[str]:
    """The ids of the portions not injected yet that fit the hook limit together, now marked as injected.

    Parallel tool calls run this at the same time: each appends its pid and cards in one write, and the
    first line that names a card owns it. A damaged line is skipped.
    """
    state_dir.mkdir(parents=True, exist_ok=True)
    pid = str(os.getpid())
    with _state_file(state_dir, session_id, agent_id).open("a+", encoding="utf-8", errors="replace") as f:

        def owners() -> dict[str, str]:
            f.seek(0)
            found: dict[str, str] = {}
            for line in f.read().splitlines():
                owner, _, card_id = line.partition(" ")
                found.setdefault(card_id, owner)
            return found

        seen = owners()
        chosen = fit_portions([(card_id, portion) for card_id, portion in portions if card_id not in seen])
        if not chosen:
            return []
        f.write("".join(f"\n{pid} {card_id}" for card_id in chosen) + "\n")
        f.flush()
        now = owners()
    return [card_id for card_id in chosen if now.get(card_id) == pid]


def reset_seen(state_dir: Path, session_id: str, agent_id: str | None) -> None:
    if agent_id:
        _state_file(state_dir, session_id, agent_id).unlink(missing_ok=True)
    else:
        for entry in state_dir.glob(f"{_safe_key(session_id)}__*.txt"):
            entry.unlink(missing_ok=True)


def append_log(log_path: Path, record: dict[str, Any]) -> None:
    """A log that cannot be written is one stderr line: the card is already marked as injected and must go out."""
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except OSError as exc:
        print(f"card-loader: log not written: {type(exc).__name__}: {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# SessionStart: the snapshot's state (the check script's status mode, in a child process)
# ---------------------------------------------------------------------------

def session_start_context(config: Path, profiles_dir: Path) -> str | None:
    """The context line for a snapshot that is not clean; None when it is clean, has no config or the check fails."""
    if not config.is_file():
        return None
    # The line is the check script's own status line: its text and counts are defined there only.
    cmd = [
        sys.executable, "-I", "-B", str(Path(_SCRIPTS_DIR, "arch-check.py")),
        "--config", str(config), "--profiles-dir", str(profiles_dir), "status", "--json",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", env=child_env(), timeout=STATUS_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"card-loader: arch status check failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None
    if proc.returncode != 0:
        first = (proc.stderr.strip().splitlines() or ["no error text"])[0]
        print(f"card-loader: arch status check failed: exit {proc.returncode}: {first}", file=sys.stderr)
        return None
    try:
        status = json.loads(proc.stdout)
        if status["clean"]:
            return None
        line = status["line"][len(STATUS_LINE_PREFIX):]
    except (ValueError, KeyError, TypeError):
        print("card-loader: arch status check failed: its output is not the status JSON", file=sys.stderr)
        return None
    return f"Architecture snapshot not clean: {line}. Details: skill dp-architecture-snapshot, mode all."


# ---------------------------------------------------------------------------
# Hook handling
# ---------------------------------------------------------------------------

def handle_payload(
    payload: dict[str, Any],
    *,
    config_option: str | None,
    state_dir: Path,
    log_path: Path | None,
    profiles_dir: Path,
    event_override: str | None = None,
) -> dict[str, Any] | None:
    event = event_override or str(payload.get("hook_event_name") or "PreToolUse")
    session_id = str(payload.get("session_id") or "default")
    agent_id = str(payload.get("agent_id") or "main")
    cwd = Path(str(payload.get("cwd") or os.getcwd()))

    if event in RESET_EVENTS:
        # A fresh session or a compaction: the next read injects its cards again.
        reset_seen(state_dir, session_id, agent_id if payload.get("agent_id") else None)
        out = None
        if event in SESSION_START_EVENTS:
            line = session_start_context(resolve_config_path(config_option, cwd), profiles_dir)
            if line is not None:
                out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": line}}
        if log_path is not None:
            append_log(
                log_path,
                {
                    "ts": round(time.time(), 3),
                    "event": event,
                    "session_id": session_id,
                    "agent_id": agent_id,
                    "action": "reset",
                    "line_out": out is not None,
                },
            )
        return out

    tool_name = str(payload.get("tool_name") or "")
    if tool_name and tool_name not in TOOLS:
        return None
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    file_path = str(tool_input.get("file_path") or "")
    if not file_path:
        return None

    setup = load_setup(resolve_config_path(config_option, cwd))
    if setup is None:
        return None
    path = Path(file_path)
    if not path.is_absolute():
        path = cwd / path
    repo_rel = repo_rel_path(path.resolve(strict=False), setup.code_root)
    if repo_rel is None:
        return None
    matched = [card for card in load_cards(setup, profiles_dir) if match_any_glob(repo_rel, card.patterns)]
    if not matched:
        return None

    matched_ids = [card.card_id for card in matched]
    texts: dict[str, str] = {}  # in sending order: an included file before the first card that names it
    for card in matched:
        for include_id, path in card.includes:
            if include_id not in texts:
                texts[include_id] = hook_text(include_id, path.read_text(encoding="utf-8"), path)
        texts[card.card_id] = hook_text(card.card_id, card.text, card.path)
    portions = [(item_id, card_portion(item_id, text)) for item_id, text in texts.items()]
    injected_ids = claim_cards(state_dir, session_id, agent_id, portions)

    if log_path is not None:
        append_log(
            log_path,
            {
                "ts": round(time.time(), 3),
                "event": event,
                "session_id": session_id,
                "agent_id": agent_id,
                "tool_name": tool_name,
                "file_path": file_path,
                "repo_rel": repo_rel,
                "matched": matched_ids,
                "injected": injected_ids,
                "bytes_injected": sum(len(texts[item_id].encode("utf-8")) for item_id in injected_ids),
            },
        )

    if not injected_ids:
        return None
    additional = CARD_SEPARATOR.join(portion for card_id, portion in portions if card_id in injected_ids)
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": additional,
        }
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Path-scoped architecture card loader for Claude Code hooks.")
    parser.add_argument("--config", default=None, help="the project's arch-check config")
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--log", default=None)
    parser.add_argument("--event", default=None)
    parser.add_argument("--profiles-dir", default=None, help="the skill's profiles dir (default: profiles/ beside scripts/)")
    try:
        args = parser.parse_args(argv)
    except SystemExit:  # argparse has printed the reason; its exit code 2 would block the tool call
        return 0
    try:
        raw = sys.stdin.buffer.read().strip()  # bytes: JSON is UTF-8 whatever the locale
        payload = json.loads(raw) if raw else {}
        out = handle_payload(
            payload,
            config_option=args.config,
            state_dir=resolve_state_dir(args.state_dir),
            log_path=resolve_log(args.log),
            profiles_dir=Path(args.profiles_dir).resolve() if args.profiles_dir else DEFAULT_PROFILES_DIR,
            event_override=args.event,
        )
        if out is not None:
            sys.stdout.write(json.dumps(out) + "\n")  # ASCII, so any locale can print it
    except Exception as exc:  # a hook never breaks a tool call: one line, no output, exit 0
        print(f"card-loader: {type(exc).__name__}: {exc}".replace("\n", " "), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
