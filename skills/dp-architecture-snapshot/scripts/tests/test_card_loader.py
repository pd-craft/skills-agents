#!/usr/bin/env python3
"""Fixture tests for scripts/card-loader.py: real temp git repos and a fixture docs repo with cards."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "card-loader.py"
CARD_DIR = "docs/architecture/cards"
CARD_GLOBS = [f"{CARD_DIR}/*.md"]
# Fixture cards: name -> paths: globs. A project's own cards are not used here.
CARDS = {
    "kotlin.md": ["**/*.kt"],
    "state.md": ["**/services/state/**"],
    "ui.md": ["**/ui/**"],
    "effects.md": ["**/effects/**"],
    "engine.md": ["engine/dsp/**"],
    "audio-service.md": ["engine/jni/**"],
}
CODE_FILES = [
    "shared/src/commonMain/kotlin/com/example/app/services/state/impl/Reduce.kt",
    "shared/src/commonMain/kotlin/com/example/app/services/state/api/State.kt",
    "composeApp/src/commonMain/kotlin/com/example/app/ui/fx/FxListScreen.kt",
    "engine/dsp/mixer_kernel.cpp",
    "engine/jni/jni_bindings.cpp",
]
REDUCE, STATE_API, UI_FILE, MIXER, JNI = CODE_FILES
LOADER_ENV = (
    "DP_ARCHITECTURE_SNAPSHOT_CONFIG",
    "DP_ARCHITECTURE_SNAPSHOT_STATE_DIR",
    "DP_ARCHITECTURE_SNAPSHOT_LOADER_LOG",
    "CLAUDE_PLUGIN_DATA",
    "CLAUDE_PROJECT_DIR",
)


def card_id(name: str) -> str:
    return f"{CARD_DIR}/{name}"


def card_text(name: str, globs: list[str]) -> str:
    front = "\n".join(f'  - "{g}"' for g in globs)
    return f"---\npaths:\n{front}\n---\n# {name}\n\nFixture rule of {name}.\n"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _git_init(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_config(path: Path, *, repos: dict[str, str], cards_repo: str, code_repo: str) -> None:
    config = {
        "config_version": 1,
        "repos": repos,
        "cards": {"repo": cards_repo, "code_repo": code_repo, "card_globs": CARD_GLOBS},
    }
    _write(path, json.dumps(config, indent=2) + "\n")


def _card_ids(result: dict | None) -> list[str]:
    if result is None:
        return []
    return re.findall(r"^<!-- card: (\S+) -->$", result["hookSpecificOutput"]["additionalContext"], flags=re.M)


class CardLoaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.state_dir = self.tmp / "state"
        self.log_path = self.tmp / "loads.jsonl"
        self.profiles = self.tmp / "profiles"

        # Docs repo with the cards and the check config; the config names the docs repo and the code repo.
        self.docs = self.tmp / "docs-repo"
        _git_init(self.docs)
        for name, globs in CARDS.items():
            _write(self.docs / CARD_DIR / name, card_text(name, globs))
        self.config = self.docs / "docs/architecture/arch-check.json"
        _write_config(self.config, repos={"docs": "../..", "code": "../../../code"}, cards_repo="docs", code_repo="code")

        # Code repo with a detached worktree, as a project checkout and its worktree.
        self.code = self.tmp / "code"
        _git_init(self.code)
        for rel in CODE_FILES:
            _write(self.code / rel, "// stub\n")
        _git(self.code, "add", ".")
        _git(self.code, "commit", "-q", "-m", "init")
        self.worktree = self.tmp / "code-wt"
        _git(self.code, "worktree", "add", "-q", "--detach", str(self.worktree), "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _args(self) -> list[str]:
        return ["--config", str(self.config), "--state-dir", str(self.state_dir), "--log", str(self.log_path)]

    def _run(self, stdin: str, *, args: list[str] | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        base_env = {k: v for k, v in os.environ.items() if k not in LOADER_ENV}
        base_env["HOME"] = str(self.home)
        base_env.update(env or {})
        # -I as the hook runs it; -B keeps bytecode out of the skill dir.
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *(self._args() if args is None else args)],
            input=stdin,
            capture_output=True,
            text=True,
            env=base_env,
            cwd=str(self.tmp),
        )

    def _hook(self, payload: dict, *, args: list[str] | None = None, env: dict[str, str] | None = None) -> dict | None:
        proc = self._run(json.dumps(payload), args=args, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        out = proc.stdout.strip()
        return json.loads(out) if out else None

    def _profile_args(self) -> list[str]:
        return [*self._args(), "--profiles-dir", str(self.profiles)]

    def _profile_card(self, profile: str, file_name: str, label: str, globs: list[str]) -> None:
        _write(self.profiles / profile / "cards" / file_name, card_text(label, globs))

    def _set_profiles(self, *names: str) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["profiles"] = list(names)
        _write(self.config, json.dumps(config, indent=2) + "\n")

    def _read(self, session: str, path: Path, *, tool: str = "Read", agent: str | None = None) -> dict:
        payload = {
            "hook_event_name": "PreToolUse",
            "session_id": session,
            "tool_name": tool,
            "tool_input": {"file_path": str(path)},
            "cwd": str(self.docs),
        }
        if agent:
            payload["agent_id"] = agent
        return payload

    def _log_records(self) -> list[dict]:
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()]

    def test_main_repo_matches_expected_cards_and_deduplicates(self) -> None:
        payload = self._read("sess-1", self.code / REDUCE)
        first = self._hook(payload)
        self.assertIsNotNone(first)
        ctx = first["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(ctx.startswith(f"<!-- card: {card_id('kotlin.md')} -->\n"))
        self.assertEqual(_card_ids(first), [card_id("kotlin.md"), card_id("state.md")])

        # Second read of same file in same session/agent injects nothing
        self.assertIsNone(self._hook(payload))

        # Log recorded non-zero bytes first, zero bytes second
        records = self._log_records()
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["repo_rel"], REDUCE)
        self.assertEqual(records[0]["injected"], [card_id("kotlin.md"), card_id("state.md")])
        self.assertGreater(records[0]["bytes_injected"], 0)
        self.assertEqual(records[1]["injected"], [])
        self.assertEqual(records[1]["bytes_injected"], 0)

    def test_detached_worktree_normalizes_to_same_cards(self) -> None:
        res = self._hook(self._read("sess-wt", self.worktree / MIXER, tool="Edit"))
        self.assertEqual(_card_ids(res), [card_id("engine.md")])

    def test_ui_then_state_api_injects_kotlin_once(self) -> None:
        first = self._hook(self._read("sess-multi", self.code / UI_FILE, tool="Edit"))
        self.assertEqual(_card_ids(first), [card_id("kotlin.md"), card_id("ui.md")])

        second = self._hook(self._read("sess-multi", self.code / STATE_API))
        self.assertEqual(_card_ids(second), [card_id("state.md")])

    def test_subagent_gets_independent_dedup_and_precompact_resets(self) -> None:
        main_payload = self._read("sess-reset", self.code / JNI, agent="main")
        sub_payload = dict(main_payload, agent_id="sub-1")

        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(main_payload)))
        self.assertIsNone(self._hook(main_payload))
        # Subagent in same session still gets its own injection
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(sub_payload)))

        # PreCompact resets main agent's dedup state
        self.assertIsNone(
            self._hook({"hook_event_name": "PreCompact", "session_id": "sess-reset", "agent_id": "main"})
        )
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(main_payload)))

    def test_write_new_file_and_ignore_docs_repo(self) -> None:
        new_file = self.code / "shared/src/commonMain/kotlin/com/example/app/effects/audio/NewEffect.kt"
        res = self._hook(self._read("sess-new", new_file, tool="Write"))
        self.assertEqual(_card_ids(res), [card_id("effects.md"), card_id("kotlin.md")])

        # Files in the docs repo are not code: a Kotlin file there matches no card
        self.assertIsNone(self._hook(self._read("sess-new", self.docs / "notes/Sample.kt")))

    def test_worktree_and_main_checkout_share_one_injection(self) -> None:
        in_worktree = self._hook(self._read("sess-share", self.worktree / MIXER))
        self.assertEqual(_card_ids(in_worktree), [card_id("engine.md")])
        self.assertIsNone(self._hook(self._read("sess-share", self.code / MIXER)))

    def test_file_in_an_unrelated_repo_or_outside_any_repo_gets_nothing(self) -> None:
        other = self.tmp / "other"
        _git_init(other)
        _write(other / MIXER, "// stub\n")
        loose = self.tmp / "loose"
        _write(loose / MIXER, "// stub\n")
        self.assertIsNone(self._hook(self._read("sess-out", other / MIXER)))
        self.assertIsNone(self._hook(self._read("sess-out", loose / MIXER)))

    def test_one_repo_project_gets_its_card(self) -> None:
        app = self.tmp / "app"
        _git_init(app)
        _write(app / CARD_DIR / "sources.md", card_text("sources", ["src/**/*.kt"]))
        _write(app / "src/main/Main.kt", "fun main() {}\n")
        config = app / "docs/architecture/arch-check.json"
        _write_config(config, repos={"app": "../.."}, cards_repo="app", code_repo="app")
        args = ["--config", str(config), "--state-dir", str(self.state_dir), "--log", str(self.log_path)]

        res = self._hook(self._read("sess-one", app / "src/main/Main.kt"), args=args)
        self.assertEqual(_card_ids(res), [card_id("sources.md")])
        # The card file is a doc in the same repo, not a path the card's globs name
        self.assertIsNone(self._hook(self._read("sess-one", app / CARD_DIR / "sources.md"), args=args))

    def test_no_config_prints_nothing_and_exits_zero(self) -> None:
        empty = self.tmp / "no-snapshot"
        empty.mkdir()
        state_args = ["--state-dir", str(self.state_dir)]
        # Project dir with no snapshot
        self.assertIsNone(
            self._hook(self._read("sess-nocfg", self.code / REDUCE), args=state_args, env={"CLAUDE_PROJECT_DIR": str(empty)})
        )
        # An explicit config that does not exist
        self.assertIsNone(
            self._hook(self._read("sess-nocfg", self.code / REDUCE), args=["--config", str(empty / "missing.json"), *state_args])
        )
        self.assertFalse(self.state_dir.exists())

    def test_state_dir_precedence_option_env_plugin_data_home(self) -> None:
        option_dir = self.tmp / "opt"
        env_dir = self.tmp / "env"
        plugin_dir = self.tmp / "plugin"
        home_dir = self.tmp / "home-x"
        config_args = ["--config", str(self.config), "--log", str(self.log_path)]
        expected_dirs = {
            "option": option_dir,
            "env": env_dir,
            "plugin data": plugin_dir / "card-loader-state",
            "home default": home_dir / ".local/state/dp-architecture-snapshot/card-loader-state",
        }
        cases = [
            ("option", [*config_args, "--state-dir", str(option_dir)], {"DP_ARCHITECTURE_SNAPSHOT_STATE_DIR": str(env_dir), "CLAUDE_PLUGIN_DATA": str(plugin_dir)}),
            ("env", config_args, {"DP_ARCHITECTURE_SNAPSHOT_STATE_DIR": str(env_dir), "CLAUDE_PLUGIN_DATA": str(plugin_dir)}),
            ("plugin data", config_args, {"CLAUDE_PLUGIN_DATA": str(plugin_dir)}),
            ("home default", config_args, {"HOME": str(home_dir)}),
        ]
        for n, (label, args, env) in enumerate(cases):
            with self.subTest(label):
                session = f"sess-state-{n}"
                res = self._hook(self._read(session, self.code / REDUCE), args=args, env=env)
                self.assertEqual(_card_ids(res), [card_id("kotlin.md"), card_id("state.md")])
                written = [
                    str(d) for d in expected_dirs.values()
                    if (d / f"{session}__main.json").exists()
                ]
                self.assertEqual(written, [str(expected_dirs[label])])

    def test_bad_json_on_stdin_exits_zero_with_one_stderr_line(self) -> None:
        proc = self._run("{not json", args=self._args())
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        lines = proc.stderr.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("card-loader: "))

    def test_code_repo_that_is_no_git_repo_matches_by_path(self) -> None:
        plain = self.tmp / "code-plain"
        _write(plain / MIXER, "// stub\n")
        _write(self.tmp / "code-plain-sibling" / MIXER, "// stub\n")
        config = self.docs / "docs/architecture/plain.json"
        _write_config(config, repos={"docs": "../..", "code": "../../../code-plain"}, cards_repo="docs", code_repo="code")
        args = ["--config", str(config), "--state-dir", str(self.state_dir), "--log", str(self.log_path)]

        res = self._hook(self._read("sess-plain", plain / MIXER), args=args)
        self.assertEqual(_card_ids(res), [card_id("engine.md")])
        # A sibling dir whose name starts with the code dir's name is outside it
        self.assertIsNone(self._hook(self._read("sess-plain", self.tmp / "code-plain-sibling" / MIXER), args=args))

    def test_subagent_payload_gets_the_card_the_main_session_has(self) -> None:
        main = self._hook(self._read("sess-h", self.code / REDUCE))
        self.assertEqual(_card_ids(main), [card_id("kotlin.md"), card_id("state.md")])
        sub = self._hook(self._read("sess-h", self.code / REDUCE, agent="sub-7"))
        self.assertEqual(_card_ids(sub), [card_id("kotlin.md"), card_id("state.md")])
        self.assertIsNone(self._hook(self._read("sess-h", self.code / REDUCE)))

    def test_config_comes_from_env_then_project_dir_then_payload_cwd(self) -> None:
        state_args = ["--state-dir", str(self.state_dir)]
        expected = [card_id("kotlin.md"), card_id("state.md")]
        via_env = self._hook(
            self._read("sess-cfg-env", self.code / REDUCE),
            args=state_args,
            env={"DP_ARCHITECTURE_SNAPSHOT_CONFIG": str(self.config)},
        )
        self.assertEqual(_card_ids(via_env), expected)
        via_project = self._hook(
            self._read("sess-cfg-proj", self.code / REDUCE),
            args=state_args,
            env={"CLAUDE_PROJECT_DIR": str(self.docs)},
        )
        self.assertEqual(_card_ids(via_project), expected)
        # No env: the payload's cwd is the project dir
        via_cwd = self._hook(self._read("sess-cfg-cwd", self.code / REDUCE), args=state_args)
        self.assertEqual(_card_ids(via_cwd), expected)

    def test_profile_card_loads_beside_a_matching_project_card(self) -> None:
        ts = self.code / "web/src/app/main.ts"
        _write(ts, "// stub\n")
        _write(self.docs / CARD_DIR / "web.md", card_text("web.md", ["**/*.ts"]))
        self._profile_card("ts", "typescript.md", "typescript", ["**/*.ts"])
        self._set_profiles("ts")

        res = self._hook(self._read("sess-prof", ts), args=self._profile_args())
        self.assertEqual(_card_ids(res), [card_id("web.md"), "profile:ts/typescript.md"])
        self.assertIn("Fixture rule of typescript.", res["hookSpecificOutput"]["additionalContext"])
        # The profile card's dedup id is its own id: a second read of the file injects nothing
        self.assertIsNone(self._hook(self._read("sess-prof", ts), args=self._profile_args()))
        # A Kotlin file matches no TypeScript card
        kt = self._hook(self._read("sess-prof", self.code / REDUCE), args=self._profile_args())
        self.assertEqual(_card_ids(kt), [card_id("kotlin.md"), card_id("state.md")])

    def test_same_named_project_card_replaces_the_profile_card(self) -> None:
        ts = self.code / "web/src/app/main.ts"
        _write(ts, "// stub\n")
        _write(self.docs / CARD_DIR / "web.md", card_text("web.md", ["**/*.ts"]))
        self._profile_card("ts", "web.md", "profile-web", ["**/*.ts"])
        self._set_profiles("ts")

        res = self._hook(self._read("sess-repl", ts), args=self._profile_args())
        self.assertEqual(_card_ids(res), [card_id("web.md")])
        ctx = res["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Fixture rule of web.md.", ctx)
        self.assertNotIn("profile-web", ctx)

    def test_no_profiles_key_loads_only_project_cards(self) -> None:
        self._profile_card("kt", "style.md", "style", ["**/*.kt"])
        res = self._hook(self._read("sess-nokey", self.code / REDUCE), args=self._profile_args())
        self.assertEqual(_card_ids(res), [card_id("kotlin.md"), card_id("state.md")])

    def test_named_profile_without_a_dir_or_cards_dir_is_ignored(self) -> None:
        (self.profiles / "bare").mkdir(parents=True)  # a profile dir with no cards/ dir
        self._set_profiles("missing", "bare")
        # _hook asserts exit 0 and an empty stderr: the missing and the bare profile are silent
        res = self._hook(self._read("sess-nodir", self.code / REDUCE), args=self._profile_args())
        self.assertEqual(_card_ids(res), [card_id("kotlin.md"), card_id("state.md")])

    def test_first_profile_wins_a_shared_card_file_name(self) -> None:
        self._profile_card("first", "lang.md", "first-lang", ["**/*.kt"])
        self._profile_card("second", "lang.md", "second-lang", ["**/*.kt"])
        self._profile_card("second", "other.md", "second-other", ["**/*.kt"])
        self._set_profiles("first", "second")

        res = self._hook(self._read("sess-first", self.code / REDUCE), args=self._profile_args())
        # Project cards first, then the profiles in list order, each by file name
        self.assertEqual(
            _card_ids(res),
            [card_id("kotlin.md"), card_id("state.md"), "profile:first/lang.md", "profile:second/other.md"],
        )
        ctx = res["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Fixture rule of first-lang.", ctx)
        self.assertNotIn("second-lang", ctx)


if __name__ == "__main__":
    unittest.main()
