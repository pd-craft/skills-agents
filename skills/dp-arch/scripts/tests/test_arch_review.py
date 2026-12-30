#!/usr/bin/env python3
"""Fixture tests for arch-review.py: its own self-test, and what a run writes from a config, a code and a docs repo."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixture_env import ENV

SKILL_DIR = Path(__file__).resolve().parent.parent.parent
SCRIPT = SKILL_DIR / "scripts" / "arch-review.py"
CONFIG = "docs/architecture/arch-check.json"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()


def commit(repo: Path, files: dict[str, str], message: str) -> str:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "log", "-1", "--format=%h %s")


class ArchReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.code, self.docs, self.run_dir = self.root / "code", self.root / "docs", self.root / "run"
        for repo in (self.code, self.docs):
            repo.mkdir()
            git(repo, "init", "-q")
        self.code_commit = commit(self.code, {"src/a/api/read.txt": "one\ntwo\n", "src/b/impl.txt": "use a\n"}, "The code")
        self.config = self.docs / CONFIG
        self.docs_commit = commit(self.docs, {CONFIG: json.dumps({
            "config_version": 1,
            "repos": {"code": "../../../code", "docs": "../.."},
            "languages": {"text": {"extensions": [".txt"], "resolver": "path", "import_regexes": ["^use (.+)"]}},
            "kinds": [{"name": "part", "repo": "code", "language": "text", "globs": ["src/**"],
                       "block_regex": "src/(?P<block>[^/]+)/", "may_import_kinds": ["part"]}],
            "hot_globs": {"hot": ["src/a/**"]},
            "critical": {"hot_groups": ["hot"], "persisted": []},
        })}, "The docs")

    def review(self, *args: str, cwd: Path | None = None, script: Path = SCRIPT,
               env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-I", str(script), *args], capture_output=True, text=True,
                              cwd=cwd or self.root, env={**ENV, **(env or {})})

    def scope_lines(self) -> list[str]:
        return (self.run_dir / "scope.md").read_text(encoding="utf-8").splitlines()

    def test_self_test_passes(self) -> None:
        done = self.review("--self-test")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertTrue(done.stdout.startswith("self-test: ok"), msg=done.stdout)

    def test_scope_names_both_commits_the_skill_dir_and_no_project_part(self) -> None:
        (self.docs / "draft.md").write_text("x\n", encoding="utf-8")
        done = self.review("--config", str(self.config), "scope", str(self.run_dir))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        lines = self.scope_lines()
        self.assertIn(f"- Code: `code/`, a clone of `{self.code}` at {self.code_commit}", lines)
        self.assertIn(f"- Docs: `{self.docs}` at {self.docs_commit}; uncommitted files, read as they are: 1", lines)
        self.assertIn(f"- Skill dir: `{SKILL_DIR}`", lines)
        self.assertIn("- Project part: none", lines)

    def test_scope_names_the_project_part_beside_the_config(self) -> None:
        part = self.config.parent / "review.md"
        part.write_text("# Project part\n", encoding="utf-8")
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        self.assertIn(f"- Project part: `{part}`", self.scope_lines())

    def test_the_rule_sets_of_the_config_hold_in_the_run_dir(self) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        self.config.write_text(json.dumps({**config, "rule_sets": ["store"]}), encoding="utf-8")
        done = self.review("--config", str(self.config), "scope", str(self.run_dir))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        digest = self.review("--config", str(self.run_dir / "arch-check.json"), "digest", script=SCRIPT.parent / "arch-check.py")
        self.assertEqual((digest.returncode, digest.stdout.splitlines()[-1]), (0, "Rule sets: `store`"), msg=digest.stderr)

    def test_without_config_the_default_path_under_the_working_dir_is_read(self) -> None:
        self.assertEqual(self.review("scope", str(self.run_dir), cwd=self.docs).returncode, 0)
        self.assertIn(f"- Code: `code/`, a clone of `{self.code}` at {self.code_commit}", self.scope_lines())
        elsewhere = self.review("scope", str(self.root / "run2"), cwd=self.code)
        self.assertEqual(elsewhere.returncode, 2)
        self.assertIn(CONFIG, elsewhere.stderr)

    def test_config_repos_are_relative_to_the_real_dir_of_a_linked_config(self) -> None:
        # arch-check.py resolves the config path first, so a link to it elsewhere names the same repos
        link = self.root / "deep" / "er" / "linked.json"
        link.parent.mkdir(parents=True)
        link.symlink_to(self.config)
        done = self.review("--config", str(link), "scope", str(self.run_dir))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn(f"- Code: `code/`, a clone of `{self.code}` at {self.code_commit}", self.scope_lines())

    def test_config_without_a_value_is_a_usage_error(self) -> None:
        done = self.review("scope", str(self.run_dir), "--config")
        self.assertEqual(done.returncode, 2)
        self.assertIn("usage:", done.stderr)
        self.assertFalse(self.run_dir.exists())

    def test_help_prints_the_usage_and_an_unknown_option_is_refused_before_anything_is_written(self) -> None:
        for option in ("--help", "-h"):
            done = self.review("scope", option, cwd=self.root)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertIn("usage: arch-review.py", done.stdout)
        for args in (("scope", "--dry-run"), ("gate", "--all"), ("report", str(self.run_dir), "--force")):
            done = self.review(*args, cwd=self.root)
            self.assertEqual((done.returncode, done.stdout), (2, ""))
            self.assertIn("usage: arch-review.py", done.stderr)
        self.assertEqual(sorted(path.name for path in self.root.iterdir() if path.name.startswith("-")), [])

    def test_a_link_to_the_script_runs_the_check_beside_the_script_not_one_on_path(self) -> None:
        link = self.root / "arch-review.py"
        link.symlink_to(SCRIPT)
        decoy = self.root / "bin"
        decoy.mkdir()
        (decoy / "arch-check.py").write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
        (decoy / "arch-check.py").chmod(0o755)
        path = os.pathsep.join([str(decoy), os.path.dirname(shutil.which("git") or "")])
        done = self.review("--config", str(self.config), "scope", str(self.run_dir), script=link, env={"PATH": path})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn(f"- Skill dir: `{SKILL_DIR}`", self.scope_lines())
        # The blocks come from the check: src/a has its API in slice 00, both blocks are in slice 01
        self.assertEqual((self.run_dir / "slice-01.tsv").read_text(encoding="utf-8"), "2\tsrc/a/api/read.txt\n1\tsrc/b/impl.txt\n")

    def test_a_run_ends_with_a_gate_that_counts_lines_and_a_report_of_whole_results(self) -> None:
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        lists = sorted(self.run_dir.glob("slice-*.tsv"))
        for listed in lists:
            rows = [row.split("\t") for row in listed.read_text(encoding="utf-8").splitlines()]
            listed.with_suffix(".md").write_text("# Result\n" + "".join(f"read {n} {path}\n" for n, path in rows), encoding="utf-8")
        self.assertEqual(self.review("gate", str(self.run_dir)).returncode, 0)
        wrong = self.run_dir / "slice-01.md"
        wrong.write_text(wrong.read_text(encoding="utf-8").replace("read 1 src/b", "read 9 src/b"), encoding="utf-8")
        self.assertEqual(self.review("gate", str(self.run_dir)).returncode, 1)
        self.assertEqual((self.run_dir / "slice-01.todo.tsv").read_text(encoding="utf-8"), "1\tsrc/b/impl.txt\n")
        target = self.root / "report.md"
        target.write_text("STATUS: done\n", encoding="utf-8")
        self.assertEqual(self.review("report", str(self.run_dir), str(target)).returncode, 0)
        self.assertEqual(target.read_text(encoding="utf-8").count("### Result\n"), len(lists))
        self.assertEqual(self.review("report", str(self.run_dir), str(target)).returncode, 2)

    def test_the_report_counts_the_findings_by_their_head_lines_and_names_a_result_it_cannot_count(self) -> None:
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        results = {
            "slice-00.md": "# Findings\n### 1. HIGH: a button does nothing\n### 2. LOW: a name\n# Boundaries\n## 1. State (`x`)\n",
            "slice-01.md": "## Findings\n**1. MEDIUM. bold, not a heading**\n",
            "slice-01-2.md": "## Findings\nNo findings.\n",
        }
        for name, text in results.items():
            (self.run_dir / name).write_text(text, encoding="utf-8")
        target = self.root / "report.md"
        target.write_text("STATUS: done\n", encoding="utf-8")
        done = self.review("report", str(self.run_dir), str(target))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(done.stdout.splitlines(), [
            f"3 results appended to {target}",
            "findings (CRITICAL | HIGH | MEDIUM | LOW): 0 | 1 | 0 | 1",
            "slice-01: no finding in the form `### <n>. <SEVERITY>: <title>` and no line `No findings.`: its findings are not counted",
        ])
        report = target.read_text(encoding="utf-8")
        self.assertIn(
            "| Result | CRITICAL | HIGH | MEDIUM | LOW |\n|---|---|---|---|---|\n| slice-00 | 0 | 1 | 0 | 1 |\n| slice-01 | ? | ? | ? | ? |\n"
            "| slice-01-2 | 0 | 0 | 0 | 0 |\n| all | 0 | 1 | 0 | 1 |\n",
            report,
        )
        # The table stands between the head of the results and the first result
        self.assertLess(report.index("| all |"), report.index("## slice-00"))

    # --- What is read, and in which slice, comes from the check ------------------------------------------------

    def layered(self, **review: object) -> None:
        """A tree with an API kind, a wiring kind, tests, a generated dir the check leaves out, and a build file."""
        commit(self.code, {
            "src/a/index.txt": "a\n", "src/a/impl/one.txt": "use ../../b/index.txt\n", "src/a/impl/two.txt": "2\n",
            "src/a/__tests__/one.txt": "t\n", "src/a/impl/one.test.txt": "t\n", "src/a/gen/made.txt": "g\n",
            "src/b/index.txt": "b\n", "src/b/impl/three.txt": "use ../../a/index.txt\n",
            "src/app/main.txt": "use ../a/index.txt\nuse ../b/index.txt\n",
            "package.json": "{}\n", "notes/readme.md": "n\n",
        }, "Layers")
        git(self.code, "rm", "-q", "-r", "src/a/api", "src/b/impl.txt")
        git(self.code, "commit", "-q", "-m", "Only the layers")
        block = "src/(?P<block>[^/]+)/"
        self.config.write_text(json.dumps({
            "config_version": 1,
            "repos": {"web": "../../../code", "docs": "../.."},
            "languages": {"text": {"extensions": [".txt"], "exclude_globs": ["**/gen/**"], "resolver": "path",
                                   "import_regexes": ["^use (.+)"]}},
            "kinds": [
                {"name": "api", "repo": "web", "language": "text", "globs": ["src/*/index.txt"], "block_regex": block,
                 "is_api": True, "has_api_dir": True, "may_import_kinds": ["api"]},
                {"name": "app", "repo": "web", "language": "text", "globs": ["src/app/**"], "block_regex": block,
                 "can_wire_impl": True, "may_import_kinds": ["*"]},
                {"name": "impl", "repo": "web", "language": "text", "globs": ["src/**"], "block_regex": block,
                 "has_api_dir": True, "may_import_kinds": ["api"]},
            ],
            **({"review": review} if review else {}),
        }), encoding="utf-8")

    def slice_paths(self, number: int) -> list[str]:
        rows = (self.run_dir / f"slice-{number:02d}.tsv").read_text(encoding="utf-8").splitlines()
        return [row.split("\t")[1] for row in rows]

    def test_slices_hold_what_the_check_lists_without_tests_and_slice_00_the_apis_the_wiring_and_the_build_files(self) -> None:
        self.layered()
        done = self.review("--config", str(self.config), "scope", str(self.run_dir))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        # No `critical`, no `hot_globs`, the code repo under another alias than `code`: all read from the check's config
        self.assertEqual(self.slice_paths(0), ["package.json", "src/a/index.txt", "src/app/main.txt", "src/b/index.txt"])
        self.assertEqual(self.slice_paths(1), [
            "src/a/impl/one.txt", "src/a/impl/two.txt", "src/a/index.txt", "src/app/main.txt", "src/b/impl/three.txt",
            "src/b/index.txt"])
        self.assertFalse((self.run_dir / "slice-02.tsv").exists())
        self.assertIn("| 01 | text | 6 | 88 | a, app, b |", self.scope_lines())

    def test_the_review_key_names_other_tests_and_build_files(self) -> None:
        self.layered(test_globs=["**/impl/two.txt"], build_globs=["notes/*.md"])
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        self.assertEqual(self.slice_paths(0), ["notes/readme.md", "src/a/index.txt", "src/app/main.txt", "src/b/index.txt"])
        self.assertEqual(self.slice_paths(1), [
            "src/a/__tests__/one.txt", "src/a/impl/one.test.txt", "src/a/impl/one.txt", "src/a/index.txt", "src/app/main.txt",
            "src/b/impl/three.txt", "src/b/index.txt"])

    def test_a_block_over_the_slice_size_is_cut_in_parts_by_path(self) -> None:
        self.layered(slice_bytes=24)
        done = self.review("--config", str(self.config), "scope", str(self.run_dir))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        # Block a holds 22 + 2 + 2 bytes: two files fill a part, the third is the next; block b (24) stays whole
        self.assertEqual([self.slice_paths(n) for n in (1, 2, 3, 4)], [
            ["src/a/impl/one.txt", "src/a/impl/two.txt"], ["src/a/index.txt"], ["src/app/main.txt"],
            ["src/b/impl/three.txt", "src/b/index.txt"]])
        rows = [line for line in self.scope_lines() if line.startswith("| 0")]
        self.assertEqual([row.split(" | ")[4].rstrip(" |") for row in rows[1:]], ["a (1 of 2)", "a (2 of 2)", "app", "b"])
        # One file over the size is a part of its own; slice 00 is never cut: the whole is read in one run
        self.assertEqual(["over the slice size 24" in row for row in rows], [True, False, False, True, False])

    def test_an_overview_is_slice_00_alone_and_its_result_is_the_report(self) -> None:
        self.layered()
        done = self.review("--config", str(self.config), "scope", str(self.run_dir), "overview")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(sorted(path.name for path in self.run_dir.glob("slice-*")), ["slice-00.tsv"])
        self.assertIn("- Overview: slice 00 alone; the other 6 files in scope are read only where it leads there", self.scope_lines())
        result = "STATUS: done\n# Result\n" + "".join(f"read 1 {path}\n" for path in self.slice_paths(0)[1:]) + "read 1 package.json\n"
        (self.run_dir / "slice-00.md").write_text(result, encoding="utf-8")
        gate = self.review("gate", str(self.run_dir))
        self.assertEqual((gate.returncode, gate.stdout), (1, "slice-00: 1 of 4 files not read, list slice-00.todo.tsv\n"))  # src/app/main.txt has two lines
        (self.run_dir / "slice-00.md").write_text(result.replace("read 1 src/app", "read 2 src/app"), encoding="utf-8")
        self.assertEqual(self.review("gate", str(self.run_dir)).returncode, 0)
        target = self.root / "overview.md"
        self.assertEqual(self.review("report", str(self.run_dir), str(target)).returncode, 0)
        self.assertEqual(target.read_text(encoding="utf-8"), result.replace("read 1 src/app", "read 2 src/app"))

    def test_a_full_review_has_no_report_before_its_merge_run(self) -> None:
        self.layered()
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        (self.run_dir / "slice-00.md").write_text("# Result\n", encoding="utf-8")
        done = self.review("report", str(self.run_dir), str(self.root / "none.md"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("the merge run writes it", done.stderr)

    def test_an_overview_with_no_api_no_wiring_and_no_block_that_nothing_imports_is_refused(self) -> None:
        self.layered()
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["kinds"] = [{**config["kinds"][2], "has_api_dir": False, "may_import_kinds": ["impl"]}]
        self.config.write_text(json.dumps(config), encoding="utf-8")
        git(self.code, "rm", "-q", "-r", "src/app")
        git(self.code, "commit", "-q", "-m", "No wiring")
        done = self.review("--config", str(self.config), "scope", str(self.run_dir), "overview")
        self.assertEqual(done.returncode, 2)
        self.assertIn("an overview reads the APIs and the wiring, and the config names none", done.stderr)
        full = self.review("--config", str(self.config), "scope", str(self.root / "run2"))
        self.assertEqual(full.returncode, 0)
        self.assertIn("- Slice 00 holds no source file: the config has no API kind and no wiring kind, and every block is "
                      "imported by another", (self.root / "run2" / "scope.md").read_text(encoding="utf-8").splitlines())

    def test_kinds_over_two_repos_need_the_one_to_review_named(self) -> None:
        self.layered()
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["repos"]["other"] = "../../../code"
        config["kinds"].append({**config["kinds"][2], "name": "far", "repo": "other", "globs": ["none/**"]})
        self.config.write_text(json.dumps(config), encoding="utf-8")
        done = self.review("--config", str(self.config), "scope", str(self.run_dir))
        self.assertEqual(done.returncode, 2)
        self.assertIn("the kinds name 2 repos (other, web): name the one to review in `review.repo`", done.stderr)
        config["review"] = {"repo": "web"}
        self.config.write_text(json.dumps(config), encoding="utf-8")
        self.assertEqual(self.review("--config", str(self.config), "scope", str(self.run_dir)).returncode, 0)
        self.assertEqual(self.slice_paths(0), ["package.json", "src/a/index.txt", "src/app/main.txt", "src/b/index.txt"])


if __name__ == "__main__":
    unittest.main()
