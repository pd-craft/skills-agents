#!/usr/bin/env python3
"""Scope, coverage gate and report assembly of the architecture review (the plugin's command `commands/review.md`).

usage: arch-review.py [--config <config>] scope <run dir> [<base>..<head>]   (no range: whole tree)
       arch-review.py gate <run dir>
       arch-review.py report <run dir> <report file>
       arch-review.py --self-test
<config>: the check config, by default docs/architecture/arch-check.json under the working directory; its repos are
relative to its own dir, as in arch-check.py.
scope: clones the code repo into the new <run dir> as code/, at the range's head (no range: the commit checked out),
so the review reads one commit whatever happens in the checkout. Takes its non-test source files and its critical
files of any kind (with a range: the ones changed since the merge base), cuts them into slices of whole blocks, one
language per slice, and writes: scope.md (code commit, docs commit, skill dir, project part, range, commits, slices),
arch-check.json (the config, its code repo set to code/), slice-<NN>.tsv (`<lines>\t<path>` per file) and, with a
range, slice-<NN>.patch. Slice 00 is the system slice, the same at any range: every API, the blocks nothing imports
(where the others are wired together) and the build files of the commit.
gate: a file of slice-<NN>.tsv counts as read when a result of the slice (slice-<NN>.md, slice-<NN>-<n>.md) holds the
line `read <lines> <path>` with the same line count; the others go to slice-<NN>.todo.tsv. Writes gate.txt and prints
its slice lines.
report: appends every result of the run to the report, whole, each under its own heading.
From the config: the code repo (the alias `code` of `repos`), the languages, and two keys that only this script reads,
both required: `hot_globs` ({"<group>": ["<glob>", ...]}: the files of each hot path) and `critical` ({"hot_groups":
["<group of hot_globs>", ...], "persisted": ["<glob>", ...]}: the critical files, those of the named groups and those of
the saved formats). The docs repo is the git repo that holds the config; the project part is review.md beside the
config. Blocks: mode `blocks` of arch-check.py, the script beside this one.
Exit 0 written or all read; 1 no file in scope (scope) or files not read (gate); 2 usage, or the stated reason.
"""

import fnmatch
import json
import os
import re
import subprocess
import sys

DEFAULT_CONFIG = "docs/architecture/arch-check.json"
SCRIPTS_DIR = os.path.dirname(os.path.realpath(__file__))
CHECK = os.path.join(SCRIPTS_DIR, "arch-check.py")
SKILL_DIR = os.path.dirname(SCRIPTS_DIR)
# Beside the config: what the review needs to know about the project.
PROJECT_PART = "review.md"
# Source and patch bytes one slice run reads whole. Measured 2026-12-27 (two Opus runs, 95 and 281 KB): peak context
# about 225k tokens + 0.42k per KB, so 200 KB stays near 310k, under the 400k where a session compacts and loses detail
# (autoCompactWindow, user settings). Smaller slices repeat the 225k more often and cut more seams between blocks.
SLICE_BYTES = 200_000
TEST_DIR = re.compile(r"(^|/)(tests?|[A-Za-z]+Test)/")
READ_LINE = re.compile(r"^(?:- )?read (\d+) (\S+)\s*$", re.M)
SLICE_LIST = re.compile(r"slice-\d+\.tsv")
RESULT = re.compile(r"slice-\d+(-\d+)?\.md")
RESULTS_HEAD = "# Results of the runs, in full"
HEADING = re.compile(r"#{1,4} ")
API_DIR = re.compile(r"(^|/)api/")
# The build files the reviewer's checks read.
BUILD_FILES = ("*.gradle.kts", "*gradle.properties", "*gradle-wrapper.properties", "*libs.versions.toml",
               "*CMakeLists.txt", "*CMakePresets.json", "*AndroidManifest.xml")


class Refused(Exception):
    """A precondition of the run does not hold."""


