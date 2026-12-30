#!/usr/bin/env python3
"""
Topology-agnostic architecture boundary, coverage, rule-card, and staleness checker.

The config is the file that `--config` names, by default docs/architecture/arch-check.json under the working directory.

Config format (JSON, versioned):
  {
    "config_version": 1,
    "repos": { "<alias>": "<path relative to config file>" },
    "languages": {
      "<lang>": {
        "extensions": [".ext", ...],
        "exclude_globs": ["**/build/**", ...],          // files that are not checked though git does not ignore them
        "resolver": "package" | "include" | "path" | "module",  // default "package"
        "package_regex": "^package\\s+([\\w.]+)",       // for package resolver
        "root_package": "com.example.app",              // optional prefix filter
        "import_regexes": ["^import\\s+([\\w.*]+)"],    // group 1 (or a group named `module`) = raw import/include; a group named `names` lists what is taken from it, each a raw import of its own (`from a.b import c, d`: a.b.c and a.b.d; `*`: a.b); a group named `list` holds several imports (`import a, b as c`: a and b). In both lists brackets, line joins, `#` comments and ` as <alias>` are dropped
        "impure_imports": ["^java\\.io\\."],            // regexes matched like forbidden_imports; forbidden in the files of a pure kind (deps rule impure-import)
        "forbidden_patterns": [{"pattern": "<regex>", "message": "<text>", "in": "pure"}],  // as a kind's, for the language's covered files of pure kinds ("pure"), of is_api kinds ("api") or of all ("all", the default); "in" may be a list of these; "lint" as in a kind's
        "include_roots": ["native"],                    // for include resolver
        "aliases": {"@/": "src/"},                      // for path resolver: import prefix -> dir relative to repo root; the longest matching prefix wins
        "index_names": ["index"],                       // for path and module resolver: dir import tries <dir>/<name> + each extension
        "module_roots": ["src", ""],                    // for module resolver: the dirs, relative to the repo root, under which a dotted import is a path (a.b.c: <root>/a/b/c + each extension, or <root>/a/b/c/<index name> + each extension); default [""], the repo root. The longest prefix of the import that is a file wins (a.b.name: the module a.b). Leading dots: relative to the importing file's dir, one dir up per further dot
        "import_extension_map": {".js": [".ts"]},       // for path resolver: a written import extension -> source extensions tried after the written name (TypeScript imports './foo.js' for foo.ts); absent: no effect
        "virtual_packages": {                           // optional generated packages
          "com.example.gen": {"block": "gen", "kind": "foundation", "is_api": true}
        }
      }
    },
    "kinds": [
      {
        "name": "<kind_id>",
        "repo": "<repo_alias>",
        "language": "<lang>",
        "globs": ["src/core/**"],
        "block_regex": "src/(?P<block>core/[^/]+)/",    // named group 'block' or group 1; optional (defaults to kind name)
        "has_api_dir": false,                           // if true, cross-block callers without can_wire_impl may only import is_api targets
        "is_api": false,                                // marks files of this kind as the public api/ face of their block; deps rule api-imports-impl: they may not import the block's own non-API files
        "may_import_kinds": ["domain", "*"],            // allowed target kinds for cross-block imports (same block allowed, but see is_api)
        "may_import_same_kind_other_block": true,       // false forbids peer-block imports of the same kind
        "can_wire_impl": false,                         // true allows importing non-api targets of has_api_dir blocks and lifts api-imports-impl
        "forbidden_imports": ["^<jni\\.h>$"],           // regexes matched against raw import/include strings
        "pure": false,                                  // true: the language's impure_imports are forbidden in this kind's files (deps rule impure-import)
        "forbidden_patterns": [{"pattern": "<regex>", "message": "<text>", "lint": false}],  // regexes searched in each source line of this kind's files; a match is a forbidden-pattern finding of mode text, or with "lint": true (a code convention, no structure) of mode lint
        "forbidden_blocks": ["^services/audio$"],       // regexes matched against target block names
        "required_globs": ["**/{block}/index.ts"],      // optional; mode cover: each block of the kind holds a file matching every glob ({block} = the block's name, literal; a must with a block_regex; no match: block-without-required-file); files = all listed files of the kind's repo outside exclude_globs
        "file_rules": [                                 // optional per-file restrictions within a kind
          {
            "when_not_matching": ["*Root.kt", "*Preview.kt", "*Tests.kt"],  // globs on the file name or the path
            "forbidden_blocks": ["^services/state$"],
            "forbidden_kinds": ["service_impl"]
          }
        ]
      }
    ],
    "exemptions": [
      {
        "glob": "**/IntegrationRig.kt",
        "reason": "test rig wires the impl",                // required, non-empty: why the exception is intended
        "can_wire_impl": true,
        "allow_impure": true,                           // the matched files get no impure-import finding
        "allow_patterns": true,                         // the matched files get no forbidden-pattern finding (modes text and lint)
        "may_import_kinds": ["service_impl"]            // added to the kind's own list; as with can_wire_impl, the imports of the matched files then count for no block cycle
      }
    ],
    "cards": {                                          // optional: without it `cards` and `stale` find nothing, `cards-for` knows the profile cards only, `stamp` fails
      "repo": "<docs_repo_alias>",
      "code_repo": "<code_repo_alias>",
      "card_globs": ["docs/architecture/cards/*.md"],
      "disjoint_ignore_cards": ["language.md"],         // cards that may overlap others (file name or path)
      "rules_dir": ".claude/rules",                     // optional: checked for dangling symlinks
      "size_caps": { "docs/architecture/system.md": 8192 },  // glob -> bytes
      "watched_globs": ["docs/architecture/system.md", "docs/architecture/flows/*.md"]
    },
    "profiles": ["<name>", ...],                        // optional: this skill's language profiles (profiles/<name>/cards/*.md) whose cards mode `cards` checks too (needs the cards section) and mode `cards-for` finds; a project card of the same file name replaces one
    "rule_sets": ["store"],                             // optional, default []: the sets of rule files that hold in this project beside the shared ones. The files rules/*-<name>.md of this skill's dir are the set <name>; mode `cards-for` prints them with the cards; a name with no such file is a config error
    "gates": [{"name": "<short name>", "command": ["<program>", "<arg>", ...], "cwd": "<repo alias from repos>"}],  // optional, none by default: the commands of mode gate, run in order after its structure check and mode lint
    "baseline_file": null                               // optional path, relative to this config, of the JSON list of known findings still to fix; never a rule; shrinks only
  }

Front matter of the docs repo's files: a card has `paths:` (globs in the code repo) and optionally `include:` (Markdown files
of this skill's dir that belong to it, each by its path there: `rules/design.md`); a watched doc has `checked:`
(a commit), `watch:` (globs in its target repo) and optionally `repo:` (that repo's alias, default cards.code_repo).

Every mode reads the same files of a repo, in the working tree, not in the index: those that git tracks and the untracked
ones that it does not ignore. Where the repo's dir is in no git work tree, or a repo around it ignores the dir itself, or
`git` is not on PATH, no file counts as ignored. Never read are the repo's `.git` dir and each clone or linked worktree inside
it (a dir with a `.git` dir of its own, or with a `.git` file that points into a `worktrees` dir): the run dir of an
architecture review, an agent's worktree. A submodule is read, by its own ignore rules.

Modes `deps`, `cover`, `cards` and `text` check, `stale` reports watched docs whose `watch:` files changed since `checked:`,
`blocks` reports the blocks found in the code (`--json`: each listed file too, with its kind and block); `all` runs deps, cover, cards, text and stale: the structure. `--json` works
with every mode but `gate` and `digest`.
Mode `deps` checks each import (which kinds and blocks it may reach, that another block is reached through its API, bans,
purity) and that the blocks form no cycle. With the resolver `path` it also finds an import by alias that leads to no file and
one by the name of a package of the repo (`name` in a package.json that the check lists) without an alias
(`unresolved-import`): both would pass as third-party packages. Mode `cover` checks that each source file belongs to a kind and that each block
holds the files its kind asks for (`required_globs`). `cover`, `all` and `status` also name the kinds without a file (`--json`:
`empty_kinds`; `status` prints their number): no source file of the kind's language lies in its globs, or an earlier kind
takes each. Such a kind may be a planned place, so it is no finding and changes no exit code. `deps`, `all` and `status`
name in the same way the block cycles that only the imports of exempted files close (`can_wire_impl` or `may_import_kinds`
of an exemption), with the exemption (`--json`: `hidden_cycles`).
Mode `cards` finds a project card whose `paths:` match no file (`empty-card`; a profile's card that matches none is no
finding), and in the `include:` of either a name that is no Markdown file of this skill's dir (`unknown-include`).
Mode `cards-for <source file>...` (not in `all`) prints what to read before an edit of these files, one path per line and
each once: every card, the project's or a profile's, whose `paths:` match a file by its path in the repo of the config
that holds it, each card followed by the files its `include:` names, and each included rules/<x>.md by the
rules/<x>-<name>.md of every set in `rule_sets`, where there is one. A source file is named absolute or relative to the
working directory and need not exist yet. Nothing to read: no output (`--json`: an empty list `files`). A path is printed
relative to the working directory when it lies under it, a file of this skill's dir as claude-artifacts/dp-arch/<path in the
dir> when that link under the working directory leads to this dir, any other absolute.
Mode `refs <file>...` (not in `all`) prints what a move, a rename or a removal of each file touches: its kind, its block and
whether it is part of the block's API (for a path that does not exist yet: what it would be); the files that import it, by
block, resolved as in `deps`, one of no kind too (`type only`: with the resolver `path`, each of its imports opens with
`import type` or `export type`); the watched docs whose `watch:` matches it; the exemptions, the `file_rules` and the known
findings that match or name it; and each line of a file that git tracks that holds its path in the repo, with or without
extension, beside these imports. The text shows the first 40 such lines, `--json` all. With the resolver `package` an import
names no file: listed is each file that imports a name which the file's text holds. Not seen: an import in a file that the
check does not list (git-ignored, or in the exclude_globs), and the bare file name, a relative path or a dotted module name in a text.
Mode `digest` (not in `all`) prints the config's kinds as a Markdown table: name with its marks (`pure`; `API`: is_api;
`wires`: can_wire_impl), dirs, what each may import across blocks; under it the `forbidden_blocks` and `file_rules` of the
kinds, the `rule_sets`, the globs of the exemptions that may wire implementations and the watched docs named without a
wildcard.
Mode `text` reads each covered file that has an applicable forbidden pattern and reports each matching line once per
(pattern, stripped line text): its known key is made of these two, so it holds while lines move or a message is reworded.
Mode `lint` (not in `all`) does the same with the patterns marked "lint": true, which `text` leaves out.
Mode `baseline` (not in `all`) writes baseline_file from the findings of deps, cover, cards, text and lint: it creates the
file when missing and drops the keys that no longer occur; only `--add` records new findings, in a new file too. A check mode
fails on a known key of its own mode that no finding has any more (`baseline:fixed`).
Mode `stamp <doc>...` (not in `all`) sets `checked:` of the named watched docs to the short HEAD of their target repo
and changes no other line. Mode `status` (not in `all`) prints the structure's state on one line, then `; lint <n>` when the
config has a lint pattern (`--json`: the counts; its `line` is the structure's part alone).
Mode `gate` (not in `all`) is the one entry point of a commit hook, CI and agents: it runs the check modes through the
known list as `all` does and stops at a finding, then mode `lint` in the same way; else it runs each `gates` command in
config order, with no shell, in the dir of its `cwd` repo, stdin closed, and stops at the first failure. A stale watched
doc is reported and never fails it.

Exit codes:
  0  clean; always for a report (`stale`, `blocks`, `status`, `cards-for`, `refs`, `digest`) that ran; `baseline` when it left nothing out; `stamp` when it stamped every doc;
     `gate` when every gate passed
  1  violations found (`deps`, `cover`, `cards`, `text`, `lint`, `baseline:fixed`); `baseline` when it left findings out; `gate` when
     the structure check or mode lint failed (no command ran)
  2  usage, config, or unsupported config_version error (a kind without its name, language or repo, or with an unknown language, a forbidden pattern without pattern or message, with a bad `in` or `lint`
     or a regex that does not compile, a bad impure_imports, import_extension_map or required_globs, a rule set without a file too); `baseline` without baseline_file; `stamp` with no doc,
     an invalid doc or a failing git call; `cards-for` or `refs` with no file or one that no repo of the config holds; a file that
     cannot be written; `gate` with a bad `gates` entry; `gate` or `digest` with --json
  127 `gate` when a gate command cannot be started; otherwise `gate` exits with the failed gate's own code (1 when it is outside 1 to 255)
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NoReturn, TypeVar

# Isolated mode (-I) and a load by file path do not put this dir on sys.path; resolve() makes
# a symlinked start import arch_common from the real dir.
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from arch_common import (
    DEFAULT_CONFIG,
    DEFAULT_PROFILES_DIR,
    PROJECT_LINK,
    card_includes,
    child_env,
    compile_glob,
    front_matter_list,
    match_any_glob,
    own_dirs,
    parse_frontmatter,
    profile_cards,
)

SUPPORTED_CONFIG_VERSION = 1

# Holds the findings of the code conventions, apart from the structure's check modes (CHECK_MODES)
LINT_MODE = "lint"

# A failed gate shows the end of its output: the error is there, the rest would bury the gate line
GATE_TAIL_LINES = 40

# Mode refs shows this many of the lines that name a file: a path that every log repeats would bury the rest
REFS_NAMED_LINES = 40

Target = TypeVar("Target")


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TextRule:
    pattern: re.Pattern[str]
    message: str
    # Which files of a language's rule apply: "all", "pure" (pure kinds) or "api" (is_api kinds)
    scopes: tuple[str, ...]
    # True: a code convention, found by mode lint; False: structure, found by mode text
    lint: bool


@dataclass
class KindSpec:
    name: str
    repo: str
    language: str
    globs: list[re.Pattern[str]]
    block_regex: re.Pattern[str] | None
    has_api_dir: bool
    is_api: bool
    may_import_kinds: set[str]
    may_import_same_kind_other_block: bool
    can_wire_impl: bool
    forbidden_imports: list[re.Pattern[str]]
    forbidden_blocks: list[re.Pattern[str]]
    file_rules: list[dict[str, Any]]
    pure: bool
    # Of a pure kind: its language's impure_imports
    impure_imports: list[re.Pattern[str]] = field(default_factory=list)
    # The kind's own forbidden patterns and those of its language that apply to it (modes text and lint)
    text_rules: list[TextRule] = field(default_factory=list)
    # Glob templates: {block} is replaced per block, and each such block must hold a matching file (mode cover)
    required_globs: list[str] = field(default_factory=list)


@dataclass
class SourceFile:
    repo: str
    rel_path: str
    abs_path: Path
    language: str
    kind: KindSpec | None
    block: str | None
    package: str | None
    raw_imports: list[str]
    can_wire_impl: bool = False
    extra_may_import_kinds: set[str] = field(default_factory=set)
    allow_impure: bool = False
    allow_patterns: bool = False
    # Globs of the exemptions that let this file import more than its kind may: its imports count for no block cycle
    import_exemptions: list[str] = field(default_factory=list)


@dataclass
class Violation:
    mode: str
    rule: str
    file: str
    detail: str
    # Stands for detail in the key when detail holds a measured or host-bound value: the same finding keeps its key
    key_detail: str | None = None

    def key(self) -> str:
        return f"{self.mode}|{self.rule}|{self.file}|{self.detail if self.key_detail is None else self.key_detail}"

    def format(self) -> str:
        return f"[{self.mode}:{self.rule}] {self.file}: {self.detail}"


@dataclass(frozen=True)
class GateSpec:
    name: str
    command: list[str]
    root: Path


# ---------------------------------------------------------------------------
# Config loading & discovery
# ---------------------------------------------------------------------------

def config_error(message: str) -> NoReturn:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


def load_config(config_path: Path) -> tuple[dict[str, Any], dict[str, Path]]:
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        config_error(f"failed to read config {config_path}: {exc}")

    ver = raw.get("config_version")
    if ver != SUPPORTED_CONFIG_VERSION:
        config_error(f"unsupported config_version {ver!r} (expected {SUPPORTED_CONFIG_VERSION})")

    base = config_path.parent
    repos: dict[str, Path] = {}
    for alias, rel in raw.get("repos", {}).items():
        repos[alias] = (base / rel).resolve()
    return raw, repos


def require_repo(repos: dict[str, Path], alias: str | None) -> Path:
    """Root of a configured repo; an unknown alias or a missing dir is a config error (exit 2)."""
    root = repos.get(alias)
    if root is None or not root.exists():
        config_error(f"repo {alias!r} does not exist: {root}")
    return root


def config_regex(pattern: str, at: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern)
    except re.error as exc:
        config_error(f"{at}: pattern /{pattern}/ does not compile: {exc}")


def parse_impure_imports(raw: Any, where: str) -> list[re.Pattern[str]]:
    # A bare string would be read as a list of one-letter patterns
    if not isinstance(raw, list) or not all(isinstance(p, str) and p for p in raw):
        config_error(f"{where} must be a list of non-empty regex strings")
    return [config_regex(p, f"{where}[{i}]") for i, p in enumerate(raw)]


TEXT_SCOPES = ("all", "pure", "api")


def parse_text_rules(raw_rules: Any, where: str, scoped: bool) -> list[TextRule]:
    """The forbidden_patterns of a kind (scoped False) or of a language (scoped True); a bad entry exits 2."""
    if not isinstance(raw_rules, list):
        config_error(f"{where} must be a list")
    rules: list[TextRule] = []
    for i, raw in enumerate(raw_rules):
        at = f"{where}[{i}]"
        if not isinstance(raw, dict):
            config_error(f"{at} must be an object with pattern and message")
        pattern, message = raw.get("pattern"), raw.get("message")
        if not isinstance(pattern, str) or not pattern:
            config_error(f"{at} has no pattern")
        if not isinstance(message, str) or not message:
            config_error(f"{at} has no message (pattern /{pattern}/)")
        if "in" in raw and not scoped:
            config_error(f"{at} (pattern /{pattern}/): 'in' is for a language's patterns only")
        raw_scope = raw.get("in", "all")
        scopes = tuple(raw_scope) if isinstance(raw_scope, list) else (raw_scope,)
        if not scopes or any(scope not in TEXT_SCOPES for scope in scopes):
            config_error(f"{at} (pattern /{pattern}/): 'in' must be pure, api or all, or a list of them, not {raw_scope!r}")
        lint = raw.get("lint", False)
        if not isinstance(lint, bool):
            config_error(f"{at} (pattern /{pattern}/): 'lint' must be true or false, not {lint!r}")
        rules.append(TextRule(pattern=config_regex(pattern, at), message=message, scopes=scopes, lint=lint))
    return rules


def has_lint_pattern(config: dict[str, Any]) -> bool:
    holders = [*config.get("languages", {}).values(), *config.get("kinds", [])]
    return any(rule.get("lint", False) for holder in holders for rule in holder.get("forbidden_patterns", []))


def parse_import_extension_map(raw: Any, where: str) -> None:
    """A language's import_extension_map: each key an extension, each value a non-empty list of extensions, all with their dot."""
    # Without its dot an extension matches no import, or names no file, without a word
    valid = isinstance(raw, dict) and all(
        isinstance(v, list) and v and all(isinstance(e, str) and e.startswith(".") for e in (k, *v))
        for k, v in raw.items()
    )
    if not valid:
        config_error(f"{where} must map each written extension to a non-empty list of source extensions, each with its dot")


