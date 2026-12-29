#!/usr/bin/env python3
"""Scope, coverage gate and report assembly of the architecture review (the plugin's command `commands/review.md`).

usage: arch-review.py [--config <config>] scope <run dir> [<base>..<head> | overview]   (neither: whole tree)
       arch-review.py gate <run dir>
       arch-review.py report <run dir> <report file>
       arch-review.py --self-test
       arch-review.py --help          (any other word that starts with a dash: this text and exit 2, nothing written)
<config>: the check config, by default docs/architecture/arch-check.json under the working directory; its repos are
relative to its own dir, as in arch-check.py.
scope: clones the code repo into the new <run dir> as code/, at the range's head (no range: the commit checked out),
so the review reads one commit whatever happens in the checkout. Takes the source files that the structure check
lists there (its languages, outside their exclude_globs), without the tests, and the critical files of any kind (with
a range: the ones changed since the merge base), cuts them into slices of whole blocks, one language per slice, a
block over the slice size in parts by path, and writes: scope.md (code commit, docs commit, skill dir, project part,
range, commits, slices), arch-check.json (the config, its code repo set to code/), slice-<NN>.tsv (`<lines>\t<path>`
per file) and, with a range, slice-<NN>.patch. Slice 00 is the system slice, the same at any range: the files of every
API kind and of every wiring kind (`is_api`, `can_wire_impl`), the blocks nothing imports, and the build files of the
commit. `overview`: slice 00 alone, the whole seen from its APIs and its wiring in one run.
gate: a file of slice-<NN>.tsv counts as read when a result of the slice (slice-<NN>.md, slice-<NN>-<n>.md) holds the
line `read <lines> <path>` with the same line count; the others go to slice-<NN>.todo.tsv. Writes gate.txt and prints
its slice lines.
report: appends every result of the run to the report, whole, each under its own heading, after a table of the findings
per result, counted by their head lines (`### <n>. <SEVERITY>: <title>`, agents/reviewer.md § Findings); prints the
sum, and names a result that has no such line and no line `No findings.`: its findings are not counted.
From the config: the languages and the kinds, through mode `blocks` of arch-check.py, the script beside this one (which
file is listed, its language, block and kind), and three keys that only this script reads, all optional:
`hot_globs` ({"<group>": ["<glob>", ...]}: the files of each hot path), `critical` ({"hot_groups": ["<group of
hot_globs>", ...], "persisted": ["<glob>", ...]}: the critical files, those of the named groups and those of the saved
formats; in scope whatever their kind of file) and `review` ({"repo": "<alias>", "test_globs": [...], "build_globs":
[...], "slice_bytes": <n>}: the code repo when `cards.code_repo` does not name it and the kinds name several, the
globs of the tests and of the build files in place of TEST_GLOBS and BUILD_GLOBS below, the slice size in place of
SLICE_BYTES). Globs are the check's. The docs repo is the git repo that holds the config; the project part is
review.md beside the config.
Exit 0 written or all read; 1 no file in scope (scope) or files not read (gate); 2 usage, or the stated reason.
"""

import json
import os
import re
import subprocess
import sys

DEFAULT_CONFIG = "docs/architecture/arch-check.json"
SCRIPTS_DIR = os.path.dirname(os.path.realpath(__file__))
# Isolated mode (-I) and a start by the plugin's link do not put this dir on sys.path.
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from arch_common import compile_glob, match_any_glob  # noqa: E402
CHECK = os.path.join(SCRIPTS_DIR, "arch-check.py")
SKILL_DIR = os.path.dirname(SCRIPTS_DIR)
# Beside the config: what the review needs to know about the project.
PROJECT_PART = "review.md"
# Source and patch bytes one slice run reads whole. Measured 2026-12-27 (two Opus runs, 95 and 281 KB): peak context
# about 225k tokens + 0.42k per KB, so 200 KB stays near 310k, under the 400k where a session compacts and loses detail
# (autoCompactWindow, user settings). Smaller slices repeat the 225k more often and cut more seams between blocks.
SLICE_BYTES = 200_000
# Tests are not reviewed (a missing test is a finding, test detail is not): dirs and file names of the usual layouts
# of Kotlin and Java, C and C++, TypeScript and JavaScript, Python, Go.
TEST_GLOBS = ("**/test/**", "**/tests/**", "**/*Test/**", "**/testFixtures/**", "**/__tests__/**", "**/__fixtures__/**",
              "**/__mocks__/**", "**/*.test.*", "**/*.spec.*", "**/test_*.py", "**/*_test.py", "**/conftest.py",
              "**/*_test.go")
