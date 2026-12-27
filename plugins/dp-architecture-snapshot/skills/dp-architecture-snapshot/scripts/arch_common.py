"""Glob, front-matter, card-format and git-environment helpers that both scripts of this skill import (arch-check.py, card-loader.py)."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Glob matching with proper ** and {a,b} support
# ---------------------------------------------------------------------------

def _expand_braces(pattern: str) -> list[str]:
    """Expand a single level (or nested) {a,b} brace expressions."""
    start = pattern.find("{")
    if start == -1:
        return [pattern]
    depth = 0
    end = -1
    parts: list[str] = []
    buf: list[str] = []
    for i in range(start + 1, len(pattern)):
        ch = pattern[i]
        if ch == "{":
            depth += 1
            buf.append(ch)
        elif ch == "}":
            if depth == 0:
                parts.append("".join(buf))
                end = i
                break
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if end == -1:
        return [pattern]
    prefix = pattern[:start]
    suffix = pattern[end + 1:]
    out: list[str] = []
    for part in parts:
        out.extend(_expand_braces(prefix + part + suffix))
    return out


def _single_glob_to_regex(pat: str) -> str:
    i = 0
    n = len(pat)
    out = ["^"]
    while i < n:
        if pat[i:i + 3] == "**/":
            out.append("(?:.*/)?")
            i += 3
        elif pat[i:i + 2] == "**":
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        elif pat[i] == "[":
            j = pat.find("]", i + 1)
            if j == -1:
                out.append(re.escape(pat[i]))
                i += 1
            else:
                out.append(pat[i:j + 1])
                i = j + 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    out.append("$")
    return "".join(out)


def compile_glob(pattern: str) -> re.Pattern[str]:
    alts = [_single_glob_to_regex(p) for p in _expand_braces(pattern)]
    return re.compile("|".join(f"(?:{a})" for a in alts))


def match_any_glob(rel_path: str, patterns: list[re.Pattern[str]]) -> bool:
    return any(p.match(rel_path) for p in patterns)


# ---------------------------------------------------------------------------
# Language profiles: profiles/<name>/cards/*.md of this skill, named by a config's `profiles` list
# ---------------------------------------------------------------------------

# The parent of this scripts dir (real path), so a symlinked start still finds the skill's profiles.
DEFAULT_PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"


def profile_cards(profiles_dir: Path, names: Iterable[str], project_cards: Iterable[str]) -> list[tuple[str, Path]]:
    """(card id, path) of the profile cards in force, in profile order and then by file name; a missing dir yields none.

    A project card (`project_cards`: their paths) of the same file name replaces one; of two profiles the first wins.
    """
    found: list[tuple[str, Path]] = []
    taken = {Path(card).name for card in project_cards}
    for name in names:
        cards_dir = profiles_dir / name / "cards"
        if not cards_dir.is_dir():
            continue
        for path in sorted(cards_dir.glob("*.md"), key=lambda p: p.name):
            if path.is_file() and path.name not in taken:
                taken.add(path.name)
                found.append((f"profile:{name}/{path.name}", path))
    return found


# ---------------------------------------------------------------------------
# The skill's generic rules, which the loader sends as one more card
# ---------------------------------------------------------------------------

# No other card can have this id: a relative path never holds "//", and a profile card's id starts with "profile:".
CONVENTIONS_CARD_ID = "skill://conventions.md"


def conventions_text(profiles_dir: Path, cards_config: dict[str, Any]) -> str | None:
    """conventions.md beside the profiles dir; None when `cards.conventions` is not true (its default) or the file cannot be read."""
    if cards_config.get("conventions", True) is not True:
        return None
    try:
        return (profiles_dir.parent / "conventions.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


# ---------------------------------------------------------------------------
# Frontmatter parser (stdlib-only, handles scalars and lists)
# ---------------------------------------------------------------------------

def _split_inline_list(inner: str) -> list[str]:
    """Items of a `[a, b]` list; a comma inside a quoted item or a {a,b} glob does not split."""
    items = [""]
    quote = ""
    depth = 0
    for ch in inner:
        if ch == "," and not quote and depth == 0:
            items.append("")
            continue
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"" and not items[-1].strip():
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
        items[-1] += ch
    return items


def parse_frontmatter(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return {}

    data: dict[str, Any] = {}
    current_key: str | None = None
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_key is not None:
            val = stripped[2:].strip()
            if (len(val) >= 2) and (val[0] == val[-1]) and val[0] in ("'", '"'):
                val = val[1:-1]
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(val)
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", stripped)
        if m:
            key, val = m.group(1), m.group(2).strip()
            current_key = key
            if val == "":
                data[key] = []
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                items = []
                if inner:
                    for item in _split_inline_list(inner):
                        s = item.strip()
                        if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
                            s = s[1:-1]
                        items.append(s)
                data[key] = items
            else:
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                data[key] = val
    return data


def front_matter_list(fm: dict[str, Any], key: str) -> list[str]:
    """The values of a key that takes one value or a list; empty when it is missing."""
    value = fm.get(key) or []
    return [value] if isinstance(value, str) else value


# ---------------------------------------------------------------------------
# Environment of child processes that ask git about a named repo
# ---------------------------------------------------------------------------

GIT_LOCATION_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


def child_env() -> dict[str, str]:
    """The environment without the repo a calling git hook names: it would stand in for every repo asked about."""
    return {name: value for name, value in os.environ.items() if name not in GIT_LOCATION_ENV}


# ---------------------------------------------------------------------------
# Hook context: what the loader sends in one additionalContext string
# ---------------------------------------------------------------------------

# Claude Code hooks reference (read 2026-12-27): a longer additionalContext string is replaced by a file path and a preview.
HOOK_CONTEXT_LIMIT_CHARS = 10_000
CARD_SEPARATOR = "\n\n"
# The check script's status line starts with it; the loader's session-start line shows the rest.
STATUS_LINE_PREFIX = "arch: "


def card_portion(card_id: str, text: str) -> str:
    """One card as the loader's hook sends it: its id header, then its text stripped."""
    return f"<!-- card: {card_id} -->\n{text.strip()}"