def parse_kinds(raw_kinds: list[dict[str, Any]], raw_languages: dict[str, Any] | None = None) -> list[KindSpec]:
    language_rules = {
        lname: parse_text_rules(lcfg.get("forbidden_patterns", []), f"languages.{lname}.forbidden_patterns", scoped=True)
        for lname, lcfg in (raw_languages or {}).items()
    }
    language_impure = {
        lname: parse_impure_imports(lcfg.get("impure_imports", []), f"languages.{lname}.impure_imports")
        for lname, lcfg in (raw_languages or {}).items()
    }
    for lname, lcfg in (raw_languages or {}).items():
        parse_import_extension_map(lcfg.get("import_extension_map", {}), f"languages.{lname}.import_extension_map")
    specs: list[KindSpec] = []
    for k in raw_kinds:
        for key in ("name", "language", "repo"):
            if key not in k:
                config_error(f"kind '{k.get('name')}' has no {key}")
        if k["language"] not in (raw_languages or {}):
            config_error(f"kind '{k['name']}' names the unknown language {k['language']!r}")
        file_rules = []
        for fr in k.get("file_rules", []):
            file_rules.append({
                "when_not_matching": [compile_glob(g) for g in fr.get("when_not_matching", [])],
                "forbidden_blocks": [re.compile(r) for r in fr.get("forbidden_blocks", [])],
                "forbidden_kinds": set(fr.get("forbidden_kinds", [])),
            })
        pure = bool(k.get("pure", False))
        is_api = bool(k.get("is_api", False))
        text_rules = parse_text_rules(k.get("forbidden_patterns", []), f"kind '{k['name']}' forbidden_patterns", scoped=False)
        text_rules += [
            r for r in language_rules.get(k["language"], [])
            if "all" in r.scopes or ("pure" in r.scopes and pure) or ("api" in r.scopes and is_api)
        ]
        required = k.get("required_globs", [])
        if not isinstance(required, list) or not all(isinstance(g, str) and g for g in required):
            config_error(f"kind '{k['name']}' required_globs must be a list of non-empty glob strings")
        for glob in required:
            if k.get("block_regex") and "{block}" not in glob:
                config_error(f"kind '{k['name']}' required_globs entry '{glob}' has no {{block}}, but the kind has a block_regex")
        specs.append(
            KindSpec(
                name=k["name"],
                repo=k["repo"],
                language=k["language"],
                globs=[compile_glob(g) for g in k.get("globs", [])],
                block_regex=re.compile(k["block_regex"]) if k.get("block_regex") else None,
                has_api_dir=bool(k.get("has_api_dir", False)),
                is_api=is_api,
                may_import_kinds=set(k.get("may_import_kinds", [])),
                may_import_same_kind_other_block=bool(k.get("may_import_same_kind_other_block", True)),
                can_wire_impl=bool(k.get("can_wire_impl", False)),
                forbidden_imports=[re.compile(r) for r in k.get("forbidden_imports", [])],
                forbidden_blocks=[re.compile(r) for r in k.get("forbidden_blocks", [])],
                file_rules=file_rules,
                pure=pure,
                impure_imports=language_impure.get(k["language"], []) if pure else [],
                text_rules=text_rules,
                required_globs=required,
            )
        )
    return specs