READ_LINE = re.compile(r"^(?:- )?read (\d+) (\S+)\s*$", re.M)
SLICE_LIST = re.compile(r"slice-\d+\.tsv")
RESULT = re.compile(r"slice-\d+(-\d+)?\.md")
RESULTS_HEAD = "# Results of the runs, in full"
HEADING = re.compile(r"#{1,4} ")
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
# The head line of a finding, as agents/reviewer.md § Findings fixes it
FINDING = re.compile(rf"^#{{1,4}} \d+\. ({'|'.join(SEVERITIES)}): ", re.M)
NO_FINDINGS = re.compile(r"^No findings\.\s*$", re.M)
# The build files the reviewer's checks read: what names the modules, their dependencies and their settings.
BUILD_GLOBS = ("**/*.gradle.kts", "**/*.gradle", "**/gradle.properties", "**/gradle-wrapper.properties",
               "**/libs.versions.toml", "**/pom.xml", "**/CMakeLists.txt", "**/CMakePresets.json",
               "**/AndroidManifest.xml", "**/package.json", "**/tsconfig*.json", "**/pnpm-workspace.yaml",
               "**/pyproject.toml", "**/setup.py", "**/setup.cfg", "**/requirements*.txt", "**/go.mod", "**/Cargo.toml")


class Refused(Exception):
    """A precondition of the run does not hold."""


def block_of(path, blocks):
    """The longest block name that is a dir run of the path; a file of no block: its dir."""
    hits = [block for block in blocks if f"/{block}/" in f"/{path}"]
    return max(hits, key=len) if hits else os.path.dirname(path)


def parts(files, limit):
    """The (path, bytes, lines) files of one block in parts that stay under the limit, in the order given; a file over
    the limit is a part of its own."""
    cut, size = [[]], 0
    for entry in files:
        if cut[-1] and size + entry[1] > limit:
            cut.append([])
            size = 0
        cut[-1].append(entry)
        size += entry[1]
    return cut


def code_alias(config):
    """The alias of the code repo: `review.repo`, else `cards.code_repo`, else the one repo that the kinds name."""
    named = config.get("review", {}).get("repo") or config.get("cards", {}).get("code_repo")
    kind_repos = sorted({kind["repo"] for kind in config.get("kinds", [])})
    if not named and len(kind_repos) != 1:
        raise Refused(f"the kinds name {len(kind_repos)} repos ({', '.join(kind_repos) or 'none'}): "
                      "name the one to review in `review.repo`")
    alias = named or kind_repos[0]
    if alias not in config.get("repos", {}):
        raise Refused(f"`repos` has no {alias!r}, the code repo to review")
    return alias


def pack(units, limit):
    """Slices of (language, block, bytes, files, patch) units in order: a new one where the language changes or the
    next unit would pass the limit."""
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


def finding_counts(result_text):
    """The findings of a result per severity, by their head lines; None when it has no such line and does not say that it
    has no finding."""
    found = FINDING.findall(result_text)
    if not found and not NO_FINDINGS.search(result_text):
        return None
    return [found.count(severity) for severity in SEVERITIES]


