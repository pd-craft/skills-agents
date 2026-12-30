#!/usr/bin/env python3
"""Fixture tests for arch-check.py (strictly topology-agnostic)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from fixture_env import ENV

SCRIPT = Path(__file__).resolve().parent.parent / "arch-check.py"
sys.path.insert(0, str(SCRIPT.parent))
from arch_common import (  # noqa: E402
    DEFAULT_PROFILES_DIR,
    compile_glob,
    front_matter_list,
    match_any_glob,
    own_dirs,
    parse_frontmatter,
)

def run_cli(
    config: Path | None,
    mode: str,
    as_json: bool = True,
    extra: tuple[str, ...] = (),
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> tuple[int, dict | str, str]:
    cmd = [sys.executable, str(SCRIPT), *(["--config", str(config)] if config else []), mode, *extra]
    if as_json:
        cmd.append("--json")
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, env={**ENV, **(env or {})})
    if as_json and proc.stdout.strip():
        try:
            return proc.returncode, json.loads(proc.stdout), proc.stderr
        except json.JSONDecodeError:
            pass
    return proc.returncode, proc.stdout, proc.stderr


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def gate_tail_lines() -> int:
    """GATE_TAIL_LINES of the script, read in a child process that runs with the test env (no bytecode written here)."""
    code = (
        "import importlib.util, sys\n"
        "spec = importlib.util.spec_from_file_location('arch_check', sys.argv[1])\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "sys.modules['arch_check'] = module\n"
        "spec.loader.exec_module(module)\n"
        "print(module.GATE_TAIL_LINES)\n"
    )
    proc = subprocess.run([sys.executable, "-c", code, str(SCRIPT)], capture_output=True, text=True, env=ENV, check=True)
    return int(proc.stdout)


class ArchCheckFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.code = self.root / "code"
        self.docs = self.root / "docs_repo"
        self.code.mkdir()
        self.docs.mkdir()
        self.config_path = self.docs / "docs" / "architecture" / "arch-check.json"
        self._build_clean_fixture()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _base_config(self) -> dict:
        return {
            "config_version": 1,
            "repos": {
                "code": "../../../code",
                "docs": "../..",
            },
            "languages": {
                "kotlin": {
                    "extensions": [".kt"],
                    "exclude_globs": ["**/build/**"],
                    "resolver": "package",
                    "package_regex": r"^package\s+([\w.]+)",
                    "root_package": "com.example",
                    "import_regexes": [r"^import\s+([\w.*]+)"],
                    "virtual_packages": {
                        "com.example.ui.resources": {
                            "block": "ui/resources",
                            "kind": "ui_foundation",
                            "is_api": True,
                        }
                    },
                },
                "cpp": {
                    "extensions": [".h", ".cpp"],
                    "exclude_globs": ["**/build/**"],
                    "resolver": "include",
                    "import_regexes": [r'^\s*#include\s+([<"][^>"]+[>"])'],
                    "include_roots": ["native"],
                },
            },
            "kinds": [
                {
                    "name": "domain",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/domain/**"],
                    "block_regex": r"com/example/(?P<block>domain/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain"],
                    "forbidden_imports": [r"^kotlinx\.coroutines\.", r"^android\."],
                },
                {
                    "name": "service_api",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/services/*/api/**"],
                    "block_regex": r"com/example/(?P<block>services/[^/]+)/api/",
                    "has_api_dir": True,
                    "is_api": True,
                    "may_import_kinds": ["domain", "service_api"],
                },
                {
                    "name": "service_impl",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/services/*/impl/**"],
                    "block_regex": r"com/example/(?P<block>services/[^/]+)/impl/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["domain", "service_api"],
                },
                {
                    "name": "ui_foundation",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["ui/src/**/kotlin/com/example/ui/{theme,markers}/**"],
                    "block_regex": r"com/example/(?P<block>ui/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain"],
                },
                {
                    "name": "ui_screen",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["ui/src/**/kotlin/com/example/ui/*/**"],
                    "block_regex": r"com/example/(?P<block>ui/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain", "ui_foundation", "service_api"],
                    "may_import_same_kind_other_block": False,
                },
                {
                    "name": "shell",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["app/src/**/kotlin/com/example/**"],
                    "block_regex": r"^(?P<block>app)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["*"],
                    "can_wire_impl": True,
                },
                {
                    "name": "native_api",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/api/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": True,
                    "may_import_kinds": [],
                    "forbidden_imports": [r"^<jni\.h>$"],
                },
                {
                    "name": "native_dsp",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/dsp/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": [],
                    "forbidden_imports": [r"^<jni\.h>$", r"^<vendor/", r"^<android/", r"^<thread>$", r"^<mutex>$"],
                },
                {
                    "name": "native_jni",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/jni/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["native_api"],
                },
                {
                    "name": "native_impl",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/{core,io}/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["native_api", "native_dsp"],
                    "forbidden_imports": [r"^<jni\.h>$"],
                },
            ],
            "exemptions": [
                {
                    "glob": "**/WiringRigTests.kt",
                    "reason": "test rig wires the impl",
                    "can_wire_impl": True,
                    "may_import_kinds": ["service_impl"],
                }
            ],
            "cards": {
                "repo": "docs",
                "code_repo": "code",
                "card_globs": ["docs/architecture/cards/*.md"],
                "disjoint_ignore_cards": ["kotlin.md"],
                "rules_dir": ".claude/rules",
                "size_caps": {
                    "docs/architecture/overview.md": 128,
                    "docs/architecture/cards/*.md": 512,
                },
                "watched_globs": ["docs/architecture/system.md"],
            },
            "baseline_file": None,
        }

    def _build_clean_fixture(self) -> None:
        write(self.config_path, json.dumps(self._base_config(), indent=2))
        # Kotlin files
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nenum class Mode { Fast, Slow }\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.domain.math.Mode.Fast\ninterface AlphaApi\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/impl/AlphaImpl.kt",
            "package com.example.services.alpha.impl\nimport com.example.services.alpha.api.AlphaApi\nclass AlphaImpl : AlphaApi\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            "package com.example.services.beta.api\nimport com.example.services.alpha.api.AlphaApi\ninterface BetaApi\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/theme/Theme.kt",
            "package com.example.ui.theme\nobject Theme\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt",
            "package com.example.ui.home\nimport com.example.ui.theme.Theme\nimport com.example.ui.resources.Res\nimport com.example.services.alpha.api.AlphaApi\nclass HomeScreen\n",
        )
        # Test rig that wires the impl; the exemption matches it
        write(
            self.code / "ui/src/commonTest/kotlin/com/example/ui/home/WiringRigTests.kt",
            "package com.example.ui.home\nimport com.example.services.alpha.impl.AlphaImpl\nclass WiringRigTests\n",
        )
        # Root-package shell file wiring impl
        write(
            self.code / "app/src/main/kotlin/com/example/AppShell.kt",
            "package com.example\nimport com.example.services.alpha.impl.AlphaImpl\nimport com.example.ui.home.HomeScreen\nclass AppShell\n",
        )
        # Build output excluded
        write(
            self.code / "app/build/generated/Ignored.kt",
            "package com.example.ignored\nclass Ignored\n",
        )
        # C++ files
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\n")
        write(self.code / "native/dsp/kernel.h", "#pragma once\n#include <cmath>\n")
        write(self.code / "native/core/engine.cpp", '#include "api/native.h"\n#include "dsp/kernel.h"\n')
        write(self.code / "native/jni/bridge.cpp", '#include <jni.h>\n#include "api/native.h"\n')

        # Docs / cards
        write(self.docs / "docs/architecture/overview.md", "# Overview\nShort.\n")
        write(
            self.docs / "docs/architecture/cards/domain.md",
            "---\npaths:\n  - \"**/domain/**\"\n---\n# Domain rules\n",
        )
        write(
            self.docs / "docs/architecture/cards/ui.md",
            "---\npaths:\n  - \"ui/**\"\n---\n# UI rules\n",
        )
        write(
            self.docs / "docs/architecture/cards/kotlin.md",
            "---\npaths:\n  - \"**/*.kt\"\n---\n# Kotlin rules\n",
        )

    def test_clean_fixture_passes_all(self) -> None:
        rc, data, err = run_cli(self.config_path, "all")
        self.assertEqual(rc, 0, msg=f"stderr={err}, data={data}")
        self.assertEqual(data["violations"], [])

    def test_all_runs_every_check_mode_and_prints_one_line_per_finding(self) -> None:
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        rc, out, err = run_cli(self.config_path, "all", as_json=False)
        self.assertEqual((rc, out), (0, "OK (deps, cover, cards, text, stale)\n"), msg=err)

        self._add_findings()
        self._add_deps_finding()
        write(self.code / "native/api/native.h", "#pragma once\n")
        self._git_commit_code("bump api")
        rc2, out2, err2 = run_cli(self.config_path, "all", as_json=False)
        self.assertEqual(rc2, 1, msg=err2)
        self.assertEqual(sorted(line.split(": ")[0] for line in out2.splitlines()), [
            "[cards:empty-card] docs/architecture/cards/ghost.md",
            f"[cover:uncovered-file] {self.ORPHAN_FILE}",
            "[deps:api-boundary] core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            f"[stale] docs/architecture/system.md (since {base})",
        ])

    def test_cross_block_import_past_api_dir_fails(self) -> None:
        self._add_deps_finding()
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        self.assertEqual([v["rule"] for v in data["violations"]], ["api-boundary"])

    def test_direction_break_and_peer_screen_fail(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nimport com.example.services.alpha.api.AlphaApi\nenum class Mode { Fast }\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/settings/SettingsScreen.kt",
            "package com.example.ui.settings\nimport com.example.ui.home.HomeScreen\nclass SettingsScreen\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        details = {v["file"]: v["detail"] for v in data["violations"] if v["rule"] == "direction"}
        self.assertEqual(details, {
            "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt":
                "kind 'domain' (domain/math) may not import kind 'service_api' (services/alpha) via 'com.example.services.alpha.api.AlphaApi'",
            "ui/src/commonMain/kotlin/com/example/ui/settings/SettingsScreen.kt":
                "kind 'ui_screen' (ui/settings) may not import peer block 'ui/home' via 'com.example.ui.home.HomeScreen'",
        })

    def test_cycle_fails(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.services.beta.api.BetaApi\ninterface AlphaApi\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        self.assertEqual(
            [(v["rule"], v["file"]) for v in data["violations"]],
            [("cycle", "services/alpha -> services/beta -> services/alpha")],
        )

    def test_import_of_an_exempt_file_makes_no_cycle(self) -> None:
        # services/alpha imports domain/math; the way back exists only in the exempt rig
        write(
            self.code / "core/src/commonTest/kotlin/com/example/domain/math/WiringRigTests.kt",
            "package com.example.domain.math\nimport com.example.services.alpha.impl.AlphaImpl\nclass WiringRigTests\n",
        )
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def _exempt_cycle(self) -> None:
        """services/alpha imports domain/math; the way back exists only in the exempt rig."""
        write(
            self.code / "core/src/commonTest/kotlin/com/example/domain/math/WiringRigTests.kt",
            "package com.example.domain.math\nimport com.example.services.alpha.impl.AlphaImpl\nclass WiringRigTests\n",
        )

    def test_a_cycle_that_an_exemption_hides_is_noted_and_fails_nothing(self) -> None:
        self._exempt_cycle()
        glob = self._base_config()["exemptions"][0]["glob"]
        note = f"(1 block cycle(s) hidden by an exemption, no failure: domain/math -> services/alpha -> domain/math by `{glob}`)"
        for mode, ok in (("deps", "OK (deps)"), ("all", "OK (deps, cover, cards, text, stale)")):
            rc, out, err = run_cli(self.config_path, mode, as_json=False)
            self.assertEqual((rc, out.splitlines()), (0, [note, ok]), msg=err)
            rc, data, err = run_cli(self.config_path, mode)
            self.assertEqual((rc, data["violations"], data["hidden_cycles"]), (
                0, [], [{"blocks": ["domain/math", "services/alpha"], "exemptions": [glob]}],
            ), msg=err)
        rc, out, err = run_cli(self.config_path, "cover", as_json=False)
        self.assertEqual((rc, out), (0, "OK (cover)\n"), msg=err)
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate: ok (0 gates)"]), msg=err)

        line = "arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 0) · 1 block cycle(s) hidden by an exemption"
        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc, out), (0, f"{line}\n"), msg=err)
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual((status["clean"], len(status["hidden_cycles"]), status["line"]), (True, 1, line))

    def test_a_cycle_that_is_a_finding_is_no_hidden_one_until_an_exempt_import_adds_a_block(self) -> None:
        # The rig's way back runs beside the same import of a file that no exemption matches: the cycle is a finding
        self._exempt_cycle()
        cfg = self._base_config()
        next(k for k in cfg["kinds"] if k["name"] == "domain")["may_import_kinds"].append("service_api")
        write(self.config_path, json.dumps(cfg))
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Back.kt",
            "package com.example.domain.math\nimport com.example.services.alpha.api.AlphaApi\nclass Back\n",
        )
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual((rc, [v["rule"] for v in data["violations"]], data["hidden_cycles"]), (1, ["cycle"], []), msg=err)

        glob = "**/RigToBeta.kt"
        cfg["exemptions"].append({"glob": glob, "reason": "test rig", "can_wire_impl": True, "may_import_kinds": ["*"]})
        write(self.config_path, json.dumps(cfg))
        write(
            self.code / "core/src/commonTest/kotlin/com/example/domain/math/RigToBeta.kt",
            "package com.example.domain.math\nimport com.example.services.beta.api.BetaApi\nclass RigToBeta\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            "package com.example.services.beta.api\nimport com.example.services.alpha.api.AlphaApi\ninterface BetaApi\n",
        )
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual([(v["rule"], v["file"]) for v in data["violations"]], [("cycle", "domain/math -> services/alpha -> domain/math")], msg=err)
        self.assertEqual(data["hidden_cycles"], [{"blocks": ["domain/math", "services/alpha", "services/beta"], "exemptions": [glob]}])

    def test_an_import_of_a_generated_class_or_header_is_no_finding(self) -> None:
        write(self.code / "package.json", '{"name": "org.gen.Build"}')
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nimport org.gen.Build\nenum class Mode { Fast, Slow }\n",
        )
        write(self.code / "native/engine/generated.cpp", '#include "engine/generated.pb.h"\n')
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def test_forbidden_blocks_and_file_rules_fail(self) -> None:
        cfg = self._base_config()
        screen = next(k for k in cfg["kinds"] if k["name"] == "ui_screen")
        screen["forbidden_blocks"] = ["^ui/resources$"]
        screen["file_rules"] = [{
            "when_not_matching": ["*Tests.kt"],
            "forbidden_blocks": ["^ui/theme$"],
            "forbidden_kinds": ["service_api", "service_impl"],  # the rig imports service_impl but its name matches
        }]
        write(self.config_path, json.dumps(cfg))
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        self.assertEqual({v["file"] for v in data["violations"]}, {"ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt"})
        self.assertEqual(sorted((v["rule"], v["detail"].split(" via ")[0]) for v in data["violations"]), [
            ("file-rule", "file in kind 'ui_screen' may not import block 'ui/theme'"),
            ("file-rule", "file in kind 'ui_screen' may not import kind 'service_api'"),
            ("forbidden-block", "kind 'ui_screen' (ui/home) may not import block 'ui/resources'"),
        ])

    def test_forbidden_headers_and_imports_fail(self) -> None:
        # <jni.h> outside native/jni/
        write(self.code / "native/core/engine.cpp", '#include <jni.h>\n#include "api/native.h"\n')
        # A vendor and a thread header in native/dsp/
        write(self.code / "native/dsp/kernel.h", "#pragma once\n#include <vendor/device.h>\n#include <thread>\n")
        # Coroutines in domain
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nimport kotlinx.coroutines.Job\nenum class Mode { Fast }\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        self.assertEqual(sorted(v["file"] for v in data["violations"] if v["rule"] == "forbidden-import"), [
            "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "native/core/engine.cpp",
            "native/dsp/kernel.h",
            "native/dsp/kernel.h",
        ])

    def _api_imports_impl(self) -> list[dict]:
        _, data, _ = run_cli(self.config_path, "deps")
        return [v for v in data["violations"] if v["rule"] == "api-imports-impl"]

    def test_api_file_importing_its_own_impl_fails(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.services.alpha.impl.AlphaImpl\ninterface AlphaApi\n",
        )
        found = self._api_imports_impl()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["file"], "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt")
        self.assertIn("kind 'service_impl'", found[0]["detail"])

    def test_impl_importing_its_own_api_passes(self) -> None:
        # The clean fixture's AlphaImpl imports AlphaApi
        self.assertEqual(self._api_imports_impl(), [])

    def test_api_file_importing_its_own_api_passes(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaExtra.kt",
            "package com.example.services.alpha.api\ninterface AlphaExtra\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.services.alpha.api.AlphaExtra\ninterface AlphaApi\n",
        )
        self.assertEqual(self._api_imports_impl(), [])

    def test_same_block_import_inside_a_non_api_kind_passes(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/impl/AlphaHelper.kt",
            "package com.example.services.alpha.impl\nclass AlphaHelper\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/impl/AlphaImpl.kt",
            "package com.example.services.alpha.impl\nimport com.example.services.alpha.api.AlphaApi\nimport com.example.services.alpha.impl.AlphaHelper\nclass AlphaImpl : AlphaApi\n",
        )
        self.assertEqual(self._api_imports_impl(), [])

    def test_api_file_matched_by_a_wiring_exemption_passes(self) -> None:
        # The fixture's wiring exemption matches this name; without it the file would be flagged
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/WiringRigTests.kt",
            "package com.example.services.alpha.api\nimport com.example.services.alpha.impl.AlphaImpl\nclass WiringRigTests\n",
        )
        self.assertEqual(self._api_imports_impl(), [])

    def test_cpp_api_header_including_its_own_internal_header_fails(self) -> None:
        for include in ("dsp/kernel.h", "../dsp/kernel.h"):  # from an include root; relative to the including file
            with self.subTest(include=include):
                write(self.code / "native/api/native.h", f'#pragma once\n#include "{include}"\n')
                found = self._api_imports_impl()
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["file"], "native/api/native.h")
                self.assertIn("kind 'native_dsp'", found[0]["detail"])

    def test_uncovered_file_fails_cover(self) -> None:
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")
        # Importing an uncovered package must not falsely resolve to root_package shell.
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt",
            "package com.example.ui.home\nimport com.example.orphan.Orphan\nclass HomeScreen\n",
        )
        rc, data, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1)
        self.assertEqual(data["violations"][0]["rule"], "uncovered-file")
        self.assertIn("Orphan.kt", data["violations"][0]["file"])
        rc_deps, data_deps, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc_deps, 0, msg=f"unexpected deps failure on uncovered package: {data_deps}")

    def test_a_dir_that_one_language_excludes_is_still_walked_for_the_other(self) -> None:
        cfg = self._base_config()
        cfg["languages"]["kotlin"]["exclude_globs"].append("**/gen/**")
        write(self.config_path, json.dumps(cfg))
        write(self.code / "tools/gen/deep/Made.kt", "package com.example.made\n")
        write(self.code / "tools/gen/deep/made.h", "#pragma once\n")
        write(self.code / "tools/build/made.h", "#pragma once\n")  # every language excludes build
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([v["file"] for v in data["violations"]], ["tools/gen/deep/made.h"])

    def test_cards_overlap_empty_size_cap_and_dangling_symlink(self) -> None:
        # Overlapping card with ui.md
        write(
            self.docs / "docs/architecture/cards/ui-extra.md",
            "---\npaths:\n  - \"ui/src/**/home/**\"\n---\n# Overlap\n",
        )
        # Empty card
        write(
            self.docs / "docs/architecture/cards/ghost.md",
            "---\npaths:\n  - \"does/not/exist/**\"\n---\n# Ghost\n",
        )
        # Oversized doc
        write(self.docs / "docs/architecture/overview.md", "x" * 200)
        # Dangling symlink in .claude/rules
        rules_dir = self.docs / ".claude/rules"
        rules_dir.mkdir(parents=True)
        os.symlink("../../docs/architecture/cards/missing.md", rules_dir / "broken.md")

        rc, data, _ = run_cli(self.config_path, "cards")
        self.assertEqual(rc, 1)
        self.assertEqual(sorted((v["rule"], v["file"]) for v in data["violations"]), [
            ("dangling-symlink", ".claude/rules/broken.md"),
            ("empty-card", "docs/architecture/cards/ghost.md"),
            ("overlapping-cards", "docs/architecture/cards/ui-extra.md <-> docs/architecture/cards/ui.md"),
            ("size-cap", "docs/architecture/overview.md"),
        ])

    def test_inline_paths_list_keeps_a_comma_inside_braces_or_quotes(self) -> None:
        for value in ('["ui/{theme,src}/**"]', "[ui/{theme,src}/**]", '["no/file,here", "ui/{theme,src}/**"]', "[no/file, 'ui/**']"):
            with self.subTest(paths=value):
                write(self.docs / "docs/architecture/cards/ui.md", f"---\npaths: {value}\n---\n# UI rules\n")
                rc, data, err = run_cli(self.config_path, "cards")
                self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def _profiles(self, names: list[str]) -> Path:
        """Names the profiles in the config; returns the profiles dir the tests pass with --profiles-dir."""
        cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        cfg["profiles"] = names
        write(self.config_path, json.dumps(cfg))
        return self.root / "profiles"

    def test_a_profile_card_that_matches_no_file_is_no_finding(self) -> None:
        profiles = self._profiles(["ts"])
        write(profiles / "ts/cards/typescript.md", "---\npaths:\n  - \"**/*.ts\"\n---\n# TypeScript\n")

        rc, data, err = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(profiles)))
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def test_profile_card_overlapping_a_project_card_is_no_overlap_finding(self) -> None:
        # ui.md (a project card) and this profile card both match every file under ui/
        profiles = self._profiles(["ui"])
        write(profiles / "ui/cards/layout.md", "---\npaths:\n  - \"ui/**\"\n---\n# Layout\n")

        rc, data, _ = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(profiles)))
        self.assertEqual(rc, 0, msg=f"data={data}")
        self.assertEqual(data["violations"], [])

    def test_unknown_profile_name_fails(self) -> None:
        profiles = self._profiles(["nope"])
        profiles.mkdir()  # the profiles dir exists, the named profile's dir does not

        rc, data, _ = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(profiles)))
        self.assertEqual(rc, 1)
        self.assertEqual(
            [(v["rule"], v["file"], v["detail"]) for v in data["violations"]],
            [("unknown-profile", "nope", f"profile dir not found: {profiles.resolve() / 'nope'}")],
        )

    def test_project_card_replaces_a_profile_card_which_is_not_checked(self) -> None:
        write(self.code / "web/app.ts", "export const app = 1;\n")
        write(self.docs / "docs/architecture/cards/web.md", "---\npaths:\n  - \"**/*.ts\"\n---\n# Web\n")
        # Includes a missing file: a checked profile card would fail unknown-include
        profiles = self._profiles(["ts"])
        write(profiles / "ts/cards/web.md", "---\npaths:\n  - \"**/*.ts\"\ninclude: missing.md\n---\n# Web profile\n")

        rc, data, _ = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(profiles)))
        self.assertEqual(rc, 0, msg=f"data={data}")
        self.assertEqual(data["violations"], [])

    def test_stale_watch_diff_reports_and_exits_zero(self) -> None:
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0)
        self.assertEqual(data["stale"], [])

        # A change outside the watch globs does not make the doc stale
        write(self.code / "native/dsp/kernel.h", "#pragma once\n")
        self._git_commit_code("change an unwatched file")
        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual((rc, data["stale"]), (0, []))

        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\nint version(void);\n")
        self._git_commit_code("bump api")

        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0)
        self.assertEqual(len(data["stale"]), 1)
        self.assertEqual(data["stale"][0]["status"], "stale")
        self.assertEqual(data["stale"][0]["changed"], ["native/api/native.h"])

    def test_stale_in_a_repo_dir_below_the_git_root_and_with_a_non_ascii_file_name(self) -> None:
        # One git repo holds the docs and, in a subdir, the code: `watch:` globs stay relative to the code dir
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base", repo=self.root)
        self._write_watched_doc("docs/architecture/system.md", base)
        write(self.code / "native/api/n\u00e9v.h", "#pragma once\n")
        self._git_commit_code("watched file", repo=self.root)
        rc, data, err = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual([r["changed"] for r in data["stale"]], [["native/api/n\u00e9v.h"]])

    def test_a_git_dir_of_a_calling_git_hook_does_not_stand_in_for_the_code_repo(self) -> None:
        # Mode gate is what a commit hook runs, and git names the committing repo in the hook's environment
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        self._git_commit_code("docs", repo=self.docs)
        hook_env = {"GIT_DIR": str(self.docs / ".git")}
        doc = self.docs / "docs/architecture/system.md"
        self._write_watched_doc("docs/architecture/system.md", base)
        rc, data, err = run_cli(self.config_path, "stale", env=hook_env)
        self.assertEqual((rc, data["stale"]), (0, []), msg=err)
        self._write_watched_doc("docs/architecture/system.md", "0000000")
        rc, out, err = run_cli(self.config_path, "stamp", as_json=False, extra=(str(doc),), env=hook_env)
        self.assertEqual((rc, out), (0, f"stamped docs/architecture/system.md: 0000000 -> {base}\n"), msg=err)

    def test_checked_value_is_never_read_as_a_git_option(self) -> None:
        self._configure(["docs/architecture/system.md"])
        self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", f"--output={self.root / 'written'}")
        rc, data, err = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual([r["status"] for r in data["stale"]], ["error"])
        self.assertEqual(list(self.root.glob("written*")), [])

    def _git(self, repo: Path, *args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()

    def test_unsupported_config_version_exits_two(self) -> None:
        cfg = self._base_config()
        cfg["config_version"] = 99
        write(self.config_path, json.dumps(cfg))
        rc, _, err = run_cli(self.config_path, "deps", as_json=False)
        self.assertEqual(rc, 2)
        self.assertIn("config_version", err)

    def test_baseline_file_slot_suppresses_known_violation(self) -> None:
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")
        rc, data, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1)
        key = data["violations"][0]["key"]

        write(self._enable_baseline(), json.dumps([key]))

        rc2, data2, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc2, 0)
        self.assertEqual(data2["violations"], [])
        self.assertEqual(data2["suppressed"], 1)

    def _add_blocks_extras(self) -> None:
        # The exemption rig's import is the only edge from ui/home to domain/math.
        write(
            self.code / "ui/src/commonTest/kotlin/com/example/ui/home/WiringRigTests.kt",
            "package com.example.ui.home\nimport com.example.domain.math.Mode\nclass WiringRigTests\n",
        )
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")

    def test_blocks_json_lists_blocks_kinds_api_and_edges(self) -> None:
        self._add_blocks_extras()
        rc, data, err = run_cli(self.config_path, "blocks")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(data["uncovered"], 1)
        # ui/resources is a virtual package: an edge target, not a block of the tree
        self.assertEqual(data["blocks"], [
            {"block": "app", "kinds": ["shell"], "files": 1, "has_api": False, "pure": False, "imports": ["services/alpha", "ui/home"]},
            {"block": "domain/math", "kinds": ["domain"], "files": 1, "has_api": False, "pure": False, "imports": []},
            {"block": "native", "kinds": ["native_api", "native_dsp", "native_impl", "native_jni"], "files": 4, "has_api": True, "pure": False, "imports": []},
            {"block": "services/alpha", "kinds": ["service_api", "service_impl"], "files": 2, "has_api": True, "pure": False, "imports": ["domain/math"]},
            {"block": "services/beta", "kinds": ["service_api"], "files": 1, "has_api": True, "pure": False, "imports": ["services/alpha"]},
            {"block": "ui/home", "kinds": ["ui_screen"], "files": 2, "has_api": False, "pure": False, "imports": ["domain/math", "services/alpha", "ui/resources", "ui/theme"]},
            {"block": "ui/theme", "kinds": ["ui_foundation"], "files": 1, "has_api": False, "pure": False, "imports": []},
        ])
        self.assertEqual((data["pure_files"], data["covered_files"]), (0, 12))

    def test_blocks_text_prints_one_line_per_block(self) -> None:
        self._add_blocks_extras()
        rc, out, err = run_cli(self.config_path, "blocks", as_json=False)
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines(), [
            "app  kinds=shell  files=1  api=no  pure=no  -> services/alpha, ui/home",
            "domain/math  kinds=domain  files=1  api=no  pure=no  -> -",
            "native  kinds=native_api,native_dsp,native_impl,native_jni  files=4  api=yes  pure=no  -> -",
            "services/alpha  kinds=service_api,service_impl  files=2  api=yes  pure=no  -> domain/math",
            "services/beta  kinds=service_api  files=1  api=yes  pure=no  -> services/alpha",
            "ui/home  kinds=ui_screen  files=2  api=no  pure=no  -> domain/math, services/alpha, ui/resources, ui/theme",
            "ui/theme  kinds=ui_foundation  files=1  api=no  pure=no  -> -",
            "uncovered: 1",
            "pure: 0 of 12 files",
        ])

    def test_blocks_show_pure_per_block_and_count_the_pure_files(self) -> None:
        self._add_blocks_extras()
        self._pure_config(pure_kinds=("domain", "native_dsp"))
        rc, data, err = run_cli(self.config_path, "blocks")
        self.assertEqual(rc, 0, msg=err)
        # native holds one pure kind and three impure ones, so it is not pure
        self.assertEqual({b["block"]: b["pure"] for b in data["blocks"]}, {
            "app": False, "domain/math": True, "native": False, "services/alpha": False,
            "services/beta": False, "ui/home": False, "ui/theme": False,
        })
        self.assertEqual((data["pure_files"], data["covered_files"]), (2, 12))
        rc, out, err = run_cli(self.config_path, "blocks", as_json=False)
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("domain/math  kinds=domain  files=1  api=no  pure=yes  -> -", out.splitlines())
        self.assertIn("native  kinds=native_api,native_dsp,native_impl,native_jni  files=4  api=yes  pure=no  -> -", out.splitlines())
        self.assertEqual(out.splitlines()[-1], "pure: 2 of 12 files")

    # Two known findings of different modes: an uncovered file (cover) and a card matching no file (cards)
    ORPHAN_FILE = "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt"
    ORPHAN_KEY = f"cover|uncovered-file|{ORPHAN_FILE}|source file (kotlin) matches no configured block kind"
    GHOST_KEY = "cards|empty-card|docs/architecture/cards/ghost.md|paths ['does/not/exist/**'] match no files in repo 'code'"
    SECOND_FILE = "core/src/commonMain/kotlin/com/example/orphan/Second.kt"
    SECOND_KEY = f"cover|uncovered-file|{SECOND_FILE}|source file (kotlin) matches no configured block kind"

    def _enable_baseline(self) -> Path:
        cfg = self._base_config()
        cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))
        return self.docs / "docs/architecture/baseline.json"

    def _add_findings(self) -> None:
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        write(self.docs / "docs/architecture/cards/ghost.md", "---\npaths:\n  - \"does/not/exist/**\"\n---\n# Ghost\n")

    def test_baseline_mode_creates_file_and_check_passes_with_known_count(self) -> None:
        baseline = self._enable_baseline()
        self._add_findings()
        rc, out, err = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines(), ["baseline: 2 key(s) (2 added, 0 removed)"])
        self.assertEqual(
            baseline.read_text(encoding="utf-8"),
            json.dumps(sorted([self.ORPHAN_KEY, self.GHOST_KEY]), indent=2) + "\n",
        )
        rc2, data, _ = run_cli(self.config_path, "all")
        self.assertEqual(rc2, 0)
        self.assertEqual(data["violations"], [])
        self.assertEqual(data["suppressed"], 2)
        _, out_all, _ = run_cli(self.config_path, "all", as_json=False)
        self.assertIn("(2 known finding(s), still to fix)", out_all.splitlines())

    def test_finding_added_after_baseline_fails_and_is_the_only_one_reported(self) -> None:
        self._enable_baseline()
        self._add_findings()
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        write(self.code / self.SECOND_FILE, "package com.example.orphan\nclass Second\n")
        rc, data, _ = run_cli(self.config_path, "all")
        self.assertEqual(rc, 1)
        self.assertEqual([v["key"] for v in data["violations"]], [self.SECOND_KEY])
        self.assertEqual(data["suppressed"], 2)

    def test_fixed_finding_fails_until_baseline_shrinks_the_file(self) -> None:
        baseline = self._enable_baseline()
        self._add_findings()
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        (self.code / self.ORPHAN_FILE).unlink()

        rc, data, _ = run_cli(self.config_path, "all")
        self.assertEqual(rc, 1)
        self.assertEqual(len(data["violations"]), 1)
        fixed = data["violations"][0]
        self.assertEqual((fixed["mode"], fixed["rule"], fixed["file"]), ("baseline", "fixed", self.ORPHAN_FILE))
        self.assertEqual(
            fixed["detail"],
            f"known finding no longer occurs; rewrite the known list (mode `baseline`): {self.ORPHAN_KEY}",
        )
        self.assertEqual(data["suppressed"], 1)

        rc_b, out, _ = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual(rc_b, 0)
        self.assertEqual(out.splitlines(), ["baseline: 1 key(s) (0 added, 1 removed)"])
        self.assertEqual(json.loads(baseline.read_text(encoding="utf-8")), [self.GHOST_KEY])

        rc2, data2, _ = run_cli(self.config_path, "all")
        self.assertEqual(rc2, 0)
        self.assertEqual(data2["violations"], [])
        self.assertEqual(data2["suppressed"], 1)

    def test_baseline_on_existing_file_leaves_new_finding_out_until_add(self) -> None:
        baseline = self._enable_baseline()
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        write(self.code / self.SECOND_FILE, "package com.example.orphan\nclass Second\n")

        rc, out, _ = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual(rc, 1)
        self.assertEqual(
            out.splitlines(),
            [f"not in the known list: {self.SECOND_KEY}", "baseline: 1 key(s) (0 added, 0 removed)"],
        )
        self.assertEqual(json.loads(baseline.read_text(encoding="utf-8")), [self.ORPHAN_KEY])

        rc2, out2, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc2, 0)
        self.assertEqual(out2.splitlines(), ["baseline: 2 key(s) (1 added, 0 removed)"])
        self.assertEqual(
            json.loads(baseline.read_text(encoding="utf-8")),
            sorted([self.ORPHAN_KEY, self.SECOND_KEY]),
        )

    def test_baseline_mode_without_baseline_file_exits_two(self) -> None:
        baseline = self.docs / "docs/architecture/baseline.json"
        for variant in ("null", "absent"):
            with self.subTest(variant=variant):
                cfg = self._base_config()  # baseline_file is null here
                if variant == "absent":
                    del cfg["baseline_file"]
                write(self.config_path, json.dumps(cfg))
                rc, _, err = run_cli(self.config_path, "baseline", as_json=False)
                self.assertEqual(rc, 2)
                self.assertIn("baseline_file", err)
                self.assertFalse(baseline.exists())

    def test_missing_or_malformed_known_list_exits_two(self) -> None:
        # A mistyped path or a broken file must not read as "nothing is known"
        baseline = self._enable_baseline()
        for mode in ("cover", "status"):
            with self.subTest(case="missing", mode=mode):
                rc, out, err = run_cli(self.config_path, mode, as_json=False)
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("baseline_file not found", err)
        write(baseline, "{}")
        for mode in ("cover", "status", "baseline"):
            with self.subTest(case="not a list", mode=mode):
                rc, out, err = run_cli(self.config_path, mode, as_json=False)
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("invalid baseline_file", err)
                self.assertEqual(baseline.read_text(encoding="utf-8"), "{}")

    def test_one_mode_does_not_report_another_modes_key_as_fixed(self) -> None:
        self._enable_baseline()
        self._add_findings()
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        (self.code / self.ORPHAN_FILE).unlink()  # the cover key no longer occurs

        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 0)
        self.assertEqual(data["violations"], [])

        rc_c, data_c, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc_c, 1)
        self.assertEqual([(v["mode"], v["rule"]) for v in data_c["violations"]], [("baseline", "fixed")])

    def test_known_card_findings_stay_known_when_their_measured_values_change(self) -> None:
        self._enable_baseline()
        self._profiles(["nope"])
        capped = self.docs / "docs/architecture/overview.md"
        write(capped, "x" * 200)  # over its cap of 128 B
        write(self.docs / "docs/architecture/cards/ui-extra.md", "---\npaths:\n  - \"ui/src/**/home/**\"\n---\n# Overlap\n")
        rc0, out0, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add", "--profiles-dir", str(self.root / "host-a")))
        self.assertEqual(rc0, 0, msg=err0)
        self.assertEqual(out0.splitlines(), ["baseline: 3 key(s) (3 added, 0 removed)"])

        # Same three findings: a smaller file still over its cap, one more overlapping file, another install dir
        write(capped, "x" * 150)
        write(self.code / "ui/src/commonMain/kotlin/com/example/ui/home/Another.kt", "package com.example.ui.home\nclass Another\n")
        rc, data, _ = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(self.root / "host-b")))
        self.assertEqual((rc, data["violations"], data["suppressed"]), (0, [], 3))

        # The cap is just met: that key is reported as fixed
        write(capped, "x" * 128)
        rc2, data2, _ = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(self.root / "host-b")))
        self.assertEqual((rc2, [(v["rule"], v["file"]) for v in data2["violations"]]), (1, [("fixed", "docs/architecture/overview.md")]))

    # --- cards: the includes ------------------------------------------------------------

    def test_an_include_that_is_no_markdown_file_of_the_skill_dir_is_a_finding(self) -> None:
        profiles = self._profiles(["ts"])
        write(profiles.parent / "rules/shared.md", "# Shared\n")
        write(profiles.parent / "rules/notes.txt", "notes\n")
        write(self.root.parent / f"{self.root.name}-outside.md", "# Outside\n")
        self.addCleanup((self.root.parent / f"{self.root.name}-outside.md").unlink)
        bad = ("rules/missing.md", "rules/notes.txt", f"../{self.root.name}-outside.md", str(profiles.parent / "rules/shared.md"))
        write(
            profiles / "ts/cards/lang.md",
            '---\npaths:\n  - "**/*.kt"\ninclude:\n' + "".join(f"  - {name}\n" for name in ("rules/shared.md", *bad)) + "---\n# Lang\n",
        )
        rc, data, err = run_cli(self.config_path, "cards", extra=("--profiles-dir", str(profiles)))
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual(
            [v["key"] for v in data["violations"]],
            [f"cards|unknown-include|profile:ts/lang.md|include:{name}" for name in bad],
        )

    # --- stamp and status ---------------------------------------------------

    def _git_commit_code(self, message: str, repo: Path | None = None) -> str:
        """Commit the whole tree of the code dir, or of `repo` (made a git repo on first use); returns its short HEAD."""
        repo = repo or self.code
        if not (repo / ".git").exists():
            self._git(repo, "init", "-q", "-b", "main")
        self._git(repo, "add", "-A")
        self._git(repo, "commit", "-q", "-m", message)
        return self._git(repo, "rev-parse", "--short", "HEAD")

    def _configure(self, watched_globs: list[str], baseline: bool = False) -> None:
        cfg = self._base_config()
        cfg["cards"]["watched_globs"] = watched_globs
        if baseline:
            cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))

    def _write_watched_doc(self, rel: str, checked: str) -> None:
        write(self.docs / rel, f"---\nchecked: {checked}\nwatch:\n  - \"native/api/**\"\n---\n# Doc\n")

    def _add_deps_finding(self) -> None:
        # services/beta imports the non-API internals of services/alpha: one api-boundary finding
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            "package com.example.services.beta.api\nimport com.example.services.alpha.impl.AlphaImpl\ninterface BetaApi\n",
        )

    def test_stamp_changes_only_the_checked_line_and_the_doc_leaves_stale(self) -> None:
        self._configure(["docs/architecture/system.md", "docs/architecture/flows/*.md"])
        base = self._git_commit_code("base")
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\nint version(void);\n")
        head = self._git_commit_code("bump api")
        self.assertNotEqual(base, head)
        # An LF doc with plain front matter; a CRLF doc with extra keys and a comment line
        plain = self.docs / "docs/architecture/system.md"
        crlf = self.docs / "docs/architecture/flows/note.md"
        plain_text = f"---\nchecked: {base}\nwatch:\n  - \"native/api/**\"\n---\n# System\nchecked: by hand\n"
        crlf_text = (
            f"---\r\nchecked: {base}\r\nwatch:\r\n  - \"native/api/**\"\r\n"
            "owner: docs\r\n# a comment line\r\ntags: [a, b]\r\n---\r\n# Note flow\r\n"
        )
        plain.write_bytes(plain_text.encode("utf-8"))
        plain.chmod(0o600)
        crlf.parent.mkdir(parents=True, exist_ok=True)
        crlf.write_bytes(crlf_text.encode("utf-8"))
        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0)
        self.assertEqual(
            sorted(r["card"] for r in data["stale"]),
            ["docs/architecture/flows/note.md", "docs/architecture/system.md"],
        )

        rc2, out, err = run_cli(
            self.config_path,
            "stamp",
            as_json=False,
            extra=("docs/architecture/system.md", "docs/architecture/flows/note.md"),
            cwd=self.docs,
        )
        self.assertEqual(rc2, 0, msg=err)
        self.assertEqual(out.splitlines(), [
            f"stamped docs/architecture/system.md: {base} -> {head}",
            f"stamped docs/architecture/flows/note.md: {base} -> {head}",
        ])
        self.assertEqual(
            plain.read_bytes(),
            plain_text.replace(f"checked: {base}\n", f"checked: {head}\n").encode("utf-8"),
        )
        self.assertEqual(plain.stat().st_mode & 0o777, 0o600)
        self.assertEqual(
            crlf.read_bytes(),
            crlf_text.replace(f"checked: {base}\r\n", f"checked: {head}\r\n").encode("utf-8"),
        )

        rc3, data3, _ = run_cli(self.config_path, "stale")
        self.assertEqual((rc3, data3["stale"]), (0, []))

    def test_stamp_with_an_invalid_doc_exits_two_and_writes_neither(self) -> None:
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        system = self.docs / "docs/architecture/system.md"
        write(system, f"---\nchecked: {base}\nwatch:\n  - \"native/api/**\"\n---\n# System\n")
        write(self.code / "native/api/native.h", "changed\n")
        self._git_commit_code("bump api")
        before = system.read_bytes()
        listing = sorted(os.listdir(system.parent))
        # The valid doc comes first: it must not be written before the invalid one is found
        rc, out, err = run_cli(
            self.config_path,
            "stamp",
            as_json=False,
            extra=("docs/architecture/system.md", "docs/architecture/overview.md"),
            cwd=self.docs,
        )
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("overview.md", err)
        self.assertEqual(system.read_bytes(), before)
        self.assertEqual(sorted(os.listdir(system.parent)), listing)

    def test_stamp_refuses_a_doc_outside_the_docs_repo_or_the_watched_globs(self) -> None:
        self._configure(["docs/architecture/system.md"])
        self._git_commit_code("base")
        cases = {"../outside.md": "not inside the docs repo", "docs/architecture/other.md": "not a watched doc"}
        for rel, reason in cases.items():
            with self.subTest(doc=rel):
                self._write_watched_doc(rel, "abc1234")
                before = (self.docs / rel).read_bytes()
                rc, out, err = run_cli(self.config_path, "stamp", as_json=False, extra=(rel,), cwd=self.docs)
                self.assertEqual((rc, out), (2, ""))
                self.assertIn(reason, err)
                self.assertEqual((self.docs / rel).read_bytes(), before)

    def test_stamp_refuses_a_checked_value_that_is_a_list(self) -> None:
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        system = self.docs / "docs/architecture/system.md"
        write(system, f"---\nchecked:\n  - {base}\nwatch:\n  - \"native/api/**\"\n---\n# System\n")
        before = system.read_bytes()
        rc, out, err = run_cli(
            self.config_path, "stamp", as_json=False, extra=("docs/architecture/system.md",), cwd=self.docs
        )
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("checked:", err)
        self.assertEqual(system.read_bytes(), before)

    def test_stamp_whose_git_call_fails_exits_two_and_writes_nothing(self) -> None:
        self._configure(["docs/architecture/system.md"])
        self._git_commit_code("base")
        system = self.docs / "docs/architecture/system.md"
        # `repo:` names the docs repo, which is no git repo (the default target, the code repo, is one)
        write(system, "---\nchecked: abc1234\nrepo: docs\nwatch:\n  - \"native/api/**\"\n---\n# System\n")
        before = system.read_bytes()
        rc, out, err = run_cli(
            self.config_path,
            "stamp",
            as_json=False,
            extra=("docs/architecture/system.md",),
            cwd=self.docs,
        )
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("git rev-parse failed", err)
        self.assertEqual(system.read_bytes(), before)

    def test_stamp_without_a_doc_or_with_another_mode_exits_two(self) -> None:
        rc, out, err = run_cli(self.config_path, "stamp", as_json=False)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("doc", err)
        rc2, _, err2 = run_cli(self.config_path, "deps", as_json=False, extra=("docs/architecture/system.md",))
        self.assertEqual(rc2, 2)
        self.assertIn("stamp", err2)

    def test_status_prints_one_line_and_its_json_gives_the_same_counts(self) -> None:
        self._configure(["docs/architecture/system.md", "docs/architecture/flows/*.md"])
        self._add_findings()  # one uncovered file (cover) and one empty card (cards)
        self._add_deps_finding()
        base = self._git_commit_code("base")
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\nint version(void);\n")
        head = self._git_commit_code("bump api")
        self._write_watched_doc("docs/architecture/system.md", base)  # stale
        self._write_watched_doc("docs/architecture/flows/note.md", head)  # up to date

        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["arch: deps 1, cover 1, cards 1, text 0, fixed 0, stale 1 of 2"]), msg=err)
        rc2, data, _ = run_cli(self.config_path, "status")
        self.assertEqual(rc2, 0)
        self.assertEqual(data, {
            "clean": False,
            "modes": {
                "deps": {"new": 1, "known": 0},
                "cover": {"new": 1, "known": 0},
                "cards": {"new": 1, "known": 0},
                "text": {"new": 0, "known": 0},
            },
            "fixed": 0,
            "stale": 1,
            "watched": 2,
            "lint": 0,
            "empty_kinds": [],
            "hidden_cycles": [],
            "line": "arch: deps 1, cover 1, cards 1, text 0, fixed 0, stale 1 of 2",
        })
        self.assertEqual(data["line"], out.rstrip("\n"))

    def test_status_is_not_clean_for_a_stale_doc_alone_or_a_new_finding_alone(self) -> None:
        self._configure(["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        write(self.code / "native/api/native.h", "#pragma once\n")
        head = self._git_commit_code("bump api")
        _, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(out, "arch: deps 0, cover 0, cards 0, text 0, fixed 0, stale 1 of 1\n", msg=err)

        self._write_watched_doc("docs/architecture/system.md", head)
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        _, out2, err2 = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(out2, "arch: deps 0, cover 1, cards 0, text 0, fixed 0, stale 0 of 1\n", msg=err2)

    def test_status_of_a_tree_with_everything_known_is_clean_with_the_known_count(self) -> None:
        self._configure(["docs/architecture/system.md"], baseline=True)
        self._add_findings()
        self._add_deps_finding()
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        rc0, _, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0, msg=err0)

        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (0, ["arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 1) · 3 known"]),
            msg=err,
        )
        _, data, _ = run_cli(self.config_path, "status")
        self.assertEqual(data, {
            "clean": True,
            "modes": {
                "deps": {"new": 0, "known": 1},
                "cover": {"new": 0, "known": 1},
                "cards": {"new": 0, "known": 1},
                "text": {"new": 0, "known": 0},
            },
            "fixed": 0,
            "stale": 0,
            "watched": 1,
            "lint": 0,
            "empty_kinds": [],
            "hidden_cycles": [],
            "line": "arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 1) · 3 known",
        })

    def test_status_counts_a_known_key_that_no_longer_occurs_as_fixed(self) -> None:
        self._configure(["docs/architecture/system.md"], baseline=True)
        self._add_findings()
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        (self.code / self.ORPHAN_FILE).unlink()  # the known cover key no longer occurs

        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (0, ["arch: deps 0, cover 0, cards 0, text 0, fixed 1, stale 0 of 1 · 1 known"]),
            msg=err,
        )
        _, data, _ = run_cli(self.config_path, "status")
        self.assertEqual(data, {
            "clean": False,
            "modes": {
                "deps": {"new": 0, "known": 0},
                "cover": {"new": 0, "known": 0},
                "cards": {"new": 0, "known": 1},
                "text": {"new": 0, "known": 0},
            },
            "fixed": 1,
            "stale": 0,
            "watched": 1,
            "lint": 0,
            "empty_kinds": [],
            "hidden_cycles": [],
            "line": "arch: deps 0, cover 0, cards 0, text 0, fixed 1, stale 0 of 1 · 1 known",
        })

    def test_baseline_without_add_creates_an_empty_list_and_leaves_every_finding_out(self) -> None:
        baseline = self._enable_baseline()
        self._add_findings()
        rc, out, err = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual(
            out.splitlines(),
            [f"not in the known list: {key}" for key in sorted([self.ORPHAN_KEY, self.GHOST_KEY])]
            + ["baseline: 0 key(s) (0 added, 0 removed)"],
        )
        self.assertEqual(json.loads(baseline.read_text(encoding="utf-8")), [])
        rc2, data, _ = run_cli(self.config_path, "all")
        self.assertEqual((rc2, len(data["violations"]), data["suppressed"]), (1, 2, 0))

    def test_baseline_and_stamp_print_only_json_when_asked(self) -> None:
        self._configure(["docs/architecture/system.md"], baseline=True)
        self._add_findings()
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", "abc1234")
        rc, data, err = run_cli(self.config_path, "baseline", extra=("--add",))
        created = sorted([self.ORPHAN_KEY, self.GHOST_KEY])
        self.assertEqual((rc, data), (0, {"known": 2, "added": created, "removed": [], "left_out": []}), msg=err)

        (self.code / self.ORPHAN_FILE).unlink()
        write(self.code / self.SECOND_FILE, "package com.example.orphan\nclass Second\n")
        rc2, data2, _ = run_cli(self.config_path, "baseline")
        self.assertEqual((rc2, data2), (1, {"known": 1, "added": [], "removed": [self.ORPHAN_KEY], "left_out": [self.SECOND_KEY]}))

        rc3, data3, err3 = run_cli(self.config_path, "stamp", extra=("docs/architecture/system.md",), cwd=self.docs)
        self.assertEqual(
            (rc3, data3),
            (0, {"stamped": [{"doc": "docs/architecture/system.md", "old": "abc1234", "new": base}]}),
            msg=err3,
        )

    def test_baseline_that_cannot_be_written_exits_two(self) -> None:
        cfg = self._base_config()
        cfg["baseline_file"] = "no-such-dir/baseline.json"
        write(self.config_path, json.dumps(cfg))
        rc, out, err = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("error: cannot write", err)
        self.assertNotIn("Traceback", err)

    def test_unknown_or_missing_repo_of_the_cards_section_exits_two(self) -> None:
        for key in ("repo", "code_repo"):
            for name, alias in (("unknown alias", "nope"), ("missing dir", "gone")):
                with self.subTest(key=key, case=name):
                    cfg = self._base_config()
                    cfg["repos"]["gone"] = "../../../gone"
                    cfg["cards"][key] = alias
                    write(self.config_path, json.dumps(cfg))
                    rc, out, err = run_cli(self.config_path, "cards", as_json=False)
                    self.assertEqual((rc, out), (2, ""), msg=err)
                    self.assertIn(f"repo '{alias}'", err)
                    self.assertNotIn("Traceback", err)

    def test_watched_doc_naming_an_unknown_repo_is_a_stale_error_not_a_crash(self) -> None:
        self._configure(["docs/architecture/system.md"])
        write(
            self.docs / "docs/architecture/system.md",
            "---\nchecked: abc1234\nrepo: nope\nwatch:\n  - \"native/api/**\"\n---\n# System\n",
        )
        rc, data, err = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(
            [(r["card"], r["status"], r["detail"]) for r in data["stale"]],
            [("docs/architecture/system.md", "error", "`repo:` names no configured repo")],
        )
        _, out, _ = run_cli(self.config_path, "stale", as_json=False)
        self.assertEqual(out, "[stale:error] docs/architecture/system.md: `repo:` names no configured repo\n")
        rc2, status, err2 = run_cli(self.config_path, "status")
        self.assertEqual((rc2, status["stale"], status["watched"]), (0, 1, 1), msg=err2)
        rc3, _, err3 = run_cli(self.config_path, "stamp", as_json=False, extra=("docs/architecture/system.md",), cwd=self.docs)
        self.assertEqual(rc3, 2)
        self.assertIn("`repo:` names no configured repo", err3)

    def test_unknown_resolver_exits_two(self) -> None:
        cfg = self._base_config()
        cfg["languages"]["cpp"]["resolver"] = "includes"
        write(self.config_path, json.dumps(cfg))
        rc, out, err = run_cli(self.config_path, "deps", as_json=False)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("'includes'", err)

    def test_modes_without_a_cards_section(self) -> None:
        cfg = self._base_config()
        del cfg["cards"]
        cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        rc, out, err = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual((rc, out.splitlines()), (0, ["baseline: 1 key(s) (1 added, 0 removed)"]), msg=err)
        rc2, out2, err2 = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc2, out2.splitlines()), (0, ["arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 0) · 1 known"]), msg=err2)
        rc3, out3, err3 = run_cli(self.config_path, "stamp", as_json=False, extra=("x.md",))
        self.assertEqual((rc3, out3), (2, ""))
        self.assertIn("cards section", err3)

    def test_map_is_refused_as_a_mode(self) -> None:
        rc, _, err = run_cli(self.config_path, "map", as_json=False)
        self.assertEqual(rc, 2)
        self.assertIn("invalid choice: 'map'", err)

    def test_accept_flag_is_refused(self) -> None:
        baseline = self._enable_baseline()
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        rc0, _, _ = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0)
        write(self.code / self.SECOND_FILE, "package com.example.orphan\nclass Second\n")

        rc, _, err = run_cli(self.config_path, "baseline", as_json=False, extra=("--accept",))
        self.assertEqual(rc, 2)
        self.assertIn("--accept", err)
        self.assertEqual(json.loads(baseline.read_text(encoding="utf-8")), [self.ORPHAN_KEY])

    def test_exemption_without_a_reason_is_one_deps_finding_and_one_with_a_reason_is_none(self) -> None:
        cases = {
            "missing": {},
            "empty": {"reason": ""},
            "whitespace": {"reason": "   "},
            "not text": {"reason": 5},
            "given": {"reason": "test rig wires the impl"},
        }
        for name, extra in cases.items():
            with self.subTest(reason=name):
                cfg = self._base_config()
                cfg["exemptions"].append({"glob": "**/NoSuchFile.kt", **extra})  # an entry is checked also when it matches no file
                write(self.config_path, json.dumps(cfg))
                rc, data, err = run_cli(self.config_path, "deps")
                found = [(v["mode"], v["rule"], v["file"]) for v in data["violations"]]
                expected = (0, []) if name == "given" else (1, [("deps", "exemption-without-reason", "**/NoSuchFile.kt")])
                self.assertEqual((rc, found), expected, msg=err)

    DOMAIN_MODE = "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt"

    def _pure_config(
        self,
        pure_kinds: tuple[str, ...] = (),
        impure: dict[str, list[str]] | None = None,
        exemptions: tuple[dict, ...] = (),
    ) -> None:
        cfg = self._base_config()
        for kind in cfg["kinds"]:
            if kind["name"] in pure_kinds:
                kind["pure"] = True
        for lang, patterns in (impure or {}).items():
            cfg["languages"][lang]["impure_imports"] = patterns
        cfg["exemptions"].extend(exemptions)
        write(self.config_path, json.dumps(cfg))

    def test_pure_kind_import_of_an_impure_module_fails_once(self) -> None:
        self._pure_config(pure_kinds=("domain",), impure={"kotlin": [r"^java\.io\."]})
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport java.io.File\nenum class Mode { Fast }\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"], v["detail"]) for v in data["violations"]], [
            ("impure-import", self.DOMAIN_MODE,
             "pure kind 'domain' imports 'java.io.File' (matched /^java\\.io\\./ of language 'kotlin')"),
        ])

    def test_the_same_import_in_a_kind_that_is_not_pure_passes(self) -> None:
        self._pure_config(pure_kinds=("domain",), impure={"kotlin": [r"^java\.io\."]})
        write(self.code / "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt", "package com.example.ui.home\nimport java.io.File\nclass HomeScreen\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def test_pure_kind_in_a_language_without_impure_imports_passes(self) -> None:
        self._pure_config(pure_kinds=("domain",))
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport java.io.File\nenum class Mode { Fast }\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def test_allow_impure_exemption_removes_the_finding_for_its_file_only(self) -> None:
        self._pure_config(
            pure_kinds=("domain",),
            impure={"kotlin": [r"^java\.io\."]},
            exemptions=({"glob": "**/domain/math/Other.kt", "reason": "JVM file bridge", "allow_impure": True},),
        )
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport java.io.File\nenum class Mode { Fast }\n")
        write(self.code / "core/src/commonMain/kotlin/com/example/domain/math/Other.kt", "package com.example.domain.math\nimport java.io.File\nclass Other\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"]) for v in data["violations"]], [("impure-import", self.DOMAIN_MODE)])

    def test_repeated_impure_import_in_one_file_is_one_finding_naming_the_first_pattern(self) -> None:
        self._pure_config(pure_kinds=("domain",), impure={"kotlin": [r"^java\.", r"^java\.io\."]})
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport java.io.File\nimport java.io.File\nenum class Mode { Fast }\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["detail"]) for v in data["violations"]], [
            ("impure-import", "pure kind 'domain' imports 'java.io.File' (matched /^java\\./ of language 'kotlin')"),
        ])

    def test_forbidden_and_impure_import_matching_the_same_import_are_two_findings(self) -> None:
        # The domain kind already forbids kotlinx.coroutines itself
        self._pure_config(pure_kinds=("domain",), impure={"kotlin": [r"^kotlinx\.coroutines\."]})
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport kotlinx.coroutines.Job\nenum class Mode { Fast }\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual(sorted((v["rule"], v["detail"]) for v in data["violations"]), [
            ("forbidden-import", "kind 'domain' forbids import 'kotlinx.coroutines.Job' (matched /^kotlinx\\.coroutines\\./)"),
            ("impure-import", "pure kind 'domain' imports 'kotlinx.coroutines.Job' (matched /^kotlinx\\.coroutines\\./ of language 'kotlin')"),
        ])

    def test_bad_impure_imports_exit_two_with_one_line_in_every_mode(self) -> None:
        for impure, expected in (
            ([r"^java", "(["], "languages.kotlin.impure_imports[1]: pattern /([/ does not compile"),
            ("^java", "languages.kotlin.impure_imports must be a list of non-empty regex strings"),
            ([""], "languages.kotlin.impure_imports must be a list of non-empty regex strings"),
        ):
            for mode in ("deps", "cards"):
                with self.subTest(impure=impure, mode=mode):
                    self._pure_config(impure={"kotlin": impure})
                    rc, out, err = run_cli(self.config_path, mode, as_json=False)
                    self.assertEqual((rc, out, len(err.splitlines())), (2, "", 1), msg=err)
                    self.assertTrue(err.startswith(f"error: {expected}"), msg=err)

    def test_pure_kind_include_of_an_impure_header_fails(self) -> None:
        # native_impl does not forbid <thread> itself: only the language's impure_imports name it
        self._pure_config(pure_kinds=("native_impl",), impure={"cpp": [r"^<thread>$"]})
        write(self.code / "native/core/engine.cpp", '#include <thread>\n#include "api/native.h"\n#include "dsp/kernel.h"\n')
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"], v["detail"]) for v in data["violations"]], [
            ("impure-import", "native/core/engine.cpp", "pure kind 'native_impl' imports '<thread>' (matched /^<thread>$/ of language 'cpp')"),
        ])

    # --- text gate (forbidden_patterns, mode text) ---------------------------

    API_FILE = "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt"
    SCREEN_FILE = "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt"
    NATIVE_HEADER = "native/api/native.h"
    MARK_RULE = {"pattern": "MARK_TEXT_GATE", "message": "no marker"}
    MARK_LINE = "    val mark = MARK_TEXT_GATE()\n"
    MARK_DETAIL = "no marker: 'val mark = MARK_TEXT_GATE()' (matched /MARK_TEXT_GATE/)"

    def _text_config(
        self,
        kind_rules: dict[str, list[dict]] | None = None,
        kotlin_rules: list[dict] | None = None,
        pure_kinds: tuple[str, ...] = (),
        exemptions: tuple[dict, ...] = (),
        baseline: bool = False,
    ) -> None:
        cfg = self._base_config()
        for kind in cfg["kinds"]:
            if kind["name"] in pure_kinds:
                kind["pure"] = True
            if kind["name"] in (kind_rules or {}):
                kind["forbidden_patterns"] = kind_rules[kind["name"]]
        if kotlin_rules is not None:
            cfg["languages"]["kotlin"]["forbidden_patterns"] = kotlin_rules
        cfg["exemptions"].extend(exemptions)
        if baseline:
            cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))

    def _mark_kotlin(self, rel: str) -> None:
        write(self.code / rel, "package com.example\n" + self.MARK_LINE)

    def test_a_kind_pattern_is_a_finding_of_its_kind_only(self) -> None:
        self._text_config(kind_rules={"domain": [{"pattern": "!!", "message": "no non-null assertion"}]})
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nfun pick(name: String?): String = name!!\n")
        write(self.code / self.SCREEN_FILE, "package com.example.ui.home\nfun pick(name: String?): String = name!!\n")
        rc, data, err = run_cli(self.config_path, "text")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"], v["detail"]) for v in data["violations"]], [
            ("forbidden-pattern", self.DOMAIN_MODE,
             "no non-null assertion: 'fun pick(name: String?): String = name!!' (matched /!!/)"),
        ])

    def test_a_language_pattern_hits_the_covered_files_of_its_scope_and_no_other_language(self) -> None:
        for name, scope, expected in (
            ("pure", {"in": "pure"}, [self.DOMAIN_MODE]),
            ("api", {"in": "api"}, [self.API_FILE]),
            ("pure and api", {"in": ["pure", "api"]}, [self.DOMAIN_MODE, self.API_FILE]),
            ("default", {}, [self.DOMAIN_MODE, self.API_FILE, self.SCREEN_FILE]),
        ):
            with self.subTest(scope=name):
                self._text_config(kotlin_rules=[{**self.MARK_RULE, **scope}], pure_kinds=("domain",))
                for rel in (self.DOMAIN_MODE, self.API_FILE, self.SCREEN_FILE, self.ORPHAN_FILE):
                    self._mark_kotlin(rel)  # the orphan file is covered by no kind
                write(self.code / self.NATIVE_HEADER, "#pragma once\n    int MARK_TEXT_GATE(void);\n")  # no pattern for cpp
                rc, data, err = run_cli(self.config_path, "text")
                self.assertEqual(rc, 1, msg=err)
                self.assertEqual(
                    sorted((v["file"], v["detail"]) for v in data["violations"]),
                    sorted((rel, self.MARK_DETAIL) for rel in expected),
                )

    def test_a_line_is_reported_once_per_pattern_and_text_and_each_other_matching_line_is_its_own(self) -> None:
        self._text_config(kind_rules={"domain": [self.MARK_RULE]})
        write(
            self.code / self.DOMAIN_MODE,
            "package com.example.domain.math\n    val mark = MARK_TEXT_GATE()\nval mark = MARK_TEXT_GATE()\nval second = MARK_TEXT_GATE(2)\n",
        )
        rc, data, err = run_cli(self.config_path, "text")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([v["detail"] for v in data["violations"]], [
            self.MARK_DETAIL,
            "no marker: 'val second = MARK_TEXT_GATE(2)' (matched /MARK_TEXT_GATE/)",
        ])

    def test_inserting_lines_above_a_known_text_finding_keeps_its_key(self) -> None:
        self._text_config(kind_rules={"domain": [self.MARK_RULE]}, baseline=True)
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n" + self.MARK_LINE)
        rc0, _, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0, msg=err0)
        baseline = self.docs / "docs/architecture/baseline.json"
        self.assertEqual(
            json.loads(baseline.read_text(encoding="utf-8")),
            [f"text|forbidden-pattern|{self.DOMAIN_MODE}|'val mark = MARK_TEXT_GATE()' (matched /MARK_TEXT_GATE/)"],
        )
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n// one\n// two\n" + self.MARK_LINE)
        rc, out, err = run_cli(self.config_path, "text", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["(1 known finding(s), still to fix)", "OK (text)"]), msg=err)

    def test_rewording_a_message_or_adding_an_impure_pattern_keeps_the_known_keys(self) -> None:
        def configure(message: str, impure: list[str]) -> None:
            self._text_config(kind_rules={"domain": [{**self.MARK_RULE, "message": message}]}, pure_kinds=("domain",), baseline=True)
            cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
            cfg["languages"]["kotlin"]["impure_imports"] = impure
            write(self.config_path, json.dumps(cfg))

        configure("no marker", [r"^java\.io\."])
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nimport java.io.File\n" + self.MARK_LINE)
        rc0, out0, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual((rc0, out0), (0, "baseline: 2 key(s) (2 added, 0 removed)\n"), msg=err0)
        configure("markers belong in the test kinds", [r"^java\.", r"^java\.io\."])
        rc, data, err = run_cli(self.config_path, "all")
        self.assertEqual((rc, data["violations"], data["suppressed"]), (0, [], 2), msg=err)

    def test_allow_patterns_exemption_removes_the_findings_of_its_file_only(self) -> None:
        other = "core/src/commonMain/kotlin/com/example/domain/math/Other.kt"
        self._text_config(
            kind_rules={"domain": [self.MARK_RULE]},
            exemptions=({"glob": "**/domain/math/Other.kt", "reason": "test rig keeps the marker", "allow_patterns": True},),
        )
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n" + self.MARK_LINE)
        write(self.code / other, "package com.example.domain.math\n" + self.MARK_LINE)
        rc, data, err = run_cli(self.config_path, "text")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"]) for v in data["violations"]], [("forbidden-pattern", self.DOMAIN_MODE)])

    def test_a_bad_forbidden_pattern_entry_exits_two_with_one_line_in_every_mode(self) -> None:
        cases = (
            ("kind regex does not compile", {"kind_rules": {"domain": [{"pattern": "([", "message": "m"}]}},
             "kind 'domain' forbidden_patterns[0]: pattern /([/ does not compile"),
            ("kind entry without message", {"kind_rules": {"domain": [{"pattern": "x"}]}},
             "kind 'domain' forbidden_patterns[0] has no message (pattern /x/)"),
            ("kind entry with in", {"kind_rules": {"domain": [{"pattern": "x", "message": "m", "in": "pure"}]}},
             "kind 'domain' forbidden_patterns[0] (pattern /x/): 'in' is for a language's patterns only"),
            ("language regex does not compile", {"kotlin_rules": [{"pattern": "([", "message": "m"}]},
             "languages.kotlin.forbidden_patterns[0]: pattern /([/ does not compile"),
            ("language entry without pattern", {"kotlin_rules": [{"message": "m"}]},
             "languages.kotlin.forbidden_patterns[0] has no pattern"),
            ("language entry without message", {"kotlin_rules": [{"pattern": "x"}]},
             "languages.kotlin.forbidden_patterns[0] has no message (pattern /x/)"),
            ("language in is not a scope", {"kotlin_rules": [{"pattern": "x", "message": "m", "in": "both"}]},
             "languages.kotlin.forbidden_patterns[0] (pattern /x/): 'in' must be pure, api or all, or a list of them, not 'both'"),
            ("language in is a list with a wrong scope", {"kotlin_rules": [{"pattern": "x", "message": "m", "in": ["pure", "both"]}]},
             "languages.kotlin.forbidden_patterns[0] (pattern /x/): 'in' must be pure, api or all, or a list of them, not ['pure', 'both']"),
            ("language in is an empty list", {"kotlin_rules": [{"pattern": "x", "message": "m", "in": []}]},
             "languages.kotlin.forbidden_patterns[0] (pattern /x/): 'in' must be pure, api or all, or a list of them, not []"),
            ("kind lint is no boolean", {"kind_rules": {"domain": [{"pattern": "x", "message": "m", "lint": "false"}]}},
             "kind 'domain' forbidden_patterns[0] (pattern /x/): 'lint' must be true or false, not 'false'"),
        )
        for name, options, expected in cases:
            for mode in ("text", "deps"):
                with self.subTest(case=name, mode=mode):
                    self._text_config(**options)
                    rc, _, err = run_cli(self.config_path, mode, as_json=False)
                    lines = err.splitlines()
                    self.assertEqual(rc, 2, msg=err)
                    self.assertEqual(len(lines), 1, msg=err)
                    self.assertTrue(lines[0].startswith(f"error: {expected}"), msg=err)

    def test_all_includes_the_text_findings_and_status_counts_them(self) -> None:
        self._text_config(kind_rules={"domain": [{"pattern": "!!", "message": "no non-null assertion"}]})
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nfun pick(name: String?): String = name!!\n")
        rc, out, err = run_cli(self.config_path, "all", as_json=False)
        self.assertEqual((rc, out.splitlines()), (1, [
            f"[text:forbidden-pattern] {self.DOMAIN_MODE}: no non-null assertion: 'fun pick(name: String?): String = name!!' (matched /!!/)",
        ]), msg=err)
        rc2, status_out, err2 = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc2, status_out.splitlines()), (0, ["arch: deps 0, cover 0, cards 0, text 1, fixed 0, stale 0 of 0"]), msg=err2)
        _, status, _ = run_cli(self.config_path, "status")
        self.assertFalse(status["clean"])
        self.assertEqual(status["modes"]["text"], {"new": 1, "known": 0})

    # --- lint patterns (forbidden_patterns with "lint": true, mode lint) -----

    LINT_RULE = {"pattern": "!!", "message": "no non-null assertion", "lint": True}
    LINT_LINE = "fun pick(name: String?): String = name!!\n"
    LINT_DETAIL = "no non-null assertion: 'fun pick(name: String?): String = name!!' (matched /!!/)"
    LINT_KEY = f"lint|forbidden-pattern|{DOMAIN_MODE}|'fun pick(name: String?): String = name!!' (matched /!!/)"

    def _lint_project(self, mark: bool = False, baseline: bool = False) -> None:
        """The domain kind has a structure pattern and a lint pattern; its file breaks the lint one and, with `mark`, both."""
        self._text_config(kind_rules={"domain": [self.MARK_RULE, self.LINT_RULE]}, baseline=baseline)
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n" + self.LINT_LINE + (self.MARK_LINE if mark else ""))

    def _found(self, mode: str) -> tuple[int, list[tuple[str, str, str, str]]]:
        rc, data, err = run_cli(self.config_path, mode)
        self.assertIsInstance(data, dict, msg=err)
        return rc, [(v["mode"], v["rule"], v["file"], v["detail"]) for v in data["violations"]]

    def test_each_of_the_modes_text_and_lint_runs_only_its_own_patterns_and_all_has_no_lint(self) -> None:
        self._lint_project(mark=True)
        structure = (1, [("text", "forbidden-pattern", self.DOMAIN_MODE, self.MARK_DETAIL)])
        self.assertEqual(self._found("text"), structure)
        self.assertEqual(self._found("all"), structure)
        self.assertEqual(self._found("lint"), (1, [("lint", "forbidden-pattern", self.DOMAIN_MODE, self.LINT_DETAIL)]))

    def test_a_language_pattern_may_be_a_lint_pattern_and_keeps_its_scope(self) -> None:
        self._text_config(kotlin_rules=[{**self.MARK_RULE, "in": "api", "lint": True}])
        for rel in (self.DOMAIN_MODE, self.API_FILE):
            self._mark_kotlin(rel)
        self.assertEqual(self._found("text"), (0, []))
        self.assertEqual(self._found("lint"), (1, [("lint", "forbidden-pattern", self.API_FILE, self.MARK_DETAIL)]))

    def test_an_allow_patterns_exemption_lifts_lint_patterns_too(self) -> None:
        self._text_config(
            kind_rules={"domain": [self.LINT_RULE]},
            exemptions=({"glob": "**/domain/math/Mode.kt", "reason": "test code", "allow_patterns": True},),
        )
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n" + self.LINT_LINE)
        rc, out, err = run_cli(self.config_path, "lint", as_json=False)
        self.assertEqual((rc, out), (0, "OK (lint)\n"), msg=err)

    def test_a_lint_finding_fails_the_gate_after_the_structure_check_and_no_command_runs(self) -> None:
        self._lint_project()
        marker = self.root / "gate-ran"
        cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        cfg["gates"] = [self._touch_gate("mark", marker)]
        write(self.config_path, json.dumps(cfg))
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (1, [
            "gate structure: ok",
            f"[lint:forbidden-pattern] {self.DOMAIN_MODE}: {self.LINT_DETAIL}",
            "gate lint: failed (1 findings)",
        ]), msg=err)
        self.assertFalse(marker.exists())

        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n")
        rc2, out2, err2 = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc2, out2.splitlines()), (0, ["gate structure: ok", "gate lint: ok", "gate mark: ok", "gate: ok (1 gates)"]), msg=err2)

    def test_a_structure_finding_stops_the_gate_before_lint(self) -> None:
        self._lint_project(mark=True)
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (1, [
            f"[text:forbidden-pattern] {self.DOMAIN_MODE}: {self.MARK_DETAIL}",
            "gate structure: failed (1 findings)",
        ]), msg=err)

    def test_a_known_lint_finding_passes_and_a_fixed_one_fails_only_lint_until_baseline_drops_it(self) -> None:
        self._lint_project(baseline=True)
        baseline = self.docs / "docs/architecture/baseline.json"
        write(baseline, "[]\n")
        rc, out, err = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual((rc, out.splitlines()), (1, [f"not in the known list: {self.LINT_KEY}", "baseline: 0 key(s) (0 added, 0 removed)"]), msg=err)
        rc, _, err = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual((rc, json.loads(baseline.read_text(encoding="utf-8"))), (0, [self.LINT_KEY]), msg=err)
        self.assertEqual(self._found("lint"), (0, []))
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate lint: ok", "gate: ok (0 gates)"]), msg=err)

        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n")
        rc, found = self._found("lint")
        self.assertEqual((rc, [row[:3] for row in found]), (1, [("baseline", "fixed", self.DOMAIN_MODE)]))
        self.assertEqual(self._found("text"), (0, []))
        self.assertEqual(self._found("all"), (0, []))
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual((status["clean"], status["fixed"], status["lint"]), (True, 0, 1))

        rc, out, err = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual((rc, out), (0, "baseline: 0 key(s) (0 added, 1 removed)\n"), msg=err)
        self.assertEqual(self._found("lint"), (0, []))

    def test_status_counts_lint_apart_and_its_line_shows_it_only_with_a_lint_pattern(self) -> None:
        clean = "arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 0)"
        self._lint_project()
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual((status["clean"], status["line"], status["lint"]), (True, clean, 1))
        self.assertEqual(list(status["modes"]), ["deps", "cover", "cards", "text"])
        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc, out), (0, f"{clean}; lint 1\n"), msg=err)

        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\n")
        _, out, _ = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(out, f"{clean}; lint 0\n")

        self._text_config(kind_rules={"domain": [self.MARK_RULE]})
        _, out, _ = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual(out, f"{clean}\n")
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual(status["lint"], 0)

    def test_text_mode_without_any_forbidden_pattern_passes(self) -> None:
        write(self.code / self.DOMAIN_MODE, "package com.example.domain.math\nfun pick(name: String?): String = name!!\n")
        rc, out, err = run_cli(self.config_path, "text", as_json=False)
        self.assertEqual((rc, out), (0, "OK (text)\n"), msg=err)

    ALPHA_FAKE = "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApiFake.kt"
    ALPHA_TEST = "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApiTest.kt"
    BETA_FAKE = "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApiFake.kt"
    BETA_DETAIL = "block 'services/beta' of kind 'service_api' has no file matching '**/services/beta/api/*Fake.kt'"

    def _required_config(self, globs: object, kind_name: str = "service_api", baseline: bool = False) -> None:
        cfg = self._base_config()
        for kind in cfg["kinds"]:
            if kind["name"] == kind_name:
                kind["required_globs"] = globs
        if baseline:
            cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))

    def test_block_without_its_required_file_is_one_cover_finding(self) -> None:
        self._required_config(["**/{block}/api/*Fake.kt"])
        write(self.code / self.ALPHA_FAKE, "package com.example.services.alpha.api\nclass AlphaApiFake\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["mode"], v["rule"], v["file"], v["detail"]) for v in data["violations"]], [
            ("cover", "block-without-required-file", "services/beta", self.BETA_DETAIL),
        ])

    def test_required_file_in_a_dir_no_kind_covers_meets_the_requirement(self) -> None:
        self._required_config(["**/{block}/api/*Fake.kt"])
        write(self.code / self.ALPHA_FAKE, "package com.example.services.alpha.api\nclass AlphaApiFake\n")
        write(self.code / "fakes/services/beta/api/BetaApiFake.kt", "package com.example.services.beta.api\nclass BetaApiFake\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["rule"], v["file"]) for v in data["violations"]], [
            ("uncovered-file", "fakes/services/beta/api/BetaApiFake.kt"),
        ])

    def test_two_globs_one_met_and_one_not_is_one_finding(self) -> None:
        self._required_config(["**/{block}/api/*Fake.kt", "**/{block}/api/*Test.kt"])
        write(self.code / self.ALPHA_FAKE, "package com.example.services.alpha.api\nclass AlphaApiFake\n")
        write(self.code / self.ALPHA_TEST, "package com.example.services.alpha.api\nclass AlphaApiTest\n")
        write(self.code / self.BETA_FAKE, "package com.example.services.beta.api\nclass BetaApiFake\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["file"], v["detail"]) for v in data["violations"]], [
            ("services/beta", "block 'services/beta' of kind 'service_api' has no file matching '**/services/beta/api/*Test.kt'"),
        ])

    def test_kind_without_required_globs_and_block_without_its_kind_give_nothing(self) -> None:
        self._required_config(["**/{block}/impl/*Fake.kt"], kind_name="service_impl")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["file"], v["detail"]) for v in data["violations"]], [
            ("services/alpha", "block 'services/alpha' of kind 'service_impl' has no file matching '**/services/alpha/impl/*Fake.kt'"),
        ])

    def test_known_required_file_finding_is_silenced_then_reported_fixed(self) -> None:
        self._required_config(["**/{block}/api/*Fake.kt"], baseline=True)
        baseline = self.docs / "docs/architecture/baseline.json"
        rc0, out0, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual((rc0, out0.splitlines()), (0, ["baseline: 2 key(s) (2 added, 0 removed)"]), msg=err0)
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual((rc, data["violations"], data["suppressed"]), (0, [], 2), msg=err)

        write(self.code / self.BETA_FAKE, "package com.example.services.beta.api\nclass BetaApiFake\n")
        rc2, data2, err2 = run_cli(self.config_path, "cover")
        self.assertEqual(rc2, 1, msg=err2)
        self.assertEqual([(v["mode"], v["rule"], v["file"]) for v in data2["violations"]], [("baseline", "fixed", "services/beta")])
        self.assertEqual(data2["suppressed"], 1)

        rc3, out3, err3 = run_cli(self.config_path, "baseline", as_json=False)
        self.assertEqual((rc3, out3.splitlines()), (0, ["baseline: 1 key(s) (0 added, 1 removed)"]), msg=err3)
        self.assertEqual(len(json.loads(baseline.read_text(encoding="utf-8"))), 1)
        rc4, data4, err4 = run_cli(self.config_path, "cover")
        self.assertEqual((rc4, data4["violations"], data4["suppressed"]), (0, [], 1), msg=err4)

    def test_all_and_status_count_the_finding_under_cover(self) -> None:
        self._required_config(["**/{block}/api/*Fake.kt"])
        write(self.code / self.ALPHA_FAKE, "package com.example.services.alpha.api\nclass AlphaApiFake\n")
        rc, out, err = run_cli(self.config_path, "all", as_json=False)
        self.assertEqual((rc, out.splitlines()), (1, [f"[cover:block-without-required-file] services/beta: {self.BETA_DETAIL}"]), msg=err)
        rc2, status_out, err2 = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc2, status_out.splitlines()), (0, ["arch: deps 0, cover 1, cards 0, text 0, fixed 0, stale 0 of 0"]), msg=err2)
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual(status["modes"]["cover"], {"new": 1, "known": 0})

    def _empty_kinds_config(self) -> None:
        """Two kinds without a file: one whose dir is still to come, one whose dir an earlier kind takes whole."""
        cfg = self._base_config()
        kind = {"repo": "code", "language": "kotlin", "may_import_kinds": []}
        cfg["kinds"] += [
            {**kind, "name": "planned", "globs": ["planned/**"]},
            {**kind, "name": "shadowed", "globs": ["core/src/**/domain/**"]},
        ]
        write(self.config_path, json.dumps(cfg))

    def test_a_kind_without_a_file_is_noted_and_fails_nothing(self) -> None:
        note = "(2 kind(s) without a file, no failure: `planned`, `shadowed`)"
        rc, out, err = run_cli(self.config_path, "cover", as_json=False)
        self.assertEqual((rc, out), (0, "OK (cover)\n"), msg=err)

        self._empty_kinds_config()
        for mode, ok in (("cover", "OK (cover)"), ("all", "OK (deps, cover, cards, text, stale)")):
            rc, out, err = run_cli(self.config_path, mode, as_json=False)
            self.assertEqual((rc, out.splitlines()), (0, [note, ok]), msg=err)
            rc, data, err = run_cli(self.config_path, mode)
            self.assertEqual((rc, data["violations"], data["empty_kinds"]), (0, [], ["planned", "shadowed"]), msg=err)
        rc, out, err = run_cli(self.config_path, "deps", as_json=False)
        self.assertEqual((rc, out), (0, "OK (deps)\n"), msg=err)
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate: ok (0 gates)"]), msg=err)

        write(self.code / "planned/First.kt", "package com.example.planned\nclass First\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual((rc, data["empty_kinds"]), (0, ["shadowed"]), msg=err)

    def test_status_names_the_number_of_kinds_without_a_file_and_stays_clean(self) -> None:
        self._empty_kinds_config()
        line = "arch: clean (deps 0, cover 0, cards 0, text 0, stale 0 of 0) · 2 kind(s) without a file"
        rc, out, err = run_cli(self.config_path, "status", as_json=False)
        self.assertEqual((rc, out), (0, f"{line}\n"), msg=err)
        _, status, _ = run_cli(self.config_path, "status")
        self.assertEqual((status["clean"], status["empty_kinds"], status["line"]), (True, ["planned", "shadowed"], line))

    def test_a_kind_that_only_a_generated_package_belongs_to_is_not_without_a_file(self) -> None:
        cfg = self._base_config()
        cfg["kinds"].append({"name": "generated", "repo": "code", "language": "kotlin", "globs": ["generated/**"]})
        cfg["languages"]["kotlin"]["virtual_packages"]["com.example.ui.resources"]["kind"] = "generated"
        next(k for k in cfg["kinds"] if k["name"] == "ui_screen")["may_import_kinds"].append("generated")
        write(self.config_path, json.dumps(cfg))
        rc, out, err = run_cli(self.config_path, "all", as_json=False)
        self.assertEqual((rc, out), (0, "OK (deps, cover, cards, text, stale)\n"), msg=err)

    def test_a_block_name_with_glob_characters_is_matched_literally(self) -> None:
        # Route dirs of some web frameworks are named like this
        self._required_config(["**/{block}/api/*{Fake,Stub}.kt"])
        services = "core/src/commonMain/kotlin/com/example/services"
        write(self.code / self.ALPHA_FAKE, "package com.example.services.alpha.api\nclass AlphaApiFake\n")
        write(self.code / self.BETA_FAKE, "package com.example.services.beta.api\nclass BetaApiFake\n")
        write(self.code / services / "[id]/api/IdApi.kt", "package com.example.services.id.api\ninterface IdApi\n")
        # As a glob, [id] would be met by the dir i
        write(self.code / services / "i/api/IFake.kt", "package com.example.services.i.api\nclass IFake\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual([(v["file"], v["detail"]) for v in data["violations"]], [
            ("services/[id]", "block 'services/[id]' of kind 'service_api' has no file matching '**/services/[id]/api/*{Fake,Stub}.kt'"),
        ])
        write(self.code / services / "[id]/api/IdStub.kt", "package com.example.services.id.api\nclass IdStub\n")
        rc, data, err = run_cli(self.config_path, "cover")
        self.assertEqual((rc, data["violations"]), (0, []), msg=err)

    def test_a_required_glob_that_does_not_name_the_block_exits_two_when_the_kind_has_several(self) -> None:
        # One block's file would meet it for all of them
        self._required_config(["**/api/*Fake.kt"])
        rc, out, err = run_cli(self.config_path, "cover", as_json=False)
        self.assertEqual((rc, out, err.strip()), (2, "", "error: kind 'service_api' required_globs entry '**/api/*Fake.kt' has no {block}, but the kind has a block_regex"))

    def test_required_globs_that_is_not_a_list_of_glob_strings_exits_two(self) -> None:
        self._required_config("**/{block}/api/*Fake.kt")
        rc, _, err = run_cli(self.config_path, "cover", as_json=False)
        self.assertEqual((rc, err.strip()), (2, "error: kind 'service_api' required_globs must be a list of non-empty glob strings"))

    def test_a_kind_without_its_language_or_repo_exits_two_with_one_line_in_every_mode(self) -> None:
        rc, _, err = run_cli(self.config_path, "deps", as_json=False)
        self.assertEqual(rc, 0, msg=err)  # the complete kinds load
        for key in ("language", "repo"):
            for mode in ("deps", "cover", "cards", "text", "lint", "all", "stale", "blocks", "status", "baseline", "gate", "stamp"):
                with self.subTest(key=key, mode=mode):
                    cfg = self._base_config()
                    kind = next(k for k in cfg["kinds"] if k["name"] == "service_api")
                    del kind[key]
                    write(self.config_path, json.dumps(cfg))
                    extra = ("docs/architecture/system.md",) if mode == "stamp" else ()
                    rc, out, err = run_cli(self.config_path, mode, as_json=False, extra=extra)
                    self.assertEqual((rc, out, err.strip()), (2, "", f"error: kind 'service_api' has no {key}"))

    def test_a_kind_without_a_name_or_with_an_unknown_language_exits_two(self) -> None:
        for key, value, message in (("name", None, "kind 'None' has no name"), ("language", "kotlyn", "kind 'service_api' names the unknown language 'kotlyn'")):
            with self.subTest(key=key):
                cfg = self._base_config()
                kind = next(k for k in cfg["kinds"] if k["name"] == "service_api")
                del kind[key]
                if value is not None:
                    kind[key] = value
                write(self.config_path, json.dumps(cfg))
                rc, out, err = run_cli(self.config_path, "deps", as_json=False)
                self.assertEqual((rc, out, err.strip()), (2, "", f"error: {message}"))


    # Mode gate: the structure check, then the gates of the config in order, stopping at the first failure
    def _gates_config(self, gates: object, baseline: bool = False, watched_globs: list[str] | None = None) -> None:
        cfg = self._base_config()
        cfg["gates"] = gates
        if baseline:
            cfg["baseline_file"] = "baseline.json"
        if watched_globs is not None:
            cfg["cards"]["watched_globs"] = watched_globs
        write(self.config_path, json.dumps(cfg))

    def _touch_gate(self, name: str, marker: Path) -> dict:
        """A gate that creates `marker` (an absolute path) and prints nothing."""
        return {"name": name, "command": [sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"], "cwd": "code"}

    def _py_gate(self, name: str, code: str, cwd: str = "code") -> dict:
        return {"name": name, "command": [sys.executable, "-c", code], "cwd": cwd}

    def test_gate_without_a_gates_key_runs_the_structure_check_alone(self) -> None:
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate: ok (0 gates)"]), msg=err)

    def test_a_structure_finding_fails_the_gate_and_no_command_runs(self) -> None:
        marker = self.root / "gate-ran"
        self._gates_config([self._touch_gate("mark", marker)])
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (1, [
                f"[cover:uncovered-file] {self.ORPHAN_FILE}: source file (kotlin) matches no configured block kind",
                "gate structure: failed (1 findings)",
            ]),
            msg=err,
        )
        self.assertFalse(marker.exists())

    def test_a_known_finding_passes_the_structure_check_and_the_gates_run(self) -> None:
        marker = self.root / "gate-ran"
        self._gates_config([self._touch_gate("mark", marker)], baseline=True)
        write(self.code / self.ORPHAN_FILE, "package com.example.orphan\nclass Orphan\n")
        rc0, _, err0 = run_cli(self.config_path, "baseline", as_json=False, extra=("--add",))
        self.assertEqual(rc0, 0, msg=err0)
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate mark: ok", "gate: ok (1 gates)"]), msg=err)
        self.assertTrue(marker.exists())

    def test_a_failing_gate_stops_the_list_and_shows_its_output_tail(self) -> None:
        marker = self.root / "third-ran"
        self._gates_config([
            self._py_gate("one", "print('first output')"),
            self._py_gate("two", "import sys\nprint('second output')\nsys.exit(3)"),
            self._touch_gate("three", marker),
        ])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (3, ["gate structure: ok", "gate one: ok", "second output", "gate two: failed (exit 3)"]),
            msg=err,
        )
        self.assertFalse(marker.exists())

    def test_a_failing_gate_shows_only_the_last_gate_tail_lines(self) -> None:
        tail = gate_tail_lines()
        total = tail + 5
        self._gates_config([
            self._py_gate("long", f"import sys\nfor i in range({total}):\n    print('line', i)\nsys.exit(1)"),
        ])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (1, ["gate structure: ok", *[f"line {i}" for i in range(total - tail, total)], "gate long: failed (exit 1)"]),
            msg=err,
        )

    def test_a_process_a_gate_leaves_running_does_not_hold_the_gate(self) -> None:
        # A build tool's daemon keeps the output it inherited open after the tool has ended
        self._gates_config([
            self._py_gate("daemon", "import subprocess, sys\nsubprocess.Popen([sys.executable, '-c', 'import time; time.sleep(8)'])"),
        ])
        start = time.monotonic()
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate daemon: ok", "gate: ok (1 gates)"]), msg=err)
        self.assertLess(time.monotonic() - start, 6)

    def test_a_gate_reads_no_input_and_its_long_output_and_a_signal_end_it_with_one(self) -> None:
        self._gates_config([
            self._py_gate("reads", "import sys\nsys.exit(len(sys.stdin.read()))"),
            self._py_gate("killed", "import os, signal\nprint('x' * 1_000_000 + '\\nlast', flush=True)\nos.kill(os.getpid(), signal.SIGKILL)"),
        ])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()[-2:]), (1, ["last", "gate killed: failed (exit -9)"]), msg=err)
        self.assertEqual(out.splitlines()[:2], ["gate structure: ok", "gate reads: ok"])

    def test_a_gate_program_that_does_not_exist_fails_with_127(self) -> None:
        self._gates_config([{"name": "absent", "command": ["no-such-program-for-the-gate"], "cwd": "code"}])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (127, ["gate structure: ok", "gate absent: failed (cannot start: no-such-program-for-the-gate)"]),
            msg=err,
        )

    def test_a_gate_runs_in_the_dir_of_its_cwd_repo(self) -> None:
        self._gates_config([self._py_gate("where", "open('cwd-mark', 'w').close()", cwd="docs")])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate where: ok", "gate: ok (1 gates)"]), msg=err)
        self.assertTrue((self.docs / "cwd-mark").exists())
        self.assertFalse((self.code / "cwd-mark").exists())

    def test_a_bad_gates_entry_exits_two_before_any_gate_runs(self) -> None:
        marker = self.root / "gate-ran"
        first = self._touch_gate("mark", marker)
        py = sys.executable
        cases = [
            ("gates must be a list", first),
            ("gates[1] must be an object with name, command and cwd", [first, "mark"]),
            ("gates[1] has no name", [first, {"command": [py, "-c", "pass"], "cwd": "code"}]),
            ("gates[1] has no name", [first, {"name": "", "command": [py, "-c", "pass"], "cwd": "code"}]),
            ("gate 'x': command must be a non-empty list of strings", [first, {"name": "x", "command": f"{py} -c pass", "cwd": "code"}]),
            ("gate 'x': command must be a non-empty list of strings", [first, {"name": "x", "command": [], "cwd": "code"}]),
            ("gate 'x': command must be a non-empty list of strings", [first, {"name": "x", "command": [py, 3], "cwd": "code"}]),
            ("gate 'x': cwd 'nope' is not a repo alias", [first, {"name": "x", "command": [py, "-c", "pass"], "cwd": "nope"}]),
            ("gate 'x': cwd None is not a repo alias", [first, {"name": "x", "command": [py, "-c", "pass"]}]),
            ("gate 'mark' is named twice", [first, self._touch_gate("mark", marker)]),
        ]
        for expected, gates in cases:
            with self.subTest(expected=expected):
                self._gates_config(gates)
                rc, out, err = run_cli(self.config_path, "gate", as_json=False)
                self.assertEqual((rc, out, err.strip()), (2, "", f"error: {expected}"))
                self.assertFalse(marker.exists())

    def test_a_stale_watched_doc_is_reported_and_does_not_fail_the_gate(self) -> None:
        marker = self.root / "gate-ran"
        self._gates_config([self._touch_gate("mark", marker)], watched_globs=["docs/architecture/system.md"])
        base = self._git_commit_code("base")
        self._write_watched_doc("docs/architecture/system.md", base)
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\nint version(void);\n")
        self._git_commit_code("bump api")
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual(
            (rc, out.splitlines()),
            (0, ["gate structure: ok", "gate stale: 1 of 1 watched docs (not a failure)", "gate mark: ok", "gate: ok (1 gates)"]),
            msg=err,
        )
        self.assertTrue(marker.exists())

    def test_a_passing_gate_prints_only_its_ok_line(self) -> None:
        self._gates_config([self._py_gate("loud", "print('chatter that must not show')")])
        rc, out, err = run_cli(self.config_path, "gate", as_json=False)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate loud: ok", "gate: ok (1 gates)"]), msg=err)

    def test_gate_with_json_is_a_usage_error(self) -> None:
        rc, out, err = run_cli(self.config_path, "gate", as_json=True)
        self.assertEqual((rc, out, err.strip()), (2, "", "error: mode gate has no JSON form"))


class PathResolverFixtureTests(unittest.TestCase):
    """A TypeScript-style tree: imports name files by path (relative, aliased, index files)."""

    CLEAN_FILES = {
        "src/shared/util.ts": "export const util = 1;\n",
        "src/features/alpha/api/index.ts": "export const alpha = 1;\n",
        "src/features/alpha/impl/run.ts": "import { beta } from '../../beta/api';\nexport const run = beta;\n",
        "src/features/beta/api/index.ts": "export const beta = 1;\n",
        "src/features/beta/impl/store.ts": "export const store = 1;\n",
        "src/app/main.ts": "import { alpha } from '../features/alpha/api';\nimport { util } from '@/shared/util';\nexport const app = [alpha, util];\n",
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.code = self.root / "code"
        self.config_path = self.root / "arch-check.json"
        for rel, text in self.CLEAN_FILES.items():
            write(self.code / rel, text)
        self._write_config(self._ts_config())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_config(self, config: dict) -> None:
        write(self.config_path, json.dumps(config, indent=2))

    def _ts_config(self) -> dict:
        return {
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {
                "typescript": {
                    "extensions": [".ts"],
                    "exclude_globs": ["**/node_modules/**"],
                    "resolver": "path",
                    "aliases": {"@/": "src/"},
                    "index_names": ["index"],
                    "import_regexes": [
                        r"^\s*import\s+[^'\"\n]*?\s+from\s+['\"]([^'\"\n]+)['\"]",
                        r"^\s*export\s+[^'\"\n]*?\s+from\s+['\"]([^'\"\n]+)['\"]",
                        r"^\s*import\s+['\"]([^'\"\n]+)['\"]",
                        r"\brequire\(\s*['\"]([^'\"\n]+)['\"]\s*\)",
                        r"\bimport\(\s*['\"]([^'\"\n]+)['\"]\s*\)",
                    ],
                },
            },
            "kinds": [
                {
                    "name": "feature_api",
                    "repo": "code",
                    "language": "typescript",
                    "globs": ["src/features/*/api/**"],
                    "block_regex": r"src/features/(?P<block>[^/]+)/",
                    "has_api_dir": True,
                    "is_api": True,
                    "may_import_kinds": ["feature_api", "shared"],
                },
                {
                    "name": "feature_impl",
                    "repo": "code",
                    "language": "typescript",
                    "globs": ["src/features/*/**"],
                    "block_regex": r"src/features/(?P<block>[^/]+)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["feature_api"],
                },
                {
                    "name": "shared",
                    "repo": "code",
                    "language": "typescript",
                    "globs": ["src/shared/**"],
                    "may_import_kinds": [],
                    "forbidden_imports": [r"^node:"],
                },
                {
                    "name": "app",
                    "repo": "code",
                    "language": "typescript",
                    "globs": ["src/app/**"],
                    "may_import_kinds": ["feature_api", "shared"],
                },
            ],
        }

    def _deps(self) -> list[dict]:
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertIn(rc, (0, 1), msg=err)
        return data["violations"]

    def _edges(self) -> dict[str, list[str]]:
        rc, data, err = run_cli(self.config_path, "blocks")
        self.assertEqual(rc, 0, msg=err)
        return {b["block"]: b["imports"] for b in data["blocks"]}

    def test_relative_import_into_another_features_impl_fails_api_boundary(self) -> None:
        write(self.code / "src/features/alpha/impl/run.ts", "import { store } from '../../beta/impl/store';\nexport const run = store;\n")
        found = self._deps()
        self.assertEqual([(v["rule"], v["file"]) for v in found], [("api-boundary", "src/features/alpha/impl/run.ts")])
        self.assertIn("'beta'", found[0]["detail"])

    def test_import_of_another_features_api_through_its_index_passes_and_maps_an_edge(self) -> None:
        # The clean run.ts imports '../../beta/api': only the index.ts of that dir can match
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["alpha"], ["beta"])

    def test_alias_import_resolves_to_the_shared_block(self) -> None:
        self.assertEqual(self._edges()["app"], ["alpha", "shared"])

    def test_feature_impl_importing_shared_by_alias_fails_direction(self) -> None:
        write(self.code / "src/features/alpha/impl/run.ts", "import { util } from '@/shared/util';\nexport const run = util;\n")
        found = self._deps()
        self.assertEqual([(v["rule"], v["file"]) for v in found], [("direction", "src/features/alpha/impl/run.ts")])
        self.assertIn("kind 'shared' (shared)", found[0]["detail"])

    def test_import_with_and_without_extension_resolve_to_the_same_block(self) -> None:
        # Both imports reach alpha's impl from the API dir, which the api-imports-impl rule flags
        write(self.code / "src/features/alpha/impl/helper.ts", "export const helper = 1;\n")
        write(self.code / "src/features/alpha/api/withExt.ts", "import { helper } from '../impl/helper.ts';\nexport const a = helper;\n")
        write(self.code / "src/features/alpha/api/noExt.ts", "import { helper } from '../impl/helper';\nexport const b = helper;\n")
        found = self._deps()
        self.assertEqual(sorted(v["file"] for v in found), [
            "src/features/alpha/api/noExt.ts",
            "src/features/alpha/api/withExt.ts",
        ])
        self.assertEqual({v["rule"] for v in found}, {"api-imports-impl"})
        self.assertTrue(all("kind 'feature_impl'" in v["detail"] for v in found))

    def test_file_is_found_before_the_index_file_of_a_dir_with_the_same_name(self) -> None:
        # api.ts lies beside api/, so it is no API file; run.ts imports '../../beta/api'
        write(self.code / "src/features/beta/api.ts", "export const beta = 2;\n")
        self.assertEqual([(v["rule"], v["file"]) for v in self._deps()], [("api-boundary", "src/features/alpha/impl/run.ts")])

    def test_external_import_creates_no_edge_and_fails_only_forbidden_imports(self) -> None:
        write(self.code / "src/app/external.ts", "import React from 'react';\nimport fs from 'node:fs';\nexport const view = [React, fs];\n")
        write(self.code / "src/shared/io.ts", "import fs from 'node:fs';\nimport React from 'react';\nexport const io = [fs, React];\n")
        found = self._deps()
        self.assertEqual([(v["rule"], v["file"]) for v in found], [("forbidden-import", "src/shared/io.ts")])
        self.assertIn("'node:fs'", found[0]["detail"])
        self.assertEqual(self._edges()["app"], ["alpha", "shared"])
        self.assertEqual(self._edges()["shared"], [])

    def test_import_out_of_the_repo_root_and_import_of_a_missing_file_create_no_edge(self) -> None:
        # From impl/, five ".." leave the root; a resolver that dropped them would reach src/shared/util
        write(self.code / "src/features/alpha/impl/escape.ts", "import { util } from '../../../../../src/shared/util';\nexport const e = util;\n")
        write(self.code / "src/app/missing.ts", "import { gamma } from '../features/gamma/api';\nexport const m = gamma;\n")
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["alpha"], ["beta"])
        self.assertEqual(self._edges()["app"], ["alpha", "shared"])

    def test_longest_alias_prefix_wins(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["aliases"]["@/shared/"] = "src/features/beta/impl/"
        self._write_config(cfg)
        # Under the narrower alias '@/shared/store' names beta's store.ts, not src/shared/store
        write(self.code / "src/app/alias.ts", "import { store } from '@/shared/store';\nexport const s = store;\n")
        found = self._deps()
        # '@/shared/util' of main.ts now maps to src/features/beta/impl/util, which does not exist
        self.assertEqual([(v["rule"], v["file"]) for v in found], [("api-boundary", "src/app/alias.ts"), ("unresolved-import", "src/app/main.ts")])
        self.assertIn("'beta'", found[0]["detail"])
        self.assertIn("kind 'feature_impl'", found[0]["detail"])
        self.assertEqual(self._edges()["app"], ["alpha", "beta"])

    def test_alias_and_its_dir_work_with_and_without_a_trailing_slash(self) -> None:
        write(self.code / "src/app/main.ts", "import { util } from '@/shared/util';\nexport const app = util;\n")
        for aliases in ({"@/": "src/"}, {"@/": "src"}, {"@": "src"}, {"@": "src/"}, {"@/shared": "src/shared"}):
            with self.subTest(aliases=aliases):
                cfg = self._ts_config()
                cfg["languages"]["typescript"]["aliases"] = aliases
                self._write_config(cfg)
                self.assertEqual(self._edges()["app"], ["shared"])

    def test_import_of_the_repo_roots_index_file_resolves(self) -> None:
        cfg = self._ts_config()
        cfg["kinds"].append({"name": "root", "repo": "code", "language": "typescript", "globs": ["*.ts"]})
        cfg["languages"]["typescript"]["aliases"]["~"] = "."
        self._write_config(cfg)
        write(self.code / "index.ts", "export const root = 1;\n")
        for raw in ("../..", "../../", "../../index", "~"):
            with self.subTest(raw=raw):
                write(self.code / "src/app/main.ts", f"import {{ root }} from '{raw}';\nexport const app = root;\n")
                self.assertEqual(self._edges()["app"], ["root"])

    def test_pure_kind_external_import_of_an_impure_module_fails(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["impure_imports"] = [r"^node:"]
        next(k for k in cfg["kinds"] if k["name"] == "app")["pure"] = True
        self._write_config(cfg)
        write(self.code / "src/app/external.ts", "import fs from 'node:fs';\nexport const view = fs;\n")
        self.assertEqual([(v["rule"], v["file"], v["detail"]) for v in self._deps()], [
            ("impure-import", "src/app/external.ts", "pure kind 'app' imports 'node:fs' (matched /^node:/ of language 'typescript')"),
        ])

    def test_a_written_js_extension_resolves_to_its_source_file(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["import_extension_map"] = {".js": [".ts", ".tsx"]}
        self._write_config(cfg)
        write(self.code / "src/app/mapped.ts", "import { store } from '../features/beta/impl/store.js';\nexport const mapped = store;\n")
        self.assertEqual(self._edges()["app"], ["alpha", "beta", "shared"])

    def test_the_map_holds_for_an_alias_path_and_for_a_written_index_file(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["import_extension_map"] = {".js": [".ts", ".tsx"]}
        self._write_config(cfg)
        write(self.code / "src/features/gamma/api/index.ts", "export const gamma = 1;\n")
        for written in ("@/features/beta/impl/store.js", "@/features/gamma/api/index.js"):
            with self.subTest(written=written):
                write(self.code / "src/app/mapped.ts", f"import {{ it }} from '{written}';\nexport const mapped = it;\n")
                self.assertEqual(self._edges()["app"], sorted(["alpha", "shared", written.split("/")[2]]))

    def test_without_the_map_a_written_js_import_names_no_file(self) -> None:
        write(self.code / "src/app/mapped.ts", "import { store } from '../features/beta/impl/store.js';\nexport const mapped = store;\n")
        self.assertEqual(self._edges()["app"], ["alpha", "shared"])

    def test_a_covered_file_under_the_written_name_wins_over_its_mapped_source(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["extensions"] = [".ts", ".js"]
        cfg["languages"]["typescript"]["import_extension_map"] = {".js": [".ts"]}
        cfg["kinds"].insert(2, {"name": "shared_js", "repo": "code", "language": "typescript", "globs": ["src/shared/**/*.js"]})
        self._write_config(cfg)
        write(self.code / "src/shared/util.js", "export const util = 2;\n")
        write(self.code / "src/app/legacy.ts", "import { util } from '../shared/util.js';\nexport const legacy = util;\n")
        self.assertIn("shared_js", self._edges()["app"])

    def test_a_malformed_import_extension_map_exits_two(self) -> None:
        for bad in (".ts", {".js": ".ts"}, {".js": []}, {".js": [""]}, {".js": [1]}, {"": [".ts"]}, {"js": [".ts"]}, {".js": ["ts"]}):
            with self.subTest(map=bad):
                cfg = self._ts_config()
                cfg["languages"]["typescript"]["import_extension_map"] = bad
                self._write_config(cfg)
                rc, out, err = run_cli(self.config_path, "deps", as_json=False)
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("import_extension_map", err)

    def _unresolved(self, raw: str) -> list[str]:
        """The details of the unresolved-import findings when a file of the app imports `raw`; it gives no other finding."""
        write(self.code / "src/app/planted.ts", f"import {{ it }} from '{raw}';\nexport const planted = it;\n")
        found = self._deps()
        self.assertEqual({(v["rule"], v["file"]) for v in found} - {("unresolved-import", "src/app/planted.ts")}, set())
        return [v["detail"] for v in found]

    def test_an_alias_import_that_names_no_file_is_a_finding(self) -> None:
        self.assertEqual(self._unresolved("@/features/gamma/api"), [
            "import '@/features/gamma/api' names no file, so no rule is checked on it: alias '@/' makes it src/features/gamma/api; "
            "correct the path, or add an alias line that leads to the file",
        ])
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["aliases"]["@/features/gamma/"] = "src/features/beta/"
        self._write_config(cfg)
        self.assertEqual(self._unresolved("@/features/gamma/api"), [])

    def test_a_package_of_the_repo_without_an_alias_is_a_finding(self) -> None:
        write(self.code / "packages/graph/package.json", '{"name": "graph"}')
        write(self.code / "packages/graph/src/index.ts", "export const graph = 1;\n")
        write(self.code / "packages/kit/package.json", '{"name": "@acme/kit"}')
        write(self.code / "packages/broken/package.json", "{")
        write(self.code / "packages/list/package.json", "[]")
        write(self.code / "node_modules/react/package.json", '{"name": "react"}')
        for raw, package in (("graph", "graph"), ("graph/src/index.js", "graph"), ("@acme/kit/button", "kit")):
            with self.subTest(raw=raw):
                self.assertEqual(self._unresolved(raw), [
                    f"import '{raw}' names a package of this repo (packages/{package}/package.json) that no alias leads to, "
                    "so no rule is checked on it: add its alias line to the config, or correct the path",
                ])
        for raw in ("react", "react/jsx-runtime", "graphology", "@acme/other", "node:fs"):
            with self.subTest(raw=raw):
                self.assertEqual(self._unresolved(raw), [])
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["aliases"] |= {"graph": "packages/graph/src", "graph/": "packages/graph/"}
        cfg["kinds"].append({"name": "graph", "repo": "code", "language": "typescript", "globs": ["packages/graph/**"]})
        cfg["kinds"][3]["may_import_kinds"].append("graph")
        self._write_config(cfg)
        for raw, count in (("graph", 0), ("graph/src/index", 0), ("graph/missing", 1), ("graph-tools", 0)):
            with self.subTest(raw=raw):
                self.assertEqual(len(self._unresolved(raw)), count)

    def test_an_alias_import_of_a_file_the_check_does_not_list_is_no_finding(self) -> None:
        cfg = self._ts_config()
        cfg["languages"]["typescript"]["exclude_globs"] += ["**/gen/**", "**/*.d.ts"]
        cfg["languages"]["typescript"]["import_extension_map"] = {".js": [".ts"]}
        self._write_config(cfg)
        for rel in ("src/data/rates.json", "src/legacy.js", "src/types/api.d.ts", "src/types/index.d.ts"):
            write(self.code / rel, "")
        # src/gen is build output: excluded, and absent in a fresh clone
        for raw in ("@/data/rates.json", "@/legacy", "@/legacy.js", "@/types/api", "@/types/api.js", "@/types", "@/gen/client"):
            with self.subTest(raw=raw):
                self.assertEqual(self._unresolved(raw), [])

    def test_an_alias_counts_as_the_repos_only_up_to_a_slash(self) -> None:
        for aliases, raw, count in (
            ({"@": "src"}, "@scope/kit", 0),
            ({"@": "src"}, "@/kit", 1),
            ({"": "src/"}, "react", 0),
            ({"ui": "src/ui"}, "ui-kit", 0),
            ({"ui": "src/ui"}, "ui", 1),
            ({"@out/": "../other/"}, "@out/kit", 0),
        ):
            with self.subTest(aliases=aliases, raw=raw):
                cfg = self._ts_config()
                cfg["languages"]["typescript"]["aliases"] = {"@/shared/": "src/shared/", **aliases}
                self._write_config(cfg)
                self.assertEqual(len(self._unresolved(raw)), count)

    def test_a_repeated_unresolved_import_is_one_finding_and_can_be_known(self) -> None:
        cfg = self._ts_config()
        cfg["baseline_file"] = "known.json"
        self._write_config(cfg)
        write(self.root / "known.json", '["deps|unresolved-import|src/app/planted.ts|import \'@/gone\'"]')
        write(self.code / "src/app/planted.ts", "import { a } from '@/gone';\nexport { b } from '@/gone';\n")
        rc, data, err = run_cli(self.config_path, "all")
        self.assertEqual((rc, data["violations"], data["suppressed"]), (0, [], 1), msg=err)


class ModuleResolverFixtureTests(unittest.TestCase):
    """A Python-style tree: imports name modules by dotted path, absolute from a root or relative with leading dots."""

    IMPORT_REGEXES = [
        r"^[ \t]*import[ \t]+(?P<list>[^\n#;]+)",
        r"^[ \t]*from[ \t]+(?P<module>\.*[\w.]*)[ \t]+import[ \t]+(?P<names>\([^)]*\)|[^\n#;]*)",
    ]
    CLEAN_FILES = {
        "src/shop/__init__.py": "",
        "src/shop/domain/__init__.py": "",
        "src/shop/domain/pricing.py": "def total(prices):\n    return sum(prices)\n",
        "src/shop/services/__init__.py": "",
        "src/shop/services/billing/__init__.py": "from typing import Protocol\n\n\nclass Billing(Protocol): ...\n",
        "src/shop/services/billing/_stripe.py": "from shop.services.billing import Billing\nfrom ...domain import pricing\n",
        "src/shop/services/catalog/__init__.py": "from typing import Protocol\n\n\nclass Catalog(Protocol): ...\n",
        "src/shop/services/catalog/_db.py": "from shop.domain.pricing import total\nfrom shop.services.billing import Billing\n",
        "src/shop/app/__init__.py": "",
        "src/shop/app/wiring.py": "import shop.services.billing._stripe as stripe, shop.services.catalog._db\n",
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.code = self.root / "code"
        self.config_path = self.root / "arch-check.json"
        for rel, text in self.CLEAN_FILES.items():
            write(self.code / rel, text)
        self._write_config(self._py_config())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_config(self, config: dict) -> None:
        write(self.config_path, json.dumps(config, indent=2))

    def _py_config(self) -> dict:
        block = r"^src/shop/(?P<block>services/[^/]+)/"
        return {
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {
                "python": {
                    "extensions": [".py"],
                    "resolver": "module",
                    "module_roots": ["src"],
                    "index_names": ["__init__"],
                    "import_regexes": self.IMPORT_REGEXES,
                    "impure_imports": [r"^os(\.|$)"],
                },
            },
            "kinds": [
                {"name": "domain", "repo": "code", "language": "python", "globs": ["src/shop/domain/**"], "pure": True,
                 "may_import_kinds": ["domain"]},
                {"name": "service_api", "repo": "code", "language": "python", "globs": ["src/shop/services/*/__init__.py"],
                 "block_regex": block, "has_api_dir": True, "is_api": True, "may_import_kinds": ["domain", "service_api"]},
                {"name": "service_impl", "repo": "code", "language": "python", "globs": ["src/shop/services/*/**"],
                 "block_regex": block, "has_api_dir": True, "may_import_kinds": ["domain", "service_api"]},
                {"name": "app", "repo": "code", "language": "python", "globs": ["src/shop/app/**"], "can_wire_impl": True,
                 "may_import_kinds": ["*"]},
            ],
        }

    def _deps(self) -> list[tuple[str, str]]:
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertIn(rc, (0, 1), msg=err)
        return [(v["rule"], v["file"]) for v in data["violations"]]

    def _edges(self) -> dict[str, list[str]]:
        rc, data, err = run_cli(self.config_path, "blocks")
        self.assertEqual(rc, 0, msg=err)
        return {b["block"]: b["imports"] for b in data["blocks"]}

    def test_absolute_relative_and_listed_imports_give_the_block_edges(self) -> None:
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges(), {
            "app": ["services/billing", "services/catalog"],
            "domain": [],
            "services/billing": ["domain"],
            "services/catalog": ["domain", "services/billing"],
        })

    def test_an_import_of_another_blocks_private_module_fails_api_boundary_in_every_form(self) -> None:
        forms = {
            "from shop.services.billing._stripe import charge\n": "shop.services.billing._stripe.charge",
            "from shop.services.billing import _stripe\n": "shop.services.billing._stripe",
            "import shop.services.billing._stripe\n": "shop.services.billing._stripe",
            "from ..billing import _stripe\n": "..billing._stripe",
            "from ..billing._stripe import (\n    charge,  # the card\n    refund as give_back,\n)\n": "..billing._stripe.charge",
        }
        for text, raw in forms.items():
            with self.subTest(text=text):
                write(self.code / "src/shop/services/catalog/_db.py", text)
                rc, data, err = run_cli(self.config_path, "deps")
                self.assertEqual(rc, 1, msg=err)
                found = [(v["rule"], v["file"], v["detail"]) for v in data["violations"]]
                self.assertEqual({(rule, file) for rule, file, _ in found}, {("api-boundary", "src/shop/services/catalog/_db.py")})
                self.assertIn(f"'{raw}'", found[0][2])

    def test_a_name_taken_from_a_package_is_its_api_file(self) -> None:
        # Billing is no module: the import names the package, whose __init__.py is the API
        write(self.code / "src/shop/services/catalog/_db.py", "from shop.services.billing import Billing, Missing\nfrom .. import billing\n")
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["services/catalog"], ["services/billing"])

    def test_an_api_file_that_imports_its_own_private_module_is_a_finding(self) -> None:
        write(self.code / "src/shop/services/billing/__init__.py", "from ._stripe import charge\n")
        self.assertEqual(self._deps(), [("api-imports-impl", "src/shop/services/billing/__init__.py")])

    def test_an_import_inside_a_function_or_under_a_condition_counts(self) -> None:
        write(
            self.code / "src/shop/domain/pricing.py",
            "from __future__ import annotations\nfrom typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
            "    from shop.services.billing import Billing\n\n\ndef total(prices):\n    import os.path\n    return sum(prices)\n",
        )
        self.assertEqual(self._deps(), [
            ("impure-import", "src/shop/domain/pricing.py"),
            ("direction", "src/shop/domain/pricing.py"),
            ("cycle", "domain -> services/billing -> domain"),  # an import under TYPE_CHECKING closes a cycle like any other
        ])

    def test_a_relative_import_above_the_repo_root_and_a_foreign_package_resolve_to_nothing(self) -> None:
        write(self.code / "src/shop/domain/pricing.py", "from ..... import nothing\nimport requests, json as j\nfrom . import pricing\n")
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["domain"], [])

    def test_an_import_that_no_module_answers_is_no_finding_also_beside_a_package_json_of_its_name(self) -> None:
        write(self.code / "package.json", '{"name": "shop"}')
        write(self.code / "src/shop/domain/pricing.py", "import shop.generated.client\nfrom shop.missing import x\nfrom .gone import y\n")
        self.assertEqual(self._deps(), [])

    def test_the_first_module_root_that_holds_the_module_wins(self) -> None:
        cfg = self._py_config()
        cfg["languages"]["python"]["module_roots"] = ["lib", "src"]
        cfg["kinds"].append({"name": "lib", "repo": "code", "language": "python", "globs": ["lib/**"], "may_import_kinds": []})
        cfg["kinds"][0]["may_import_kinds"] = ["domain", "lib"]
        self._write_config(cfg)
        write(self.code / "lib/money/__init__.py", "")
        write(self.code / "lib/money/rounding.py", "def half_up(x):\n    return x\n")
        write(self.code / "src/shop/domain/pricing.py", "from money.rounding import half_up\nfrom shop.domain import pricing\n")
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["domain"], ["lib"])

    def test_a_module_of_no_kind_is_not_taken_for_its_package(self) -> None:
        # scripts/tool.py is listed (its language) and covered by no kind: an import of it is no import of the package above
        cfg = self._py_config()
        cfg["kinds"][1]["globs"] = ["src/shop/services/*/__init__.py"]
        cfg["kinds"][2]["globs"] = ["src/shop/services/*/_*.py"]
        self._write_config(cfg)
        write(self.code / "src/shop/services/billing/tool.py", "x = 1\n")
        write(self.code / "src/shop/services/catalog/_db.py", "from shop.services.billing.tool import x\n")
        self.assertEqual(self._deps(), [])
        self.assertEqual(self._edges()["services/catalog"], [])

    def test_a_language_whose_imports_all_stay_unresolved_is_a_finding(self) -> None:
        cfg = self._py_config()
        cfg["languages"]["python"]["module_roots"] = ["lib"]  # the code is under src: no absolute import finds its file
        self._write_config(cfg)
        for name in ("billing/_stripe.py", "catalog/_db.py"):
            write(self.code / "src/shop/services" / name, "from shop.domain.pricing import total\n")
        rc, data, err = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1, msg=err)
        self.assertEqual(
            [(v["rule"], v["file"], v["key"]) for v in data["violations"]],
            [("nothing-resolved", "language python", "deps|nothing-resolved|language python|no import names a file of the project")],
        )
        self.assertIn("6 imports in 8 files of 4 blocks", data["violations"][0]["detail"])
        self.assertIn("resolver 'module'", data["violations"][0]["detail"])

    def test_a_handful_of_files_or_a_single_block_with_no_own_import_is_no_finding(self) -> None:
        cfg = self._py_config()
        cfg["languages"]["python"]["module_roots"] = ["lib"]
        self._write_config(cfg)
        for name in ("billing/_stripe.py", "catalog/_db.py"):
            write(self.code / "src/shop/services" / name, "from shop.domain.pricing import total\n")
        for rel in list(self.CLEAN_FILES)[:6]:  # four covered files are left, in three blocks
            (self.code / rel).unlink()
        self.assertEqual(self._deps(), [])
        one_block = self._py_config()
        one_block["languages"]["python"]["module_roots"] = ["lib"]
        one_block["kinds"] = [{"name": "all", "repo": "code", "language": "python", "globs": ["src/**"], "may_import_kinds": []}]
        self._write_config(one_block)
        for rel, text in self.CLEAN_FILES.items():
            write(self.code / rel, text)
        self.assertEqual(self._deps(), [])

    def test_the_blocks_report_lists_each_file_with_its_kind_block_and_marks(self) -> None:
        write(self.code / "tools/run.py", "import shop\n")
        rc, data, err = run_cli(self.config_path, "blocks")
        self.assertEqual(rc, 0, msg=err)
        files = {f["path"]: f for f in data["files"]}
        self.assertEqual(len(files), len(self.CLEAN_FILES) + 1)
        common = {"repo": "code", "language": "python"}
        self.assertEqual(files["src/shop/services/billing/__init__.py"], {
            "path": "src/shop/services/billing/__init__.py", **common, "kind": "service_api", "block": "services/billing",
            "api": True, "wires": False})
        self.assertEqual(files["src/shop/app/wiring.py"], {
            "path": "src/shop/app/wiring.py", **common, "kind": "app", "block": "app", "api": False, "wires": True})
        self.assertEqual(files["tools/run.py"], {
            "path": "tools/run.py", **common, "kind": None, "block": None, "api": False, "wires": False})
        self.assertEqual(data["uncovered"], 3)  # tools/run.py and the __init__.py of shop and of shop.services


class NestedRepoTests(unittest.TestCase):
    """A clone or a worktree that lies inside a repo is not that repo's code: the run dir of an architecture review holds a
    clone, and agents keep worktrees under the repo. A submodule is part of the project."""

    def _tree(self, root: Path) -> None:
        write(root / "code/src/a.txt", "")
        write(root / "code/.arch-review/run/code/.git/HEAD", "ref: refs/heads/main\n")
        write(root / "code/.arch-review/run/code/src/a.txt", "")
        write(root / "code/.arch-review/run/code/odd/b.txt", "")
        write(root / "code/.claude/worktrees/w/.git", "gitdir: /somewhere/.git/worktrees/w\n")
        write(root / "code/.claude/worktrees/w/odd/c.txt", "")
        write(root / "code/vendor/lib/.git", "gitdir: ../../.git/modules/vendor/lib\n")
        write(root / "code/vendor/lib/d.txt", "")

    def test_a_walk_leaves_out_the_git_dir_a_clone_and_a_worktree_and_keeps_a_submodule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._tree(Path(tmp))
            code = Path(tmp) / "code"
            write(code / ".git/HEAD", "ref: refs/heads/main\n")
            self.assertEqual(sorted(own_dirs(code, os.listdir(code))), [".arch-review", ".claude", "src", "vendor"])
            self.assertEqual(own_dirs(code / ".arch-review/run", ["code"]), [])
            self.assertEqual(own_dirs(code / ".claude/worktrees", ["w"]), [])
            self.assertEqual(own_dirs(code / "vendor", ["lib"]), ["lib"])

    def test_the_check_lists_no_file_of_a_clone_or_worktree_inside_the_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._tree(root)
            config = {
                "config_version": 1,
                "repos": {"code": "code"},
                "languages": {"text": {"extensions": [".txt"], "resolver": "path"}},
                "kinds": [{"name": "core", "repo": "code", "language": "text", "globs": ["src/**"]}],
            }
            write(root / "arch-check.json", json.dumps(config))
            rc, data, err = run_cli(root / "arch-check.json", "cover")
            self.assertEqual((rc, [v["file"] for v in data["violations"]]), (1, ["vendor/lib/d.txt"]), msg=err)
            _, data, _ = run_cli(root / "arch-check.json", "blocks")
            self.assertEqual([entry["path"] for entry in data["files"]], ["src/a.txt", "vendor/lib/d.txt"])


class GitIgnoredFilesTests(unittest.TestCase):
    """What git ignores is no part of the repo: no mode reads it. Without git every file counts."""

    BAD = "import java.io.File\n"
    KINDS = (("core", ["^java\\.io\\."]), ("app", []))

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.code = self.root / "code"
        write(self.code / "src/core/a.kt", "import java.util.List\n")
        write(self.code / "src/app/b.kt", "")
        self._write_config()

    def _write_config(self, **more: object) -> None:
        write(self.root / "arch-check.json", json.dumps({
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {"kotlin": {"extensions": [".kt"], "resolver": "package", "import_regexes": ["^import\\s+([\\w.*]+)"]}},
            "kinds": [
                {"name": name, "repo": "code", "language": "kotlin", "globs": [f"src/{name}/**"], "forbidden_imports": banned}
                for name, banned in self.KINDS
            ],
            **more,
        }))

    def _git(self, *args: str, repo: Path | None = None) -> None:
        subprocess.run(["git", "-C", str(repo or self.code), *args], check=True, capture_output=True, env=ENV)

    def _init(self, ignore: str, repo: Path | None = None) -> None:
        repo = repo or self.code
        write(repo / ".gitignore", ignore)
        self._git("init", "-q", "-b", "main", repo=repo)
        self._git("add", "-A", repo=repo)
        self._git("commit", "-q", "-m", "base", repo=repo)

    def _found(self, env: dict[str, str] | None = None) -> set[tuple[str, str]]:
        """(rule, file) of each finding of mode all."""
        _, data, err = run_cli(self.root / "arch-check.json", "all", env=env)
        self.assertIsInstance(data, dict, msg=err)
        return {(v["rule"], v["file"]) for v in data["violations"]}

    def _listed(self) -> list[str]:
        return [entry["path"] for entry in run_cli(self.root / "arch-check.json", "blocks")[1]["files"]]

    def _write_output(self) -> None:
        write(self.code / "src/core/tmp/out.kt", self.BAD)  # of a kind, with a forbidden import
        write(self.code / "tmp/odd.kt", "")  # of no kind

    IN_OUTPUT = {("forbidden-import", "src/core/tmp/out.kt"), ("uncovered-file", "tmp/odd.kt")}

    def test_an_ignored_file_gives_no_finding_in_any_mode(self) -> None:
        self._init("tmp/\n*.gen.kt\n")
        self._write_output()
        write(self.code / "src/core/x.gen.kt", self.BAD)
        write(self.code / "new/tmp/odd.kt", "")  # an ignored dir in an untracked one
        self.assertEqual(self._found(), set())
        self.assertEqual(self._listed(), ["src/app/b.kt", "src/core/a.kt"])
        for mode in ("deps", "cover", "gate"):
            rc, out, err = run_cli(self.root / "arch-check.json", mode, as_json=False)
            self.assertEqual(rc, 0, msg=f"{mode}: {out}{err}")
        _, refs, err = run_cli(self.root / "arch-check.json", "refs", extra=("code/src/app/b.kt",), cwd=self.root)
        self.assertEqual(refs["files"][0]["imported_by"], [], msg=err)

    def test_an_untracked_file_that_is_not_ignored_is_checked(self) -> None:
        self._init("tmp/\n")
        write(self.code / "src/core/new.kt", self.BAD)
        write(self.code / "new/odd é.kt", "")
        self.assertEqual(self._found(), {("forbidden-import", "src/core/new.kt"), ("uncovered-file", "new/odd é.kt")})

    def test_a_tracked_file_is_checked_though_a_line_ignores_it(self) -> None:
        self._write_output()
        self._init("")
        write(self.code / ".gitignore", "tmp/\n")
        write(self.code / "src/core/tmp/more.kt", self.BAD)  # not tracked, beside a tracked one
        self.assertEqual(self._found(), self.IN_OUTPUT)

    def test_a_tree_that_is_no_git_repo_is_read_whole(self) -> None:
        write(self.code / ".gitignore", "tmp/\n")
        self._write_output()
        self.assertEqual(self._found(), self.IN_OUTPUT)

    def test_without_git_on_the_path_the_tree_is_read_whole(self) -> None:
        self._init("tmp/\n")
        self._write_output()
        (self.root / "bin").mkdir()
        self.assertEqual(self._found(env={"PATH": str(self.root / "bin")}), self.IN_OUTPUT)

    def test_the_repo_dir_may_lie_below_the_git_root(self) -> None:
        self._init("tmp/\n", repo=self.root)
        self._write_output()
        self.assertEqual(self._found(), set())

    def test_a_repo_dir_that_an_outer_repo_ignores_is_read_whole(self) -> None:
        # The config names it, and an empty list would pass every check
        self._init("/code/\n", repo=self.root)
        self._write_output()
        self.assertEqual(self._found(), self.IN_OUTPUT)

    def test_the_git_dir_of_a_calling_hook_does_not_stand_in_for_the_repo(self) -> None:
        self._init("tmp/\n")
        self._write_output()
        self._init("", repo=self.root / "other")
        self.assertEqual(self._found(env={"GIT_DIR": str(self.root / "other/.git")}), set())

    def test_a_submodule_is_read_by_its_own_ignore_rules(self) -> None:
        write(self.root / "lib/d.kt", "")
        self._init("out/\n", repo=self.root / "lib")
        self._init("tmp/\n")
        self._git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(self.root / "lib"), "vendor/lib")
        write(self.code / "vendor/lib/out/e.kt", "")
        self.assertEqual(self._found(), {("uncovered-file", "vendor/lib/d.kt")})

    def test_cards_and_watched_docs_are_listed_by_the_same_rule(self) -> None:
        self._write_config(cards={
            "repo": "code", "code_repo": "code", "card_globs": ["**/cards/*.md"], "watched_globs": ["**/system.md"],
        })
        card = "---\npaths:\n  - \"tmp/**\"\n---\n"
        write(self.code / "docs/cards/c.md", card)
        self._init("tmp/\n")
        write(self.code / "tmp/cards/d.md", card)
        write(self.code / "tmp/system.md", "---\nchecked: 0000000\nwatch: src/**\n---\n")
        # The card's glob matches ignored files only; the ignored card and the ignored doc are not read
        self.assertEqual(self._found(), {("empty-card", "docs/cards/c.md")})
        self.assertEqual(run_cli(self.root / "arch-check.json", "stale", as_json=False)[1].strip(), "OK (stale)")

    def test_an_import_of_an_ignored_file_that_is_there_is_no_unresolved_import(self) -> None:
        write(self.root / "arch-check.json", json.dumps({
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {"ts": {"extensions": [".ts"], "resolver": "path", "aliases": {"@/": "src/"}, "import_regexes": ["from '([^']+)'"]}},
            "kinds": [{"name": "core", "repo": "code", "language": "ts", "globs": ["src/**"]}],
        }))
        write(self.code / "src/a.ts", "import { g } from '@/gen/g';\nimport { h } from '@/gen/h';\n")
        self._init("gen/\n")
        write(self.code / "src/gen/g.ts", "")
        _, data, err = run_cli(self.root / "arch-check.json", "deps")
        self.assertEqual([(v["rule"], "@/gen/h" in v["detail"]) for v in data["violations"]], [("unresolved-import", True)], msg=err)


class ShippedProfileTests(unittest.TestCase):
    """Each shipped language entry, its placeholders filled in, resolves imports and forbids its impure ones in pure kinds."""

    PLACEHOLDERS = {"<root package>": "example.app", "<source root>": "src", "<own top dirs>": "core|features",
                    "<alias prefix>": "@/", "<alias dir>": "src/"}
    # Per language: the file extension, the three files of the fixture, and what an impure and a pure import may name
    LANGUAGES = {
        "kotlin": {
            "ext": "kt",
            "alpha": "package example.app.features.alpha.api\nimport example.app.features.beta.api.Beta\nclass Alpha\n",
            "beta": "package example.app.features.beta.api\nclass Beta\n",
            "core": "package example.app.core\nimport example.app.features.alpha.api.Alpha\nclass Core\n",
            "import": "import {}\n",
            "impure": ["java.io.File", "kotlin.io.path.Path", "kotlinx.io.Source", "java.time.Clock", "java.time.InstantSource", "kotlin.time.Clock", "kotlin.time.TimeSource",
                       "kotlin.time.measureTime", "kotlin.system.measureTimeMillis", "kotlinx.datetime.Clock", "kotlin.random.Random",
                       "java.util.concurrent.Executors", "kotlinx.coroutines.delay", "android.util.Log", "org.slf4j.Logger"],
            "pure": ["kotlin.collections.ArrayList", "kotlin.time.Duration", "kotlin.io.encoding.Base64", "kotlinx.datetime.LocalDate", "java.time.Instant", "java.time.LocalDate", "java.util.Locale"],
        },
        "cpp": {
            "ext": "h",
            "alpha": '#include "features/beta/api/beta.h"\n',
            "beta": "#pragma once\n",
            "core": '#include "features/alpha/api/alpha.h"\n',
            "import": "#include {}\n",
            "impure": ["<chrono>", "<ctime>", "<time.h>", "<random>", "<thread>", "<mutex>", "<shared_mutex>", "<semaphore>", "<fstream>", "<cstdio>",
                       "<stdio.h>", "<print>", "<fcntl.h>", "<sys/stat.h>"],
            "pure": ["<vector>", "<string>", "<cmath>", "<optional>", "<sstream>"],
        },
        "typescript": {
            "ext": "ts",
            "alpha": "import { beta } from '@/features/beta/api/beta';\nexport const alpha = beta;\n",
            "beta": "export const beta = 1;\n",
            "core": "import { alpha } from '@/features/alpha/api/alpha';\nexport const core = alpha;\n",
            "import": "import * as it from '{}';\n",
            "impure": ["node:fs", "fs", "fs/promises", "node:timers/promises", "timers/promises", "http2", "dns", "node:test", "node:crypto", "worker_threads"],
            "pure": ["node:path", "path", "node:url", "node:assert/strict", "node:util", "os-locale"],
        },
        "python": {
            "ext": "py",
            "alpha": "from features.beta.api.beta import Beta\n\n\nclass Alpha:\n    beta: Beta\n",
            "beta": "class Beta:\n    pass\n",
            "core": "from features.alpha.api.alpha import Alpha\n\n\nclass Core:\n    alpha: Alpha\n",
            "import": "import {}\n",
            "impure": ["os", "os.path", "sys", "io", "io.TextIOWrapper", "pathlib", "pathlib.Path", "shutil", "tempfile", "subprocess", "socket", "sqlite3",
                       "urllib.request", "http.client", "asyncio", "threading", "multiprocessing", "concurrent.futures", "queue", "time", "random",
                       "secrets", "logging", "logging.handlers", "importlib", "importlib.resources"],
            "pure": ["dataclasses", "typing", "collections.abc", "math", "datetime", "decimal", "enum", "functools", "itertools", "re", "json", "uuid",
                     "urllib.parse", "posixpath", "http", "http.HTTPStatus", "io.StringIO", "io.BytesIO", "pathlib.PurePosixPath", "timeit_helpers", "oslo", "iox"],
        },
    }

    # Per language and message of a shipped pattern: the mode that runs it (text: structure, lint: convention),
    # the fixture dirs where it applies, lines it must report there, and similar lines it must not
    PATTERN_LINES = {
        "kotlin": {
            "a mutable type in an API: expose the read-only type (List, StateFlow)": (
                "lint", "api",
                ["    val names: MutableList<String>", "fun all(): Map<String, MutableSet<Int>>", "typealias Fill = (Int) -> MutableList<Int>"],
                ["    val names: List<String>", "    private val names: MutableList<String> = mutableListOf()",
                 "    val state: StateFlow<Int> = MutableStateFlow(0)", " * Never returns a view of: MutableList<String>",
                 "import kotlinx.coroutines.flow.MutableStateFlow"],
            ),
            "a nullable type: make absence a case of a sealed type": (
                "lint", "api pure",
                ["    fun find(id: Id): Item?", "data class Pick(val item: Item?, val at: Int)", "    val onHit: (() -> Unit)? = null",
                 "    val items: List<Item?>", "    fun first(): List<Item>? {", "    val last: Item? // the newest"],
                ["    val size = item?.size ?: 0", "    val item = other as? Item ?: Item.None", "    // is it (really) an Item?",
                 " * Is there an Item?", '    val text = "Really?"', "    override fun equals(other: Any?): Boolean = other is Item"],
            ),
            "a typealias in an API hides the block it points to: use the type itself": (
                "text", "api",
                ["typealias Sound = Clip", "public typealias Sound = Clip"],
                ["private typealias Sound = Clip", "// typealias Sound = Clip", "val typealiasName = 1"],
            ),
            "an own name written in full hides the dependency from the structure check: import it": (
                "text", "api pure app",
                ["    val beta = example.app.features.beta.api.Beta()", "class Alpha(val beta: example.app.features.beta.api.Beta)"],
                ["package example.app.features.alpha.api", "import example.app.features.beta.api.Beta", " * See [example.app.features.beta.api.Beta]",
                 '    val action = "example.app.features.OPEN"', "    val other = org.example.app.features.Beta()"],
            ),
            "a text literal shown to the user: take it from a string resource": (
                "lint", "app",
                ['    Text("Play")', '    Text(text = "Play")', '    Icon(icon, contentDescription = "3 items")', '    title = "$count items",'],
                ["    Text(stringResource(Res.string.play))", '    Text("$count")', '    Text("${state.count} / 9")', '    text = "",',
                 '    val row = Item.Text("Play")', '    val tag = "Play"'],
            ),
        },
        "cpp": {
            "a null pointer: say absence with std::optional or a named case": (
                "lint", "api pure",
                ["  const Clip* clip = nullptr;", "  if (clip == NULL) return;"],
                ["  std::optional<Clip> clip;", "  bool operator==(std::nullptr_t) const;", "  int size = 0;  // never nullptr", " * Returns NULL on error"],
            ),
            "a raw pointer in an API: take a reference, a value or gsl::not_null": (
                "lint", "api",
                ["  void play(const Clip* clip, int pad);", "  void play(const Clip *clip);", "Clip* find(int id);", "  void fill(float*, int count);"],
                ["  void play(const Clip& clip);", "  void play(gsl::not_null<Clip*> clip);", "  return width * height;", "  Clip clip() const { return *clip_; }",
                 " * The Clip* of the caller", "  int area = width*height;"],
            ),
            "a mutable static is hidden state: keep it in the object that owns it": (
                "lint", "api pure app",
                ["  static int count = 0;", "  static std::vector<int> cache;", "    static Player player{1};", "  inline static int count = 0;"],
                ["  static const int kCount = 3;", "  static constexpr int kCount = 3;", "  static Player create(int rate);", "  static_assert(kCount == 3);",
                 "  static bool valid(int id) {", "  // static int count = 0;"],
            ),
            "a feature behind #if: let the wiring pick the implementation": (
                "text", "api pure app",
                ["#if FEATURE_ECHO", "#ifdef ECHO_ENABLED", "#elif defined(USE_ECHO)", "#  ifndef DISABLE_ECHO"],
                ["#if defined(__aarch64__)", "#ifdef NDEBUG", "#ifndef FEATURE_FLAGS_H_", "#if defined(HOUSE_RULES)", "#endif  // FEATURE_ECHO"],
            ),
            "an own header in angle brackets is not checked: include it in quotes": (
                "text", "api pure app",
                ["#include <features/beta/api/beta.h>", "#include <core/core.h>"],
                ['#include "features/beta/api/beta.h"', "#include <vector>", "#include <vendor/core/core.h>"],
            ),
            "the structure check does not see this include: write `#include`, a space, then the path in quotes or brackets": (
                "text", "api pure app",
                ['#include"core/core.h"', '#  include "core/core.h"', "#include CORE_HEADER", "#include \\"],
                ['#include "core/core.h"', "#include <vector>", "  #include <vector>", "#pragma once"],
            ),
            "a virtual function outside an API: call the type or function directly, or make it a port in api/": (
                "text", "app",
                ["  virtual void play() = 0;", "  virtual ~Player() = default;"],
                ["  void play() override;", "class Player : public virtual Base {", "  // virtual void play() = 0;"],
            ),
        },
        "typescript": {
            "the structure check does not see this dynamic import: its first argument must be one quoted path": (
                "text", "api pure app",
                ["const page = await import(name);", "const page = await import(`./pages/${name}`);", "import(/* chunk */ './page');",
                 "const page = await import('./pages/' + name);"],
                ["const page = await import('./page');", "const data = await import('./data.json', { with: { type: 'json' } });", "const page = await import(", "  import(file: File): Promise<void>;", "  async import(file: File) {",
                 "store.import(file);", "// import(name)", " * Use import(name)", "import { a } from './a';"],
            ),
        },
        "python": {
            "the structure check does not see this dynamic import: import the module by a statement": (
                "text", "api pure app",
                ["    module = importlib.import_module(name)", 'plugin = import_module(f"plugins.{name}")', "    plugin = __import__(name)"],
                ["# module = importlib.import_module(name)", "from importlib import import_module", "    limit = 3  # never import_module(name)",
                 "def import_module_later(name: str) -> None:", "    reimport_module(name)"],
            ),
            "pure code reads the clock or makes a random id: take the value as a parameter": (
                "text", "pure",
                ["    stamp = datetime.now()", "    stamp = datetime.datetime.utcnow()", "    today = date.today()", "    key = uuid.uuid4()",
                 "    key = str(uuid4())"],
                ["    stamp = clock.now()", "# stamp = datetime.now()", "    key = uuid.uuid5(NAMESPACE, name)", "def today(now: datetime) -> date:",
                 "    day = update.today()", "    stamp = now  # not datetime.now()"],
            ),
            "pure code opens a file, prints or reads input: do it at an end and pass the value in": (
                "text", "pure",
                ["    text = open(path).read()", "    with open(path) as file:", "    print(total)", '    name = input("Name: ")'],
                ["    self.open(path)", "def open(self, path: str) -> None:", "    reopen(path)", "# print(total)", "    blueprint(total)",
                 "    total = 1  # print(total)", "    printer.print(total)"],
            ),
            "a nullable type: make absence a named case of a union": (
                "lint", "api pure",
                ["    def find(self, key: Key) -> Item | None: ...", "    item: Optional[Item]", "    item: None | Item", "    last: typing.Optional[Item] = NO_ITEM",
                 "def first(items: Sequence[Item]) -> Item|None:"],
                ["    def close(self) -> None: ...", "    if item is None:", "    return None", "# item: Item | None", "    flags = READ | WRITE",
                 "    item: Item = NO_ITEM  # never Item | None", "    none_or_more = NoneType"],
            ),
        },
    }

    def _shipped(self, name: str, file: str) -> str:
        text = (DEFAULT_PROFILES_DIR / name / file).read_text(encoding="utf-8")
        for placeholder, value in self.PLACEHOLDERS.items():
            text = text.replace(placeholder, value)
        return text

    def _kind_patterns(self, name: str) -> list[dict]:
        """The patterns that the profile's layout.md hands to single kinds."""
        _, heading, section = self._shipped(name, "layout.md").partition("## Patterns a project adds per kind\n")
        return json.loads(section.split("```json\n", 1)[1].split("```", 1)[0]) if heading else []

    def _project(self, root: Path, name: str, core_pure: bool) -> Path:
        """Writes a config with the language entry of the shipped profile and returns its path."""
        config = {
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {name: json.loads(self._shipped(name, "language.json"))},
            "kinds": [
                {
                    "name": "feature_api", "repo": "code", "language": name, "globs": ["src/features/*/api/**"],
                    "block_regex": r"src/features/(?P<block>[^/]+)/", "has_api_dir": True, "is_api": True,
                    "may_import_kinds": ["feature_api"],
                },
                {
                    "name": "core", "repo": "code", "language": name, "globs": ["src/core/**"],
                    "may_import_kinds": [], "pure": core_pure,
                },
                {
                    "name": "app", "repo": "code", "language": name, "globs": ["src/app/**"],
                    "forbidden_patterns": self._kind_patterns(name),
                },
            ],
        }
        config_path = root / "arch-check.json"
        write(config_path, json.dumps(config, indent=2))
        return config_path

    def test_a_two_block_fixture_passes_and_a_direction_break_fails(self) -> None:
        for name, case in self.LANGUAGES.items():
            with self.subTest(language=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                config_path = self._project(root, name, core_pure=False)
                write(root / f"code/src/features/alpha/api/alpha.{case['ext']}", case["alpha"])
                write(root / f"code/src/features/beta/api/beta.{case['ext']}", case["beta"])
                rc, data, err = run_cli(config_path, "deps")
                self.assertEqual((rc, data["violations"]), (0, []), msg=err)
                write(root / f"code/src/core/core.{case['ext']}", case["core"])
                rc, data, err = run_cli(config_path, "deps")
                self.assertEqual(
                    (rc, [(v["rule"], v["file"]) for v in data["violations"]]),
                    (1, [("direction", f"src/core/core.{case['ext']}")]),
                    msg=err,
                )

    # The greenfield tree of profiles/python/layout.md: path -> text
    PYTHON_TREE = {
        "src/shop/__init__.py": "",
        "src/shop/app/__init__.py": "",
        "src/shop/app/config/__init__.py": "",
        "src/shop/app/config/tunables.py": "from shop.services.clock.api import ClockConfig\n\nCLOCK = ClockConfig(0)\n",
        "src/shop/app/wiring.py": "from shop.app.config import tunables\nfrom shop.services.clock.impl.clock import create_clock\n\nclock = create_clock(tunables.CLOCK)\n",
        "src/shop/domain/__init__.py": "",
        "src/shop/domain/pricing/__init__.py": "from shop.domain.pricing.price import is_due\n\n__all__ = [\"is_due\"]\n",
        "src/shop/domain/pricing/price.py": "from datetime import datetime\n\n\ndef is_due(due: datetime, now: datetime) -> bool:\n    return now >= due\n",
        "src/shop/services/__init__.py": "",
        "src/shop/services/clock/__init__.py": "",
        "src/shop/services/clock/api/__init__.py": "from .types import Clock, ClockConfig\n\n__all__ = [\"Clock\", \"ClockConfig\"]\n",
        "src/shop/services/clock/api/types.py": "from typing import Protocol\n\n\nclass ClockConfig:\n    pass\n\n\nclass Clock(Protocol):\n    pass\n",
        "src/shop/services/clock/impl/__init__.py": "",
        "src/shop/services/clock/impl/clock.py": "from datetime import datetime\n\nfrom shop.services.clock.api import Clock, ClockConfig\n\n\ndef create_clock(config: ClockConfig) -> Clock:\n    return datetime.now()\n",
        "tests/conftest.py": "from shop.app import wiring\n",
        "tests/domain/pricing/test_price.py": "from shop.domain.pricing import is_due\n",
        "tests/services/clock/api/fake/fake_clock.py": "from shop.services.clock.api import Clock\n",
        "tests/services/clock/api/clock_contract.py": "from shop.services.clock.api import Clock\n",
        "tests/services/clock/api/test_fake_clock.py": "from tests.services.clock.api.clock_contract import clock_contract\nfrom tests.services.clock.api.fake.fake_clock import fake_clock\n",
        "tests/services/clock/impl/test_clock.py": "import time\n\nfrom shop.services.clock.impl.clock import create_clock\nfrom tests.services.clock.api.clock_contract import clock_contract\n",
    }

    def _layout_project(self, root: Path, name: str, tree: dict[str, str], first: tuple[dict, ...] = (), **language: object) -> Path:
        """The shipped config template with the kinds of the profile's layout.md (package `shop`, root path `example/app`), and `tree`
        under `root`. `first`: kinds that go before all others; `language`: keys of the language entry with their value here."""
        layout = self._shipped(name, "layout.md").replace("<package>", "shop").replace("<root path>", "example/app")
        values = {kind["name"]: kind for kind in json.loads(layout.split("```json\n", 1)[1].split("```", 1)[0])}
        config = json.loads((SCRIPT.parent.parent / "templates" / "arch-check.json").read_text(encoding="utf-8"))
        kinds = [*first, *([values.pop("package")] if "package" in values else [])]
        for kind in config["kinds"]:
            role, _, part = kind["name"].partition("_")
            # state_* and effect_* are as service_*, with the dir `state` or `effects`
            source = json.dumps(values["domain" if role == "domain" else f"service_{part}"])
            own_dir = {"state": "state", "effect": "effects"}.get(role, "services")
            kinds.append({**kind, "language": name, **json.loads(source.replace("services", own_dir)), "name": kind["name"]})
        kinds += [kind for own, kind in values.items() if own not in ("domain", "service_api", "service_impl")]
        entry = {**json.loads(self._shipped(name, "language.json")), **language}
        exemption = json.loads(re.search(r'exemption `(\{[^`]*"reason": "test code"[^`]*\})`', layout).group(1))
        config_path = root / "arch-check.json"
        write(config_path, json.dumps({"config_version": 1, "repos": {"code": "."}, "languages": {name: entry}, "kinds": kinds,
                                       "exemptions": [exemption]}))
        for rel, text in tree.items():
            write(root / rel, text)
        return config_path

    def _python_layout_project(self, root: Path, first: tuple[dict, ...] = ()) -> Path:
        return self._layout_project(root, "python", self.PYTHON_TREE, first, module_roots=["src", ""])

    # Per language: the outward ends of its layout beside one service and its wiring (path -> text, no finding), the keys of the
    # language entry that layout.md sets, the edges of the ends, and a file per end whose import breaks a boundary
    ENDS = {
        "python": {
            "language": {"module_roots": ["src", ""]},
            "tree": {
                "src/shop/services/clock/api/__init__.py": "class Clock:\n    pass\n",
                "src/shop/services/clock/impl/clock.py": "from shop.services.clock.api import Clock\n",
                "src/shop/state/cart/api/__init__.py": "class Cart:\n    pass\n",
                "src/shop/ui/__init__.py": "",
                "src/shop/ui/cart/page.py": "from shop.state.cart.api import Cart\n",
                "src/shop/http/__init__.py": "",
                "src/shop/http/routes.py": "from shop.services.clock.api import Clock\n",
                "src/shop/cli/show.py": "from shop.state.cart.api import Cart\n",
                "src/shop/app/wiring.py": "from shop.http.routes import routes\nfrom shop.services.clock.impl.clock import create_clock\nfrom shop.ui.cart.page import page\n",
            },
            "edges": {"http": ["services/clock"], "cli": ["state/cart"], "ui/cart": ["state/cart"], "app": ["http", "services/clock", "ui/cart"]},
            "breaks": {
                "src/shop/http/late.py": "from shop.services.clock.impl.clock import create_clock\n",
                "src/shop/consumers/late.py": "from shop.app.wiring import clock\n",
                "src/shop/ui/cart/late.py": "from shop.services.clock.impl.clock import create_clock\n",
                "src/shop/domain/pricing/late.py": "from shop.http.routes import routes\n",
            },
            "found": [("api-boundary", "src/shop/http/late.py"), ("api-boundary", "src/shop/ui/cart/late.py"),
                      ("direction", "src/shop/consumers/late.py"), ("direction", "src/shop/domain/pricing/late.py")],
        },
        "typescript": {
            "language": {},
            "tree": {
                "src/services/clock/api/index.ts": "export type Clock = { readonly now: () => number };\n",
                "src/services/clock/impl/clock.ts": "import type { Clock } from '../api';\n",
                "src/state/cart/api/index.ts": "export type Cart = { readonly items: number };\n",
                "src/ui/cart/CartView.tsx": "import type { Cart } from '@/state/cart/api';\n",
                "src/http/routes.ts": "import type { Clock } from '@/services/clock/api';\n",
                "src/cli/show.ts": "import type { Cart } from '@/state/cart/api';\n",
                "src/app/wiring.ts": "import { createClock } from '@/services/clock/impl/clock';\nimport { routes } from '../http/routes';\nimport { CartView } from '@/ui/cart/CartView';\n",
                "src/index.ts": "export type { Clock } from './services/clock/api';\nexport { createShop } from './app/wiring';\n",
            },
            "edges": {"http": ["services/clock"], "cli": ["state/cart"], "ui/cart": ["state/cart"], "public": ["app", "services/clock"],
                      "app": ["http", "services/clock", "ui/cart"]},
            "breaks": {
                "src/http/late.ts": "import { createClock } from '@/services/clock/impl/clock';\n",
                "src/consumers/late.ts": "import { createShop } from '@/app/wiring';\n",
                "src/ui/cart/late.ts": "import { createClock } from '@/services/clock/impl/clock';\n",
                "src/index.ts": "export { createClock } from './services/clock/impl/clock';\n",
            },
            "found": [("api-boundary", "src/http/late.ts"), ("api-boundary", "src/index.ts"), ("api-boundary", "src/ui/cart/late.ts"),
                      ("direction", "src/consumers/late.ts")],
        },
        "kotlin": {
            "language": {},
            "tree": {
                "src/main/kotlin/example/app/services/clock/api/Clock.kt": "package example.app.services.clock.api\ninterface Clock\n",
                "src/main/kotlin/example/app/services/clock/impl/DefaultClock.kt": "package example.app.services.clock.impl\nimport example.app.services.clock.api.Clock\n",
                "src/main/kotlin/example/app/state/cart/api/Cart.kt": "package example.app.state.cart.api\nclass Cart\n",
                "src/main/kotlin/example/app/ui/cart/CartScreen.kt": "package example.app.ui.cart\nimport example.app.state.cart.api.Cart\n",
                "src/main/kotlin/example/app/http/Routes.kt": "package example.app.http\nimport example.app.services.clock.api.Clock\n",
                "src/main/kotlin/example/app/cli/Show.kt": "package example.app.cli\nimport example.app.state.cart.api.Cart\n",
                "src/main/kotlin/example/app/app/Wiring.kt": "package example.app.app\nimport example.app.http.routes\nimport example.app.services.clock.impl.defaultClock\nimport example.app.ui.cart.CartScreen\n",
                "src/main/kotlin/example/app/Shop.kt": "package example.app\nimport example.app.app.wireShop\nimport example.app.services.clock.api.Clock\n",
            },
            "edges": {"http": ["services/clock"], "cli": ["state/cart"], "ui/cart": ["state/cart"], "public": ["app", "services/clock"],
                      "app": ["http", "services/clock", "ui/cart"]},
            "breaks": {
                "src/main/kotlin/example/app/http/Late.kt": "package example.app.http\nimport example.app.services.clock.impl.defaultClock\n",
                "src/main/kotlin/example/app/consumers/Late.kt": "package example.app.consumers\nimport example.app.app.wireShop\n",
                "src/main/kotlin/example/app/ui/cart/Late.kt": "package example.app.ui.cart\nimport example.app.services.clock.impl.defaultClock\n",
                "src/main/kotlin/example/app/Shop.kt": "package example.app\nimport example.app.services.clock.impl.defaultClock\n",
            },
            "found": [("api-boundary", "src/main/kotlin/example/app/Shop.kt"), ("api-boundary", "src/main/kotlin/example/app/http/Late.kt"),
                      ("api-boundary", "src/main/kotlin/example/app/ui/cart/Late.kt"), ("direction", "src/main/kotlin/example/app/consumers/Late.kt")],
        },
        "cpp": {
            "language": {"include_roots": ["src", "tests", "include"]},
            "tree": {
                "src/services/clock/api/clock.h": "#pragma once\n",
                "src/services/clock/impl/default_clock.h": '#include "services/clock/api/clock.h"\n',
                "src/state/cart/api/cart.h": "#pragma once\n",
                "src/ui/cart/cart_view.h": '#include "state/cart/api/cart.h"\n',
                "src/http/routes.h": '#include "services/clock/api/clock.h"\n',
                "src/cli/show.cpp": '#include "state/cart/api/cart.h"\n',
                "src/app/wiring.cpp": '#include "http/routes.h"\n#include "services/clock/impl/default_clock.h"\n#include "shop.h"\n#include "ui/cart/cart_view.h"\n',
                "include/shop.h": '#include "services/clock/api/clock.h"\n',
                "tests/state/cart/api/cart_test.cpp": '#include <chrono>\n#include "state/cart/api/cart.h"\n',
            },
            "edges": {"http": ["services/clock"], "cli": ["state/cart"], "ui/cart": ["state/cart"], "public": ["services/clock"],
                      "app": ["http", "public", "services/clock", "ui/cart"]},
            "breaks": {
                "src/http/late.h": '#include "services/clock/impl/default_clock.h"\n',
                "src/consumers/late.cpp": '#include "ui/cart/cart_view.h"\n',
                "src/ui/cart/late.h": '#include "services/clock/impl/default_clock.h"\n',
                "include/shop.h": '#include "services/clock/impl/default_clock.h"\n',
            },
            "found": [("api-boundary", "include/shop.h"), ("api-boundary", "src/http/late.h"), ("api-boundary", "src/ui/cart/late.h"),
                      ("direction", "src/consumers/late.cpp")],
        },
    }

    def test_the_outward_ends_of_each_layout_are_covered_and_reach_no_implementation(self) -> None:
        for name, case in self.ENDS.items():
            with self.subTest(language=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                config_path = self._layout_project(root, name, case["tree"], **case["language"])
                rc, data, err = run_cli(config_path, "all")
                self.assertEqual((rc, data["violations"] if rc != 2 else err), (0, []))
                _, data, _ = run_cli(config_path, "blocks")
                edges = {block["block"]: block["imports"] for block in data["blocks"]}
                self.assertEqual({block: edges[block] for block in case["edges"]}, case["edges"])
                for rel, text in case["breaks"].items():
                    write(root / rel, text)
                rc, data, err = run_cli(config_path, "all")
                self.assertEqual((rc, sorted((v["rule"], v["file"]) for v in data["violations"])), (1, case["found"]), msg=err)

    def test_a_python_library_exports_the_apis_and_the_wiring_through_its_package_file(self) -> None:
        public = json.loads(re.search(r'`(\{"name": "public"[^`]*\})`', self._shipped("python", "layout.md")).group(1).replace("<package>", "shop"))
        with tempfile.TemporaryDirectory() as tmp:
            config_path = self._python_layout_project(Path(tmp), first=(public,))
            entry = Path(tmp) / "src/shop/__init__.py"
            write(entry, "from .app.wiring import clock\nfrom .services.clock.api import Clock\n")
            rc, data, err = run_cli(config_path, "all")
            self.assertEqual((rc, data["violations"]), (0, []), msg=err)
            write(entry, "from .services.clock.impl.clock import create_clock\n")
            rc, data, err = run_cli(config_path, "deps")
            self.assertEqual((rc, [(v["rule"], v["file"]) for v in data["violations"]]), (1, [("api-boundary", "src/shop/__init__.py")]), msg=err)

    def test_the_python_layout_checks_clean_on_its_own_tree_with_every_edge_seen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = self._python_layout_project(Path(tmp))
            for mode in ("deps", "cover", "text", "lint"):
                with self.subTest(mode=mode):
                    rc, data, err = run_cli(config_path, mode)
                    self.assertEqual((rc, data["violations"]), (0, []), msg=err)
            _, data, _ = run_cli(config_path, "blocks")
            edges = {block["block"]: block["imports"] for block in data["blocks"]}
            self.assertEqual(edges, {"app": ["services/clock"], "domain/pricing": [], "package": [], "services/clock": []})

    def test_a_python_package_file_above_the_blocks_may_import_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = self._python_layout_project(Path(tmp))
            write(Path(tmp) / "src/shop/services/__init__.py", "from shop.services.clock.api import Clock\n")
            write(Path(tmp) / "src/shop/__init__.py", "from shop.domain.pricing import is_due\n")
            rc, data, err = run_cli(config_path, "deps")
            self.assertEqual(
                (rc, [(v["rule"], v["file"]) for v in data["violations"]]),
                (1, [("direction", "src/shop/__init__.py"), ("direction", "src/shop/services/__init__.py")]),
                msg=err,
            )

    def test_the_python_layout_reports_each_break_of_a_boundary_and_of_purity(self) -> None:
        breaks = {
            "src/shop/domain/pricing/late.py": "import os\n\nfrom shop.services.clock.api import Clock\n",
            "src/shop/services/mail/__init__.py": "",
            "src/shop/services/mail/api/__init__.py": "from ..impl.mail import create_mail\n",
            "src/shop/services/mail/impl/mail.py": "from shop.services.clock.impl.clock import create_clock\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            config_path = self._python_layout_project(Path(tmp))
            for rel, text in breaks.items():
                write(Path(tmp) / rel, text)
            rc, data, err = run_cli(config_path, "deps")
            self.assertEqual(
                (rc, sorted((v["rule"], v["file"]) for v in data["violations"])),
                (1, [("api-boundary", "src/shop/services/mail/impl/mail.py"), ("api-imports-impl", "src/shop/services/mail/api/__init__.py"),
                     ("direction", "src/shop/domain/pricing/late.py"), ("impure-import", "src/shop/domain/pricing/late.py")]),
                msg=err,
            )

    def test_each_form_of_a_typescript_import_is_seen_once_and_ordinary_lines_are_not(self) -> None:
        source = "'@/features/alpha/api/alpha'"
        seen = {
            "import": f"import {{\n  a,\n  b, // it's b\n}} from {source};\n",
            "import_type": f"import type {{\n  A,\n}} from {source};\n",
            "default_and_names": f"import alpha, {{\n  a,\n}} from {source};\n",
            "last_name_on_the_closing_line": f"import {{ a,\n  b as c }} from {source};\n",
            "export": f"export {{\n  a,\n  b,\n}} from {source};\n",
            "one_line_import": f"import {{ a }} from {source};\n",
            "one_line_export": f"export * from {source};\n",
            "from_on_the_next_line": f"import * as alpha\n  from {source};\n",
            "names_on_a_line_of_their_own": f"import alpha,\n  {{ a }} from {source};\n",
            "no_spaces": f"import{{a}}from{source};\n",
            "no_spaces_export": f"export*from{source};\n",
            "side_effect": f"import {source};\n",
            "side_effect_no_space": f"import{source};\n",
            "require": f"const alpha = require({source});\n",
            "import_require": f"import alpha = require({source});\n",
            "dynamic": f"const alpha = await import({source});\n",
            "dynamic_split": f"const alpha = await import(\n  {source},\n);\n",
            "written_js_extension": "import { a } from '@/features/alpha/api/alpha.js';\n",
            "dynamic_with_options": f"const alpha = await import({source}, {{ with: {{ type: 'json' }} }});\n",
            "query": "import text from '@/features/alpha/api/alpha.ts?raw';\n",
            "side_effect_query": "import '@/features/alpha/api/alpha?worker&inline';\n",
            "dynamic_query": "const text = await import('@/features/alpha/api/alpha.ts?raw');\n",
        }
        unseen = {
            "string": f"const text = \"}} from {source}\";\n",
            "comment": f"// }} from {source}\n/**\n * }} from {source}\n */\n",
            "commented_import": f"// import {{ a }} from {source};\n",
            "trailing_comment": f"export const a = 1; // moved from {source}\n",
            "default_string": f"export default {source};\n",
            "constant_named_from": f"export const from = {source};\n",
            "method_named_from": f"export const list = Array.from({source});\n",
            "object_literal": f"const query = {{\n  range: {{ size: 1 }}, from: {source},\n}};\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = self._project(root, "typescript", core_pure=False)
            write(root / "code/src/features/alpha/api/alpha.ts", "export const a = 1;\n")
            for name, text in {**seen, **unseen}.items():
                write(root / f"code/src/core/{name}.ts", text)
            rc, data, err = run_cli(config_path, "deps")
            self.assertEqual(
                (rc, sorted((v["rule"], v["file"]) for v in data["violations"])),
                (1, sorted(("direction", f"src/core/{name}.ts") for name in seen)),
                msg=err,
            )

    def test_typescript_declaration_files_are_not_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = self._project(root, "typescript", core_pure=False)
            for name in ("a.d.ts", "b.d.mts", "c.d.cts", "d.mts"):
                write(root / f"code/src/other/{name}", "export {};\n")
            rc, data, err = run_cli(config_path, "cover")
            self.assertEqual((rc, [v["file"] for v in data["violations"]]), (1, ["src/other/d.mts"]), msg=err)

    def test_a_pure_kind_forbids_each_impure_import_and_allows_the_pure_ones(self) -> None:
        for name, case in self.LANGUAGES.items():
            with self.subTest(language=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                config_path = self._project(root, name, core_pure=True)
                write(root / f"code/src/core/core.{case['ext']}", "".join(case["import"].format(n) for n in case["impure"] + case["pure"]))
                rc, data, err = run_cli(config_path, "deps")
                self.assertEqual(
                    (rc, [v["key"] for v in data["violations"]]),
                    (1, [f"deps|impure-import|src/core/core.{case['ext']}|pure kind 'core' imports '{n}'" for n in case["impure"]]),
                    msg=err,
                )

    def test_every_shipped_pattern_reports_its_lines_in_its_scope_and_no_similar_line(self) -> None:
        for name, rows in self.PATTERN_LINES.items():
            ext = self.LANGUAGES[name]["ext"]
            files = {"api": f"src/features/alpha/api/lines.{ext}", "pure": f"src/core/lines.{ext}", "app": f"src/app/lines.{ext}"}
            shipped = json.loads(self._shipped(name, "language.json"))["forbidden_patterns"] + self._kind_patterns(name)
            self.assertEqual({p["message"] for p in shipped}, set(rows), msg=f"{name}: each shipped pattern needs its lines here")
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                config_path = self._project(root, name, core_pure=True)
                text = "".join(f"{line}\n" for _, _, hits, misses in rows.values() for line in hits + misses)
                for rel in files.values():
                    write(root / "code" / rel, text)
                found = set()
                for mode in ("text", "lint"):
                    _, data, err = run_cli(config_path, mode)
                    found |= {(mode, v["file"], v["detail"].rpartition(" (matched /")[0]) for v in data["violations"]}
            for message, (mode, scope, hits, misses) in rows.items():
                for place, rel in files.items():
                    with self.subTest(language=name, rule=message, file=rel):
                        reported = [line for line in hits + misses if (mode, rel, f"{message}: '{line.strip()}'") in found]
                        self.assertEqual(reported, hits if place in scope.split() else [])

    def test_every_shipped_pattern_is_marked_as_structure_or_convention(self) -> None:
        for name, rows in self.PATTERN_LINES.items():
            shipped = json.loads(self._shipped(name, "language.json"))["forbidden_patterns"] + self._kind_patterns(name)
            for rule in shipped:
                with self.subTest(language=name, rule=rule["message"]):
                    self.assertEqual("lint" if rule.get("lint", False) else "text", rows[rule["message"]][0])

    def test_every_shipped_regex_reads_a_long_line_in_linear_time(self) -> None:
        # A line that starts like a match and never ends as one: quadratic or worse backtracking takes over 0.1 s of CPU
        starts = ("", "import", "import a", "export", "import {", "import(", "package", "val a: ", "val a: A?", "typealias", "#include", "#if _H",
                  "  static", "  Clip*", "from", "from a", "from a import", "from a import (", "from .", "import a as", "    a = datetime", "    a: A |",
                  "    a: None")
        for name in self.LANGUAGES:
            language = json.loads(self._shipped(name, "language.json"))
            regexes = [*language["import_regexes"], *language["impure_imports"], *(p["pattern"] for p in language["forbidden_patterns"]),
                       *(p["pattern"] for p in self._kind_patterns(name))]
            for regex in regexes:
                compiled = re.compile(regex, re.M)
                for start in starts:
                    for filler in (" ", " \t", "a", "a, ", "a.", "?", "*", "_H", "("):
                        line = (start + filler * 4000)[:4000]
                        with self.subTest(language=name, regex=regex, start=start, filler=filler):
                            begin = time.process_time()
                            compiled.search(line)
                            self.assertLess(time.process_time() - begin, 0.1)

    def test_every_shipped_pattern_compiles_and_has_a_message(self) -> None:
        for name in self.LANGUAGES:
            # Read raw: a pattern must compile with its placeholder still in it
            shipped = json.loads((DEFAULT_PROFILES_DIR / name / "language.json").read_text(encoding="utf-8"))["forbidden_patterns"]
            self.assertTrue(shipped)
            for rule in shipped + self._kind_patterns(name):
                with self.subTest(language=name, pattern=rule["pattern"]):
                    re.compile(rule["pattern"])
                    self.assertTrue(rule["message"].strip())

    def test_each_profile_card_matches_every_extension_and_passes_mode_cards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in self.LANGUAGES:
                card = DEFAULT_PROFILES_DIR / name / "cards" / f"{name}.md"
                text = card.read_text(encoding="utf-8")
                patterns = [compile_glob(p) for p in front_matter_list(parse_frontmatter(text), "paths")]
                extensions = json.loads((DEFAULT_PROFILES_DIR / name / "language.json").read_text(encoding="utf-8"))["extensions"]
                for ext in extensions:
                    with self.subTest(language=name, extension=ext):
                        self.assertTrue(match_any_glob(f"src/core/file{ext}", patterns))
                write(root / f"src/core/file{extensions[0]}", "")
            config = {
                "config_version": 1,
                "repos": {"code": "."},
                "languages": {},
                "kinds": [],
                "cards": {"repo": "code", "code_repo": "code", "card_globs": ["cards/*.md"]},
                "profiles": list(self.LANGUAGES),
            }
            config_path = root / "arch-check.json"
            write(config_path, json.dumps(config))
            rc, data, err = run_cli(config_path, "cards")
            self.assertEqual((rc, data["violations"], err), (0, [], ""))


class DefaultConfigTests(unittest.TestCase):
    """A run without --config, and a project whose first source file is still to come."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def _project(self) -> None:
        """A config at the default place that names every shipped profile; the project has no source file."""
        write(self.root / "docs/architecture/arch-check.json", json.dumps({
            "config_version": 1,
            "repos": {"code": "../.."},
            "languages": {"kotlin": {"extensions": [".kt"]}},
            "kinds": [{"name": "app", "repo": "code", "language": "kotlin", "globs": ["app/**"]}],
            "cards": {"repo": "code", "code_repo": "code", "card_globs": ["docs/architecture/cards/*.md"]},
            "profiles": sorted(ShippedProfileTests.LANGUAGES),
        }))

    def test_without_config_the_default_path_under_the_working_dir_is_read(self) -> None:
        self._project()
        write(self.root / "other/Orphan.kt", "class Orphan\n")
        rc, out, err = run_cli(None, "cover", as_json=False, cwd=self.root)
        self.assertEqual((rc, err), (1, ""))
        self.assertTrue(out.startswith("[cover:uncovered-file] other/Orphan.kt: "), msg=out)

    def test_without_config_and_without_a_file_at_the_default_path_exits_two_and_names_it(self) -> None:
        rc, out, err = run_cli(None, "all", as_json=False, cwd=self.root)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn(str(self.root / "docs/architecture/arch-check.json"), err)

    def test_a_project_without_a_source_file_has_a_green_gate(self) -> None:
        self._project()
        rc, out, err = run_cli(None, "gate", as_json=False, cwd=self.root)
        self.assertEqual((rc, out.splitlines()), (0, ["gate structure: ok", "gate: ok (0 gates)"]), msg=err)

    def test_a_project_card_that_matches_no_file_still_fails_the_gate(self) -> None:
        self._project()
        write(self.root / "docs/architecture/cards/app.md", '---\npaths:\n  - "app/**"\n---\n# App\n')
        rc, out, err = run_cli(None, "gate", as_json=False, cwd=self.root)
        self.assertEqual(rc, 1, msg=err)
        self.assertTrue(out.startswith("[cards:empty-card] docs/architecture/cards/app.md: "), msg=out)


class CardsForTests(unittest.TestCase):
    """Mode cards-for: which cards and included files are printed for a source file."""

    KT_CARD = '---\npaths:\n  - "**/*.kt"\ninclude: [rules/design.md, rules/code.md]\n---\n# Kotlin\n'

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.code, self.docs, self.skill = self.root / "code", self.root / "docs_repo", self.root / "skill"
        self.config = self.docs / "arch-check.json"
        self._configure(cards={"repo": "docs", "code_repo": "code", "card_globs": ["cards/*.md"]})
        write(self.code / "src/ui/Home.kt", "class Home\n")
        write(self.docs / "cards/ui.md", '---\npaths:\n  - "src/ui/**"\n---\n# UI\n')
        write(self.docs / "cards/INDEX.md", "# No paths\n")
        write(self.skill / "profiles/kt/cards/kotlin.md", self.KT_CARD)
        for name in ("design", "code"):
            write(self.skill / f"rules/{name}.md", f"# {name}\n")
        self.ui = str(self.docs / "cards/ui.md")
        self.kotlin = [str(self.skill / name) for name in ("profiles/kt/cards/kotlin.md", "rules/design.md", "rules/code.md")]

    def _configure(self, cards: dict | None) -> None:
        config = {"config_version": 1, "repos": {"code": "../code", "native": "../native", "docs": "."}, "profiles": ["kt"]}
        write(self.config, json.dumps(config if cards is None else {**config, "cards": cards}))

    def _cards_for(self, *sources: str, cwd: Path | None = None) -> list[str]:
        rc, out, err = run_cli(
            self.config, "cards-for", as_json=False, extra=(*sources, "--profiles-dir", str(self.skill / "profiles")), cwd=cwd or self.code
        )
        self.assertEqual((rc, err), (0, ""))
        return out.splitlines()

    def test_a_file_gets_its_project_card_then_its_profile_card_with_the_includes(self) -> None:
        self.assertEqual(self._cards_for(str(self.code / "src/ui/Home.kt")), [self.ui, *self.kotlin])

    def test_a_path_counts_from_the_working_dir_and_need_not_exist_yet(self) -> None:
        self.assertEqual(self._cards_for("New.kt", cwd=self.code / "src/ui"), [self.ui, *self.kotlin])
        self.assertEqual(self._cards_for("src/core/deep/New.kt"), self.kotlin)

    def test_several_files_print_each_line_once(self) -> None:
        write(self.docs / "cards/core.md", '---\npaths: "src/core/**"\ninclude: rules/code.md\n---\n# Core\n')
        core, code = str(self.docs / "cards/core.md"), self.kotlin[2]
        self.assertEqual(
            self._cards_for("src/ui/Home.kt", "src/ui/Other.kt", "src/core/Core.kt"), [core, code, self.ui, *self.kotlin[:2]]
        )

    def test_a_project_card_replaces_the_profile_card_of_the_same_file_name(self) -> None:
        own = self.docs / "cards/kotlin.md"
        write(own, '---\npaths:\n  - "**/*.kt"\n---\n# Own Kotlin\n')
        self.assertEqual(self._cards_for("src/core/Core.kt"), [str(own)])
        # Replaced also for a file that the project card does not match
        write(own, '---\npaths:\n  - "src/core/**"\n---\n# Own Kotlin\n')
        self.assertEqual(self._cards_for("src/ui/Home.kt"), [self.ui])

    def test_a_file_of_a_second_repo_is_matched_by_its_path_there(self) -> None:
        write(self.docs / "cards/engine.md", '---\npaths:\n  - "engine/**"\n---\n# Engine\n')
        self.assertEqual(self._cards_for(str(self.root / "native/engine/Bridge.kt")), [str(self.docs / "cards/engine.md"), *self.kotlin])

    def test_a_file_in_two_nested_repos_is_matched_by_its_path_in_each(self) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["repos"]["ui"] = "../code/src/ui"
        write(self.config, json.dumps(config))
        write(self.docs / "cards/home.md", '---\npaths:\n  - "Home.*"\n---\n# Home\n')
        self.assertEqual(self._cards_for("src/ui/Home.kt"), [str(self.docs / "cards/home.md"), self.ui, *self.kotlin])

    def test_a_config_without_a_cards_section_knows_the_profile_cards(self) -> None:
        self._configure(cards=None)
        self.assertEqual(self._cards_for("src/ui/Home.kt"), self.kotlin)

    def test_nothing_to_read_prints_nothing(self) -> None:
        self.assertEqual(self._cards_for("README.md"), [])

    def test_a_file_under_the_working_dir_is_printed_relative_to_it(self) -> None:
        shared = ["skill/profiles/kt/cards/kotlin.md", "skill/rules/design.md", "skill/rules/code.md"]
        self.assertEqual(self._cards_for("code/src/ui/Home.kt", cwd=self.root), ["docs_repo/cards/ui.md", *shared])

    def test_a_shared_file_is_printed_through_the_link_of_the_project(self) -> None:
        link = self.docs / "claude-artifacts/dp-arch"
        link.parent.mkdir()
        link.symlink_to(self.skill, target_is_directory=True)
        source = str(self.code / "src/ui/Home.kt")
        shared = [f"claude-artifacts/dp-arch/{name}" for name in ("profiles/kt/cards/kotlin.md", "rules/design.md", "rules/code.md")]
        self.assertEqual(self._cards_for(source, cwd=self.docs), ["cards/ui.md", *shared])
        rc, data, err = run_cli(self.config, "cards-for", extra=(source, "--profiles-dir", str(self.skill / "profiles")), cwd=self.docs)
        self.assertEqual((rc, data), (0, {"files": ["cards/ui.md", *shared]}), msg=err)

    def test_a_file_outside_the_working_dir_without_a_link_to_this_skill_dir_is_printed_absolute(self) -> None:
        source = str(self.code / "src/ui/Home.kt")
        self.assertEqual(self._cards_for(source, cwd=self.docs), ["cards/ui.md", *self.kotlin])
        # A link that leads to another copy names other files
        link = self.docs / "claude-artifacts/dp-arch"
        link.parent.mkdir()
        (self.root / "other").mkdir()
        link.symlink_to(self.root / "other", target_is_directory=True)
        self.assertEqual(self._cards_for(source, cwd=self.docs), ["cards/ui.md", *self.kotlin])

    def test_json_lists_the_same_files(self) -> None:
        extra = ("--profiles-dir", str(self.skill / "profiles"))
        rc, data, err = run_cli(self.config, "cards-for", extra=("src/ui/Home.kt", *extra), cwd=self.code)
        self.assertEqual((rc, data), (0, {"files": [self.ui, *self.kotlin]}), msg=err)
        rc, data, err = run_cli(self.config, "cards-for", extra=("README.md", *extra), cwd=self.code)
        self.assertEqual((rc, data), (0, {"files": []}), msg=err)

    def test_no_file_and_a_file_outside_every_repo_exit_two(self) -> None:
        rc, out, err = run_cli(self.config, "cards-for", as_json=False)
        self.assertEqual((rc, out, err.strip()), (2, "", "error: mode cards-for needs at least one source file"))
        rc, out, err = run_cli(self.config, "cards-for", as_json=False, extra=("Home.kt",), cwd=self.root)
        self.assertEqual((rc, out), (2, ""))
        self.assertTrue(err.startswith("error: Home.kt: in no repo of the config ("), msg=err)

    def test_the_shipped_kotlin_card_brings_the_design_and_code_rules(self) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        write(self.config, json.dumps({**config, "profiles": ["kotlin"]}))
        rc, out, err = run_cli(self.config, "cards-for", as_json=False, extra=("src/core/Core.kt",), cwd=self.code)
        self.assertEqual((rc, err), (0, ""))
        names = ["profiles/kotlin/cards/kotlin.md", "rules/design.md", "rules/code.md"]
        self.assertEqual(out.splitlines(), [str(DEFAULT_PROFILES_DIR.parent / name) for name in names])

    def _with_rule_sets(self, *names: str) -> None:
        """Rule files of the sets `store` (design, code) and `ui` (design), and a config that names the given sets."""
        for file in ("design-store", "code-store", "design-ui"):
            write(self.skill / f"rules/{file}.md", f"# {file}\n")
        config = json.loads(self.config.read_text(encoding="utf-8"))
        write(self.config, json.dumps({**config, "rule_sets": names}))

    def _rules(self, *names: str) -> list[str]:
        return [str(self.skill / f"rules/{name}.md") for name in names]

    def test_each_rule_set_of_the_config_adds_its_file_after_the_included_one(self) -> None:
        self._with_rule_sets()
        self.assertEqual(self._cards_for("src/core/Core.kt"), self.kotlin)
        self._with_rule_sets("store")
        self.assertEqual(self._cards_for("src/core/Core.kt"), [self.kotlin[0], *self._rules("design", "design-store", "code", "code-store")])
        self._with_rule_sets("ui", "store")
        self.assertEqual(
            self._cards_for("src/core/Core.kt"), [self.kotlin[0], *self._rules("design", "design-ui", "design-store", "code", "code-store")]
        )

    def test_two_cards_print_the_file_of_a_rule_set_once(self) -> None:
        self._with_rule_sets("store")
        write(self.docs / "cards/ui.md", '---\npaths: "src/ui/**"\ninclude: rules/code.md\n---\n# UI\n')
        self.assertEqual(
            self._cards_for("src/ui/Home.kt"), [self.ui, *self._rules("code", "code-store"), self.kotlin[0], *self._rules("design", "design-store")]
        )

    def test_a_card_that_names_the_file_of_a_rule_set_itself_gets_it_once(self) -> None:
        card = self.KT_CARD.replace("rules/design.md,", "rules/design.md, rules/design-store.md,")
        write(self.skill / "profiles/kt/cards/kotlin.md", card)
        self._with_rule_sets()
        self.assertEqual(self._cards_for("src/core/Core.kt"), [self.kotlin[0], *self._rules("design", "design-store", "code")])
        self._with_rule_sets("store")
        self.assertEqual(self._cards_for("src/core/Core.kt"), [self.kotlin[0], *self._rules("design", "design-store", "code", "code-store")])

    def test_a_rule_set_without_a_file_or_a_malformed_key_exits_two(self) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        cases = {"rule_sets: 'stor' has no file *-stor.md in ": ["stor"], "rule_sets must be a list of non-empty strings": "store"}
        for message, value in cases.items():
            write(self.config, json.dumps({**config, "rule_sets": value}))
            for mode in ("cards-for", "digest", "deps"):
                with self.subTest(mode=mode, value=value):
                    rc, out, err = run_cli(self.config, mode, as_json=False, extra=("src/core/Core.kt",) if mode == "cards-for" else (), cwd=self.code)
                    self.assertEqual((rc, out), (2, ""))
                    self.assertTrue(err.startswith(f"error: {message}"), msg=err)

    def test_the_shipped_cards_bring_the_store_rules_only_with_the_rule_set(self) -> None:
        config = json.loads(self.config.read_text(encoding="utf-8"))
        for profile, source in (("kotlin", "A.kt"), ("typescript", "a.ts"), ("python", "a.py"), ("cpp", "a.cpp")):
            for sets, rules in (([], ["design", "code"]), (["store"], ["design", "design-store", "code"])):
                with self.subTest(profile=profile, sets=sets):
                    write(self.config, json.dumps({**config, "profiles": [profile], "rule_sets": sets}))
                    rc, out, err = run_cli(self.config, "cards-for", as_json=False, extra=(f"src/{source}",), cwd=self.code)
                    names = [f"profiles/{profile}/cards/{profile}.md", *(f"rules/{rule}.md" for rule in rules)]
                    self.assertEqual((rc, err, out.splitlines()), (0, "", [str(DEFAULT_PROFILES_DIR.parent / name) for name in names]))


class DigestTests(unittest.TestCase):
    """Mode digest: the kind table and the lines under it."""

    KINDS = [
        {"name": "domain", "globs": ["domain/**"], "may_import_kinds": ["domain"], "pure": True},
        {"name": "state_api", "globs": ["state/*/api/**"], "may_import_kinds": ["domain"], "pure": True, "is_api": True},
        {"name": "screen", "globs": ["ui/{home,settings}/**", "screens/**"], "may_import_kinds": ["screen", "domain", "state_api"],
         "may_import_same_kind_other_block": False},
        {"name": "tool", "globs": ["tools/**"]},
        {"name": "app", "globs": ["app/**"], "may_import_kinds": ["*"], "can_wire_impl": True},
    ]
    TABLE = [
        "| Kind | Dirs | May import |",
        "|---|---|---|",
        "| `domain`, pure | `domain/**` | `domain` |",
        "| `state_api`, pure, API | `state/*/api/**` | `domain` |",
        "| `screen` | `ui/{home,settings}/**`, `screens/**` | `domain`, `state_api` |",
        "| `tool` | `tools/**` | nothing |",
        "| `app`, wires | `app/**` | anything |",
    ]

    def _digest(self, **extra: object) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "arch-check.json"
            kinds = [{**kind, "repo": "code", "language": "kotlin"} for kind in self.KINDS]
            write(config, json.dumps({"config_version": 1, "repos": {"code": "."}, "languages": {"kotlin": {}}, "kinds": kinds, **extra}))
            rc, out, err = run_cli(config, "digest", as_json=False)
            self.assertEqual((rc, err, os.listdir(tmp)), (0, "", ["arch-check.json"]))
            rc, out_json, err = run_cli(config, "digest")
            self.assertEqual((rc, out_json, err.strip()), (2, "", "error: mode digest has no JSON form"))
        return out.splitlines()

    def test_one_row_per_kind_with_its_marks_and_the_rule_sets_under_the_table(self) -> None:
        self.assertEqual(self._digest(), [*self.TABLE, "", "Rule sets: none"])
        self.assertEqual(self._digest(rule_sets=["store"]), [*self.TABLE, "", "Rule sets: `store`"])

    def test_the_blocks_and_kinds_a_kind_or_its_files_may_not_import_stand_under_the_table(self) -> None:
        bans = {
            "screen": {
                "forbidden_blocks": ["^services/audio$", "^tools/(?:a|b)$"],
                "file_rules": [
                    {"when_not_matching": ["*Root.kt", "*Tests.kt"], "forbidden_blocks": ["^state/app$"], "forbidden_kinds": ["tool", "app"]},
                    {"forbidden_kinds": ["domain"]},
                    {"when_not_matching": ["*Empty.kt"]},
                ],
            },
            "app": {"file_rules": [{"when_not_matching": ["*Main.kt"], "forbidden_blocks": ["^tools$"]}]},
        }
        kinds = [{**kind, "repo": "code", "language": "kotlin", **bans.get(kind["name"], {})} for kind in self.KINDS]
        self.assertEqual(self._digest(kinds=kinds), [
            *self.TABLE,
            "",
            "Never imported from another block, whatever the table allows (a block by regex):",
            "- `screen`: blocks `^services/audio$`, `^tools/(?:a|b)$`",
            "- `screen`, a file that matches none of `*Root.kt`, `*Tests.kt`: blocks `^state/app$`; kinds `tool`, `app`",
            "- `screen`: kinds `domain`",
            "- `app`, a file that matches none of `*Main.kt`: blocks `^tools$`",
            "",
            "Rule sets: none",
        ])

    def test_the_wiring_exemptions_and_the_docs_named_without_a_wildcard_stand_under_the_table(self) -> None:
        found = self._digest(
            exemptions=[
                {"glob": "**/Rig.kt", "reason": "wires", "can_wire_impl": True},
                {"glob": "**/Clock.kt", "reason": "reads the clock", "allow_impure": True},
            ],
            cards={"repo": "code", "code_repo": "code", "watched_globs": ["docs/map.md", "docs/flows/*.md"]},
        )
        self.assertEqual(found, [*self.TABLE, "", "Rule sets: none", "", "May wire implementations: `**/Rig.kt`", "", "Map: `docs/map.md`"])


class RefsTests(unittest.TestCase):
    """Mode refs: what imports a file, watches it, configures it and names it."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def _shipped(self, name: str, fill: dict[str, str]) -> dict:
        text = (SCRIPT.parent.parent / "profiles" / name / "language.json").read_text(encoding="utf-8")
        for placeholder, value in fill.items():
            text = text.replace(placeholder, value)
        return json.loads(text)

    def _project(self, name: str, fill: dict[str, str], kinds: list[dict], files: dict[str, str | bytes], **config: object) -> None:
        write(self.root / "arch-check.json", json.dumps({
            "config_version": 1,
            "repos": {"code": "."},
            "languages": {name: self._shipped(name, fill)},
            "kinds": [{"repo": "code", "language": name, "may_import_kinds": ["*"], **kind} for kind in kinds],
            **config,
        }))
        for rel, content in files.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        subprocess.run(["git", "init", "-q"], cwd=self.root, env=ENV, check=True)
        subprocess.run(["git", "add", "-A"], cwd=self.root, env=ENV, check=True)

    def _typescript(self, files: dict[str, str | bytes], **config: object) -> None:
        self._project("typescript", {"<alias prefix>": "@/", "<alias dir>": "src/"}, [
            {"name": "api", "globs": ["src/*/api/**"], "block_regex": "src/(?P<block>[^/]+)/", "has_api_dir": True, "is_api": True},
            {"name": "impl", "globs": ["src/*/**"], "block_regex": "src/(?P<block>[^/]+)/",
             "file_rules": [{"when_not_matching": ["wire*.ts"], "forbidden_blocks": ["^x$"]}]},
        ], {"src/kit/util.ts": "export const util = 1;\n", **files}, **config)

    def _refs(self, *paths: str) -> list[dict]:
        rc, data, err = run_cli(self.root / "arch-check.json", "refs", extra=paths, cwd=self.root)
        self.assertEqual((rc, err), (0, ""))
        return data["files"]

    def _importers(self, path: str) -> list[tuple[str, str | None]]:
        return [(row["path"], row["block"]) for row in self._refs(path)[0]["imported_by"]]

    def _text(self, *paths: str) -> str:
        rc, out, err = run_cli(self.root / "arch-check.json", "refs", as_json=False, extra=paths, cwd=self.root)
        self.assertEqual((rc, err), (0, ""))
        return out

    def test_an_importer_through_an_alias_a_relative_path_or_a_written_js_extension_counts(self) -> None:
        self._typescript({
            "src/app/alias.ts": "import { util } from '@/kit/util';\n",
            "src/app/js.ts": "export { util } from '../kit/util.js';\n",
            "src/app/other.ts": "import { x } from '@/kit/utility';\n",
            "src/kit/near.ts": "const util = await import('./util');\n",
            "loose.ts": "import './src/kit/util';\n",  # of no kind: an importer all the same
        })
        self.assertEqual(self._importers("src/kit/util.ts"), [
            ("loose.ts", None), ("src/app/alias.ts", "app"), ("src/app/js.ts", "app"), ("src/kit/near.ts", "kit"),
        ])

    def test_an_importer_of_a_dir_imports_its_index_file(self) -> None:
        self._typescript({"src/kit/api/index.ts": "export * from '../util';\n", "src/app/a.ts": "import { util } from '@/kit/api';\n"})
        self.assertEqual(self._importers("src/kit/api/index.ts"), [("src/app/a.ts", "app")])
        self.assertEqual(self._importers("src/kit/util.ts"), [("src/kit/api/index.ts", "kit")])

    def test_a_file_with_a_nul_byte_or_invalid_utf8_is_read_for_its_imports_and_mentions(self) -> None:
        self._typescript({
            "src/app/nul.ts": b"const sep = '\x00\xff';\nimport { util } from '../kit/util';\n// see src/kit/util.ts\n",
        })
        found = self._refs("src/kit/util.ts")[0]
        self.assertEqual([row["path"] for row in found["imported_by"]], ["src/app/nul.ts"])
        self.assertEqual(found["named"], ["src/app/nul.ts:3"])

    def test_a_file_is_type_only_when_each_of_its_imports_is(self) -> None:
        self._typescript({
            "src/app/both.ts": "import type { T } from '../kit/util';\nimport { util } from '../kit/util';\n",
            "src/app/lines.ts": "import { a } from './a';\nimport type {\n  T,\n  U,\n} from '../kit/util';\n",
            "src/app/one.ts": "export type { T } from '../kit/util';\n",
            "src/app/value.ts": "import type { X } from './x';\nimport {\n  util,\n  more,\n} from '../kit/util';\n",
        })
        marks = {row["path"]: row["type_only"] for row in self._refs("src/kit/util.ts")[0]["imported_by"]}
        self.assertEqual(marks, {"src/app/both.ts": False, "src/app/lines.ts": True, "src/app/one.ts": True, "src/app/value.ts": False})

    def test_a_path_that_does_not_exist_gets_the_place_it_would_have(self) -> None:
        self._typescript({"src/kit/api/index.ts": "export {};\n"})
        new, api, foreign = self._refs("src/kit/new.ts", "src/kit/api/new.ts", "docs/new.md")
        self.assertEqual([new[key] for key in ("exists", "kind", "block", "api", "block_has_api")], [False, "impl", "kit", False, True])
        self.assertEqual((new["imported_by"], new["named"]), ([], []))
        self.assertEqual((api["kind"], api["api"]), ("api", True))
        self.assertEqual((foreign["kind"], foreign["block"]), (None, None))
        self.assertIn("src/kit/new.ts (no such file: the place it would have)  kind=impl  block=kit  api=no\n", self._text("src/kit/new.ts"))

    def test_a_watched_doc_is_named_when_its_watch_list_matches(self) -> None:
        doc = "---\nchecked: abc\nwatch: [{}]\n---\n"
        self._typescript(
            {"docs/map.md": doc.format("src/kit/**"), "docs/flow.md": doc.format("src/app/**")},
            cards={"repo": "code", "code_repo": "code", "watched_globs": ["docs/*.md"]},
        )
        self.assertEqual(self._refs("src/kit/util.ts")[0]["watched_docs"], ["docs/map.md"])

    def test_each_config_entry_that_matches_or_names_the_file_is_listed(self) -> None:
        known = ["deps|direction|src/kit/util.ts|x", "deps|direction|src/kit/util.test.ts|x", "deps|direction|src/app/a.ts|x"]
        self._typescript(
            {"src/kit/wire.ts": "export {};\n", "known.json": json.dumps(known)},
            exemptions=[{"glob": "src/kit/{util,b}.ts", "reason": "the test rig"}, {"glob": "src/app/**", "reason": "other"}],
            baseline_file="known.json",
        )
        util, wire = self._refs("src/kit/util.ts", "src/kit/wire.ts")
        self.assertEqual(util["config"], ["exemption `src/kit/{util,b}.ts`: the test rig", "known finding: " + known[0]])
        self.assertEqual(wire["config"], ["file rule of kind `impl`, which spares it by `wire*.ts`"])

    def test_a_mention_in_a_doc_or_a_comment_counts_and_an_import_or_a_longer_path_does_not(self) -> None:
        self._typescript({
            "docs/a.md": "# A\nSee `src/kit/util.ts`, ./src/kit/util and /repo/src/kit/util.js.\nNot src/kit/util.test.ts, src/kit/util-x, "
                         "src/kit/util/y, src/kit/utility.ts, xsrc/kit/util.ts.\nThe end is src/kit/util.\n",
            "src/app/a.ts": "import { util } from 'src/kit/util';\n// like src/kit/util\n",
            "src/app/b.ts": "import { util } from '@/src/kit/util';\n",
        }, )
        config = json.loads((self.root / "arch-check.json").read_text(encoding="utf-8"))
        config["languages"]["typescript"]["aliases"] = {"src/": "src/"}
        write(self.root / "arch-check.json", json.dumps(config))
        write(self.root / "untracked.md", "src/kit/util.ts\n")
        found = self._refs("src/kit/util.ts")[0]
        self.assertEqual([row["path"] for row in found["imported_by"]], ["src/app/a.ts"])
        self.assertEqual(found["named"], ["docs/a.md:2", "docs/a.md:4", "src/app/a.ts:2", "src/app/b.ts:1"])

    def test_a_file_at_the_root_is_named_only_with_its_extension(self) -> None:
        self._typescript({"tool.ts": "export {};\n", "a.md": "the tool\nsrc/tool.ts\n./tool.ts\n"})
        self.assertEqual(self._refs("tool.ts")[0]["named"], ["a.md:3"])

    def test_the_text_groups_the_importers_by_block_and_shows_the_first_40_mentions(self) -> None:
        self._typescript({
            "docs/a.md": "src/kit/util.ts\n" * 43,
            "src/app/a.ts": "import type { T } from '@/kit/util';\n",
            "src/app/b.ts": "import { util } from '@/kit/util';\n",
            "src/kit/c.ts": "import { util } from './util';\n",
        })
        self.assertEqual(self._text("src/kit/util.ts").splitlines(), [
            "src/kit/util.ts  kind=impl  block=kit  api=no (its block has none)",
            "imported by 3 file(s)",
            "  app: 2", "    src/app/a.ts (type only)", "    src/app/b.ts",
            "  kit: 1", "    src/kit/c.ts",
            "watched docs: none",
            "config: none",
            "named in 43 line(s) beside these imports, the first 40 (--json: all)",
            *(f"  docs/a.md:{n}" for n in range(1, 41)),
        ])
        self.assertEqual(len(self._refs("src/kit/util.ts")[0]["named"]), 43)

    def test_without_git_the_view_says_that_no_mention_was_searched(self) -> None:
        self._typescript({"a.md": "src/kit/util.ts\n"})
        (self.root / ".git").rename(self.root / "git-gone")
        self.assertEqual(self._refs("src/kit/util.ts")[0]["named"], [])
        self.assertEqual(self._text("src/kit/util.ts").splitlines()[-1], f"not searched for its path, git lists no files there: {self.root}")

    def test_python_imports_give_the_importers_of_a_module_and_of_a_package_file(self) -> None:
        self._project("python", {"<source root>": "src"}, [
            {"name": "all", "globs": ["src/shop/*/**"], "block_regex": "src/shop/(?P<block>[^/]+)/"},
        ], {
            "src/shop/domain/__init__.py": "",
            "src/shop/domain/pricing.py": "def total(): ...\n",
            "src/shop/app/absolute.py": "from shop.domain.pricing import total\n",
            "src/shop/app/member.py": "from shop.domain import pricing\n",
            "src/shop/app/package.py": "import shop.domain\n",
            "src/shop/domain/near.py": "from .pricing import total  # not src/shop/domain/pricing.py\n",
            "src/shop/app/note.py": "# src/shop/domain/pricing.py\n",
        })
        self.assertEqual([path for path, _ in self._importers("src/shop/domain/pricing.py")],
                         ["src/shop/app/absolute.py", "src/shop/app/member.py", "src/shop/domain/near.py"])
        self.assertEqual(self._importers("src/shop/domain/__init__.py"), [("src/shop/app/package.py", "app")])
        self.assertEqual(self._refs("src/shop/domain/pricing.py")[0]["named"], ["src/shop/app/note.py:1"])

    def test_kotlin_imports_give_the_files_that_import_a_name_the_file_holds(self) -> None:
        self._project("kotlin", {"<root package>": "com.example"}, [
            {"name": "all", "globs": ["src/**"], "block_regex": "src/(?P<block>[^/]+)/"},
        ], {
            "src/a/Clock.kt": "package com.example.a\nclass Clock { object Fast }\nfun tick() {}\n",
            "src/a/Other.kt": "package com.example.a\nclass Other\n",
            "src/b/One.kt": "package com.example.b\nimport com.example.a.Clock.Fast\n",
            "src/b/Two.kt": "package com.example.b\nimport com.example.a.tick as t\n",
            "src/b/Star.kt": "package com.example.b\nimport com.example.a.*\n",
            "src/b/No.kt": "package com.example.b\nimport com.example.a.Other\n",
        })
        self.assertEqual([path for path, _ in self._importers("src/a/Clock.kt")], ["src/b/One.kt", "src/b/Star.kt", "src/b/Two.kt"])
        self.assertIn("imported by 3 file(s), by package: ", self._text("src/a/Clock.kt"))

    def test_a_cpp_include_from_the_files_dir_or_an_include_root_counts(self) -> None:
        self._project("cpp", {"<source root>": "engine", "<own top dirs>": "engine"}, [
            {"name": "all", "globs": ["engine/**"], "block_regex": "engine/(?P<block>[^/]+)/"},
        ], {
            "engine/a/a.h": "", "engine/a/a.cpp": '#include "a.h"\n', "engine/b/b.cpp": '#include "a/a.h"\n', "engine/b/c.cpp": "#include <a.h>\n",
        })
        self.assertEqual(self._importers("engine/a/a.h"), [("engine/a/a.cpp", "a"), ("engine/b/b.cpp", "b")])

    def test_no_file_or_one_outside_every_repo_exits_two(self) -> None:
        self._typescript({})
        for extra in ((), ("/nowhere/a.ts",)):
            rc, out, err = run_cli(self.root / "arch-check.json", "refs", as_json=False, extra=extra, cwd=self.root)
            self.assertEqual((rc, out), (2, ""), msg=err)


class ScriptLoadTests(unittest.TestCase):
    """The script started isolated, loaded by file path, or through a symlink still imports arch_common."""

    LOADER = '''import importlib.util, sys
spec = importlib.util.spec_from_file_location("arch_check", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules["arch_check"] = module
spec.loader.exec_module(module)
for name in ("load_config", "compile_glob", "match_any_glob", "parse_frontmatter"):
    assert callable(getattr(module, name)), name
assert module.compile_glob("a/**/b.{x,y}").match("a/c/d/b.y")
assert module.compile_glob("a/**/b").match("a/b")
assert not module.compile_glob("a/*").match("a/c/d")
print("loaded")
'''

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "project"
        self.elsewhere = self.base / "elsewhere"
        self.elsewhere.mkdir()
        write(self.root / "code" / "src" / "app" / "main.ts", "export const app = 1;\n")
        config = {
            "config_version": 1,
            "repos": {"code": "code"},
            "languages": {
                "typescript": {
                    "extensions": [".ts"],
                    "exclude_globs": [],
                    "resolver": "path",
                    "import_regexes": [r"^\s*import\s+[^'\"\n]*?\s+from\s+['\"]([^'\"\n]+)['\"]"],
                },
            },
            "kinds": [{"name": "app", "repo": "code", "language": "typescript", "globs": ["src/app/**"]}],
        }
        self.config = self.root / "arch-check.json"
        write(self.config, json.dumps(config, indent=2))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, script: Path, mode: str) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(script), "--config", str(self.config), mode],
            capture_output=True,
            text=True,
            cwd=self.elsewhere,
        )
        self.assertNotIn("Traceback", proc.stderr)
        return proc

    def _check_cover_exit_codes(self, script: Path) -> None:
        proc = self._run(script, "cover")
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        # A file under no kind's glob is uncovered, so cover fails
        write(self.root / "code" / "src" / "other" / "orphan.ts", "export const o = 2;\n")
        proc = self._run(script, "cover")
        self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)

    def test_loaded_by_file_path_from_another_dir_exposes_the_names(self) -> None:
        loader = self.elsewhere / "load_arch_check.py"
        write(loader, self.LOADER)
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(loader), str(SCRIPT)],
            capture_output=True,
            text=True,
            cwd=self.elsewhere,
        )
        self.assertEqual((proc.returncode, proc.stdout.strip()), (0, "loaded"), msg=proc.stderr)

    def test_isolated_run_from_another_dir_checks_the_config(self) -> None:
        self._check_cover_exit_codes(SCRIPT)

    def test_isolated_run_through_a_symlinked_scripts_dir_checks_the_config(self) -> None:
        link = self.base / "skill-link"
        link.symlink_to(SCRIPT.parent, target_is_directory=True)
        self._check_cover_exit_codes(link / "arch-check.py")

    def test_profiles_dir_defaults_to_the_one_of_the_skill_the_script_lies_in(self) -> None:
        # A copy of the skill, started through a symlink as an installed skill is
        skill = self.base / "skill"
        for name in ("arch-check.py", "arch_common.py"):
            write(skill / "scripts" / name, (SCRIPT.parent / name).read_text(encoding="utf-8"))
        write(skill / "profiles/ts/cards/ts.md", "---\npaths:\n  - \"**/*.ts\"\ninclude: missing.md\n---\n# TS\n")
        link = self.elsewhere / "arch-check.py"
        link.symlink_to(skill / "scripts/arch-check.py")
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config.update(profiles=["ts"], cards={"repo": "code", "code_repo": "code"})
        write(self.config, json.dumps(config))
        proc = self._run(link, "cards")
        self.assertEqual(proc.returncode, 1, msg=proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.startswith("[cards:unknown-include] profile:ts/ts.md: "), msg=proc.stdout)