def load_baseline(config: dict[str, Any], config_path: Path) -> set[str]:
    bf = config.get("baseline_file")
    if not bf:
        return set()
    p = (config_path.parent / bf).resolve()
    if not p.exists():
        config_error(f"baseline_file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("baseline_file must contain a JSON list of violation keys")
        return {str(x) for x in data}
    except Exception as exc:
        config_error(f"invalid baseline_file {p}: {exc}")


_IMPORT_COMMENT = re.compile(r"#[^\n]*")
_IMPORT_NOISE = re.compile(r"[()\\]")
_IMPORT_ALIAS = re.compile(r"\s+as\s+\w+$")


def _import_items(text: str) -> list[str]:
    """The items of the comma list of an import statement, without brackets, line joins, `#` comments and aliases."""
    items = (_IMPORT_ALIAS.sub("", item.strip()) for item in _IMPORT_NOISE.sub(" ", _IMPORT_COMMENT.sub("", text)).split(","))
    return [item for item in items if item]


def raw_imports_of(match: re.Match[str]) -> list[str]:
    """The raw imports that one match of an import regex names (the config format says how its groups are read)."""
    groups = match.re.groupindex
    if "list" in groups:
        return _import_items(match.group("list"))
    module = match.group("module") if "module" in groups else match.group(1)
    if "names" not in groups:
        return [module]
    joint = "" if module.endswith(".") else "."
    names = _import_items(match.group("names"))
    return [module if name == "*" else f"{module}{joint}{name}" for name in names] or [module]


def dir_globs(exclude_globs: Iterable[str]) -> list[re.Pattern[str]]:
    """Patterns of the dirs whose whole content the exclude globs name (`<dir>/**`): a walk need not enter them."""
    return [compile_glob(g[:-len("/**")]) for g in exclude_globs if g.endswith("/**")]


def _language_of(rel: str, names: Iterable[str], languages: dict[str, Any]) -> str | None:
    """The language of `names` that lists the path; None when none has its extension or the first that has excludes it."""
    for lname in sorted(names):
        if Path(rel).suffix in languages[lname]["extensions"]:
            return None if match_any_glob(rel, languages[lname]["excludes"]) else lname
    return None


def _place_of(rel: str, repo: str, language: str | None, kinds: list[KindSpec]) -> tuple[KindSpec | None, str | None]:
    """The first kind whose globs match the path, and its block there; none for a path of no kind."""
    for k in kinds:
        if k.repo == repo and k.language == language and match_any_glob(rel, k.globs):
            m = k.block_regex.search(rel) if k.block_regex is not None else None
            if m is None:
                return k, k.name
            return k, m.groupdict().get("block") or (m.group(1) if m.lastindex else k.name)
    return None, None


def _language_globs(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """What _language_of reads of each language."""
    return {
        lname: {
            "extensions": set(lcfg.get("extensions", [])),
            "excludes": [compile_glob(g) for g in lcfg.get("exclude_globs", [])],
        }
        for lname, lcfg in config.get("languages", {}).items()
    }


def discover_files(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
) -> list[SourceFile]:
    languages = config.get("languages", {})
    exemptions = [
        (
            e["glob"],
            compile_glob(e["glob"]),
            bool(e.get("can_wire_impl", False)),
            set(e.get("may_import_kinds", [])),
            bool(e.get("allow_impure", False)),
            bool(e.get("allow_patterns", False)),
        )
        for e in config.get("exemptions", [])
    ]

    # Precompile language settings
    lang_meta = _language_globs(config)
    for lname, lcfg in languages.items():
        lang_meta[lname] |= {
            "exclude_dirs": dir_globs(lcfg.get("exclude_globs", [])),
            "pkg_re": re.compile(lcfg["package_regex"], re.M) if lcfg.get("package_regex") else None,
            "imp_res": [re.compile(r, re.M) for r in lcfg.get("import_regexes", [])],
        }

    # Which (repo, language) pairs are active?
    repo_langs: dict[str, set[str]] = {}
    for k in kinds:
        repo_langs.setdefault(k.repo, set()).add(k.language)

    discovered: list[SourceFile] = []
    for repo_alias, active_langs in repo_langs.items():
        repo_root = require_repo(repos, repo_alias)
        # A dir is left out unread only when every language of the repo excludes it
        for rel in _walk_repo(repo_root, lambda d: all(match_any_glob(d, lang_meta[lname]["exclude_dirs"]) for lname in active_langs)):
            matched_lang = _language_of(rel, active_langs, lang_meta)
            if matched_lang is None:
                continue
            matched_kind, block = _place_of(rel, repo_alias, matched_lang, kinds)

            abs_p = repo_root / rel
            text = abs_p.read_text(encoding="utf-8", errors="replace")
            lm = lang_meta[matched_lang]
            pkg_m = lm["pkg_re"].search(text) if lm["pkg_re"] else None
            package = pkg_m.group(1) if pkg_m else None
            raw_imports: list[str] = []
            for imp_re in lm["imp_res"]:
                for im in imp_re.finditer(text):
                    raw_imports.extend(raw_imports_of(im))

            can_wire = matched_kind.can_wire_impl if matched_kind else False
            extra_kinds: set[str] = set()
            allow_impure = False
            allow_patterns = False
            import_exemptions: list[str] = []
            for ex_glob, ex_re, ex_wire, ex_kinds, ex_impure, ex_patterns in exemptions:
                if ex_re.match(rel):
                    if ex_kinds or (ex_wire and not (matched_kind and matched_kind.can_wire_impl)):
                        import_exemptions.append(ex_glob)
                    if ex_wire:
                        can_wire = True
                    extra_kinds |= ex_kinds
                    if ex_impure:
                        allow_impure = True
                    if ex_patterns:
                        allow_patterns = True

            discovered.append(
                SourceFile(
                    repo=repo_alias,
                    rel_path=rel,
                    abs_path=abs_p,
                    language=matched_lang,
                    kind=matched_kind,
                    block=block,
                    package=package,
                    raw_imports=raw_imports,
                    can_wire_impl=can_wire,
                    extra_may_import_kinds=extra_kinds,
                    allow_impure=allow_impure,
                    allow_patterns=allow_patterns,
                    import_exemptions=import_exemptions,
                )
            )
    return discovered


# ---------------------------------------------------------------------------
# Mode: cover
# ---------------------------------------------------------------------------

def run_cover(files: list[SourceFile]) -> list[Violation]:
    violations: list[Violation] = []
    for sf in files:
        if sf.kind is None:
            violations.append(
                Violation(
                    mode="cover",
                    rule="uncovered-file",
                    file=sf.rel_path,
                    detail=f"source file ({sf.language}) matches no configured block kind",
                )
            )
    return violations


def kinds_without_file(config: dict[str, Any], kinds: list[KindSpec], files: list[SourceFile]) -> list[str]:
    """The kinds that no listed file and no virtual package belongs to, in config order: a note, never a finding."""
    used = {sf.kind.name for sf in files if sf.kind is not None}
    for lcfg in config.get("languages", {}).values():
        used |= {vinfo["kind"] for vinfo in lcfg.get("virtual_packages", {}).values()}
    return [k.name for k in kinds if k.name not in used]


def _block_pattern(template: str, block: str) -> re.Pattern[str]:
    """The required_globs entry compiled for one block, whose name counts literally also when it holds glob characters."""
    # NUL, which no path holds, keeps the place of the name while the glob is compiled
    return re.compile(compile_glob(template.replace("{block}", "\0")).pattern.replace("\0", re.escape(block)))


def run_required_files(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
    files: list[SourceFile],
) -> list[Violation]:
    """Mode cover: each block of a kind with required_globs holds a file matching every glob, else one finding each."""
    required_kinds = {k.name: k for k in kinds if k.required_globs}
    if not required_kinds:
        return []
    present = sorted({(sf.block, sf.kind.name) for sf in files if sf.kind is not None and sf.kind.name in required_kinds})
    if not present:
        return []
    excludes = all_exclude_globs(config)
    violations: list[Violation] = []
    for block, kind_name in present:
        kind = required_kinds[kind_name]
        for template in sorted(set(kind.required_globs)):
            pattern = _block_pattern(template, block)
            if not any(pattern.match(rel) for rel in _list_repo_files(require_repo(repos, kind.repo), excludes)):
                violations.append(
                    Violation(
                        mode="cover",
                        rule="block-without-required-file",
                        file=block,
                        detail=f"block '{block}' of kind '{kind.name}' has no file matching '{template.replace('{block}', block)}'",
                    )
                )
    return violations


# ---------------------------------------------------------------------------
# Modes: text and lint
# ---------------------------------------------------------------------------

def run_text(files: list[SourceFile], mode: str) -> list[Violation]:
    """Findings of the forbidden patterns of `mode` (text or lint): one per (pattern, stripped line text) in a file,
    with no line number in the key."""
    violations: list[Violation] = []
    for sf in files:
        if sf.kind is None or sf.allow_patterns:
            continue
        # Files without an applicable pattern are not opened
        rules = [r for r in sf.kind.text_rules if r.lint == (mode == LINT_MODE)]
        if not rules:
            continue
        try:
            lines = sf.abs_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        reported: set[tuple[str, str]] = set()
        for line in lines:
            stripped = line.strip()
            for rule in rules:
                if rule.pattern.search(line) and (rule.pattern.pattern, stripped) not in reported:
                    reported.add((rule.pattern.pattern, stripped))
                    match = f"'{stripped}' (matched /{rule.pattern.pattern}/)"
                    violations.append(
                        Violation(
                            mode=mode,
                            rule="forbidden-pattern",
                            file=sf.rel_path,
                            detail=f"{rule.message}: {match}",
                            key_detail=match,  # the message is not in the key: rewording it keeps the known findings
                        )
                    )
    return violations


# ---------------------------------------------------------------------------
# Mode: deps
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TargetInfo:
    block: str
    kind_name: str
    has_api_dir: bool
    is_api: bool


def _find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Tarjan SCC to deterministically report all cycles of length >= 2."""
    index = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    cycles: list[list[str]] = []

    def strongconnect(node: str) -> None:
        nonlocal index
        indices[node] = index
        lowlink[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)

        for nxt in sorted(graph.get(node, ())):
            if nxt not in indices:
                strongconnect(nxt)
                lowlink[node] = min(lowlink[node], lowlink[nxt])
            elif nxt in on_stack:
                lowlink[node] = min(lowlink[node], indices[nxt])

        if lowlink[node] == indices[node]:
            scc: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                scc.append(w)
                if w == node:
                    break
            if len(scc) > 1:
                cycles.append(sorted(scc))

    for n in sorted(graph.keys()):
        if n not in indices:
            strongconnect(n)
    return cycles


def _cycle_text(blocks: list[str]) -> str:
    return " -> ".join([*blocks, blocks[0]])


def _block_graph(
    resolved: list[tuple[SourceFile, str, set[TargetInfo]]],
) -> tuple[dict[str, set[str]], dict[tuple[str, str], set[str]]]:
    """The imports between blocks: the graph that the cycle check reads, and each edge that only exempted files make, with
    the globs of their exemptions."""
    graph: dict[str, set[str]] = {}
    exempted: dict[tuple[str, str], set[str]] = {}
    for sf, _raw_imp, targets in resolved:
        for tgt in targets:
            if tgt.block == sf.block:
                continue
            if sf.import_exemptions:
                exempted.setdefault((sf.block, tgt.block), set()).update(sf.import_exemptions)
            else:
                graph.setdefault(sf.block, set()).add(tgt.block)
    return graph, {edge: globs for edge, globs in exempted.items() if edge[1] not in graph.get(edge[0], ())}


def hidden_cycles(config: dict[str, Any], kinds: list[KindSpec], files: list[SourceFile]) -> list[dict[str, list[str]]]:
    """The block cycles that only imports of exempted files close or widen, each with these exemptions: a note, never a
    finding."""
    graph, exempted = _block_graph(resolve_imports(config, files, kinds)[0])
    found = _find_cycles(graph)
    whole = {block: set(targets) for block, targets in graph.items()}
    for block, target in exempted:
        whole.setdefault(block, set()).add(target)
    return [
        {"blocks": cyc, "exemptions": sorted({g for edge, globs in exempted.items() if set(edge) <= set(cyc) for g in globs})}
        for cyc in _find_cycles(whole)
        if cyc not in found
    ]


def _is_relative(raw_imp: str) -> bool:
    return raw_imp in (".", "..") or raw_imp.startswith(("./", "../"))


def _alias_of(raw_imp: str, lcfg: dict[str, Any]) -> str | None:
    # Longest prefix wins, so a narrower alias overrides a broader one it sits inside
    return max((p for p in lcfg.get("aliases", {}) if raw_imp.startswith(p)), key=len, default=None)


def _path_base(raw_imp: str, importer_rel: str, lcfg: dict[str, Any]) -> str | None:
    """The path in the repo that a file-path import names, as written; None when it is external or leaves the repo."""
    if _is_relative(raw_imp):
        base = posixpath.join(posixpath.dirname(importer_rel), raw_imp)
    else:
        prefix = _alias_of(raw_imp, lcfg)
        if prefix is None:
            return None
        # The rest is relative to the alias dir, also when the prefix was written without its trailing slash
        base = posixpath.join(lcfg["aliases"][prefix], raw_imp[len(prefix):].lstrip("/"))
    base = posixpath.normpath(base)
    return None if base == ".." or base.startswith(("../", "/")) else base


def _path_candidates(base: str, lcfg: dict[str, Any]) -> list[str]:
    """The files that may answer an import of `base`, in the order in which they win."""
    exts: list[str] = lcfg.get("extensions", [])
    candidates = [base] + [base + ext for ext in exts]
    for name in lcfg.get("index_names", []):
        # normpath: joined to the repo root, ".", the name would read "./index"
        candidates += [posixpath.normpath(posixpath.join(base, name)) + ext for ext in exts]
    # Mapped names come last, so a covered file under the written name wins (TypeScript imports './foo.js' for foo.ts)
    stem, written_ext = posixpath.splitext(base)
    return candidates + [stem + src_ext for src_ext in lcfg.get("import_extension_map", {}).get(written_ext, [])]


def _resolve_path_import(
    raw_imp: str,
    importer_rel: str,
    lcfg: dict[str, Any],
    ridx: Mapping[str, Target],
) -> Target | None:
    """Return the covered file that a file-path import names, or None when it is external or names none."""
    base = _path_base(raw_imp, importer_rel, lcfg)
    if base is None:
        return None
    return next((ridx[cand] for cand in _path_candidates(base, lcfg) if cand in ridx), None)


def _resolve_module_import(
    raw_imp: str,
    importer_rel: str,
    lcfg: dict[str, Any],
    fidx: Mapping[str, Target | None],
) -> Target | None:
    """Return the covered file that a dotted module import names, or None when it is external or names a file of no kind.

    `fidx` holds every file of the repo that the check lists, a file of no kind as None: the longest prefix of the
    import that is a file decides, so `a.b.name` is the module a.b, and a module of no kind is never taken for its package.
    """
    exts: list[str] = lcfg.get("extensions", [])
    index_names: list[str] = lcfg.get("index_names", [])
    dots = len(raw_imp) - len(raw_imp.lstrip("."))
    parts = [part for part in raw_imp[dots:].split(".") if part]
    if dots:
        base = posixpath.dirname(importer_rel)
        for _ in range(dots - 1):
            if not base:
                return None
            base = posixpath.dirname(base)
        bases, shortest = [base], 0  # no part left: the package itself
    else:
        bases, shortest = [root.strip("/") for root in lcfg.get("module_roots", [""])], 1
    for cut in range(len(parts), shortest - 1, -1):
        for base in bases:
            stem = posixpath.join(base, *parts[:cut])
            candidates = [stem + ext for ext in exts] if cut else []
            candidates += [posixpath.join(stem, name) + ext for name in index_names for ext in exts]
            for cand in candidates:
                if cand in fidx:
                    return fidx[cand]
    return None


def _resolve_import(
    raw_imp: str,
    sf: SourceFile,
    lcfg: dict[str, Any],
    packages: Mapping[str, set[Target]],
    covered: Mapping[str, Target],
    listed: Mapping[str, Target | None],
) -> set[Target]:
    """What one import names, by its language's resolver, in the indexes of the importing file's repo: `packages` by package
    name, `covered` and `listed` by path (`listed`: a file of no kind too). Empty when the import is external."""
    resolver = lcfg.get("resolver", "package")
    if resolver == "package":
        root_pkg = lcfg.get("root_package", "")
        if not root_pkg or raw_imp == root_pkg or raw_imp.startswith(root_pkg + "."):
            # Strip trailing .* if wildcard import
            cleaned = raw_imp[:-2] if raw_imp.endswith(".*") else raw_imp
            parts = cleaned.split(".")
            # Walk longest prefix matching a known package (handles nested static imports and root-package files)
            for cut in range(len(parts), 0, -1):
                cand = ".".join(parts[:cut])
                if cand in packages:
                    return set(packages[cand])
        return set()
    if resolver == "include":
        if raw_imp.startswith('"') and raw_imp.endswith('"'):
            inc_rel = raw_imp[1:-1]
            # Relative to current file dir, then to configured include_roots
            for base in (Path(sf.rel_path).parent, *map(Path, lcfg.get("include_roots", []))):
                norm = os.path.normpath((base / inc_rel).as_posix()).replace("\\", "/")
                if norm in covered:
                    return {covered[norm]}
        return set()
    if resolver == "path":
        hit = _resolve_path_import(raw_imp, sf.rel_path, lcfg, covered)
    else:
        hit = _resolve_module_import(raw_imp, sf.rel_path, lcfg, listed)
    return set() if hit is None else {hit}


def resolve_imports(
    config: dict[str, Any],
    files: list[SourceFile],
    kinds: list[KindSpec],
) -> tuple[list[tuple[SourceFile, str, set[TargetInfo]]], dict[str, bool]]:
    """Resolve each raw import of the covered files to its internal targets.

    Returns one (file, raw import, targets) row per covered file and raw import,
    in file order; targets is empty when the import is external. Also returns
    the blocks that have an api/ dir.
    """
    languages = config.get("languages", {})
    kind_by_name = {k.name: k for k in kinds}

    # Build lookup indexes
    # 1. package -> set[TargetInfo] (per repo, language)
    pkg_index: dict[tuple[str, str], dict[str, set[TargetInfo]]] = {}
    # 2. rel_path -> TargetInfo (per repo)
    path_index: dict[str, dict[str, TargetInfo]] = {}
    # 3. block -> has_api_dir (True if ANY kind mapping to that block has has_api_dir=True)
    block_has_api: dict[str, bool] = {}
    # 4. rel_path -> TargetInfo, or None for a file of no kind (per repo): the module resolver
    file_index: dict[str, dict[str, TargetInfo | None]] = {}

    for sf in files:
        if sf.kind is None or sf.block is None:
            continue
        if sf.kind.has_api_dir:
            block_has_api[sf.block] = True

    for sf in files:
        if sf.kind is None or sf.block is None:
            # Record uncovered packages as empty sets so imports into them do not
            # fall back to a shorter ancestor package (e.g. root_package shell).
            if sf.package:
                pkg_index.setdefault((sf.repo, sf.language), {}).setdefault(sf.package, set())
            file_index.setdefault(sf.repo, {})[sf.rel_path] = None
            continue
        ti = TargetInfo(
            block=sf.block,
            kind_name=sf.kind.name,
            has_api_dir=block_has_api.get(sf.block, False),
            is_api=sf.kind.is_api,
        )
        path_index.setdefault(sf.repo, {})[sf.rel_path] = ti
        file_index.setdefault(sf.repo, {})[sf.rel_path] = ti
        if sf.package:
            pkg_index.setdefault((sf.repo, sf.language), {}).setdefault(sf.package, set()).add(ti)

    # Register virtual packages (e.g. build-generated resource packages)
    for lname, lcfg in languages.items():
        for vpkg, vinfo in lcfg.get("virtual_packages", {}).items():
            vkind = kind_by_name.get(vinfo["kind"])
            ti = TargetInfo(
                block=vinfo["block"],
                kind_name=vinfo["kind"],
                has_api_dir=bool(vkind.has_api_dir) if vkind else False,
                is_api=bool(vinfo.get("is_api", vkind.is_api if vkind else False)),
            )
            for repo_alias in config.get("repos", {}):
                pkg_index.setdefault((repo_alias, lname), {}).setdefault(vpkg, set()).add(ti)

    resolved: list[tuple[SourceFile, str, set[TargetInfo]]] = []
    for sf in files:
        if sf.kind is None or sf.block is None:
            continue
        lcfg = languages[sf.language]
        resolver = lcfg.get("resolver", "package")
        if resolver not in ("package", "include", "path", "module"):
            config_error(f"language {sf.language!r}: unknown resolver {resolver!r}")
        for raw_imp in sf.raw_imports:
            targets = _resolve_import(
                raw_imp, sf, lcfg, pkg_index.get((sf.repo, sf.language), {}), path_index.get(sf.repo, {}), file_index.get(sf.repo, {})
            )
            resolved.append((sf, raw_imp, targets))
    return resolved, block_has_api


def _names_unlisted_file(base: str, root: Path, lcfg: dict[str, Any]) -> bool:
    """True when `base` is a file that the check does not list on purpose: an excluded one (build output may be absent), one
    that is there and that git ignores, a declaration file, a script or another file beside the language's extensions; or
    one of no kind, which mode cover reports."""
    if any(match_any_glob(cand, [compile_glob(g) for g in lcfg.get("exclude_globs", [])]) for cand in _path_candidates(base, lcfg)):
        return True
    exts, ext_map = lcfg.get("extensions", []), lcfg.get("import_extension_map", {})
    unlisted = {
        **lcfg,
        "extensions": [*exts, *(".d" + ext for ext in exts), *ext_map],
        "import_extension_map": {written: [*found, *(".d" + ext for ext in found)] for written, found in ext_map.items()},
    }
    return any((root / cand).is_file() for cand in _path_candidates(base, unlisted))


@functools.lru_cache(maxsize=None)
def _repo_packages(root: Path, exclude_globs: tuple[str, ...]) -> dict[str, str]:
    """Package name -> its package.json, for each one in the repo outside the exclude globs (node_modules is excluded)."""
    packages: dict[str, str] = {}
    for rel in _list_repo_files(root, exclude_globs):
        if posixpath.basename(rel) == "package.json":
            try:
                manifest = json.loads((root / rel).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(manifest, dict) and isinstance(manifest.get("name"), str):
                packages.setdefault(manifest["name"], rel)
    return packages


def _unresolved_imports(
    config: dict[str, Any],
    repos: dict[str, Path],
    resolved: list[tuple[SourceFile, str, set[TargetInfo]]],
) -> list[Violation]:
    """One finding per file and import by alias or by the name of a package of the repo that leads to no file: read as a
    third-party package, it would pass every rule. A relative import is left to the compiler: one that names no file is
    text in a string or a comment."""
    findings: dict[tuple[str, str], Violation] = {}
    for sf, raw_imp, targets in resolved:
        lcfg = config["languages"][sf.language]
        if targets or lcfg.get("resolver") != "path" or _is_relative(raw_imp):
            continue
        root = repos[sf.repo]
        prefix, base = _alias_of(raw_imp, lcfg), _path_base(raw_imp, sf.rel_path, lcfg)
        if base is not None and _names_unlisted_file(base, root, lcfg):
            continue
        # Up to a slash only: the alias '@' or 'ui' also begins the names of foreign packages ('@scope/kit', 'ui-kit')
        if base is not None and (prefix.endswith("/") or raw_imp[len(prefix):][:1] in ("", "/")):
            why = (
                f"names no file, so no rule is checked on it: alias '{prefix}' makes it {base}; "
                "correct the path, or add an alias line that leads to the file"
            )
        else:
            name = "/".join(raw_imp.split("/")[:2 if raw_imp.startswith("@") else 1])
            manifest = _repo_packages(root, all_exclude_globs(config)).get(name)
            if manifest is None:
                continue
            why = (
                f"names a package of this repo ({manifest}) that no alias leads to, so no rule is checked on it: "
                "add its alias line to the config, or correct the path"
            )
        findings[(sf.rel_path, raw_imp)] = Violation(
            mode="deps",
            rule="unresolved-import",
            file=sf.rel_path,
            detail=f"import '{raw_imp}' {why}",
            key_detail=f"import '{raw_imp}'",  # an alias line that changes elsewhere keeps the known finding
        )
    return list(findings.values())


# A language with fewer covered files may well import nothing of its own
UNRESOLVED_MIN_FILES = 5


def _unresolved_languages(
    config: dict[str, Any],
    files: list[SourceFile],
    resolved: list[tuple[SourceFile, str, set[TargetInfo]]],
) -> list[Violation]:
    """One finding per language none of whose imports names a file of the project: the check then tests no boundary of
    it, whatever the kinds say (a placeholder left in root_package, a resolver that does not fit the language)."""
    imports: dict[str, int] = {}
    hits: dict[str, int] = {}
    for sf, _raw_imp, targets in resolved:
        imports[sf.language] = imports.get(sf.language, 0) + 1
        hits[sf.language] = hits.get(sf.language, 0) + bool(targets)
    findings: list[Violation] = []
    for lname in sorted(imports):
        covered = [sf for sf in files if sf.language == lname and sf.kind is not None and sf.block is not None]
        blocks = {sf.block for sf in covered}
        if hits[lname] or len(covered) < UNRESOLVED_MIN_FILES or len(blocks) < 2:
            continue
        resolver = config["languages"][lname].get("resolver", "package")
        findings.append(
            Violation(
                mode="deps",
                rule="nothing-resolved",
                file=f"language {lname}",
                detail=(
                    f"{imports[lname]} imports in {len(covered)} files of {len(blocks)} blocks, none names a file of the project: "
                    f"no boundary of this language is checked; fit its resolver settings to the code (resolver '{resolver}')"
                ),
                key_detail="no import names a file of the project",  # the counts are not in the key
            )
        )
    return findings


def run_deps(
    config: dict[str, Any],
    repos: dict[str, Path],
    files: list[SourceFile],
    kinds: list[KindSpec],
) -> list[Violation]:
    violations: list[Violation] = []
    # Checked per entry, matched or not: an exemption is an intended exception and must say why
    for ex in config.get("exemptions", []):
        reason = ex.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            violations.append(
                Violation(
                    mode="deps",
                    rule="exemption-without-reason",
                    file=ex["glob"],
                    detail="exemption has no reason: an intended exception says why",
                )
            )
    resolved, _ = resolve_imports(config, files, kinds)
    impure_reported: set[tuple[str, str]] = set()

    for sf, raw_imp, targets in resolved:
        k = sf.kind
        allowed_kinds = k.may_import_kinds | sf.extra_may_import_kinds

        # 1. Forbidden raw import/include patterns
        for forb in k.forbidden_imports:
            if forb.search(raw_imp):
                violations.append(
                    Violation(
                        mode="deps",
                        rule="forbidden-import",
                        file=sf.rel_path,
                        detail=f"kind '{k.name}' forbids import '{raw_imp}' (matched /{forb.pattern}/)",
                    )
                )

        # 1b. A pure kind forbids its language's impure imports; a repeated raw import is one finding
        if not sf.allow_impure and (sf.rel_path, raw_imp) not in impure_reported:
            hit = next((p for p in k.impure_imports if p.search(raw_imp)), None)
            if hit is not None:
                impure_reported.add((sf.rel_path, raw_imp))
                violations.append(
                    Violation(
                        mode="deps",
                        rule="impure-import",
                        file=sf.rel_path,
                        detail=f"pure kind '{k.name}' imports '{raw_imp}' (matched /{hit.pattern}/ of language '{sf.language}')",
                        key_detail=f"pure kind '{k.name}' imports '{raw_imp}'",  # which pattern hits first depends on the list's order
                    )
                )

        # 2. Internal target(s) of the import
        if not targets:
            continue

        reported_own_kinds: set[str] = set()
        for tgt in sorted(targets, key=lambda t: (t.block, t.kind_name, t.is_api)):
            if tgt.block == sf.block:
                # Same block: allowed, except an API file reaching the block's own internals
                # (one finding per target kind: a resolver may return several targets for one import)
                if k.is_api and not tgt.is_api and not sf.can_wire_impl and tgt.kind_name not in reported_own_kinds:
                    reported_own_kinds.add(tgt.kind_name)
                    violations.append(
                        Violation(
                            mode="deps",
                            rule="api-imports-impl",
                            file=sf.rel_path,
                            detail=f"API file of '{sf.block}' imports its own non-API internals (kind '{tgt.kind_name}') via '{raw_imp}'",
                        )
                    )
                continue

            # Rule: forbidden target blocks for this kind
            for fb in k.forbidden_blocks:
                if fb.search(tgt.block):
                    violations.append(
                        Violation(
                            mode="deps",
                            rule="forbidden-block",
                            file=sf.rel_path,
                            detail=f"kind '{k.name}' ({sf.block}) may not import block '{tgt.block}' via '{raw_imp}'",
                        )
                    )

            # Rule: per-file sub-rules within the kind
            fname = Path(sf.rel_path).name
            for fr in k.file_rules:
                if not match_any_glob(fname, fr["when_not_matching"]) and not match_any_glob(sf.rel_path, fr["when_not_matching"]):
                    for fb in fr["forbidden_blocks"]:
                        if fb.search(tgt.block):
                            violations.append(
                                Violation(
                                    mode="deps",
                                    rule="file-rule",
                                    file=sf.rel_path,
                                    detail=f"file in kind '{k.name}' may not import block '{tgt.block}' via '{raw_imp}'",
                                )
                            )
                    if tgt.kind_name in fr["forbidden_kinds"]:
                        violations.append(
                            Violation(
                                mode="deps",
                                rule="file-rule",
                                file=sf.rel_path,
                                detail=f"file in kind '{k.name}' may not import kind '{tgt.kind_name}' via '{raw_imp}'",
                            )
                        )

            # Rule: api/ boundary on has_api_dir blocks
            if tgt.has_api_dir and not tgt.is_api and not sf.can_wire_impl:
                violations.append(
                    Violation(
                        mode="deps",
                        rule="api-boundary",
                        file=sf.rel_path,
                        detail=f"cross-block import '{raw_imp}' reaches non-API internals of '{tgt.block}' (kind '{tgt.kind_name}')",
                    )
                )
                continue

            # Rule: peer-block same-kind restriction
            if tgt.kind_name == k.name and not k.may_import_same_kind_other_block and "*" not in allowed_kinds:
                violations.append(
                    Violation(
                        mode="deps",
                        rule="direction",
                        file=sf.rel_path,
                        detail=f"kind '{k.name}' ({sf.block}) may not import peer block '{tgt.block}' via '{raw_imp}'",
                    )
                )
                continue

            # Rule: kind direction (may_import_kinds)
            if "*" not in allowed_kinds and tgt.kind_name not in allowed_kinds:
                violations.append(
                    Violation(
                        mode="deps",
                        rule="direction",
                        file=sf.rel_path,
                        detail=f"kind '{k.name}' ({sf.block}) may not import kind '{tgt.kind_name}' ({tgt.block}) via '{raw_imp}'",
                    )
                )

    violations.extend(_unresolved_imports(config, repos, resolved))
    violations.extend(_unresolved_languages(config, files, resolved))

    # Cycle check across blocks
    for cyc in _find_cycles(_block_graph(resolved)[0]):
        violations.append(
            Violation(
                mode="deps",
                rule="cycle",
                file=_cycle_text(cyc),
                detail=f"block dependency cycle across {len(cyc)} blocks",
            )
        )

    return violations


# ---------------------------------------------------------------------------
# Mode: blocks (report only, always exit 0)
# ---------------------------------------------------------------------------

def run_blocks(
    config: dict[str, Any],
    files: list[SourceFile],
    kinds: list[KindSpec],
) -> dict[str, Any]:
    resolved, block_has_api = resolve_imports(config, files, kinds)
    blocks: dict[str, dict[str, Any]] = {}
    uncovered = 0
    covered = 0
    pure_files = 0
    for sf in files:
        if sf.kind is None or sf.block is None:
            uncovered += 1
            continue
        covered += 1
        if sf.kind.pure:
            pure_files += 1
        entry = blocks.setdefault(sf.block, {"kinds": set(), "files": 0, "imports": set(), "pure": True})
        entry["kinds"].add(sf.kind.name)
        entry["files"] += 1
        entry["pure"] = entry["pure"] and sf.kind.pure
    # Unlike the cycle graph, exemption files count: the blocks report shows every import in the tree
    for sf, _raw_imp, targets in resolved:
        for tgt in targets:
            if tgt.block != sf.block:
                blocks[sf.block]["imports"].add(tgt.block)
    return {
        "blocks": [
            {
                "block": name,
                "kinds": sorted(entry["kinds"]),
                "files": entry["files"],
                "has_api": block_has_api.get(name, False),
                "pure": entry["pure"],
                "imports": sorted(entry["imports"]),
            }
            for name, entry in sorted(blocks.items())
        ],
        "uncovered": uncovered,
        "pure_files": pure_files,
        "covered_files": covered,
        # Every file the check lists, a file of no kind too (kind and block null): what the review script cuts slices from
        "files": [
            {
                "path": sf.rel_path,
                "repo": sf.repo,
                "language": sf.language,
                "kind": sf.kind.name if sf.kind else None,
                "block": sf.block if sf.kind else None,
                "api": bool(sf.kind and sf.kind.is_api),
                "wires": bool(sf.kind and sf.kind.can_wire_impl),
            }
            for sf in files
        ],
    }


# ---------------------------------------------------------------------------
# Mode: cards
# ---------------------------------------------------------------------------

def all_exclude_globs(config: dict[str, Any]) -> tuple[str, ...]:
    """The exclude_globs of every language: cards and required files must not be met by build output."""
    return tuple(g for lcfg in config.get("languages", {}).values() for g in lcfg.get("exclude_globs", []))


def _rel_prefix(dirpath: str, repo_root: Path) -> str:
    """What a walked dir's file names need in front to be repo-relative paths: empty at the root."""
    rel = os.path.relpath(dirpath, repo_root).replace(os.sep, "/")
    return "" if rel == "." else f"{rel}/"


def _git_files(root: Path, *options: str) -> list[str] | None:
    """What `git ls-files` prints for the dir, relative to it; None where git is missing or the dir is in no work tree."""
    try:
        proc = subprocess.run(["git", "-C", str(root), "ls-files", "-z", *options], capture_output=True, env=child_env())
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return [os.fsdecode(rel) for rel in proc.stdout.split(b"\0") if rel]


@functools.lru_cache(maxsize=None)  # one git call per repo, however many lists a run asks for
def _ignored_by_git(root: Path) -> frozenset[str]:
    """The files and dirs below `root` that git ignores, an ignored dir without what it holds; none where git answers nothing."""
    listed = _git_files(root, "--others", "--ignored", "--exclude-standard", "--directory") or []
    # `./`: an outer repo ignores the root itself. The config names it all the same, and an empty list would pass every check
    return frozenset() if "./" in listed else frozenset(rel.removesuffix("/") for rel in listed)


def _walk_repo(repo_root: Path, leaves_out_dir: Callable[[str], bool]) -> Iterator[str]:
    """Every file of the repo that the check may read, by its path in the repo: the one listing of all modes."""
    ignored = set(_ignored_by_git(repo_root))
    for dirpath, dirnames, filenames in os.walk(repo_root):
        prefix = _rel_prefix(dirpath, repo_root)
        if prefix and ".git" in filenames:  # a submodule: the outer repo's git does not look into it
            ignored.update(prefix + rel for rel in _ignored_by_git(Path(dirpath)))
        dirnames[:] = sorted(own_dirs(dirpath, (d for d in dirnames if prefix + d not in ignored and not leaves_out_dir(prefix + d))))
        yield from (prefix + fname for fname in sorted(filenames) if prefix + fname not in ignored)


@functools.lru_cache(maxsize=None)  # cards, required files and watched docs ask for the same lists in one run
def _list_repo_files(repo_root: Path, exclude_globs: tuple[str, ...]) -> tuple[str, ...]:
    excludes = [compile_glob(g) for g in exclude_globs]
    exclude_dirs = dir_globs(exclude_globs)
    return tuple(rel for rel in _walk_repo(repo_root, lambda d: match_any_glob(d, exclude_dirs)) if not match_any_glob(rel, excludes))


def project_cards(config: dict[str, Any], repos: dict[str, Path]) -> list[str]:
    """The files of the docs repo that `cards.card_globs` names, relative to it, in path order; none without a cards section."""
    ccfg = config.get("cards", {})
    if not ccfg:
        return []
    card_globs = [compile_glob(g) for g in ccfg.get("card_globs", [])]
    return [rel for rel in _list_repo_files(require_repo(repos, ccfg.get("repo")), ()) if match_any_glob(rel, card_globs)]


def _include_findings(card_id: str, fm: dict[str, Any], profiles_dir: Path) -> list[Violation]:
    return [
        Violation(
            mode="cards",
            rule="unknown-include",
            file=card_id,
            detail=f"{include_id}: not a Markdown file of {profiles_dir.parent}",
            key_detail=include_id,
        )
        for include_id, path in card_includes(fm, profiles_dir)
        if path is None
    ]


def run_cards(config: dict[str, Any], repos: dict[str, Path], profiles_dir: Path) -> list[Violation]:
    violations: list[Violation] = []
    ccfg = config.get("cards", {})
    if not ccfg:
        return violations

    docs_repo = require_repo(repos, ccfg.get("repo"))
    code_repo = require_repo(repos, ccfg.get("code_repo"))

    code_files = _list_repo_files(code_repo, all_exclude_globs(config))
    docs_files = _list_repo_files(docs_repo, ())

    # 1. Size caps
    for glob_pat, cap_bytes in ccfg.get("size_caps", {}).items():
        pat = compile_glob(glob_pat)
        for rel in docs_files:
            if pat.match(rel):
                size = (docs_repo / rel).stat().st_size
                if size > int(cap_bytes):
                    violations.append(
                        Violation(
                            mode="cards",
                            rule="size-cap",
                            file=rel,
                            detail=f"size {size} B exceeds cap {cap_bytes} B",
                            key_detail=f"exceeds cap {cap_bytes} B",
                        )
                    )

    # 2. Dangling symlinks in rules_dir
    rules_dir_rel = ccfg.get("rules_dir")
    if rules_dir_rel:
        rules_dir = docs_repo / rules_dir_rel
        if rules_dir.exists():
            for entry in sorted(rules_dir.rglob("*")):
                if entry.is_symlink() and not entry.exists():
                    violations.append(
                        Violation(
                            mode="cards",
                            rule="dangling-symlink",
                            file=entry.relative_to(docs_repo).as_posix(),
                            detail=f"symlink target does not exist: {os.readlink(entry)}",
                        )
                    )

    # 3. Card paths: matching & disjointness
    ignore_overlap = set(ccfg.get("disjoint_ignore_cards", []))
    file_to_cards: dict[str, list[str]] = {}
    own_cards = project_cards(config, repos)

    for rel in own_cards:
        fm = parse_frontmatter((docs_repo / rel).read_text(encoding="utf-8", errors="replace"))
        paths = front_matter_list(fm, "paths")
        if not paths:
            continue
        violations.extend(_include_findings(rel, fm, profiles_dir))
        pats = [compile_glob(p) for p in paths]
        matched = [cf for cf in code_files if match_any_glob(cf, pats)]
        if not matched:
            violations.append(
                Violation(
                    mode="cards",
                    rule="empty-card",
                    file=rel,
                    detail=f"paths {paths} match no files in repo '{ccfg['code_repo']}'",
                )
            )
            continue
        bname = Path(rel).name
        if bname not in ignore_overlap and rel not in ignore_overlap:
            for cf in matched:
                file_to_cards.setdefault(cf, []).append(rel)

    # Report unintended overlaps (grouped by card pair for concise output)
    overlap_pairs: dict[tuple[str, str], list[str]] = {}
    for cf, clist in sorted(file_to_cards.items()):
        if len(clist) > 1:
            sc = sorted(clist)
            for i in range(len(sc)):
                for j in range(i + 1, len(sc)):
                    overlap_pairs.setdefault((sc[i], sc[j]), []).append(cf)

    for (c1, c2), sample_files in sorted(overlap_pairs.items()):
        violations.append(
            Violation(
                mode="cards",
                rule="overlapping-cards",
                file=f"{c1} <-> {c2}",
                detail=f"overlap on {len(sample_files)} file(s), e.g. {sample_files[0]}",
                key_detail="overlap",
            )
        )

    # 4. Profile cards take no part in the overlap check or the size caps, and one that matches no file is no finding:
    # a project may have no file of the language yet
    profiles = config.get("profiles", [])
    for name in profiles:
        if not (profiles_dir / name).is_dir():
            violations.append(
                Violation(
                    mode="cards",
                    rule="unknown-profile",
                    file=name,
                    detail=f"profile dir not found: {profiles_dir / name}",
                    key_detail="profile dir not found",
                )
            )
    for card_id, path in profile_cards(profiles_dir, profiles, own_cards):
        fm = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if front_matter_list(fm, "paths"):
            violations.extend(_include_findings(card_id, fm, profiles_dir))

    return violations


# ---------------------------------------------------------------------------
# Rule sets: the rule files rules/*-<name>.md, chosen by the config's `rule_sets`
# ---------------------------------------------------------------------------

def parse_rule_sets(config: dict[str, Any], rules_dir: Path) -> list[str]:
    """The names in `rule_sets`, in config order; exits 2 on one that no rule file belongs to."""
    names = config.get("rule_sets", [])
    if not isinstance(names, list) or not all(isinstance(name, str) and name for name in names):
        config_error("rule_sets must be a list of non-empty strings")
    files = [path.name for path in rules_dir.glob("*.md")] if names else []
    for name in names:
        if not any(file.endswith(f"-{name}.md") for file in files):
            config_error(f"rule_sets: {name!r} has no file *-{name}.md in {rules_dir}")
    return names


def _with_rule_sets(path: Path, rule_sets: list[str], rules_dir: Path) -> list[Path]:
    """The included file, then its part in each rule set when it is a rule file that has one."""
    if path.parent != rules_dir:
        return [path]
    parts = [rules_dir / f"{path.stem}-{name}.md" for name in rule_sets]
    return [path, *(part for part in parts if part.is_file())]


# ---------------------------------------------------------------------------
# Mode: cards-for (report only; not part of `all`)
# ---------------------------------------------------------------------------

def _paths_in_repos(source: str, repos: dict[str, Path]) -> dict[str, str]:
    """The source file's path in each repo that holds it, by alias (one repo may lie inside another); exits 2 when none does."""
    path = Path(source).resolve()
    found = {alias: path.relative_to(root).as_posix() for alias, root in repos.items() if path.is_relative_to(root)}
    if not found:
        config_error(f"{source}: in no repo of the config ({', '.join(str(root) for root in repos.values())})")
    return found


def _session_path(path: Path, skill_dir: Path) -> str:
    """The path as a session in the working directory names the file: relative, through the project's link, or absolute."""
    cwd = Path.cwd()
    if path.is_relative_to(cwd):
        return path.relative_to(cwd).as_posix()
    if path.is_relative_to(skill_dir) and (cwd / PROJECT_LINK).resolve() == skill_dir:
        return f"{PROJECT_LINK}/{path.relative_to(skill_dir).as_posix()}"
    return str(path)


def run_cards_for(
    config: dict[str, Any], repos: dict[str, Path], profiles_dir: Path, rule_sets: list[str], sources: list[str]
) -> list[str]:
    """The files to read before an edit of the source files: each matching card, then what it includes; each once."""
    rules_dir = profiles_dir.parent / "rules"
    rels = [rel for source in sources for rel in _paths_in_repos(source, repos).values()]
    own_cards = project_cards(config, repos)
    cards = [repos[config["cards"]["repo"]] / rel for rel in own_cards]
    cards += [path for _, path in profile_cards(profiles_dir, config.get("profiles", []), own_cards)]
    found: list[Path] = []
    for card in cards:
        fm = parse_frontmatter(card.read_text(encoding="utf-8", errors="replace"))
        patterns = [compile_glob(p) for p in front_matter_list(fm, "paths")]
        if any(match_any_glob(rel, patterns) for rel in rels):
            found.append(card)
            for _, path in card_includes(fm, profiles_dir):
                if path is not None:
                    found += _with_rule_sets(path, rule_sets, rules_dir)
    return [_session_path(path, profiles_dir.parent) for path in dict.fromkeys(found)]


# ---------------------------------------------------------------------------
# Mode: digest (report only; not part of `all`)
# ---------------------------------------------------------------------------

def _code_list(items: Iterable[str]) -> str:
    return ", ".join(f"`{item}`" for item in items)


def _importable(kind: dict[str, Any]) -> str:
    """What a kind may import from other blocks, as mode deps reads its keys."""
    allowed = kind.get("may_import_kinds", [])
    if "*" in allowed:
        return "anything"
    peers = kind.get("may_import_same_kind_other_block", True)
    return _code_list(name for name in allowed if peers or name != kind["name"]) or "nothing"


def _ban_line(kind: str, rule: dict[str, Any]) -> str | None:
    """One digest line for the forbidden blocks and kinds of a kind or of one of its file_rules; None when it has none."""
    bans = [f"{what} {_code_list(rule[key])}" for what, key in (("blocks", "forbidden_blocks"), ("kinds", "forbidden_kinds")) if rule.get(key)]
    if not bans:
        return None
    spared = rule.get("when_not_matching")
    files = f", a file that matches none of {_code_list(spared)}" if spared else ""
    return f"- `{kind}`{files}: {'; '.join(bans)}"


def format_digest(config: dict[str, Any]) -> str:
    lines = ["| Kind | Dirs | May import |", "|---|---|---|"]
    for kind in config.get("kinds", []):
        marks = [mark for key, mark in (("pure", "pure"), ("is_api", "API"), ("can_wire_impl", "wires")) if kind.get(key)]
        name = ", ".join([f"`{kind['name']}`", *marks])
        lines.append(f"| {name} | {_code_list(kind.get('globs', []))} | {_importable(kind)} |")
    # A kind has no forbidden_kinds of its own: may_import_kinds says it
    rules = [
        (kind["name"], rule)
        for kind in config.get("kinds", [])
        for rule in ({"forbidden_blocks": kind.get("forbidden_blocks")}, *kind.get("file_rules", []))
    ]
    bans = [line for name, rule in rules if (line := _ban_line(name, rule))]
    if bans:
        lines += ["", "Never imported from another block, whatever the table allows (a block by regex):", *bans]
    lines += ["", f"Rule sets: {_code_list(config.get('rule_sets', [])) or 'none'}"]
    wiring = [exemption["glob"] for exemption in config.get("exemptions", []) if exemption.get("can_wire_impl")]
    if wiring:
        lines += ["", f"May wire implementations: {_code_list(wiring)}"]
    named_docs = [glob for glob in config.get("cards", {}).get("watched_globs", []) if not re.search(r"[*?\[{]", glob)]
    if named_docs:
        lines += ["", f"Map: {_code_list(named_docs)}"]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Watched docs (shared by modes stale, stamp and status)
# ---------------------------------------------------------------------------

def _watched_front_matter(docs_repo: Path, rel: str, watched_globs: list[re.Pattern[str]]) -> dict[str, Any] | None:
    """Front matter of a watched doc (path matches cards.watched_globs, has checked and watch), else None."""
    if not match_any_glob(rel, watched_globs):
        return None
    fm = parse_frontmatter((docs_repo / rel).read_text(encoding="utf-8", errors="replace"))
    if not fm.get("checked") or not fm.get("watch"):
        return None
    return fm


def watched_docs(config: dict[str, Any], repos: dict[str, Path]) -> list[tuple[str, dict[str, Any]]]:
    """(repo-relative path, front matter) of each watched doc of the docs repo, in path order."""
    ccfg = config.get("cards", {})
    if not ccfg:
        return []
    docs_repo = require_repo(repos, ccfg.get("repo"))
    watched_globs = [compile_glob(g) for g in ccfg.get("watched_globs", [])]
    found: list[tuple[str, dict[str, Any]]] = []
    for rel in _list_repo_files(docs_repo, ()):
        fm = _watched_front_matter(docs_repo, rel, watched_globs)
        if fm is not None:
            found.append((rel, fm))
    return found


def doc_target_repo(fm: dict[str, Any], config: dict[str, Any], repos: dict[str, Path]) -> Path | None:
    """Repo that a watched doc's checked commit belongs to: its `repo:` alias (None when unknown), else cards.code_repo."""
    if "repo" not in fm:
        return require_repo(repos, config["cards"].get("code_repo"))
    return repos.get(fm["repo"]) if isinstance(fm["repo"], str) else None


UNKNOWN_DOC_REPO = "`repo:` names no configured repo"


# ---------------------------------------------------------------------------
# Mode: stale (report only, always exit 0)
# ---------------------------------------------------------------------------

def run_stale(config: dict[str, Any], repos: dict[str, Path]) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for rel, fm in watched_docs(config, repos):
        checked = fm["checked"]
        target_repo = doc_target_repo(fm, config, repos)
        if target_repo is None:
            reports.append({"card": rel, "checked": checked, "status": "error", "detail": UNKNOWN_DOC_REPO, "changed": []})
            continue
        proc = subprocess.run(
            # Paths as the watch globs name them: relative to the repo dir (it may lie below the git root), unquoted
            ["git", "-C", str(target_repo), "-c", "core.quotepath=off", "diff", "--name-only", "--relative",
             "--end-of-options", f"{checked}..HEAD"],
            capture_output=True,
            text=True,
            env=child_env(),
        )
        if proc.returncode != 0:
            reports.append({
                "card": rel,
                "checked": checked,
                "status": "error",
                "detail": proc.stderr.strip() or f"git diff failed for {checked}",
                "changed": [],
            })
            continue
        changed_all = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        wpats = [compile_glob(w) for w in front_matter_list(fm, "watch")]
        matched = [c for c in changed_all if match_any_glob(c, wpats)]
        if matched:
            reports.append({
                "card": rel,
                "checked": checked,
                "status": "stale",
                "changed": matched,
            })
    return reports


# ---------------------------------------------------------------------------
# Mode: refs (report only; not part of `all`)
# ---------------------------------------------------------------------------

@dataclass
class RefTarget:
    root: Path
    rel: str
    language: str | None
    kind: KindSpec | None
    block: str | None
    mention: re.Pattern[str]


def _mention_pattern(rel: str, lcfg: dict[str, Any]) -> re.Pattern[str]:
    """The path in a text, with or without its extension or a written one of import_extension_map; no part of a longer path
    below it or of a longer name. A path without a dir is a plain word: it needs its extension, and no dir before it."""
    stem, ext = posixpath.splitext(rel)
    exts = [ext, *(written for written, found in lcfg.get("import_extension_map", {}).items() if ext in found)]
    lead, optional = (r"(?<![\w.-])", "?") if "/" in rel else (r"(?<![\w./-])(?:\./)?", "")
    return re.compile(f"{lead}{re.escape(stem)}(?:{'|'.join(map(re.escape, exts))}){optional}(?![\\w/-]|\\.\\w)")


def _ref_target(config: dict[str, Any], repos: dict[str, Path], kinds: list[KindSpec], source: str) -> RefTarget:
    languages = _language_globs(config)
    places: list[RefTarget] = []
    for alias, rel in _paths_in_repos(source, repos).items():
        language = _language_of(rel, {k.language for k in kinds if k.repo == alias}, languages)
        kind, block = _place_of(rel, alias, language, kinds)
        mention = _mention_pattern(rel, config["languages"][language] if language else {})
        places.append(RefTarget(repos[alias], rel, language, kind, block, mention))
    # Several aliases may hold the path: the one whose kinds know it
    return max(places, key=lambda place: (place.kind is not None, place.language is not None))


_STATEMENT = re.compile(r"^[ \t]*(?:import|export)\b(\s+type\b(?!\s*(?:,|from\b)))?", re.M)


def _import_statements(sf: SourceFile, lcfg: dict[str, Any], raws: set[str]) -> tuple[set[int], bool]:
    """The lines of the statements that make these raw imports, and whether each of them imports types only."""
    text = sf.abs_path.read_text(encoding="utf-8", errors="replace")
    lines: set[int] = set()
    type_only = lcfg.get("resolver") == "path"
    for regex in lcfg.get("import_regexes", []):
        for match in re.finditer(regex, text, re.M):
            if raws.isdisjoint(raw_imports_of(match)):
                continue
            lines.update(range(text.count("\n", 0, match.start()) + 1, text.count("\n", 0, match.end()) + 2))
            # A match may be the last line of its statement (`} from './a'`): the type mark stands where that opens
            openings = list(_STATEMENT.finditer(text, 0, match.end())) if re.search(r"\bfrom\b", match.group()) else []
            type_only = type_only and bool(openings) and openings[-1].group(1) is not None
    return lines, type_only


def _imports_name_of(raws: set[str], package: str, target: Path) -> set[str]:
    """Of the raw imports from a package, those that this file of it may answer: all of it, or a name the file's text holds."""
    text = target.read_text(encoding="utf-8", errors="replace")
    names = {raw: raw[len(package) + 1:].split(".")[0] for raw in raws}
    return {raw for raw, name in names.items() if name in ("", "*") or re.search(rf"\b{re.escape(name)}\b", text)}


def _mentions(target: RefTarget, tracked: Iterable[Path], counted: dict[Path, set[int]]) -> list[str]:
    """`file:line` of each line that names the target, without the lines of its counted imports."""
    needle = posixpath.splitext(target.rel)[0].encode("utf-8")
    found: list[str] = []
    for path in tracked:
        try:
            # Bytes first: a NUL byte or invalid UTF-8 hides no file, and most files need no decoding
            if path.is_symlink() or needle not in path.read_bytes():
                continue
        except OSError:  # deleted in the working tree, or a submodule's dir
            continue
        shown = path.relative_to(target.root).as_posix() if path.is_relative_to(target.root) else str(path)
        lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
        found += [
            f"{shown}:{number}" for number, line in enumerate(lines, 1)
            if number not in counted.get(path, ()) and target.mention.search(line)
        ]
    return found


def _config_entries(config: dict[str, Any], baseline: set[str], target: RefTarget) -> list[str]:
    """The exemptions, the file rules of the file's kind and the known findings that match or name the file."""
    entries = [f"exemption `{e['glob']}`: {e.get('reason')}" for e in config.get("exemptions", []) if compile_glob(e["glob"]).match(target.rel)]
    names = (posixpath.basename(target.rel), target.rel)
    for kind in config.get("kinds", []):
        if target.kind is None or kind["name"] != target.kind.name:
            continue
        for rule in kind.get("file_rules", []):
            spared = [g for g in rule.get("when_not_matching", []) if any(compile_glob(g).match(name) for name in names)]
            if spared:
                entries.append(f"file rule of kind `{kind['name']}`, which spares it by {_code_list(spared)}")
    return entries + [f"known finding: {key}" for key in sorted(baseline) if target.mention.search(key)]


def run_refs(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
    files: list[SourceFile],
    baseline: set[str],
    sources: list[str],
) -> dict[str, Any]:
    targets = [_ref_target(config, repos, kinds, source) for source in sources]
    packages: dict[tuple[str, str], dict[str, set[str]]] = {}
    paths: dict[str, dict[str, str]] = {}
    for sf in files:
        paths.setdefault(sf.repo, {})[sf.rel_path] = sf.rel_path
        if sf.package:
            packages.setdefault((sf.repo, sf.language), {}).setdefault(sf.package, set()).add(sf.rel_path)
    package_of = {(repos[sf.repo], sf.rel_path): sf.package for sf in files}

    importers: list[list[dict[str, Any]]] = [[] for _ in targets]
    counted: list[dict[Path, set[int]]] = [{} for _ in targets]
    for sf in files:
        lcfg = config["languages"][sf.language]
        named = {
            raw: _resolve_import(raw, sf, lcfg, packages.get((sf.repo, sf.language), {}), paths[sf.repo], paths[sf.repo])
            for raw in set(sf.raw_imports)
        }
        for i, target in enumerate(targets):
            if repos[sf.repo] != target.root or sf.rel_path == target.rel:
                continue
            raws = {raw for raw, rels in named.items() if target.rel in rels}
            if raws and lcfg.get("resolver", "package") == "package":
                raws = _imports_name_of(raws, package_of[(target.root, target.rel)] or "", target.root / target.rel)
            if raws:
                counted[i][sf.abs_path], type_only = _import_statements(sf, lcfg, raws)
                importers[i].append({"path": sf.rel_path, "block": sf.block, "type_only": type_only})

    tracked: dict[Path, None] = {}
    not_searched: list[str] = []
    for root in dict.fromkeys(repos.values()):
        listed = _git_files(root)
        if listed is None:
            not_searched.append(str(root))
        else:
            tracked.update(dict.fromkeys(root / rel for rel in listed))
    docs = watched_docs(config, repos)
    return {
        "files": [
            {
                "path": target.rel,
                "exists": (target.root / target.rel).is_file(),
                "kind": target.kind.name if target.kind else None,
                "block": target.block,
                "api": bool(target.kind and target.kind.is_api),
                "block_has_api": any(
                    k.has_api_dir for k in (target.kind, *(sf.kind for sf in files if sf.block == target.block)) if k is not None
                ),
                "by_package": bool(target.language and config["languages"][target.language].get("resolver", "package") == "package"),
                "imported_by": importers[i],
                "watched_docs": [
                    rel for rel, fm in docs
                    if doc_target_repo(fm, config, repos) == target.root
                    and match_any_glob(target.rel, [compile_glob(w) for w in front_matter_list(fm, "watch")])
                ],
                "config": _config_entries(config, baseline, target),
                "named": _mentions(target, tracked, counted[i]),
            }
            for i, target in enumerate(targets)
        ],
        "not_searched": not_searched,
    }


def format_refs(report: dict[str, Any]) -> str:
    lines: list[str] = []
    for ref in report["files"]:
        head = ref["path"] + ("" if ref["exists"] else " (no such file: the place it would have)")
        if ref["kind"] is None:
            lines.append(f"{head}  of no kind")
        else:
            api = "yes" if ref["api"] else "no" if ref["block_has_api"] else "no (its block has none)"
            lines.append(f"{head}  kind={ref['kind']}  block={ref['block']}  api={api}")
        note = ", by package: each imports a name that this file holds; a file of the same package needs no import" if ref["by_package"] else ""
        lines.append(f"imported by {len(ref['imported_by'])} file(s){note}")
        blocks: dict[str, list[dict[str, Any]]] = {}
        for row in ref["imported_by"]:
            blocks.setdefault(row["block"] or "of no kind", []).append(row)
        for block, rows in sorted(blocks.items()):
            lines.append(f"  {block}: {len(rows)}")
            lines += [f"    {row['path']}{' (type only)' if row['type_only'] else ''}" for row in rows]
        lines.append(f"watched docs: {', '.join(ref['watched_docs']) or 'none'}")
        lines += [f"config: {entry}" for entry in ref["config"]] or ["config: none"]
        named = ref["named"]
        bound = f", the first {REFS_NAMED_LINES} (--json: all)" if len(named) > REFS_NAMED_LINES else ""
        lines.append(f"named in {len(named)} line(s) beside these imports{bound}")
        lines += [f"  {place}" for place in named[:REFS_NAMED_LINES]]
        lines.append("")
    lines += [f"not searched for its path, git lists no files there: {root}" for root in report["not_searched"]]
    return "\n".join(lines).rstrip("\n")


# ---------------------------------------------------------------------------
# File writes (shared by modes baseline and stamp)
# ---------------------------------------------------------------------------

def _replace_file(path: Path, data: bytes) -> None:
    """Write the whole file or leave it as it was; an existing file keeps its mode. Exits 2 when it cannot."""
    # Same directory as the target: os.replace is atomic only within one filesystem.
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        try:
            tmp.write_bytes(data)
            if path.exists():
                shutil.copymode(path, tmp)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    except OSError as exc:
        print(f"error: cannot write {path}: {exc}", file=sys.stderr)
        sys.exit(2)


# ---------------------------------------------------------------------------
# Mode: baseline (writes baseline_file; not part of `all`)
# ---------------------------------------------------------------------------

def run_baseline(
    config: dict[str, Any],
    config_path: Path,
    violations: list[Violation],
    add: bool,
    as_json: bool,
) -> int:
    path = (config_path.parent / config["baseline_file"]).resolve()
    current = {v.key() for v in violations}
    old = load_baseline(config, config_path) if path.exists() else set()
    new = current - old
    added = new if add else set()
    left_out = sorted(new - added)
    written = sorted((old & current) | added)
    removed = old - current

    _replace_file(path, (json.dumps(written, indent=2) + "\n").encode("utf-8"))

    if as_json:
        report = {"known": len(written), "added": sorted(added), "removed": sorted(removed), "left_out": left_out}
        print(json.dumps(report, indent=2))
    else:
        for key in left_out:
            print(f"not in the known list: {key}")
        print(f"baseline: {len(written)} key(s) ({len(added)} added, {len(removed)} removed)")
    return 1 if left_out else 0


# ---------------------------------------------------------------------------
# Findings of the check modes (shared by the check modes, lint, baseline, status and gate)
# ---------------------------------------------------------------------------

# The structure: what `all` and `status` count
CHECK_MODES = ["deps", "cover", "cards", "text"]


def run_checks(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
    files: list[SourceFile],
    baseline: set[str],
    modes: list[str],
    profiles_dir: Path,
) -> tuple[list[Violation], list[Violation]]:
    """Findings of the check modes and lint in `modes`, split by the baseline into (active, suppressed).

    Active also holds a baseline:fixed finding for each known key of these modes that no finding has any more.
    """
    violations: list[Violation] = []
    if "cover" in modes:
        violations.extend(run_cover(files))
        violations.extend(run_required_files(config, repos, kinds, files))
    if "deps" in modes:
        violations.extend(run_deps(config, repos, files, kinds))
    if "cards" in modes:
        violations.extend(run_cards(config, repos, profiles_dir))
    for mode in ("text", LINT_MODE):
        if mode in modes:
            violations.extend(run_text(files, mode))

    # Filter baseline (Stage 2 brownfield support; empty set when baseline_file is null)
    active = [v for v in violations if v.key() not in baseline]
    suppressed = [v for v in violations if v.key() in baseline]
    # A known key of a mode run here that no finding has any more fails the check: the baseline only shrinks.
    current_keys = {v.key() for v in violations}
    for key in sorted(baseline - current_keys):
        parts = key.split("|", 3)
        if parts[0] in modes:
            active.append(
                Violation(
                    mode="baseline",
                    rule="fixed",
                    file=parts[2] if len(parts) > 2 else key,
                    detail=f"known finding no longer occurs; rewrite the known list (mode `baseline`): {key}",
                )
            )
    return active, suppressed


# ---------------------------------------------------------------------------
# Mode: gate (the structure check, lint, then the project's own commands; not part of `all`)
# ---------------------------------------------------------------------------

def parse_gates(config: dict[str, Any], repos: dict[str, Path]) -> list[GateSpec]:
    """The `gates` entries of the config, checked before anything runs; a bad entry exits 2."""
    raw_gates = config.get("gates", [])
    if not isinstance(raw_gates, list):
        config_error("gates must be a list")
    gates: list[GateSpec] = []
    names: set[str] = set()
    for i, raw in enumerate(raw_gates):
        at = f"gates[{i}]"
        if not isinstance(raw, dict):
            config_error(f"{at} must be an object with name, command and cwd")
        name = raw.get("name")
        if not isinstance(name, str) or not name:
            config_error(f"{at} has no name")
        if name in names:
            config_error(f"gate {name!r} is named twice")
        names.add(name)
        command = raw.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
            config_error(f"gate {name!r}: command must be a non-empty list of strings")
        alias = raw.get("cwd")
        if not isinstance(alias, str) or alias not in repos:
            config_error(f"gate {name!r}: cwd {alias!r} is not a repo alias")
        gates.append(GateSpec(name=name, command=command, root=require_repo(repos, alias)))
    return gates


def run_gate_command(gate: GateSpec) -> int:
    """Runs one gate and prints its line; 0 when it passed, else the exit code the gate mode stops with."""
    # A file, not a pipe: a daemon the gate leaves running keeps a pipe open, and the gate would wait for it
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as output:
        try:
            proc = subprocess.run(
                gate.command,
                cwd=str(gate.root),
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
        except OSError:
            print(f"gate {gate.name}: failed (cannot start: {gate.command[0]})")
            return 127
        if proc.returncode == 0:
            print(f"gate {gate.name}: ok")
            return 0
        output.seek(0)
        tail = deque(output, maxlen=GATE_TAIL_LINES)
    for line in tail:
        print(line.rstrip("\n"))
    print(f"gate {gate.name}: failed (exit {proc.returncode})")
    # A signal gives a negative code, which is no exit code of the script
    return proc.returncode if 1 <= proc.returncode <= 255 else 1


def report_check_gate(name: str, active: list[Violation], suppressed: list[Violation]) -> bool:
    """Prints the gate line of the script's own checks, after the findings that fail it; True when it passed."""
    if not active:
        print(f"gate {name}: ok")
        return True
    for v in active:
        print(v.format())
    if suppressed:
        print(f"({len(suppressed)} known finding(s), still to fix)")
    print(f"gate {name}: failed ({len(active)} findings)")
    return False


def run_gate(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
    baseline: set[str],
    profiles_dir: Path,
) -> int:
    gates = parse_gates(config, repos)
    files = discover_files(config, repos, kinds)
    if not report_check_gate("structure", *run_checks(config, repos, kinds, files, baseline, CHECK_MODES, profiles_dir)):
        return 1

    stale_reports = run_stale(config, repos)
    for r in stale_reports:
        if r["status"] != "stale":
            print(f"[stale:error] {r['card']}: {r['detail']}")
    stale_count = sum(1 for r in stale_reports if r["status"] == "stale")
    if stale_count:
        print(f"gate stale: {stale_count} of {len(watched_docs(config, repos))} watched docs (not a failure)")

    lint_active, lint_known = run_checks(config, repos, kinds, files, baseline, [LINT_MODE], profiles_dir)
    # Without a lint pattern the gate has no such step; a known entry left from one still fails it
    if (has_lint_pattern(config) or lint_active) and not report_check_gate(LINT_MODE, lint_active, lint_known):
        return 1

    for gate in gates:
        code = run_gate_command(gate)
        if code:
            return code
    print(f"gate: ok ({len(gates)} gates)")
    return 0


# ---------------------------------------------------------------------------
# Mode: stamp (sets checked: of watched docs; writes files; not part of `all`)
# ---------------------------------------------------------------------------

def _checked_line_index(lines: list[str]) -> int:
    """Index of the front matter line that parse_frontmatter reads as `checked` (the last one wins); -1 if none."""
    index = -1
    for i in range(1, len(lines)):
        stripped = lines[i].strip()
        if stripped == "---":
            break
        if re.match(r"checked\s*:", stripped):
            index = i
    return index


def _with_checked(line: str, value: str) -> str:
    """The line with its value replaced; its line ending stays."""
    body = line.splitlines()[0]
    head = re.match(r"\s*checked\s*:\s*", body)
    return body[:head.end()] + value + line[len(body):]


@dataclass
class StampPlan:
    rel: str
    path: Path
    old: str
    new: str
    before: str
    after: str


def run_stamp(config: dict[str, Any], repos: dict[str, Path], docs: list[str], as_json: bool) -> int:
    ccfg = config.get("cards", {})
    if not ccfg:
        print("error: mode stamp needs a cards section in the config", file=sys.stderr)
        return 2
    docs_repo = require_repo(repos, ccfg.get("repo"))
    watched_globs = [compile_glob(g) for g in ccfg.get("watched_globs", [])]

    # Every doc is validated before the first write: one bad doc leaves all files as they are.
    plans: list[StampPlan] = []
    errors: list[str] = []
    for arg in docs:
        path = Path(arg).resolve()
        try:
            rel = path.relative_to(docs_repo).as_posix()
        except ValueError:
            errors.append(f"error: {arg}: not inside the docs repo {docs_repo}")
            continue
        fm = _watched_front_matter(docs_repo, rel, watched_globs) if path.is_file() else None
        if fm is None:
            errors.append(f"error: {rel}: not a watched doc (path in cards.watched_globs, with checked: and watch:)")
            continue
        target_repo = doc_target_repo(fm, config, repos)
        if target_repo is None:
            errors.append(f"error: {rel}: {UNKNOWN_DOC_REPO}")
            continue
        try:
            proc = subprocess.run(
                ["git", "-C", str(target_repo), "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                env=child_env(),
            )
        except OSError as exc:
            errors.append(f"error: {rel}: git rev-parse failed in {target_repo}: {exc}")
            continue
        if proc.returncode != 0:
            errors.append(f"error: {rel}: git rev-parse failed in {target_repo}: {proc.stderr.strip()}")
            continue
        new = proc.stdout.strip()
        try:
            before = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"error: {rel}: not UTF-8: {exc}")
            continue
        lines = before.splitlines(keepends=True)
        index = _checked_line_index(lines)
        if index < 0 or not isinstance(fm["checked"], str):
            errors.append(f"error: {rel}: no checked: line with one value in the front matter")
            continue
        lines[index] = _with_checked(lines[index], new)
        plans.append(StampPlan(rel, path, str(fm["checked"]), new, before, "".join(lines)))

    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 2
    for plan in plans:
        if plan.after != plan.before:
            _replace_file(plan.path, plan.after.encode("utf-8"))
        if not as_json:
            print(f"stamped {plan.rel}: {plan.old} -> {plan.new}")
    if as_json:
        print(json.dumps({"stamped": [{"doc": p.rel, "old": p.old, "new": p.new} for p in plans]}, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Mode: status (one line on the snapshot's state, always exit 0; not part of `all`)
# ---------------------------------------------------------------------------

def run_status(
    config: dict[str, Any],
    repos: dict[str, Path],
    kinds: list[KindSpec],
    files: list[SourceFile],
    baseline: set[str],
    profiles_dir: Path,
) -> dict[str, Any]:
    active, suppressed = run_checks(config, repos, kinds, files, baseline, CHECK_MODES, profiles_dir)
    modes = {
        m: {
            "new": sum(1 for v in active if v.mode == m),
            "known": sum(1 for v in suppressed if v.mode == m),
        }
        for m in CHECK_MODES
    }
    fixed = sum(1 for v in active if v.mode == "baseline")
    stale = len(run_stale(config, repos))  # stale docs and those whose git call failed
    watched = len(watched_docs(config, repos))
    clean = fixed == 0 and stale == 0 and not any(m["new"] for m in modes.values())
    lint, _ = run_checks(config, repos, kinds, files, baseline, [LINT_MODE], profiles_dir)
    # lint stands apart: clean and the other counts are the structure's
    return {
        "clean": clean,
        "modes": modes,
        "fixed": fixed,
        "stale": stale,
        "watched": watched,
        "lint": len(lint),
        "empty_kinds": kinds_without_file(config, kinds, files),
        "hidden_cycles": hidden_cycles(config, kinds, files),
    }


def format_status(status: dict[str, Any]) -> str:
    """The structure's state on one line, without lint."""
    modes = status["modes"]
    counts = ", ".join(f"{name} {mode['new']}" for name, mode in modes.items())
    stale = f"stale {status['stale']} of {status['watched']}"
    if status["clean"]:
        line = f"arch: clean ({counts}, {stale})"
    else:
        line = f"arch: {counts}, fixed {status['fixed']}, {stale}"
    known = sum(m["known"] for m in modes.values())
    if known:
        line += f" · {known} known"
    if status["empty_kinds"]:
        line += f" · {len(status['empty_kinds'])} kind(s) without a file"
    if status["hidden_cycles"]:
        line += f" · {len(status['hidden_cycles'])} block cycle(s) hidden by an exemption"
    return line


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

# The modes that take file paths, each with what it calls one
FILE_MODES = {"stamp": "doc", "cards-for": "source file", "refs": "file"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="The check config (default: %(default)s under the working directory).")
    parser.add_argument("mode", choices=[*CHECK_MODES, LINT_MODE, "stale", "blocks", "all", "baseline", "stamp", "status", "gate", "cards-for", "refs", "digest"], help="What to run; each mode is described above.")
    parser.add_argument("files", nargs="*", metavar="file", help="With mode stamp: the watched docs to stamp; with the modes cards-for and refs: the source files (paths against the working directory).")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON.")
    parser.add_argument("--add", action="store_true", help="With mode baseline: also add the new findings to the known list.")
    parser.add_argument("--profiles-dir", default=None, help="The skill's profiles dir (default: profiles/ beside scripts/).")
    args = parser.parse_args(argv)

    if args.mode in FILE_MODES and not args.files:
        print(f"error: mode {args.mode} needs at least one {FILE_MODES[args.mode]}", file=sys.stderr)
        return 2
    if args.files and args.mode not in FILE_MODES:
        print(f"error: file paths are only for the modes {', '.join(FILE_MODES)}, not {args.mode}", file=sys.stderr)
        return 2
    if args.mode in ("gate", "digest") and args.as_json:
        print(f"error: mode {args.mode} has no JSON form", file=sys.stderr)
        return 2

    config_path = Path(args.config).resolve()
    config, repos = load_config(config_path)
    kinds = parse_kinds(config.get("kinds", []), config.get("languages", {}))
    profiles_dir = Path(args.profiles_dir).resolve() if args.profiles_dir else DEFAULT_PROFILES_DIR
    rule_sets = parse_rule_sets(config, profiles_dir.parent / "rules")
    if args.mode == "stamp":
        return run_stamp(config, repos, args.files, args.as_json)
    if args.mode == "cards-for":
        found = run_cards_for(config, repos, profiles_dir, rule_sets, args.files)
        if args.as_json:
            print(json.dumps({"files": found}, indent=2))
        else:
            for path in found:
                print(path)
        return 0
    if args.mode == "digest":
        print(format_digest(config))
        return 0
    if args.mode == "baseline":
        if not config.get("baseline_file"):
            print("error: mode baseline needs baseline_file in the config", file=sys.stderr)
            return 2
        files = discover_files(config, repos, kinds)
        violations, _ = run_checks(config, repos, kinds, files, set(), [*CHECK_MODES, LINT_MODE], profiles_dir)
        return run_baseline(config, config_path, violations, args.add, args.as_json)
    baseline = load_baseline(config, config_path)
    if args.mode == "gate":
        return run_gate(config, repos, kinds, baseline, profiles_dir)

    modes = [*CHECK_MODES, "stale"] if args.mode == "all" else [args.mode]
    need_files = any(m in ("deps", "cover", "text", LINT_MODE, "blocks", "refs", "status") for m in modes)
    files = discover_files(config, repos, kinds) if need_files else []

    if args.mode == "blocks":
        report = run_blocks(config, files, kinds)
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            for b in report["blocks"]:
                api = "yes" if b["has_api"] else "no"
                pure = "yes" if b["pure"] else "no"
                imports = ", ".join(b["imports"]) or "-"
                print(f"{b['block']}  kinds={','.join(b['kinds'])}  files={b['files']}  api={api}  pure={pure}  -> {imports}")
            if report["uncovered"]:
                print(f"uncovered: {report['uncovered']}")
            print(f"pure: {report['pure_files']} of {report['covered_files']} files")
        return 0

    if args.mode == "refs":
        refs = run_refs(config, repos, kinds, files, baseline, args.files)
        print(json.dumps(refs, indent=2) if args.as_json else format_refs(refs))
        return 0

    if args.mode == "status":
        status = run_status(config, repos, kinds, files, baseline, profiles_dir)
        if args.as_json:
            # line is the text form of the structure's state: a caller that shows it needs no status format of its own
            print(json.dumps({**status, "line": format_status(status)}, indent=2))
        else:
            lint = f"; lint {status['lint']}" if has_lint_pattern(config) else ""
            print(format_status(status) + lint)
        return 0

    stale_reports = run_stale(config, repos) if "stale" in modes else []
    active_violations, suppressed_violations = run_checks(config, repos, kinds, files, baseline, modes, profiles_dir)
    suppressed = len(suppressed_violations)
    empty_kinds = kinds_without_file(config, kinds, files) if "cover" in modes else []
    cycles = hidden_cycles(config, kinds, files) if "deps" in modes else []

    if args.as_json:
        payload = {
            "violations": [
                {"mode": v.mode, "rule": v.rule, "file": v.file, "detail": v.detail, "key": v.key()}
                for v in active_violations
            ],
            "suppressed": suppressed,
            "stale": stale_reports,
            "empty_kinds": empty_kinds,
            "hidden_cycles": cycles,
        }
        print(json.dumps(payload, indent=2))
    else:
        for v in active_violations:
            print(v.format())
        if suppressed:
            print(f"({suppressed} known finding(s), still to fix)")
        if empty_kinds:
            print(f"({len(empty_kinds)} kind(s) without a file, no failure: {_code_list(empty_kinds)})")
        if cycles:
            named = "; ".join(f"{_cycle_text(c['blocks'])} by {_code_list(c['exemptions'])}" for c in cycles)
            print(f"({len(cycles)} block cycle(s) hidden by an exemption, no failure: {named})")
        for r in stale_reports:
            if r["status"] == "stale":
                print(f"[stale] {r['card']} (since {r['checked']}): {len(r['changed'])} watched file(s) changed, e.g. {r['changed'][0]}")
            else:
                print(f"[stale:error] {r['card']}: {r['detail']}")
        if not active_violations and not stale_reports:
            print(f"OK ({', '.join(modes)})")

    if active_violations:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