def block_of(path, blocks):
    """The longest block name that is a dir run of the path; a file of no block: its dir."""
    hits = [block for block in blocks if f"/{block}/" in f"/{path}"]
    return max(hits, key=len) if hits else os.path.dirname(path)


def pack(units, limit):
    """Slices of whole (language, block, bytes, files, patch) units in order: a new one where the language changes or
    the next unit would pass the limit; a unit over the limit stays whole."""
    slices = []
    for unit in units:
        last = slices[-1] if slices else None
        if last and last[0][0] == unit[0] and sum(u[2] for u in last) + unit[2] <= limit:
            last.append(unit)
        else:
            slices.append([unit])
    return slices


def is_range(text):
    """<base>..<head>, both named; not the three-dot form."""
    return "..." not in text and text.count("..") == 1 and all(text.split(".."))


def demoted(text):
    """The text with each heading two levels down, to sit under a `##` one; fenced code stays as it is."""
    lines, fenced = [], False
    for line in text.splitlines():
        fenced ^= line.lstrip().startswith("```")
        lines.append("##" + line if HEADING.match(line) and not fenced else line)
    return "\n".join(lines)


def unread(expected, result_text):
    """Paths of expected ({path: lines}) that have no `read` line with the same line count."""
    found = {path: int(lines) for lines, path in READ_LINE.findall(result_text)}
    return [path for path, lines in expected.items() if found.get(path) != lines]


