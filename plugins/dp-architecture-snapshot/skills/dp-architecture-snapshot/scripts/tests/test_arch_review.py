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
PLUGIN_LINK = SKILL_DIR.parent.parent / "bin" / "arch-review.py"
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

    def test_the_plugin_link_runs_the_check_beside_the_script_not_one_on_path(self) -> None:
        decoy = self.root / "bin"
        decoy.mkdir()
        (decoy / "arch-check.py").write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
        (decoy / "arch-check.py").chmod(0o755)
        path = os.pathsep.join([str(decoy), os.path.dirname(shutil.which("git") or "")])
        done = self.review("--config", str(self.config), "scope", str(self.run_dir), script=PLUGIN_LINK, env={"PATH": path})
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


if __name__ == "__main__":
    unittest.main()
