#!/usr/bin/env python3
"""Fixture tests for scripts/card-loader.py: real temp git repos and a fixture docs repo with cards."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from fixture_env import ENV

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from arch_common import CARD_SEPARATOR, CONVENTIONS_CARD_ID, HOOK_CONTEXT_LIMIT_CHARS, card_portion  # noqa: E402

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
# SessionStart fixtures: the languages and kinds that the check script's status mode needs.
SNAPSHOT_LANGUAGES = {
    "kotlin": {
        "extensions": [".kt"],
        "resolver": "package",
        "package_regex": r"^package\s+([\w.]+)",
        "import_regexes": [r"^import\s+([\w.*]+)"],
    },
    "cpp": {
        "extensions": [".h", ".cpp"],
        "resolver": "include",
        "import_regexes": [r'^\s*#include\s+([<"][^>"]+[>"])'],
    },
}
SNAPSHOT_KINDS = [
    {"name": "shared", "repo": "code", "language": "kotlin", "globs": ["shared/**/*.kt"],
     "may_import_kinds": ["shared"], "forbidden_imports": [r"^android\."]},
    {"name": "compose", "repo": "code", "language": "kotlin", "globs": ["composeApp/**/*.kt"],
     "may_import_kinds": ["shared", "compose"]},
    {"name": "engine", "repo": "code", "language": "cpp", "globs": ["engine/**"],
     "may_import_kinds": ["engine"]},
]
# The known-list key of the forbidden-import finding in REDUCE (check script: mode|rule|file|detail).
KNOWN_REDUCE = r"deps|forbidden-import|shared/src/commonMain/kotlin/com/example/app/services/state/impl/Reduce.kt|kind 'shared' forbids import 'android.os.Bundle' (matched /^android\./)"
SNAPSHOT_LINE = (
    "Architecture snapshot not clean: deps {deps}, cover 0, cards 0, text 0, fixed 0, stale 0 of 0. "
    "Details: skill dp-architecture-snapshot, mode all."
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
        env=ENV,
    )


def _git_init(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_config(path: Path, *, repos: dict[str, str], cards_repo: str, code_repo: str) -> None:
    config = {
        "config_version": 1,
        "repos": repos,
        # conventions off: only the conventions tests want the card, which would join every list of ids
        "cards": {"repo": cards_repo, "code_repo": code_repo, "card_globs": CARD_GLOBS, "conventions": False},
    }
    _write(path, json.dumps(config, indent=2) + "\n")


def _card_ids(result: dict | None) -> list[str]:
    if result is None:
        return []
    return re.findall(r"^<!-- card: (\S+) -->$", result["hookSpecificOutput"]["additionalContext"], flags=re.M)


# Portion tests: a probe file that only the sized cards match (kotlin.md would match a .kt probe).
PROBE = "sized/probe.txt"
SIZED_GLOB = "sized/**"
LIMIT = HOOK_CONTEXT_LIMIT_CHARS
SEP = len(CARD_SEPARATOR)
HALF = LIMIT // 2
SMALL = LIMIT // 10
THIRD = LIMIT // 3  # any two of three such portions fit under the limit, all three do not


def sized_text(card: str, portion_chars: int) -> str:
    """Card text whose portion, as the loader sends it under the id `card`, is exactly portion_chars long."""
    text = card_text(card, [SIZED_GLOB]) + "x"  # a non-space last character: strip() keeps it
    return text + "x" * (portion_chars - len(card_portion(card, text)))


class CardLoaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.state_dir = self.tmp / "state"
        self.log_path = self.tmp / "loads.jsonl"
        self.profiles = self.tmp / "profiles"
        self.script = SCRIPT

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

    def _start(self, *, args: list[str] | None = None, env: dict[str, str] | None = None) -> subprocess.Popen[str]:
        base_env = {k: v for k, v in ENV.items() if k not in LOADER_ENV}
        base_env["HOME"] = str(self.home)
        base_env.update(env or {})
        # -I as the hook runs it; -B keeps bytecode out of the skill dir.
        return subprocess.Popen(
            [sys.executable, "-I", "-B", str(self.script), *(self._args() if args is None else args)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=base_env,
            cwd=str(self.tmp),
        )

    def _run(self, stdin: str, *, args: list[str] | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        with self._start(args=args, env=env) as proc:
            out, err = proc.communicate(stdin)
        return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)

    def _hook(self, payload: dict, *, args: list[str] | None = None, env: dict[str, str] | None = None) -> dict | None:
        proc = self._run(json.dumps(payload), args=args, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        out = proc.stdout.strip()
        return json.loads(out) if out else None

    def _assert_silent_failure(self, proc: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))
        self.assertEqual(len(proc.stderr.splitlines()), 1, proc.stderr)
        self.assertTrue(proc.stderr.startswith("card-loader: "))

    def _use_copied_skill(self) -> Path:
        """The loader in a skill dir of its own, with short time limits; returns that dir."""
        skill = self.tmp / "skill"
        (skill / "scripts").mkdir(parents=True)
        shutil.copy(SCRIPT.parent / "arch_common.py", skill / "scripts")
        text, count = re.subn(r"^(GIT|STATUS)_TIMEOUT_S = \d+$", r"\1_TIMEOUT_S = 0.3", SCRIPT.read_text(encoding="utf-8"), flags=re.M)
        self.assertEqual(count, 2)
        self.script = skill / "scripts/card-loader.py"
        _write(self.script, text)
        return skill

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

    def test_reset_covers_the_named_agent_or_the_whole_session(self) -> None:
        def seen(session: str, agent: str | None) -> bool:
            return self._hook(self._read(session, self.code / JNI, agent=agent)) is None

        agents = [("sess-a", None), ("sess-a", "sub-1"), ("sess-a2", None)]
        self.assertEqual([seen(*a) for a in agents], [False, False, False])
        self._hook({"hook_event_name": "PreCompact", "session_id": "sess-a", "agent_id": "sub-1"})
        self.assertEqual([seen(*a) for a in agents], [True, False, True])
        self._hook({"hook_event_name": "PreCompact", "session_id": "sess-a"})
        self.assertEqual([seen(*a) for a in agents], [False, False, True])

    def test_parallel_reads_inject_each_card_exactly_once(self) -> None:
        # One session reads several files at once, so its hook processes run at the same time.
        files = [REDUCE, STATE_API, UI_FILE, UI_FILE] * 5
        procs = [self._start() for _ in files]
        time.sleep(0.5)  # all are up and wait for stdin
        for proc, rel in zip(procs, files):
            proc.stdin.write(json.dumps(self._read("sess-par", self.code / rel)))
            proc.stdin.close()
        injected: list[str] = []
        for proc in procs:
            out, err = proc.stdout.read(), proc.stderr.read()
            proc.stdout.close()
            proc.stderr.close()
            self.assertEqual((proc.wait(), err), (0, ""))
            injected += _card_ids(json.loads(out) if out else None)
        self.assertEqual(sorted(injected), [card_id("kotlin.md"), card_id("state.md"), card_id("ui.md")])

    def test_parallel_reads_send_each_portion_once_and_leave_none_behind(self) -> None:
        ids = self._sized_cards({f"size-{i}.md": THIRD for i in range(1, 6)})
        payload = json.dumps(self._read("sess-parallel-portions", self.code / PROBE))
        procs = [self._start() for _ in range(6)]
        for proc in procs:
            proc.stdin.write(payload)
            proc.stdin.close()
            proc.stdin = None
        sent: list[str] = []
        for proc in procs:
            with proc:
                out, err = proc.communicate()
            self.assertEqual((proc.returncode, err), (0, ""))
            if out:
                result = json.loads(out)
                self.assertLessEqual(len(result["hookSpecificOutput"]["additionalContext"]), LIMIT)
                sent += _card_ids(result)
        while (result := self._probe("sess-parallel-portions")) is not None:
            sent += _card_ids(result)
        self.assertEqual(sorted(sent), ids)

    def test_a_damaged_state_file_costs_a_repeat_at_most(self) -> None:
        payload = self._read("sess-bad", self.code / REDUCE)
        self._hook(payload)
        (state_file,) = self.state_dir.iterdir()
        state_file.write_bytes(b"\xff\xfe[\x00 cut")
        self.assertEqual(_card_ids(self._hook(payload)), [card_id("kotlin.md"), card_id("state.md")])
        self.assertIsNone(self._hook(payload))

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

    def test_code_repo_dir_below_its_git_root_matches_relative_to_that_dir(self) -> None:
        # As the check script reads the same globs: relative to the configured dir, not to the git root
        _write_config(self.config, repos={"docs": "../..", "code": "../../../code/engine"}, cards_repo="docs", code_repo="code")
        _write(self.docs / CARD_DIR / "kernels.md", card_text("kernels", ["dsp/**"]))
        for n, checkout in enumerate((self.code, self.worktree)):
            res = self._hook(self._read(f"sess-sub-{n}", checkout / MIXER))
            self.assertEqual(_card_ids(res), [card_id("kernels.md")])
            self.assertIsNone(self._hook(self._read(f"sess-sub-{n}", checkout / REDUCE)))  # same git repo, outside the dir

    def test_a_git_dir_of_the_caller_changes_nothing(self) -> None:
        # A session started from a git hook inherits it
        env = {"GIT_DIR": str(self.docs / ".git")}
        loose = self.tmp / "loose"
        _write(loose / REDUCE, "// stub\n")
        self.assertIsNone(self._hook(self._read("sess-gitdir", loose / REDUCE), env=env))
        self.assertEqual(
            _card_ids(self._hook(self._read("sess-gitdir", self.code / "engine/../" / REDUCE), env=env)),
            [card_id("kotlin.md"), card_id("state.md")],
        )

        self._setup_snapshot()
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["cards"]["watched_globs"] = ["docs/architecture/system.md"]
        _write(self.config, json.dumps(config))
        head = subprocess.run(
            ["git", "-C", str(self.code), "rev-parse", "HEAD"], check=True, capture_output=True, text=True, env=ENV
        ).stdout.strip()
        _write(self.docs / "docs/architecture/system.md", f'---\nchecked: {head}\nwatch: ["**"]\n---\n')
        self.assertIsNone(self._hook(self._session_start(), env=env))

    def test_relative_symlinked_and_dotted_paths_name_the_same_file(self) -> None:
        link = self.tmp / "link"
        link.symlink_to(self.code / "engine", target_is_directory=True)
        forms = {
            "relative to the payload's cwd": f"../code/{MIXER}",
            "through a symlink": str(link / "dsp/mixer_kernel.cpp"),
            "dots": str(self.code / "shared/../engine/./dsp/mixer_kernel.cpp"),
            "new file in a new dir through a symlink": str(link / "dsp/new/kernel.cpp"),
        }
        for n, (label, file_path) in enumerate(forms.items()):
            with self.subTest(label):
                payload = self._read(f"sess-form-{n}", self.code)
                payload["tool_input"]["file_path"] = file_path
                self.assertEqual(_card_ids(self._hook(payload)), [card_id("engine.md")])
        payload["tool_input"]["file_path"] = ".."
        self.assertIsNone(self._hook(payload))

    def test_other_tools_and_git_internals_get_nothing(self) -> None:
        self.assertIsNone(self._hook(self._read("sess-none", self.code / REDUCE, tool="Bash")))
        self.assertIsNone(self._hook(self._read("sess-none", self.code / ".git" / REDUCE)))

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
        self.assertIsNone(self._hook(self._session_start(), args=["--config", str(empty / "missing.json"), *state_args]))
        # A config with no cards section: a project that only uses the check script
        no_cards = empty / "no-cards.json"
        _write(no_cards, json.dumps({"config_version": 1, "repos": {"code": "../code"}, "kinds": []}))
        self.assertIsNone(self._hook(self._read("sess-nocfg", self.code / REDUCE), args=["--config", str(no_cards), *state_args]))
        self.assertFalse(self.state_dir.exists())

    def test_ids_with_path_characters_stay_inside_the_state_dir(self) -> None:
        self.assertIsNotNone(self._hook(self._read("../s/1", self.code / MIXER, agent="a/../b")))
        self.assertEqual([p.name for p in self.state_dir.iterdir()], [".._s_1__a_.._b.txt"])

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
                    if (d / f"{session}__main.txt").exists()
                ]
                self.assertEqual(written, [str(expected_dirs[label])])

    def test_empty_stdin_prints_nothing(self) -> None:
        proc = self._run("")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, "", ""))

    def test_every_failure_is_one_stderr_line_and_exit_zero(self) -> None:
        payload = json.dumps(self._read("sess-fail", self.code / REDUCE))
        broken = self.tmp / "broken.json"
        broken.write_text("{", encoding="utf-8")
        no_git = self.tmp / "no-git"
        no_git.mkdir()
        cases = {
            "payload is no JSON": ("{not json", {}),
            "payload is no object": ("[1]", {}),
            "config is no JSON": (payload, {"args": ["--config", str(broken), "--state-dir", str(self.state_dir)]}),
            "state dir is a file": (payload, {"args": ["--config", str(self.config), "--state-dir", str(broken)]}),
            "git is missing": (payload, {"env": {"PATH": str(no_git)}}),
        }
        for label, (stdin, options) in cases.items():
            with self.subTest(label):
                self._assert_silent_failure(self._run(stdin, **options))
        with self.subTest("card is not UTF-8"):
            (self.docs / CARD_DIR / "kotlin.md").write_bytes(b"\xff")
            self._assert_silent_failure(self._run(payload))

    def test_a_git_that_hangs_is_given_up(self) -> None:
        self._use_copied_skill()
        fake = self.tmp / "bin/git"
        _write(fake, "#!/bin/sh\nexec /bin/sleep 5\n")
        fake.chmod(0o755)
        start = time.monotonic()
        self._assert_silent_failure(self._run(json.dumps(self._read("sess-hang", self.code / REDUCE)), env={"PATH": str(fake.parent)}))
        self.assertLess(time.monotonic() - start, 4)

    def test_a_status_check_that_hangs_or_prints_no_status_gives_no_line(self) -> None:
        checker = self._use_copied_skill() / "scripts/arch-check.py"
        # The hanging one has a child of its own that keeps the output pipe open
        for label, code in {
            "hangs": "import subprocess\nsubprocess.run(['/bin/sleep', '5'])\n",
            "no JSON": "print('arch: clean')\n",
            "other JSON": "print('{}')\n",
            "JSON without line": "import json\nprint(json.dumps({'clean': False, 'modes': {}, 'fixed': 0, 'stale': 0, 'watched': 0}))\n",
        }.items():
            with self.subTest(label):
                _write(checker, code)
                start = time.monotonic()
                self._assert_silent_failure(self._run(json.dumps(self._session_start())))
                self.assertLess(time.monotonic() - start, 4)

    def test_an_unwritable_log_costs_no_card_and_no_session_line(self) -> None:
        self._setup_snapshot()
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        args = ["--config", str(self.config), "--state-dir", str(self.state_dir), "--log", str(self.tmp)]  # a dir
        for payload in (self._read("sess-log", self.code / JNI), self._session_start()):
            with self.subTest(payload["hook_event_name"]):
                proc = self._run(json.dumps(payload), args=args)
                self.assertEqual(proc.returncode, 0)
                self.assertIn("additionalContext", json.loads(proc.stdout)["hookSpecificOutput"])
                self.assertEqual(len(proc.stderr.splitlines()), 1)

    def test_payload_and_output_do_not_depend_on_the_callers_encoding(self) -> None:
        _write(self.docs / CARD_DIR / "accents.md", card_text("a \u2192 b", ["\u00e9/**"]))
        payload = json.dumps(self._read("sess-enc", self.code / "\u00e9/x.txt"), ensure_ascii=False).encode("utf-8")
        env = {**{k: v for k, v in ENV.items() if k not in LOADER_ENV}, "HOME": str(self.home), "PYTHONIOENCODING": "latin-1"}
        # Without -I: isolated mode ignores PYTHONIOENCODING, which stands here for a locale that is not UTF-8
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), *self._args()], input=payload, capture_output=True, env=env)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""))
        self.assertIn("a \u2192 b", json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_unknown_option_exits_zero_because_two_would_block_the_tool_call(self) -> None:
        proc = self._run(json.dumps(self._read("sess-opt", self.code / REDUCE)), args=[*self._args(), "--no-such-option"])
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))
        self.assertIn("unrecognized arguments: --no-such-option", proc.stderr)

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

    def test_log_path_comes_from_the_env(self) -> None:
        env = {"DP_ARCHITECTURE_SNAPSHOT_LOADER_LOG": str(self.log_path)}
        args = ["--config", str(self.config), "--state-dir", str(self.state_dir)]
        self._hook(self._read("sess-logenv", self.code / MIXER), args=args, env=env)
        self.assertEqual(self._log_records()[0]["injected"], [card_id("engine.md")])

    def test_config_comes_from_option_then_env_then_project_dir_then_payload_cwd(self) -> None:
        state_args = ["--state-dir", str(self.state_dir)]
        expected = [card_id("kotlin.md"), card_id("state.md")]
        via_option = self._hook(
            self._read("sess-cfg-opt", self.code / REDUCE),
            args=["--config", str(self.config), *state_args],
            env={"DP_ARCHITECTURE_SNAPSHOT_CONFIG": str(self.tmp / "missing.json")},
        )
        self.assertEqual(_card_ids(via_option), expected)
        via_env = self._hook(
            self._read("sess-cfg-env", self.code / REDUCE),
            args=state_args,
            env={"DP_ARCHITECTURE_SNAPSHOT_CONFIG": str(self.config), "CLAUDE_PROJECT_DIR": str(self.tmp)},
        )
        self.assertEqual(_card_ids(via_env), expected)
        # A project's settings hold no host path: relative to the project dir, whatever dir the hook starts in
        via_relative_env = self._hook(
            self._read("sess-cfg-env-rel", self.code / REDUCE),
            args=state_args,
            env={
                "DP_ARCHITECTURE_SNAPSHOT_CONFIG": self.config.relative_to(self.docs).as_posix(),
                "CLAUDE_PROJECT_DIR": str(self.docs),
            },
        )
        self.assertEqual(_card_ids(via_relative_env), expected)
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

    def test_profiles_dir_defaults_to_the_one_of_the_skill_behind_a_symlink(self) -> None:
        skill = self._use_copied_skill()
        _write(skill / "profiles/kt/cards/lang.md", card_text("lang", ["**/*.kt"]))
        (self.tmp / "installed").symlink_to(skill, target_is_directory=True)
        self.script = self.tmp / "installed/scripts/card-loader.py"
        self._set_profiles("kt")
        res = self._hook(self._read("sess-defprof", self.code / REDUCE))
        self.assertEqual(_card_ids(res), [card_id("kotlin.md"), card_id("state.md"), "profile:kt/lang.md"])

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

    # --- Hook size limit: the cards of one call go out as portions that fit the limit ---------

    def _sized_cards(self, portions: dict[str, int]) -> list[str]:
        """Writes cards by file name -> portion size, each matching only PROBE; returns their ids in order."""
        _write(self.code / PROBE, "// stub\n")
        for name, portion_chars in portions.items():
            _write(self.docs / CARD_DIR / name, sized_text(card_id(name), portion_chars))
        return [card_id(name) for name in portions]

    def _probe(self, session: str, *, agent: str | None = None, args: list[str] | None = None) -> dict | None:
        return self._hook(self._read(session, self.code / PROBE, agent=agent), args=args)

    def test_cards_that_do_not_fit_together_go_out_over_calls(self) -> None:
        ids = self._sized_cards({"size-1.md": THIRD, "size-2.md": THIRD, "size-3.md": THIRD})
        # The setup: any two of the three fit under the limit, all three do not
        self.assertLessEqual(2 * THIRD + SEP, LIMIT)
        self.assertGreater(3 * THIRD + 2 * SEP, LIMIT)

        first = self._probe("sess-portions")
        self.assertEqual(_card_ids(first), ids[:2])
        self.assertLessEqual(len(first["hookSpecificOutput"]["additionalContext"]), LIMIT)
        second = self._probe("sess-portions")
        self.assertEqual(_card_ids(second), ids[2:])
        self.assertLessEqual(len(second["hookSpecificOutput"]["additionalContext"]), LIMIT)
        self.assertIsNone(self._probe("sess-portions"))

    def test_a_card_longer_than_the_limit_is_never_sent_and_the_others_still_go_out(self) -> None:
        ids = self._sized_cards({"size-1.md": LIMIT + 1, "size-2.md": SMALL})
        self.assertEqual(_card_ids(self._probe("sess-long")), [ids[1]])
        self.assertIsNone(self._probe("sess-long"))  # never marked, so no later call sends it either
        records = self._log_records()
        self.assertEqual(records[0]["matched"], ids)
        self.assertEqual(records[0]["injected"], [ids[1]])

    def test_a_card_that_does_not_fit_is_passed_over_for_a_smaller_later_one(self) -> None:
        middle = HALF + SMALL
        ids = self._sized_cards({"size-1.md": HALF, "size-2.md": middle, "size-3.md": SMALL})
        # The first and the middle card do not fit together; the first and the last do
        self.assertGreater(HALF + SEP + middle, LIMIT)
        self.assertLessEqual(HALF + SEP + SMALL, LIMIT)
        self.assertEqual(_card_ids(self._probe("sess-skip")), [ids[0], ids[2]])
        self.assertEqual(_card_ids(self._probe("sess-skip")), [ids[1]])

    def test_a_string_of_exactly_the_limit_goes_whole_and_one_character_more_is_split(self) -> None:
        first = HALF
        last = LIMIT - first - SEP  # the two portions and the separator make exactly the limit
        ids = self._sized_cards({"size-1.md": first, "size-2.md": last})
        whole = self._probe("sess-exact")
        self.assertEqual(_card_ids(whole), ids)
        self.assertEqual(len(whole["hookSpecificOutput"]["additionalContext"]), LIMIT)

        self._sized_cards({"size-1.md": first, "size-2.md": last + 1})
        self.assertEqual(_card_ids(self._probe("sess-over")), [ids[0]])
        self.assertEqual(_card_ids(self._probe("sess-over")), [ids[1]])

    def test_a_project_card_comes_before_a_profile_card_in_the_sent_string(self) -> None:
        ids = self._sized_cards({"size-1.md": SMALL})
        profile_id = "profile:ts/size-2.md"
        _write(self.profiles / "ts" / "cards" / "size-2.md", sized_text(profile_id, SMALL))
        self._set_profiles("ts")
        self.assertEqual(_card_ids(self._probe("sess-order", args=self._profile_args())), [ids[0], profile_id])

    def test_session_start_starts_the_portions_again(self) -> None:
        self._setup_snapshot()
        ids = self._sized_cards({"size-1.md": THIRD, "size-2.md": THIRD, "size-3.md": THIRD})
        self.assertEqual(_card_ids(self._probe("sess-ss-portion")), ids[:2])
        self.assertEqual(_card_ids(self._probe("sess-ss-portion")), ids[2:])
        self._hook(self._session_start("sess-ss-portion"))  # a context line or none: the reset is what counts
        self.assertEqual(_card_ids(self._probe("sess-ss-portion")), ids[:2])

    def test_another_agent_gets_its_own_full_sequence_of_portions(self) -> None:
        ids = self._sized_cards({"size-1.md": THIRD, "size-2.md": THIRD, "size-3.md": THIRD})
        self.assertEqual(_card_ids(self._probe("sess-agents")), ids[:2])
        self.assertEqual(_card_ids(self._probe("sess-agents", agent="sub-1")), ids[:2])
        self.assertEqual(_card_ids(self._probe("sess-agents", agent="sub-1")), ids[2:])
        self.assertEqual(_card_ids(self._probe("sess-agents")), ids[2:])

    # --- The skill's conventions.md as the last card -------------------------------------------

    def _conventions(self, text: str | None, *, key: object = None) -> None:
        """conventions.md beside the fixture profiles dir (None: no file) and the config key (None: not in the config)."""
        if text is not None:
            _write(self.profiles.parent / "conventions.md", text)
        config = json.loads(self.config.read_text(encoding="utf-8"))
        del config["cards"]["conventions"]
        if key is not None:
            config["cards"]["conventions"] = key
        _write(self.config, json.dumps(config, indent=2) + "\n")

    def _ids(self, session: str, path: Path, *, agent: str | None = None) -> list[str]:
        return _card_ids(self._hook(self._read(session, path, agent=agent), args=self._profile_args()))

    def test_conventions_go_out_once_per_session_and_agent_after_project_and_profile_cards(self) -> None:
        self._conventions("# Rules\n\nFixture convention.\n")
        self._profile_card("kt", "a-lang.md", "lang", ["**/*.kt"])
        self._set_profiles("kt")
        expected = [card_id("kotlin.md"), card_id("state.md"), "profile:kt/a-lang.md", CONVENTIONS_CARD_ID]

        first = self._hook(self._read("sess-conv", self.code / REDUCE), args=self._profile_args())
        self.assertEqual(_card_ids(first), expected)
        self.assertTrue(first["hookSpecificOutput"]["additionalContext"].endswith("\nFixture convention."))
        self.assertEqual(self._ids("sess-conv", self.code / REDUCE), [])
        # Another file brings its own new card only
        self.assertEqual(self._ids("sess-conv", self.code / MIXER), [card_id("engine.md")])
        self.assertEqual(self._ids("sess-conv", self.code / REDUCE, agent="sub-1"), expected)
        self.assertEqual(self._ids("sess-conv-2", self.code / MIXER), [card_id("engine.md"), CONVENTIONS_CARD_ID])

    def test_conventions_key_false_never_sends_them_and_true_does(self) -> None:
        self._conventions("# Rules\n", key=False)
        self.assertEqual(self._ids("sess-conv-off", self.code / MIXER), [card_id("engine.md")])
        self.assertEqual(self._ids("sess-conv-off", self.code / MIXER), [])
        self._conventions("# Rules\n", key=True)
        self.assertEqual(self._ids("sess-conv-on", self.code / MIXER), [card_id("engine.md"), CONVENTIONS_CARD_ID])

    def test_a_conventions_value_that_is_no_boolean_does_not_send_them_and_keeps_the_other_cards(self) -> None:
        for n, bad in enumerate(("false", 0, [])):
            with self.subTest(value=bad):
                self._conventions("# Rules\n", key=bad)
                self.assertEqual(self._ids(f"sess-conv-odd-{n}", self.code / MIXER), [card_id("engine.md")])

    def test_a_code_repo_file_that_no_card_matches_does_not_bring_the_conventions(self) -> None:
        self._conventions("# Rules\n")
        for rel in ("README.md", "docs/architecture/arch-check.json"):
            _write(self.code / rel, "stub\n")
            self.assertEqual(self._ids("sess-conv-doc", self.code / rel), [])
        self.assertEqual(self._ids("sess-conv-doc", self.code / MIXER), [card_id("engine.md"), CONVENTIONS_CARD_ID])

    def test_conventions_wait_for_a_later_call_when_the_cards_fill_the_limit(self) -> None:
        self._conventions(sized_text(CONVENTIONS_CARD_ID, HALF))
        ids = self._sized_cards({"size-1.md": THIRD, "size-2.md": THIRD})
        self.assertGreater(2 * THIRD + HALF + 2 * SEP, LIMIT)
        self.assertEqual(self._ids("sess-conv-late", self.code / PROBE), ids)
        self.assertEqual(self._ids("sess-conv-late", self.code / PROBE), [CONVENTIONS_CARD_ID])
        self.assertEqual(self._ids("sess-conv-late", self.code / PROBE), [])

    def test_missing_or_unreadable_conventions_are_no_card_and_no_error(self) -> None:
        self._conventions(None)
        # _hook asserts exit 0 and an empty stderr
        self.assertEqual(self._ids("sess-conv-none", self.code / MIXER), [card_id("engine.md")])
        (self.profiles.parent / "conventions.md").write_bytes(b"\xff\xfe")
        self.assertEqual(self._ids("sess-conv-bad", self.code / MIXER), [card_id("engine.md")])

    def test_the_shipped_conventions_fit_the_limit_and_are_sent(self) -> None:
        self._conventions(None)
        text = (SCRIPT.parent.parent / "conventions.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(card_portion(CONVENTIONS_CARD_ID, text)), LIMIT)
        # No --profiles-dir: the loader finds the file of its own skill dir
        out = self._hook(self._read("sess-conv-real", self.code / MIXER))
        self.assertEqual(_card_ids(out), [card_id("engine.md"), CONVENTIONS_CARD_ID])
        self.assertIn(text.strip(), out["hookSpecificOutput"]["additionalContext"])

    # --- SessionStart: the snapshot's line ---------------------------------------------------

    def _setup_snapshot(self, *, config_version: int = 1, known: list[str] | None = None) -> None:
        """A snapshot that is clean as written: the check config's kinds, the code files, no card without code."""
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config.update(config_version=config_version, languages=SNAPSHOT_LANGUAGES, kinds=SNAPSHOT_KINDS)
        config["cards"]["disjoint_ignore_cards"] = ["kotlin.md"]
        if known is not None:
            config["baseline_file"] = "known.json"
            _write(self.docs / "docs/architecture/known.json", json.dumps(known))
        _write(self.config, json.dumps(config, indent=2) + "\n")
        (self.docs / CARD_DIR / "effects.md").unlink()  # its paths match no code file
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl")
        self._write_kotlin(STATE_API, "com.example.app.services.state.api")
        self._write_kotlin(UI_FILE, "com.example.app.ui.fx")

    def _write_kotlin(self, rel: str, package: str, *imports: str) -> None:
        _write(self.code / rel, f"package {package}\n" + "".join(f"import {name}\n" for name in imports))

    def _session_start(self, session: str = "sess-start") -> dict:
        return {"hook_event_name": "SessionStart", "session_id": session, "source": "startup", "cwd": str(self.docs)}

    def _session_line(self, out: dict | None) -> str:
        self.assertIsNotNone(out)
        return out["hookSpecificOutput"]["additionalContext"]

    def test_session_start_on_a_clean_snapshot_prints_nothing(self) -> None:
        self._setup_snapshot()
        self.assertIsNone(self._hook(self._session_start()))
        self.assertFalse(self._log_records()[-1]["line_out"])

    def test_session_start_on_one_boundary_finding_prints_one_context_line(self) -> None:
        self._setup_snapshot()
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        out = self._hook(self._session_start())
        self.assertEqual(
            out,
            {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": SNAPSHOT_LINE.format(deps=1)}},
        )
        self.assertTrue(self._log_records()[-1]["line_out"])

    def test_known_finding_that_covers_the_only_one_makes_the_snapshot_clean(self) -> None:
        self._setup_snapshot(known=[KNOWN_REDUCE])
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        self.assertIsNone(self._hook(self._session_start()))

    def test_known_list_covering_one_of_two_findings_names_the_new_one_and_the_known_count(self) -> None:
        self._setup_snapshot(known=[KNOWN_REDUCE])
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        self._write_kotlin(STATE_API, "com.example.app.services.state.api", "android.util.Log")
        line = self._session_line(self._hook(self._session_start()))
        self.assertEqual(
            line,
            "Architecture snapshot not clean: deps 1, cover 0, cards 0, text 0, fixed 0, stale 0 of 0 · 1 known. "
            "Details: skill dp-architecture-snapshot, mode all.",
        )

    def test_session_start_line_counts_a_text_finding_as_the_status_line_does(self) -> None:
        self._setup_snapshot()
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["languages"]["kotlin"]["forbidden_patterns"] = [{"pattern": "FIXME_TOKEN", "message": "no FIXME"}]
        _write(self.config, json.dumps(config, indent=2) + "\n")
        _write(self.code / REDUCE, "package com.example.app.services.state.impl\n// FIXME_TOKEN\n")
        self.assertEqual(
            self._session_line(self._hook(self._session_start())),
            "Architecture snapshot not clean: deps 0, cover 0, cards 0, text 1, fixed 0, stale 0 of 0. "
            "Details: skill dp-architecture-snapshot, mode all.",
        )

    def test_session_start_checks_the_profile_cards_of_the_given_profiles_dir(self) -> None:
        self._setup_snapshot()
        self._profile_card("fixture-only", "style.md", "style", ["**/*.kt"])
        self._set_profiles("fixture-only")
        self.assertIsNone(self._hook(self._session_start(), args=self._profile_args()))
        self.assertIn("cards 1,", self._session_line(self._hook(self._session_start())))  # the skill's own dir has no such profile

    def test_precompact_on_an_unclean_snapshot_prints_nothing_and_still_resets(self) -> None:
        self._setup_snapshot()
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        jni = self._read("sess-pc", self.code / JNI)
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(jni)))
        self.assertIsNone(self._hook({"hook_event_name": "PreCompact", "session_id": "sess-pc", "agent_id": "main"}))
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(jni)))

    def test_config_the_check_script_rejects_prints_nothing_and_exits_zero(self) -> None:
        self._setup_snapshot(config_version=2)
        proc = self._run(json.dumps(self._session_start()))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(
            proc.stderr.splitlines(),
            ["card-loader: arch status check failed: exit 2: error: unsupported config_version 2 (expected 1)"],
        )

    def test_session_start_resets_the_injected_cards_with_or_without_a_line(self) -> None:
        self._setup_snapshot()
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl", "android.os.Bundle")
        jni = self._read("sess-ss-reset", self.code / JNI)
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(jni)))
        self._session_line(self._hook(self._session_start("sess-ss-reset")))  # not clean: a line goes out
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(jni)))
        self._write_kotlin(REDUCE, "com.example.app.services.state.impl")  # fixed: clean, no line
        self.assertIsNone(self._hook(self._session_start("sess-ss-reset")))
        self.assertIn(card_id("audio-service.md"), _card_ids(self._hook(jni)))


if __name__ == "__main__":
    unittest.main()