def run(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write(run_dir, name, text):
    with open(os.path.join(run_dir, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def scope(config_path, run_dir, git_range):
    config = json.loads(read(config_path))
    home = os.path.dirname(os.path.realpath(config_path))
    repo = os.path.realpath(os.path.join(home, config["repos"]["code"]))
    language = {ext: name for name, value in config["languages"].items() for ext in value["extensions"]}
    critical = config["critical"]
    hot_globs = [glob for group in critical["hot_groups"] for glob in config["hot_globs"][group]]
    critical_globs = [*critical["persisted"], *hot_globs]
    if os.path.isdir(run_dir) and os.listdir(run_dir):
        raise Refused(f"{run_dir} is not empty")

    def resolve(ref):
        return run("git", "-C", repo, "rev-parse", "--verify", "--short", f"{ref}^{{commit}}").strip()

    base, head = git_range.split("..") if git_range else ("", "HEAD")
    head = resolve(head)
    # In the clone the range is <merge base>..<head>: both ends are its own history, whatever branch names it lacks.
    since_base = f"{resolve(run('git', '-C', repo, 'merge-base', resolve(base), head).strip())}..{head}" if base else ""
    tree = run("git", "-C", repo, "ls-tree", "-r", "--name-only", head).splitlines()
    changed = tree
    if base:
        changed = run("git", "-C", repo, "diff", "--name-only", "--diff-filter=d", since_base).splitlines()
    paths = [path for path in changed
             if not TEST_DIR.search(path) and (os.path.splitext(path)[1] in language
                                               or any(fnmatch.fnmatch(path, g) for g in critical_globs))]
    if not paths:
        print("no file in scope")
        return 1
    dirty = len(run("git", "-C", repo, "status", "--porcelain").splitlines())
    docs = run("git", "-C", home, "rev-parse", "--show-toplevel").strip()
    docs_commit = run("git", "-C", docs, "log", "-1", "--format=%h %s").strip()
    docs_dirty = len(run("git", "-C", docs, "status", "--porcelain").splitlines())
    project_part = os.path.join(home, PROJECT_PART)

    code = os.path.abspath(os.path.join(run_dir, "code"))
    run("git", "clone", "-q", "--no-checkout", repo, code)
    run("git", "-C", code, "checkout", "-q", "--detach", head)
    run("git", "-C", code, "remote", "remove", "origin")
    run_config = os.path.join(run_dir, "arch-check.json")
    absolute = {alias: os.path.abspath(os.path.join(home, rel)) for alias, rel in config["repos"].items()}
    known = config.get("baseline_file")
    write(run_dir, "arch-check.json", json.dumps({
        **config, "repos": {**absolute, "code": code},
        "baseline_file": known and os.path.abspath(os.path.join(home, known))}, indent=2) + "\n")

    listing = json.loads(run(sys.executable, CHECK, "--config", run_config, "--json", "blocks"))
    blocks = [block["block"] for block in listing["blocks"]]

    def entry(path):
        with open(os.path.join(code, path), "rb") as handle:
            data = handle.read()
        return path, len(data), data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)

    def unit(name, label, files):
        patch = run("git", "-C", code, "diff", since_base, "--", *(f[0] for f in files)) if base and files else ""
        return name, label, sum(f[1] for f in files) + len(patch.encode()), files, patch

    units, unit_language = {}, {}
    for path in paths:
        ext = os.path.splitext(path)[1]
        block = block_of(path, blocks)
        units.setdefault(block, []).append(entry(path))
        if ext in language:
            unit_language.setdefault(block, language[ext])
    # A block of critical files alone (no source file in scope) goes with the first language.
    first = next(iter(language.values()))
    ordered = sorted(unit(unit_language.get(block, first), block, files) for block, files in units.items())
    roots = set(blocks) - {name for block in listing["blocks"] for name in block["imports"]}
    system = [path for path in tree if not TEST_DIR.search(path) and (
        any(fnmatch.fnmatch(path, glob) for glob in BUILD_FILES) or os.path.splitext(path)[1] in language
        and (API_DIR.search(path) or block_of(path, blocks) in roots))]
    slices = [[unit("system", "APIs, wiring, build files", [entry(path) for path in system])],
              *pack(ordered, SLICE_BYTES)]

    commit = run("git", "-C", code, "log", "-1", "--format=%h %s").strip()
    text = ["# Architecture review scope", "", f"- Code: `code/`, a clone of `{repo}` at {commit}"]
    text += [f"- Uncommitted files of `{repo}`, not reviewed: {dirty}"]
    text += [f"- Docs: `{docs}` at {docs_commit}; uncommitted files, read as they are: {docs_dirty}"]
    text += [f"- Skill dir: `{SKILL_DIR}`"]
    text += [f"- Project part: {f'`{project_part}`' if os.path.isfile(project_part) else 'none'}"]
    text += [f"- Range: {f'`{since_base}` ({git_range})' if base else 'none (the whole tree)'}", ""]
    if base:
        text += ["## Commits", "", run("git", "-C", code, "log", "--oneline", since_base).rstrip(), ""]
    text += ["## Slices", "", "| Slice | Language | Files | Bytes (source + patch) | Blocks |", "|---|---|---|---|---|"]
    for number, slice_units in enumerate(slices):
        name = f"slice-{number:02d}"
        files = [f for unit in slice_units for f in unit[3]]
        size = sum(unit[2] for unit in slice_units)
        write(run_dir, f"{name}.tsv", "".join(f"{lines}\t{path}\n" for path, _, lines in files))
        if base:
            write(run_dir, f"{name}.patch", "".join(unit[4] for unit in slice_units))
        text.append(f"| {number:02d} | {slice_units[0][0]} | {len(files)} | {size} | "
                    f"{', '.join(unit[1] for unit in slice_units)} |")
        print(f"{name}: {slice_units[0][0]}, {len(files)} files, {size} B")
    write(run_dir, "scope.md", "\n".join(text) + "\n")
    return 0


def gate(run_dir):
    names = os.listdir(run_dir)
    detail, slice_lines = [], []
    for name in sorted(n[:-4] for n in names if SLICE_LIST.fullmatch(n)):
        rows = (row.split("\t") for row in read(os.path.join(run_dir, f"{name}.tsv")).splitlines())
        expected = {path: int(lines) for lines, path in rows}
        results = [n for n in names if n == f"{name}.md" or n.startswith(f"{name}-") and n.endswith(".md")]
        left = unread(expected, "\n".join(read(os.path.join(run_dir, n)) for n in results))
        todo = os.path.join(run_dir, f"{name}.todo.tsv")
        if left:
            write(run_dir, f"{name}.todo.tsv", "".join(f"{expected[path]}\t{path}\n" for path in left))
            slice_lines.append(f"{name}: {len(left)} of {len(expected)} files not read, list {name}.todo.tsv")
        else:
            if os.path.exists(todo):
                os.remove(todo)
            slice_lines.append(f"{name}: {len(expected)} files read")
        detail += [slice_lines[-1], *(f"  not read: {path}" for path in left)]
    if not slice_lines:
        raise Refused(f"{run_dir} holds no slice list")
    write(run_dir, "gate.txt", "\n".join(detail) + "\n")
    print("\n".join(slice_lines))
    return 1 if len(detail) > len(slice_lines) else 0


def report(run_dir, report_path):
    names = sorted((name for name in os.listdir(run_dir) if RESULT.fullmatch(name)), key=lambda name: name[:-3])
    if not names:
        raise Refused(f"{run_dir} holds no result")
    if RESULTS_HEAD in read(report_path).splitlines():
        raise Refused(f"{report_path} holds the results already")
    with open(report_path, "a", encoding="utf-8") as handle:
        handle.write(f"\n{RESULTS_HEAD}\n")
        for name in names:
            handle.write(f"\n## {name[:-3]}\n\n{demoted(read(os.path.join(run_dir, name)))}\n")
    print(f"{len(names)} results appended to {report_path}")
    return 0


def self_test():
    blocks = ["app", "services", "services/state", "ui/app"]
    assert block_of("shared/src/commonMain/kotlin/x/services/state/impl/Reduce.kt", blocks) == "services/state"
    assert block_of("composeApp/src/commonMain/kotlin/x/ui/app/App.kt", blocks) == "ui/app"
    assert block_of("engine/odd/a.cpp", blocks) == "engine/odd"
    assert TEST_DIR.search("shared/src/commonTest/kotlin/A.kt") and TEST_DIR.search("engine/tests/a.cpp")
    assert not TEST_DIR.search("composeApp/src/commonMain/kotlin/latest/A.kt")
    half = SLICE_BYTES // 2
    units = [("cpp", "a", half, []), ("cpp", "b", half, []), ("cpp", "c", 1, []), ("kotlin", "d", 1, [])]
    assert [[unit[1] for unit in s] for s in pack(units, SLICE_BYTES)] == [["a", "b"], ["c"], ["d"]]
    assert is_range("main..wave-1")
    assert not any(map(is_range, ("main", "..main", "main..", "a...b", "a..b..c")))
    assert demoted("# A\n```\n# sh\n```\n#include <x>\n## B") == "### A\n```\n# sh\n```\n#include <x>\n#### B"
    assert unread({"a.kt": 10, "b.kt": 5, "c.kt": 7}, "read 10 a.kt\n- read 4 b.kt\nread 7 c.kts\n") == ["b.kt", "c.kt"]
    print("self-test: ok (longest block, test dirs, slice cut, range form, headings, line count)")
    return 0


def main(argv):
    args, config = argv[1:], DEFAULT_CONFIG
    if "--config" in args[:-1]:
        at = args.index("--config")
        config = args[at + 1]
        del args[at:at + 2]
    try:
        if args == ["--self-test"]:
            return self_test()
        if args[:1] == ["scope"] and (len(args) == 2 or len(args) == 3 and is_range(args[2])):
            return scope(config, args[1], args[2] if len(args) == 3 else "")
        if len(args) == 2 and args[0] == "gate":
            return gate(args[1])
        if len(args) == 3 and args[0] == "report":
            return report(args[1], args[2])
    except (Refused, subprocess.CalledProcessError, OSError, ValueError, KeyError) as error:
        print(f"arch-review: {getattr(error, 'stderr', '') or error}".strip(), file=sys.stderr)
        return 2
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