class CommandSkeletonTests(unittest.TestCase):
    """The views that a command file prints when it is typed: allowed, one plain command each, run through the project's link."""

    TEMPLATES = SCRIPT.parent.parent / "templates"

    def test_each_printed_view_is_allowed_word_for_word_and_runs_in_a_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            write(project / "arch/arch-check.json", json.dumps({"config_version": 1, "repos": {"code": ".."}}))
            (project / "claude-artifacts").mkdir()
            (project / "claude-artifacts/dp-arch").symlink_to(SCRIPT.parent.parent)
            for name in ("plan", "snapshot"):
                text = (self.TEMPLATES / f"skeleton-{name}.md").read_text(encoding="utf-8").replace("<arch dir>", "arch")
                commands = re.findall(r"^!`([^`]+)`$", text, re.M)
                self.assertEqual([command.split()[-1] for command in commands], ["status", "digest", "blocks"], msg=name)
                allowed = parse_frontmatter(text)["allowed-tools"]
                self.assertEqual(allowed, ", ".join(f"Bash({command})" for command in commands), msg=name)
                for command in commands:
                    self.assertNotRegex(command, r"[|&;<>$(){}*]")  # a permission rule matches the whole command
                    proc = subprocess.run(command.split(), capture_output=True, text=True, cwd=project, env=ENV)
                    self.assertEqual((proc.returncode, proc.stderr), (0, ""), msg=command)
                    self.assertTrue(proc.stdout.strip(), msg=command)