def counts_table(results):
    """The table of findings per result (name, counts or None) with its sum, and the names of the results without counts."""
    rows = [f"| Result | {' | '.join(SEVERITIES)} |", "|---|" + "---|" * len(SEVERITIES)]
    rows += [f"| {name} | {' | '.join(map(str, counts or ['?'] * len(SEVERITIES)))} |" for name, counts in results]
    counted = [counts for _, counts in results if counts]
    rows.append(f"| all | {' | '.join(str(sum(column)) for column in zip(*counted)) if counted else ' | '.join('0' * len(SEVERITIES))} |")
    return "\n".join(rows), [name for name, counts in results if not counts]


def run(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write(run_dir, name, text):
    with open(os.path.join(run_dir, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def scope(config_path, run_dir, git_range, overview=False):
    config = json.loads(read(config_path))
    home = os.path.dirname(os.path.realpath(config_path))
    alias = code_alias(config)
    repo = os.path.realpath(os.path.join(home, config["repos"][alias]))
    review, critical = config.get("review", {}), config.get("critical", {})
    hot_globs = [glob for group in critical.get("hot_groups", []) for glob in config.get("hot_globs", {})[group]]
    critical_globs = [compile_glob(glob) for glob in (*critical.get("persisted", []), *hot_globs)]
    test_globs = [compile_glob(glob) for glob in review.get("test_globs", TEST_GLOBS)]
    build_globs = [compile_glob(glob) for glob in review.get("build_globs", BUILD_GLOBS)]
    limit = int(review.get("slice_bytes", SLICE_BYTES))
    if os.path.isdir(run_dir) and os.listdir(run_dir):
        raise Refused(f"{run_dir} is not empty")

    def resolve(ref):
        return run("git", "-C", repo, "rev-parse", "--verify", "--short", f"{ref}^{{commit}}").strip()

    base, head = git_range.split("..") if git_range else ("", "HEAD")
    head = resolve(head)
    # In the clone the range is <merge base>..<head>: both ends are its own history, whatever branch names it lacks.
    since_base = f"{resolve(run('git', '-C', repo, 'merge-base', resolve(base), head).strip())}..{head}" if base else ""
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
    absolute = {name: os.path.abspath(os.path.join(home, rel)) for name, rel in config["repos"].items()}
    known = config.get("baseline_file")
    write(run_dir, "arch-check.json", json.dumps({
        **config, "repos": {**absolute, alias: code},
        "baseline_file": known and os.path.abspath(os.path.join(home, known))}, indent=2) + "\n")

    # What the check lists in the clone decides which file is source, of which language, block and kind.
    listing = json.loads(run(sys.executable, CHECK, "--config", run_config, "--json", "blocks"))
    blocks = [block["block"] for block in listing["blocks"]]
    listed = {entry["path"]: entry for entry in listing["files"] if entry["repo"] == alias}
    tree = run("git", "-C", code, "ls-tree", "-r", "--name-only", head).splitlines()
    changed = tree
    if base:
        changed = run("git", "-C", code, "diff", "--name-only", "--diff-filter=d", since_base).splitlines()
    paths = [path for path in changed if not match_any_glob(path, test_globs)
             and (path in listed or match_any_glob(path, critical_globs))]
    if not paths:
        print("no file in scope")
        return 1

    def entry(path):
        with open(os.path.join(code, path), "rb") as handle:
            data = handle.read()
        return path, len(data), data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)

    def unit(name, label, files):
        patch = run("git", "-C", code, "diff", since_base, "--", *(f[0] for f in files)) if base and files else ""
        return name, label, sum(f[1] for f in files) + len(patch.encode()), files, patch

    def home_block(path):
        """The block of the file by the check; a file of no kind: its dir; a critical file that is no source: by name."""
        if path not in listed:
            return block_of(path, blocks)
        return listed[path]["block"] or os.path.dirname(path)

    units, unit_language = {}, {}
    for path in paths:
        block = home_block(path)
        units.setdefault(block, []).append(entry(path))
        if path in listed:
            unit_language.setdefault(block, listed[path]["language"])
    # A block of critical files alone (no source file in scope) goes with the first language.
    first = next(iter(config["languages"]))
    ordered = []
    for language, block in sorted((unit_language.get(block, first), block) for block in units):
        cut = parts(units[block], limit) if sum(f[1] for f in units[block]) > limit else [units[block]]
        ordered += [unit(language, block if len(cut) == 1 else f"{block} ({number} of {len(cut)})", files)
                    for number, files in enumerate(cut, 1)]
    roots = set(blocks) - {name for block in listing["blocks"] for name in block["imports"]}
    system = [path for path in tree if not match_any_glob(path, test_globs) and (
        match_any_glob(path, build_globs) or path in listed
        and (listed[path]["api"] or listed[path]["wires"] or listed[path]["block"] in roots))]
    if overview and not any(path in listed for path in system):
        raise Refused("an overview reads the APIs and the wiring, and the config names none: no kind is `is_api` or "
                      "`can_wire_impl`, and every block is imported by another")
    slices = [[unit("system", "APIs, wiring, build files", [entry(path) for path in system])]]
    if not overview:
        slices += pack(ordered, limit)

    commit = run("git", "-C", code, "log", "-1", "--format=%h %s").strip()
    text = ["# Architecture review scope", "", f"- Code: `code/`, a clone of `{repo}` at {commit}"]
    text += [f"- Uncommitted files of `{repo}`, not reviewed: {dirty}"]
    text += [f"- Docs: `{docs}` at {docs_commit}; uncommitted files, read as they are: {docs_dirty}"]
    text += [f"- Skill dir: `{SKILL_DIR}`"]
    text += [f"- Project part: {f'`{project_part}`' if os.path.isfile(project_part) else 'none'}"]
    text += [f"- Range: {f'`{since_base}` ({git_range})' if base else 'none (the whole tree)'}"]
    if overview:
        text += [f"- Overview: slice 00 alone; the other {len(paths)} files in scope are read only where it leads there"]
    if not any(path in listed for path in system):
        text += ["- Slice 00 holds no source file: the config has no API kind and no wiring kind, and every block is "
                 "imported by another"]
    text += [""]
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
        over = f" (over the slice size {limit})" if size > limit else ""
        text.append(f"| {number:02d} | {slice_units[0][0]} | {len(files)} | {size}{over} | "
                    f"{', '.join(unit[1] for unit in slice_units)} |")
        print(f"{name}: {slice_units[0][0]}, {len(files)} files, {size} B{over}")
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
    if not os.path.exists(report_path):
        # An overview has one slice and no merge run: its one result is the report.
        if len([name for name in os.listdir(run_dir) if SLICE_LIST.fullmatch(name)]) != 1 or len(names) != 1:
            raise Refused(f"{report_path} is not there: the merge run writes it")
        write(os.path.dirname(report_path) or ".", os.path.basename(report_path), read(os.path.join(run_dir, names[0])))
        print(f"{names[0]} is the report {report_path}")
        return 0
    if RESULTS_HEAD in read(report_path).splitlines():
        raise Refused(f"{report_path} holds the results already")
    texts = [(name[:-3], read(os.path.join(run_dir, name))) for name in names]
    table, uncounted = counts_table([(name, finding_counts(text)) for name, text in texts])
    with open(report_path, "a", encoding="utf-8") as handle:
        handle.write(f"\n{RESULTS_HEAD}\n\nFindings by their head lines, as each run wrote them, before the merge run's changes:\n\n{table}\n")
        for name, text in texts:
            handle.write(f"\n## {name}\n\n{demoted(text)}\n")
    print(f"{len(names)} results appended to {report_path}")
    print(table.splitlines()[-1].replace("| all |", "findings (CRITICAL | HIGH | MEDIUM | LOW):").rstrip(" |"))
    for name in uncounted:
        print(f"{name}: no finding in the form `### <n>. <SEVERITY>: <title>` and no line `No findings.`: its findings are not counted")
    return 0


def self_test():
    blocks = ["app", "services", "services/state", "ui/app"]
    assert block_of("shared/src/commonMain/kotlin/x/services/state/impl/Reduce.kt", blocks) == "services/state"
    assert block_of("composeApp/src/commonMain/kotlin/x/ui/app/App.kt", blocks) == "ui/app"
    assert block_of("engine/odd/a.cpp", blocks) == "engine/odd"
    tests = [compile_glob(glob) for glob in TEST_GLOBS]
    for path in ("shared/src/commonTest/kotlin/A.kt", "engine/tests/a.cpp", "tests/a.py", "src/a/test_a.py", "a_test.go",
                 "src/a/__tests__/a.ts", "src/a/a.test.tsx", "conftest.py"):
        assert match_any_glob(path, tests), path
    for path in ("composeApp/src/commonMain/kotlin/latest/A.kt", "src/contest/a.py", "src/attest.ts", "src/testing.py"):
        assert not match_any_glob(path, tests), path
    builds = [compile_glob(glob) for glob in BUILD_GLOBS]
    for path in ("build.gradle.kts", "shared/build.gradle.kts", "gradle/libs.versions.toml", "engine/CMakeLists.txt",
                 "package.json", "packages/a/tsconfig.build.json", "pyproject.toml"):
        assert match_any_glob(path, builds), path
    assert [[f[0] for f in part] for part in parts([("a", 6, 1), ("b", 5, 1), ("c", 20, 1), ("d", 1, 1)], 10)] == [
        ["a"], ["b"], ["c"], ["d"]]
    assert [[f[0] for f in part] for part in parts([("a", 4, 1), ("b", 5, 1), ("c", 2, 1)], 10)] == [["a", "b"], ["c"]]
    half = SLICE_BYTES // 2
    units = [("cpp", "a", half, []), ("cpp", "b", half, []), ("cpp", "c", 1, []), ("kotlin", "d", 1, [])]
    assert [[unit[1] for unit in s] for s in pack(units, SLICE_BYTES)] == [["a", "b"], ["c"], ["d"]]
    assert is_range("main..wave-1")
    assert not any(map(is_range, ("main", "..main", "main..", "a...b", "a..b..c")))
    assert demoted("# A\n```\n# sh\n```\n#include <x>\n## B") == "### A\n```\n# sh\n```\n#include <x>\n#### B"
    assert unread({"a.kt": 10, "b.kt": 5, "c.kt": 7}, "read 10 a.kt\n- read 4 b.kt\nread 7 c.kts\n") == ["b.kt", "c.kt"]
    assert finding_counts("## Findings\n### 1. HIGH: a\n### 2. LOW: b\n### 3. LOW: c\n## 1. State (`x`)\n") == [0, 1, 0, 2]
    assert finding_counts("## Findings\nNo findings.\n") == [0, 0, 0, 0]
    assert finding_counts("## Findings\n**1. MEDIUM. a**\n") is None
    assert counts_table([("slice-00", [0, 1, 0, 2]), ("slice-01", None)])[0].splitlines()[-2:] == ["| slice-01 | ? | ? | ? | ? |", "| all | 0 | 1 | 0 | 2 |"]
    print("self-test: ok (longest block, test and build globs, parts, slice cut, range form, headings, line count, finding counts)")
    return 0


def main(argv):
    args, config = argv[1:], DEFAULT_CONFIG
    if "-h" in args or "--help" in args:
        print(__doc__.strip())
        return 0
    if "--config" in args[:-1]:
        at = args.index("--config")
        config = args[at + 1]
        del args[at:at + 2]
    if any(arg.startswith("-") for arg in args) and args != ["--self-test"]:
        # No run dir, report or range starts with a dash: an option this script does not have
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        if args == ["--self-test"]:
            return self_test()
        if args[:1] == ["scope"] and (len(args) == 2 or len(args) == 3 and (is_range(args[2]) or args[2] == "overview")):
            overview = args[2:] == ["overview"]
            return scope(config, args[1], "" if overview or len(args) == 2 else args[2], overview)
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