class ShippedTemplateTests(unittest.TestCase):
    """The shipped config template is valid JSON and checks clean in an empty repo once filled with the minimum."""

    TEMPLATE = SCRIPT.parent.parent / "templates" / "arch-check.json"
    # The minimum fill that templates/README.md names for each placeholder of the template
    MINIMUM_FILL = {
        "<language>": "text",
        "<extension with its dot>": ".txt",
        "<resolver>": "path",
        "<cards dir>": "cards",
        "<flows dir>": "flows",
        "<map file>": "map.md",
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _filled(self) -> str:
        filled = self.TEMPLATE.read_text(encoding="utf-8")
        for placeholder, value in self.MINIMUM_FILL.items():
            filled = filled.replace(placeholder, value)
        return filled

    def _findings(self, mode: str, files: dict[str, str], impure_imports: list[str] | None = None) -> list[tuple[str, str]]:
        """(rule, file) of each finding of `mode` for `files` (path -> imported path, or "") under the shipped kinds."""
        config = json.loads(self._filled())
        config["languages"]["text"]["import_regexes"] = ["^import (\\S+)$"]
        if impure_imports is not None:
            config["languages"]["text"]["impure_imports"] = impure_imports
        write(self.root / "arch-check.json", json.dumps(config))
        for path, target in files.items():
            write(self.root / path, f"import {target}\n" if target else "\n")
        rc, data, err = run_cli(self.root / "arch-check.json", mode)
        self.assertEqual((rc, err), (1 if data["violations"] else 0, ""))
        return [(v["rule"], v["file"]) for v in data["violations"]]

    # state/app, services/player and effects/playback, each with its API; an import is a path from the importing file's dir
    BLOCKS = {
        "state/app/api/store.txt": "",
        "state/app/impl/store.txt": "../api/store",
        "services/player/api/player.txt": "",
        "services/player/impl/player.txt": "../api/player",
        "effects/playback/api/playback.txt": "",
        "effects/playback/impl/playback.txt": "../../../state/app/api/store",
    }

    def test_an_effect_implementation_may_import_the_state_api_and_a_service_api(self) -> None:
        self.assertEqual(self._findings("deps", self.BLOCKS), [])
        self.assertEqual(self._findings("cover", self.BLOCKS), [])
        calls_service = {"effects/playback/impl/calls.txt": "../../../services/player/api/player"}
        self.assertEqual(self._findings("deps", {**self.BLOCKS, **calls_service}), [])

    def test_no_other_api_and_no_service_implementation_may_import_the_state_api(self) -> None:
        for path in ("services/player/api/uses.txt", "services/player/impl/uses.txt", "effects/playback/api/uses.txt"):
            with self.subTest(file=path):
                found = self._findings("deps", {**self.BLOCKS, path: "../../../state/app/api/store"})
                self.assertEqual(found, [("direction", path)])
                (self.root / path).unlink()

    def test_an_api_may_not_import_the_api_of_another_block(self) -> None:
        path = "services/recorder/api/recorder.txt"
        found = self._findings("deps", {**self.BLOCKS, path: "../../player/api/player"})
        self.assertEqual(found, [("direction", path)])

    def test_an_implementation_without_its_api_is_a_finding(self) -> None:
        for block, api in (("state/app", "store"), ("services/player", "player"), ("effects/playback", "playback")):
            with self.subTest(block=block):
                self.assertEqual(self._findings("cover", self.BLOCKS), [])
                (self.root / f"{block}/api/{api}.txt").unlink()
                files = {path: target for path, target in self.BLOCKS.items() if not path.startswith(f"{block}/api/")}
                self.assertEqual(self._findings("cover", files), [("block-without-required-file", block)])

    def test_an_impure_import_is_a_finding_in_the_state_api_and_not_in_its_implementation(self) -> None:
        # The state API holds the state type, the events and the transition, so it is pure; its implementation holds the state
        api = "state/app/api/read.txt"
        self.assertEqual(self._findings("deps", {**self.BLOCKS, api: "node:fs"}, impure_imports=["^node:"]), [("impure-import", api)])
        (self.root / api).unlink()
        impl = "state/app/impl/read.txt"
        self.assertEqual(self._findings("deps", {**self.BLOCKS, impl: "node:fs"}, impure_imports=["^node:"]), [])

    def test_shipped_config_is_valid_json_and_passes_cards_and_cover_once_filled_minimally(self) -> None:
        json.loads(self.TEMPLATE.read_text(encoding="utf-8"))
        filled = self._filled()
        # A placeholder is a whole JSON string; a regex's named group `(?P<block>` is not
        self.assertNotIn('"<', filled)
        config = self.root / "arch-check.json"
        write(config, filled)
        for mode in ("cards", "cover"):
            with self.subTest(mode=mode):
                rc, data, err = run_cli(config, mode)
                self.assertEqual((rc, data["violations"], err), (0, [], ""), msg=mode)


if __name__ == "__main__":
    unittest.main()
